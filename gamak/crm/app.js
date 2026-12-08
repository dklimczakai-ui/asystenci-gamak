// =============================================================
// GAMAK CRM v0.2 — app.js
// IndexedDB + Alpine.js
// V0.2 features:
// - Activity timeline + linked records (tabs in modals)
// - Multi-pipeline (lodowiska/padel/nawierzchnie/rolby)
// - Saved views, Bulk actions, Inline editing
// - Custom fields, Reports (Chart.js), Documents
// - Keyboard shortcuts
// =============================================================

const DB_NAME = 'gamak-crm';
const DB_VERSION = 4;

// ---- IndexedDB wrapper ----
const DB = {
  db: null,
  async open() {
    return new Promise((resolve, reject) => {
      const req = indexedDB.open(DB_NAME, DB_VERSION);
      // Timeout — jeśli open nie kończy w 10s, mamy blokadę (inna karta z DB v1?)
      const timeoutId = setTimeout(() => {
        reject(new Error('IndexedDB.open() timeout 10s — prawdopodobnie inna karta CRM blokuje migrację. Zamknij wszystkie karty CRM i odśwież.'));
      }, 10000);
      req.onerror = () => { clearTimeout(timeoutId); reject(req.error); };
      req.onsuccess = () => { clearTimeout(timeoutId); this.db = req.result; resolve(this.db); };
      req.onblocked = () => {
        clearTimeout(timeoutId);
        reject(new Error('IndexedDB BLOCKED — masz inną kartę CRM otwartą ze starszą wersją bazy danych. Zamknij wszystkie karty CRM i odśwież.'));
      };
      req.onupgradeneeded = (e) => {
        const db = e.target.result;
        const old = e.oldVersion;
        // V1 stores
        if (!db.objectStoreNames.contains('contacts')) {
          const s = db.createObjectStore('contacts', { keyPath: 'id' });
          s.createIndex('email', 'email', { unique: false });
          s.createIndex('category', 'category', { unique: false });
          s.createIndex('company', 'company', { unique: false });
          s.createIndex('lastSeen', 'lastSeen', { unique: false });
        }
        if (!db.objectStoreNames.contains('companies')) {
          const s = db.createObjectStore('companies', { keyPath: 'id' });
          s.createIndex('name', 'name', { unique: false });
          s.createIndex('type', 'type', { unique: false });
        }
        if (!db.objectStoreNames.contains('deals')) {
          const s = db.createObjectStore('deals', { keyPath: 'id' });
          s.createIndex('stage', 'stage', { unique: false });
          s.createIndex('status', 'status', { unique: false });
          s.createIndex('dueDate', 'dueDate', { unique: false });
          s.createIndex('pipelineId', 'pipelineId', { unique: false });
        }
        if (!db.objectStoreNames.contains('tasks')) {
          const s = db.createObjectStore('tasks', { keyPath: 'id' });
          s.createIndex('status', 'status', { unique: false });
          s.createIndex('dueDate', 'dueDate', { unique: false });
        }
        if (!db.objectStoreNames.contains('activities')) {
          const s = db.createObjectStore('activities', { keyPath: 'id' });
          s.createIndex('contactId', 'contactId', { unique: false });
          s.createIndex('dealId', 'dealId', { unique: false });
          s.createIndex('date', 'date', { unique: false });
        }
        if (!db.objectStoreNames.contains('settings')) {
          db.createObjectStore('settings', { keyPath: 'key' });
        }
        // V2 stores
        if (!db.objectStoreNames.contains('pipelines')) {
          db.createObjectStore('pipelines', { keyPath: 'id' });
        }
        if (!db.objectStoreNames.contains('savedViews')) {
          db.createObjectStore('savedViews', { keyPath: 'id' });
        }
        if (!db.objectStoreNames.contains('customFields')) {
          const s = db.createObjectStore('customFields', { keyPath: 'id' });
          s.createIndex('entity', 'entity', { unique: false });
        }
        if (!db.objectStoreNames.contains('signals')) {
          const s = db.createObjectStore('signals', { keyPath: 'id' });
          s.createIndex('status', 'status', { unique: false });
          s.createIndex('priority', 'priority', { unique: false });
          s.createIndex('createdAt', 'createdAt', { unique: false });
        }
        if (!db.objectStoreNames.contains('tenders')) {
          const s = db.createObjectStore('tenders', { keyPath: 'id' });
          s.createIndex('objectId', 'objectId', { unique: false });
          s.createIndex('score', 'score', { unique: false });
          s.createIndex('publicationDate', 'publicationDate', { unique: false });
          s.createIndex('submittingOffersDate', 'submittingOffersDate', { unique: false });
          s.createIndex('crmStatus', 'crmStatus', { unique: false });
        }
      };
    });
  },
  tx(stores, mode = 'readonly') { return this.db.transaction(stores, mode); },
  async getAll(store) {
    return new Promise((resolve, reject) => {
      const r = this.tx(store).objectStore(store).getAll();
      r.onsuccess = () => resolve(r.result);
      r.onerror = () => reject(r.error);
    });
  },
  async get(store, key) {
    return new Promise((resolve, reject) => {
      const r = this.tx(store).objectStore(store).get(key);
      r.onsuccess = () => resolve(r.result);
      r.onerror = () => reject(r.error);
    });
  },
  async put(store, value) {
    return new Promise((resolve, reject) => {
      const t = this.tx(store, 'readwrite');
      // Deep-clone to strip Alpine.js reactive Proxies
      const cleaned = JSON.parse(JSON.stringify(value));
      const r = t.objectStore(store).put(cleaned);
      r.onsuccess = () => resolve(cleaned);
      r.onerror = () => reject(r.error);
    });
  },
  async delete(store, key) {
    return new Promise((resolve, reject) => {
      const t = this.tx(store, 'readwrite');
      const r = t.objectStore(store).delete(key);
      r.onsuccess = () => resolve();
      r.onerror = () => reject(r.error);
    });
  },
  async clear(store) {
    return new Promise((resolve, reject) => {
      const t = this.tx(store, 'readwrite');
      const r = t.objectStore(store).clear();
      r.onsuccess = () => resolve();
      r.onerror = () => reject(r.error);
    });
  },
  async bulkPut(store, items) {
    return new Promise((resolve, reject) => {
      const t = this.tx(store, 'readwrite');
      const os = t.objectStore(store);
      // Deep-clone via JSON to strip Alpine.js reactive Proxies
      // (structuredClone can't handle Proxy-wrapped arrays from Alpine)
      const cleaned = JSON.parse(JSON.stringify(items));
      for (const it of cleaned) os.put(it);
      t.oncomplete = () => resolve(cleaned.length);
      t.onerror = () => reject(t.error);
    });
  }
};

// ---- Helpers ----
function uuid() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
    const r = Math.random() * 16 | 0; return (c === 'x' ? r : (r & 0x3 | 0x8)).toString(16);
  });
}
function nowISO() { return new Date().toISOString(); }
function parseCSV(text) {
  const rows = [];
  let row = [], field = '', inQuotes = false, i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') { field += '"'; i += 2; continue; }
        inQuotes = false; i++; continue;
      }
      field += ch; i++; continue;
    }
    if (ch === '"') { inQuotes = true; i++; continue; }
    if (ch === ',') { row.push(field); field = ''; i++; continue; }
    if (ch === '\r') { i++; continue; }
    if (ch === '\n') { row.push(field); rows.push(row); row = []; field = ''; i++; continue; }
    field += ch; i++;
  }
  if (field.length > 0 || row.length > 0) { row.push(field); rows.push(row); }
  return rows;
}
function csvEscape(v) {
  if (v === null || v === undefined) return '';
  const s = String(v);
  if (/[",\n;]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
  return s;
}

// ---- Default pipelines GAMAK ----
const DEFAULT_PIPELINES = [
  {
    id: 'lodowiska', name: 'Lodowiska', icon: '🏒', order: 1,
    stages: [
      { id: 'lead', name: 'Lead', color: '#94a3b8' },
      { id: 'qualified', name: 'Qualified', color: '#60a5fa' },
      { id: 'site_visit', name: 'Wizyta na obiekcie', color: '#a78bfa' },
      { id: 'pfu', name: 'PFU / Specyfikacja', color: '#f59e0b' },
      { id: 'offer', name: 'Oferta złożona', color: '#fb923c' },
      { id: 'negotiation', name: 'Negocjacje', color: '#fbbf24' },
      { id: 'tender_announced', name: 'Przetarg ogłoszony', color: '#06b6d4' },
      { id: 'won', name: 'Wygrany ✅', color: '#10b981' },
      { id: 'lost', name: 'Przegrany ❌', color: '#ef4444' },
    ]
  },
  {
    id: 'padel', name: 'Padel Raze', icon: '🎾', order: 2,
    stages: [
      { id: 'lead', name: 'Lead', color: '#94a3b8' },
      { id: 'qualified', name: 'Qualified', color: '#60a5fa' },
      { id: 'site_visit', name: 'Wizyta', color: '#a78bfa' },
      { id: 'spec', name: 'Specyfikacja kortu', color: '#f59e0b' },
      { id: 'offer', name: 'Oferta', color: '#fb923c' },
      { id: 'order', name: 'Zamówienie', color: '#fbbf24' },
      { id: 'shipping', name: 'Wysyłka/Montaż', color: '#06b6d4' },
      { id: 'won', name: 'Zrealizowane ✅', color: '#10b981' },
      { id: 'lost', name: 'Przegrany ❌', color: '#ef4444' },
    ]
  },
  {
    id: 'nawierzchnie', name: 'Nawierzchnie', icon: '🏟', order: 3,
    stages: [
      { id: 'lead', name: 'Lead', color: '#94a3b8' },
      { id: 'qualified', name: 'Qualified', color: '#60a5fa' },
      { id: 'sample_sent', name: 'Próbki wysłane', color: '#a78bfa' },
      { id: 'offer', name: 'Oferta', color: '#fb923c' },
      { id: 'tender', name: 'Przetarg', color: '#06b6d4' },
      { id: 'won', name: 'Wygrany ✅', color: '#10b981' },
      { id: 'lost', name: 'Przegrany ❌', color: '#ef4444' },
    ]
  },
  {
    id: 'rolby', name: 'Rolby Engo', icon: '🚜', order: 4,
    stages: [
      { id: 'lead', name: 'Lead', color: '#94a3b8' },
      { id: 'qualified', name: 'Qualified', color: '#60a5fa' },
      { id: 'demo', name: 'Demo / Wizyta', color: '#a78bfa' },
      { id: 'offer', name: 'Oferta', color: '#fb923c' },
      { id: 'tender', name: 'Przetarg', color: '#06b6d4' },
      { id: 'won', name: 'Wygrany ✅', color: '#10b981' },
      { id: 'lost', name: 'Przegrany ❌', color: '#ef4444' },
    ]
  },
  {
    id: 'inne', name: 'Inne', icon: '📦', order: 5,
    stages: [
      { id: 'lead', name: 'Lead', color: '#94a3b8' },
      { id: 'qualified', name: 'Qualified', color: '#60a5fa' },
      { id: 'offer', name: 'Oferta', color: '#fb923c' },
      { id: 'won', name: 'Wygrany ✅', color: '#10b981' },
      { id: 'lost', name: 'Przegrany ❌', color: '#ef4444' },
    ]
  },
];

// ---- Activity types ----
const ACTIVITY_TYPES = [
  { id: 'note', name: 'Notatka', icon: '📝', color: 'bg-slate-100 text-slate-700' },
  { id: 'call', name: 'Telefon', icon: '📞', color: 'bg-blue-100 text-blue-800' },
  { id: 'email', name: 'Email', icon: '✉️', color: 'bg-emerald-100 text-emerald-800' },
  { id: 'meeting', name: 'Spotkanie', icon: '🤝', color: 'bg-purple-100 text-purple-800' },
  { id: 'visit', name: 'Wizyta', icon: '🚗', color: 'bg-amber-100 text-amber-800' },
  { id: 'tender', name: 'Przetarg', icon: '📋', color: 'bg-cyan-100 text-cyan-800' },
];

// ---- Alpine component ----
function app() {
  let localTaskSplit,localTaskPeople;
  let companyContactSource,companyContactIndex;
  return {
    ...window.crmCentreMixin(),
    // === STATE ===
    ready: false,
    loadingMsg: 'Ładuję bazę danych...',
    view: 'dashboard',
    contacts: [],
    companies: [],
    deals: [],
    tasks: [],
    activities: [],
    signals: [],
    tenders: [],
    pipelines: [],
    savedViews: [],
    customFields: [],
    activePipelineId: 'lodowiska',
    modal: null,
    modalTab: 'info',
    editing: {},
    editingActivity: null,
    toast: { visible: false, msg: '', type: 'ok' },
    showShortcutsHelp: false,
    activityTypes: ACTIVITY_TYPES,
    darkMode: false,

    // search & filters
    globalSearch: '',
    contactsFilter: { search: '', category: '', status: '', tag: '' },
    contactsSort: { field: 'msgCount', dir: 'desc' },
    contactsPage: 1,
    contactsPerPage: 50,
    tasksFilter: 'pending',
    companiesSearch: '',
    tendersFilter: { search: '', segment: '', surface: '', status: '', minScore: 55, published: '', deadline: '', deadlineFrom: '', deadlineTo: '' },
    tendersSort: { field: 'publicationDate', dir: 'desc' },
    draggedDealId: null,
    pipelineMissingActionOnly: false,
    tendersRefreshing: false,
    tendersRefreshMsg: '',

    // bulk + inline
    selected: [],  // array of contact ids (for bulk)
    inlineEdit: null,  // { id, field }
    inlineValue: '',

    dataConnectionError: '',

    // === INIT ===
    async init() {
      console.log('[CRM] init() START');
      this.initCentre();
      try {
        console.log('[CRM] DB.open()...');
        await DB.open();
        console.log('[CRM] DB.open() OK');
        this.loadingMsg = 'Inicjalizacja...';
        await this.ensureDefaults();
        this.loadingMsg = 'Wczytuję dane...';
        await this.loadAll();
        console.log('[CRM] loadAll() OK, contacts:', this.contacts.length);

        // Sprawdź czy enriched CSV jest nowszy niż last-import → auto-aktualizuj
        let enrichedHeaders = null;
        try {
          const head = await this.crmFetch('../dane/crm/kontakty-enriched.csv', { method: 'HEAD' });
          if (head.ok) enrichedHeaders = head.headers;
        } catch (e) { this.dataConnectionError = e.message; }

        const lastImport = await DB.get('settings', 'lastImportEnriched');
        const enrichedMtime = enrichedHeaders?.get('last-modified') || null;
        const needsImport = enrichedHeaders && (!lastImport || lastImport.value !== enrichedMtime);

        if (needsImport) {
          this.loadingMsg = 'Wczytuję kontakty i firmy...';
          console.log('[CRM] Auto-import enriched (newer file detected)');
          try {
            await this.fetchAndImportEnriched();
            await DB.put('settings', { key: 'lastImportEnriched', value: enrichedMtime, at: nowISO() });
            console.log('[CRM] Enriched import OK, contacts:', this.contacts.length);
          } catch (e) {
            console.warn('[CRM] Enriched import FAIL, fallback do raw CSV:', e.message);
            // Fallback: raw CSV jeśli enriched failed
            const initFlag = await DB.get('settings', 'initialized');
            if (!initFlag) {
              try { await this.importDefaultCSV(true); } catch (e2) { /* noop */ }
              await DB.put('settings', { key: 'initialized', value: true, at: nowISO() });
            }
          }
        } else if (this.contacts.length === 0) {
          // Pierwszy raz, brak enriched (offline/file://) → import raw
          this.loadingMsg = 'Auto-import kontaktów...';
          try { await this.importDefaultCSV(true); } catch (e) { /* noop */ }
          await DB.put('settings', { key: 'initialized', value: true, at: nowISO() });
        }

        await this.ensureContactCompanies();

        if (this.tenders.length === 0) {
          this.loadingMsg = 'Auto-import przetargów...';
          try { await this.importDefaultTenders(true); } catch (e) { this.dataConnectionError = e.message; }
        }

        // Przy każdym starcie dołącz najnowszy raport radaru, jeśli jeszcze go nie ma
        // w lokalnym IndexedDB. Zachowuje ręczne statusy, notatki i utworzone deale.
        try { await this.importLatestRadarReport(); } catch (e) { /* CRM może działać bez lokalnego API */ }

        const dm = await DB.get('settings', 'darkMode');
        // v0.3: default = dark (Linear/Vercel DNA). Light mode tylko jeśli user świadomie wybrał.
        this.toggleDarkMode(dm?.value !== undefined ? dm.value : true);

        this.setupKeyboardShortcuts();
        this.ready = true;
        console.log('[CRM] init() DONE, ready=true, contacts=', this.contacts.length);

        // v0.3: auto-init Dashboard charts if it's the default view
        if (this.view === 'dashboard') this.initDashboard();
      } catch (e) {
        console.error('[CRM] init() FATAL:', e);
        this.loadingMsg = '❌ ' + e.message;
        setTimeout(() => { this.ready = true; this.showToast(e.message, 'error'); }, 5000);
      }
    },

    async fetchAndImportEnriched() {
      const r = await this.crmFetch('../dane/crm/kontakty-enriched.csv');
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const text = await r.text();
      await this.processCSVText(text);
    },

    async ensureDefaults() {
      // Pipelines
      const pipelines = await DB.getAll('pipelines');
      if (pipelines.length === 0) {
        for (const p of DEFAULT_PIPELINES) await DB.put('pipelines', p);
      }
      const signals = await DB.getAll('signals');
      if (signals.length === 0) {
        const samples = [
          {
            id: uuid(),
            source: 'MAIL',
            kind: 'lead',
            priority: 'ACTION',
            status: 'new',
            title: 'Nowe zapytanie ofertowe',
            summary: 'Sygnał testowy: klient pyta o ofertę i wymaga następnego kroku w CRM.',
            contactEmail: '',
            companyName: '',
            suggestedTaskTitle: 'Sprawdź zapytanie i przygotuj odpowiedź',
            suggestedDealName: 'Nowe zapytanie z maila',
            createdAt: nowISO(),
          },
          {
            id: uuid(),
            source: 'CLOUDCSO',
            kind: 'followup',
            priority: 'INFO',
            status: 'new',
            title: 'Brak follow-upu po ofercie',
            summary: 'Sygnał testowy: temat sprzedażowy nie ma następnego zadania.',
            contactEmail: '',
            companyName: '',
            suggestedTaskTitle: 'Wykonaj follow-up po ofercie',
            suggestedDealName: '',
            createdAt: nowISO(),
          },
        ];
        for (const s of samples) await DB.put('signals', s);
      }
    },

    async loadAll() {
      [this.contacts, this.companies, this.deals, this.tasks, this.activities, this.signals, this.tenders, this.pipelines, this.savedViews, this.customFields] = await Promise.all([
        DB.getAll('contacts'),
        DB.getAll('companies'),
        DB.getAll('deals'),
        DB.getAll('tasks'),
        DB.getAll('activities'),
        DB.getAll('signals'),
        DB.getAll('tenders'),
        DB.getAll('pipelines'),
        DB.getAll('savedViews'),
        DB.getAll('customFields'),
      ]);
      this.pipelines.sort((a, b) => (a.order || 0) - (b.order || 0));
      this.tenders.sort((a, b) => (new Date(b.publicationDate || 0)) - (new Date(a.publicationDate || 0)) || (b.score || 0) - (a.score || 0));
      this.sendLocalTasks();
    },

    showToast(msg, type = 'ok') {
      this.toast = { visible: true, msg, type };
      setTimeout(() => this.toast.visible = false, 3500);
    },

    // === UI HELPERS ===
    formatDate(d) {
      if (!d) return '';
      try {
        const parsed = this.parseDateOnly(d);
        if (parsed) return parsed.toLocaleDateString('pl-PL', { day: '2-digit', month: '2-digit', year: 'numeric' });
        return new Date(d).toLocaleDateString('pl-PL', { day: '2-digit', month: '2-digit', year: 'numeric' });
      } catch { return d; }
    },
    formatDateTime(d) {
      if (!d) return '';
      try {
        return new Date(d).toLocaleString('pl-PL', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
      } catch { return d; }
    },
    formatCurrency(n) {
      if (!n) return '0 zł';
      return new Intl.NumberFormat('pl-PL', { style: 'currency', currency: 'PLN', maximumFractionDigits: 0 }).format(n);
    },
    daysUntil(dueDate) {
      const due = this.parseDateOnly(dueDate);
      if (!due) return null;
      return this.diffDaysFromToday(due);
    },
    daysUntilLabel(dueDate) {
      const d = this.daysUntil(dueDate);
      if (d === null) return '';
      if (d < 0) return `${-d}d po terminie`;
      if (d === 0) return 'dziś';
      if (d === 1) return 'jutro';
      return `za ${d}d`;
    },
    daysSince(date) {
      const then = this.parseDateOnly(date);
      if (!then) return null;
      return -this.diffDaysFromToday(then);
    },
    parseDateOnly(value) {
      if (!value) return null;
      if (value instanceof Date && !Number.isNaN(value.getTime())) {
        return new Date(value.getFullYear(), value.getMonth(), value.getDate());
      }
      const raw = String(value).trim();
      if (!raw) return null;
      const iso = raw.match(/^(\d{4})-(\d{2})-(\d{2})/);
      if (iso) return new Date(Number(iso[1]), Number(iso[2]) - 1, Number(iso[3]));
      const pl = raw.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})/);
      if (pl) return new Date(Number(pl[3]), Number(pl[2]) - 1, Number(pl[1]));
      const parsed = new Date(raw);
      if (Number.isNaN(parsed.getTime())) return null;
      return new Date(parsed.getFullYear(), parsed.getMonth(), parsed.getDate());
    },
    dateOnlyTime(value) {
      const d = this.parseDateOnly(value);
      return d ? d.getTime() : null;
    },
    diffDaysFromToday(date) {
      const today = new Date();
      const t = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
      return Math.round((date.getTime() - t) / 86400000);
    },
    timeAgo(date) {
      if (!date) return '';
      const sec = Math.floor((Date.now() - new Date(date).getTime()) / 1000);
      if (sec < 60) return 'przed chwilą';
      if (sec < 3600) return `${Math.floor(sec / 60)} min temu`;
      if (sec < 86400) return `${Math.floor(sec / 3600)} h temu`;
      if (sec < 2592000) return `${Math.floor(sec / 86400)} dni temu`;
      return this.formatDate(date);
    },
    categoryColor(cat) {
      switch (cat) {
        case 'B2B': return 'bg-blue-100 text-blue-800';
        case 'JST': return 'bg-purple-100 text-purple-800';
        case 'JST-jednostka': return 'bg-purple-50 text-purple-700';
        case 'edu': return 'bg-emerald-100 text-emerald-800';
        case 'NGO': return 'bg-amber-100 text-amber-800';
        case 'private': return 'bg-slate-100 text-slate-700';
        case 'system': return 'bg-red-50 text-red-600';
        case 'system-przetargi': return 'bg-red-100 text-red-700';
        case 'B2B-asia': return 'bg-cyan-100 text-cyan-800';
        case 'dostawca': return 'bg-orange-100 text-orange-800';
        default: return 'bg-slate-100 text-slate-600';
      }
    },
    priorityColor(p) {
      if (p === 'high') return 'bg-red-100 text-red-700';
      if (p === 'low') return 'bg-slate-100 text-slate-600';
      return 'bg-amber-100 text-amber-700';
    },
    activityTypeMeta(type) {
      return ACTIVITY_TYPES.find(t => t.id === type) || ACTIVITY_TYPES[0];
    },

    // === COMPUTED ===
    get filteredContacts() {
      let arr = this.contacts;
      const f = this.contactsFilter;
      if (f.category) arr = arr.filter(c => c.category === f.category);
      if (f.status) arr = arr.filter(c => c.status === f.status);
      if (f.tag) {
        const t = f.tag.toLowerCase();
        arr = arr.filter(c => (c.tags || []).some(x => x.toLowerCase().includes(t)));
      }
      if (f.search) {
        const q = f.search.toLowerCase();
        arr = arr.filter(c =>
          (c.fullName || '').toLowerCase().includes(q) ||
          (c.email || '').toLowerCase().includes(q) ||
          (c.company || '').toLowerCase().includes(q) ||
          (c.position || '').toLowerCase().includes(q) ||
          ((c.phones || []).join(' ').toLowerCase().includes(q)) ||
          (c.location || '').toLowerCase().includes(q)
        );
      }
      const { field, dir } = this.contactsSort;
      arr = [...arr].sort((a, b) => {
        let av = a[field], bv = b[field];
        if (av === undefined || av === null) av = '';
        if (bv === undefined || bv === null) bv = '';
        if (typeof av === 'string') av = av.toLowerCase();
        if (typeof bv === 'string') bv = bv.toLowerCase();
        if (av < bv) return dir === 'asc' ? -1 : 1;
        if (av > bv) return dir === 'asc' ? 1 : -1;
        return 0;
      });
      return arr;
    },
    get pagedContacts() {
      const start = (this.contactsPage - 1) * this.contactsPerPage;
      return this.filteredContacts.slice(start, start + this.contactsPerPage);
    },
    get contactsTotalPages() {
      return Math.max(1, Math.ceil(this.filteredContacts.length / this.contactsPerPage));
    },
    get filteredCompanies() {
      const q = (this.companiesSearch || '').toLowerCase();
      if (!q) return [...this.companies].sort((a, b) => (a.name || '').localeCompare(b.name || ''));
      return this.companies.filter(c =>
        (c.name || '').toLowerCase().includes(q) ||
        (c.region || '').toLowerCase().includes(q) ||
        (c.notes || '').toLowerCase().includes(q)
      ).sort((a, b) => (a.name || '').localeCompare(b.name || ''));
    },
    get filteredTasks() {
      const f = this.tasksFilter;
      let arr = this.tasks;
      if (f === 'pending') arr = arr.filter(t => t.status !== 'done');
      else if (f === 'done') arr = arr.filter(t => t.status === 'done');
      arr = arr.map(t => ({
        ...t,
        contactName: t.contactId ? (this.contacts.find(c => c.id === t.contactId)?.fullName || '') : (t.contactEmail || ''),
        dealName: t.dealId ? (this.deals.find(d => d.id === t.dealId)?.name || '') : '',
      }));
      arr.sort((a, b) => {
        if (a.status === 'done' && b.status !== 'done') return 1;
        if (a.status !== 'done' && b.status === 'done') return -1;
        if (!a.dueDate && b.dueDate) return 1;
        if (a.dueDate && !b.dueDate) return -1;
        if (!a.dueDate && !b.dueDate) return 0;
        return new Date(a.dueDate) - new Date(b.dueDate);
      });
      return arr;
    },
    get urgentTasks() {
      const now = new Date(); now.setHours(0, 0, 0, 0);
      const horizon = new Date(now.getTime() + 7 * 86400000);
      return this.tasks
        .filter(t => t.status !== 'done' && t.dueDate)
        .map(t => ({
          ...t,
          contactName: t.contactId ? (this.contacts.find(c => c.id === t.contactId)?.fullName || '') : (t.contactEmail || ''),
          daysLeft: this.daysUntil(t.dueDate),
        }))
        .filter(t => new Date(t.dueDate) <= horizon)
        .sort((a, b) => new Date(a.dueDate) - new Date(b.dueDate));
    },
    get nextActions() {
      const priorityRank = { high: 0, med: 1, low: 2 };
      return this.tasks
        .filter(t => t.status !== 'done')
        .map(t => {
          const contact = t.contactId ? this.contacts.find(c => c.id === t.contactId) : null;
          const deal = t.dealId ? this.deals.find(d => d.id === t.dealId) : null;
          return {
            ...t,
            contactName: contact?.fullName || contact?.email || t.contactEmail || '',
            dealName: deal?.name || '',
            companyName: deal?.companyName || contact?.company || '',
            daysLeft: this.daysUntil(t.dueDate),
          };
        })
        .sort((a, b) => {
          const ad = a.dueDate ? new Date(a.dueDate).getTime() : Number.MAX_SAFE_INTEGER;
          const bd = b.dueDate ? new Date(b.dueDate).getTime() : Number.MAX_SAFE_INTEGER;
          if (ad !== bd) return ad - bd;
          return (priorityRank[a.priority] ?? 1) - (priorityRank[b.priority] ?? 1);
        });
    },
    get topRecentContacts() {
      return [...this.contacts]
        .filter(c => c.lastSeen)
        .sort((a, b) => new Date(b.lastSeen) - new Date(a.lastSeen))
        .slice(0, 10);
    },
    get winRate() {
      const won = this.deals.filter(d => d.status === 'won').length;
      const lost = this.deals.filter(d => d.status === 'lost').length;
      const total = won + lost;
      if (total === 0) return 0;
      return Math.round(won / total * 100);
    },

    // === PIPELINE LOGIC ===
    get activePipeline() {
      return this.pipelines.find(p => p.id === this.activePipelineId) || this.pipelines[0];
    },
    get activeStages() { return this.activePipeline?.stages || []; },
    get openDealsInActivePipeline() {
      const pid = this.activePipelineId;
      return this.deals.filter(d => {
        if (d.pipelineId && d.pipelineId !== pid) return false;
        if (!d.pipelineId && pid !== 'lodowiska') return false;
        return d.status === 'open' || !d.status;
      });
    },
    get dealsMissingNextActionCount() {
      return this.openDealsInActivePipeline.filter(d => !this.nextTaskForDeal(d.id)).length;
    },
    get overdueTasks() {
      return this.nextActions.filter(t => t.daysLeft !== null && t.daysLeft < 0);
    },
    get todayTasks() {
      return this.nextActions.filter(t => t.daysLeft === 0);
    },
    get nextDueTasks() {
      return this.nextActions.filter(t => t.daysLeft !== null && t.daysLeft > 0 && t.daysLeft <= 7);
    },
    get dealsMissingNextAction() {
      return this.openDealsInActivePipeline.filter(d => !this.nextTaskForDeal(d.id));
    },
    get upcomingDeals() {
      return this.openDealsInActivePipeline
        .filter(d => d.dueDate && this.daysUntil(d.dueDate) !== null && this.daysUntil(d.dueDate) <= 14)
        .sort((a, b) => new Date(a.dueDate) - new Date(b.dueDate));
    },
    get priorityContacts() {
      return this.contacts
        .map(c => this.scoreContact(c))
        .filter(x => x.score > 0)
        .sort((a, b) => b.score - a.score)
        .slice(0, 12);
    },
    get pendingSignals() {
      const rank = { URGENT: 0, ACTION: 1, INFO: 2, NOISE: 3 };
      return this.signals
        .filter(s => s.status !== 'done' && s.status !== 'dismissed')
        .sort((a, b) => (rank[a.priority] ?? 2) - (rank[b.priority] ?? 2) || new Date(b.createdAt) - new Date(a.createdAt));
    },
    get tenderSegments() {
      const labels = new Set();
      this.tenders.forEach(t => (t.matched_segments || []).forEach(s => labels.add(s.label)));
      return [...labels].sort();
    },
    get filteredTenders() {
      const f = this.tendersFilter;
      const q = (f.search || '').toLowerCase().trim();
      const deadlineFrom = this.dateOnlyTime(f.deadlineFrom);
      const deadlineTo = this.dateOnlyTime(f.deadlineTo);
      return this.tenders
        .filter(t => {
          const hay = [
            t.orderObject,
            t.organizationName,
            t.organizationCity,
            t.noticeNumber,
            t.bzpNumber,
            (t.matched_segments || []).map(s => s.label).join(' '),
          ].join(' ').toLowerCase();
          if (q && !hay.includes(q)) return false;
          if (f.segment && !(t.matched_segments || []).some(s => s.label === f.segment)) return false;
          if (f.surface && this.tenderSurfaceStatus(t) !== f.surface) return false;
          if (f.status && (t.crmStatus || 'new') !== f.status) return false;
          if (Number(f.minScore || 0) && (t.score || 0) < Number(f.minScore)) return false;
          if (f.published) {
            const age = this.daysSince(t.publicationDate);
            if (age === null) return false;
            if (f.published === 'today' && age !== 0) return false;
            if (f.published === '7' && (age < 0 || age > 7)) return false;
            if (f.published === '30' && (age < 0 || age > 30)) return false;
          }
          const deadlineTime = this.dateOnlyTime(t.submittingOffersDate);
          if (deadlineFrom !== null && (deadlineTime === null || deadlineTime < deadlineFrom)) return false;
          if (deadlineTo !== null && (deadlineTime === null || deadlineTime > deadlineTo)) return false;
          if (f.deadline) {
            const left = this.tenderDaysLeft(t);
            if (f.deadline === 'missing') return left === null;
            if (left === null || Number.isNaN(left)) return false;
            if (f.deadline === 'open' && left < 0) return false;
            if (f.deadline === 'today' && left !== 0) return false;
            if (f.deadline === 'tomorrow' && left !== 1) return false;
            if (f.deadline === '7' && (left < 0 || left > 7)) return false;
            if (f.deadline === '14' && (left < 0 || left > 14)) return false;
            if (f.deadline === 'expired' && left >= 0) return false;
          }
          return true;
        })
        .sort((a, b) => this.compareTenders(a, b));
    },
    get tenderStats() {
      const all = this.tenders;
      return {
        total: all.length,
        urgent: all.filter(t => (t.score || 0) >= 80).length,
        active: all.filter(t => ['new', 'review', 'deal_created'].includes(t.crmStatus || 'new')).length,
        excluded: all.filter(t => this.tenderSurfaceStatus(t) === 'excluded').length,
      };
    },
    tenderReportKey(t) {
      return String(t.objectId || t.noticeNumber || t.bzpNumber || t.tenderId || t.id || '');
    },
    tenderWasReported(t) {
      return Boolean(t.reportedAt || t.lastReportedAt || t.reportBatchId);
    },
    tenderSurfaceStatus(t) {
      const flags = t.surface?.flags || [];
      if (flags.some(x => x.status === 'excluded')) return 'excluded';
      if (flags.some(x => x.status === 'preferred')) return 'preferred';
      if (flags.some(x => x.status === 'caution')) return 'caution';
      return 'unknown';
    },
    tenderNeedsPfu(t) {
      if (t.pfuScan?.scan?.status) return ['caution', 'unknown'].includes(t.pfuScan.scan.status);
      if (t.pfuReview?.status) return t.pfuReview.status === 'needed';
      const surface = this.tenderSurfaceStatus(t);
      const segments = (t.matched_segments || []).map(s => s.id);
      return ['unknown', 'caution'].includes(surface) && ((t.score || 0) >= 55 || segments.some(id => ['pfu_i_projektuj_wybuduj', 'nawierzchnie_sportowe', 'orlik_i_boisko', 'padel'].includes(id)));
    },
    tenderPfuLabel(t) {
      if (t.pfuScan?.scan?.label) return t.pfuScan.scan.label;
      if (t.pfuReview?.label) return t.pfuReview.label;
      return this.tenderNeedsPfu(t) ? 'PFU/SWZ do sprawdzenia' : 'Nie trzeba';
    },
    tenderPfuReason(t) {
      if (t.pfuScan?.scan?.reason) return t.pfuScan.scan.reason;
      if (t.pfuReview?.reason) return t.pfuReview.reason;
      return this.tenderNeedsPfu(t) ? 'Brak jasnej technologii nawierzchni w ogłoszeniu.' : '';
    },
    tenderPfuColor(t) {
      const status = t.pfuScan?.scan?.status || t.pfuReview?.status || (this.tenderNeedsPfu(t) ? 'needed' : 'not_needed');
      if (status === 'excluded') return 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-200';
      if (status === 'preferred') return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200';
      if (status === 'needed' || status === 'caution' || status === 'unknown') return 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200';
      return 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200';
    },
    tenderProcedureUrl(t) {
      if (t.procedureUrl) return t.procedureUrl;
      if (t.tenderId) return `https://ezamowienia.gov.pl/mp-client/search/list/${t.tenderId}`;
      return '';
    },
    tenderNoticeUrl(t) {
      if (t.noticeDetailsUrl) return t.noticeDetailsUrl;
      if (t.objectId) return `https://ezamowienia.gov.pl/mo-client-board/bzp/notice-details/id/${t.objectId}`;
      return '';
    },
    compareTenders(a, b) {
      const field = this.tendersSort.field;
      const dir = this.tendersSort.dir === 'asc' ? 1 : -1;
      const num = (v, fallback = 0) => {
        const n = Number(v);
        return Number.isFinite(n) ? n : fallback;
      };
      const ts = (v, fallback) => v ? new Date(v).getTime() || fallback : fallback;
      const dayTs = (v, fallback) => {
        const d = this.dateOnlyTime(v);
        return d === null ? fallback : d;
      };
      let av;
      let bv;
      if (field === 'score') {
        av = num(a.score);
        bv = num(b.score);
      } else if (field === 'publicationDate') {
        av = dayTs(a.publicationDate, 0);
        bv = dayTs(b.publicationDate, 0);
      } else if (field === 'submittingOffersDate') {
        const missingDeadlineFallback = dir === 1 ? Number.POSITIVE_INFINITY : Number.NEGATIVE_INFINITY;
        av = dayTs(a.submittingOffersDate, missingDeadlineFallback);
        bv = dayTs(b.submittingOffersDate, missingDeadlineFallback);
        if (this.tendersSort.dir === 'asc') {
          const aLeft = this.tenderDaysLeft(a);
          const bLeft = this.tenderDaysLeft(b);
          if (aLeft !== bLeft) {
            const aRank = aLeft === null ? 3 : aLeft < 0 ? 2 : 1;
            const bRank = bLeft === null ? 3 : bLeft < 0 ? 2 : 1;
            if (aRank !== bRank) return aRank - bRank;
          }
        }
      } else if (field === 'organizationName') {
        return String(a.organizationName || '').localeCompare(String(b.organizationName || ''), 'pl') * dir;
      } else {
        av = String(a.orderObject || '');
        bv = String(b.orderObject || '');
        return av.localeCompare(bv, 'pl') * dir;
      }
      if (av === bv) return (ts(b.publicationDate, 0) - ts(a.publicationDate, 0));
      return (av - bv) * dir;
    },
    setTenderSort(field, defaultDir = 'desc', toggle = true) {
      let dir = defaultDir;
      if (toggle && this.tendersSort.field === field && this.tendersSort.dir === defaultDir) {
        dir = defaultDir === 'asc' ? 'desc' : 'asc';
      }
      this.tendersSort = { field, dir };
    },
    tenderSortMark(field) {
      if (this.tendersSort.field !== field) return '↕';
      return this.tendersSort.dir === 'asc' ? '↑' : '↓';
    },
    tenderSortLabel() {
      const labels = {
        score: 'Score',
        publicationDate: 'Publikacja',
        submittingOffersDate: 'Termin ofert',
        organizationName: 'Zamawiający',
        orderObject: 'Przetarg',
      };
      return `${labels[this.tendersSort.field] || this.tendersSort.field} ${this.tendersSort.dir === 'asc' ? 'rosnąco' : 'malejąco'}`;
    },
    tenderDaysLeft(t) {
      return this.daysUntil(t?.submittingOffersDate);
    },
    tenderDaysLeftLabel(t) {
      const left = this.tenderDaysLeft(t);
      if (left === null) return '';
      if (left < 0) return 'po terminie';
      if (left === 0) return 'dzisiaj';
      if (left === 1) return 'jutro';
      return `${left} dni`;
    },
    resetTendersFilter() {
      this.tendersFilter = { search: '', segment: '', surface: '', status: '', minScore: 55, published: '', deadline: '', deadlineFrom: '', deadlineTo: '' };
      this.tendersSort = { field: 'publicationDate', dir: 'desc' };
    },
    showAllTenders() {
      this.tendersFilter = { search: '', segment: '', surface: '', status: '', minScore: 0, published: '', deadline: '', deadlineFrom: '', deadlineTo: '' };
      this.tendersSort = { field: 'publicationDate', dir: 'desc' };
    },
    tenderSurfaceLabel(t) {
      const status = this.tenderSurfaceStatus(t);
      if (status === 'excluded') return 'Inna nawierzchnia';
      if (status === 'preferred') return 'Polipropylen/modułowa';
      if (status === 'caution') return 'Sprawdzić nawierzchnię';
      return 'Brak danych';
    },
    tenderSurfaceColor(t) {
      const status = this.tenderSurfaceStatus(t);
      if (status === 'excluded') return 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-200';
      if (status === 'preferred') return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200';
      if (status === 'caution') return 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200';
      return 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200';
    },
    tenderStatusColor(status) {
      const s = status || 'new';
      if (s === 'deal_created') return 'bg-brand-100 text-brand-800 dark:bg-brand-900/40 dark:text-brand-200';
      if (s === 'rejected') return 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-200';
      if (s === 'watch') return 'bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-200';
      if (s === 'review') return 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-200';
      return 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200';
    },
    tenderStatusLabel(status) {
      return {
        new: 'Nowy',
        review: 'Sprawdzić',
        watch: 'Obserwuj',
        rejected: 'Odrzucony',
        deal_created: 'Deal w CRM',
      }[status || 'new'] || status;
    },
    tenderSegmentLabels(t) {
      return (t.matched_segments || []).map(s => s.label).join(', ') || 'brak';
    },
    tenderSystemType(t) {
      const text = [
        t.orderObject,
        this.tenderSegmentLabels(t),
        this.tenderSurfaceLabel(t),
        t.pfuScan?.scan?.label,
        t.pfuScan?.scan?.reason,
      ].join(' ').toLowerCase();
      if (text.includes('lodowisk')) {
        if (text.includes('mobiln') || text.includes('moduł') || text.includes('modul')) return 'lodowisko mobilne/modułowe';
        if (text.includes('zadaszon')) return 'zadaszone lodowisko';
        if (text.includes('kryt')) return 'kryte lodowisko';
        if (text.includes('modernizacja')) return 'modernizacja lodowiska';
        return 'lodowisko';
      }
      if (text.includes('padel') || text.includes('padl')) return 'kort do padla';
      if (text.includes('orlik')) return 'Orlik / kompleks boisk';
      if (text.includes('boisk')) return 'boisko / nawierzchnia sportowa';
      if (text.includes('nawierzch')) return 'nawierzchnia sportowa';
      if (text.includes('rentale') || text.includes('wyposaż') || text.includes('wyposaz') || text.includes('łyż') || text.includes('lyz')) return 'wyposażenie / rentale sportowe';
      return 'do weryfikacji';
    },
    tenderDecisionLabel(t) {
      if (t.decision?.label) return t.decision.label;
      if (this.tenderSurfaceStatus(t) === 'excluded') return 'NO-GO materiałowe';
      if ((t.score || 0) >= 80) return 'CHECK: wysoki priorytet';
      if ((t.score || 0) >= 55) return 'CHECK';
      return 'WATCH';
    },
    tenderScoreLabel(t) {
      const score = Number(t.score || 0);
      if (score >= 80) return `${score}/100 - wysoki priorytet`;
      if (score >= 55) return `${score}/100 - interesujace, do sprawdzenia`;
      if (score >= 30) return `${score}/100 - obserwowac`;
      return `${score}/100 - niski priorytet`;
    },
    tenderScoreExplanation(t) {
      const reasons = (t.reasons || [])
        .filter(Boolean)
        .map(x => String(x).replace(/^.*?:\s*/, ''))
        .slice(0, 3)
        .join('; ');
      return reasons || 'score wynika z dopasowania tytulu, CPV, zamawiajacego, terminu ofert i sygnalow technologicznych';
    },
    tenderReportDescription(t) {
      const summary = t.summary?.description || '';
      if (summary) return summary;
      const system = this.tenderSystemType(t);
      if (system.includes('lodowisko')) return `Zadanie dotyczace obiektu lodowiska: ${t.orderObject || 'brak nazwy'}. Do sprawdzenia zakres technologii, agregatu, band, plyty lodowej i obslugi.`;
      if (system.includes('padla')) return `Zadanie dotyczace kortu do padla: ${t.orderObject || 'brak nazwy'}. Do sprawdzenia zakres dostawy, montazu, fundamentu i certyfikatow.`;
      if (system.includes('boisko') || system.includes('Orlik') || system.includes('nawierzchnia')) return `Zadanie dotyczace boiska lub nawierzchni sportowej: ${t.orderObject || 'brak nazwy'}. Kluczowe jest sprawdzenie technologii nawierzchni.`;
      return t.orderObject || 'Brak opisu w danych radaru.';
    },
    tenderReportBidBond(t) {
      const value = t.summary?.bidBond || '';
      if (!value) return 'Brak danych w ogloszeniu radaru - sprawdz SWZ/PDF';
      if (/^nie\b/i.test(value)) return 'Nie wymagane';
      if (/^tak\b/i.test(value)) return 'Wymagane - sprawdz kwote w SWZ/PDF';
      return value;
    },
    tenderReportImplementation(t) {
      return t.summary?.implementationTerm || 'Brak danych w ogloszeniu radaru - sprawdz SWZ/PDF';
    },
    tenderReportDeadline(t) {
      return this.formatDate(t.submittingOffersDate) || (t.noticeType === 'PlanningNotice' ? 'Brak danych (przetarg planowany)' : 'Brak danych');
    },
    tenderMailBlock(t, index) {
      const link = this.tenderProcedureUrl(t) || t.pdfUrl || this.tenderNoticeUrl(t) || 'brak linku';
      return [
        `${index}. ${t.orderObject || 'Bez nazwy'}`,
        '',
        `Zamawiajacy: ${t.organizationName || 'brak'}${t.organizationCity ? `, ${t.organizationCity}` : ''}`,
        '',
        `Dotyczy: ${this.tenderReportDescription(t)}`,
        '',
        `Wadium: ${this.tenderReportBidBond(t)}`,
        '',
        `Termin realizacji: ${this.tenderReportImplementation(t)}`,
        '',
        `Termin skladania ofert: ${this.tenderReportDeadline(t)}`,
        '',
        `Link: ${link}`,
        '',
        `Ocena radaru: ${this.tenderScoreLabel(t)}`,
        `Dlaczego radar to pokazal: ${this.tenderScoreExplanation(t)}`,
        `Status roboczy: ${this.tenderDecisionLabel(t)}; PFU/SWZ: ${this.tenderPfuLabel(t)}`,
      ].join('\n');
    },
    tenderMailLine(t, index) {
      const deadline = this.formatDate(t.submittingOffersDate) || 'brak terminu';
      const published = this.formatDate(t.publicationDate) || 'brak daty';
      const link = this.tenderProcedureUrl(t) || t.pdfUrl || this.tenderNoticeUrl(t) || 'brak linku';
      const reasons = (t.reasons || []).slice(0, 2).join('; ') || 'brak dodatkowych powodów';
      return [
        `${index}. ${t.orderObject || 'Bez nazwy'}`,
        `   Zamawiający: ${t.organizationName || 'brak'}${t.organizationCity ? `, ${t.organizationCity}` : ''}`,
        `   Typ/system: ${this.tenderSystemType(t)}`,
        `   Ocena: ${t.score || 0}/100, ${this.tenderDecisionLabel(t)}`,
        `   Nawierzchnia/technologia: ${this.tenderSurfaceLabel(t)}; PFU/SWZ: ${this.tenderPfuLabel(t)}`,
        `   Publikacja: ${published}; termin ofert: ${deadline} (${this.tenderDaysLeftLabel(t) || 'brak informacji'})`,
        `   Dlaczego w radarze: ${reasons}`,
        `   Link: ${link}`,
      ].join('\n');
    },
    signalPriorityColor(priority) {
      if (priority === 'URGENT') return 'bg-red-100 text-red-700';
      if (priority === 'ACTION') return 'bg-amber-100 text-amber-800';
      if (priority === 'NOISE') return 'bg-slate-100 text-slate-500';
      return 'bg-blue-100 text-blue-700';
    },
    scoreContact(c) {
      let score = 0;
      const reasons = [];
      const openDeals = this.dealsForContact(c.id).filter(d => d.status === 'open' || !d.status);
      const hasNextTask = !!this.nextTaskForContact(c.id);
      if (c.category === 'JST' || c.category === 'JST-jednostka') { score += 25; reasons.push('JST'); }
      else if (c.category === 'B2B') { score += 15; reasons.push('B2B'); }
      if (c.status === 'lead') { score += 20; reasons.push('lead'); }
      if (c.status === 'active') { score += 10; reasons.push('aktywny'); }
      if ((c.msgCount || 0) >= 10) { score += 15; reasons.push('dużo maili'); }
      else if ((c.msgCount || 0) >= 3) { score += 8; reasons.push('kontakt mailowy'); }
      if (openDeals.length > 0) { score += 20; reasons.push(`${openDeals.length} deal`); }
      if (!hasNextTask && (c.status === 'lead' || openDeals.length > 0)) { score += 15; reasons.push('brak next'); }
      if (c.lastSeen && this.daysSince(c.lastSeen) <= 30) { score += 10; reasons.push('świeży'); }
      return { ...c, score, reasons };
    },
    dealsAtStage(stageId) {
      const pid = this.activePipelineId;
      return this.deals.filter(d => {
        if (d.pipelineId && d.pipelineId !== pid) return false;
        if (!d.pipelineId && pid !== 'lodowiska') return false; // legacy: brak pipelineId = lodowiska
        if (stageId === 'won') return d.status === 'won';
        if (stageId === 'lost') return d.status === 'lost';
        if (this.pipelineMissingActionOnly && this.nextTaskForDeal(d.id)) return false;
        return d.stage === stageId && (d.status === 'open' || !d.status);
      });
    },
    nextTaskForDeal(dealId) {
      return this.nextActions.find(t => t.dealId === dealId) || null;
    },
    nextTaskForContact(contactId) {
      return this.nextActions.find(t => t.contactId === contactId) || null;
    },

    // === CONTACTS CRUD ===
    newContact() {
      this.editing = { id: '', email: '', firstName: '', lastName: '', fullName: '', phonesStr: '', position: '', company: '', location: '', category: 'B2B', status: 'lead', tagsStr: '', notes: '', msgCount: 0, _customFields: {} };
      this.modalTab = 'info';
      this.modal = 'contact';
    },
    editContact(c) {
      this.editing = {
        ...c,
        phonesStr: (c.phones || []).join(' / '),
        tagsStr: (c.tags || []).join(', '),
        _customFields: c.customFields || {},
      };
      this.modalTab = 'info';
      this.modal = 'contact';
    },
    async saveContact() {
      if (!this.editing.email) { this.showToast('Email wymagany', 'error'); return; }
      const c = {
        ...this.editing,
        phones: (this.editing.phonesStr || '').split('/').map(s => s.trim()).filter(Boolean),
        tags: (this.editing.tagsStr || '').split(',').map(s => s.trim()).filter(Boolean),
        customFields: this.editing._customFields || {},
      };
      delete c.phonesStr; delete c.tagsStr; delete c._customFields;
      if (!c.id) c.id = uuid();
      c.updatedAt = nowISO();
      if (!c.createdAt) c.createdAt = nowISO();
      await DB.put('contacts', c);
      await this.loadAll();
      this.modal = null;
      this.showToast('Zapisano kontakt');
    },
    async deleteContact(c) {
      if (!confirm(`Usunąć kontakt ${c.email}?`)) return;
      await DB.delete('contacts', c.id);
      await this.loadAll();
      this.modal = null;
      this.showToast('Usunięto kontakt');
    },
    sortContacts(field) {
      if (this.contactsSort.field === field) {
        this.contactsSort.dir = this.contactsSort.dir === 'asc' ? 'desc' : 'asc';
      } else {
        this.contactsSort = { field, dir: 'desc' };
      }
    },
    resetContactsFilter() {
      this.contactsFilter = { search: '', category: '', status: '', tag: '' };
      this.contactsPage = 1;
    },

    // === BULK ACTIONS ===
    isSelected(id) { return this.selected.includes(id); },
    toggleSelect(id) {
      if (this.selected.includes(id)) {
        this.selected = this.selected.filter(x => x !== id);
      } else {
        this.selected = [...this.selected, id];
      }
    },
    selectAllVisible() {
      const ids = this.pagedContacts.map(c => c.id);
      const allSelected = ids.every(id => this.selected.includes(id));
      if (allSelected) {
        this.selected = this.selected.filter(id => !ids.includes(id));
      } else {
        this.selected = [...new Set([...this.selected, ...ids])];
      }
    },
    clearSelection() { this.selected = []; },
    async bulkAddTag() {
      if (this.selected.length === 0) return;
      const tag = prompt('Dodaj tag do zaznaczonych kontaktów:');
      if (!tag) return;
      for (const id of this.selected) {
        const c = this.contacts.find(x => x.id === id);
        if (!c) continue;
        c.tags = [...new Set([...(c.tags || []), tag])];
        c.updatedAt = nowISO();
        await DB.put('contacts', c);
      }
      await this.loadAll();
      this.showToast(`Dodano "${tag}" do ${this.selected.length} kontaktów`);
      this.clearSelection();
    },
    async bulkSetCategory() {
      if (this.selected.length === 0) return;
      const cat = prompt('Kategoria (B2B/JST/JST-jednostka/private/edu/NGO/dostawca/inne):');
      if (!cat) return;
      for (const id of this.selected) {
        const c = this.contacts.find(x => x.id === id);
        if (!c) continue;
        c.category = cat; c.updatedAt = nowISO();
        await DB.put('contacts', c);
      }
      await this.loadAll();
      this.showToast(`Ustawiono "${cat}" dla ${this.selected.length} kontaktów`);
      this.clearSelection();
    },
    async bulkSetStatus() {
      if (this.selected.length === 0) return;
      const s = prompt('Status (lead/active/customer/archived):');
      if (!s) return;
      for (const id of this.selected) {
        const c = this.contacts.find(x => x.id === id);
        if (!c) continue;
        c.status = s; c.updatedAt = nowISO();
        await DB.put('contacts', c);
      }
      await this.loadAll();
      this.showToast(`Ustawiono status "${s}" dla ${this.selected.length} kontaktów`);
      this.clearSelection();
    },
    async bulkDelete() {
      if (this.selected.length === 0) return;
      if (!confirm(`Usunąć ${this.selected.length} kontaktów?`)) return;
      for (const id of this.selected) await DB.delete('contacts', id);
      await this.loadAll();
      this.showToast(`Usunięto ${this.selected.length} kontaktów`);
      this.clearSelection();
    },

    // === INLINE EDITING ===
    startInlineEdit(id, field, currentValue) {
      this.inlineEdit = { id, field };
      this.inlineValue = currentValue || '';
      this.$nextTick(() => {
        const el = document.querySelector('[data-inline-edit-input]');
        if (el) { el.focus(); el.select?.(); }
      });
    },
    async commitInlineEdit() {
      if (!this.inlineEdit) return;
      const c = this.contacts.find(x => x.id === this.inlineEdit.id);
      if (!c) { this.inlineEdit = null; return; }
      c[this.inlineEdit.field] = this.inlineValue;
      c.updatedAt = nowISO();
      await DB.put('contacts', c);
      await this.loadAll();
      this.inlineEdit = null;
    },
    cancelInlineEdit() { this.inlineEdit = null; this.inlineValue = ''; },

    // === SAVED VIEWS ===
    async saveCurrentView() {
      const name = prompt('Nazwa widoku:');
      if (!name) return;
      const v = { id: uuid(), name, filter: { ...this.contactsFilter }, sort: { ...this.contactsSort }, createdAt: nowISO() };
      await DB.put('savedViews', v);
      await this.loadAll();
      this.showToast(`Zapisano widok "${name}"`);
    },
    async applyView(v) {
      this.contactsFilter = { ...v.filter };
      if (v.sort) this.contactsSort = { ...v.sort };
      this.contactsPage = 1;
      this.showToast(`Zastosowano widok "${v.name}"`);
    },
    async deleteView(v) {
      if (!confirm(`Usunąć widok "${v.name}"?`)) return;
      await DB.delete('savedViews', v.id);
      await this.loadAll();
    },

    // === DEALS CRUD ===
    newDeal() {
      this.editing = { id: '', name: '', pipelineId: this.activePipelineId, stage: this.activeStages[0]?.id || 'lead', status: 'open', value: 0, dueDate: '', companyName: '', contactEmailsStr: '', tagsStr: '', notes: '', documents: [], _customFields: {} };
      this.modalTab = 'info';
      this.modal = 'deal';
    },
    editDeal(d) {
      this.editing = {
        ...d,
        contactEmailsStr: this.contactEmailsForDeal(d).join(', '),
        tagsStr: (d.tags || []).join(', '),
        documents: d.documents || [],
        _customFields: d.customFields || {},
      };
      this.modalTab = 'info';
      this.modal = 'deal';
    },
    contactEmailsForDeal(d) {
      return (d.contactIds || []).map(id => this.contacts.find(c => c.id === id)?.email).filter(Boolean);
    },
    async saveDeal() {
      if (!this.editing.name) { this.showToast('Nazwa deala wymagana', 'error'); return; }
      const d = {
        ...this.editing,
        contactIds: this.resolveContactIdsByEmails((this.editing.contactEmailsStr || '').split(',').map(s => s.trim()).filter(Boolean)),
        tags: (this.editing.tagsStr || '').split(',').map(s => s.trim()).filter(Boolean),
        documents: this.editing.documents || [],
        customFields: this.editing._customFields || {},
      };
      delete d.contactEmailsStr; delete d.tagsStr; delete d._customFields;
      if (!d.id) d.id = uuid();
      d.updatedAt = nowISO();
      if (!d.createdAt) d.createdAt = nowISO();
      if (d.stage === 'won') d.status = 'won';
      else if (d.stage === 'lost') d.status = 'lost';
      else if (d.status === 'won' || d.status === 'lost') d.status = 'open';
      await DB.put('deals', d);
      await this.loadAll();
      this.modal = null;
      this.showToast('Zapisano deal');
    },
    async deleteDeal(d) {
      if (!confirm(`Usunąć deal "${d.name}"?`)) return;
      await DB.delete('deals', d.id);
      await this.loadAll();
      this.modal = null;
      this.showToast('Usunięto deal');
    },
    resolveContactIdsByEmails(emails) {
      return emails
        .map(e => this.contacts.find(c => c.email && c.email.toLowerCase() === e.toLowerCase())?.id)
        .filter(Boolean);
    },
    async onDealDrop(ev, stageId) {
      if (!this.draggedDealId) return;
      const d = this.deals.find(x => x.id === this.draggedDealId);
      if (!d) return;
      d.stage = stageId;
      d.pipelineId = this.activePipelineId;
      if (stageId === 'won') d.status = 'won';
      else if (stageId === 'lost') d.status = 'lost';
      else d.status = 'open';
      d.updatedAt = nowISO();
      await DB.put('deals', d);
      await this.loadAll();
      this.draggedDealId = null;
      this.showToast(`Deal → ${this.activeStages.find(s => s.id === stageId)?.name}`);
    },

    // === DOCUMENTS (per deal) ===
    addDocument() {
      const name = prompt('Nazwa dokumentu (np. Oferta_Chrzanow_v2.pdf):');
      if (!name) return;
      const url = prompt('URL lub ścieżka pliku:');
      if (!url) return;
      this.editing.documents = [...(this.editing.documents || []), {
        id: uuid(), name, url, addedAt: nowISO()
      }];
    },
    removeDocument(docId) {
      this.editing.documents = (this.editing.documents || []).filter(d => d.id !== docId);
    },

    taskSaving: false,
    // === TASKS CRUD ===
    mountLocalTaskSplit() {
      this.$nextTick(()=>{
        const labels={pending:'Do zrobienia',in_progress:'W toku',waiting:'Czeka',done:'Zrobione'};
        localTaskPeople=TaskPeople.mount(document.querySelector('#crmTaskDialog select[x-model="editing.owner"]'),document.getElementById('localTaskPeople'),['Daniel','Basia','Wiesław','Paweł'],this.editing);
        localTaskSplit=TaskSplit.mount(document.getElementById('localTaskSplit'),{
          people:['Daniel','Basia','Wiesław','Paweł'],statuses:Object.entries(labels),defaultStatus:'pending',statusLabel:s=>labels[s],
          defaults:()=>({owner:localTaskPeople.get()[0]||'',owners:localTaskPeople.get(),due:this.editing.dueDate}),
          parent:this.tasks.find(t=>t.id===this.editing.parent_id),children:this.tasks.filter(t=>this.editing.id&&t.parent_id===this.editing.id),
          open:child=>{if(confirm('Otworzyć podzadanie? Niezapisane zmiany formularza zostaną pominięte.'))this.editTask(child)}
        });
      });
    },
    newTask() {
      this.editing = { id: '', title: '', dueDate: '', priority: 'med', status: 'pending', contactEmail: '', dealName: '', notes: '' };
      this.modalTab = 'info';
      this.modal = 'task';
      this.mountLocalTaskSplit();
    },
    newTaskForContact(contact) {
      this.editing = {
        id: '',
        title: `Follow-up: ${contact.fullName || contact.email || 'kontakt'}`,
        dueDate: '',
        priority: 'med',
        status: 'pending',
        contactId: contact.id,
        contactEmail: contact.email || '',
        dealName: '',
        notes: '',
      };
      this.modalTab = 'info';
      this.modal = 'task';
      this.mountLocalTaskSplit();
    },
    newTaskForDeal(deal) {
      const contact = (deal.contactIds || []).map(id => this.contacts.find(c => c.id === id)).find(Boolean);
      this.editing = {
        id: '',
        title: `Następny krok: ${deal.name || 'deal'}`,
        dueDate: deal.dueDate || '',
        priority: 'med',
        status: 'pending',
        contactId: contact?.id || '',
        dealId: deal.id,
        contactEmail: contact?.email || '',
        dealName: deal.name || '',
        notes: '',
      };
      this.modalTab = 'info';
      this.modal = 'task';
      this.mountLocalTaskSplit();
    },
    editTask(t) {
      const c = t.contactId ? this.contacts.find(c => c.id === t.contactId) : null;
      const d = t.dealId ? this.deals.find(x => x.id === t.dealId) : null;
      this.editing = { ...t, contactEmail: c?.email || t.contactEmail || '', dealName: d?.name || '' };
      this.modalTab = 'info';
      this.modal = 'task';
      this.mountLocalTaskSplit();
    },
    async saveTask() {
      if(this.taskSaving)return;
      this.taskSaving=true;
      try {
      const drafts=localTaskSplit?.getDrafts()||[];
      if (!this.editing.title) { this.showToast('Tytuł wymagany', 'error'); return; }
      const t = { ...this.editing };
      t.owners=localTaskPeople.get();t.owner=t.owners[0]||'';
      if (t.contactEmail) {
        const c = this.contacts.find(c => c.email && c.email.toLowerCase() === t.contactEmail.toLowerCase());
        if (c) t.contactId = c.id;
      }
      delete t.contactEmail; delete t.dealName;
      if (!t.id) t.id = uuid();
      const before=this.tasks.find(item=>item.id===t.id);
      if(t.status==='done'&&before?.status!=='done') {
        t.completedAt=nowISO();t.completedBy=this.centreActor;t.completedOwner=t.owner||'';t.completedOwners=t.owners;
      } else if(t.status!=='done') {
        t.completedAt=null;t.completedBy=null;t.completedOwner=null;t.completedOwners=null;
      }
      t.updatedAt = nowISO();
      if (!t.createdAt) t.createdAt = nowISO();
      const children=drafts.map(d=>({id:uuid(),parent_id:t.id,title:d.title,owner:d.owner,owners:d.owners,dueDate:d.due,status:d.status,priority:t.priority||'med',contactId:t.contactId||'',dealId:t.dealId||'',notes:'',createdAt:nowISO(),updatedAt:nowISO(),...(d.status==='done'?{completedAt:nowISO(),completedBy:this.centreActor,completedOwner:d.owner,completedOwners:d.owners}:{})}));
      await DB.bulkPut('tasks', [t,...children]);
      await this.loadAll();
      this.modal = null;
      this.showToast('Zapisano zadanie');
      } catch(e){this.showToast(e.message,'error');} finally{this.taskSaving=false;}
    },
    async deleteTask(t) {
      if(this.tasks.some(child=>child.parent_id===t.id)){this.showToast('Najpierw usuń podzadania tego zadania.','error');return;}
      if (!confirm(`Usunąć zadanie "${t.title}"?`)) return;
      await DB.delete('tasks', t.id);
      await this.loadAll();
      this.modal = null;
      this.showToast('Usunięto zadanie');
    },
    async toggleTask(t) {
      const upd = { ...t, status: t.status === 'done' ? 'pending' : 'done', updatedAt: nowISO() };
      Object.assign(upd,upd.status==='done'?{completedAt:nowISO(),completedBy:this.centreActor,completedOwner:t.owner||'',completedOwners:TaskPeople.names(t)}:{completedAt:null,completedBy:null,completedOwner:null,completedOwners:null});
      await DB.put('tasks', upd);
      await this.loadAll();
    },
    datePlusDays(days) {
      const d = new Date();
      d.setDate(d.getDate() + days);
      return d.toISOString().split('T')[0];
    },
    async quickFollowup(kind) {
      if (!this.editing.id || !['contact', 'deal'].includes(this.modal)) {
        this.showToast('Najpierw zapisz rekord', 'error');
        return;
      }
      const labels = {
        call: { activity: 'call', done: 'Telefon', next: 'Follow-up po telefonie', days: 2 },
        email: { activity: 'email', done: 'Email', next: 'Sprawdź odpowiedź', days: 3 },
        meeting: { activity: 'meeting', done: 'Spotkanie', next: 'Ustal kolejny krok po spotkaniu', days: 7 },
        offer: { activity: 'tender', done: 'Oferta', next: 'Follow-up oferty', days: 3 },
      };
      const cfg = labels[kind] || labels.call;
      const isDeal = this.modal === 'deal';
      const deal = isDeal ? this.editing : null;
      const contact = isDeal
        ? (deal.contactIds || []).map(id => this.contacts.find(c => c.id === id)).find(Boolean)
        : this.editing;
      const name = deal?.name || contact?.fullName || contact?.email || 'rekord';

      await DB.put('activities', {
        id: uuid(),
        type: cfg.activity,
        contactId: contact?.id || null,
        dealId: deal?.id || null,
        date: nowISO(),
        content: `${cfg.done}: ${name}`,
        createdAt: nowISO(),
      });
      await DB.put('tasks', {
        id: uuid(),
        title: `${cfg.next}: ${name}`,
        dueDate: this.datePlusDays(cfg.days),
        priority: kind === 'offer' ? 'high' : 'med',
        status: 'pending',
        contactId: contact?.id || null,
        dealId: deal?.id || null,
        notes: '',
        createdAt: nowISO(),
        updatedAt: nowISO(),
      });
      await this.loadAll();
      this.modalTab = 'tasks';
      this.showToast('Dodano aktywność i następne zadanie');
    },
    async markSignal(signal, status) {
      await DB.put('signals', { ...signal, status, reviewedAt: nowISO(), updatedAt: nowISO() });
      await this.loadAll();
    },
    async markTender(tender, status) {
      await DB.put('tenders', { ...tender, crmStatus: status, reviewedAt: nowISO(), updatedAt: nowISO() });
      await this.loadAll();
    },
    pipelineForTender(tender) {
      const labels = this.tenderSegmentLabels(tender).toLowerCase();
      if (labels.includes('padel')) return 'padel';
      if (labels.includes('nawierzchnie') || labels.includes('orlik')) return 'nawierzchnie';
      if (labels.includes('rentale') || labels.includes('wyposażenie') || labels.includes('wyposazenie')) return 'rolby';
      if (labels.includes('lodowiska')) return 'lodowiska';
      return 'inne';
    },
    async createDealFromTender(tender) {
      const pipelineId = this.pipelineForTender(tender);
      const stage = {
        lodowiska: 'tender_announced',
        nawierzchnie: 'tender',
        rolby: 'tender',
        padel: 'offer',
        inne: 'lead',
      }[pipelineId] || 'lead';
      const company = tender.organizationName || '';
      const procedureUrl = this.tenderProcedureUrl(tender);
      const noticeUrl = this.tenderNoticeUrl(tender);
      const documents = [];
      if (tender.pdfUrl) documents.push({ id: uuid(), name: 'PDF ogłoszenia BZP', url: tender.pdfUrl, type: 'link', addedAt: nowISO() });
      if (procedureUrl) documents.push({ id: uuid(), name: 'Postępowanie e-Zamówienia', url: procedureUrl, type: 'link', addedAt: nowISO() });
      if (noticeUrl) documents.push({ id: uuid(), name: 'Szczegóły ogłoszenia BZP', url: noticeUrl, type: 'link', addedAt: nowISO() });
      for (const doc of (tender.pfuScan?.documents || []).slice(0, 8)) {
        if (doc.url) documents.push({ id: uuid(), name: doc.fileName || doc.name || 'Dokument PFU/SWZ', url: doc.url, type: 'link', addedAt: nowISO() });
      }
      const deal = {
        id: uuid(),
        name: tender.orderObject || `Przetarg ${tender.noticeNumber || tender.bzpNumber || ''}`.trim(),
        pipelineId,
        stage,
        status: 'open',
        value: '',
        dueDate: tender.submittingOffersDate ? tender.submittingOffersDate.substring(0, 10) : '',
        companyName: company,
        contactEmailsStr: '',
        contactIds: [],
        tags: ['BZP', 'przetarg', ...this.tenderSegmentLabels(tender).split(', ').filter(Boolean).slice(0, 2)],
        notes: [
          `Źródło: radar przetargów BZP`,
          `Score: ${tender.score}/100`,
          `Numer: ${tender.noticeNumber || tender.bzpNumber || 'brak'}`,
          `Publikacja: ${tender.publicationDate || 'brak'}`,
          `Termin ofert: ${tender.submittingOffersDate || 'brak'}`,
          `Nawierzchnia: ${tender.surface?.summary || this.tenderSurfaceLabel(tender)}`,
          `PFU/SWZ: ${this.tenderPfuLabel(tender)} - ${this.tenderPfuReason(tender) || 'brak uwag'}`,
          `Postępowanie: ${procedureUrl || 'brak'}`,
          `Ogłoszenie: ${noticeUrl || 'brak'}`,
          `PDF: ${tender.pdfUrl || 'brak'}`,
          '',
          'Powody:',
          ...(tender.reasons || []).map(r => `- ${r}`),
        ].join('\n'),
        documents,
        sourceTenderId: tender.id,
        createdAt: nowISO(),
        updatedAt: nowISO(),
      };
      await DB.put('deals', deal);
      await DB.put('tenders', { ...tender, crmStatus: 'deal_created', dealId: deal.id, updatedAt: nowISO() });
      await DB.put('activities', {
        id: uuid(),
        type: 'tender',
        dealId: deal.id,
        date: nowISO(),
        content: `Utworzono deal z radaru BZP: ${deal.name}`,
        createdAt: nowISO(),
      });
      await this.loadAll();
      this.activePipelineId = pipelineId;
      this.view = 'pipeline';
      this.showToast('Utworzono deal z przetargu');
    },
    contactForSignal(signal) {
      if (!signal.contactEmail) return null;
      return this.contacts.find(c => c.email && c.email.toLowerCase() === signal.contactEmail.toLowerCase()) || null;
    },
    async signalToTask(signal) {
      const contact = this.contactForSignal(signal);
      await DB.put('tasks', {
        id: uuid(),
        title: signal.suggestedTaskTitle || signal.title,
        dueDate: this.datePlusDays(signal.priority === 'URGENT' ? 0 : 2),
        priority: signal.priority === 'URGENT' ? 'high' : 'med',
        status: 'pending',
        contactId: contact?.id || null,
        contactEmail: signal.contactEmail || '',
        notes: `${signal.source || 'AUTOFIRMA'}: ${signal.summary || signal.title}`,
        createdAt: nowISO(),
        updatedAt: nowISO(),
      });
      await this.markSignal(signal, 'done');
      this.showToast('Utworzono zadanie z sygnału');
    },
    async signalToDeal(signal) {
      const contact = this.contactForSignal(signal);
      await DB.put('deals', {
        id: uuid(),
        name: signal.suggestedDealName || signal.title,
        pipelineId: this.activePipelineId,
        stage: this.activeStages[0]?.id || 'lead',
        status: 'open',
        value: 0,
        dueDate: '',
        companyName: signal.companyName || contact?.company || '',
        contactIds: contact ? [contact.id] : [],
        tags: [signal.source || 'AUTOFIRMA', signal.kind || 'signal'].filter(Boolean),
        notes: signal.summary || '',
        documents: [],
        customFields: {},
        createdAt: nowISO(),
        updatedAt: nowISO(),
      });
      await this.markSignal(signal, 'done');
      this.showToast('Utworzono deal z sygnału');
    },
    async signalToActivity(signal) {
      const contact = this.contactForSignal(signal);
      if (!contact) {
        this.showToast('Brak kontaktu po emailu. Najpierw utwórz kontakt albo zadanie.', 'error');
        return;
      }
      await DB.put('activities', {
        id: uuid(),
        type: signal.kind === 'lead' ? 'email' : 'note',
        contactId: contact.id,
        dealId: null,
        date: nowISO(),
        content: `${signal.source || 'AUTOFIRMA'}: ${signal.summary || signal.title}`,
        createdAt: nowISO(),
      });
      await this.markSignal(signal, 'done');
      this.showToast('Dodano aktywność z sygnału');
    },

    // === COMPANIES CRUD ===
    async ensureContactCompanies() {
      const key=s=>String(s||'').normalize('NFKC').trim().replace(/\s+/g,' ').toLocaleLowerCase('pl');
      const byName=new Map(this.companies.map(c=>[key(c.name),c]));
      const knownIds=new Set(this.companies.map(c=>c.id));
      const created=[],linked=[];
      for(const contact of this.contacts){
        if(knownIds.has(contact.companyId))continue;
        const name=String(contact.company||'').trim().replace(/\s+/g,' '),normalized=key(name);
        if(!normalized || ['-','—','brak','nieznana','unknown','n/a','null'].includes(normalized))continue;
        let company=byName.get(normalized);
        if(!company){
          company={id:uuid(),name,type:contact.category||'B2B',region:'',website:'',address:'',notes:'',source:'contacts-import',createdAt:nowISO(),updatedAt:nowISO()};
          byName.set(normalized,company);created.push(company);
        }
        linked.push({...contact,companyId:company.id});
      }
      if(created.length)await DB.bulkPut('companies',created);
      if(linked.length)await DB.bulkPut('contacts',linked);
      if(created.length||linked.length)await this.loadAll();
    },
    contactsForCompany(company) {
      if(!company?.id)return [];
      const name=String(company.name||'').trim().toLocaleLowerCase('pl');
      // Budujemy indeks raz po wczytaniu kontaktów, zamiast przeszukiwać całą
      // bazę osobno dla każdego wiersza firmy, również w ukrytym widoku.
      if(companyContactSource!==this.contacts){
        const index={byId:new Map(),byCompany:new Map(),byName:new Map()};
        for(const contact of this.contacts){
          index.byId.set(contact.id,contact);
          const map=contact.companyId?index.byCompany:index.byName;
          const key=contact.companyId||String(contact.company||'').trim().toLocaleLowerCase('pl');
          if(key){if(!map.has(key))map.set(key,[]);map.get(key).push(contact);}
        }
        companyContactSource=this.contacts;companyContactIndex=index;
      }
      const index=companyContactIndex;
      const matches=[...(index.byCompany.get(company.id)||[]),...(index.byName.get(name)||[]),...(company.contactIds||[]).map(id=>index.byId.get(id)).filter(Boolean)];
      return [...new Map(matches.map(c=>[c.id,c])).values()];
    },
    newCompany() {
      this.editing = { id: '', name: '', type: 'B2B', region: '', website: '', address: '', notes: '' };
      this.modalTab = 'info';
      this.modal = 'company';
    },
    editCompany(c) { this.editing = { ...c }; this.modalTab = 'info'; this.modal = 'company'; },
    async saveCompany() {
      if (!this.editing.name) { this.showToast('Nazwa wymagana', 'error'); return; }
      const c = { ...this.editing };
      if (!c.id) c.id = uuid();
      c.updatedAt = nowISO();
      if (!c.createdAt) c.createdAt = nowISO();
      await DB.put('companies', c);
      await this.loadAll();
      this.modal = null;
      this.showToast('Zapisano firmę');
    },
    async deleteCompany(c) {
      if (!confirm(`Usunąć firmę "${c.name}"?`)) return;
      await DB.delete('companies', c.id);
      await this.loadAll();
      this.modal = null;
      this.showToast('Usunięto firmę');
    },

    // === ACTIVITIES (timeline + linked) ===
    activitiesForContact(cid) {
      return this.activities.filter(a => a.contactId === cid).sort((a, b) => new Date(b.date) - new Date(a.date));
    },
    activitiesForDeal(did) {
      return this.activities.filter(a => a.dealId === did).sort((a, b) => new Date(b.date) - new Date(a.date));
    },
    dealsForContact(cid) {
      return this.deals.filter(d => (d.contactIds || []).includes(cid));
    },
    tasksForContact(cid) {
      return this.tasks.filter(t => t.contactId === cid);
    },
    contactsForDeal(did) {
      const d = this.deals.find(x => x.id === did);
      if (!d) return [];
      return (d.contactIds || []).map(cid => this.contacts.find(c => c.id === cid)).filter(Boolean);
    },
    tasksForDeal(did) {
      return this.tasks.filter(t => t.dealId === did);
    },
    newActivity(type) {
      this.editingActivity = {
        id: '', type, content: '',
        contactId: this.editing.id || null,
        dealId: this.editing.id && this.modal === 'deal' ? this.editing.id : null,
        date: nowISO(),
      };
    },
    async saveActivity() {
      if (!this.editingActivity?.content) {
        this.showToast('Treść aktywności wymagana', 'error'); return;
      }
      const a = { ...this.editingActivity };
      if (!a.id) a.id = uuid();
      if (!a.createdAt) a.createdAt = nowISO();
      // Set proper contact/deal id based on context
      if (this.modal === 'contact') a.contactId = this.editing.id;
      if (this.modal === 'deal') a.dealId = this.editing.id;
      await DB.put('activities', a);
      this.activities = await DB.getAll('activities');
      this.editingActivity = null;
      this.showToast('Zapisano aktywność');
    },
    cancelActivity() { this.editingActivity = null; },
    async deleteActivity(a) {
      if (!confirm('Usunąć aktywność?')) return;
      await DB.delete('activities', a.id);
      this.activities = await DB.getAll('activities');
    },

    // === CUSTOM FIELDS ===
    customFieldsFor(entity) {
      return this.customFields.filter(f => f.entity === entity);
    },
    async addCustomField() {
      const entity = prompt('Entity (contact/deal):');
      if (!['contact', 'deal'].includes(entity)) { this.showToast('Wpisz "contact" lub "deal"', 'error'); return; }
      const name = prompt('Nazwa pola:');
      if (!name) return;
      const type = prompt('Typ (text/number/date/select):');
      if (!['text', 'number', 'date', 'select'].includes(type)) { this.showToast('Typ: text/number/date/select', 'error'); return; }
      let options = [];
      if (type === 'select') {
        const opts = prompt('Opcje (oddziel przecinkami):');
        options = (opts || '').split(',').map(s => s.trim()).filter(Boolean);
      }
      const f = { id: uuid(), entity, name, type, options, createdAt: nowISO() };
      await DB.put('customFields', f);
      await this.loadAll();
      this.showToast('Dodano custom field');
    },
    async deleteCustomField(f) {
      if (!confirm(`Usunąć pole "${f.name}"?`)) return;
      await DB.delete('customFields', f.id);
      await this.loadAll();
    },

    // === MODAL ===
    closeModal() {
      this.modal = null;
      this.editing = {};
      this.modalTab = 'info';
      this.editingActivity = null;
    },

    // === GLOBAL SEARCH ===
    onGlobalSearch() {
      if (!this.globalSearch) return;
      this.contactsFilter.search = this.globalSearch;
      this.view = 'contacts';
      this.contactsPage = 1;
    },

    // === IMPORT/EXPORT ===
    async importDefaultCSV(silent = false) {
      let text;
      try {
        const r = await this.crmFetch('../dane/crm/kontakty.csv');
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        text = await r.text();
      } catch (e) {
        if (silent) throw e;
        this.showToast('Nie znaleziono ../dane/crm/kontakty.csv (uruchom python -m http.server). Użyj "Import z pliku".', 'error');
        return;
      }
      await this.processCSVText(text);
      if (!silent) this.showToast('Zaimportowano kontakty');
    },
    async importEnrichedCSV() {
      // Import uzupełnia brakujące pola i zachowuje istniejące poprawki.
      try {
        await this.fetchAndImportEnriched();
        // Update lastImportEnriched timestamp
        try {
          const head = await this.crmFetch('../dane/crm/kontakty-enriched.csv', { method: 'HEAD' });
          await DB.put('settings', { key: 'lastImportEnriched', value: head.headers.get('last-modified'), at: nowISO() });
        } catch (e) { /* noop */ }
        this.showToast(`Wczytano ${this.contacts.length} kontaktów i ${this.companies.length} firm`);
      } catch (e) {
        this.showToast(e.message, 'error');
      }
    },
    async importContactsCSV(ev) {
      const f = ev.target.files[0];
      if (!f) return;
      const text = await f.text();
      await this.processCSVText(text);
      ev.target.value = '';
      this.showToast('Zaimportowano CSV');
    },
    normalizeTender(raw) {
      const id = raw.objectId || raw.noticeNumber || raw.bzpNumber || uuid();
      const procedureUrl = raw.procedureUrl || (raw.tenderId ? `https://ezamowienia.gov.pl/mp-client/search/list/${raw.tenderId}` : '');
      const noticeDetailsUrl = raw.noticeDetailsUrl || (raw.objectId ? `https://ezamowienia.gov.pl/mo-client-board/bzp/notice-details/id/${raw.objectId}` : '');
      return {
        ...raw,
        id,
        procedureUrl,
        noticeDetailsUrl,
        crmStatus: raw.crmStatus || 'new',
        importedAt: raw.importedAt || nowISO(),
        updatedAt: raw.updatedAt || nowISO(),
      };
    },
    async importTendersFromText(text) {
      const items = [];
      const trimmed = text.trim();
      if (!trimmed) return 0;
      const existing = {};
      for (const tender of this.tenders || []) {
        existing[this.tenderReportKey(tender)] = tender;
      }
      if (trimmed.startsWith('[')) {
        JSON.parse(trimmed).forEach(x => items.push(this.normalizeTender(x)));
      } else {
        for (const line of trimmed.split(/\r?\n/)) {
          if (!line.trim()) continue;
          items.push(this.normalizeTender(JSON.parse(line)));
        }
      }
      const merged = items.map(item => {
        const old = existing[this.tenderReportKey(item)] || {};
        return {
          ...old,
          ...item,
          crmStatus: old.crmStatus && old.crmStatus !== 'new' ? old.crmStatus : item.crmStatus,
          reviewedAt: old.reviewedAt || item.reviewedAt,
          dealId: old.dealId || item.dealId,
          pfuScan: old.pfuScan || item.pfuScan,
          reportedAt: old.reportedAt || item.reportedAt,
          lastReportedAt: old.lastReportedAt || item.lastReportedAt,
          reportBatchId: old.reportBatchId || item.reportBatchId,
          reportHistory: old.reportHistory || item.reportHistory,
          importedAt: old.importedAt || item.importedAt,
          updatedAt: nowISO(),
        };
      });
      await DB.bulkPut('tenders', merged);
      await this.loadAll();
      return merged.length;
    },
    async importDefaultTenders(silent = false) {
      try {
        const r = await this.crmFetch('/projekty/autofirma/przetargi/data/notices_2026.jsonl');
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        const count = await this.importTendersFromText(await r.text());
        if (!silent) this.showToast(`Zaimportowano przetargi: ${count}`);
        return count;
      } catch (e) {
        if (silent) throw e;
        this.showToast('Nie znaleziono bazy przetargów. Uruchom CRM przez python -m http.server albo użyj importu z pliku.', 'error');
      }
    },
    async getLatestRadarReport() {
      const response = await this.crmFetch('/api/radar/latest', { cache: 'no-store' });
      const meta = await response.json().catch(() => ({}));
      if (!response.ok || !meta.ok || !meta.report_url || !meta.report_name) {
        throw new Error(meta.error || `HTTP ${response.status}`);
      }
      const reportResponse = await this.crmFetch(`${meta.report_url}?t=${Date.now()}`, { cache: 'no-store' });
      if (!reportResponse.ok) throw new Error(`Nie udało się pobrać raportu JSON: HTTP ${reportResponse.status}`);
      return { ...meta, text: await reportResponse.text() };
    },
    async importLatestRadarReport(force = false) {
      const report = await this.getLatestRadarReport();
      const previous = await DB.get('settings', 'lastTenderRadarReport');
      if (!force && previous?.value === report.report_name) {
        return { imported: false, count: 0, report };
      }
      const count = await this.importTendersFromText(report.text);
      await DB.put('settings', { key: 'lastTenderRadarReport', value: report.report_name, at: nowISO() });
      return { imported: true, count, report };
    },
    async forceLoadTenders() {
      this.tendersRefreshMsg = 'Laduje baze przetargow z pliku JSONL...';
      try {
        const baseCount = await this.importDefaultTenders(true);
        let latest = null;
        try { latest = await this.importLatestRadarReport(true); } catch (e) { /* fallback do lokalnej bazy */ }
        this.resetTendersFilter();
        await this.loadAll();
        const latestInfo = latest?.imported ? ` + najnowszy radar: ${latest.count}` : '';
        this.tendersRefreshMsg = `Zaladowano baze przetargow: ${baseCount}${latestInfo}. Widoczne: ${this.filteredTenders.length}.`;
        this.showToast(`Zaladowano przetargi: ${this.tenders.length}`);
      } catch (e) {
        this.tendersRefreshMsg = `Nie udalo sie zaladowac bazy: ${e.message || e}`;
        this.showToast('Nie udalo sie zaladowac bazy przetargow', 'error');
      }
    },
    async refreshLatestTendersFast(days = 7) {
      if (this.tendersRefreshing) return;
      this.tendersRefreshing = true;
      const minScore = Number(this.tendersFilter.minScore || 55);
      this.tendersRefreshMsg = `Pobieram najnowsze przetargi z ostatnich ${days} dni. Przy duzym ruchu w BZP moze to potrwac 2-4 minuty...`;
      const slowTimer = setTimeout(() => {
        if (this.tendersRefreshing) {
          this.tendersRefreshMsg = 'Nadal pobieram dane z BZP. Po zakonczeniu lista odswiezy sie automatycznie.';
        }
      }, 25000);
      try {
        const r = await this.crmFetch(`/api/radar/refresh?days=${encodeURIComponent(days)}&min_score=${encodeURIComponent(minScore)}&limit=200`, {
          method: 'POST',
        });
        const payload = await r.json().catch(() => ({}));
        if (!r.ok || !payload.ok) {
          throw new Error(payload.error || payload.stderr || `HTTP ${r.status}`);
        }
        if (!payload.radar_json_url) {
          throw new Error('Radar nie zwrocil sciezki do raportu JSON.');
        }
        const jsonResponse = await this.crmFetch(`${payload.radar_json_url}?t=${Date.now()}`);
        if (!jsonResponse.ok) {
          throw new Error(`Nie udalo sie pobrac raportu JSON: HTTP ${jsonResponse.status}`);
        }
        const count = await this.importTendersFromText(await jsonResponse.text());
        await DB.put('settings', { key: 'lastTenderRadarReport', value: payload.radar_json_url.split('/').pop(), at: nowISO() });
        this.resetTendersFilter();
        this.tendersFilter.minScore = minScore;
        this.tendersSort = { field: 'publicationDate', dir: 'desc' };
        await this.loadAll();
        this.tendersRefreshMsg = `Odswiezono liste. Nowy raport: ${count} pozycji. W CRM lacznie: ${this.tenders.length}.`;
        this.showToast(`Lista przetargow odswiezona: ${count} pozycji z nowego raportu`);
      } catch (e) {
        this.tendersRefreshMsg = `Nie udalo sie odswiezyc listy: ${e.message || e}`;
        this.showToast('Nie udalo sie pobrac najnowszych. Sprawdz lokalny serwer CRM.', 'error');
      } finally {
        clearTimeout(slowTimer);
        this.tendersRefreshing = false;
      }
    },
    async refreshLatestTenders(days = 7) {
      if (this.tendersRefreshing) return;
      this.tendersRefreshing = true;
      this.tendersRefreshMsg = `Pobieram najnowsze przetargi z ostatnich ${days} dni...`;
      try {
        const r = await this.crmFetch(`/api/tenders/refresh?days=${encodeURIComponent(days)}&min_score=${encodeURIComponent(this.tendersFilter.minScore || 55)}`, {
          method: 'POST',
        });
        const payload = await r.json().catch(() => ({}));
        if (!r.ok || !payload.ok) {
          throw new Error(payload.error || payload.stderr || `HTTP ${r.status}`);
        }
        const count = await this.importTendersFromText(await (await this.crmFetch('../projekty/autofirma/przetargi/data/notices_2026.jsonl')).text());
        this.tendersRefreshMsg = `Odświeżono. Baza lokalna: ${payload.dataset_count || count} przetargów.`;
        this.showToast(`Pobrano najnowsze przetargi. W CRM: ${this.tenders.length}`);
      } catch (e) {
        this.tendersRefreshMsg = 'Odświeżanie wymaga lokalnego serwera CRM z endpointem API.';
        this.showToast('Nie udało się pobrać najnowszych. Uruchom: python .\\crm\\local_server.py 8010', 'error');
      } finally {
        this.tendersRefreshing = false;
      }
    },
    async probeTenderPfu(tender) {
      if (!tender?.tenderId) {
        this.showToast('Ten przetarg nie ma tenderId do sprawdzenia PFU/SWZ.', 'error');
        return;
      }
      tender.pfuChecking = true;
      this.tendersRefreshMsg = `Sprawdzam dokumenty PFU/SWZ: ${tender.noticeNumber || tender.bzpNumber || tender.tenderId}...`;
      try {
        const r = await this.crmFetch(`/api/tenders/pfu-probe?tender_id=${encodeURIComponent(tender.tenderId)}&max_docs=8`, { method: 'POST' });
        const payload = await r.json().catch(() => ({}));
        if (!r.ok || !payload.ok) throw new Error(payload.error || payload.stderr || `HTTP ${r.status}`);
        const updated = {
          ...tender,
          pfuScan: payload,
          updatedAt: nowISO(),
        };
        await DB.put('tenders', updated);
        await this.loadAll();
        this.tendersRefreshMsg = `${payload.scan?.label || 'PFU/SWZ sprawdzone'}: ${payload.scan?.reason || ''}`;
        this.showToast(payload.scan?.label || 'Sprawdzono PFU/SWZ');
      } catch (e) {
        this.tendersRefreshMsg = 'Sprawdzanie PFU/SWZ wymaga lokalnego serwera CRM i dostępu do e-Zamówień.';
        this.showToast('Nie udało się sprawdzić PFU/SWZ', 'error');
      } finally {
        tender.pfuChecking = false;
      }
    },
    async importTendersFile(ev) {
      const f = ev.target.files[0];
      if (!f) return;
      const count = await this.importTendersFromText(await f.text());
      ev.target.value = '';
      this.showToast(`Zaimportowano przetargi: ${count}`);
    },
    exportTendersCSV() {
      const headers = ['score', 'crmStatus', 'publicationDate', 'submittingOffersDate', 'orderObject', 'organizationName', 'organizationCity', 'segments', 'surface', 'pfuSwz', 'noticeNumber', 'pdfUrl', 'procedureUrl'];
      const rows = [headers.join(',')];
      for (const t of this.filteredTenders) {
        rows.push([
          t.score,
          t.crmStatus || 'new',
          t.publicationDate,
          t.submittingOffersDate,
          t.orderObject,
          t.organizationName,
          t.organizationCity,
          this.tenderSegmentLabels(t),
          this.tenderSurfaceLabel(t),
          this.tenderPfuLabel(t),
          t.noticeNumber || t.bzpNumber,
          t.pdfUrl,
          this.tenderProcedureUrl(t),
        ].map(csvEscape).join(','));
      }
      this.download(`gamak-crm-przetargi-${new Date().toISOString().split('T')[0]}.csv`, rows.join('\n'), 'text/csv');
    },
    async copyTextToClipboard(text) {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return;
      }
      const textarea = document.createElement('textarea');
      textarea.value = text;
      textarea.setAttribute('readonly', '');
      textarea.style.position = 'fixed';
      textarea.style.left = '-9999px';
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      textarea.remove();
    },
    async exportTendersEmailReport(mode = 'new') {
      const sourceItems = mode === 'visible'
        ? this.filteredTenders
        : this.filteredTenders.filter(t => !this.tenderWasReported(t));
      const items = sourceItems.slice(0, 40);
      const today = new Date().toISOString().split('T')[0];
      const batchId = `tender-report-${today}-${Date.now()}`;
      const subject = mode === 'visible'
        ? `Przetargi GAMAK - raport ${today}`
        : `Przetargi GAMAK - nowe tematy ${today}`;
      const urgent = items.filter(t => (t.score || 0) >= 80).length;
      const pfuNeeded = items.filter(t => this.tenderNeedsPfu(t)).length;
      const excluded = items.filter(t => this.tenderSurfaceStatus(t) === 'excluded').length;
      const lines = [
        `Temat: ${subject}`,
        '',
        'Cześć,',
        '',
        mode === 'visible'
          ? `Poniżej krótki raport z radaru przetargów GAMAK na ${today}.`
          : `Poniżej nowe przetargi z radaru GAMAK, których nie było jeszcze w poprzednich raportach.`,
        `Pozycje w raporcie: ${items.length}. Pilne 80+: ${urgent}. Do sprawdzenia PFU/SWZ: ${pfuNeeded}. Odrzucone materiałowo: ${excluded}.`,
        '',
      ];
      if (items.length === 0) {
        lines.push(mode === 'visible'
          ? 'Na ten moment radar nie pokazuje pasujących przetargów po aktualnych filtrach.'
          : 'Na ten moment nie ma nowych, niezaraportowanych przetargów po aktualnych filtrach.');
      } else {
        lines.push('Najważniejsze postępowania:');
        lines.push('');
        lines.push('🔔 Interesujące Przetargi');
        lines.push('');
        items.forEach((t, i) => lines.push(this.tenderMailBlock(t, i + 1), ''));
      }
      lines.push('Proponowany następny krok: sprawdzić pozycje oznaczone jako CHECK/PFU i zdecydować GO / NO-GO.');
      lines.push('');
      lines.push('Raport wygenerowany lokalnie z radaru przetargów GAMAK. Bez automatycznej wysyłki.');
      lines.push('');
      lines.push('Jak czytac ocene radaru: score 80-100 = wysoki priorytet, 55-79 = interesujace do sprawdzenia, ponizej 55 zwykle odpada. Score powstaje z tytulu, CPV, zamawiajacego, terminu ofert, technologii nawierzchni i slow wykluczajacych.');
      const report = lines.join('\n');
      try {
        await this.copyTextToClipboard(report);
        this.showToast('Raport mailowy skopiowany do schowka');
      } catch (e) {
        this.showToast('Nie udało się skopiować raportu, zapisuję plik TXT', 'error');
      }
      this.download(`gamak-raport-przetargi-mail-${mode}-${today}.txt`, report, 'text/plain');
      if (mode !== 'visible' && items.length > 0) {
        const reportedAt = nowISO();
        for (const tender of items) {
          const history = Array.isArray(tender.reportHistory) ? tender.reportHistory : [];
          await DB.put('tenders', {
            ...tender,
            reportedAt: tender.reportedAt || reportedAt,
            lastReportedAt: reportedAt,
            reportBatchId: batchId,
            reportHistory: [...history, { batchId, at: reportedAt, mode, subject }],
            updatedAt: reportedAt,
          });
        }
        await this.loadAll();
        this.tendersRefreshMsg = `Raport oznaczył jako zaraportowane: ${items.length}. Kolejny raport nowe ich nie powtórzy.`;
      }
    },
    async processCSVText(text, opts = {}) {
      const rows = parseCSV(text);
      if (rows.length === 0) return;
      const headers = rows[0].map(h => h.trim());
      const records = [];
      for (let i = 1; i < rows.length; i++) {
        const row = rows[i];
        if (row.every(v => !v)) continue;
        const obj = {};
        for (let j = 0; j < headers.length; j++) obj[headers[j]] = row[j] || '';
        records.push(obj);
      }
      const existing = this.contacts.reduce((m, c) => { if (c.email) m[c.email.trim().toLowerCase()] = c; return m; }, {});
      const force = opts.forceReplaceFields || [];
      const isForced = (f) => force.includes(f);
      // Zachowaj istniejące wartości i uzupełnij puste pola.
      const merge = (newVal, oldVal, fieldName) => {
        if (isForced(fieldName)) return (newVal !== undefined && newVal !== null) ? newVal : '';
        return oldVal || newVal || '';
      };
      const toSave = [];
      for (const r of records) {
        if (!r.email) continue;
        const e = r.email.trim().toLowerCase();
        const ex = existing[e] || {};
        const phones = (r.phones || '').split('/').map(s => s.trim()).filter(Boolean);
        const phonesMerged = isForced('phones') ? phones : (ex.phones?.length ? ex.phones : phones);
        const record = {
          ...ex,
          id: ex.id || uuid(),
          email: e,
          firstName: merge(r.firstName, ex.firstName, 'firstName'),
          lastName: merge(r.lastName, ex.lastName, 'lastName'),
          fullName: merge(r.fullName, ex.fullName, 'fullName'),
          phones: phonesMerged,
          position: merge(r.position, ex.position, 'position'),
          company: merge(r.company, ex.company, 'company'),
          location: merge(r.location, ex.location, 'location'),
          category: ex.category || r.category || 'B2B',
          status: ex.status || 'lead',  // never overwrite manual status
          tags: ex.tags || [],          // never overwrite manual tags
          notes: ex.notes || '',         // never overwrite manual notes
          msgCount: parseInt(r.msgCount || ex.msgCount || 0, 10),
          fromCount: parseInt(r.fromCount || 0, 10),
          toCount: parseInt(r.toCount || 0, 10),
          ccCount: parseInt(r.ccCount || 0, 10),
          firstSeen: r.firstSeen || ex.firstSeen || '',
          lastSeen: r.lastSeen || ex.lastSeen || '',
          customFields: ex.customFields || {},
          createdAt: ex.createdAt || nowISO(),
          updatedAt: nowISO(),
        };
        existing[e] = record;
        toSave.push(record);
      }
      await DB.bulkPut('contacts', [...new Map(toSave.map(c=>[c.email,c])).values()]);
      await this.loadAll();
      await this.ensureContactCompanies();
    },

    // === EXPORT ===
    download(filename, content, mime = 'text/plain') {
      const blob = new Blob([content], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = filename; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    },
    exportContactsCSV() {
      const headers = ['category', 'email', 'firstName', 'lastName', 'fullName', 'phones', 'position', 'company', 'location', 'status', 'tags', 'msgCount', 'firstSeen', 'lastSeen'];
      const rows = [headers.join(',')];
      for (const c of this.filteredContacts) {
        rows.push([
          csvEscape(c.category || ''), csvEscape(c.email), csvEscape(c.firstName), csvEscape(c.lastName),
          csvEscape(c.fullName), csvEscape((c.phones || []).join(' / ')), csvEscape(c.position),
          csvEscape(c.company), csvEscape(c.location), csvEscape(c.status || ''),
          csvEscape((c.tags || []).join(', ')), c.msgCount || 0, csvEscape(c.firstSeen), csvEscape(c.lastSeen),
        ].join(','));
      }
      this.download(`gamak-crm-kontakty-${new Date().toISOString().split('T')[0]}.csv`, rows.join('\n'), 'text/csv');
    },
    exportDealsCSV() {
      const headers = ['name', 'pipeline', 'stage', 'status', 'value', 'dueDate', 'companyName', 'contactEmails', 'tags', 'notes'];
      const rows = [headers.join(',')];
      for (const d of this.deals) {
        rows.push([
          csvEscape(d.name), csvEscape(d.pipelineId || ''), csvEscape(d.stage), csvEscape(d.status), d.value || 0,
          csvEscape(d.dueDate), csvEscape(d.companyName || ''),
          csvEscape(this.contactEmailsForDeal(d).join('; ')),
          csvEscape((d.tags || []).join(', ')), csvEscape(d.notes || ''),
        ].join(','));
      }
      this.download(`gamak-crm-deals-${new Date().toISOString().split('T')[0]}.csv`, rows.join('\n'), 'text/csv');
    },
    async exportAllJSON() {
      const data = {
        version: 3,
        exportedAt: nowISO(),
        contacts: this.contacts,
        companies: this.companies,
        deals: this.deals,
        tasks: this.tasks,
        activities: this.activities,
        signals: this.signals,
        tenders: this.tenders,
        pipelines: this.pipelines,
        savedViews: this.savedViews,
        customFields: this.customFields,
      };
      this.download(`gamak-crm-backup-${new Date().toISOString().split('T')[0]}.json`, JSON.stringify(data, null, 2), 'application/json');
    },
    async importJSON(ev) {
      const f = ev.target.files[0];
      if (!f) return;
      if (!confirm(`UWAGA: Import nadpisze WSZYSTKIE dane. Kontynuować?`)) {
        ev.target.value = ''; return;
      }
      const text = await f.text();
      const data = JSON.parse(text);
      const stores = ['contacts', 'companies', 'deals', 'tasks', 'activities', 'signals', 'tenders', 'pipelines', 'savedViews', 'customFields'];
      for (const s of stores) await DB.clear(s);
      for (const s of stores) {
        if (data[s] && Array.isArray(data[s]) && data[s].length > 0) {
          await DB.bulkPut(s, data[s]);
        }
      }
      await this.loadAll();
      ev.target.value = '';
      this.showToast('Zaimportowano JSON');
    },

    async resetAllData() {
      if (!confirm(`UWAGA: skasować WSZYSTKIE dane CRM (kontakty, deals, tasks, activities, pipelines, ...)?`)) return;
      if (!confirm(`To NIE da się cofnąć. Na pewno?`)) return;
      const stores = ['contacts', 'companies', 'deals', 'tasks', 'activities', 'signals', 'tenders', 'pipelines', 'savedViews', 'customFields', 'settings'];
      for (const s of stores) await DB.clear(s);
      await this.ensureDefaults();
      await this.loadAll();
      this.showToast('Wyczyszczono wszystkie dane');
    },

    // === REPORTS (Chart.js) ===
    // Chart.js zarządza własnym stanem. Zamknięty kontener nie jest opakowywany
    // w reaktywne Proxy Alpine, które koliduje z animacją i zmianą rozmiaru.
    chartInstances: Object.seal({dashboardPipeline:null,dashboardStages:null,pipelineValue:null,winRate:null,categories:null,dealsTime:null}),
    initReports() {
      // Wywołaj po przejściu do view='reports'
      this.$nextTick(() => {
        this.renderChart_pipelineValue();
        this.renderChart_winRate();
        this.renderChart_topCategories();
        this.renderChart_dealsOverTime();
      });
    },

    // === TOPBAR HELPERS (v0.3) ===
    viewLabel() {
      if (this.view === 'realizations') return this.centreLabel;
      const labels = {
        today: 'Dzisiaj',
        dashboard: 'Dashboard',
        contacts: 'Kontakty',
        pipeline: 'Pipeline',
        tasks: 'Zadania',
        companies: 'Firmy',
        reports: 'Raporty',
        settings: 'Ustawienia',
        signals: 'Sygnały',
        tenders: 'Przetargi',
      };
      return labels[this.view] || this.view;
    },

    // === DASHBOARD CHARTS (v0.3 bento layout) ===
    dashboardSubtitle() {
      const dni = ['Niedziela', 'Poniedziałek', 'Wtorek', 'Środa', 'Czwartek', 'Piątek', 'Sobota'];
      const mies = ['stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca', 'lipca', 'sierpnia', 'września', 'października', 'listopada', 'grudnia'];
      const d = new Date();
      return `${dni[d.getDay()]}, ${d.getDate()} ${mies[d.getMonth()]} ${d.getFullYear()} · ${this.deals.filter(x => x.status==='open' || !x.status).length} otwartych deali, ${this.urgentTasks.length} pilnych zadań`;
    },

    initDashboard() {
      this.$nextTick(() => {
        this.renderChart_dashboardPipeline();
        this.renderChart_dashboardStages();
      });
    },

    renderChart_dashboardPipeline() {
      const ctx = document.getElementById('chart-dashboard-pipeline');
      if (!ctx || typeof Chart === 'undefined') return;
      this.destroyChart('dashboardPipeline');

      // Bieżące wartości zapisanych szans, bez symulowania historii.
      const openDeals = this.openDealsInActivePipeline;
      const data = openDeals.map(d=>Number(d.value)||0);
      const labels = openDeals.map(d=>d.name||'Bez nazwy');

      const c2d = ctx.getContext('2d');
      const gradient = c2d.createLinearGradient(0, 0, 0, 200);
      gradient.addColorStop(0, 'rgba(8, 172, 242, 0.35)');
      gradient.addColorStop(0.5, 'rgba(124, 92, 255, 0.16)');
      gradient.addColorStop(1, 'rgba(124, 92, 255, 0)');

      const lineGradient = c2d.createLinearGradient(0, 0, ctx.width, 0);
      lineGradient.addColorStop(0, '#08acf2');
      lineGradient.addColorStop(1, '#7c5cff');

      const isDark = document.documentElement.classList.contains('dark');
      const muted = isDark ? 'rgba(203, 213, 225, 0.62)' : '#5b6478';
      const grid = isDark ? 'rgba(255, 255, 255, 0.04)' : 'rgba(15, 23, 42, 0.04)';

      this.chartInstances.dashboardPipeline = new Chart(ctx, {
        type: 'line',
        data: {
          labels,
          datasets: [{
            data,
            borderColor: lineGradient,
            backgroundColor: gradient,
            borderWidth: 2.5,
            tension: 0.4,
            fill: true,
            pointRadius: 0,
            pointHoverRadius: 6,
            pointHoverBackgroundColor: '#7c5cff',
            pointHoverBorderColor: '#fff',
            pointHoverBorderWidth: 2,
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: isDark ? '#0d0f1a' : '#fff',
              titleColor: isDark ? '#f4f7fb' : '#0a0b14',
              bodyColor: isDark ? '#cbd5e1' : '#5b6478',
              borderColor: isDark ? 'rgba(255,255,255,0.075)' : 'rgba(15,23,42,0.08)',
              borderWidth: 1,
              padding: 12,
              cornerRadius: 8,
              displayColors: false,
              callbacks: {
                label: (item) => this.formatCurrency(item.parsed.y),
              }
            }
          },
          scales: {
            x: { grid: { display: false }, ticks: { color: muted, font: { size: 11 } } },
            y: {
              grid: { color: grid, drawBorder: false },
              ticks: {
                color: muted,
                font: { size: 11 },
                callback: (v) => (v >= 1000 ? `${(v/1000).toFixed(0)}k` : v) + ' PLN'
              }
            },
          }
        }
      });
    },

    renderChart_dashboardStages() {
      const ctx = document.getElementById('chart-dashboard-stages');
      if (!ctx || typeof Chart === 'undefined') return;
      this.destroyChart('dashboardStages');

      const stages = this.activeStages;
      const labels = stages.map(s => s.name);
      const data = stages.map(s => this.dealsAtStage(s.id).reduce((sum, d) => sum + (d.value || 0), 0));
      const colors = stages.map((s, i) => {
        // Gradient cyan → violet across stages
        const t = stages.length > 1 ? i / (stages.length - 1) : 0;
        const r = Math.round(8 + (124 - 8) * t);
        const g = Math.round(172 + (92 - 172) * t);
        const b = Math.round(242 + (255 - 242) * t);
        return `rgba(${r}, ${g}, ${b}, 0.82)`;
      });

      const isDark = document.documentElement.classList.contains('dark');
      const muted = isDark ? 'rgba(203, 213, 225, 0.62)' : '#5b6478';
      const grid = isDark ? 'rgba(255, 255, 255, 0.04)' : 'rgba(15, 23, 42, 0.04)';

      this.chartInstances.dashboardStages = new Chart(ctx, {
        type: 'bar',
        data: {
          labels,
          datasets: [{
            data,
            backgroundColor: colors,
            borderRadius: 8,
            barThickness: 28,
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: isDark ? '#0d0f1a' : '#fff',
              titleColor: isDark ? '#f4f7fb' : '#0a0b14',
              bodyColor: isDark ? '#cbd5e1' : '#5b6478',
              borderColor: isDark ? 'rgba(255,255,255,0.075)' : 'rgba(15,23,42,0.08)',
              borderWidth: 1,
              padding: 10,
              cornerRadius: 8,
              displayColors: false,
              callbacks: {
                label: (item) => this.formatCurrency(item.parsed.y),
              }
            }
          },
          scales: {
            x: { grid: { display: false }, ticks: { color: muted, font: { size: 11 } } },
            y: {
              grid: { color: grid, drawBorder: false },
              ticks: { color: muted, font: { size: 11 }, callback: (v) => (v >= 1000 ? `${(v/1000).toFixed(0)}k` : v) }
            },
          }
        }
      });
    },
    destroyChart(key) {
      if (this.chartInstances[key]) {
        this.chartInstances[key].destroy();
        this.chartInstances[key] = null;
      }
    },
    renderChart_pipelineValue() {
      const ctx = document.getElementById('chart-pipeline-value');
      if (!ctx || typeof Chart === 'undefined') return;
      this.destroyChart('pipelineValue');
      const stages = this.activeStages;
      const labels = stages.map(s => s.name);
      const data = stages.map(s => this.dealsAtStage(s.id).reduce((sum, d) => sum + (d.value || 0), 0));
      const colors = stages.map(s => s.color);
      this.chartInstances.pipelineValue = new Chart(ctx, {
        type: 'bar', data: { labels, datasets: [{ label: 'Wartość (PLN)', data, backgroundColor: colors }] },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } }
      });
    },
    renderChart_winRate() {
      const ctx = document.getElementById('chart-win-rate');
      if (!ctx || typeof Chart === 'undefined') return;
      this.destroyChart('winRate');
      const won = this.deals.filter(d => d.status === 'won').length;
      const lost = this.deals.filter(d => d.status === 'lost').length;
      const open = this.deals.filter(d => d.status === 'open' || !d.status).length;
      this.chartInstances.winRate = new Chart(ctx, {
        type: 'doughnut',
        data: { labels: ['Won', 'Lost', 'Open'], datasets: [{ data: [won, lost, open], backgroundColor: ['#10b981', '#ef4444', '#94a3b8'] }] },
        options: { responsive: true, maintainAspectRatio: false }
      });
    },
    renderChart_topCategories() {
      const ctx = document.getElementById('chart-categories');
      if (!ctx || typeof Chart === 'undefined') return;
      this.destroyChart('categories');
      const counts = {};
      this.contacts.forEach(c => counts[c.category || 'inne'] = (counts[c.category || 'inne'] || 0) + 1);
      const sorted = Object.entries(counts).sort((a, b) => b[1] - a[1]);
      this.chartInstances.categories = new Chart(ctx, {
        type: 'bar',
        data: { labels: sorted.map(s => s[0]), datasets: [{ label: 'Kontakty', data: sorted.map(s => s[1]), backgroundColor: '#0284c7' }] },
        options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } }
      });
    },
    renderChart_dealsOverTime() {
      const ctx = document.getElementById('chart-deals-time');
      if (!ctx || typeof Chart === 'undefined') return;
      this.destroyChart('dealsTime');
      // Group deals by month created
      const byMonth = {};
      this.deals.forEach(d => {
        if (!d.createdAt) return;
        const key = d.createdAt.substring(0, 7); // YYYY-MM
        byMonth[key] = (byMonth[key] || 0) + 1;
      });
      const sortedKeys = Object.keys(byMonth).sort();
      this.chartInstances.dealsTime = new Chart(ctx, {
        type: 'line',
        data: { labels: sortedKeys, datasets: [{ label: 'Nowe deals', data: sortedKeys.map(k => byMonth[k]), borderColor: '#0284c7', backgroundColor: 'rgba(2,132,199,0.1)', fill: true, tension: 0.3 }] },
        options: { responsive: true, maintainAspectRatio: false }
      });
    },

    // === DARK MODE ===
    async toggleDarkMode(force) {
      this.darkMode = (force !== undefined) ? !!force : !this.darkMode;
      document.documentElement.classList.toggle('dark', this.darkMode);
      await DB.put('settings', { key: 'darkMode', value: this.darkMode });
    },

    // === KEYBOARD SHORTCUTS ===
    setupKeyboardShortcuts() {
      window.addEventListener('keydown', (e) => {
        const inInput = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName);
        // ESC zawsze działa
        if (e.key === 'Escape') {
          if (this.modal) { this.closeModal(); return; }
          if (this.showShortcutsHelp) { this.showShortcutsHelp = false; return; }
          if (this.inlineEdit) { this.cancelInlineEdit(); return; }
          if (inInput) document.activeElement.blur();
          return;
        }
        if (inInput) return;
        // Ctrl+K → focus global search
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
          e.preventDefault();
          document.querySelector('input[placeholder*="globalnie"]')?.focus();
          return;
        }
        // Single letter shortcuts
        switch (e.key) {
          case 'g': // 'g' then letter (vim-like)
            this._gPressed = true;
            setTimeout(() => this._gPressed = false, 1000);
            break;
          case 'z': if (this._gPressed) { this.view = 'today'; this._gPressed = false; } break;
          case 'y': if (this._gPressed) { this.view = 'signals'; this._gPressed = false; } break;
          case 'b': if (this._gPressed) { this.view = 'tenders'; this._gPressed = false; } break;
          case 'd': if (this._gPressed) { this.view = 'dashboard'; this.initDashboard(); this._gPressed = false; } break;
          case 'c': if (this._gPressed) { this.view = 'contacts'; this._gPressed = false; } break;
          case 'p': if (this._gPressed) { this.view = 'pipeline'; this._gPressed = false; } break;
          case 't': if (this._gPressed) { this.view = 'tasks'; this._gPressed = false; } break;
          case 'r': if (this._gPressed) { this.view = 'reports'; this.initReports(); this._gPressed = false; } break;
          case 'f': if (this._gPressed) { this.view = 'companies'; this._gPressed = false; } break;
          case 's': if (this._gPressed) { this.view = 'settings'; this._gPressed = false; } break;
          case 'n':
            if (!this._gPressed) {
              if (this.view === 'contacts') this.newContact();
              else if (this.view === 'pipeline') this.newDeal();
              else if (this.view === 'tasks') this.newTask();
              else if (this.view === 'companies') this.newCompany();
            }
            break;
          case '?':
            this.showShortcutsHelp = true;
            break;
        }
      });
    },
  };
}

window.app = app;
