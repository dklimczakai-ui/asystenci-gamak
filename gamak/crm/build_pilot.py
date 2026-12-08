"""Buduje lokalny widok z przeczytanych źródeł; zachowuje korekty użytkownika."""
import json
from pathlib import Path
from centrum_server import atomic, STAGES

DATA=Path(__file__).resolve().parent/'data'
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def main():
 pointer=read(DATA/'import-latest.json')
 folder=DATA/pointer['path'];manifest=read(folder/'manifest.json')
 messages={m['id']:m for m in read(folder/'messages.json')}
 topics={t['id']:t for t in manifest['topics']}
 curated=read(DATA/'curation.json');projects=[];tasks=[]
 for entry in curated:
  p={k:v for k,v in entry.items() if k!='tasks'}
  assert p['stage'] in STAGES
  refs=list(dict.fromkeys(p['source_ids']+[s for t in entry['tasks'] for s in t['source_ids']]))
  assert all(s in messages for s in refs),p['id']
  threads=sorted(set(topics[p['id']]['thread_ids'])|{messages[s]['thread_id'] for s in refs})
  p.update(status='Do weryfikacji',owner='',due='',notes='',source_ids=refs,thread_ids=threads,
           last_mail=max(messages[s]['date'] for s in refs))
  projects.append(p)
  for t in entry['tasks']:
   tasks.append(dict(t,project=p['id'],owner='',due='',status='Propozycja',comments=[]))
 assert len({t['id'] for t in tasks})==len(tasks)
 info={k:manifest[k] for k in ('account','after','completed_at','thread_count','message_count')}
 info['completed_at']=manifest.get('supplemented_at',info['completed_at'])
 atomic(DATA/'pilot.json',{'version':1,'import':info,'projects':projects,'tasks':tasks})
 print(f"Gotowe: {len(projects)} projektów, {len(tasks)} propozycji zadań. Korekty zachowane.")
if __name__=='__main__':main()
