"""Lokalny pilotaż CRM: odczyt importu i trwały zapis korekt. Tylko loopback."""
from __future__ import annotations
import argparse
import copy
import json
import os
import secrets
import threading
import uuid
import re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from local_server import Handler as RadarHandler

ROOT=Path(__file__).resolve().parent
PEOPLE=['Daniel','Basia','Wiesław','Paweł']
STATUSES=['Do weryfikacji','Aktywne','Czeka','Zakończone','Poza zakresem']
TASK_STATUSES=['Propozycja','Do zrobienia','W toku','Czeka','Zrobione','Odrzucone']
STAGES=['Do ustalenia','Przetarg','Umowa','Dokumentacja','Zakupy','Realizacja','Serwis','Odbiór','Rozliczenie','Gwarancja']

def now():return datetime.now(timezone.utc).isoformat()
def assign_people(task,previous=None):
 if 'owners' in task:owners=task['owners']
 elif previous and task.get('owner','')==previous.get('owner',''):owners=previous.get('owners',[task['owner']] if task.get('owner') else [])
 else:owners=[task['owner']] if task.get('owner') else []
 if not isinstance(owners,list) or len(owners)>len(PEOPLE) or any(not isinstance(p,str) or p not in PEOPLE for p in owners):raise ValueError('Niepoprawne osoby zadania.')
 task['owners']=list(dict.fromkeys(owners));task['owner']=task['owners'][0] if task['owners'] else ''
def atomic(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_suffix(path.suffix+'.tmp')
 tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
 os.replace(tmp,path)
def read(path,default=None):
 return json.loads(path.read_text(encoding='utf-8')) if path.exists() else copy.deepcopy(default)

class Store:
 def __init__(self,data):
  self.data=Path(data);self.lock=threading.Lock()
  self.seed=read(self.data/'pilot.json')
  if not self.seed:raise ValueError('Brak pilot.json; najpierw przygotuj import.')
  self.path=self.data/'corrections.json'
  self.changes=read(self.path,{'revision':0,'projects':{},'tasks':{},'history':[]})
  self.sync={'running':False};self.reload_import()
  self.documents={d['id']:d for d in read(self.data/'documents.json',[])}
 def reload_import(self):
  manifest=read(self.data/'import-latest.json')
  self.messages={m['id']:m for m in read(self.data/manifest['path']/'messages.json')}
  self.manifest=read(self.data/manifest['path']/'manifest.json',{})
 def start_sync(self,request,fetcher=None):
  if not isinstance(request,dict) or request.get('actor') not in PEOPLE:raise ValueError('Wybierz autora wpisu.')
  key=request.get('project')
  with self.lock:
   if key not in {p['id'] for p in self.seed['projects']}:raise ValueError('Nieznany projekt.')
   if self.sync.get('running'):raise RuntimeError('Pobieranie już trwa. Poczekaj na wynik.')
   self.sync={'running':True,'project':key,'started_at':now(),'actor':request['actor']}
  def worker():
   try:
    if fetcher is None:
     from refresh_mail import refresh_project
     result=refresh_project(self.data,key)
    else:result=fetcher(self.data,key)
    with self.lock:
     self.reload_import();self.sync={**self.sync,**result,'running':False,'finished_at':now()}
   except Exception:
    # Błędy OAuth mogą zawierać dane dostępowe. Do UI trafia wyłącznie stały komunikat.
    with self.lock:self.sync={**self.sync,'running':False,'finished_at':now(),'error':'Nie pobrano poczty. Sprawdź połączenie z internetem i dostęp Gmail biura. Dotychczasowe dane zachowano.'}
  thread=threading.Thread(target=worker,daemon=True);thread.start()
  return {'ok':True,'project':key}
 def state(self):
  out=copy.deepcopy(self.seed)
  out['projects']=[dict(p,**self.changes['projects'].get(p['id'],{})) for p in out['projects']]
  topics={t['id']:t for t in self.manifest.get('topics',[])}
  for p in out['projects']:
   t=topics.get(p['id'],{})
   p['thread_ids']=sorted(set(p.get('thread_ids',[]))|set(t.get('thread_ids',[])))
   p['mail_checked_at']=t.get('last_checked_at')
   p['new_mail_ids']=t.get('review_ids',[])
  out['mail_sync']=copy.deepcopy(self.sync)
  if 'import' in out:out['import']['message_count']=len(self.messages)
  tasks={t['id']:t for t in out.get('tasks',[])}
  for key,patch in self.changes['tasks'].items():tasks[key]={**tasks.get(key,{}),**patch}
  out.update(tasks=list(tasks.values()),revision=self.changes['revision'],history=self.changes['history'][-150:],people=PEOPLE)
  out['messages']=[{k:v for k,v in m.items() if k not in ('body','labels')} for m in self.messages.values()]
  out['documents']=[{k:v for k,v in d.items() if k not in ('text','path')} for d in self.documents.values()]
  return out
 def mutate(self,request):
  with self.lock:
   if not isinstance(request,dict):raise ValueError('Niepoprawne dane żądania.')
   if request.get('revision')!=self.changes['revision']:raise RuntimeError('Dane zmieniono w innej karcie. Odśwież i ponów zapis.')
   actor=request.get('actor')
   if actor not in PEOPLE:raise ValueError('Wybierz autora wpisu.')
   kind=request.get('kind');patch=copy.deepcopy(request.get('values',{}));key=request.get('id')
   if key is not None and not isinstance(key,str):raise ValueError('Niepoprawny identyfikator.')
   if not isinstance(patch,dict):raise ValueError('Niepoprawne dane.')
   current=self.state()
   subtasks=copy.deepcopy(request.get('subtasks',[]))
   if not isinstance(subtasks,list) or len(subtasks)>30 or (subtasks and kind!='task'):raise ValueError('Niepoprawne podzadania.')
   for child in subtasks:
    if not isinstance(child,dict) or set(child)-{'title','owner','owners','due','status'} or not {'title','owner','due','status'}<=set(child):raise ValueError('Niepoprawne podzadanie.')
    if any(not isinstance(v,str) for k,v in child.items() if k!='owners') or not child['title'].strip() or len(child['title'])>180:raise ValueError('Podaj nazwę podzadania (do 180 znaków).')
    assign_people(child)
    if child['owner'] not in PEOPLE+[''] or child['status'] not in TASK_STATUSES:raise ValueError('Niepoprawna osoba lub status podzadania.')
    if child['due']:
     try:datetime.strptime(child['due'],'%Y-%m-%d')
     except ValueError:raise ValueError('Niepoprawny termin podzadania.')
   if kind=='project':
    if key not in {p['id'] for p in current['projects']}:raise ValueError('Nieznany projekt.')
    allowed={'name','owner','due','status','stage','next','notes'}
    if patch.get('status') not in STATUSES or patch.get('stage') not in STAGES:raise ValueError('Niepoprawny etap lub status.')
    if not isinstance(patch.get('name'),str) or not patch['name'].strip():raise ValueError('Podaj nazwę projektu.')
    section='projects'
   elif kind=='task':
    allowed={'id','title','project','owner','owners','due','status','note','source_ids','comments'}
    assign_people(patch,next((t for t in current['tasks'] if t['id']==key),None))
    if patch.get('project') not in {p['id'] for p in current['projects']}:raise ValueError('Nieznany projekt zadania.')
    if patch.get('status') not in TASK_STATUSES:raise ValueError('Niepoprawny status zadania.')
    if not str(patch.get('title','')).strip():raise ValueError('Podaj tytuł.')
    if key and key not in {t['id'] for t in current['tasks']}:raise ValueError('Nieznane zadanie.')
    key=key or 'manual-'+uuid.uuid4().hex
    patch['id']=key
    refs=patch.get('source_ids',[]);comments=patch.get('comments',[])
    if not isinstance(refs,list) or len(refs)>100 or any(not isinstance(s,str) for s in refs):raise ValueError('Niepoprawne źródła.')
    if not isinstance(comments,list) or len(comments)>500:raise ValueError('Niepoprawne komentarze.')
    for c in comments:
     if not isinstance(c,dict) or set(c)!={'by','text','at'} or c['by'] not in PEOPLE or any(not isinstance(c[k],str) or len(c[k])>20000 for k in c):raise ValueError('Niepoprawny komentarz.')
    for source in refs:
     if source not in self.messages:raise ValueError('Nieznana wiadomość źródłowa.')
    section='tasks'
   else:raise ValueError('Nieznana operacja.')
   if set(patch)-allowed:raise ValueError('Nieobsługiwane pola.')
   if patch.get('owner','') not in PEOPLE+['']:raise ValueError('Nieznana osoba.')
   if any(not isinstance(v,str) or len(v)>20000 for k,v in patch.items() if k not in ('source_ids','comments','owners')):raise ValueError('Niepoprawny typ lub długość pola.')
   if patch.get('due'):
    try:datetime.strptime(patch['due'],'%Y-%m-%d')
    except ValueError:raise ValueError('Niepoprawny termin.')
   updated=copy.deepcopy(self.changes)
   before=next((r for r in current[section] if r['id']==key),{})
   if kind=='task':
    parent=next((t for t in current['tasks'] if t['id']==before.get('parent_id')),None)
    children=[t for t in current['tasks'] if t.get('parent_id')==key]
    if (parent and parent['project']!=patch['project']) or (children and before['project']!=patch['project']):raise ValueError('Zadanie i jego podzadania muszą pozostać w tym samym projekcie.')
    if patch['status']=='Zrobione':
     # Edycja komentarza/odpowiedzialnego nie zmienia daty zakończenia.
     if before.get('status')!='Zrobione':patch.update(completed_at=now(),completed_by=actor,completed_owner=patch.get('owner',''),completed_owners=patch['owners'])
    else:patch.update(completed_at=None,completed_by=None,completed_owner=None,completed_owners=None)
   updated[section][key]={**updated[section].get(key,{}),**patch,'updated_at':now(),'updated_by':actor}
   updated['revision']+=1
   updated['history'].append({'at':now(),'actor':actor,'kind':kind,'id':key,'before':before,'after':updated[section][key]})
   child_ids=[]
   for child in subtasks:
    child_id='manual-'+uuid.uuid4().hex;child_ids.append(child_id)
    values={**child,'id':child_id,'parent_id':key,'project':patch['project'],'note':'','source_ids':patch.get('source_ids',[]),'comments':[],'updated_at':now(),'updated_by':actor}
    if child['status']=='Zrobione':values.update(completed_at=now(),completed_by=actor,completed_owner=child['owner'],completed_owners=child['owners'])
    updated['tasks'][child_id]=values
    updated['history'].append({'at':now(),'actor':actor,'kind':'task','id':child_id,'before':{},'after':values})
   if self.path.exists():
    atomic(self.data/'backups'/f"corrections-r{self.changes['revision']}.json",self.changes)
   atomic(self.path,updated);self.changes=updated
   return {'ok':True,'id':key,'revision':updated['revision'],'child_ids':child_ids}

class Handler(RadarHandler):
 def log_message(self,*args):pass
 def json_response(self,status,data):return self.reply(status,data)
 def resource_path(self):
  path=urlparse(self.path).path
  fixed={'/dane/crm/kontakty-enriched.csv','/dane/crm/kontakty.csv','/projekty/autofirma/przetargi/data/notices_2026.jsonl','/assets/gamak-logo.png'}
  if path not in fixed and not re.fullmatch(r'/projekty/autofirma/przetargi/reports/bzp_radar_[A-Za-z0-9_-]+\.json',path):return None
  candidate=(ROOT.parent/path.lstrip('/')).resolve()
  return candidate if candidate.is_relative_to(ROOT.parent.resolve()) and candidate.is_file() else None
 def send_resource(self,path):
  content=path.read_bytes()
  kind='text/csv; charset=utf-8' if path.suffix=='.csv' else 'image/png' if path.suffix=='.png' else 'application/json; charset=utf-8'
  self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(content)))
  self.send_header('Last-Modified',self.date_time_string(path.stat().st_mtime));self.send_header('Cache-Control','no-store')
  self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.end_headers()
  if self.command!='HEAD':self.wfile.write(content)
 def do_HEAD(self):
  if not self.valid_host():return self.reply(403,{'error':'Niedozwolony host.'})
  resource=self.resource_path()
  if resource:return self.send_resource(resource)
  return self.reply(404,{'error':'Nie znaleziono.'})
 def valid_host(self):
  return self.headers.get('Host','') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
 def reply(self,status,data,kind='application/json; charset=utf-8'):
  content=json.dumps(data,ensure_ascii=False).encode() if kind.startswith('application/json') else data
  self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(content)))
  self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('Referrer-Policy','no-referrer')
  embedded=urlparse(self.path).path=='/centrum.html' and parse_qs(urlparse(self.path).query).get('embedded')==['1']
  if embedded:self.send_header('Content-Security-Policy',"frame-ancestors 'self' file: http://127.0.0.1:8010 http://localhost:8010")
  else:self.send_header('X-Frame-Options','DENY')
  self.end_headers()
  if self.command!='HEAD':self.wfile.write(content)
 def do_GET(self):
  if not self.valid_host():return self.reply(403,{'error':'Niedozwolony host.'})
  route=urlparse(self.path)
  if route.path in ('/task-split.js','/task-split.css'):
   kind='application/javascript; charset=utf-8' if route.path.endswith('.js') else 'text/css; charset=utf-8'
   return self.reply(200,(ROOT/route.path.lstrip('/')).read_bytes(),kind)
  resource=self.resource_path()
  if resource:return self.send_resource(resource)
  if route.path=='/api/radar/latest':return self.radar_latest()
  if route.path=='/api/state':
   with self.server.store.lock:state=self.server.store.state()
   state['csrf']=self.server.csrf
   return self.reply(200,state)
  if route.path=='/api/message':
   key=parse_qs(route.query).get('id',[''])[0]
   record=self.server.store.messages.get(key)
   return self.reply(200,record) if record else self.reply(404,{'error':'Brak wiadomości.'})
  if route.path=='/api/document':
   key=parse_qs(route.query).get('id',[''])[0]
   doc=self.server.store.documents.get(key)
   if not doc:return self.reply(404,{'error':'Brak dokumentu.'})
   path=(self.server.store.data/doc['path']).resolve()
   if not path.is_relative_to((self.server.store.data/'attachments').resolve()) or path.suffix!='.pdf':return self.reply(404,{'error':'Brak dokumentu.'})
   return self.reply(200,path.read_bytes(),'application/pdf')
  if route.path=='/api/health':return self.reply(200,{'mode':'local_pilot','version':2,'syncing':self.server.store.sync.get('running',False),'pid':os.getpid(),'at':now()})
  allowed={'/':'index.html','/centrum.html':'centrum.html','/centrum.js':'centrum.js','/centrum.css':'centrum.css','/style.css':'style.css','/centrum-embedded.css':'centrum-embedded.css','/index.html':'index.html','/app.js':'app.js','/centre-shell.js':'centre-shell.js'}
  if route.path not in allowed:return self.reply(404,{'error':'Nie znaleziono.'})
  filename=allowed[route.path];kind='text/html; charset=utf-8' if filename.endswith('.html') else 'text/css; charset=utf-8' if filename.endswith('.css') else 'application/javascript; charset=utf-8'
  return self.reply(200,(ROOT/filename).read_bytes(),kind)
 def do_POST(self):
  if not self.valid_host():return self.reply(403,{'error':'Niedozwolony host.'})
  origin=self.headers.get('Origin')
  if origin and origin!=f"http://{self.headers['Host']}":return self.reply(403,{'error':'Niedozwolone źródło.'})
  if self.headers.get('X-CSRF-Token')!=self.server.csrf:return self.reply(403,{'error':'Odśwież stronę.'})
  route=urlparse(self.path)
  radar_actions={'/api/radar/refresh':self.refresh_radar,'/api/tenders/refresh':self.refresh_tenders,'/api/tenders/pfu-probe':self.pfu_probe}
  if route.path in radar_actions:
   try:return radar_actions[route.path](route)
   except (ValueError,TypeError):return self.reply(400,{'error':'Niepoprawne parametry pobierania.'})
   except Exception:return self.reply(500,{'error':'Nie udało się pobrać przetargów. Spróbuj ponownie.'})
  if self.path not in ('/api/change','/api/mail-sync'):return self.reply(404,{'error':'Nie znaleziono.'})
  try:
   if not self.headers.get('Content-Type','').startswith('application/json'):raise ValueError('Wymagany JSON.')
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<100000:raise ValueError('Niepoprawny rozmiar danych.')
   data=json.loads(self.rfile.read(size))
   if self.path=='/api/mail-sync':return self.reply(202,self.server.store.start_sync(data))
   self.reply(200,self.server.store.mutate(data))
  except RuntimeError as exc:self.reply(409,{'error':str(exc)})
  except (ValueError,TypeError,KeyError) as exc:self.reply(400,{'error':str(exc)})
  except Exception:self.reply(500,{'error':'Nie udało się zapisać. Dotychczasowy zapis pozostaje w pliku.'})

def main():
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8011);p.add_argument('--data',type=Path,default=ROOT/'data');a=p.parse_args()
 server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
 server.store=Store(a.data);server.csrf=secrets.token_urlsafe(32)
 print(f'Centrum GAMAK: http://127.0.0.1:{a.port}/',flush=True)
 server.serve_forever()
if __name__=='__main__':main()
