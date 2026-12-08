"""Odczytuje pocztę jednego projektu; publikuje kompletną migawkę atomowo."""
import json
import uuid
from pathlib import Path
from sync_biuro import service, mail_record, now, save

def read(path):return json.loads(path.read_text(encoding='utf-8'))

def refresh_project(data,project_id,api=None):
 data=Path(data)
 pointer=read(data/'import-latest.json');folder=data/pointer['path']
 manifest=read(folder/'manifest.json');messages={m['id']:m for m in read(folder/'messages.json')}
 topic=next((t for t in manifest['topics'] if t['id']==project_id),None)
 if not topic:raise ValueError('Nieznany projekt.')
 api=api or service()
 if api.users().getProfile(userId='me').execute().get('emailAddress','').lower()!='biuro.gamak@gmail.com':raise ValueError('Nieprawidłowa skrzynka.')
 ids=set(topic['thread_ids'])
 # Znane wątki odczytujemy ponownie nawet gdy odpowiedź nie zawiera nazwy miasta.
 for query in dict.fromkeys(filter(None,[topic.get('query'),topic.get('supplemental_query')])):
  page=None
  while True:
   response=api.users().threads().list(userId='me',q=query,maxResults=100,pageToken=page).execute(num_retries=2)
   ids.update(t['id'] for t in response.get('threads',[]));page=response.get('nextPageToken')
   if not page:break
 fetched={}
 for tid in sorted(ids):
  try:raw=api.users().threads().get(userId='me',id=tid,format='full').execute(num_retries=2)
  except Exception as exc:
   if getattr(getattr(exc,'resp',None),'status',None)==404:continue
   raise
  for m in raw.get('messages',[]):
   if not set(m.get('labelIds',[]))&{'DRAFT','TRASH','SPAM'}:fetched[m['id']]=mail_record(m)
 stamp=now();new_ids=sorted(set(fetched)-set(messages),key=lambda key:fetched[key]['date'],reverse=True)
 messages.update(fetched)
 topic.update(thread_ids=sorted(ids),matched_threads=len(ids),last_checked_at=stamp,last_new_ids=new_ids)
 # Zachowujemy nieprzejrzane nowe wiadomości również po odświeżeniu bez nowych trafień.
 topic['review_ids']=list(dict.fromkeys(new_ids+topic.get('review_ids',[])))
 manifest.update(last_refresh_at=stamp,message_count=len(messages),thread_count=len({m['thread_id'] for m in messages.values()}))
 dest=data/'imports'/('refresh-'+uuid.uuid4().hex)
 save(dest/'messages.json',sorted(messages.values(),key=lambda m:m['date'],reverse=True))
 save(dest/'manifest.json',manifest)
 # Jedyny punkt publikacji: awaria wcześniej pozostawia stary import w całości.
 save(data/'import-latest.json',{'path':str(dest.relative_to(data)).replace('\\','/'),'completed_at':manifest['completed_at']})
 return {'project':project_id,'checked_at':stamp,'new_ids':new_ids,'new_count':len(new_ids),'checked_threads':len(ids)}
