/* Mission Map: the mission map, read-only, on local files (or, opened from a mission of the Squadron Ready Room, on what the pilots present at it share).
   It runs after the script of the Route Planner (the "Mission Map" profile of DCS Mission Plan), in the same page. Everything it reads or calls of the Route Planner goes
   through window.RPMM (contract 2), read afresh at each use. The closed list of names fixed by build_mission_map.py is only L (Leaflet) and the three globals that this page
   wraps (setLang, persistLayers, drawLayers): the Route Planner calls them by their global names, and its own functions are taken from RPMM. Everything else here is its own. */
(function () {
  'use strict';

  /* the marks of the flights: the table of routeMark() of the Route Planner, which RPMM does not expose (a test compares the two): [colour, dash pattern] by rank, round again after eight */
  const MARKS = [['#7f5000', '9 5'], ['#1f6b45', '12 4 2.5 4'], ['#7a2f5a', '2.5 4.5'], ['#4f5a10', '20 6'],
    ['#5a4632', '8 3 8 9'], ['#2f5f5f', '10 4 2.5 4 2.5 4'], ['#9a3d00', '5 4'], ['#6b2f8f', '16 4 2.5 4 2.5 4']];
  /* my flight and the outline (casing, rim of the points, letter), by day and at night; the other flights at night. Red and blue by day are left to the coalitions */
  /* leg: the dashes and the ring of the current leg. At night every ink is a token of the night, the same as the --mm-n-* variables of mm.css (edge is --mm-n-bg) */
  const DAY = { mine: '#1a1a1a', edge: '#f4ecd8', leg: '#ffe08a', lead: '#1f1c16' };
  const NIGHT = { mine: '#ff3a1a', other: '#b8462a', edge: '#0d0806', label: '#d84a2c', grid: '#2a130d', coast: '#a23e25' };
  const MAX_ITEMS = 30;                 // packages and opened layers together
  const ARM_MS = 3000;                  // the second touch of Remove must come within this
  const KEYS = { pk: 'mm_packages_v1', mine: 'mm_mine_v2', mine1: 'mm_mine_v1', hidden: 'mm_hidden_v1', vol: 'mm_vol_v1', day: 'mm_day_v1', fiche: 'mm_fiche_v1', legend: 'mm_legend_v1' };
  const FLINES = ['mgrs', 'diss', 'geo', 'var'];        // the lines of the flight board that can be hidden, as the data-f of linesHtml(); older names kept in the storage are ignored
  const FORMATS = ['dcs-flight-package-v2', 'dcs-flight-package-v1'];
  const THEMES = ['cw-nato', 'cw-soviet', 'modern-nato', 'modern-east'];       // the themes Mission Map offers, of those the list of the Route Planner holds
  /* the sharing through the Squadron Ready Room: where the page is served, the timings, the theatre of a mission (map_name -> the Route Planner's theatre; a closed table) */
  const SHARE_PATH = '/outils/mission-map/';
  const DRAW_MS = 3000;                 // a drawing goes this long after its last change
  const BG_MS = 300000;                 // the Battleground layer is asked for again this long after the end of the request before
  const BG_WAIT_MS = 20000;             // and given up after this
  const BG_URL = '/api/calques/battleground';
  const RETRY_MS = 15000;               // while the sharing is interrupted, a list this often
  const ME_MS = 8000;                   // /api/me must answer within this, or the page stays local
  const LAYERS_FORMAT = 'dcs-layers-v1';
  const THEATRE_OF = { 'Syria': 'Syria', 'Germany (Cold War)': 'GermanyCW', 'Caucasus': 'Caucasus', 'Marianas': 'MarianaIslands', 'Normandy': 'Normandy', 'Afghanistan': 'Afghanistan',
    'Persian Gulf': 'PersianGulf', 'Sinai': 'SinaiMap', 'Iraq': 'Iraq', 'Kola': 'Kola', 'South Atlantic': 'Falklands', 'Nevada': 'Nevada', 'The Channel': 'TheChannel', 'Marianas WWII': 'MarianaIslandsWWII' };
  const MONTHS = { fr: ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'], en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'] };

  /* ---------- texts (French and English, by CURRENT_LANG) ---------- */
  const TX = {
    fr: {
      'brand.main': 'MISSION MAP', 'brand.short': 'M·M', 'brand.sub': 'CARTE DE LA MISSION',
      'open.tip': 'Ouvrir des paquets de vol ou des calques',
      'vol': 'Vol', 'vol.tip': 'Mode vol', 'vol.on': 'En vol', 'vol.leave': 'Quitter', 'vol.leave.tip': 'Quitter le mode vol',
      'local': 'Fichiers ouverts sur cet appareil : rien n\'est partagé.',
      'sec.pk': '01 Paquets', 'sec.ly': '02 Calques', 'n.fl.1': '{n} vol', 'n.fl.n': '{n} vols',
      'act.replace': 'Remplacer', 'act.remove': 'Retirer', 'act.confirm': 'Confirmer',
      'fl.mine': 'Mon vol', 'fl.eye': 'Montrer ou masquer', 'fl.pts': 'Les points', 'fl.noroute': 'sans route',
      'th.n': 'N°', 'th.pt': 'Point', 'th.alt': 'Alt.', 'th.t': 'T+',
      'm': 'm', 'm.agl': 'm sol',
      'src.drawn': 'dessiné',
      'bg.name': 'Battleground', 'bg.ro': 'Lecture seule', 'bg.ro.at': 'Lecture seule · à jour à {h}', 'bg.reload': 'Recharger',
      'bg.ok': 'Battleground à jour ✓', 'bg.err': 'Battleground indisponible\u00a0: le dernier calque reçu reste affiché',
      'import': '+ Ouvrir un paquet ou un calque',
      'readonly': 'Lecture seule : les routes des paquets ne se modifient pas. Le dessin et la règle restent ceux du Route Planner.',
      'charts': 'Charts — {name}',
      'bd.name': 'Planchette de vol', 'bd.fold': 'Replier', 'bd.open': 'Ouvrir', 'bd.next': 'Prochain {i}/{n}', 'bd.point': 'Point {i}/{n}', 'bd.prev': 'Précédent', 'bd.passed': '{name} passé', 'bd.pass': 'Passé',
      'bd.last': 'Dernier point', 'bd.to': 'Prochain\u00a0: {name}', 'bd.which': 'Quel est ton vol\u00a0?', 'bd.mine': 'C\'est mon vol', 'bd.change': 'Changer de vol', 'bd.aim': 'Recentrer',
      'wake.on': 'ÉCRAN GARDÉ ALLUMÉ', 'wake.off': 'ÉCRAN : VEILLE DU SYSTÈME',
      'f.close': 'Fermer', 'f.geo': 'Géographiques', 'f.hdg.t': 'cap vrai', 'f.hdg.m': 'cap mag.', 'f.dist': 'Distance',
      'f.diss': 'DISS-15 · depuis {name}', 'f.north.m': ' · nord mag.', 'f.north.g': ' · nord grille', 'f.t': 'T+', 'f.var': 'Déclinaison',
      'th.moved': 'Carte passée sur {theatre}.', 'th.other': 'Autres théâtres :',
      'day': 'Mode jour', 'night': 'Mode nuit', 'f.cfg': 'Lignes de la planchette', 'f.lines': ['MGRS', 'DISS-15', 'Géographiques', 'Déclinaison'],
      'err.read': 'Fichier illisible : {file}.',
      'err.format': '{file} : ce n\'est pas un paquet de vol.',
      'err.theatre': '{file} : théâtre inconnu ou sans projection DCS ({theatre}).',
      'err.noflight': '{file} : aucun vol avec une route lisible.',
      'err.dup': 'Ce paquet est déjà ouvert.', 'err.dupLayer': 'Ce calque est déjà ouvert.',
      'err.max': 'Trente paquets et calques au plus : retirez-en un d\'abord.',
      'err.replaceKind': 'Remplacer attend un paquet de vol.',
      'err.cf': '⚠ Fichier CombatFlite non reconnu.', 'err.cfBrowser': '⚠ Ce navigateur ne sait pas lire les fichiers CombatFlite.',
      'err.store': 'Stockage plein ou absent : ce que vous ouvrez ne sera pas gardé après un rechargement.',
      'share.on': 'Partagé', 'share.pill': 'Partagé · {title}', 'share.pill.off': 'Partage interrompu', 'share.title': 'MISSION DE LA READY ROOM',
      'share.band': 'Partagé par la Ready Room · {p} paquet(s), {c} calque(s)', 'share.all': 'Tout ce qu\'un présent importe est visible de tous.',
      'share.choose': 'Changer de mission', 'share.local': 'Mes fichiers locaux', 'share.mine.h': 'Mes missions de la semaine', 'share.mine.bt': 'Mes missions', 'share.next': 'PROCHAINE',
      'share.counts': '{p} paquet(s), {c} calque(s)', 'share.none': 'Aucune mission où tu es présent d\'ici 7 jours.', 'share.you': 'Toi', 'share.mine': 'À MOI',
      'share.drawing': 'Dessin de {name}', 'share.rename': 'Renommer', 'share.other': 'Autre théâtre : {theatre} — non tracé.',
      'share.import': '+ Importer un paquet ou un calque',
      'share.maybe': 'Inscrit « peut-être » : tu vois les dépôts, tu n\'en fais pas ; ton dessin reste sur cet écran.',
      'share.denied': 'Réservé aux inscrits de la mission.', 'share.big': 'Fichier trop gros : 10 Mio au plus.',
      'share.later': 'Partage interrompu : réessaie à son retour.', 'share.lost': 'Partage interrompu : la carte garde ce qu\'elle a.',
      'share.back': 'Partage rétabli.', 'share.session': 'Session expirée : recharge la page.',
      'n.ly.1': '{n} calque', 'n.ly.n': '{n} calques', 'lg.manage': 'Gérer', 'lg.fold': 'Replier la légende', 'lg.unfold': 'Déplier la légende', 'lg.name': 'Légende', 'lg.menu': 'Missions'
    },
    en: {
      'brand.main': 'MISSION MAP', 'brand.short': 'M·M', 'brand.sub': 'THE MISSION MAP',
      'open.tip': 'Open flight packages or layers',
      'vol': 'Flight', 'vol.tip': 'Flight mode', 'vol.on': 'In flight', 'vol.leave': 'Leave', 'vol.leave.tip': 'Leave flight mode',
      'local': 'Files opened on this device: nothing is shared.',
      'sec.pk': '01 Packages', 'sec.ly': '02 Layers', 'n.fl.1': '{n} flight', 'n.fl.n': '{n} flights',
      'act.replace': 'Replace', 'act.remove': 'Remove', 'act.confirm': 'Confirm',
      'fl.mine': 'My flight', 'fl.eye': 'Show or hide', 'fl.pts': 'The points', 'fl.noroute': 'no route',
      'th.n': 'No.', 'th.pt': 'Point', 'th.alt': 'Alt.', 'th.t': 'T+',
      'm': 'm', 'm.agl': 'm AGL',
      'src.drawn': 'drawn',
      'bg.name': 'Battleground', 'bg.ro': 'Read-only', 'bg.ro.at': 'Read-only · updated {h}', 'bg.reload': 'Reload',
      'bg.ok': 'Battleground up to date ✓', 'bg.err': 'Battleground unavailable: the last layer received stays on the map',
      'import': '+ Open a package or a layer',
      'readonly': 'Read-only: the routes of the packages cannot be edited. Drawing and the ruler stay those of the Route Planner.',
      'charts': 'Charts — {name}',
      'bd.name': 'Flight board', 'bd.fold': 'Fold', 'bd.open': 'Open', 'bd.next': 'Next {i}/{n}', 'bd.point': 'Point {i}/{n}', 'bd.prev': 'Previous', 'bd.passed': '{name} passed', 'bd.pass': 'Passed',
      'bd.last': 'Last point', 'bd.to': 'Next: {name}', 'bd.which': 'Which flight is yours?', 'bd.mine': 'This is my flight', 'bd.change': 'Change flight', 'bd.aim': 'Recentre',
      'wake.on': 'SCREEN KEPT ON', 'wake.off': 'SCREEN: SYSTEM SLEEP',
      'f.close': 'Close', 'f.geo': 'Lat / long', 'f.hdg.t': 'true hdg', 'f.hdg.m': 'mag. hdg', 'f.dist': 'Distance',
      'f.diss': 'DISS-15 · from {name}', 'f.north.m': ' · mag. north', 'f.north.g': ' · grid north', 'f.t': 'T+', 'f.var': 'Variation',
      'th.moved': 'Map moved to {theatre}.', 'th.other': 'Other theatres:',
      'day': 'Day mode', 'night': 'Night mode', 'f.cfg': 'Board lines', 'f.lines': ['MGRS', 'DISS-15', 'Latitude/longitude', 'Variation'],
      'err.read': 'Unreadable file: {file}.',
      'err.format': '{file}: not a flight package.',
      'err.theatre': '{file}: unknown theatre, or no DCS projection ({theatre}).',
      'err.noflight': '{file}: no flight with a readable route.',
      'err.dup': 'This package is already open.', 'err.dupLayer': 'This layer is already open.',
      'err.max': 'At most thirty packages and layers: remove one first.',
      'err.replaceKind': 'Replace expects a flight package.',
      'err.cf': '⚠ Unrecognised CombatFlite file.', 'err.cfBrowser': '⚠ This browser cannot read CombatFlite files.',
      'err.store': 'Storage full or missing: what you open will not be kept after a reload.',
      'share.on': 'Shared', 'share.pill': 'Shared · {title}', 'share.pill.off': 'Sharing interrupted', 'share.title': 'READY ROOM MISSION',
      'share.band': 'Shared through the Ready Room · {p} package(s), {c} layer(s)', 'share.all': 'Whatever a pilot present imports, everyone sees.',
      'share.choose': 'Change mission', 'share.local': 'My local files', 'share.mine.h': 'My missions this week', 'share.mine.bt': 'My missions', 'share.next': 'NEXT',
      'share.counts': '{p} package(s), {c} layer(s)', 'share.none': 'No mission where you are present in the next 7 days.', 'share.you': 'You', 'share.mine': 'MINE',
      'share.drawing': 'Drawing by {name}', 'share.rename': 'Rename', 'share.other': 'Another theatre: {theatre} — not drawn.',
      'share.import': '+ Import a package or a layer',
      'share.maybe': 'Signed up as "maybe": you see what is shared, you cannot share; your drawing stays on this screen.',
      'share.denied': 'For the pilots signed up for the mission.', 'share.big': 'File too large: 10 MiB at most.',
      'share.later': 'Sharing interrupted: try again when it is back.', 'share.lost': 'Sharing interrupted: the map keeps what it has.',
      'share.back': 'Sharing back.', 'share.session': 'Session expired: reload the page.',
      'n.ly.1': '{n} layer', 'n.ly.n': '{n} layers', 'lg.manage': 'Manage', 'lg.fold': 'Fold the legend', 'lg.unfold': 'Unfold the legend', 'lg.name': 'Legend', 'lg.menu': 'Missions'
    }
  };
  function tr(k, a) {
    const d = TX[RPMM.lang()] || TX.fr;
    let s = d[k] != null ? d[k] : TX.fr[k];
    if (s == null) return k;
    if (a) s = s.replace(/\{(\w+)\}/g, function (m, x) { return a[x] != null ? a[x] : ''; });
    return s;
  }

  /* ---------- small helpers ---------- */
  const $ = function (id) { return document.getElementById(id); };
  function mmEsc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', '\'': '&#39;' }[c]; }); }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function isNum(v) { return typeof v === 'number' && isFinite(v); }
  function isObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }
  function hhmm() { const d = new Date(); return pad2(d.getHours()) + ':' + pad2(d.getMinutes()); }
  function hash53(str) {
    let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
    for (let i = 0; i < str.length; i++) {
      const ch = str.charCodeAt(i);
      h1 = Math.imul(h1 ^ ch, 2654435761); h2 = Math.imul(h2 ^ ch, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(16);
  }
  /* T+h:mm, the minutes rounded to the nearest */
  function tplus(sec) {
    const m = Math.round(sec / 60);
    return 'T+' + Math.floor(m / 60) + ':' + pad2(m % 60);
  }
  function altTxt(q) { return Math.round(q.alt) + ' ' + (q.altType === 'RADIO' ? tr('m.agl') : tr('m')); }
  function theatreKnown(id) { return typeof id === 'string' && RPMM.theatres().some(function (x) { return x.id === id; }); }
  function curTh() { return RPMM.state().theatre; }
  /* the label of a theatre as the list of the Route Planner writes it, then its identifier when that says something more */
  function thName(id) {
    const o = Array.from($('theatre').options).find(function (x) { return x.value === id; }), lbl = o ? o.textContent.trim() : '';
    return lbl && lbl !== id ? lbl + ' (' + id + ')' : id;
  }

  /* ---------- the state ---------- */
  const ST = {
    pk: [],                // the open packages (the reduced form, and .fl: the flights ready to draw)
    mines: {},             // theatre -> the key of my flight there (the star: one per theatre); ST.mine is the one of the theatre shown
    get mine() { return this.mines[curTh()] || null; },
    set mine(k) { if (k) this.mines[curTh()] = k; else delete this.mines[curTh()]; },
    hidden: new Set(),     // the keys of the hidden flights
    open: new Set(),       // the flights whose points are listed
    th: null,              // the theatre of the map as last seen (the Route Planner's: RPMM.state().theatre)
    want: null,            // the theatre named by the last file accepted in the opening in progress
    vol: false, next: 1, sel: null, cfg: false, day: false, fs: false,
    side: false, low: false, tall: false, w: 0,       // the shape of the screen as the flight board reads it, and the width it was read at
    sig: '', blurTimer: 0,  // what the content of the board was written for; the reading of the shape waiting after a field lost the focus
    bopen: true,            // the flight board open or folded: one state, decided on entering flight mode; turning the screen keeps it
    picking: false,         // the list of the flights asked for by "Change flight", the star kept
    view: '', point: '',    // what the flight board last showed (to keep its scroll)
    see: false,             // the next point is to be brought into sight where the list scrolls by itself
    from: null,             // the control of the flight board a gesture was made on
    gridNight: false,      // the night the grid was last drawn for
    pre: false,            // the full map of the Route Planner as it was when flight mode opened
    syn: false,            // a click Mission Map sends itself to the full-map button
    chartAt: null,         // the point of the flight board that the charts button was made for
    hide: new Set(),       // the lines of the flight board that are hidden (FLINES)
    arm: null,             // { id, until }: a Remove waiting for its second touch
    lyr: [],               // the Leaflet groups drawn for the flights
    dep: { squares: [], labels: [], dots: [], tracks: [] },      // what is laid out in screen pixels: the letter squares and the labels of the points; the points and the tracks they keep clear of
    leg: null,             // the highlighted leg and the ring on the next point
    wake: null, wakeOn: false, wakeBusy: false, wakeMsg: null, wakeTimer: 0,
    ready: false,          // what the page keeps may be written: the device settings have been read (in the shared mode, once the first list is in)
    lsig: '', storeWarned: false, storePending: false, busy: false, pick: null, armTimer: 0, rt: 0
  };

  /* ---------- the sharing through the Squadron Ready Room: its state ---------- */
  const SH = {
    mode: 'local',         // 'local' (the page of today) | 'choose' (my missions of the week) | 'shared' (the packages and layers of one mission)
    decided: false,        // the mode is known: until then the panel shows neither package nor layer
    event: '', occ: '',    // the mission shown (shared)
    me: null, re: null,    // /api/me, and the rule of the callsign made from its name_prefixes
    mission: null, missions: [], theatre: '',
    init: false,           // the mission has been read (shared) or the list of missions (choose)
    present: false,        // I am present at the mission (it is in my missions); otherwise a reader
    denied: '',            // the text of the refusal: the mission shows nothing
    deps: [],              // the deposits of the last list (the most recent first), `paquet` and `calque` only
    cache: new Map(),      // deposit id -> what its content gave ({ sha, text, red, sig, layers, drawn, ro }); in memory only, never in the storage
    layerDep: new Map(),   // layer id (as in CF_LAYERS) -> the deposit it comes from
    rawIds: new Set(),     // the ids layers have in the deposits (the duplicate check of an import)
    sig: '', laySig: '', applied: false, restored: false,
    off: false, toldSession: false, retry: 0, es: null, busy: false, again: false,
    ren: null,             // { value }: the name of my drawing being edited
    others: [],            // the layers of the other deposits, as CF_LAYERS holds them (read-only copies)
    snap: [],              // my drawn layers, as the last change of this page left them
    arr: null,             // the array CF_LAYERS was when the page last set it (another one: the Route Planner replaced it)
    vis: new Map(),        // layer id -> the eye of this screen (the layers of the others keep it from one list to the next); in memory only
    wrapped: false, logged: false, guarding: false,
    kept: { mines: {}, hidden: [] },       // what the device settings hold for flights this session does not know (a shared session writes them back as they were)
    dr: { id: null, nom: '', sha: '', body: '', fp: '[]', dirty: false, last: '', timer: 0, busy: 0, done: 0 }       // my drawing deposit
  };

  /* ---------- the storage: what the page keeps (the profile prefixes every key with "mm.") ---------- */
  function lsGet(k) {
    try { const raw = localStorage.getItem(k); return raw ? JSON.parse(raw) : null; } catch (e) { return null; }
  }
  function lsSet(k, v) {
    try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { warnStore(); return false; }
  }
  /* the warning joins the messages of the opening in progress (never covered by another one); outside an opening it shows alone. It counts as said once it is shown. */
  function warnStore() {
    if (ST.storeWarned) return;
    if (ST.busy) { ST.storePending = true; return; }
    ST.storeWarned = true;
    RPMM.showToast(tr('err.store'), { type: 'err' });
  }
  function persist() {
    if (!ST.ready) return;
    const local = SH.mode === 'local';
    if (local) lsSet(KEYS.pk, { format: 'mm-packages-v1', packages: ST.pk.map(function (p) {
      return { id: p.id, file: p.file, openedAt: p.openedAt, theatre: p.theatre, missionDate: p.missionDate, flights: p.flights };
    }) });
    /* the device settings: those of the flights of a shared mission are added to the ones the device holds for other flights, which stay as they were */
    lsSet(KEYS.mine, local ? ST.mines : Object.assign({}, SH.kept.mines, ST.mines));
    lsSet(KEYS.hidden, { format: 'mm-hidden-v1', keys: local ? Array.from(ST.hidden) : Array.from(ST.hidden).concat(SH.kept.hidden.filter(function (k) { return !ST.hidden.has(k); })) });
    persistVol();
  }
  function persistVol() { if (!ST.ready) return; lsSet(KEYS.vol, { format: 'mm-vol-v1', on: ST.vol, key: ST.mine, i: ST.next }); }

  /* ---------- reading a package ---------- */
  function routePoints(route, theatre) {
    const out = [];
    if (!isObj(route) || !isObj(route.points)) return out;
    Object.keys(route.points).map(Number).filter(function (n) { return isFinite(n); }).sort(function (a, b) { return a - b; }).forEach(function (n) {
      const p = route.points[String(n)];
      if (!isObj(p) || !isNum(p.x) || !isNum(p.y) || !projects(theatre, p)) return;
      out.push({ name: typeof p.name === 'string' ? p.name : '', x: p.x, y: p.y, alt: isNum(p.alt) ? p.alt : 0, altType: p.alt_type === 'RADIO' ? 'RADIO' : 'BARO', speed: isNum(p.speed) && p.speed > 0 ? p.speed : 0 });
    });
    return out;
  }
  /* v2: the type of units[0]; v1: aircraftType (each by its own format) */
  function unitType(f, format) {
    if (format === 'dcs-flight-package-v1') return typeof f.aircraftType === 'string' ? f.aircraftType : '';
    return Array.isArray(f.units) && isObj(f.units[0]) && typeof f.units[0].type === 'string' ? f.units[0].type : '';
  }
  /* a point whose coordinates do not project (the latitude or the longitude is not a finite number) is unreadable: it is left out like a point without x/y */
  function projects(theatre, q) {
    try { const c = RPMM.dcsToLl(theatre, q.x, q.y); return !!c && isFinite(c.lat) && isFinite(c.lon) && typeof c.lat === 'number' && typeof c.lon === 'number'; } catch (e) { return false; }
  }
  /* a package file's JSON -> { theatre, missionDate, flights } (the reduced form), or { err, args } */
  function reducePackage(d, file) {
    if (!isObj(d) || FORMATS.indexOf(d.format) < 0) return { err: 'err.format', args: { file: file } };
    if (!theatreKnown(d.theatre) || !RPMM.dissTheatreOk(d.theatre)) return { err: 'err.theatre', args: { file: file, theatre: String(d.theatre) } };
    const flights = [];
    (Array.isArray(d.flights) ? d.flights : []).forEach(function (f) {
      if (!isObj(f) || typeof f.groupName !== 'string' || f.groupName.trim() === '') return;
      flights.push({ name: f.groupName, type: unitType(f, d.format), n: Array.isArray(f.units) && f.units.length > 0 ? f.units.length : 1,
        coalition: typeof f.coalition === 'string' ? f.coalition : '', points: routePoints(f.route, d.theatre) });
    });
    if (!flights.some(function (f) { return f.points.length >= 2; })) return { err: 'err.noflight', args: { file: file } };
    return { theatre: d.theatre, missionDate: typeof d.missionDate === 'string' ? d.missionDate : '', flights: flights };
  }
  /* a package kept by a previous visit -> the same, or null */
  function cleanStored(p) {
    if (!isObj(p) || typeof p.id !== 'string' || !theatreKnown(p.theatre) || !RPMM.dissTheatreOk(p.theatre) || !Array.isArray(p.flights)) return null;
    const flights = [];
    p.flights.forEach(function (f) {
      if (!isObj(f) || typeof f.name !== 'string' || !Array.isArray(f.points)) return;
      const pts = f.points.filter(function (q) { return isObj(q) && isNum(q.x) && isNum(q.y) && projects(p.theatre, q); }).map(function (q) {
        return { name: typeof q.name === 'string' ? q.name : '', x: q.x, y: q.y, alt: isNum(q.alt) ? q.alt : 0, altType: q.altType === 'RADIO' ? 'RADIO' : 'BARO', speed: isNum(q.speed) && q.speed > 0 ? q.speed : 0 };
      });
      flights.push({ name: f.name, type: typeof f.type === 'string' ? f.type : '', n: isNum(f.n) && f.n >= 1 ? Math.floor(f.n) : 1, coalition: typeof f.coalition === 'string' ? f.coalition : '', points: pts });
    });
    if (!flights.length) return null;
    return { id: p.id, file: typeof p.file === 'string' ? p.file : '', openedAt: typeof p.openedAt === 'string' ? p.openedAt : '', theatre: p.theatre, missionDate: typeof p.missionDate === 'string' ? p.missionDate : '', flights: flights };
  }
  /* the flights of a package, ready to draw: positions, and the time since departure of each point (T+) by the timing rule of the Route Planner */
  function decorate(p) {
    const seen = {};
    p.fl = p.flights.map(function (f) {
      let key = p.id + '|' + f.name;
      seen[key] = (seen[key] || 0) + 1;
      if (seen[key] > 1) key += '#' + seen[key];
      const o = { key: key, pkg: p, name: f.name, type: f.type, n: f.n, points: f.points, noRoute: f.points.length < 2, ll: [], el: [], tp: [], total: 0 };
      if (!o.noRoute) {
        const P = f.points.map(function (q, i) {
          const c = RPMM.dcsToLl(p.theatre, q.x, q.y), pt = { lat: c.lat, lon: c.lon };
          if (i >= 1 && q.speed > 0) pt.gs = Math.round(q.speed * 3.6);
          return pt;
        });
        o.ll = P.map(function (pt) { return [pt.lat, pt.lon]; });
        o.el = RPMM.rtmCompute(P, 220, 15).el;
        o.tp = o.el.map(tplus);
        o.total = o.el[o.el.length - 1];
      }
      return o;
    });
  }
  function allFlights() { const a = []; ST.pk.forEach(function (p) { p.fl.forEach(function (f) { a.push(f); }); }); return a; }
  function pkHere() { return ST.pk.filter(function (p) { return p.theatre === curTh(); }); }
  /* a package of another theatre than the mission's: listed, never drawn (only when the mission has a theatre; without one the page does what it does today) */
  function isOther(p) { return SH.mode === 'shared' && !!SH.theatre && !p.bad && p.theatre !== SH.theatre; }
  function shownFlights() { return allFlights().filter(function (f) { return f.pkg.theatre === curTh() && !isOther(f.pkg); }); }
  function flightOf(key) { return allFlights().find(function (f) { return f.key === key; }) || null; }
  function total() { return ST.pk.length + RPMM.layers().filter(function (l) { return l.source && l.source.kind === 'combatflite'; }).length; }

  /* ---------- the marks: a letter, and for the flights that are not mine a colour and a dash pattern ---------- */
  /* A to Z, then AA, AB... */
  function letterOf(k) {
    let s = '';
    for (let n = k + 1; n > 0; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + (n - 1) % 26) + s;
    return s;
  }
  /* the rank of a flight is its place among the flights of the theatre shown, hidden and routeless ones too: in a shared mission that is the order of the deposits, the same for everyone */
  function markOf(f, night) {
    const k = Math.max(0, shownFlights().findIndex(function (z) { return z.key === f.key; })), mine = f.key === ST.mine, m = MARKS[k % MARKS.length];
    return { letter: letterOf(k), color: night ? (mine ? NIGHT.mine : NIGHT.other) : (mine ? DAY.mine : m[0]), dash: mine ? null : m[1],
      edge: night ? NIGHT.edge : DAY.edge, width: mine ? 4 : 2.5, casing: mine ? 8 : 6.5, casingOpacity: mine ? 1 : 0.85 };
  }
  /* flight mode in its night red (not the day mode) */
  function isNight() { return ST.vol && !ST.day; }
  /* The grid of the Route Planner is one canvas with inks written in its code: at night its context gives each ink the night colour that its role has (lines, figures and their
     cartouches, letters of the 100 km squares, limits of the zones). By day every ink goes through unchanged. An ink that is not listed takes the darkest line at night. */
  const GRID_NIGHT = {
    fillStyle: { 'rgba(20,20,16,.7)': NIGHT.edge + 'e6', 'rgba(240,232,214,.85)': NIGHT.edge + 'e6',         // the cartouche of a figure
      '#f0e8d6': NIGHT.label, '#1f1c16': NIGHT.label,                                                         // the figure
      'rgba(240,232,214,.55)': NIGHT.coast, 'rgba(31,28,22,.30)': NIGHT.coast },                             // the letters of a square
    strokeStyle: { 'rgba(240,232,214,.85)': NIGHT.grid, 'rgba(31,28,22,.62)': NIGHT.grid,                    // the lines
      'rgba(20,20,16,.45)': NIGHT.edge + '99', 'rgba(240,232,214,.55)': NIGHT.edge + '99',                   // their halo
      'rgba(168,53,36,.75)': NIGHT.coast }                                                                    // the limits of the zones and bands
  };
  function nightGrid() {
    const cv = document.querySelector('.mgrs-canvas');
    if (!cv) return;
    const real = cv.getContext('2d');
    const ctx = new Proxy(real, {
      get: function (t, k) { const v = t[k]; return typeof v === 'function' ? v.bind(t) : v; },
      set: function (t, k, v) { t[k] = isNight() && GRID_NIGHT[k] ? GRID_NIGHT[k][v] || NIGHT.grid : v; return true; }
    });
    cv.getContext = function () { return ctx; };
  }
  /* the grid is drawn again as soon as the night comes or goes */
  function gridFollows() {
    if (ST.gridNight === isNight()) return;
    ST.gridNight = isNight();
    RPMM.map().fire('move');
    if (threatZone) threatZone.redraw();
  }

  /* ---------- the threats: the circles of the Route Planner hatched, edged and labelled, the seen zone hatched ---------- */
  /* No name of the Route Planner is read: everything starts at the 'layeradd' event of the map. A threat circle is known by its class, the seen zone by its pane and its createTile. */
  const TAG_MIN_PX = 24;                // under this radius on the screen the symbol covers the ring: no label
  const TAG_LIFT_PX = 52;               // a label never sits closer than this to the symbol
  const REDRAW_WAIT_MS = 2500;          // the fire ranges changed: the time left to the Route Planner to redraw the zone by itself
  let threatZone = null, threatTags = function () {};
  /* The tile of the seen zone, as the Route Planner paints it, becomes the stencil of a hatching within the fire ranges, and outside them (what only a radar sees) of a plain veil by day,
     of dots at night (a veil would lift the ground of the night above its ceiling).
     disks: the fire ranges as [x, y, rx, ry] in the pixels of the tile. The pattern is 8 px in a tile of 256: the lines run on from one tile to the next */
  function hatchTile(cv, disks) {
    const night = isNight(), ink = getComputedStyle(document.body).getPropertyValue(night ? '--mm-n-draw' : '--mm-thr').trim();
    const pat = document.createElement('canvas');
    pat.width = pat.height = 8;
    const x = pat.getContext('2d');
    x.strokeStyle = ink; x.globalAlpha = night ? 0.6 : 0.85; x.lineWidth = night ? 1.4 : 1.7;
    x.beginPath();
    [[-2, 2, 2, -2], [0, 8, 8, 0], [6, 10, 10, 6]].forEach(function (q) { x.moveTo(q[0], q[1]); x.lineTo(q[2], q[3]); });
    x.stroke();
    const fire = new Path2D();
    disks.forEach(function (d) { fire.moveTo(d[0] + d[2], d[1]); fire.ellipse(d[0], d[1], d[2], d[3], 0, 0, 2 * Math.PI); });
    const paint = document.createElement('canvas');
    paint.width = cv.width; paint.height = cv.height;
    const g = paint.getContext('2d');
    if (night) {       // two dots in 8 px, none under the hatching
      const dots = document.createElement('canvas');
      dots.width = dots.height = 8;
      const d = dots.getContext('2d');
      d.fillStyle = ink; d.globalAlpha = 0.75; d.fillRect(1, 1, 1.5, 1.5); d.fillRect(5, 5, 1.5, 1.5);
      g.fillStyle = g.createPattern(dots, 'repeat'); g.fillRect(0, 0, cv.width, cv.height);
      g.globalCompositeOperation = 'destination-out'; g.fill(fire); g.globalCompositeOperation = 'source-over';
    } else { g.fillStyle = ink; g.globalAlpha = 0.16; g.fillRect(0, 0, cv.width, cv.height); }       // the veil, everywhere by day
    g.globalAlpha = 1;
    g.clip(fire); g.fillStyle = g.createPattern(pat, 'repeat'); g.fillRect(0, 0, cv.width, cv.height);
    const c = cv.getContext('2d');
    for (let i = 0; i < 3; i++) c.drawImage(cv, 0, 0);       // the tint is translucent: piled up, the stencil is nearly opaque
    c.globalCompositeOperation = 'source-in'; c.drawImage(paint, 0, 0);
    return cv;
  }
  function threats() {
    const map = RPMM.map(), pane = map.getPane('threats'), tagPane = map.createPane('mm-thr-tags'), tags = new Map();       // circle -> its label
    tagPane.style.zIndex = 590; tagPane.style.pointerEvents = 'none';       // under the labels of the flights
    const defs = document.createElement('div');
    defs.innerHTML = '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><pattern id="mm-hatch" width="10" height="10" patternUnits="userSpaceOnUse">' +
      '<path d="M-2 2L2 -2M0 10L10 0M8 12L12 8"/></pattern></defs></svg>';
    document.body.appendChild(defs.firstChild);
    const ranges = new Map();       // fire circle -> its bounds
    let drawn = '', wait = 0;       // the fire ranges the zone was last redrawn with
    function rangesKey() {
      return Array.from(ranges.keys(), function (c) { const p = c.getLatLng(); return p.lat + ',' + p.lng + ',' + c.getRadius(); }).sort().join(';');
    }
    /* A change of the fire ranges comes with a redraw of the zone by the Route Planner (at once, or when the new grid is in); only when none came is it asked here */
    function rangesChanged() {
      clearTimeout(wait);
      wait = setTimeout(function () { if (threatZone && drawn !== rangesKey()) threatZone.redraw(); }, REDRAW_WAIT_MS);
    }
    function disksOf(coords) {
      return Array.from(ranges.values(), function (b) {
        const a = map.project(b.getNorthWest(), coords.z), z = map.project(b.getSouthEast(), coords.z);
        return [(a.x + z.x) / 2 - coords.x * 256, (a.y + z.y) / 2 - coords.y * 256, (z.x - a.x) / 2, (z.y - a.y) / 2];
      });
    }
    function itemAt(p) {
      for (const y of RPMM.layers()) if (y.visible) for (const i of y.items) if (i.type === 'symbol' && i.threat && i.lat === p.lat && i.lon === p.lng) return i;
      return null;
    }
    function tagHtml(circle) {
      const it = itemAt(circle.getLatLng()), name = it && typeof it.name === 'string' ? it.name.trim() : '';
      return (name ? '<b>' + mmEsc(name) + '</b>' : '') + '<em>' + mmEsc(RPMM.fmtDist(circle.getRadius() / 1000)) + '</em>';
    }
    /* at the top of the circle, never over the symbol */
    function place(tag, circle) {
      const px = map.latLngToContainerPoint(circle.getLatLng()).y - map.latLngToContainerPoint(tag.top).y, el = tag.marker.getElement();
      if (!el) return;
      el.style.display = px < TAG_MIN_PX ? 'none' : '';
      el.firstChild.style.marginTop = Math.min(0, px - TAG_LIFT_PX) + 'px';
    }
    threatTags = function () {       // the name, the language or the distance unit may have changed
      tags.forEach(function (tag, circle) {
        const html = tagHtml(circle), el = tag.marker.getElement();
        if (el && html !== tag.html) { tag.html = html; el.firstChild.innerHTML = html; }
        place(tag, circle);
      });
    };
    let queued = false;
    function later() {
      if (queued) return;
      queued = true;
      setTimeout(function () { queued = false; threatTags(); }, 0);
    }
    function circleAdded(l) {
      const it = itemAt(l.getLatLng()), radar = !!it && /^.{4}ESR/.test(it.sidc), det = !!l.options.dashArray || radar;       // a radar does not fire, however its ring is drawn
      l.getElement().classList.add(det ? 'mm-thr-det' : 'mm-thr-fire');
      const edge = L.circle(l.getLatLng(), { pane: 'threats', radius: l.getRadius(), interactive: false, fill: false, className: 'mm-thr-edge' }).addTo(map);
      edge.bringToBack();       // never over a circle nor a hatching
      if (!det) { ranges.set(l, l.getBounds()); rangesChanged(); }
      if (!det || radar) {
        const top = L.latLng(l.getBounds().getNorth(), l.getLatLng().lng), html = tagHtml(l);
        const tag = { top: top, html: html, marker: L.marker(top, { pane: 'mm-thr-tags', interactive: false, keyboard: false, icon: L.divIcon({ className: 'mm-thr-tag', iconSize: [0, 0], html: '<span>' + html + '</span>' }) }) };
        tags.set(l, tag);
        tag.marker.addTo(map);
        place(tag, l);
      }
      l.once('remove', function () {
        map.removeLayer(edge);
        if (ranges.delete(l)) rangesChanged();
        if (tags.has(l)) { map.removeLayer(tags.get(l).marker); tags.delete(l); }
      });
    }
    function zoneAdded(l) {
      threatZone = l; pane.classList.add('mm-thr-seen');
      l.once('remove', function () { threatZone = null; pane.classList.remove('mm-thr-seen'); });
      if (l.mmHatched) return;
      const make = l.createTile, redraw = l.redraw;
      l.mmHatched = true;
      l.createTile = function (coords) { return hatchTile(make.call(this, coords), disksOf(coords)); };       // one argument: Leaflet counts them
      l.redraw = function () { drawn = rangesKey(); return redraw.call(this); };
      l.redraw();
    }
    function added(l) {
      const o = l.options || {};
      if (o.className === 'thr-circle') circleAdded(l);
      else if (o.pane === 'threats' && l.createTile) zoneAdded(l);
      later();       // the Route Planner adds its layers again when an item changes: a name may have changed
    }
    map.on('layeradd', function (e) { added(e.layer); });
    map.on('zoomend', function () { tags.forEach(place); });
    document.addEventListener('click', later, true);       // the distance unit is chosen in a menu
    window.addEventListener('storage', later);             // or in another tab
    const there = [];
    map.eachLayer(function (l) { there.push(l); });       // what the stored layers already drew
    there.forEach(added);
  }
  function letterHtml(m, cls) { return '<i class="' + cls + '" style="background:' + m.color + ';color:' + m.edge + '">' + m.letter + '</i>'; }
  /* the mark in the panel and on the flight board: the letter square above a sample of the trace */
  function sampleHtml(f, night, cls) {
    const m = markOf(f, night);
    const line = function (kind, color, width, more) { return '<path class="' + kind + '" d="M0 4H26" stroke="' + color + '" stroke-width="' + width + '"' + more + '/>'; };
    return '<span class="' + cls + '">' + letterHtml(m, 'mm-sw') + '<svg width="26" height="8" aria-hidden="true">' +
      line('mk-casing', m.edge, m.casing, ' stroke-opacity="' + m.casingOpacity + '"') + line('mk-line', m.color, m.width, m.dash ? ' stroke-dasharray="' + m.dash + '"' : '') + '</svg></span>';
  }

  /* ---------- opening files ---------- */
  function readText(bytes) {
    const enc = (bytes[0] === 0xFF && bytes[1] === 0xFE) ? 'utf-16le' : ((bytes[0] === 0xFE && bytes[1] === 0xFF) ? 'utf-16be' : 'utf-8');
    const s = new TextDecoder(enc).decode(bytes);
    return s.charCodeAt(0) === 0xFEFF ? s.slice(1) : s;
  }
  /* a file -> { pkg: JSON text } | { cf: true } | { err } */
  async function classify(file, bytes) {
    const zip = bytes.length >= 2 && bytes[0] === 0x50 && bytes[1] === 0x4B;
    if (/\.cf$/i.test(file.name)) return { cf: true };
    if (!zip) return { text: readText(bytes) };
    let text = null;
    try { text = await RPMM.impZipText(bytes); } catch (e) { return { err: 'err.read' }; }
    if (text !== null) return { text: text };
    if (RPMM.zipFindEntry(bytes)) return { cf: true };
    return { err: 'err.read' };
  }
  async function openOne(file, replaceId) {
    let bytes;
    try { bytes = new Uint8Array(await file.arrayBuffer()); } catch (e) { return { err: 'err.read', args: { file: file.name } }; }
    const c = await classify(file, bytes);
    if (c.err) return { err: c.err, args: { file: file.name } };
    if (c.cf) return replaceId ? { err: 'err.replaceKind' } : openCf(file, bytes);
    let d;
    try { d = JSON.parse(c.text); } catch (e) { return { err: 'err.format', args: { file: file.name } }; }
    const r = reducePackage(d, file.name);
    if (r.err) return r;
    return replaceId ? replacePackage(replaceId, r, file.name) : addPackage(r, file.name);
  }
  function newPackage(r, file) {
    return { id: hash53(JSON.stringify([r.theatre, r.missionDate, r.flights])), file: file, openedAt: hhmm(), theatre: r.theatre, missionDate: r.missionDate, flights: r.flights };
  }
  function addPackage(r, file) {
    const p = newPackage(r, file);
    if (ST.pk.some(function (x) { return x.id === p.id; })) return { err: 'err.dup' };
    if (total() >= MAX_ITEMS) return { err: 'err.max' };
    decorate(p);
    ST.pk.push(p);
    ST.want = p.theatre;
    return { ok: true };
  }
  function replacePackage(oldId, r, file) {
    const i = ST.pk.findIndex(function (x) { return x.id === oldId; });
    if (i < 0) return { err: 'err.read', args: { file: file } };
    const old = ST.pk[i], others = ST.pk.filter(function (x) { return x !== old; });
    const p = newPackage(r, file);
    if (p.id === old.id || others.some(function (x) { return x.id === p.id; })) return { err: 'err.dup' };
    decorate(p);
    /* what a flight of the same name keeps: ★, hidden, points listed */
    const taken = new Set();
    p.fl.forEach(function (nf) {
      const of = old.fl.find(function (x) { return x.name === nf.name && !taken.has(x.key); });
      if (!of) return;
      taken.add(of.key);
      if (p.theatre === old.theatre && ST.mines[old.theatre] === of.key) ST.mines[old.theatre] = nf.key;       // the star stays in the theatre of the old package, never follows it elsewhere
      if (ST.hidden.has(of.key)) { ST.hidden.delete(of.key); ST.hidden.add(nf.key); }
      if (ST.open.has(of.key)) { ST.open.delete(of.key); ST.open.add(nf.key); }
    });
    forget(old);
    ST.pk[i] = p;
    clampMine();
    ST.want = p.theatre;
    return { ok: true };
  }
  /* what a package leaves behind when it goes: the state of its flights */
  function forget(p) {
    p.fl.forEach(function (f) {
      ST.hidden.delete(f.key); ST.open.delete(f.key);
      if (ST.mines[p.theatre] === f.key) delete ST.mines[p.theatre];
      if (ST.sel && ST.sel.key === f.key) ST.sel = null;
    });
  }
  /* my flight is gone, or has fewer points: the star goes (flight mode stays, without a chosen flight), the next point stays inside the route */
  function clampMine() {
    const f = ST.mine ? flightOf(ST.mine) : null;
    if (!f || f.noRoute) { ST.mine = null; return; }
    ST.next = Math.max(1, Math.min(f.ll.length - 1, ST.next));
    if (ST.sel) { const s = flightOf(ST.sel.key); if (!s || !s.ll[ST.sel.i]) ST.sel = null; }
  }
  function removePackage(id) {
    const i = ST.pk.findIndex(function (x) { return x.id === id; });
    if (i < 0) return;
    forget(ST.pk[i]);
    ST.pk.splice(i, 1);
    clampMine();
  }

  /* a CombatFlite layer: cfRead, cfMerge, layersChanged; the RP draws it and keeps it */
  async function openCf(file, bytes) {
    let r;
    try { r = await RPMM.cfRead(bytes, file.name); } catch (e) { return { err: e && e.message === 'nods' ? 'err.cfBrowser' : 'err.cf' }; }
    if (!r || !Array.isArray(r.layers) || !r.layers.length) return { err: 'err.cf' };
    const raw = String(r.theatre == null ? '' : r.theatre).trim().toLowerCase();
    const th = RPMM.theatres().find(function (x) { return x.id.toLowerCase() === raw; });
    const fresh = r.layers.filter(function (l) { return !RPMM.layers().some(function (x) { return x.id === l.id; }); });
    if (!fresh.length) return { err: 'err.dupLayer' };
    if (total() + fresh.length > MAX_ITEMS) return { err: 'err.max' };
    RPMM.cfMerge(fresh);
    RPMM.layersChanged();
    if (th) ST.want = th.id;
    return { ok: true, layers: true };
  }

  async function openFiles(files, replaceId) {
    if (SH.mode === 'shared') return shareFiles(files, replaceId);       // importing is depositing
    if (ST.busy || !files.length) return;
    ST.busy = true;
    document.documentElement.setAttribute('data-mm-busy', '1');       // the files are being read: the tests wait for it to go
    const msgs = [];
    let added = false, moved = '';
    ST.want = null;
    try {
      for (let i = 0; i < files.length; i++) {
        let r;
        try { r = await openOne(files[i], replaceId); } catch (e) { r = { err: 'err.read', args: { file: files[i].name } }; }
        if (r.err) msgs.push(tr(r.err, r.args)); else if (r.ok) added = true;
      }
      if (added) {
        if (ST.want && ST.want !== curTh()) { goTheatre(ST.want); moved = tr('th.moved', { theatre: thName(ST.want) }); }
        persist(); renderAll(); if (!ST.vol) fitAll();
      }
      if (ST.storePending && !ST.storeWarned) msgs.push(tr('err.store'));
      const bad = msgs.length > 0;
      if (moved) msgs.push(moved);
      if (msgs.length) {
        RPMM.showToast(msgs.join(' '), { type: bad ? 'err' : 'ok' });
        if (ST.storePending) ST.storeWarned = true;
      }
      ST.storePending = false;
    } finally {
      ST.busy = false;
      document.documentElement.removeAttribute('data-mm-busy');
    }
  }

  /* ---------- the file picker ---------- */
  function picker(replaceId) {
    if (SH.mode === 'choose' || SH.denied) return;                                                  // nothing is opened on a menu, nor on a refusal
    if (SH.mode === 'shared' && !SH.present) { RPMM.showToast(tr('share.maybe'), { type: 'err' }); return; }       // a reader sees what is shared, and shares nothing
    const inp = $('mm-file');
    inp.value = '';
    inp.multiple = !replaceId;
    ST.pick = replaceId || null;
    inp.click();
  }

  /* ---------- the map ---------- */
  function isHidden(f) { return ST.hidden.has(f.key) && !(ST.vol && ST.mine === f.key); }
  function clearDraw() {
    ST.lyr.forEach(function (g) { RPMM.map().removeLayer(g); });
    ST.lyr = [];
    ST.dep = { squares: [], labels: [], dots: [], tracks: [] };
    if (ST.leg) { RPMM.map().removeLayer(ST.leg); ST.leg = null; }
  }
  function tag(layer, key, i) {
    const el = layer.getElement && layer.getElement();
    if (!el) return;
    el.setAttribute('data-mm-flight', key);
    if (i != null) el.setAttribute('data-mm-i', String(i));
  }
  function draw() {
    try { drawFlights(); } catch (e) { /* a drawing error leaves the page working */ }
  }
  function drawFlights() {
    clearDraw();
    gridFollows();
    const night = isNight(), my = ST.vol && ST.mine ? flightOf(ST.mine) : null;
    const leg = my && !my.noRoute && my.ll[ST.next - 1] && my.ll[ST.next] ? [my.ll[ST.next - 1], my.ll[ST.next]] : null;
    let own = null;
    /* the thin lines that tie a label standing away to its point: their own pane, under the tracks and the points */
    if (!ST.leadSvg) { RPMM.map().createPane('mm-leads').style.zIndex = 399; ST.leadSvg = L.svg({ pane: 'mm-leads' }); }
    ST.dep.leads = L.layerGroup().addTo(RPMM.map());
    ST.lyr.push(ST.dep.leads);
    shownFlights().forEach(function (f) {
      if (f.noRoute || isHidden(f)) return;
      const g = L.layerGroup(), mine = f.key === ST.mine, m = markOf(f, night), tagged = [];
      /* by day, the halo of the current leg goes under the casing of my flight, so that my colour stays full on it */
      if (mine && leg && !night) L.polyline(leg, { color: '#ffe08a', weight: 11, opacity: 0.35, interactive: false, className: 'mm-leg-halo' }).addTo(g);
      tagged.push([L.polyline(f.ll, { color: m.edge, weight: m.casing, opacity: m.casingOpacity, lineCap: 'butt', lineJoin: 'round', interactive: false, className: 'mm-halo' }).addTo(g), null]);
      tagged.push([L.polyline(f.ll, { color: m.color, weight: m.width, opacity: 1, dashArray: m.dash, lineCap: 'butt', lineJoin: 'round', interactive: false, className: 'mm-trace ' + (mine ? 'mm-mine' : 'mm-other') }).addTo(g), null]);
      /* at night the current leg is told by its shape, not by a lighter colour: a wide line cut by dark dashes, over my trace and under my points */
      if (mine && leg && night) {
        L.polyline(leg, { color: NIGHT.edge, weight: 11, interactive: false, className: 'mm-leg-casing' }).addTo(g);
        L.polyline(leg, { color: NIGHT.mine, weight: 8, interactive: false, className: 'mm-leg-wide' }).addTo(g);
        L.polyline(leg, { color: NIGHT.edge, weight: 3, opacity: 1, dashArray: '6 10', interactive: false, className: 'mm-leg' }).addTo(g);
      }
      const seen = {};
      f.points.forEach(function (q, i) { const k = q.x + ',' + q.y; (seen[k] = seen[k] || []).push(f.tp[i]); });
      f.points.forEach(function (q, i) {
        const k = q.x + ',' + q.y, first = f.points.findIndex(function (z) { return z.x === q.x && z.y === q.y; }) === i;
        const isSel = ST.vol && ST.sel && ST.sel.key === f.key && ST.sel.i === i;
        const cm = L.circleMarker(f.ll[i], { radius: isSel ? 10 : (mine ? 6 : 4), color: isSel ? (night ? NIGHT.mine : DAY.leg) : m.edge, weight: isSel ? 4 : 1.5, fillColor: m.color, fillOpacity: 1, bubblingMouseEvents: false, interactive: ST.vol, className: 'mm-pt' });
        cm.on('click', function (ev) { if (!ST.vol) return; L.DomEvent.stop(ev); ST.sel = { key: f.key, i: i }; ST.cfg = false; ST.picking = false; ST.bopen = true; renderVol('seen'); });
        cm.addTo(g);
        tagged.push([cm, i]);
        ST.dep.dots.push({ ll: f.ll[i], r: isSel ? 12 : (mine ? 7 : 5) });       // radius and half the rim, rounded up
        if (!first || !(!ST.vol || mine)) return;
        const tip = L.tooltip({ permanent: true, direction: 'right', offset: [8, 0], className: 'mm-lbl' + (i === 0 ? ' mk-dep' : '') }).setLatLng(f.ll[i])
          .setContent((i === 0 ? letterHtml(m, 'mk-in') + mmEsc(short(f.name)) + ' · ' : '') + mmEsc(short(q.name)) + (ST.vol || mine ? '<em>' + seen[k].join(' · ') + '</em>' : '')).addTo(g);
        const next = !!leg && mine && f.ll[i][0] === leg[1][0] && f.ll[i][1] === leg[1][1];
        ST.dep.labels.push({ tip: tip, ll: f.ll[i], mine: mine, dep: i === 0, next: next });
      });
      /* a flight without its departure label (not mine, in flight mode) has its letter square at the departure */
      if (ST.vol && !mine) {
        const square = L.marker(f.ll[0], { interactive: false, keyboard: false, icon: L.divIcon({ className: 'mk-l', html: letterHtml(m, 'mk-sq'), iconSize: [SQUARE, SQUARE] }) }).addTo(g);
        tagged.push([square, null]);
        ST.dep.squares.push({ marker: square, ll: f.ll });
      }
      ST.dep.tracks.push({ ll: f.ll, half: m.casing / 2 });
      g.addTo(RPMM.map());
      tagged.forEach(function (t) { tag(t[0], f.key, t[1]); });
      ST.lyr.push(g);
      if (mine) own = g;
    });
    /* my flight above all the others, whatever the order the files were opened in: moved up once drawn, so that the departures keep their layout */
    if (own) own.eachLayer(function (l) { if (l.bringToFront) l.bringToFront(); });
    if (leg) {
      ST.dep.tracks.push({ ll: leg, half: 5.5 });
      ST.dep.dots.push({ ll: leg[1], r: 15 });       // the ring of the next point
      ST.leg = L.layerGroup(night ? [] : [L.polyline(leg, { color: DAY.leg, weight: 3, opacity: 1, dashArray: '2 8', interactive: false, className: 'mm-leg' })]).addTo(RPMM.map());
      L.circleMarker(leg[1], { radius: 13, color: night ? NIGHT.mine : DAY.leg, weight: 3, fill: false, interactive: false, className: 'mm-next-ring' }).addTo(ST.leg);
    }
    layoutDepartures();
  }
  /* laid out in screen pixels (again at each change of view): flights that leave from the same airfield never cover each other.
     A letter square stands behind the first point, in the axis of the first leg, as far back as needed; then the labels of the points, clear of the squares */
  const SQUARE = 20, SQUARE_BACK = 18, SQUARE_GAP = 5, LABEL_GAP = 3;
  function hitBox(list, b, gap) { return list.find(function (t) { return b.left < t.right + gap && b.right > t.left - gap && b.top < t.bottom + gap && b.bottom > t.top - gap; }); }
  function layoutDepartures() {
    if (!ST.dep.leads) return;       // nothing is drawn yet (a change of view, a font that arrives): the first drawing lays the labels out
    const map = RPMM.map(), taken = [];
    const box = function (left, top, w, h) { return { left: left, top: top, right: left + w, bottom: top + h }; };
    ST.dep.squares.forEach(function (s) {
      const P = s.ll.map(function (x) { return map.latLngToContainerPoint(x); });
      let ux = -1, uy = 0;
      for (let j = 1; j < P.length; j++) {
        const len = Math.hypot(P[j].x - P[0].x, P[j].y - P[0].y);
        if (len >= 1) { ux = (P[0].x - P[j].x) / len; uy = (P[0].y - P[j].y) / len; break; }
      }
      let d = SQUARE_BACK, anchor, b;
      for (;;) {
        anchor = [Math.round(SQUARE / 2 - ux * d), Math.round(SQUARE / 2 - uy * d)];
        b = box(P[0].x - anchor[0], P[0].y - anchor[1], SQUARE, SQUARE);
        if (!hitBox(taken, b, SQUARE_GAP)) break;
        d++;
      }
      taken.push(b);
      const icon = s.marker.options.icon;
      icon.options.iconAnchor = anchor;
      s.marker.setIcon(icon);
    });
    placeLabels(taken);
    ST.view = viewKey();
  }
  /* what the layout depends on: the zoom, the size of the map and where it stands */
  function viewKey() { const map = RPMM.map(), s = map.getSize(), o = map.latLngToContainerPoint([0, 0]); return [map.getZoom(), s.x, s.y, o.x, o.y].join(); }
  function onView() { if (viewKey() !== ST.view) layoutDepartures(); }       // once for each change of view, whichever events say it
  function short(t) { const c = Array.from(String(t == null ? '' : t)); return c.length > 16 ? c.slice(0, 15).join('').trimEnd() + '…' : c.join(''); }
  /* the length of the segment a-b that lies inside the rectangle */
  function lengthInside(a, b, r) {
    const dx = b.x - a.x, dy = b.y - a.y;
    let t0 = 0, t1 = 1;
    for (const [p, q] of [[-dx, a.x - r.left], [dx, r.right - a.x], [-dy, a.y - r.top], [dy, r.bottom - a.y]]) {
      if (!p) { if (q < 0) return 0; } else if (p < 0) t0 = Math.max(t0, q / p); else t1 = Math.min(t1, q / p);
    }
    return t1 > t0 ? (t1 - t0) * Math.hypot(dx, dy) : 0;
  }
  /* each label at the first free place around its point: the next point, then my other points, the departures, the points of the others. Free: CLEAR px from the labels already
     placed, the letter squares, the points and the tracks, and whole inside the map. With no free place, a departure goes down under the labels already placed, a label of mine takes
     the least covered place, any other one waits for a closer zoom. taken: the letter squares, then each label as it is placed */
  const CLEAR = 2;
  function placeLabels(taken) {
    const map = RPMM.map(), size = map.getSize(), at = function (ll) { return map.latLngToContainerPoint(ll); };
    const dots = ST.dep.dots.map(function (d) { const q = at(d.ll); return { x: q.x, y: q.y, left: q.x - d.r, top: q.y - d.r, right: q.x + d.r, bottom: q.y + d.r }; });
    const segs = [];
    ST.dep.tracks.forEach(function (t) {
      const P = t.ll.map(at), m = t.half;
      for (let k = 1; k < P.length; k++) {
        const a = P[k - 1], b = P[k];
        segs.push({ a: a, b: b, half: m, around: { left: Math.min(a.x, b.x) - m, top: Math.min(a.y, b.y) - m, right: Math.max(a.x, b.x) + m, bottom: Math.max(a.y, b.y) + m } });
      }
    });
    /* every size is read before the first label moves */
    const items = [];
    ST.dep.labels.forEach(function (l) {
      const el = l.tip.getElement();
      if (!el) return;
      const p = at(l.ll), h = el.offsetHeight;
      items.push({ l: l, el: el, p: p, w: Math.ceil(el.getBoundingClientRect().width), h: h, half: Math.round(h / 2),
        out: p.x < 0 || p.y < 0 || p.x > size.x || p.y > size.y, rank: l.next ? 0 : l.mine ? 1 : l.dep ? 2 : 3 });
    });
    const boxAt = function (it, dx, dy) { return { left: it.p.x + dx, top: it.p.y + dy, right: it.p.x + dx + it.w, bottom: it.p.y + dy + it.h }; };
    const area = function (g, o) { const w = Math.min(g.right, o.right) - Math.max(g.left, o.left), h = Math.min(g.bottom, o.bottom) - Math.max(g.top, o.top); return w > 0 && h > 0 ? w * h : 0; };
    /* how much of the box is covered; the count stops as soon as it reaches "enough" */
    const cost = function (c, near, enough) {
      const g = { left: c.left - CLEAR, top: c.top - CLEAR, right: c.right + CLEAR, bottom: c.bottom + CLEAR };
      let a = ((c.right - c.left) * (c.bottom - c.top) - area(c, { left: 0, top: 0, right: size.x, bottom: size.y })) * 4;
      for (let i = 0; i < near.taken.length && a < enough; i++) a += area(g, near.taken[i]) * 3;
      for (let i = 0; i < near.dots.length && a < enough; i++) a += area(g, near.dots[i]) * 2;
      for (let i = 0; i < near.segs.length && a < enough; i++) {
        const s = near.segs[i];
        if (area(g, s.around)) a += lengthInside(s.a, s.b, { left: g.left - s.half, top: g.top - s.half, right: g.right + s.half, bottom: g.bottom + s.half }) * 6;
      }
      return a;
    };
    const put = function (it, c) {
      taken.push(c);
      const o = L.point(c.left - it.p.x - 6, c.top - it.p.y + it.half), tip = it.l.tip;       // 6: the margin of a tooltip that opens to the right
      if (o.equals(L.point(tip.options.offset))) return;
      tip.options.offset = o;
      tip._updatePosition();       // the place alone: update() would write the content again, and measure it, for each label
    };
    /* a departure goes down, one label at a time, until it covers none */
    const down = function (it, dx) {
      let dy = -it.half, c, t;
      while ((t = hitBox(taken, (c = boxAt(it, dx, dy)), LABEL_GAP - 1))) dy = Math.ceil(t.bottom + LABEL_GAP - it.p.y);
      put(it, c);
    };
    const hide = function (it) { it.el.style.visibility = 'hidden'; };
    ST.dep.leads.clearLayers();
    items.forEach(function (it) { it.el.style.visibility = ''; });
    /* a point out of the map keeps its label beside it, and the others keep clear of it */
    items.filter(function (it) { return it.out; }).forEach(function (it) {
      if (it.l.dep) { down(it, 14); return; }
      const c = boxAt(it, 14, -it.half);
      if (!it.l.mine && hitBox(taken, c, CLEAR)) hide(it); else put(it, c);
    });
    items.filter(function (it) { return !it.out; }).sort(function (a, b) { return a.rank - b.rank; }).forEach(function (it) {
      const w = it.w, h = it.h, mid = Math.round(w / 2), D = it.l.next ? 18 : 12;
      let best = null, least = Infinity, ring = 0;
      /* only what its places can touch; its own point is at its distance. A label of mine that is not a departure compares the covers, for the others a place is free or not */
      const far = D + 34 + CLEAR, reach = { left: it.p.x - far - w, top: it.p.y - far - h, right: it.p.x + far + w, bottom: it.p.y + far + h };
      const touches = function (o) { return area(reach, o) > 0; };
      const near = { taken: taken.filter(touches), dots: dots.filter(function (o) { return (o.x !== it.p.x || o.y !== it.p.y) && touches(o); }), segs: segs.filter(function (o) { return touches(o.around); }) };
      const compares = it.l.mine && !it.l.dep;
      [D, D + 16, D + 34].some(function (d, n) {
        return [[d, -it.half], [-d - w, -it.half], [4, -d - h], [-4 - w, -d - h], [4, d], [-4 - w, d], [-mid, -d - h], [-mid, d]].some(function (o) {
          const c = boxAt(it, o[0], o[1]), a = cost(c, near, compares ? least : 0.001);
          if (a < least) { least = a; best = c; ring = n; }
          return a === 0;
        });
      });
      if (least > 0 && it.l.dep) { down(it, it.p.x + D + w > size.x && it.p.x - D - w >= 0 ? -D - w : D); return; }
      if (least > 0 && !it.l.mine) { hide(it); return; }
      put(it, best);
      if (ring) {
        const q = L.point(Math.min(Math.max(it.p.x, best.left), best.right), Math.min(Math.max(it.p.y, best.top), best.bottom));
        L.polyline([it.l.ll, map.containerPointToLatLng(q)], { pane: 'mm-leads', renderer: ST.leadSvg, color: isNight() ? NIGHT.mine : DAY.lead, weight: 1, opacity: 0.75,
          interactive: false, className: 'mm-lead' }).addTo(ST.dep.leads);
      }
    });
  }
  function fitAll() {
    const pts = [];
    shownFlights().forEach(function (f) { if (!f.noRoute && !isHidden(f)) f.ll.forEach(function (ll) { pts.push(ll); }); });
    if (pts.length) RPMM.map().fitBounds(pts, { paddingTopLeft: [30, 30], paddingBottomRight: [30 + legendRight(), 30], animate: false });
  }

  /* ---------- the legend: #panel, standing on the map. Folded or not (on a wide screen as it was left, written by the gesture alone), "Manage" or not ---------- */
  const LG = { folded: false, manage: false };
  const NARROW = window.matchMedia('(max-width: 759.98px), (max-height: 499.98px)');       // a phone, upright or on its side
  function legendMenu() { return SH.mode === 'choose' || !!SH.denied; }
  /* what a page or a new format starts with: a choice of a mission and a refusal are open; otherwise folded on a phone, as it was left on a wide screen */
  function legendReset() {
    LG.folded = !legendMenu() && (NARROW.matches || lsGet(KEYS.legend) === true);
    LG.manage = false;
    legendRender();
  }
  function nOf(what, n) { return tr('n.' + what + ((RPMM.lang() === 'fr' ? n < 2 : n === 1) ? '.1' : '.n'), { n: n }); }
  function legendRender() {
    const c = document.body.classList, menu = legendMenu(), head = document.querySelector('.mm-lg-h'), ger = head.querySelector('.mm-lg-ger'), fold = head.querySelector('.mm-lg-fold');
    const name = tr(LG.folded ? 'lg.unfold' : 'lg.fold');
    c.toggle('mm-plie', LG.folded); c.toggle('mm-gerer', LG.manage); c.toggle('mm-menu', menu);
    $('panel').setAttribute('aria-label', tr('lg.name'));
    head.querySelector('b').textContent = !SH.decided ? '' : menu ? tr('lg.menu') : nOf('fl', shownFlights().length) + ' · ' + nOf('ly', RPMM.layers().length);
    ger.textContent = tr('lg.manage'); ger.setAttribute('aria-pressed', String(LG.manage));
    fold.setAttribute('aria-expanded', String(!LG.folded)); fold.setAttribute('aria-label', name); fold.title = name;
  }
  /* the width of the map that the legend covers on its right: none when it is folded, hidden, or a drawer (as wide as the map) */
  function legendRight() {
    const p = $('panel').getBoundingClientRect(), m = RPMM.map().getContainer().getBoundingClientRect();
    return !LG.folded && p.width > 0 && p.left > m.left ? Math.max(0, m.right - p.left) : 0;
  }
  /* where the legend has to end on a wide screen (read by mm.css): above the "i" of the credits and the MGRS strip of the bottom right corner, and above the drawing bar */
  function legendRoom() {
    const box = RPMM.map().getContainer(), corner = box.querySelector('.leaflet-bottom.leaflet-right'), tools = $('dr-ui');
    let end = box.getBoundingClientRect().bottom;
    if (corner && corner.offsetHeight) end = corner.getBoundingClientRect().top;
    if (tools && tools.offsetHeight) end = Math.min(end, tools.getBoundingClientRect().top);
    $('panel').style.setProperty('--mm-lg-end', Math.floor(end - 8) + 'px');
    /* the two buttons of the map in flight mode stand above the "i" of the credits, and above the drawing bar when it is open */
    const up = tools && tools.offsetHeight ? Math.ceil(box.getBoundingClientRect().bottom - tools.getBoundingClientRect().top) + 8 : 0;
    document.documentElement.style.setProperty('--mm-tools', Math.max(56, up) + 'px');
  }
  /* the content is written anew: the header follows, and the keyboard stays on the button it was on (on the header when that button is gone) */
  function put(h) {
    const body = $('mm-body'), was = body.contains(document.activeElement) ? document.activeElement : null;
    body.innerHTML = h;
    legendRender();
    if (!was) return;
    const now = was.id ? $(was.id) : Array.from(body.querySelectorAll('[data-mm]')).find(function (b) { return ['mm', 'key', 'id', 'ev', 'occ'].every(function (k) { return b.dataset[k] === was.dataset[k]; }); });
    (now || document.querySelector(LG.folded || legendMenu() ? '.mm-lg-fold' : '.mm-lg-ger')).focus({ preventScroll: true });
  }
  /* the tick box of a line (the eye of before): it shows or hides a flight or a layer */
  function boxHtml(act, attr, id, on, name) {
    const t = tr('fl.eye');
    return '<button type="button" data-mm="' + act + '" ' + attr + '="' + mmEsc(id) + '" class="mm-box' + (on ? '' : ' off') + '" aria-pressed="' + on + '" title="' + mmEsc(t) + '" aria-label="' + mmEsc(t + ' · ' + name) + '"></button>';
  }

  /* ---------- the panel ---------- */
  function armed(id) { return ST.arm && ST.arm.id === id && ST.arm.until > Date.now(); }
  /* what the list of layers shows: the panel is drawn again only when this changes (never at each frame of a freehand stroke) */
  function layersSig() {
    return JSON.stringify(RPMM.layers().map(function (l) {
      const it = (l.items || []).find(function (x) { return typeof x.color === 'string'; });
      return [l.id, l.name, !!l.visible, it ? it.color : null, l.source ? l.source.kind : null, l.source ? l.source.file : null, l.source ? l.source.updated : null, l === BG.layer && BG.busy];
    }));
  }
  function panel() {
    if (!SH.decided) return;
    ST.lsig = layersSig();
    if (SH.mode === 'choose') { put(chooseHtml()); return; }
    if (SH.mode === 'shared' && SH.denied) { put(deniedHtml()); return; }
    const shared = SH.mode === 'shared', byMission = shared && !!SH.theatre;
    const here = byMission ? ST.pk : shared ? ST.pk.filter(function (p) { return p.bad || p.theatre === curTh(); }) : pkHere();
    let h = shared ? bandHtml() : '<p class="mm-local' + (atShare() ? '' : ' mm-mg') + '">' + mmEsc(tr('local')) + (atShare() ? '<span class="mm-mission-bt"><button type="button" data-mm="choose">' + mmEsc(tr('share.mine.bt')) + '</button></span>' : '') + '</p>';
    h += '<div class="mm-sec" id="mm-sec-pk"><div class="mm-sec-h">' + mmEsc(tr('sec.pk')) + '<small>' + mmEsc(nOf('fl', shownFlights().length)) + '</small></div>';
    here.forEach(function (p) {
      const arm = armed('pk:' + p.id), other = isOther(p);
      if (shared) {
        const d = p.dep;
        h += '<div class="mm-pk' + (other ? ' mm-autre' : '') + '" data-mm-pk="' + mmEsc(p.id) + '"><div class="mm-pk-h"><b>' + mmEsc(d.mien ? tr('share.you') : callsign(d.par && d.par.nom)) + '</b><span class="mm-pk-t mm-mg">' + mmEsc(p.openedAt) +
          '</span><span class="mm-pk-n mm-mg">' + mmEsc(p.file) + '</span>' + (d.mien ? '<span class="mm-mien">' + mmEsc(tr('share.mine')) + '</span>' : '') +
          (d.mien || d.peut_retirer ? '<span class="mm-pk-act mm-mg">' +
            (d.mien ? '<button type="button" data-mm="replace" data-id="' + mmEsc(p.id) + '">' + mmEsc(tr('act.replace')) + '</button>' : '') +
            (d.peut_retirer ? '<button type="button" data-mm="remove" data-id="' + mmEsc(p.id) + '" class="' + (arm ? 'arm' : '') + '">' + mmEsc(tr(arm ? 'act.confirm' : 'act.remove')) + '</button>' : '') + '</span>' : '') + '</div>';
        if (p.bad) h += '<p class="mm-pk-bad">' + mmEsc(p.bad) + '</p>';
        if (other) h += '<p class="mm-pk-o">' + mmEsc(tr('share.other', { theatre: thLabel(p.theatre) })) + '</p>';
      } else h += '<div class="mm-pk" data-mm-pk="' + mmEsc(p.id) + '"><div class="mm-pk-h mm-mg"><b>' + mmEsc(p.file) + '</b><span>' + mmEsc(p.openedAt) + '</span><span class="mm-pk-act">' +
        '<button type="button" data-mm="replace" data-id="' + mmEsc(p.id) + '">' + mmEsc(tr('act.replace')) + '</button>' +
        '<button type="button" data-mm="remove" data-id="' + mmEsc(p.id) + '" class="' + (arm ? 'arm' : '') + '">' + mmEsc(tr(arm ? 'act.confirm' : 'act.remove')) + '</button></span></div>';
      (other ? [] : p.fl).forEach(function (f) {
        const off = ST.hidden.has(f.key), mine = f.key === ST.mine, open = ST.open.has(f.key);
        h += '<div class="mm-fl' + (off ? ' mm-off' : '') + '" data-mm-fl="' + mmEsc(f.key) + '">' + (f.noRoute ? '<span class="mm-no"></span>' : boxHtml('eye', 'data-key', f.key, !off, f.name)) + sampleHtml(f, false, 'mk') + '<span class="mm-fl-x"><span class="mm-fl-n">' + mmEsc(f.name) + '</span><br><span class="mm-fl-t">' +
          mmEsc(f.type ? f.n + '× ' + f.type : f.n + '×') + ' · ' + mmEsc(f.noRoute ? tr('fl.noroute') : f.tp[0] + ' → ' + f.tp[f.tp.length - 1]) + '</span></span>';
        if (f.noRoute) h += '</div>';
        else h += '<button type="button" data-mm="star" data-key="' + mmEsc(f.key) + '" class="' + (mine ? 'on' : '') + '" aria-pressed="' + mine + '" title="' + mmEsc(tr('fl.mine')) + '">★</button>' +
          '<button type="button" data-mm="pts" data-key="' + mmEsc(f.key) + '" aria-expanded="' + open + '" title="' + mmEsc(tr('fl.pts')) + '">' + (open ? '▾' : '▸') + '</button></div>';
        if (open && !f.noRoute) {
          h += '<table class="mm-pts"><tr><th>' + mmEsc(tr('th.n')) + '</th><th>' + mmEsc(tr('th.pt')) + '</th><th class="r">' + mmEsc(tr('th.alt')) + '</th><th class="r">' + mmEsc(tr('th.t')) + '</th></tr>';
          f.points.forEach(function (q, i) { h += '<tr><td>' + i + '</td><td>' + mmEsc(q.name) + '</td><td class="r">' + mmEsc(altTxt(q)) + '</td><td class="r">' + mmEsc(f.tp[i]) + '</td></tr>'; });
          h += '</table>';
        }
      });
      h += '</div>';
    });
    const oth = Array.from($('theatre').options).map(function (o) {
      const n = ST.pk.filter(function (p) { return p.theatre === o.value; }).length;
      return o.value !== curTh() && n ? '<button type="button" data-mm="th" data-id="' + mmEsc(o.value) + '">' + mmEsc(o.textContent + ' (' + n + ')') + '</button>' : '';
    }).filter(Boolean);
    if (oth.length && !byMission) h += '<p class="mm-oth">' + mmEsc(tr('th.other')) + ' ' + oth.join(' · ') + '</p>';
    h += '</div>';
    h += '<div class="mm-sec" id="mm-sec-ly"><div class="mm-sec-h">' + mmEsc(tr('sec.ly')) + '<small>' + RPMM.layers().length + '</small></div>';
    const mineL = shared && SH.dr.id && SH.present ? drawnLayers()[0] : null;       // the row of my drawing: the first of my layers
    RPMM.layers().forEach(function (l) {
      const drawn = l.source && l.source.kind === 'drawn', bg = l === BG.layer, name = bg ? tr('bg.name') : l.name, mine = l === mineL, arm = armed((mine ? 'dr:' : 'ly:') + l.id);
      const it = l.items.find(function (x) { return typeof x.color === 'string'; });
      const dep = shared ? SH.layerDep.get(l.id) : null, ren = SH.ren && l === mineL;
      const eye = ren ? '<span class="mm-no"></span>' : '<span class="mm-fl-b">' + boxHtml('lyeye', 'data-id', l.id, !!l.visible, name) + '</span>';
      const rm = !bg && (shared ? (mine || (!drawn && dep && dep.peut_retirer)) : !drawn);
      h += '<div class="mm-pk" data-mm-ly="' + mmEsc(l.id) + '"><div class="mm-fl' + (l.visible ? '' : ' mm-off') + '">' + eye + '<span class="mm-sw" style="background:' + mmEsc(it ? it.color : '#8a1c12') + '"></span><span class="mm-fl-x"><span class="mm-fl-n">' + mmEsc(name) + '</span><br>' +
        (ren ? '<input type="text" id="mm-ren" class="mm-ren-in" maxlength="120" autocomplete="off" spellcheck="false" aria-label="' + mmEsc(tr('share.rename')) + '" value="' + mmEsc(SH.ren.value) + '">'
          : '<span class="mm-fl-t">' + mmEsc(bg ? bgLine(l) : drawn ? (l === mineL ? SH.dr.nom : tr('src.drawn')) : l.source.file) + '</span>') +
        '</span><span class="mm-fl-b">' +
        (ren ? '<button type="button" data-mm="ren-ok" title="OK" aria-label="OK">✓</button><button type="button" data-mm="ren-no" title="' + mmEsc(tr('f.close')) + '" aria-label="' + mmEsc(tr('f.close')) + '">✕</button>'
          : (l === mineL ? '<button type="button" class="mm-ren-bt mm-mg" data-mm="rename">' + mmEsc(tr('share.rename')) + '</button>' : '') +
            (rm ? '<button type="button" class="mm-ly-rm mm-mg ' + (arm ? 'arm' : '') + '" data-mm="' + (mine ? 'drrm' : 'lyrm') + '" data-id="' + mmEsc(l.id) + '">' + mmEsc(tr(arm ? 'act.confirm' : 'act.remove')) + '</button>' : '')) +
        (bg ? '<button type="button" class="mm-bg-re" data-mm="bgre" title="' + mmEsc(tr('bg.reload')) + '" aria-label="' + mmEsc(tr('bg.reload')) + '" aria-disabled="' + BG.busy + '">⟳</button>' : '') +
        '</span></div></div>';
    });
    h += '</div>' + (shared && !SH.present ? '<p class="mm-note mm-maybe">' + mmEsc(tr('share.maybe')) + '</p>'
      : '<button type="button" class="mm-imp" data-mm="import">' + mmEsc(tr(shared ? 'share.import' : 'import')) + '</button>') + '<p class="mm-note mm-mg">' + mmEsc(tr('readonly')) + '</p>';
    put(h);
  }
  function scheduleRender() {
    if (ST.rt || layersSig() === ST.lsig) return;
    ST.rt = setTimeout(function () { ST.rt = 0; panel(); }, 0);
  }

  /* ---------- flight mode: the flight board (#mm-band): at the bottom of an upright screen, on the right of a wide one ---------- */
  const IC = function (d) { return '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + d + '</svg>'; };
  const ICON = {
    sun: IC('<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/>'), moon: IC('<path d="M19 14.5A7.5 7.5 0 0 1 9.5 5a7.5 7.5 0 1 0 9.5 9.5z"/>'),
    lines: IC('<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>'), aim: IC('<circle cx="12" cy="12" r="6.5"/><path d="M12 2.5v5M12 16.5v5M2.5 12h5M16.5 12h5"/>'),
    left: IC('<path d="M15 5l-7 7 7 7"/>'), right: IC('<path d="M9 5l7 7-7 7"/>'), up: IC('<path d="M5 15l7-7 7 7"/>'), down: IC('<path d="M5 9l7 7 7-7"/>'),
    ok: IC('<path d="M4 12.5l5.5 5.5L20 7"/>'), star: IC('<path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1.1 5.8-5.3-2.8-5.3 2.8 1.1-5.8-4.3-4.1 5.9-.8z"/>'), back: IC('<path d="M9 7L4 12l5 5M4 12h11a5 5 0 0 1 0 10"/>')
  };
  /* the shape of the screen: wider than high puts the board on the right; under 500 px high it is a low one; from 640 px high a column is a tall one. While a text field has the focus and
     the width stays the same, the shape does not change: the virtual keyboard takes height away, and would turn an upright screen into a wide one. A width that changes is a turned screen */
  function typing(el) {
    const e = el || document.activeElement;
    return !!e && (e.tagName === 'TEXTAREA' || e.isContentEditable || (e.tagName === 'INPUT' && !/^(button|checkbox|color|file|radio|range|reset|submit|hidden|image)$/.test(e.type)));
  }
  function shape() {
    const w = window.innerWidth, h = window.innerHeight;
    if (typing() && w === ST.w) return;
    ST.w = w;
    ST.side = w > h;
    ST.low = h < 500;
    ST.tall = h >= 640;
  }
  /* what the content of the board depends on: while it stays the same, a resize does not write the board anew */
  function formSig() { return [ST.side, ST.low, ST.tall, window.innerWidth >= 400, window.innerWidth >= 720].join(); }
  /* the point the board shows: the one touched (on the board or on the map), otherwise the next point of my flight */
  function shown() {
    let f = ST.sel ? flightOf(ST.sel.key) : null, i = f ? ST.sel.i : 0;
    if (!f || !f.points[i]) {
      f = ST.mine ? flightOf(ST.mine) : null;
      if (!f || f.noRoute) return null;
      i = ST.next;
    }
    return { f: f, i: i };
  }
  function btn(act, cls, html, more) { return '<button type="button" data-mm="' + act + '"' + (cls ? ' class="' + cls + '"' : '') + (more || '') + '>' + html + '</button>'; }
  function named(text) { return ' title="' + mmEsc(text) + '" aria-label="' + mmEsc(text) + '"'; }
  /* a label that holds a name: the name is cut when it is too long, the words around it never are */
  function withName(key, name) {
    const t = tr(key).split('{name}');
    return '<span class="mm-lb">' + (t[0] ? '<span class="w">' + mmEsc(t[0]) + '</span>' : '') + '<span class="nm">' + mmEsc(name) + '</span>' + (t[1] ? '<span class="w">' + mmEsc(t[1]) + '</span>' : '') + '</span>';
  }
  function foldButton(open) {
    const chevron = ST.side ? (open ? ICON.right : ICON.left) : (open ? ICON.down : ICON.up);
    return btn('fo', 'fo', chevron + '<span>' + mmEsc(tr(open ? 'bd.fold' : 'bd.open')) + '</span>', ' aria-expanded="' + open + '"');
  }
  /* "Change flight": the flights of the theatre shown that have a route, in the order of the legend, always open; touching one makes it mine (my own again: the point where I was is kept) */
  function pickHtml() {
    let h = '<div class="bd-h"><div class="bd-t"><b>' + mmEsc(tr('bd.which')) + '</b></div>' + foldButton(true) + '</div>';
    const list = shownFlights().filter(function (g) { return !g.noRoute; });
    h += '<div class="bd-b"><div class="bd-r">';
    list.forEach(function (g) {
      h += btn('pick', 'rw fl', sampleHtml(g, isNight(), 'mk') + '<b>' + mmEsc(g.name) + '</b><span>' + mmEsc(g.type ? g.n + '× ' + g.type : g.n + '×') + '</span><em>' + mmEsc(g.points[0].name) + '</em>', ' data-key="' + mmEsc(g.key) + '"');
    });
    return h + '</div></div>';
  }
  /* MGRS, DISS-15, latitude and longitude, variation; the settings replace them by their boxes and by the way back to the list of flights */
  function linesHtml(f, i, p, dv) {
    const line = function (k, label, value, big) { return ST.hide.has(k) ? '' : '<div class="ln' + (big ? ' big' : '') + '" data-f="' + k + '"><small>' + mmEsc(label) + '</small><b>' + mmEsc(value) + '</b></div>'; };
    if (ST.cfg) {
      return tr('f.lines').map(function (t, k) {
        return '<label class="bd-c"><input type="checkbox" data-fl="' + FLINES[k] + '"' + (ST.hide.has(FLINES[k]) ? '' : ' checked') + '><span>' + mmEsc(t) + '</span></label>';
      }).join('') + (ST.mine ? btn('chg', 'act', mmEsc(tr('bd.change'))) : '');
    }
    let h = line('mgrs', 'MGRS', RPMM.toMGRS(p.lat, p.lon), true);
    const kind = RPMM.dissKind(f.type), th = f.pkg.theatre;
    if (kind && RPMM.dissTheatreOk(th) && i > 0) {
      const o = { lat: f.ll[0][0], lon: f.ll[0][1] }, c = RPMM.dissCells(th, o, p, RPMM.dissRot(kind, RPMM.rpDissD0(o)), RPMM.lang());
      h += line('diss', tr('f.diss', { name: f.points[0].name }) + tr(kind === 'mag' ? 'f.north.m' : 'f.north.g'), c.fwd + ' · ' + c.right, true);
    }
    h += line('geo', tr('f.geo'), RPMM.toDMS(p.lat, p.lon));
    if (dv != null) h += line('var', tr('f.var'), RPMM.fmtVar(dv) + '°');
    return h;
  }
  function routeHtml(f, i) {
    const mine = f.key === ST.mine;
    return f.points.map(function (q, k) {
      const passed = mine && k < ST.next, next = mine && k === ST.next;
      return btn('pt', 'rw' + (passed ? ' ps' : '') + (next ? ' nx' : '') + (k === i ? ' se' : ''),
        '<i>' + (passed ? ICON.ok + '<span class="vh">' + mmEsc(tr('bd.pass')) + '</span>' : k) + '</i><b>' + mmEsc(q.name) + '</b><span>' + mmEsc(altTxt(q)) + '</span><em>' + mmEsc(f.tp[k]) + '</em>',
        ' data-i="' + k + '" data-key="' + mmEsc(f.key) + '"' + (k === i ? ' aria-current="true"' : ''));
    }).join('');
  }
  /* "Previous" and "passed" for the next point; for another point, the way back to it. Without a flight of my own: "Close", and "This is my flight", which a folded column leaves out */
  function footHtml(f, isNext, open) {
    const my = ST.mine ? flightOf(ST.mine) : null, folded = ST.side && !open;
    if (!isNext) {
      if (my) return btn('nx', 'go', ICON.back + withName('bd.to', my.points[ST.next].name), named(tr('bd.to', { name: my.points[ST.next].name })));
      if (folded || f.noRoute) return btn('nx', 'go', mmEsc(tr('f.close')));
      return btn('nx', 'cl', mmEsc(tr('f.close'))) + btn('pick', 'go', ICON.star + '<span class="mm-lb"><span class="w">' + mmEsc(tr('bd.mine')) + '</span></span>', ' data-key="' + mmEsc(f.key) + '"');
    }
    const name = my.points[ST.next].name, last = ST.next >= my.ll.length - 1;
    const go = last ? '<span class="mm-lb"><span class="w">' + mmEsc(tr('bd.last')) + '</span></span>' : ICON.ok + (folded ? '<span class="mm-lb"><span class="w">' + mmEsc(tr('bd.pass')) + '</span></span>' : withName('bd.passed', name));
    return btn('prev', 'pv', ICON.left + '<span>' + mmEsc(tr('bd.prev')) + '</span>', named(tr('bd.prev')) + (ST.next <= 1 ? ' disabled' : '')) +
      btn('pass', 'go', go, named(last ? tr('bd.last') : tr('bd.passed', { name: name })) + (last ? ' disabled' : ''));
  }
  function pointHtml(sh, open) {
    const f = sh.f, i = sh.i, q = f.points[i], p = { lat: f.ll[i][0], lon: f.ll[i][1] };
    const isNext = f.key === ST.mine && i === ST.next;
    let ys = null;
    try { ys = RPMM.navYear(); } catch (e) { ys = null; }
    const dv = RPMM.declAt(p, ys), mag = dv != null;       /* magnetic heading and the variation only when the Route Planner really computes a variation */
    const leg = i > 0 ? RPMM.legInfo({ lat: f.ll[i - 1][0], lon: f.ll[i - 1][1] }, p, ys) : null;
    const fig = function (label, value) { return '<span><small>' + mmEsc(label) + '</small><b>' + mmEsc(value) + '</b></span>'; };
    let h = '<div class="bd-h">' + sampleHtml(f, isNight(), 'mk') + '<div class="bd-t"><small><span>' + mmEsc(tr(isNext ? 'bd.next' : 'bd.point', { i: i, n: f.points.length - 1 })) + '</span>' +
      (!ST.side && window.innerWidth >= 400 ? '<span class="fn">· ' + mmEsc(f.name) + '</span>' : '') +
      (ST.side && (!open || ST.low) ? '' : '<span>· ' + mmEsc(altTxt(q)) + '</span>') + '</small><b>' + mmEsc(q.name) + '</b></div>' + foldButton(open) + '</div>';
    h += '<div class="bd-b"><div class="bd-d"><div class="d3">' + fig(tr(mag ? 'f.hdg.m' : 'f.hdg.t'), leg ? leg.cap + '°' : '—') + fig(tr('f.dist'), leg ? RPMM.fmtDist(leg.km) : '—') +
      fig(tr('f.t'), f.tp[i].replace('T+', '')) + '</div>';
    ST.chartAt = null;
    if (open) {
      h += linesHtml(f, i, p, dv);
      const af = ST.cfg ? null : airfieldAt(f.ll[i]);
      if (af) { ST.chartAt = f.ll[i]; h += btn('charts', 'act', mmEsc(tr('charts', { name: af.name }))); }
      h += btn('fg', 'act gear', ICON.lines + '<span>' + mmEsc(tr('f.cfg')) + '</span>', ' aria-pressed="' + ST.cfg + '"');
    }
    h += '</div>' + (open ? '<div class="bd-r">' + routeHtml(f, i) + '</div>' : '') + '</div>';
    return h + '<div class="bd-f">' + footHtml(f, isNext, open) + '</div>';
  }
  /* the two buttons on the map: day or night, and back to the leg in progress (with a chosen flight) */
  function mapButtons() {
    const day = $('mm-dayb'), aim = $('mm-aim'), dn = tr(ST.day ? 'night' : 'day'), my = ST.mine ? flightOf(ST.mine) : null;
    day.innerHTML = ST.day ? ICON.moon : ICON.sun; day.title = dn; day.setAttribute('aria-label', dn);
    aim.title = tr('bd.aim'); aim.setAttribute('aria-label', aim.title);
    aim.hidden = !my || my.noRoute;
  }
  /* the board is written anew at each change; where the inside was scrolled is kept as long as it shows the same thing */
  function band() {
    const b = $('mm-band'), c = document.body.classList;
    /* without a flight of my own and without a point touched, flight mode has no board: the map takes the whole screen */
    if (!ST.mine) ST.picking = false;
    const pick = ST.vol && ST.picking, sh = ST.vol && !pick ? shown() : null, open = pick || (!!sh && ST.bopen);
    b.hidden = ST.vol && !pick && !sh;
    c.toggle('mm-side', ST.vol && ST.side); c.toggle('mm-low', ST.vol && ST.low); c.toggle('mm-tall', ST.vol && ST.tall); c.toggle('mm-bopen', open);
    ST.sig = formSig();
    b.setAttribute('aria-label', tr('bd.name'));
    mapButtons();
    if (!ST.vol || b.hidden) { b.innerHTML = ''; ST.view = ''; ST.chartAt = null; return; }
    const view = [sh ? sh.f.key : '', ST.cfg, ST.side, open].join('|'), point = sh ? sh.i : '';
    const scroll = function (s) { const e = b.querySelector(s); return e ? e.scrollTop : 0; };
    /* the list keeps its place; what holds the data comes back to its top when the point shown changes */
    const kept = view !== ST.view ? [] : point === ST.point ? ['.bd-b', '.bd-d', '.bd-r'] : ['.bd-r'];
    const at = kept.map(scroll);
    ST.view = view; ST.point = point;
    b.classList.toggle('pick', pick);
    if (pick) ST.chartAt = null;
    b.innerHTML = pick ? pickHtml() : pointHtml(sh, open);
    kept.forEach(function (s, k) { const e = b.querySelector(s); if (e) e.scrollTop = at[k]; });
  }
  /* where the list scrolls by itself (a tall column, upright from 720 px), the next point is brought into sight when asked (ST.see): entering flight mode, a point passed, a flight
     chosen, the settings closed, the board opened or turned. Elsewhere all scrolls together and stays at its top, where the data of the point are */
  function seeNext() {
    const b = $('mm-band'), row = b.querySelector('.rw.nx'), s = b.querySelector('.bd-r');
    if (!row || !s || !ST.see) return;
    ST.see = false;
    if (!/auto|scroll/.test(getComputedStyle(s).overflowY)) return;
    const box = s.getBoundingClientRect(), r = row.getBoundingClientRect();
    if (r.bottom > box.bottom) s.scrollTop += Math.ceil(r.bottom - box.bottom);
    else if (r.top < box.top) s.scrollTop -= Math.ceil(box.top - r.top);
  }
  /* after a gesture in the board the focus stays on the same button; when it is gone (or inactive), on the first button of the foot */
  function refocus(from) {
    if (!from || !ST.vol) return;
    const b = $('mm-band'), d = from.dataset, usable = function (e) { return !e.disabled && e.getClientRects().length > 0; };
    let el = d.fl ? b.querySelector('input[data-fl="' + d.fl + '"]')
      : Array.from(b.querySelectorAll('[data-mm]')).find(function (e) { return e.dataset.mm === d.mm && e.dataset.i === d.i && e.dataset.key === d.key; });
    if (!el || !usable(el)) el = Array.from(b.querySelectorAll('.bd-f button')).find(usable) || Array.from(b.querySelectorAll('.bd-r button')).find(usable) || Array.from(b.querySelectorAll('button')).find(usable);
    if (el) el.focus({ preventScroll: !d.fl });       /* the settings open at their top: their boxes are what is looked for, the gear stays under them */
  }
  /* the airfield a point stands on: the nearest icon of the airfields pane within 3 km, measured by Leaflet alone (the position of the icon, then the distance); the Route Planner opens its charts when the icon is clicked */
  const AF_NEAR = 3000;
  function airfieldAt(ll) {
    const pane = RPMM.map().getPane('airfields');
    let best = null;
    if (!pane || !ll) return null;
    Array.from(pane.querySelectorAll('.af-icon')).forEach(function (el) {
      const pos = L.DomUtil.getPosition(el), name = el.getAttribute('title');
      if (!pos || !name) return;
      const d = RPMM.map().distance(RPMM.map().layerPointToLatLng(pos), ll);
      if (d <= AF_NEAR && (!best || d < best.d)) best = { el: el, name: name, d: d };
    });
    return best;
  }
  /* the free part of the map, in its own pixels: under what stands at the top, the day button included, left of "Recentre" when it is there */
  function freeArea() {
    const box = RPMM.map().getContainer().getBoundingClientRect(), wake = $('mm-wake');
    let top = box.top, right = box.right;
    ['mm-envol', 'mm-shst', 'fallback', 'mm-wake', 'tapmode', 'mm-dayb'].forEach(function (id) {
      const e = $(id), r = e ? e.getBoundingClientRect() : null;
      if (!r || !r.height || (e === wake && (!wake.textContent || wake.classList.contains('gone')))) return;
      top = Math.max(top, r.bottom);
    });
    const b = $('mm-aim').getBoundingClientRect();
    if (b.width) right = Math.min(right, b.left);
    return { left: 0, top: top - box.top, right: right - box.left, bottom: box.height };
  }
  /* The map goes to the point shown: the leg (the point before and the point shown) stands in the middle of the free part when it holds there, otherwise the point does.
     how: 'leg' keeps the zoom (the board folded, opened or turned); 'step' (passed, previous, a point of the list) zooms out, by the smallest step, until the leg holds, and never zooms in;
     'seen' (a point touched on the map) moves the map only if the point is not in the free part */
  const EDGE = 16;       // what a point keeps clear of the edges of the free part: its ring
  function recenter(how) {
    const sh = shown();
    if (!sh || !ST.vol) return;
    const map = RPMM.map(), a = freeArea(), pt = function (k) { return map.latLngToContainerPoint(sh.f.ll[k]); };
    const w = a.right - a.left - 2 * EDGE, h = a.bottom - a.top - 2 * EDGE, mid = L.point((a.left + a.right) / 2, (a.top + a.bottom) / 2);
    let c = pt(sh.i);
    if (how === 'seen' && c.x >= a.left + EDGE && c.x <= a.right - EDGE && c.y >= a.top + EDGE && c.y <= a.bottom - EDGE) return;
    if (sh.i > 0) {
      const p = pt(sh.i - 1), ends = [sh.f.ll[sh.i - 1], sh.f.ll[sh.i]];
      if (Math.abs(p.x - c.x) <= w && Math.abs(p.y - c.y) <= h) c = L.point((p.x + c.x) / 2, (p.y + c.y) / 2);
      else if (how === 'step' && w > 0 && h > 0) {
        const s = map.getSize(), z = map.getBoundsZoom(L.latLngBounds(ends), false, L.point(s.x - w, s.y - h));
        const q = ends.map(function (ll) { return map.project(ll, z); });
        if (z < map.getZoom() && Math.abs(q[0].x - q[1].x) <= w + 1 && Math.abs(q[0].y - q[1].y) <= h + 1) {
          map.setView(map.unproject(q[0].add(q[1]).divideBy(2).subtract(mid.subtract(s.divideBy(2))), z), z, { animate: false });
          return;
        }
      }
    }
    map.panBy(c.subtract(mid), { animate: false });
  }
  /* the point shown stands in the free part of the map */
  function inFree() {
    const sh = shown();
    if (!sh || !ST.vol) return false;
    const c = RPMM.map().latLngToContainerPoint(sh.f.ll[sh.i]), a = freeArea();
    return c.x >= a.left && c.x <= a.right && c.y >= a.top && c.y <= a.bottom;
  }
  /* the leg in progress framed in the free part, zoom included (a flight just chosen, "Recentre") */
  function frameLeg() {
    const sh = shown(), map = RPMM.map();
    if (!sh || !ST.vol) return;
    const a = freeArea(), s = map.getSize();
    if (a.right - a.left < 4 * EDGE || a.bottom - a.top < 4 * EDGE) { recenter('leg'); return; }
    map.fitBounds([sh.f.ll[Math.max(0, sh.i - 1)], sh.f.ll[sh.i]], { paddingTopLeft: [a.left + EDGE, a.top + EDGE], paddingBottomRight: [s.x - a.right + EDGE, s.y - a.bottom + EDGE], maxZoom: FIT_MAX, animate: false });
  }
  const FIT_MAX = 13;       // a very short leg is not framed closer than this
  /* the map ends where the board begins, at the bottom or on the right: the board is measured (its safe areas included) into --mm-band and --mm-col, which mm.css reads.
     The map keeps its centre when its size changes, or (keep === false) stays where it is on the screen */
  function bandSize(keep) {
    if (!ST.vol) return;
    const b = $('mm-band'), r = b.getBoundingClientRect(), root = document.documentElement.style;
    if (!r.height && !b.hidden) return;       // not measured yet; hidden (no board), both are 0 and the map takes the screen
    root.setProperty('--mm-band', (ST.side ? 0 : r.height) + 'px');
    root.setProperty('--mm-col', (ST.side ? r.width : 0) + 'px');
    RPMM.map().invalidateSize({ animate: false, pan: keep !== false });
  }
  /* the top of the screen in flight mode, where the bar was: the tag, the label of the sharing under it, the tag of an unreachable base map, then the state of the screen.
     The state of the screen stays on the right and goes under the others when the screen is too narrow for both */
  function headFit() {
    if (!ST.vol) return;
    const root = document.documentElement.style, rect = function (id) { const e = $(id); return e ? e.getBoundingClientRect() : null; };
    /* the tag stays 8 px clear of Read / Draw / Ruler: when the map is narrow it gives up, step by step and only as far as needed, its plane, then the word beside its cross, then its spacing;
       never "In flight" nor the cross, and the name read stays */
    const tag = $('mm-envol'), modes = rect('tapmode'), steps = ['noplane', 'noword', 'tight'];
    steps.forEach(function (c) { tag.classList.remove(c); });
    steps.forEach(function (c) { if (modes && modes.width && tag.getBoundingClientRect().right + 8 > modes.left) tag.classList.add(c); });
    const stack = ['mm-envol', 'mm-shst', 'fallback'].map(rect).filter(function (r) { return r && r.height; });
    const w = $('mm-wake');
    root.removeProperty('--mm-wake-top');
    const wr = w.getBoundingClientRect();
    if (stack.some(function (r) { return r.right + 8 > wr.left && r.bottom + 8 > wr.top; })) root.setProperty('--mm-wake-top', (Math.max.apply(null, stack.map(function (r) { return r.bottom; })) + 8) + 'px');
  }
  /* everything of flight mode again. move: nothing, 'leg', 'step' or 'seen' (recenter), 'fit' (the leg framed, zoom included), 'cfg' (the settings: the map moves only if the point was
     in the free part and is not any more) */
  function renderVol(move) {
    const b = $('mm-band'), from = ST.from || (b.contains(document.activeElement) ? document.activeElement : null);
    const was = move === 'cfg' && inFree(), still = move === 'seen' || move === 'cfg';
    ST.from = null;
    persistVol();
    band(); bandSize(!still); draw();
    headFit();
    refocus(from);
    seeNext();
    if (move === 'fit') frameLeg(); else if (move === 'cfg') { if (was && !inFree()) recenter('leg'); } else if (move) recenter(move);
  }
  /* the window changes its size or the screen turns: the board takes its shape at once, and the map its place; the map goes to the point shown when the shape changes.
     A resize that changes nothing in the board only measures the map and the top of the screen again: a touch under way is not lost */
  function reshape() {
    clearTimeout(ST.blurTimer);
    if (!ST.vol) return;
    const was = ST.side;
    shape();
    if (formSig() === ST.sig) { bandSize(); headFit(); return; }
    ST.see = true;
    renderVol(ST.side !== was ? 'leg' : null);
  }

  async function wakeRequest() {
    if (ST.wakeBusy) return;
    ST.wakeBusy = true;
    try {
      const s = await navigator.wakeLock.request('screen');
      if (!ST.vol) { try { s.release(); } catch (e) { /* already released */ } }
      else {
        ST.wake = s; ST.wakeOn = true;
        if (s.addEventListener) s.addEventListener('release', function () { if (ST.wake === s) { ST.wake = null; ST.wakeOn = false; wakeState(); } });
      }
    } catch (e) { ST.wake = null; ST.wakeOn = false; }
    ST.wakeBusy = false;
    wakeState();
  }
  /* the state of the screen: "kept on" shows for a few seconds then fades out, "system sleep" stays. It is written only when it changes, so that a screen reader hears it once */
  const WAKE_MS = 4000;
  function wakeState() {
    const w = $('mm-wake'), msg = ST.wakeOn ? 'wake.on' : 'wake.off';
    if (!ST.vol || msg === ST.wakeMsg) return;
    ST.wakeMsg = msg;
    clearTimeout(ST.wakeTimer);
    w.classList.toggle('ok', ST.wakeOn);
    w.classList.remove('gone');
    wakeText();
    headFit();
    if (ST.wakeOn) ST.wakeTimer = setTimeout(function () { w.classList.add('gone'); headFit(); }, WAKE_MS);
  }
  function wakeText() {
    if (ST.wakeMsg) $('mm-wake').textContent = tr(ST.wakeMsg);
  }
  function wakeRelease() {
    const s = ST.wake;
    ST.wake = null; ST.wakeOn = false; ST.wakeMsg = null;
    clearTimeout(ST.wakeTimer);
    $('mm-wake').textContent = '';
    if (s) { try { s.release(); } catch (e) { /* already released */ } }
  }

  /* the real full screen: asked inside a gesture only, and left only if Mission Map asked for it; a refusal (or no API: Safari on iPhone) leaves the page as the Route Planner makes it */
  function fsActive() { return !!(document.fullscreenElement || document.webkitFullscreenElement); }
  function fsAsk() {
    const el = document.documentElement, rq = el.requestFullscreen || el.webkitRequestFullscreen;
    if (!rq || !(document.fullscreenEnabled || document.webkitFullscreenEnabled)) return;
    ST.fs = true;
    try { const r = rq.call(el); if (r && r.catch) r.catch(function () { ST.fs = false; }); } catch (e) { ST.fs = false; }
  }
  function fsLeave() {
    if (!ST.fs) return;
    ST.fs = false;
    const ex = document.exitFullscreen || document.webkitExitFullscreen;
    if (!ex || !fsActive()) return;
    try { const r = ex.call(document); if (r && r.catch) r.catch(function () { /* left already */ }); } catch (e) { /* left already */ }
  }
  /* in flight mode the full screen button only shows when there is a full screen to ask for: the browser offers it and the page is not in it (body.mm-fsoff, read by mm.css) */
  function fsMark() {
    const el = document.documentElement, can = !!(el.requestFullscreen || el.webkitRequestFullscreen) && !!(document.fullscreenEnabled || document.webkitFullscreenEnabled);
    document.body.classList.toggle('mm-fsoff', can && !fsActive());
  }
  /* the full map of the Route Planner (body.rp-mapfull) is only ever changed by a click on its own button, which also draws its icon: Mission Map sends that click (marked, so its own listener lets it go) */
  function mapFull() { return document.body.classList.contains('rp-mapfull'); }
  function mapFullTo(on) {
    const b = document.querySelector('.rp-full-btn');
    if (!b || mapFull() === on) return;
    ST.syn = true;
    try { b.click(); } finally { ST.syn = false; }
  }
  /* the system left the full screen (Android back, Esc): the full map of the Route Planner goes with it, in flight mode as outside it */
  function onFs() {
    fsMark();
    if (fsActive()) return;
    ST.fs = false;
    mapFullTo(false);
  }

  /* the coordinates strip of the Route Planner (#co-bar, a control of the bottom right corner of the map): in flight mode it stands in the bottom left corner, away from the two buttons,
     and it goes back to where it was, in its corner, when the mode closes. Moved in the DOM only: the control and its code stay the Route Planner's */
  function coBarPlace(on) {
    const bar = document.getElementById('co-bar'), left = RPMM.map().getContainer().querySelector('.leaflet-bottom.leaflet-left');
    if (!bar) return;
    if (on) {
      if (!left || bar.parentNode === left) return;
      ST.coHome = { parent: bar.parentNode, next: bar.nextSibling };
      left.insertBefore(bar, left.firstChild);
    } else if (ST.coHome) {
      const h = ST.coHome;
      ST.coHome = null;
      h.parent.insertBefore(bar, h.next && h.next.parentNode === h.parent ? h.next : h.parent.firstChild);
    }
  }
  /* the coordinates bubble of the Route Planner (popup of class co-popup) opened outside flight mode where the unfolded legend stands: the map moves, without animation, just enough for the bubble
     to stand above the legend or to its left, 8 px clear of it, whichever asks the least; the bubble never leaves the top or the left of the map (the margins of the bubble's own autopan: 72 px, 64 px);
     if there is no room, the map stays. Leaflet's own autopan (the bubble near an edge) runs first: the check is made when it is over. In flight mode nothing stands over the map */
  const CO_GAP = 8, CO_TOP = 72, CO_LEFT = 64;
  function coRect(pop) {
    const el = pop.getElement && pop.getElement();
    if (!el) return null;
    const parts = [el.querySelector('.leaflet-popup-content-wrapper'), el.querySelector('.leaflet-popup-tip-container')].filter(Boolean).map(function (e) { return e.getBoundingClientRect(); });
    if (!parts.length) return null;
    return { left: Math.min.apply(null, parts.map(function (r) { return r.left; })), top: Math.min.apply(null, parts.map(function (r) { return r.top; })),
      right: Math.max.apply(null, parts.map(function (r) { return r.right; })), bottom: Math.max.apply(null, parts.map(function (r) { return r.bottom; })) };
  }
  /* what stands over the map that a bubble has to clear: outside flight mode the unfolded legend, to its left when it is on the side, above it when it is a drawer */
  function coObstacle(map) {
    if (ST.vol || LG.folded) return null;
    const r = $('panel').getBoundingClientRect(), drawer = r.left <= map.left;
    return { r: r, up: drawer, left: !drawer };
  }
  function coClear(pop) {
    if (!pop.isOpen()) return;
    const b = coRect(pop), m = RPMM.map().getContainer().getBoundingClientRect(), o = b && coObstacle(m);
    if (!o) return;
    const f = o.r;
    if (!(f.width > 0 && f.height > 0) || b.right <= f.left || b.left >= f.right || b.bottom <= f.top || b.top >= f.bottom) return;       // the rectangles do not cut
    const up = b.bottom - f.top + CO_GAP, lf = b.right - f.left + CO_GAP;
    const upOk = o.up && b.top - up >= m.top + CO_TOP, lfOk = o.left && b.left - lf >= m.left + CO_LEFT;
    if (upOk && (!lfOk || up <= lf)) RPMM.map().panBy([0, up], { animate: false });
    else if (lfOk) RPMM.map().panBy([lf, 0], { animate: false });
  }
  function coBubble() {
    const map = RPMM.map();
    let auto = false;
    const clear = function (pop) {
      const was = auto;
      auto = false;
      if (was) map.once('moveend', function () { coClear(pop); });
      else coClear(pop);
    };
    /* a bubble that grows once open (the ground elevation comes to the coordinates): looked at again, outside flight mode */
    const grown = function () { const pop = this; if (!ST.vol) setTimeout(function () { clear(pop); }, 0); };
    map.on('autopanstart', function () { auto = true; });
    map.on('moveend', function () { auto = false; });
    map.on('popupopen', function (ev) { ev.popup.on('contentupdate', grown); clear(ev.popup); });
    map.on('popupclose', function (ev) { ev.popup.off('contentupdate', grown); });
  }

  function setVol(on, gesture) {
    const btn = $('mm-vol'), tag = $('mm-envol'), focused = document.activeElement === (on ? btn : tag);
    /* a menu of the bar left open would stay on the screen without it: the Route Planner closes its menus when the window is left or resized */
    if (on && document.querySelector('.tbm-panel')) { window.dispatchEvent(new Event('blur')); window.dispatchEvent(new Event('resize')); }
    if (on) {
      ST.pre = mapFull();
      if (gesture) fsAsk();
      if (ST.fs) mapFullTo(true);       // the full screen is asked: the map of the Route Planner is full, its icon says "leave"
    } else {
      if (ST.pre) mapFullTo(true); else { mapFullTo(false); fsLeave(); }       // what it was before flight mode comes back; the full screen stays when the map was full before
      ST.pre = false;
    }
    ST.vol = on; ST.cfg = false;
    document.body.classList.toggle('mm-vol', on);
    btn.setAttribute('aria-pressed', String(on));
    fsMark();
    coBarPlace(on);
    if (on) {
      ST.sel = null; ST.picking = false; ST.see = true; ST.w = 0; shape();
      ST.bopen = ST.side || window.innerWidth >= 720;       // folded on an upright screen under 720 px wide, open elsewhere
      wakeRequest();
    }
    else wakeRelease();
    RPMM.map().invalidateSize({ animate: false });
    /* after the map has taken its new size about its centre: a change of focus makes the Route Planner resize it from its corner, and the view would creep at each round trip */
    if (focused) (on ? tag : btn).focus({ preventScroll: true });
    renderVol(null);
    setTimeout(function () { RPMM.map().invalidateSize({ animate: false }); }, 50);
  }

  /* ---------- the theatre is the Route Planner's: whoever changes it (the list, the bar, another tab, this page), the panel and the map follow ---------- */
  function goTheatre(id) { RPMM.setTheatre(id); onTheatre(); }
  function onTheatre() {
    const th = curTh();
    if (th === ST.th) return;
    ST.th = th; ST.sel = null; ST.next = 1;
    if (ST.vol) setVol(false);
    clampMine();
    renderAll();
    if (!ST.vol) fitAll();
  }
  /* the day mode: flight mode in the colours of the theme (body.mm-jour); the night red is the default */
  function setDay(on) {
    ST.day = on;
    document.body.classList.toggle('mm-jour', on);
    try { if (on) localStorage.setItem(KEYS.day, '1'); else localStorage.removeItem(KEYS.day); } catch (e) { warnStore(); }
    band(); draw();       // the marks of the flights change with the night
  }

  /* ---------- the sharing through the Squadron Ready Room ----------
     Three modes, decided once at the start (before restore()): local (the page of today: no request at all), choose (my missions of the week) and shared (one mission).
     Outside the shared mode nothing here runs. In the shared mode the page neither reads nor writes the local files of the device (mm_packages_v1, the layers of the Route Planner):
     what it shows are the deposits of the mission, read from the server, and its own drawing, which it deposits. */
  function enc(x) { return encodeURIComponent(x); }
  function listUrl() { return '/api/events/' + enc(SH.event) + '/occurrences/' + enc(SH.occ) + '/depots'; }
  function api(method, url, body, keepalive) {
    const o = { method: method, credentials: 'same-origin' };
    if (body != null) { o.body = body; o.headers = { 'Content-Type': 'application/json' }; }
    if (keepalive) o.keepalive = true;
    return fetch(url, o).catch(function (e) { throw new NetErr(e); });       // a request that does not go through is a network error
  }
  /* what interrupts the sharing: a request that fails, an answer that cannot be read, a status nobody expects. Any other exception is a fault of this page: said once, in the console, and nothing more */
  function NetErr(e) { this.net = true; this.cause = e; }
  async function bodyOf(r, how) {
    try { return await (how === 'json' ? r.json() : r.text()); } catch (e) { throw new NetErr(e); }
  }
  function fault(e) {
    if (e && e.net) { lost('net'); return; }
    if (!SH.logged) { SH.logged = true; try { console.error('Mission Map, sharing:', e); } catch (x) { /* no console */ } }
  }
  async function detailOf(r) {
    try { const j = await r.json(); return isObj(j) && typeof j.detail === 'string' ? j.detail : ''; } catch (e) { return ''; }
  }
  /* the text of a refusal of the server, or null (a 401: told by lost()) */
  async function errText(r) {
    if (r.status === 401) { lost('session'); return null; }
    if (r.status === 409) return tr('err.max');
    if (r.status === 413) return tr('share.big');
    return (await detailOf(r)) || tr('share.later');
  }
  /* the mode: null (local, decided at once, no request) or the one the address asks for; /api/me decides the rest */
  function atShare() {
    try { return /^https?:$/.test(location.protocol) && location.pathname === SHARE_PATH; } catch (e) { return false; }
  }
  function shareCandidate() {
    try {
      if (!atShare()) return null;
      const q = new URLSearchParams(location.search);
      if (q.get('local') === '1') return null;
      const ev = q.get('event') || '', oc = q.get('occ') || '';
      const ok = /^[A-Za-z0-9-]{1,64}$/.test(ev) && /^\d{4}-\d{2}-\d{2}$/.test(oc);
      return { event: ok ? ev.toLowerCase() : '', occ: ok ? oc : '' };
    } catch (e) { return null; }
  }
  async function fetchMe() {
    const ctl = typeof AbortController === 'function' ? new AbortController() : null;
    const timer = setTimeout(function () { if (ctl) ctl.abort(); }, ME_MS);
    try {
      const r = await fetch('/api/me', { credentials: 'same-origin', signal: ctl ? ctl.signal : undefined });
      if (r.status !== 200) return null;
      const me = await r.json();
      return isObj(me) ? me : null;
    } catch (e) { return null; } finally { clearTimeout(timer); }
  }
  /* the callsign, as the Ready Room writes it (callsign() of its app.js): the role prefixes taken off the front of a name, over and over */
  function escTok(t) { return String(t).replace(/[.^$*+?{}()|[\]\\-]/g, '\\$&').replace(/\s+/g, '\\s*'); }
  function setMe(me) {
    SH.me = me;
    const pf = Array.isArray(me.name_prefixes) ? me.name_prefixes.filter(function (x) { return typeof x === 'string'; }) : [];
    SH.re = pf.length ? new RegExp('^\\s*\\[?\\s*(?:' + pf.map(escTok).join('|') + ')\\s*\\]?\\s*\\|?\\s*', 'i') : null;
  }
  function callsign(name) {
    if (!name || !SH.re) return name || '';
    let out = String(name), prev;
    do { prev = out; out = out.replace(SH.re, ''); } while (out !== prev && out);
    return out.trim() || String(name);
  }
  /* the dates of the server: ISO, in UTC (a string without a zone is UTC too) */
  function parseIso(s) {
    if (typeof s !== 'string') return null;
    const d = new Date(/(?:Z|[+-]\d\d:?\d\d)$/i.test(s) ? s : s + 'Z');
    return isNaN(d.getTime()) ? null : d;
  }
  function timeTxt(d) { return d ? pad2(d.getHours()) + ':' + pad2(d.getMinutes()) : ''; }
  function dateTxt(d) { return d ? (d.getDate() + ' ' + (MONTHS[RPMM.lang()] || MONTHS.fr)[d.getMonth()]).toUpperCase() : ''; }
  /* the name of a theatre as the list of the Route Planner writes it */
  function thLabel(id) {
    const o = Array.from($('theatre').options).find(function (x) { return x.value === id; }), lbl = o ? o.textContent.trim() : '';
    return lbl || id;
  }

  /* -- the pill of the bar -- */
  function pillRender() {
    if (SH.mode !== 'shared') return;
    let e = $('mm-share');
    if (!e) {
      e = document.createElement('span');
      e.id = 'mm-share'; e.className = 'mm-share'; e.setAttribute('role', 'status');
      e.innerHTML = '<i></i><span></span>';
      const vb = $('mm-vol');
      vb.parentNode.insertBefore(e, vb);
    }
    const txt = SH.off ? tr('share.pill.off') : tr('share.pill', { title: SH.mission && SH.mission.titre ? SH.mission.titre : tr('share.title') });
    e.hidden = !!SH.denied;
    e.classList.toggle('off', SH.off);
    e.querySelector('span').textContent = txt;
    e.title = txt; e.setAttribute('aria-label', txt);
    /* in flight mode the bar is gone: a label under the tag says the state, written only when it changes, so that a screen reader hears it once */
    const l = $('mm-shst'), state = tr(SH.off ? 'share.pill.off' : 'share.on');
    l.hidden = !!SH.denied;
    l.classList.toggle('off', SH.off);
    if (l.lastChild.textContent !== state) l.lastChild.textContent = state;
    headFit();
  }

  /* -- the connection: the stream, and what to do when it drops -- */
  function lost(kind) {
    if (SH.mode !== 'shared' || SH.denied) return;
    const session = kind === 'session', was = SH.off;
    SH.off = true;
    pillRender();
    if (!was || (session && !SH.toldSession)) {
      RPMM.showToast(tr(session ? 'share.session' : 'share.lost'), { type: 'err' });
      if (session) SH.toldSession = true;
    }
    if (!SH.retry) retryLater();
  }
  /* until the stream is back (onopen), or a list succeeds: a list every RETRY_MS */
  function retryLater() {
    clearTimeout(SH.retry);
    SH.retry = setTimeout(function () {
      SH.retry = 0;
      if (!SH.off || SH.denied) return;
      syncList().then(function () { if (SH.off && !SH.retry && !SH.denied) retryLater(); });
    }, RETRY_MS);
  }
  function restored(fromList) {
    if (!SH.off) return;
    SH.off = false; SH.toldSession = false;
    clearTimeout(SH.retry); SH.retry = 0;
    pillRender();
    RPMM.showToast(tr('share.back'), { type: 'ok' });
    if (SH.es && SH.es.readyState === 2) { SH.es = null; openStream(); }       // a stream the browser gave up on (a 401) is opened again
    if (!fromList) syncList();
    flushDrawing(false);
  }
  function openStream() {
    if (SH.es && SH.es.readyState !== 2) return;
    try {
      const es = new EventSource('/api/stream');
      SH.es = es;
      es.onmessage = function (e) {
        if (SH.es !== es) return;
        let m = null;
        try { m = JSON.parse(e.data); } catch (x) { m = null; }
        if (isObj(m) && m.type === 'invalidate' && m.scope === 'depots' && String(m.event_id).toLowerCase() === SH.event && m.occ_date === SH.occ) syncList();
      };
      let first = true;
      es.onopen = function () {
        if (SH.es !== es) return;
        const was = SH.off;
        restored(false);
        if (first && !was) syncList();       // what was deposited between the first list and the opening of the stream shows without waiting for a message
        first = false;
      };
      es.onerror = function () { if (SH.es === es) lost('net'); };
    } catch (e) { lost('net'); }
  }

  /* -- the Battleground layer of the server: read-only, held here and in the list of layers, never written on the device nor deposited. Asked for only once the page knows it may (bgStart) -- */
  const BG = { layer: null, sig: '', busy: false, on: false, started: false, at: 0, timer: 0 };
  function bgList() { return BG.layer ? [BG.layer] : []; }
  function bgLine(l) {
    const d = parseIso(l.source.updated);
    if (!d) return tr('bg.ro');
    const day = d.toDateString() === new Date().toDateString() ? '' : d.getDate() + ' ' + (MONTHS[RPMM.lang()] || MONTHS.fr)[d.getMonth()] + ' ';
    return tr('bg.ro.at', { h: day + timeTxt(d) });
  }
  function bgStart() {
    if (BG.started) return;
    BG.started = BG.on = true;
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible' && Date.now() - BG.at >= BG_MS) bgLoad(false); });
    bgLoad(false);
  }
  function bgStop() { BG.on = false; clearTimeout(BG.timer); }
  /* the layer received (null: the server has none) takes the place of the one before, at the head of the list; the same objects change the time of its line only, without drawing the map again.
     Nothing is written on the device (hence drawLayers, not layersChanged): it comes with no gesture, and another tab may have changed the layers kept there */
  function bgPut(l, sig) {
    const ls = RPMM.layers(), old = BG.layer;
    if (!l && !old) return;
    if (l && old) {
      l.visible = old.visible;
      if (sig === BG.sig && ls.indexOf(old) >= 0 && ls.every(function (x) { return x === old || !x.source || x.source.kind !== 'battleground'; })) { old.source.updated = l.source.updated; return; }
    }
    /* the one of the server replaces any Battleground layer opened from a file */
    for (let k = ls.length - 1; k >= 0; k--) if (ls[k] === old || (l && ls[k].source && ls[k].source.kind === 'battleground')) ls.splice(k, 1);
    BG.layer = l; BG.sig = sig;
    if (l) ls.unshift(l);
    window.drawLayers(); panel();
  }
  /* one request at a time; `said`: asked by its button, which tells the outcome */
  async function bgLoad(said) {
    if (!BG.on || BG.busy || (!said && document.visibilityState === 'hidden')) return;
    BG.busy = true; clearTimeout(BG.timer);
    if (BG.layer) panel();
    const ctl = typeof AbortController === 'function' ? new AbortController() : null;
    const wait = setTimeout(function () { if (ctl) ctl.abort(); }, BG_WAIT_MS);
    let ok = false;
    try {
      const r = await fetch(BG_URL, { credentials: 'same-origin', signal: ctl ? ctl.signal : undefined });
      if (r.status === 404) { ok = true; if (BG.on) bgPut(null, ''); }
      else if (r.status === 401 || r.status === 403) { if (!BG.layer) bgStop(); }
      else if (r.status === 200) {
        const j = await r.json();
        const raw = isObj(j) && j.format === LAYERS_FORMAT && Array.isArray(j.layers) ? j.layers.find(function (x) { return isObj(x) && isObj(x.source) && x.source.kind === 'battleground'; }) : null;
        const l = raw ? RPMM.cfLayer(raw) : null;
        if (l && BG.on) { ok = true; bgPut(l, JSON.stringify(raw.items)); }
      }
    } catch (e) { /* the last layer received stays; the sharing is not said to be interrupted for it */ } finally { clearTimeout(wait); }
    BG.busy = false; BG.at = Date.now();
    if (BG.on) BG.timer = setTimeout(function () { bgLoad(false); }, BG_MS);
    if (BG.layer) panel();
    if (said && !SH.denied) RPMM.showToast(tr(ok ? 'bg.ok' : 'bg.err'), { type: ok ? 'ok' : 'err' });
  }

  /* -- the lists: one request at a time; a message that comes during one asks for one more after it, and only one -- */
  async function syncList() {
    if (SH.mode !== 'shared' || SH.denied) return;
    if (SH.busy) { SH.again = true; return; }
    SH.busy = true;
    document.documentElement.setAttribute('data-mm-sync', '1');       // a list is being read: the tests wait for it to go
    try {
      do {
        SH.again = false;
        try {
          if (!SH.init && !(await initMission())) continue;
          await listOnce();
        } catch (e) { fault(e); }
      } while (SH.again && !SH.denied);
    } finally { SH.busy = false; document.documentElement.removeAttribute('data-mm-sync'); }
  }
  /* my missions: this one gives its title, its day and its theatre, and says that I am present */
  async function initMission() {
    const r = await api('GET', '/api/missions/miennes');
    if (r.status === 401) { lost('session'); return false; }
    let list = [];
    if (r.status === 200) {
      let j = null;
      try { j = await r.json(); } catch (e) { j = null; }
      if (!isObj(j) || !Array.isArray(j.missions)) { lost('net'); return false; }
      list = j.missions;
    } else if (r.status !== 403) { lost('net'); return false; }
    SH.mission = list.find(function (m) { return isObj(m) && String(m.event_id).toLowerCase() === SH.event && m.occ_date === SH.occ; }) || null;
    if (!SH.mission) {       // not within the week the list covers: the occurrence itself says whether I am present at it
      const out = await presentOutside();
      if (out === 401) { lost('session'); return false; }
      SH.mission = out || null;
    }
    SH.present = !!SH.mission;
    const name = SH.mission && typeof SH.mission.map_name === 'string' ? SH.mission.map_name : '';
    const th = Object.prototype.hasOwnProperty.call(THEATRE_OF, name) ? THEATRE_OF[name] : '';
    SH.theatre = th && theatreKnown(th) ? th : '';
    SH.init = true;
    if (SH.theatre && SH.theatre !== curTh()) goTheatre(SH.theatre);
    pillRender();
    drawingChanged();             // a drawing made before the mission was read goes now
    return true;
  }
  /* a mission outside the window of my missions: read once, from the occurrence. The mission as the page names it if I am in its roster of the present; 401 for a session that is gone; otherwise null (a reader, as before) */
  async function presentOutside() {
    const id = SH.me && SH.me.id != null ? String(SH.me.id) : '';
    if (!id) return null;
    try {
      const r = await api('GET', '/api/events/' + enc(SH.event) + '/occurrences/' + enc(SH.occ));
      if (r.status === 401) return 401;
      if (r.status !== 200) return null;
      const j = await r.json();
      if (!isObj(j) || !isObj(j.roster) || !Array.isArray(j.roster.present)) return null;
      if (!j.roster.present.some(function (e) { return isObj(e) && e.profile_id != null && String(e.profile_id) === id; })) return null;
      return { event_id: SH.event, occ_date: SH.occ, titre: j.title, debut: j.start_at_utc, map_name: j.map_name };
    } catch (e) { return null; }       // a failed or unreadable answer leaves the page a reader, and does not cut the sharing
  }
  async function listOnce() {
    const sent = SH.dr.done;       // the drawings sent before this list was asked for
    const r = await api('GET', listUrl());
    if (r.status === 401) { lost('session'); return; }
    if (r.status === 403 || r.status === 404) { deny(await detailOf(r)); return; }
    if (r.status !== 200) { lost('net'); return; }
    let j = null;
    try { j = await r.json(); } catch (e) { j = null; }
    if (!isObj(j) || !Array.isArray(j.depots)) { lost('net'); return; }
    if (j.lecteur !== true) { deny(''); return; }
    openStream();                 // the stream is opened for a mission that shows its deposits only (never after a refusal)
    bgStart();                    // the same for the Battleground layer
    const deps = j.depots.filter(function (d) { return isObj(d) && typeof d.id === 'string' && (d.kind === 'paquet' || d.kind === 'calque'); });
    /* the content of a deposit that is new, or whose sha256 has changed; the others are kept as they are */
    for (let i = 0; i < deps.length; i++) {
      const d = deps[i], c = SH.cache.get(d.id);
      if (c && c.sha === d.sha256) continue;
      const g = await api('GET', '/api/depots/' + enc(d.id));
      if (g.status === 401) { lost('session'); return; }
      if (g.status !== 200) { SH.cache.delete(d.id); continue; }
      SH.cache.set(d.id, parseDeposit(d, await bodyOf(g, 'text')));
    }
    const live = new Set(deps.map(function (d) { return d.id; }));
    Array.from(SH.cache.keys()).forEach(function (k) { if (!live.has(k)) SH.cache.delete(k); });
    restored(true);
    const stale = SH.dr.done !== sent;       // a drawing of mine was sent while this list was on its way: it says nothing of it
    applyShared(deps, stale);
    if (stale) SH.again = true;
  }
  /* what a deposit's content gives: a package reduced (or its refusal), the layers of a layers file */
  function parseDeposit(dep, text) {
    const c = { sha: dep.sha256, text: text, red: null, sig: '', layers: null, drawn: false, ro: null };
    let d = null;
    try { d = JSON.parse(text); } catch (e) { d = null; }
    if (dep.kind === 'paquet') {
      try { c.red = d === null ? { err: 'err.format', args: { file: dep.nom } } : reducePackage(d, dep.nom); } catch (e) { c.red = { err: 'err.read', args: { file: dep.nom } }; }
      if (!c.red.err) c.sig = hash53(JSON.stringify([c.red.theatre, c.red.missionDate, c.red.flights]));
    } else {
      c.layers = [];
      if (isObj(d) && d.format === LAYERS_FORMAT && Array.isArray(d.layers)) d.layers.forEach(function (x) {
        let l = null;
        try { l = RPMM.cfLayer(x); } catch (e) { l = null; }
        if (l) c.layers.push(l);
      });
      c.drawn = c.layers.length > 0 && c.layers.every(function (l) { return l.source.kind === 'drawn'; });
    }
    return c;
  }
  /* the mission shows nothing: the refusal, and the way out */
  function deny(detail) {
    SH.denied = detail || tr('share.denied');
    SH.off = false; clearTimeout(SH.retry); SH.retry = 0;
    clearTimeout(SH.dr.timer); SH.dr.timer = 0;
    if (SH.es) { try { SH.es.close(); } catch (e) { /* closed */ } SH.es = null; }
    ST.pk = []; SH.cache.clear(); SH.layerDep.clear(); SH.rawIds.clear(); SH.deps = []; SH.sig = '';
    SH.others = []; SH.snap = []; BG.layer = null; bgStop();
    RPMM.layers().splice(0, RPMM.layers().length); SH.arr = RPMM.layers();
    RPMM.layersChanged();
    pillRender();
    legendReset();
    renderAll();
  }

  /* -- the screen follows the list -- */
  function applyShared(deps, stale) {
    const first = !SH.applied;
    const sig = JSON.stringify(deps.map(function (d) { return [d.id, d.kind, d.nom, d.sha256, d.le, !!d.mien, !!d.peut_retirer, d.par && d.par.nom, SH.cache.has(d.id)]; }));
    if (!first && sig === SH.sig) return;
    SH.applied = true; SH.sig = sig; SH.deps = deps;
    const ordered = deps.slice().reverse();       // the oldest first
    const oldKeys = new Set(allFlights().map(function (f) { return f.key; }));
    ST.pk = ordered.filter(function (d) { return d.kind === 'paquet'; }).map(function (d) {
      const c = SH.cache.get(d.id);
      const p = { id: 'd' + d.id, file: d.nom, openedAt: timeTxt(parseIso(d.le)), theatre: '', missionDate: '', flights: [], fl: [], sig: '', dep: d, bad: '' };
      if (c && c.red && !c.red.err) {
        p.theatre = c.red.theatre; p.missionDate = c.red.missionDate; p.flights = c.red.flights; p.sig = c.sig;
        try { decorate(p); } catch (e) { p.flights = []; p.fl = []; p.bad = tr('err.read', { file: d.nom }); }
      } else p.bad = c && c.red ? tr(c.red.err, c.red.args) : tr('err.read', { file: d.nom });
      return p;
    });
    if (first && !SH.theatre) {          // no theatre for the mission: the map goes where the latest package is, as opening it would
      const last = ST.pk.slice().reverse().find(function (p) { return !p.bad && p.fl.length; });
      if (last && last.theatre !== curTh()) goTheatre(last.theatre);
    }
    const layersNew = applyLayers(ordered, stale) || first;
    if (SH.restored) {
      const keys = new Set(allFlights().map(function (f) { return f.key; }));
      oldKeys.forEach(function (k) {
        if (keys.has(k)) return;
        ST.hidden.delete(k); ST.open.delete(k);
        Object.keys(ST.mines).forEach(function (th) { if (ST.mines[th] === k) delete ST.mines[th]; });
        if (ST.sel && ST.sel.key === k) ST.sel = null;
      });
    }
    let wantVol = false;
    if (!SH.restored) {                  // the device settings (★, hidden, flight mode, day) are read once the flights are known
      SH.restored = true;
      wantVol = restore();
      ST.ready = true;
      document.body.classList.toggle('mm-jour', ST.day);
      wakeText();
    }
    clampMine();
    if (layersNew) RPMM.layersChanged();
    pillRender();
    if (allFlights().some(function (f) { return !oldKeys.has(f.key); })) persist();       // new flights: the device settings are written back, without those of the flights that left
    renderAll();
    if (first && !ST.vol) fitAll();
    if (wantVol) setVol(true);
  }
  /* CF_LAYERS holds the layers of the other deposits (read-only: the Route Planner's tools only change a layer whose source is `drawn`) and my drawing (`drawn`, as it was made).
     `stale`: a drawing of mine was sent while this list was on its way, so the list knows nothing of it: it gives the packages and the layers of the others, and leaves my drawing as it is. */
  function applyLayers(ordered, stale) {
    const D = SH.dr, calques = ordered.filter(function (d) { return d.kind === 'calque'; });
    const mineDep = SH.deps.find(function (d) { const c = SH.cache.get(d.id); return d.kind === 'calque' && d.mien && c && c.drawn; }) || null;
    SH.layerDep.clear(); SH.rawIds.clear();
    const others = [], from = [];
    calques.forEach(function (d) {
      const c = SH.cache.get(d.id);
      if (!c || !c.layers) return;
      c.layers.forEach(function (l) { SH.rawIds.add(l.id); });
      if (d === mineDep) return;
      if (!c.ro) c.ro = c.layers.map(function (l) { return Object.assign({}, l, { id: 'd' + d.id + ':' + l.id, source: { kind: 'combatflite', file: d.nom } }); });
      c.ro.forEach(function (l) {
        l.source.file = d.nom;
        l.visible = SH.vis.has(l.id) ? SH.vis.get(l.id) : true;       // the eye of this screen; a layer that arrives is visible
        SH.layerDep.set(l.id, d); others.push(l);
      });
      from.push(d.id + ':' + d.sha256);
    });
    let drawn = drawnLayers(), adopted = false, cleared = false;
    if (mineDep && !stale) {
      D.id = mineDep.id; D.nom = mineDep.nom;
      const c = SH.cache.get(mineDep.id);
      if (mineDep.sha256 !== D.sha && !D.busy && !D.dirty && c.layers.length) {       // my drawing, changed somewhere else (another device) or found again after a reload
        drawn = c.layers; adopted = true;
        drawn.forEach(function (l) { if (SH.vis.has(l.id)) l.visible = SH.vis.get(l.id); });
        D.sha = mineDep.sha256; D.body = c.text;
      }
    } else if (!stale && D.id && !D.busy) {
      const gone = !D.dirty && !ordered.some(function (d) { return d.id === D.id; });       // the list no longer carries my deposit (removed from another device, or by a manager) and nothing of mine waits to be sent: the drawing goes with it
      D.id = null; D.sha = ''; D.body = ''; D.nom = '';
      if (gone) { drawn = []; cleared = true; }
    }
    SH.others = others; SH.snap = drawn.slice();
    RPMM.layers().splice.apply(RPMM.layers(), [0, RPMM.layers().length].concat(bgList(), others, drawn));
    SH.arr = RPMM.layers();
    if (adopted || cleared) { D.fp = drawFp(); D.last = D.fp; }
    const sig = from.join('|');
    const changed = adopted || cleared || sig !== SH.laySig;       // the layers are drawn again only when the deposits that give them changed: never under a hand that is drawing
    SH.laySig = sig;
    return changed;
  }
  /* In the shared and the choose modes CF_LAYERS holds the layers of the other deposits, and the layers drawn on this page: nothing else. The envelopes of persistLayers and of drawLayers call this:
     a layer of another deposit that the Route Planner took away (the × of its panel, « Tout effacer », its layers read again after another tab wiped them) comes back from the cache,
     and a layer that comes from neither a deposit nor the drawing tool of this page (the layers of the device) goes. Returns true when it had to put things right. */
  function guardLayers(fromPersist) {
    if (!SH.decided || SH.mode === 'local' || SH.guarding) return false;
    if (!fromPersist && RPMM.layers() === SH.arr) return false;       // drawLayers: the array is the one this page set, nothing was swapped behind its back
    SH.guarding = true;
    try {
      const mine = fromPersist ? RPMM.layers().filter(function (l) { return l && l.source && l.source.kind === 'drawn' && SH.others.indexOf(l) < 0; }) : SH.snap;
      const want = bgList().concat(SH.others, mine), have = new Set(RPMM.layers());
      SH.arr = RPMM.layers();
      if (fromPersist) { SH.snap = mine; RPMM.layers().forEach(function (l) { if (l && l.id) SH.vis.set(l.id, !!l.visible); }); }       // the eye of the screen is kept from one list to the next
      if (want.length === RPMM.layers().length && want.every(function (l) { return have.has(l); })) return false;
      RPMM.layers().splice.apply(RPMM.layers(), [0, RPMM.layers().length].concat(want));
      return true;
    } finally { SH.guarding = false; }
  }

  /* -- my drawing: one `calque` deposit per pilot and per occurrence -- */
  function drawnLayers() { return RPMM.layers().filter(function (l) { return l.source && l.source.kind === 'drawn'; }); }
  /* what is deposited: my drawn layers, every one visible (the eye is a setting of the screen, never shared); the fingerprint is made of the same */
  function drawnOut() { return drawnLayers().map(function (l) { return Object.assign({}, l, { visible: true }); }); }
  function drawFp() { return JSON.stringify(drawnOut()); }
  let drChain = Promise.resolve();
  /* one request of my drawing at a time; `done` counts those that are over (a list that started before one of them is over must not touch the drawing) */
  function drExclusive(fn) {
    SH.dr.busy++;
    const run = function () { return Promise.resolve().then(fn).finally(function () { SH.dr.done++; }); };
    const p = drChain.then(run, run);
    drChain = p.then(function () { SH.dr.busy--; }, function () { SH.dr.busy--; });
    return p;
  }
  /* called by the envelope of persistLayers: the drawing goes 3 s after its last change */
  function drawingChanged() {
    const D = SH.dr;
    if (SH.mode !== 'shared' || SH.denied || !SH.present) return;
    const fp = drawFp();
    if (fp === D.fp) { clearTimeout(D.timer); D.timer = 0; D.dirty = false; D.last = fp; return; }
    if (D.timer && fp === D.last) return;       // what is deposited did not change (the eye of a layer, say): the 3 s run on
    D.last = fp;
    clearTimeout(D.timer);
    D.dirty = true;
    D.timer = setTimeout(function () { D.timer = 0; drExclusive(function () { return sendDrawing(false); }); }, DRAW_MS);
  }
  function flushDrawing(keep) {
    const D = SH.dr;
    if (SH.mode !== 'shared' || SH.denied || !SH.present || !D.dirty || SH.off) return;
    clearTimeout(D.timer); D.timer = 0;
    drExclusive(function () { return sendDrawing(keep); });
  }
  async function sendDrawing(keep) {
    const D = SH.dr;
    if (SH.off || SH.denied || !SH.present) return;
    const fp = drawFp();
    if (fp === D.fp) { D.dirty = drawFp() !== D.fp; return; }
    const layers = drawnOut(), has = layers.some(function (l) { return l.items.length > 0; });
    try {
      if (!has) {                          // nothing drawn any more: the deposit goes
        if (D.id) {
          const r = await api('DELETE', '/api/depots/' + enc(D.id), null, keep);
          if (r.status !== 204 && r.status !== 404) { const t = await errText(r); if (t) RPMM.showToast(t, { type: 'err' }); return; }
          SH.cache.delete(D.id);
          D.id = null; D.sha = ''; D.body = ''; D.nom = '';
        }
        D.fp = fp; D.dirty = drawFp() !== D.fp;
        return;
      }
      const body = JSON.stringify({ format: LAYERS_FORMAT, layers: layers }), ka = keep && body.length < 60000;
      let r;
      if (D.id) r = await api('PUT', '/api/depots/' + enc(D.id), body, ka);
      else r = await api('POST', listUrl() + '?kind=calque&nom=' + enc(tr('share.drawing', { name: callsign(SH.me && SH.me.name) })), body, ka);
      if (r.status === 404 && D.id) { D.id = null; D.sha = ''; D.body = ''; D.nom = ''; return sendDrawing(keep); }       // someone took the deposit away: a new one
      if (r.status !== 200 && r.status !== 201) { const t = await errText(r); if (t) RPMM.showToast(t, { type: 'err' }); return; }
      const j = await bodyOf(r, 'json');
      D.id = j.id; D.sha = j.sha256; D.body = body; D.fp = fp;
      if (!D.nom) D.nom = tr('share.drawing', { name: callsign(SH.me && SH.me.name) });
      SH.cache.set(D.id, { sha: D.sha, text: body, red: null, sig: '', layers: [], drawn: true, ro: null });
      D.dirty = drawFp() !== D.fp;
    } catch (e) { fault(e); }
  }
  /* renaming my drawing: the name of the deposit, its content as it is */
  function renameOpen() {
    if (!SH.dr.id) return;
    SH.ren = { value: SH.dr.nom };
    panel();
    const i = $('mm-ren');
    if (i) { i.focus(); i.select(); }
  }
  function renameClose() { SH.ren = null; panel(); }
  async function renameDrawing(raw) {
    const D = SH.dr, name = String(raw).trim(), i = $('mm-ren');
    if (!name || name.length > 120) { if (i) i.setAttribute('aria-invalid', 'true'); return; }
    if (!D.id || name === D.nom) { renameClose(); return; }
    await drExclusive(async function () {
      if (!D.id) return;
      try {
        const r = await api('PUT', '/api/depots/' + enc(D.id) + '?nom=' + enc(name), D.body || JSON.stringify({ format: LAYERS_FORMAT, layers: drawnOut() }));
        if (r.status !== 200) { const t = await errText(r); if (t) RPMM.showToast(t, { type: 'err' }); return; }
        D.nom = name;
        SH.ren = null;
        panel();
      } catch (e) { if (e && e.net) RPMM.showToast(tr('share.later'), { type: 'err' }); else fault(e); }
    });
  }

  /* removing my drawing: the whole deposit goes, for everyone, and every layer I drew leaves this screen with it */
  async function removeDrawing() {
    const D = SH.dr;
    if (!D.id) return;
    await drExclusive(async function () {
      if (!D.id) return;
      const pending = !!D.timer;
      clearTimeout(D.timer); D.timer = 0;       // the send that waited is cancelled
      try {
        const r = await api('DELETE', '/api/depots/' + enc(D.id));
        if (r.status !== 204 && r.status !== 404) {
          const t = await errText(r);
          if (t) RPMM.showToast(t, { type: 'err' });
          if (pending) drawingChanged();       // nothing changed: what waited goes on waiting
          return;
        }
        SH.cache.delete(D.id);
        const ls = RPMM.layers();
        for (let k = ls.length - 1; k >= 0; k--) if (ls[k].source && ls[k].source.kind === 'drawn') ls.splice(k, 1);
        SH.snap = []; SH.ren = null;
        D.id = null; D.sha = ''; D.body = ''; D.nom = '';
        D.fp = drawFp(); D.last = D.fp; D.dirty = false;       // the fingerprint of the empty drawing: nothing goes back
        RPMM.layersChanged();
        panel();
      } catch (e) {
        if (pending) drawingChanged();
        if (e && e.net) RPMM.showToast(tr('share.later'), { type: 'err' }); else fault(e);
      }
    });
  }

  /* -- importing is depositing -- */
  async function shareFiles(files, replaceId) {
    if (ST.busy || !files.length || !SH.present) return;
    ST.busy = true;
    document.documentElement.setAttribute('data-mm-busy', '1');
    const msgs = [];
    try {
      if (SH.off) msgs.push(tr('share.later'));
      else for (let i = 0; i < files.length; i++) {
        let r;
        try { r = await shareOne(files[i], replaceId); } catch (e) { r = { err: 'err.read', args: { file: files[i].name } }; }
        if (r.err) msgs.push(tr(r.err, r.args)); else if (r.text) msgs.push(r.text);
        if (SH.off) break;
      }
      if (msgs.length) RPMM.showToast(msgs.join(' '), { type: 'err' });
    } finally {
      ST.busy = false;
      document.documentElement.removeAttribute('data-mm-busy');
    }
  }
  /* a file -> the local checks of today (nothing is sent on a refusal), then one request: { ok } | { err, args } | { text } (what to tell) */
  async function shareOne(file, replaceId) {
    let bytes;
    try { bytes = new Uint8Array(await file.arrayBuffer()); } catch (e) { return { err: 'err.read', args: { file: file.name } }; }
    const c = await classify(file, bytes);
    if (c.err) return { err: c.err, args: { file: file.name } };
    let kind, body, old = null;
    if (c.cf) {
      if (replaceId) return { err: 'err.replaceKind' };
      let r;
      try { r = await RPMM.cfRead(bytes, file.name); } catch (e) { return { err: e && e.message === 'nods' ? 'err.cfBrowser' : 'err.cf' }; }
      if (!r || !Array.isArray(r.layers) || !r.layers.length) return { err: 'err.cf' };
      if (r.layers.every(function (l) { return SH.rawIds.has(l.id); })) return { err: 'err.dupLayer' };
      kind = 'calque'; body = JSON.stringify({ format: LAYERS_FORMAT, layers: r.layers });
    } else {
      let d;
      try { d = JSON.parse(c.text); } catch (e) { return { err: 'err.format', args: { file: file.name } }; }
      const red = reducePackage(d, file.name);
      if (red.err) return red;
      const sig = hash53(JSON.stringify([red.theatre, red.missionDate, red.flights]));
      if (replaceId) {
        old = ST.pk.find(function (x) { return x.id === replaceId; }) || null;
        if (!old || !old.dep) return { err: 'err.read', args: { file: file.name } };
      }
      if (ST.pk.some(function (x) { return x.sig === sig; })) return { err: 'err.dup' };
      kind = 'paquet'; body = c.text;
    }
    let r;
    try {
      r = old ? await api('PUT', '/api/depots/' + enc(old.dep.id) + '?nom=' + enc(file.name), body)
        : await api('POST', listUrl() + '?kind=' + kind + '&nom=' + enc(file.name), body);
    } catch (e) { return { text: tr('share.later') }; }
    if (r.ok) return { ok: true };
    const t = await errText(r);
    return t ? { text: t } : { ok: true };
  }
  async function shareRemove(dep) {
    let r;
    try { r = await api('DELETE', '/api/depots/' + enc(dep.id)); } catch (e) { RPMM.showToast(tr('share.later'), { type: 'err' }); return; }
    if (r.status === 204 || r.status === 404) return;       // the screen follows the next list
    const t = await errText(r);
    if (t) RPMM.showToast(t, { type: 'err' });
  }

  /* -- the modes -- */
  function chooseMission(ev, occ) { location.assign(SHARE_PATH + '?event=' + enc(ev) + '&occ=' + enc(occ)); }
  async function startChoose() {
    document.documentElement.setAttribute('data-mm-sync', '1');
    try {
      const r = await api('GET', '/api/missions/miennes');
      if (r.status === 200) {
        const j = await r.json();
        SH.missions = isObj(j) && Array.isArray(j.missions) ? j.missions.filter(isObj) : [];
      }
    } catch (e) { SH.missions = []; }
    SH.init = true;
    panel();
    document.documentElement.removeAttribute('data-mm-sync');
  }
  function startShared() {
    SH.dr.fp = drawFp();
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden') flushDrawing(true); });
    pillRender();
    syncList();
  }

  /* -- what the panel writes in these modes -- */
  function missionHead() {
    const m = SH.mission;
    if (!m) return tr('share.title');
    const d = parseIso(m.debut);
    return [typeof m.titre === 'string' && m.titre ? m.titre : tr('share.title'), dateTxt(d), timeTxt(d)].filter(Boolean).join(' · ');
  }
  function bandHtml() {
    return '<div class="mm-mission"><b>' + mmEsc(missionHead()) + '</b>' + mmEsc(tr('share.band', { p: ST.pk.length, c: RPMM.layers().filter(function (l) { return l !== BG.layer; }).length })) + '<br>' + mmEsc(tr('share.all')) +
      '<span class="mm-mission-bt mm-mg"><button type="button" data-mm="choose">' + mmEsc(tr('share.choose')) + '</button></span></div>';
  }
  function deniedHtml() {
    return '<div class="mm-mission err"><b>' + mmEsc(SH.denied) + '</b><span class="mm-mission-bt"><button type="button" data-mm="choose">' + mmEsc(tr('share.choose')) +
      '</button><button type="button" data-mm="local">' + mmEsc(tr('share.local')) + '</button></span></div>';
  }
  function chooseHtml() {
    let h = '<div class="mm-mission mm-choix"><b>' + mmEsc(tr('share.mine.h')) + '</b></div>';
    SH.missions.forEach(function (m, i) {
      const d = parseIso(m.debut), when = [dateTxt(d), timeTxt(d)].filter(Boolean).join(' · ');
      h += '<button type="button" class="mm-msn" data-mm="msn" data-ev="' + mmEsc(m.event_id) + '" data-occ="' + mmEsc(m.occ_date) + '">' +
        '<span class="mm-msn-t">' + mmEsc(m.titre) + (i === 0 ? '<span class="mm-next">' + mmEsc(tr('share.next')) + '</span>' : '') + '</span>' +
        '<span class="mm-msn-d">' + mmEsc([when, typeof m.map_name === 'string' ? m.map_name : ''].filter(Boolean).join(' · ')) + '</span>' +
        '<span class="mm-msn-c">' + mmEsc(tr('share.counts', { p: m.paquets || 0, c: m.calques || 0 })) + '</span></button>';
    });
    if (SH.init && !SH.missions.length) h += '<p class="mm-note mm-none">' + mmEsc(tr('share.none')) + '</p>';
    return h + '<button type="button" class="mm-imp mm-loc" data-mm="local">' + mmEsc(tr('share.local')) + '</button>';
  }

  /* ---------- everything again, for a change of state or of language ---------- */
  function applyBrand() {
    const set = function (sel, k) { const e = document.querySelector(sel); if (e) { e.removeAttribute('data-i18n'); e.textContent = tr(k); } };
    set('.tb-brand-main', 'brand.main'); set('.tb-brand-short', 'brand.short'); set('.tb-brand-sub', 'brand.sub');
    const open = $('btn-open');
    if (open) { open.removeAttribute('data-i18n-title'); open.removeAttribute('data-i18n-aria-label'); open.title = tr('open.tip'); open.setAttribute('aria-label', tr('open.tip')); }
    const vb = $('mm-vol');
    vb.querySelector('.tb-btn-label').textContent = tr('vol');
    vb.title = tr('vol.tip'); vb.setAttribute('aria-label', tr('vol.tip'));
    const tag = $('mm-envol');
    tag.querySelector('.mm-envol-on span').textContent = tr('vol.on');
    tag.querySelector('.mm-envol-x span').textContent = tr('vol.leave');
    tag.title = tr('vol.leave.tip'); tag.setAttribute('aria-label', tr('vol.leave.tip'));
  }
  function renderAll() { panel(); renderVol(null); }
  function onLang() {
    applyBrand(); wakeText(); renderAll(); pillRender(); threatTags();
  }

  /* ---------- the wiring ---------- */
  function onClick(e) {
    const t = e.target.closest ? e.target.closest('[data-mm]') : null;
    if (!t) return;
    const act = t.dataset.mm, key = t.dataset.key, id = t.dataset.id;
    if (act === 'fold') { LG.folded = !LG.folded; LG.manage = false; if (!NARROW.matches) lsSet(KEYS.legend, LG.folded); legendRender(); return; }
    if (act === 'ger') { LG.manage = !LG.manage; legendRender(); return; }
    if (act === 'import') { picker(null); return; }
    if (act === 'replace') { picker(id); return; }
    if (act === 'choose') { location.assign(SHARE_PATH); return; }
    if (act === 'local') { location.assign(SHARE_PATH + '?local=1'); return; }
    if (act === 'msn') { chooseMission(t.dataset.ev, t.dataset.occ); return; }
    if (act === 'rename') { renameOpen(); return; }
    if (act === 'ren-ok') { renameDrawing($('mm-ren') ? $('mm-ren').value : ''); return; }
    if (act === 'ren-no') { renameClose(); return; }
    if (act === 'remove' || act === 'lyrm' || act === 'drrm') {
      const aid = (act === 'remove' ? 'pk:' : act === 'drrm' ? 'dr:' : 'ly:') + id;
      if (!armed(aid)) {
        ST.arm = { id: aid, until: Date.now() + ARM_MS };
        clearTimeout(ST.armTimer);
        ST.armTimer = setTimeout(function () { ST.arm = null; panel(); }, ARM_MS);
        panel();
        return;
      }
      clearTimeout(ST.armTimer); ST.arm = null;
      if (act === 'drrm') { panel(); removeDrawing(); return; }
      if (SH.mode === 'shared') {       // removing is removing the deposit: the screen follows the next list
        const dep = act === 'remove' ? (ST.pk.find(function (x) { return x.id === id; }) || {}).dep : SH.layerDep.get(id);
        if (dep) shareRemove(dep);
        panel();
        return;
      }
      if (act === 'remove') { removePackage(id); persist(); renderAll(); if (!ST.vol) fitAll(); }
      else {
        const k = RPMM.layers().findIndex(function (l) { return l.id === id; });
        if (k >= 0) { RPMM.layers().splice(k, 1); RPMM.layersChanged(); }
        panel();
      }
      return;
    }
    if (act === 'star') {
      ST.mine = ST.mine === key ? null : key;
      if (ST.mine) { ST.hidden.delete(key); ST.next = 1; }
      ST.sel = null;
      persist(); panel(); renderVol(null); return;
    }
    if (act === 'eye') { if (ST.hidden.has(key)) ST.hidden.delete(key); else ST.hidden.add(key); persist(); panel(); draw(); return; }
    if (act === 'pts') { if (ST.open.has(key)) ST.open.delete(key); else ST.open.add(key); panel(); return; }
    if (act === 'lyeye') {
      const l = RPMM.layers().find(function (x) { return x.id === id; });
      if (l) { l.visible = !l.visible; window.persistLayers(); window.drawLayers(); panel(); }
      return;
    }
    if (act === 'bgre') { bgLoad(true); return; }
    if (act === 'vol') { setVol(!ST.vol, true); return; }
    if (act === 'th') { goTheatre(id); return; }
    if (act === 'day') { setDay(!ST.day); return; }
    if (act === 'charts') { const af = ST.chartAt ? airfieldAt(ST.chartAt) : null; if (af) af.el.click(); return; }
    /* the flight board and the two buttons of the map */
    ST.from = t.closest('#mm-band') ? t : null;
    const f = ST.mine ? flightOf(ST.mine) : null;
    if (act === 'fg') { ST.cfg = !ST.cfg; if (!ST.cfg) ST.see = true; renderVol('cfg'); return; }
    if (act === 'chg') { ST.picking = true; ST.sel = null; ST.cfg = false; renderVol(null); return; }
    if (act === 'pick') {
      if (ST.mine !== key) { ST.mine = key; ST.hidden.delete(key); ST.next = 1; }
      ST.picking = false; ST.sel = null;
      ST.cfg = false; ST.see = true;
      persist(); panel(); renderVol('fit'); return;
    }
    if (act === 'fo') {
      /* "Fold" on the list of flights gives up the change: the board of my flight, folded */
      ST.bopen = !ST.picking && !ST.bopen; ST.picking = false; ST.see = true; renderVol('leg'); return;
    }
    if (act === 'pt') { ST.sel = { key: key, i: Number(t.dataset.i) }; ST.cfg = false; renderVol('step'); return; }
    if (act === 'nx') { ST.sel = null; ST.cfg = false; ST.see = true; renderVol(f ? 'step' : 'seen'); return; }       // without a flight the board goes, the map stays where it is
    if (act === 'aim' && f) { ST.sel = null; ST.picking = false; ST.see = true; renderVol('fit'); return; }
    if (act === 'pass' && f) { ST.sel = null; if (ST.next < f.ll.length - 1) ST.next++; ST.see = true; renderVol('step'); return; }
    if (act === 'prev' && f) { ST.sel = null; if (ST.next > 1) ST.next--; ST.see = true; renderVol('step'); return; }
  }

  function chrome() {
    const sp = document.querySelector('.toolbar .tb-spacer');
    const btn = document.createElement('button');
    btn.type = 'button'; btn.className = 'tb-btn mm-vol-btn'; btn.id = 'mm-vol'; btn.dataset.mm = 'vol'; btn.setAttribute('aria-pressed', 'false');
    btn.innerHTML = '<b>✈</b><span class="tb-btn-label"></span>';
    /* in a span: the bar of the Route Planner moves the buttons that follow its file group into its ⋯ menu, never a span */
    const wrap = document.createElement('span');
    wrap.className = 'mm-volw'; wrap.appendChild(btn);
    sp.parentNode.insertBefore(wrap, sp);
    /* the pictogram of the Squadron Ready Room family, right before the title of the bar (same parent as .tb-brand) */
    const tbBrand = document.querySelector('.toolbar .tb-brand');
    if (tbBrand) {
      const picto = document.createElement('img');
      picto.className = 'mm-picto'; picto.src = window.MM_BRAND.picto; picto.alt = ''; picto.width = 24; picto.height = 24;
      tbBrand.parentNode.insertBefore(picto, tbBrand);
    }
    /* the list of themes is read from these options each time it opens, at every width: what is taken out here is offered nowhere */
    Array.from($('theme').options).forEach(function (o) { if (THEMES.indexOf(o.value) < 0) o.remove(); });
    const panelEl = $('panel'), pn = document.createElement('div');
    pn.id = 'mm-panel';
    pn.innerHTML = '<div id="mm-body"></div>' +
      '<p class="mm-signature mm-mg" id="mm-signature"><img src="' + window.MM_BRAND.picto + '" alt="" width="18" height="18">Squadron Ready Room family</p>' +
      '<p class="mm-foot mm-mg" id="mm-foot">Mission Map <span id="mm-version"></span> · Route Planner <span id="mm-rp"></span></p>' +
      '<p class="mm-attr mm-mg" id="mm-attr">Based on Mission Map by MirabelleBenou — <a href="https://github.com/MirabelleBenou/dcs-mission-map" target="_blank" rel="noopener">https://github.com/MirabelleBenou/dcs-mission-map</a></p>';
    panelEl.insertBefore(pn, panelEl.firstChild);
    const head = document.createElement('div');
    head.className = 'mm-lg-h';
    head.innerHTML = '<b></b><button type="button" class="mm-lg-ger" data-mm="ger"></button><button type="button" class="mm-lg-fold" data-mm="fold" aria-controls="mm-panel"></button>';
    panelEl.insertBefore(head, pn);
    panelEl.setAttribute('role', 'region');
    $('mm-version').textContent = window.MM_BUILD.version;
    $('mm-rp').textContent = RPMM.version;
    window.MM_BUILD_MARK($('mm-version'));
    /* flight mode has no bar: the tag that says it is on, and leaves it, then the state of the sharing; both right after the bar, where the keyboard looks for them */
    const tag = document.createElement('button');
    tag.type = 'button'; tag.id = 'mm-envol'; tag.className = 'mm-envol'; tag.dataset.mm = 'vol';
    tag.innerHTML = '<span class="mm-envol-on"><b aria-hidden="true">✈</b><span></span></span><span class="mm-envol-x"><b aria-hidden="true">✕</b><span></span></span>';
    const state = document.createElement('div');
    state.id = 'mm-shst'; state.className = 'mm-shst'; state.hidden = true; state.setAttribute('role', 'status');
    state.innerHTML = '<i aria-hidden="true"></i><span></span>';
    document.querySelector('.toolbar').after(tag, state);
    const add = function (tagName, id, cls) { const e = document.createElement(tagName); e.id = id; e.className = cls; document.body.appendChild(e); return e; };
    const bd = add('div', 'mm-band', 'mm-band');
    /* a frame later: resizing the map from inside the callback would leave other observers of the Route Planner undelivered (a browser error) */
    if (window.ResizeObserver) new ResizeObserver(function () { requestAnimationFrame(bandSize); }).observe(bd, { box: 'border-box' });
    bd.setAttribute('role', 'region');
    [['mm-dayb', 'day'], ['mm-aim', 'aim']].forEach(function (b) { const e = add('button', b[0], 'mm-fab'); e.type = 'button'; e.dataset.mm = b[1]; });
    $('mm-aim').innerHTML = ICON.aim;
    window.addEventListener('resize', reshape);
    /* a text field that loses the focus lets the shape be read again: at the resize that follows (the keyboard closing), or half a second later; never at once */
    document.addEventListener('focusout', function (e) { if (typing(e.target)) { clearTimeout(ST.blurTimer); ST.blurTimer = setTimeout(reshape, 500); } });
    add('div', 'mm-wake', 'mm-wake').setAttribute('role', 'status');
    /* what stands at the top changes size on its own (a tag that shows or hides, the screen turned): the places are measured again, a frame later */
    if (window.ResizeObserver) {
      const ro = new ResizeObserver(function () { requestAnimationFrame(headFit); });
      [RPMM.map().getContainer(), $('tapmode'), state, $('fallback'), $('mm-wake')].forEach(function (e) { if (e) ro.observe(e); });
    }
    const inp = document.createElement('input');
    inp.type = 'file'; inp.id = 'mm-file'; inp.hidden = true; inp.accept = '.json,.zip,.cf'; inp.multiple = true;
    document.body.appendChild(inp);
    inp.addEventListener('change', function () {
      const files = Array.from(inp.files || []), rid = ST.pick;
      ST.pick = null; inp.value = '';
      openFiles(files, rid);
    });
    /* the button opens a file picker, not a menu */
    const ob = $('btn-open');
    if (ob) { ob.removeAttribute('aria-haspopup'); const ch = ob.querySelector('.dsp-chev'); if (ch) ch.style.display = 'none'; }
    /* Open (the Route Planner's button, kept in place and with its label) opens the file picker of Mission Map: its own menu never opens */
    document.addEventListener('click', function (e) {
      const b = e.target.closest ? e.target.closest('#btn-open') : null;
      if (!b) return;
      e.preventDefault(); e.stopImmediatePropagation();
      picker(null);
    }, true);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' && e.target && e.target.id === 'btn-open') { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
    document.addEventListener('click', onClick);
    /* the name of my drawing, edited in place: Enter confirms, Escape leaves it as it was */
    document.addEventListener('keydown', function (e) {
      if (!e.target || e.target.id !== 'mm-ren') return;
      if (e.key === 'Enter') { e.preventDefault(); renameDrawing(e.target.value); }
      else if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); renameClose(); }
    }, true);       // in capture: the Escape of the field is the field's, whoever else listens
    document.addEventListener('input', function (e) { if (SH.ren && e.target && e.target.id === 'mm-ren') SH.ren.value = e.target.value; });
    document.addEventListener('change', function (e) {
      const t = e.target, k = t && t.dataset ? t.dataset.fl : null;
      if (!k) return;
      if (t.checked) ST.hide.delete(k); else ST.hide.add(k);
      lsSet(KEYS.fiche, FLINES.filter(function (x) { return ST.hide.has(x); }));
      ST.from = t;
      renderVol('cfg');
    });
    document.addEventListener('fullscreenchange', onFs);
    document.addEventListener('webkitfullscreenchange', onFs);
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'visible' && ST.vol && !ST.wake) wakeRequest();
    });
    const rd = document.querySelector('#tapmode .tb-btn[data-tap="read"]');
    if (rd) rd.click();
  }

  /* in the shared mode, the device settings the session does not know (the flights of the local packages) are kept, to be written back as they were */
  function keepUnclaimed() {
    const h = lsGet(KEYS.hidden), m = lsGet(KEYS.mine), known = new Set(allFlights().map(function (f) { return f.key; }));
    if (h && Array.isArray(h.keys)) h.keys.forEach(function (k) { if (typeof k === 'string' && !known.has(k)) SH.kept.hidden.push(k); });
    if (isObj(m)) Object.keys(m).forEach(function (th) { if (typeof m[th] === 'string' && !known.has(m[th])) SH.kept.mines[th] = m[th]; });
  }
  function restore() {
    const o = SH.mode === 'local' ? lsGet(KEYS.pk) : null;       // the packages of the device are the local mode's: a shared mission shows its own
    if (o && o.format === 'mm-packages-v1' && Array.isArray(o.packages)) {
      o.packages.forEach(function (raw) {
        const p = cleanStored(raw);
        if (!p || ST.pk.length >= MAX_ITEMS || ST.pk.some(function (x) { return x.id === p.id; })) return;
        try { decorate(p); } catch (e) { return; }
        ST.pk.push(p);
      });
    }
    if (SH.mode !== 'local') keepUnclaimed();
    ST.th = curTh();
    const known = new Set(allFlights().map(function (f) { return f.key; }));
    const h = lsGet(KEYS.hidden);
    if (h && h.format === 'mm-hidden-v1' && Array.isArray(h.keys)) h.keys.forEach(function (k) { if (known.has(k)) ST.hidden.add(k); });
    let m = lsGet(KEYS.mine);
    const m1 = lsGet(KEYS.mine1);
    if (!isObj(m) && m1) {                 // the star of the first version, one flight: put under the theatre of its package
      const f = isObj(m1) && typeof m1.key === 'string' ? flightOf(m1.key) : null;
      m = {};
      if (f && !f.noRoute) m[f.pkg.theatre] = m1.key;
      lsSet(KEYS.mine, m);
      try { localStorage.removeItem(KEYS.mine1); } catch (e) { /* kept */ }
    }
    if (isObj(m)) Object.keys(m).forEach(function (th) { const f = typeof m[th] === 'string' ? flightOf(m[th]) : null; if (f && !f.noRoute && f.pkg.theatre === th) ST.mines[th] = m[th]; });
    const hf = lsGet(KEYS.fiche);
    if (Array.isArray(hf)) hf.forEach(function (k) { if (FLINES.indexOf(k) >= 0) ST.hide.add(k); });
    let dv = null;
    try { dv = localStorage.getItem(KEYS.day); } catch (e) { /* no storage */ }
    ST.day = dv === '1' || dv === '"1"';
    const v = lsGet(KEYS.vol);
    if (v && v.format === 'mm-vol-v1' && (v.key || null) === (ST.mine || null)) {
      const f = ST.mine ? flightOf(ST.mine) : null;
      if (f && isNum(v.i)) ST.next = Math.max(1, Math.min(f.ll.length - 1, Math.floor(v.i)));
      return v.on === true;
    }
    return false;
  }

  function start() {
    chrome();
    legendReset();
    if (NARROW.addEventListener) NARROW.addEventListener('change', legendReset);
    if (window.ResizeObserver) {
      const ro = new ResizeObserver(legendRoom), box = RPMM.map().getContainer();
      [box, box.querySelector('.leaflet-bottom.leaflet-right'), $('dr-ui')].forEach(function (e) { if (e) ro.observe(e); });
    }
    nightGrid();
    threats();
    const tsel = $('theatre');
    tsel.addEventListener('change', onTheatre);
    window.addEventListener('storage', onTheatre);
    const fb = document.querySelector('.rp-full-btn');
    if (fb) fb.addEventListener('click', function () {
      if (ST.syn) return;
      /* in flight mode the button only asks for the full screen, whatever the map was: it stays full once the click of the Route Planner is over */
      if (ST.vol) { fsAsk(); setTimeout(function () { if (ST.vol) mapFullTo(true); }, 0); return; }
      if (mapFull()) fsAsk(); else fsLeave();
    });
    window.addEventListener('focus', onTheatre);
    coBubble();
    RPMM.map().on('zoomend moveend resize', onView);
    if (document.fonts) document.fonts.addEventListener('loadingdone', layoutDepartures);       // the labels change size when their font arrives
    /* the mode is decided once, here, before restore(): a page that is not served by the Ready Room at its address, or asked to stay local, is local at once (no request at all);
       otherwise /api/me decides, and the panel shows neither package nor layer until it has */
    const cand = shareCandidate();
    if (!cand) { boot('local'); if (atShare()) bgStart(); return; }
    installWrappers();       // until the mode is decided they are the Route Planner's own functions
    applyBrand();
    fetchMe().then(function (me) {
      if (!me) { boot('local'); return; }
      setMe(me);
      SH.event = cand.event; SH.occ = cand.occ;
      boot(cand.event ? 'shared' : 'choose');
    });
  }
  function installWrappers() {
    if (SH.wrapped) return;
    SH.wrapped = true;
    /* a change of language by the Route Planner redraws what Mission Map writes */
    const rpSetLang = RPMM.setLang;
    window.setLang = function () {
      const r = rpSetLang.apply(this, arguments);
      try { onLang(); } catch (e) { /* the page keeps working */ }
      return r;
    };
    /* the Route Planner draws on its layers (the drawing tool): the list of layers follows. Outside the local mode its file (the layers of the device) is never written;
       in the shared mode the envelope also sees the drawing change, to deposit it */
    const rpPersist = RPMM.persistLayers, rpDraw = RPMM.drawLayers;
    window.persistLayers = function () {
      if (!SH.decided || SH.mode === 'local') { const r = rpPersist.apply(this, arguments); scheduleRender(); return r; }       // until the mode is known, the Route Planner's own function
      const fixed = guardLayers(true);
      if (fixed) rpDraw.call(this);
      scheduleRender(); drawingChanged();
      return true;
    };
    window.drawLayers = function () {
      if (SH.decided && SH.mode !== 'local' && guardLayers(false)) { RPMM.layersChanged(); return undefined; }       // the layers were swapped behind this page's back: put right, drawn by layersChanged
      const r = rpDraw.apply(this, arguments); scheduleRender(); return r;
    };
  }
  function boot(mode) {
    SH.mode = mode; SH.decided = true;
    if (mode === 'choose') legendReset();
    if (mode === 'local') {
      const wantVol = restore();
      ST.ready = true;
      document.body.classList.toggle('mm-jour', ST.day);
      applyBrand();
      wakeText();
      panel();
      draw();
      band();
      fitAll();
      installWrappers();
      if (wantVol) setVol(true);
      return;
    }
    /* choose or shared: nothing of the device's files is shown nor written; the layers of the device leave the page's list (in place), and only what the mission gives comes in */
    installWrappers();
    ST.th = curTh();
    RPMM.layers().splice(0, RPMM.layers().length); SH.arr = RPMM.layers();
    RPMM.layersChanged();
    applyBrand();
    wakeText();
    panel();
    draw();
    band();
    if (mode === 'choose') startChoose(); else startShared();
  }

  if (window.RPMM && window.RPMM.ready) {
    window.RPMM.ready.then(function () {
      if (!(window.RPMM.contract >= 2)) {
        const msg = 'Mission Map: unsupported Route Planner contract (' + window.RPMM.contract + ').';
        if (typeof RPMM.showToast === 'function') RPMM.showToast(msg, { type: 'err' }); else console.error(msg);       // a contract 1 has no showToast in RPMM
        return;
      }
      start();
    });
  }
})();
