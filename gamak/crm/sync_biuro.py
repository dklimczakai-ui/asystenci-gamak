"""Lokalny import wskazanych tematów z biura. Wyłącznie odczyt Gmail."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
sys.path.insert(0,str(ROOT.parent/'scripts'))
from read_latest_gmail_sender import header, extract_text_body, parts

TOPICS=[
 ('koscian','Kościan','{Kościan Koscian Kościana kościański}'),
 ('zuromin','Żuromin','{Żuromin Zuromin Żuromina żuromiński}'),
 ('kamienna-gora','Kamienna Góra','{"Kamienna Góra" "Kamiennej Góry" "Kamienna Gora" "Kamiennej Górze"}'),
 ('leba','Łeba','{Łeba Leba Łeby Łebie}'),
 ('malbork','Malbork','{Malbork Malborka Malborku}'),
 ('zwolen','Zwoleń','{Zwoleń Zwolen Zwolenia Zwoleniu}'),
 ('muran','Murań / Muráň — nazwa do potwierdzenia','{Muran Muráň Murań Muráni Murani}'),
 ('nitra','Nitra — nazwa do potwierdzenia','{Nitra Nitry Nitre Nitrou Nitrze}'),
 ('lagow','Łagów','{Łagów Lagow Łagowa Łagowie}'),
 ('oswiecim-serwis','Oświęcim — serwis rolby','{Oświęcim Oswiecim Oświęcimia Oświęcimiu}'),
 ('sanok-serwis','Sanok — serwis rolby','{Sanok Sanoka Sanoku}')]

def now(): return datetime.now(timezone.utc).isoformat()
def save(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_suffix(path.suffix+'.tmp')
 tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
 os.replace(tmp,path)

def redact(text):
 text=re.sub(r'(?im)^.*\b(?:hasło|hasla|password|passwd|client_secret|access_token|refresh_token|api[_ -]?key|kod logowania|kod weryfikacyjny)\b.*$', '[Pominięto fragment dotyczący danych dostępowych]',text)
 return re.sub(r'\b(?:sk-[A-Za-z0-9_-]{20,}|AIza[A-Za-z0-9_-]{25,}|AKIA[A-Z0-9]{16}|ghp_[A-Za-z0-9]{25,})\b','[SEKRET POMINIĘTY]',text)

def service():
 token_dir=Path.home()/'.gmail-mcp'/'biuro'
 info=json.loads((token_dir/'credentials.json').read_text(encoding='utf-8'))
 if not {'client_id','client_secret'}.issubset(info):
  keys=json.loads((token_dir/'gcp-oauth.keys.json').read_text(encoding='utf-8'))
  client=keys.get('installed') or keys.get('web') or keys
  info.update(client_id=client['client_id'],client_secret=client['client_secret'])
  info.setdefault('token_uri',client.get('token_uri','https://oauth2.googleapis.com/token'))
 if 'token' not in info and 'access_token' in info: info['token']=info['access_token']
 if isinstance(info.get('scope'),str): info['scopes']=info['scope'].split()
 return build('gmail','v1',credentials=Credentials.from_authorized_user_info(info),cache_discovery=False)

def mail_record(m):
 text=redact(extract_text_body(m))
 attachments=[]
 for part in parts(m.get('payload',{})):
  if part.get('filename'):
   attachments.append({'name':redact(part['filename']),'mime':part.get('mimeType'),'size':part.get('body',{}).get('size',0),'attachment_id':part.get('body',{}).get('attachmentId')})
 return {'id':m['id'],'thread_id':m['threadId'],'date':datetime.fromtimestamp(int(m['internalDate'])/1000,timezone.utc).isoformat(),
  'from':redact(header(m,'From')),'to':redact(header(m,'To')),'cc':redact(header(m,'Cc')),
  'subject':redact(header(m,'Subject')),'body':text[:100000],'body_truncated':len(text)>100000,
  'attachments':attachments,'labels':m.get('labelIds',[]),
  'url':'https://mail.google.com/mail/u/?authuser=biuro.gamak%40gmail.com#all/'+m['threadId']}

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--after',default='2026/01/01');parser.add_argument('--project');args=parser.parse_args()
 if args.project:
  from refresh_mail import refresh_project
  print(json.dumps(refresh_project(DATA,args.project),ensure_ascii=False),flush=True)
  return
 api=service()
 profile=api.users().getProfile(userId='me').execute()
 if profile.get('emailAddress','').lower()!='biuro.gamak@gmail.com': raise ValueError('Podłączono inną skrzynkę niż biuro.gamak')
 stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
 dest=DATA/'imports'/stamp
 manifest={'account':'biuro.gamak@gmail.com','started_at':now(),'after':args.after,'topics':[],'complete':False,'read_only':True}
 all_ids=set()
 for key,name,terms in TOPICS:
  query=f'after:{args.after} -in:trash -in:spam -in:drafts {terms}'
  ids=[];page=None
  while True:
   response=api.users().threads().list(userId='me',q=query,maxResults=100,pageToken=page).execute(num_retries=3)
   ids.extend(t['id'] for t in response.get('threads',[]))
   page=response.get('nextPageToken')
   if not page:break
  ids=sorted(set(ids));all_ids.update(ids)
  manifest['topics'].append({'id':key,'name':name,'query':query,'thread_ids':ids,'matched_threads':len(ids)})
  print(key, 'matched_threads',len(ids),flush=True)
 save(dest/'manifest.json',manifest)
 cache=DATA/'mail-cache';cache.mkdir(parents=True,exist_ok=True)
 messages=[]
 for n,tid in enumerate(sorted(all_ids),1):
  raw=api.users().threads().get(userId='me',id=tid,format='full').execute(num_retries=3)
  records=[mail_record(m) for m in raw.get('messages',[]) if 'DRAFT' not in m.get('labelIds',[]) and 'TRASH' not in m.get('labelIds',[])]
  save(cache/(tid+'.json'),records);messages.extend(records)
  if n%20==0: print('Fetched',n,'/',len(all_ids),'threads',flush=True)
 messages=sorted({m['id']:m for m in messages}.values(),key=lambda m:m['date'],reverse=True)
 manifest.update(complete=True,completed_at=now(),thread_count=len(all_ids),message_count=len(messages))
 save(dest/'messages.json',messages);save(dest/'manifest.json',manifest)
 save(DATA/'import-latest.json',{'path':str(dest.relative_to(DATA)).replace('\\','/'),'completed_at':manifest['completed_at']})
 print('IMPORT_OK',len(all_ids),'threads',len(messages),'messages',str(dest),flush=True)

if __name__=='__main__':
 try:main()
 except Exception as exc:
  # Nie wypisujemy odpowiedzi OAuth, nagłówków ani treści sekretów.
  print('IMPORT_ERROR',type(exc).__name__,flush=True)
  raise SystemExit(1)
