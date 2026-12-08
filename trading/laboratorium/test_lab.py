import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock
import pandas as pd
from lab import BAR, Params, Costs, simulate, metrics, rank_key, validate_bars
import observer

class EngineTests(unittest.TestCase):
    def bars(self):
        df = pd.DataFrame([dict(t=i*BAR,open=100.,high=101.,low=99.,close=100.,volume=1.,atr14=10.) for i in range(250)])
        df['ts'] = pd.to_datetime(df.t,unit='s',utc=True)
        return df
    def trade(self,df,costs=Costs(0,0),funding=None,side='LONG'):
        return simulate(df,funding or [],'BTC','unit',Params(1,2,2),costs,221*BAR,224*BAR,lambda d,i:side if i==220 else None)[0]
    def test_same_bar_sl_wins(self):
        df=self.bars(); df.loc[221,['low','high']]=[80,130]
        t=self.trade(df)
        self.assertEqual(t['outcome'],'SL'); self.assertEqual(t['net_r'],-1)
    def test_gap_loss_not_clamped(self):
        df=self.bars(); df.loc[222,['open','high','low','close']]=[75,76,74,75]
        t=self.trade(df)
        self.assertEqual(t['outcome'],'SL_GAP'); self.assertEqual(t['net_r'],-2.5)
    def test_short_gap(self):
        df=self.bars(); df.loc[222,['open','high','low','close']]=[125,126,124,125]
        self.assertEqual(self.trade(df,side='SHORT')['net_r'],-2.5)
    def test_fees_from_notional(self):
        t=self.trade(self.bars(),Costs(6,0))
        self.assertAlmostEqual(t['fees_r'],.012)
        self.assertAlmostEqual(t['net_r'],-.012)
    def test_adverse_slippage_both_sides(self):
        for side in ('LONG','SHORT'):
            self.assertAlmostEqual(self.trade(self.bars(),Costs(0,10),side=side)['net_r'],-.02)
    def test_funding_direction(self):
        f=[{'t':221*BAR+2,'r':.001}]
        self.assertAlmostEqual(self.trade(self.bars(),funding=f)['net_r'],-.01)
        self.assertAlmostEqual(self.trade(self.bars(),funding=f,side='SHORT')['net_r'],.01)
    def test_initial_drawdown_and_simultaneous_exits(self):
        m=metrics([{'exit_t':1,'symbol':'BTC','net_r':-2},{'exit_t':1,'symbol':'ETH','net_r':1},{'exit_t':2,'symbol':'BTC','net_r':-3}])
        self.assertEqual(m['realized_dd_r'],4)
    def test_zero_trades_rank_last(self):
        empty={'validation':metrics([]),'validation_pass':False}
        loss={'validation':metrics([{'exit_t':1,'symbol':'BTC','net_r':-2}]),'validation_pass':False}
        self.assertGreater(rank_key(loss),rank_key(empty))
    def test_no_trade_crosses_split(self):
        ts=simulate(self.bars(),[],'BTC','unit',Params(1,2,12),Costs(),221*BAR,225*BAR,lambda d,i:'LONG')
        self.assertEqual(ts,[])
    def test_future_candles_do_not_change_completed_period(self):
        df=self.bars(); a=self.trade(df)
        df.loc[224:,['high','close']]=999999
        self.assertEqual(a,self.trade(df))
    def test_reject_missing_bar(self):
        df=self.bars().drop(index=10)
        with self.assertRaises(ValueError): validate_bars(df,0,250*BAR)
    def test_positive_target_gap_not_overstated(self):
        df=self.bars(); df.loc[222,['open','high','low','close']]=[150,151,149,150]
        self.assertEqual(self.trade(df)['net_r'],2)

class ObserverTests(unittest.TestCase):
    def signal(self):
        ts=observer.now()
        return {'signal_ts':ts,'status':'open','signal':{'signal_key':'a','ts_utc':ts,'symbol':'BTC','strategy':'X','side':'long','raw':{'px':100,'sl':90,'future_secret':999}},'r_result':999,'mfe_r':999}
    def response(self):
        return {'model':observer.MODEL,'answers':{'assessment':{'type':'choice','choice':'watch','confidence':.8,'probabilities':{'watch':.9,'accept':.05,'reject':.05}}},'usage':{'input_tokens':200,'output_tokens':20}}
    def test_snapshot_excludes_outcomes(self):
        s=json.dumps(observer.snapshot(self.signal()))
        self.assertNotIn('999',s); self.assertNotIn('mfe',s)
    def test_bad_distribution_rejected(self):
        r=self.response(); r['answers']['assessment']['probabilities']['accept']=.8
        with self.assertRaises(ValueError): observer.validate_response(r)
    def test_model_mismatch_rejected(self):
        r=self.response(); r['model']='jev-latest'
        with self.assertRaises(ValueError): observer.validate_response(r)
    def test_no_key_no_network(self):
        with tempfile.TemporaryDirectory() as d:
            state=observer.new_state(); t=self.signal(); post=Mock()
            observer.assess_new(state,{'trades':{'a':t}},Path(d)/'s.json',False,None,post)
            self.assertEqual(state['signals']['a']['status'],'recorded_no_api'); post.assert_not_called()
    def test_idempotent_success_and_attempt_reservation(self):
        with tempfile.TemporaryDirectory() as d:
            state=observer.new_state(); t=self.signal(); path=Path(d)/'s.json'
            def post(*a,**kw):
                self.assertEqual(json.loads(path.read_text())['signals']['a']['status'],'attempt_reserved')
                return Mock(json=lambda:self.response())
            fn=Mock(side_effect=post)
            observer.assess_new(state,{'trades':{'a':t}},path,True,'test',fn)
            observer.assess_new(state,{'trades':{'a':t}},path,True,'test',fn)
            self.assertEqual(fn.call_count,1)
            self.assertEqual(state['signals']['a']['status'],'evaluated')
    def test_timeout_not_retried(self):
        with tempfile.TemporaryDirectory() as d:
            state=observer.new_state(); t=self.signal(); path=Path(d)/'s.json'; fn=Mock(side_effect=TimeoutError())
            observer.assess_new(state,{'trades':{'a':t}},path,True,'test',fn)
            observer.assess_new(state,{'trades':{'a':t}},path,True,'test',fn)
            self.assertEqual(fn.call_count,1); self.assertFalse(state['signals']['a']['eligible_observation'])
    def test_daily_limit(self):
        with tempfile.TemporaryDirectory() as d:
            state=observer.new_state(); state['calls_by_day'][observer.now()[:10]]=100
            post=Mock(); observer.assess_new(state,{'trades':{'a':self.signal()}},Path(d)/'s.json',True,'test',post)
            post.assert_not_called(); self.assertEqual(state['signals']['a']['status'],'daily_call_limit')
    def test_old_signal_never_backfilled(self):
        with tempfile.TemporaryDirectory() as d:
            state=observer.new_state(); t=self.signal(); t['signal_ts']='2020-01-01T00:00:00+00:00'
            post=Mock(); observer.assess_new(state,{'trades':{'a':t}},Path(d)/'s.json',True,'test',post)
            post.assert_not_called(); self.assertEqual(state['signals'],{})

if __name__=='__main__': unittest.main()
