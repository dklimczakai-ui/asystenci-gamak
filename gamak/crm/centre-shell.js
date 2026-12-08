/* Centrum realizacji w istniejącej nawigacji CRM, również przy otwieraniu pliku. */
window.crmCentreMixin = () => {
 const pending = new Map();
 let connection;
 return ({
  centreStarted: false,
  centreReady: false,
  centreView: 'overview',
  centreLabel: 'Centrum realizacji',
  centreActor: 'Daniel',
  centreError: '',
  centreModal: false,
  centreTimer: null,
  centreTaskCount: null,
  centreSummary: {projects:0,proposals:0,doneToday:0,people:[]},
  get centreOrigin() {
    return location.protocol === 'file:' || location.port === '8010' ? 'http://127.0.0.1:8011' : location.origin;
  },
  get centreUrl() { return this.centreOrigin + '/centrum.html?embedded=1'; },
  initCentre() {
    window.addEventListener('message', event => {
      const frame = this.$refs.centreFrame;
      if (!frame || event.source !== frame.contentWindow || event.origin !== this.centreOrigin) return;
      if (event.data?.type === 'gamak-crm-response') {
        const request=pending.get(event.data.id);
        if(request){pending.delete(event.data.id);clearTimeout(request.timer);event.data.error?request.reject(Error(event.data.error)):request.resolve(event.data);}
        return;
      }
      if (event.data?.type === 'gamak-centre-ready') {
        this.centreReady = true;
        this.centreError = '';
        clearTimeout(this.centreTimer);
        this.sendCentre({action:'theme',dark:this.darkMode});
        this.sendCentre({action:'person',person:this.centreActor});
        this.sendCentre({action:'navigate',view:this.centreView});
        this.sendLocalTasks();
      }
      if (event.data?.type === 'gamak-centre-view' && typeof event.data.label === 'string') {
        this.centreLabel = event.data.label;
        this.centreView = event.data.view;
        if (['Daniel','Basia','Wiesław','Paweł'].includes(event.data.person)) this.centreActor = event.data.person;
        if (Number.isInteger(event.data.openTaskCount)) this.centreTaskCount = event.data.openTaskCount;
        if(event.data.summary)this.centreSummary=event.data.summary;
      }
      if (event.data?.type === 'gamak-edit-local-task') {
        const task = this.tasks.find(t => t.id === event.data.id);
        if (task) this.editTask(task);
      }
      if (event.data?.type === 'gamak-refresh-local-tasks') this.loadAll();
      if (event.data?.type === 'gamak-centre-dialog') {
        this.centreModal = Boolean(event.data.open);
        document.body.classList.toggle('centre-modal-open', this.centreModal);
      }
    });
    this.$watch('darkMode', value => this.sendCentre({action:'theme',dark:value}));
    this.$watch('view', value => { if(value==='tasks') this.openTasks(); });
    this.centreStarted = true;
    this.centreTimer=setTimeout(()=>{if(!this.centreReady)this.centreError='Uruchom START_CENTRUM.cmd, a następnie połącz ponownie.';},7000);
  },
  async crmFetch(resource, options={}) {
    if(!this.centreReady){
      if(!connection)connection=new Promise((resolve,reject)=>{
        const started=Date.now();
        const timer=setInterval(()=>{
          if(this.centreReady){clearInterval(timer);resolve();}
          else if(Date.now()-started>12000){clearInterval(timer);reject(Error('Uruchom START_CENTRUM.cmd, aby pobrać dane CRM.'));}
        },100);
      });
      await connection;
    }
    const url=new URL(resource,'http://crm.local/crm/index.html');
    if(url.origin!=='http://crm.local')throw Error('Niedozwolony adres danych CRM.');
    const method=(options.method||'GET').toUpperCase(),id=crypto.randomUUID();
    const result=await new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>{pending.delete(id);reject(Error('Serwer CRM nie odpowiedział. Spróbuj ponownie.'));},method==='POST'?480000:30000);
      pending.set(id,{resolve,reject,timer});
      this.sendCentre({action:'crm-request',id,path:url.pathname+url.search,method});
    });
    return new Response(method==='HEAD'?null:result.text,{status:result.status,headers:result.headers});
  },
  openTasks() {
    this.openCentre('team');
    if(this.centreReady)this.sendCentre({action:'all-tasks'});
  },
  sendLocalTasks() {
    if(!this.centreReady)return;
    const statuses={pending:'Do zrobienia',in_progress:'W toku',waiting:'Czeka',done:'Zrobione'};
    const tasks=this.tasks.map(t=>({
      id:'local-crm:'+t.id,local_id:t.id,project:'local-crm',
      parent_id:t.parent_id?'local-crm:'+t.parent_id:'',
      context:this.deals.find(d=>d.id===t.dealId)?.name || this.contacts.find(c=>c.id===t.contactId)?.fullName || t.dealName || t.contactEmail || 'Zadanie CRM',
      title:t.title || 'Zadanie',owner:t.owner || '',due:t.dueDate || '',status:statuses[t.status] || 'Do zrobienia',note:t.notes || '',
      owners:TaskPeople.names(t),
      completed_at:t.completedAt || null,completed_by:t.completedBy || null,completed_owner:t.completedOwner ?? null,completed_owners:t.completedOwners ?? null
    }));
    this.sendCentre({action:'local-tasks',tasks:JSON.parse(JSON.stringify(tasks))});
  },
  sendCentre(payload) {
    this.$refs.centreFrame?.contentWindow?.postMessage({type:'gamak-centre-control',...payload},this.centreOrigin);
  },
  openCentre(section='overview') {
    this.view = 'realizations';
    this.centreView = section;
    if (!this.centreStarted) {
      this.centreStarted = true;
      this.centreTimer = setTimeout(() => {
        if (!this.centreReady) this.centreError = 'Uruchom START_CENTRUM.cmd z folderu CRM, a następnie kliknij „Połącz ponownie”.';
      },7000);
    } else if (this.centreReady) this.sendCentre({action:'navigate',view:section});
  },
  retryCentre() {
    connection=null;
    this.centreError = '';
    this.centreReady = false;
    this.$refs.centreFrame.src = this.centreUrl;
    clearTimeout(this.centreTimer);
    this.centreTimer = setTimeout(() => {
      if (!this.centreReady) this.centreError = 'Serwer lokalny nie odpowiada. Uruchom START_CENTRUM.cmd i spróbuj ponownie.';
    },7000);
  }
});
};
