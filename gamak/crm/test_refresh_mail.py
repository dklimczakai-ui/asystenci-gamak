"""Import przyrostowy: odpowiedzi, nowe wątki, powtórzenia i nieudane pobranie."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from refresh_mail import refresh_project
from centrum_server import atomic, Store

class Response:
 def __init__(self,value):self.value=value
 def execute(self,**kwargs):return self.value
class Gmail:
 def __init__(self,fail=False):self.fail=fail;self.calls=[]
 def users(self):return self
 def getProfile(self,**kwargs):return Response({'emailAddress':'biuro.gamak@gmail.com'})
 def threads(self):return self
 def list(self,**kwargs):return Response({'threads':[{'id':'new-thread'}]})
 def get(self,**kwargs):
  self.calls.append(kwargs['id'])
  if self.fail:raise ConnectionError('token SECRET')
  thread=kwargs['id'];msg={'id':'new' if thread=='new-thread' else 'reply','thread_id':thread,'date':'2026-10-05T12:00:00+00:00','body':'Aktualizacja'}
  return Response({'messages':[msg]})

class RefreshTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.data=Path(self.tmp.name)
  atomic(self.data/'import-latest.json',{'path':'imports/old'})
  atomic(self.data/'imports/old/manifest.json',{'completed_at':'2026-10-05','topics':[{'id':'leba','thread_ids':['known-thread'],'query':'leba'}]})
  atomic(self.data/'imports/old/messages.json',[{'id':'old','thread_id':'known-thread','date':'2026-10-04T12:00:00+00:00'}])
  atomic(self.data/'pilot.json',{'projects':[{'id':'leba','name':'Łeba','thread_ids':['known-thread']}],'tasks':[]})
  atomic(self.data/'corrections.json',{'revision':3,'projects':{'leba':{'notes':'Moje ustalenia'}},'tasks':{},'history':[]})
 def tearDown(self):self.tmp.cleanup()
 def test_new_reply_new_thread_idempotency_and_corrections(self):
  api=Gmail()
  with patch('refresh_mail.mail_record',side_effect=lambda m:m):
   result=refresh_project(self.data,'leba',api)
   self.assertEqual(result['new_count'],2);self.assertIn('known-thread',api.calls)
   result=refresh_project(self.data,'leba',api);self.assertEqual(result['new_count'],0)
  state=Store(self.data).state();self.assertEqual(len(state['messages']),3)
  self.assertEqual(state['projects'][0]['notes'],'Moje ustalenia');self.assertEqual(state['revision'],3)
  self.assertEqual(len(state['projects'][0]['new_mail_ids']),2)
  self.assertIn('new-thread',state['projects'][0]['thread_ids'])
 def test_failure_keeps_original_snapshot(self):
  before=(self.data/'import-latest.json').read_bytes()
  with self.assertRaises(ConnectionError):refresh_project(self.data,'leba',Gmail(fail=True))
  self.assertEqual((self.data/'import-latest.json').read_bytes(),before)
  self.assertEqual(len(Store(self.data).messages),1)

if __name__=='__main__':unittest.main()
