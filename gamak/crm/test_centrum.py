"""Sprawdza zapis, konflikty oraz granice lokalnego API na izolowanych danych."""
import copy
import http.client
import json
import secrets
import tempfile
import threading
import unittest
from unittest.mock import patch
from pathlib import Path
from centrum_server import Store, Handler, ThreadingHTTPServer, atomic

class PilotTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  atomic(self.root/'pilot.json',{'projects':[{'id':'p','name':'Projekt','summary':'Źródło','status':'Do weryfikacji','stage':'Serwis'}],'tasks':[]})
  atomic(self.root/'import-latest.json',{'path':'imports/test'})
  atomic(self.root/'imports/test/messages.json',[{'id':'m','body':'Treść','subject':'Mail'}])
  self.store=Store(self.root)
 def tearDown(self):self.tmp.cleanup()
 def test_multiple_people_and_completion_snapshot(self):
  request=self.task();request['values']['owners']=['Basia','Paweł','Basia']
  result=self.store.mutate(request);task=self.store.state()['tasks'][0]
  self.assertEqual(task['owners'],['Basia','Paweł']);self.assertEqual(task['owner'],'Basia')
  request.update(id=result['id'],revision=1);request['values']['status']='Zrobione';self.store.mutate(request)
  task=Store(self.root).state()['tasks'][0];self.assertEqual(task['completed_owners'],['Basia','Paweł'])
  request['revision']=2;request['values']['owners']=['Daniel'];self.store.mutate(request)
  task=self.store.state()['tasks'][0];self.assertEqual(task['completed_owners'],['Basia','Paweł']);self.assertEqual(task['owners'],['Daniel'])
  for invalid in ['Basia',['Nieznany'],[{}]]:
   request['revision']=3;request['values']['owners']=invalid
   with self.assertRaises(ValueError):self.store.mutate(request)
  request['values']['owners']=[];self.store.mutate(request);self.assertEqual(self.store.state()['tasks'][0]['owner'],'')
 def test_split_atomic_persistent_and_conflict(self):
  request=self.task();request['subtasks']=[{'title':'Pierwszy krok','owner':'Daniel','due':'2026-10-10','status':'Do zrobienia'},{'title':'Drugi krok','owner':'Paweł','due':'','status':'Zrobione'}]
  result=self.store.mutate(request);state=Store(self.root).state()
  self.assertEqual(len(state['tasks']),3);self.assertEqual(len(result['child_ids']),2)
  children=[t for t in state['tasks'] if t.get('parent_id')==result['id']]
  self.assertEqual(len(children),2);self.assertEqual(children[0]['source_ids'],['m']);self.assertEqual(children[0]['project'],'p')
  self.assertEqual(children[1]['completed_by'],'Basia');self.assertEqual(state['tasks'][0]['status'],'Do zrobienia')
  with self.assertRaises(RuntimeError):self.store.mutate(request)
  self.assertEqual(len(self.store.state()['tasks']),3)
  request.update(id=result['id'],revision=1);request['subtasks'][1]['title']=''
  before=copy.deepcopy(self.store.changes)
  with self.assertRaises(ValueError):self.store.mutate(request)
  self.assertEqual(before,self.store.changes);self.assertEqual(len(Store(self.root).state()['tasks']),3)
  request['subtasks']=[];request['id']=children[0]['id'];request['values']['title']='Poprawiony krok'
  self.store.mutate(request)
  child=next(t for t in Store(self.root).state()['tasks'] if t['id']==children[0]['id'])
  self.assertEqual(child['parent_id'],result['id'])
 def task(self,revision=0):return {'revision':revision,'actor':'Basia','kind':'task','values':{'title':'Sprawdź serwis','project':'p','owner':'Paweł','status':'Do zrobienia','due':'2026-10-08','note':'','source_ids':['m'],'comments':[{'by':'Basia','text':'Sprawdzono','at':'2026-10-05'}]}}
 def test_persistence_conflict_audit_backup(self):
  req=self.task();saved=self.store.mutate(req)
  with self.assertRaises(RuntimeError):self.store.mutate(req)
  reopened=Store(self.root);self.assertEqual(reopened.state()['tasks'][0]['owner'],'Paweł')
  self.assertEqual(reopened.state()['history'][0]['actor'],'Basia')
  req.update(id=saved['id'],revision=1);req['values']['status']='Zrobione';reopened.mutate(req)
  self.assertTrue((self.root/'backups/corrections-r1.json').exists())
  self.assertEqual(json.loads((self.root/'pilot.json').read_text())['tasks'],[])
 def test_invalid_payloads_do_not_write(self):
  for field,value in [('source_ids','m'),('source_ids',['unknown']),('comments',{}),('comments',[{'by':'X','at':'today','text':'x'}]),('owner','X'),('due','2026-02-31')]:
   with self.subTest(field=field,value=value):
    req=self.task();req['values'][field]=value
    with self.assertRaises(ValueError):self.store.mutate(req)
    self.assertEqual(self.store.changes['revision'],0)
 def test_completion_is_a_transition_not_an_edit_timestamp(self):
  req=self.task();req['values']['status']='Zrobione'
  with patch('centrum_server.now',return_value='2026-10-05T23:30:00+00:00'):
   result=self.store.mutate(req)
  task=self.store.state()['tasks'][0]
  self.assertEqual(task['completed_by'],'Basia');self.assertEqual(task['completed_owner'],'Paweł')
  original=task['completed_at'];req.update(id=result['id'],revision=1,actor='Daniel')
  req['values']['note']='Dopisany komentarz';self.store.mutate(req)
  task=Store(self.root).state()['tasks'][0]
  self.assertEqual(task['completed_at'],original);self.assertEqual(task['completed_by'],'Basia')
  req['revision']=2;req['values']['status']='W toku';self.store.mutate(req)
  self.assertIsNone(self.store.state()['tasks'][0]['completed_at'])
  req['revision']=3;req['values']['status']='Zrobione';self.store.mutate(req)
  self.assertEqual(self.store.state()['tasks'][0]['completed_by'],'Daniel')
 def test_sync_single_flight_and_failure_preserves_changes(self):
  started=threading.Event();release=threading.Event()
  def fetcher(*args):started.set();release.wait(3);raise ValueError('SECRET')
  self.store.start_sync({'project':'p','actor':'Daniel'},fetcher=fetcher)
  self.assertTrue(started.wait(2))
  with self.assertRaises(RuntimeError):self.store.start_sync({'project':'p','actor':'Basia'},fetcher=fetcher)
  self.store.mutate(self.task());release.set()
  import time
  for _ in range(100):
   if not self.store.sync['running']:break
   time.sleep(.01)
  self.assertFalse(self.store.sync['running']);self.assertIn('error',self.store.sync)
  self.assertNotIn('SECRET',json.dumps(self.store.sync));self.assertEqual(len(self.store.state()['tasks']),1)
 def test_http_boundaries_and_valid_save(self):
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.store=self.store;server.csrf=secrets.token_urlsafe(32)
  thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  def request(method,path,body=None,headers=None):
   conn=http.client.HTTPConnection('127.0.0.1',server.server_port);conn.request(method,path,body=body,headers=headers or {})
   r=conn.getresponse();result=(r.status,r.read());conn.close();return result
  try:
   self.assertEqual(request('GET','/data/import-latest.json')[0],404)
   self.assertEqual(request('GET','/../data/pilot.json')[0],404)
   self.assertEqual(request('HEAD','/data/pilot.json')[0],404)
   self.assertEqual(request('GET','/projekty/autofirma/przetargi/reports/../../config/radar_profile.json')[0],404)
   self.assertEqual(request('HEAD','/dane/crm/kontakty-enriched.csv')[0],200)
   self.assertEqual(request('GET','/dane/crm/kontakty-enriched.csv')[0],200)
   self.assertEqual(request('GET','/api/radar/latest')[0],200)
   self.assertEqual(request('GET','/api/state',headers={'Host':'attacker.example'})[0],403)
   status,body=request('GET','/api/state');self.assertEqual(status,200);self.assertNotIn('body',json.loads(body)['messages'][0])
   payload=json.dumps(self.task());headers={'Content-Type':'application/json','X-CSRF-Token':server.csrf}
   with patch.object(Handler,'refresh_radar',lambda handler,parsed:handler.reply(200,{'ok':True})):
    self.assertEqual(request('POST','/api/radar/refresh?days=7')[0],403)
    self.assertEqual(request('POST','/api/radar/refresh?days=7',headers=dict(headers,Origin='null'))[0],403)
    self.assertEqual(request('POST','/api/radar/refresh?days=7',headers=headers)[0],200)
   self.assertEqual(request('POST','/api/change',payload,{'Content-Type':'application/json'})[0],403)
   self.assertEqual(request('POST','/api/change',payload,dict(headers,Origin='http://attacker.example'))[0],403)
   self.assertEqual(request('POST','/api/change',payload,headers)[0],200)
   self.assertEqual(request('POST','/api/change',payload,headers)[0],409)
  finally:server.shutdown();server.server_close();thread.join()

if __name__=='__main__':unittest.main()
