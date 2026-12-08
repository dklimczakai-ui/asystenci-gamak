"""Uzupełnienie lokalnego importu o rozpoznane słowackie nazwy i dokumenty źródłowe."""
import json
import hashlib
import base64
from pathlib import Path
import fitz
from sync_biuro import DATA, service, save, mail_record, now, redact

def main():
 latest=json.loads((DATA/'import-latest.json').read_text())
 folder=DATA/latest['path']
 manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
 messages=json.loads((folder/'messages.json').read_text(encoding='utf-8'))
 known={m['thread_id'] for m in messages};api=service()
 queries={'zwolen':'{Zvolen Zvolene Zvolena}', 'nitra':'{"Velke Zaluzie" "Veľké Zálužie" "Velke Zaluze"}', 'muran':'{Muráň Muráni "Obec Muran"}'}
 for key,terms in queries.items():
  topic=next(t for t in manifest['topics'] if t['id']==key)
  query='after:2026/01/01 -in:trash -in:spam -in:drafts '+terms
  ids=[];page=None
  while True:
   r=api.users().threads().list(userId='me',q=query,maxResults=100,pageToken=page).execute(num_retries=3)
   ids.extend(t['id'] for t in r.get('threads',[]));page=r.get('nextPageToken')
   if not page:break
  topic['supplemental_query']=query;topic['thread_ids']=sorted(set(topic['thread_ids'])|set(ids));topic['matched_threads']=len(topic['thread_ids'])
  for tid in set(ids)-known:
   raw=api.users().threads().get(userId='me',id=tid,format='full').execute(num_retries=3)
   records=[mail_record(m) for m in raw.get('messages',[]) if not set(m.get('labelIds',[]))&{'DRAFT','TRASH'}]
   save(DATA/'mail-cache'/(tid+'.json'),records);messages.extend(records);known.add(tid)
  print(key,'threads',topic['matched_threads'],flush=True)
 # Pobieramy tylko wybrane PDF-y do weryfikacji; nie uruchamiamy załączników.
 ids={'1a0fcca7792f14f5','1a0fcc790680d590','1a0fce986b5fd999'}
 docs=[]
 for m in messages:
  if m['id'] not in ids:continue
  for a in m['attachments']:
   if not a.get('attachment_id') or not a['name'].lower().endswith('.pdf'):continue
   key=hashlib.sha256((m['id']+a['attachment_id']).encode()).hexdigest()[:24]
   target=DATA/'attachments'/(key+'.pdf');target.parent.mkdir(parents=True,exist_ok=True)
   if not target.exists():
    r=api.users().messages().attachments().get(userId='me',messageId=m['id'],id=a['attachment_id']).execute(num_retries=3)
    target.write_bytes(base64.urlsafe_b64decode(r['data']+'='*(-len(r['data'])%4)))
   with fitz.open(target) as pdf:
    text='\n'.join(page.get_text() for page in pdf);pages=len(pdf)
   docs.append({'id':key,'message_id':m['id'],'name':a['name'],'path':str(target.relative_to(DATA)).replace('\\','/'),'text':redact(text),'pages':pages})
 messages=sorted({m['id']:m for m in messages}.values(),key=lambda m:m['date'],reverse=True)
 manifest.update(supplemented_at=now(),thread_count=len(known),message_count=len(messages))
 save(folder/'messages.json',messages);save(folder/'manifest.json',manifest);save(DATA/'documents.json',docs)
 print('SUPPLEMENT_OK',len(known),'threads',len(messages),'messages',len(docs),'PDFs',flush=True)

if __name__=='__main__':
 try:main()
 except Exception as exc:
  print('SUPPLEMENT_ERROR',type(exc).__name__,flush=True);raise SystemExit(1)
