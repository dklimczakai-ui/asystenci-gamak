/* Wspólny formularz podzadań dla projektów i starszych zadań CRM. */
window.TaskPeople = {
 names(task){return Array.isArray(task?.owners)?task.owners:(task?.owner?[task.owner]:[])},
 mount(select,host,people,task){
  let extra=this.names(task).filter(name=>name!==select.value),expanded=extra.length>0;
  const draw=()=>{
   host.replaceChildren();host.className='task-people';
   const toggle=document.createElement('button');toggle.type='button';toggle.textContent=expanded?'Ukryj wybór osób':'+ Dodaj osobę';toggle.setAttribute('aria-expanded',String(expanded));toggle.onclick=()=>{expanded=!expanded;draw()};host.append(toggle);
   if(expanded){const choices=document.createElement('div');choices.className='people-choices';
    for(const name of people.filter(p=>p!==select.value)){const label=document.createElement('label'),input=document.createElement('input');input.type='checkbox';input.value=name;input.checked=extra.includes(name);input.onchange=()=>{extra=input.checked?[...extra,name]:extra.filter(p=>p!==name);draw()};label.append(input,document.createTextNode(name));choices.append(label)}host.append(choices);
   }
   const summary=document.createElement('small');summary.textContent='Odpowiadają: '+([...new Set([select.value,...extra].filter(Boolean))].join(', ')||'Nie przypisano');host.append(summary);
  };
  select.onchange=()=>{extra=extra.filter(p=>p!==select.value);draw()};draw();
  return {get:()=>[...new Set([select.value,...extra].filter(Boolean))]};
 }
};
window.TaskSplit = {
 mount(host, config) {
  host.replaceChildren();
  const el=(tag,text)=>{const node=document.createElement(tag);if(text)node.textContent=text;return node;};
  const button=(text,action)=>{const b=el('button',text);b.type='button';b.onclick=action;return b;};
  const children=config.children||[],drafts=[];
  if(config.parent)host.append(el('p','Zadanie główne: '+config.parent.title));
  if(children.length){
   host.append(el('h3',`Podzadania: ${children.filter(t=>['Zrobione','done'].includes(t.status)).length}/${children.length} zrobionych`));
   for(const child of children)host.append(button(`${child.title} · ${TaskPeople.names(child).join(', ')||'Nie przypisano'} · ${config.statusLabel?.(child.status)||child.status}`,()=>config.open(child)));
  }
  const list=el('div');list.className='split-drafts';
  const add=()=>{
   if(drafts.length>=30)return;
   const row=el('div');row.className='split-row';
   const field=(label,node)=>{const wrapper=el('label',label);wrapper.append(node);row.append(wrapper);return node;};
   const title=field('Podzadanie',el('input'));title.maxLength=180;title.placeholder='Co ma być zrobione?';title.dataset.splitTitle='';
   const owner=field('Odpowiada',el('select'));
   for(const name of ['',...config.people]){const option=el('option',name||'Nie przypisano');option.value=name;owner.append(option)}owner.value=config.defaults().owner||'';
   const peopleHost=el('div');row.append(peopleHost);const people=TaskPeople.mount(owner,peopleHost,config.people,config.defaults());
   const due=field('Termin',el('input'));due.type='date';due.value=config.defaults().due||'';
   const status=field('Status',el('select'));
   for(const [value,label] of config.statuses){const option=el('option',label);option.value=value;status.append(option)}status.value=config.defaultStatus;
   const draft={row,title,owner,people,due,status};drafts.push(draft);
   row.append(button('Usuń podzadanie',()=>{drafts.splice(drafts.indexOf(draft),1);row.remove()}));list.append(row);title.focus();
  };
  const toggle=button(children.length?'Dodaj podzadania':'Rozbij zadanie',()=>{if(!drafts.length){add();add()}else add()});toggle.dataset.splitAdd='';
  host.append(toggle,list,el('p','Podzadania zapiszą się razem z zadaniem. Każde ma własną osobę, termin i status. Zadanie główne zamykasz osobno.'));
  return {getDrafts(){return drafts.map(d=>{if(!d.title.value.trim()){d.title.focus();throw Error('Wpisz nazwę każdego podzadania albo usuń pusty wiersz.')}if(!d.due.checkValidity())throw Error('Sprawdź termin podzadania.');const owners=d.people.get();return {title:d.title.value.trim(),owner:owners[0]||'',owners,due:d.due.value,status:d.status.value}})}};
 }
};
