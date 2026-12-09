/* Mission Map: the mission map, read-only, on local files.
   It runs after the script of the Route Planner (the "Mission Map" profile of DCS Mission Plan), in the same page. It calls only window.RPMM and the closed list
   of names fixed by build_mission_map.py (dcsToLl, rtmCompute, dissTheatreOk, dissRot, impZipText, zipFindEntry, cfRead, cfMerge, persistLayers, layersChanged, drawLayers,
   showToast, setLang, CF_LAYERS, THEATRES, CURRENT_LANG, map, L). Everything else here is its own. */
(function () {
  'use strict';

  const COLORS = ['#b3261e', '#1f5fa8', '#2e7d32', '#7b3fa0', '#c77700'];
  const MAX_ITEMS = 30;                 // packages and opened layers together
  const ARM_MS = 3000;                  // the second touch of Remove must come within this
  const KEYS = { pk: 'mm_packages_v1', mine: 'mm_mine_v2', mine1: 'mm_mine_v1', hidden: 'mm_hidden_v1', vol: 'mm_vol_v1', col: 'mm_colors_v1', day: 'mm_day_v1', fiche: 'mm_fiche_v1' };
  const FLINES = ['mgrs', 'geo', 'leg', 'diss', 'alt'];        // the lines of the point card, as the data-f of fiche()
  const FORMATS = ['dcs-flight-package-v2', 'dcs-flight-package-v1'];

  /* ---------- texts (French and English, by CURRENT_LANG) ---------- */
  const TX = {
    fr: {
      'brand.main': 'MISSION MAP', 'brand.short': 'M·M', 'brand.sub': '░ CARTE DE LA MISSION',
      'open.tip': 'Ouvrir des paquets de vol ou des calques',
      'vol': 'Vol', 'vol.tip': 'Mode vol',
      'local': 'Fichiers ouverts sur cet appareil : rien n\'est partagé.',
      'sec.pk': '01 ░ Paquets', 'sec.ly': '02 ░ Calques', 'n.fl.1': '{n} vol', 'n.fl.n': '{n} vols',
      'act.replace': 'Remplacer', 'act.remove': 'Retirer', 'act.confirm': 'Confirmer',
      'fl.mine': 'Mon vol', 'fl.eye': 'Montrer ou masquer', 'fl.pts': 'Les points', 'fl.noroute': 'sans route',
      'th.n': 'N°', 'th.pt': 'Point', 'th.alt': 'Alt.', 'th.t': 'T+',
      'm': 'm', 'm.agl': 'm sol',
      'src.drawn': 'dessiné',
      'import': '+ Ouvrir un paquet ou un calque',
      'readonly': 'Lecture seule : les routes des paquets ne se modifient pas. Le dessin et la règle restent ceux du Route Planner.',
      'vol.none': 'Aucun vol choisi — ★ dans la liste', 'charts': 'Charts — {name}',
      'band.prev': 'Passé ✓', 'band.next': 'Prochain · {name}', 'band.after': 'Ensuite', 'band.back': 'Point précédent', 'band.pass': 'Point passé',
      'wake.on': 'ÉCRAN GARDÉ ALLUMÉ', 'wake.off': 'ÉCRAN : VEILLE DU SYSTÈME',
      'f.close': 'Fermer', 'f.geo': 'Géographiques', 'f.leg': 'Branche {a} à {b}', 'f.hdg.t': 'cap vrai', 'f.hdg.m': 'cap mag.',
      'f.diss': 'DISS-15 · depuis {name}', 'f.north.m': ' · nord mag.', 'f.north.g': ' · nord grille', 'f.alt': 'Alt.', 'f.t': 'T+', 'f.var': 'Décl.', 'f.type': 'Type',
      'th.moved': 'Carte passée sur {theatre}.', 'th.other': 'Autres théâtres :',
      'day': 'Mode jour', 'night': 'Mode nuit', 'f.cfg': 'Lignes de la fiche', 'f.lines': ['MGRS', 'Géographiques', 'Branche', 'DISS-15', 'Alt., T+ et décl.'],
      'err.read': 'Fichier illisible : {file}.',
      'err.format': '{file} : ce n\'est pas un paquet de vol.',
      'err.theatre': '{file} : théâtre inconnu ou sans projection DCS ({theatre}).',
      'err.noflight': '{file} : aucun vol avec une route lisible.',
      'err.dup': 'Ce paquet est déjà ouvert.', 'err.dupLayer': 'Ce calque est déjà ouvert.',
      'err.max': 'Trente paquets et calques au plus : retirez-en un d\'abord.',
      'err.replaceKind': 'Remplacer attend un paquet de vol.',
      'err.cf': '⚠ Fichier CombatFlite non reconnu.', 'err.cfBrowser': '⚠ Ce navigateur ne sait pas lire les fichiers CombatFlite.',
      'err.store': 'Stockage plein ou absent : ce que vous ouvrez ne sera pas gardé après un rechargement.'
    },
    en: {
      'brand.main': 'MISSION MAP', 'brand.short': 'M·M', 'brand.sub': '░ THE MISSION MAP',
      'open.tip': 'Open flight packages or layers',
      'vol': 'Flight', 'vol.tip': 'Flight mode',
      'local': 'Files opened on this device: nothing is shared.',
      'sec.pk': '01 ░ Packages', 'sec.ly': '02 ░ Layers', 'n.fl.1': '{n} flight', 'n.fl.n': '{n} flights',
      'act.replace': 'Replace', 'act.remove': 'Remove', 'act.confirm': 'Confirm',
      'fl.mine': 'My flight', 'fl.eye': 'Show or hide', 'fl.pts': 'The points', 'fl.noroute': 'no route',
      'th.n': 'No.', 'th.pt': 'Point', 'th.alt': 'Alt.', 'th.t': 'T+',
      'm': 'm', 'm.agl': 'm AGL',
      'src.drawn': 'drawn',
      'import': '+ Open a package or a layer',
      'readonly': 'Read-only: the routes of the packages cannot be edited. Drawing and the ruler stay those of the Route Planner.',
      'vol.none': 'No flight chosen — ★ in the list', 'charts': 'Charts — {name}',
      'band.prev': 'Passed ✓', 'band.next': 'Next · {name}', 'band.after': 'Then', 'band.back': 'Previous point', 'band.pass': 'Point passed',
      'wake.on': 'SCREEN KEPT ON', 'wake.off': 'SCREEN: SYSTEM SLEEP',
      'f.close': 'Close', 'f.geo': 'Lat / long', 'f.leg': 'Leg {a} to {b}', 'f.hdg.t': 'true hdg', 'f.hdg.m': 'mag. hdg',
      'f.diss': 'DISS-15 · from {name}', 'f.north.m': ' · mag. north', 'f.north.g': ' · grid north', 'f.alt': 'Alt.', 'f.t': 'T+', 'f.var': 'Var.', 'f.type': 'Type',
      'th.moved': 'Map moved to {theatre}.', 'th.other': 'Other theatres:',
      'day': 'Day mode', 'night': 'Night mode', 'f.cfg': 'Card lines', 'f.lines': ['MGRS', 'Latitude/longitude', 'Leg', 'DISS-15', 'Alt., T+ and var.'],
      'err.read': 'Unreadable file: {file}.',
      'err.format': '{file}: not a flight package.',
      'err.theatre': '{file}: unknown theatre, or no DCS projection ({theatre}).',
      'err.noflight': '{file}: no flight with a readable route.',
      'err.dup': 'This package is already open.', 'err.dupLayer': 'This layer is already open.',
      'err.max': 'At most thirty packages and layers: remove one first.',
      'err.replaceKind': 'Replace expects a flight package.',
      'err.cf': '⚠ Unrecognised CombatFlite file.', 'err.cfBrowser': '⚠ This browser cannot read CombatFlite files.',
      'err.store': 'Storage full or missing: what you open will not be kept after a reload.'
    }
  };
  function tr(k, a) {
    const d = TX[CURRENT_LANG] || TX.fr;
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
  function theatreKnown(id) { return typeof id === 'string' && THEATRES.some(function (x) { return x.id === id; }); }
  function curTh() { return RPMM.state().theatre; }
  /* the label of a theatre as the list of the Route Planner writes it, then its identifier when that says something more */
  function thName(id) {
    const o = Array.from($('theatre').options).find(function (x) { return x.value === id; }), lbl = o ? o.textContent.trim() : '';
    return lbl && lbl !== id ? lbl + ' (' + id + ')' : id;
  }
  function mqPhone() { return window.matchMedia('(max-width: 599.98px)').matches; }

  /* ---------- the state ---------- */
  const ST = {
    pk: [],                // the open packages (the reduced form, and .fl: the flights ready to draw)
    mines: {},             // theatre -> the key of my flight there (the star: one per theatre); ST.mine is the one of the theatre shown
    get mine() { return this.mines[curTh()] || null; },
    set mine(k) { if (k) this.mines[curTh()] = k; else delete this.mines[curTh()]; },
    hidden: new Set(),     // the keys of the hidden flights
    colors: {},            // flight key -> colour
    colorN: 0,             // how many colours were given since the last empty map
    open: new Set(),       // the flights whose points are listed
    th: null,              // the theatre of the map as last seen (the Route Planner's: RPMM.state().theatre)
    want: null,            // the theatre named by the last file accepted in the opening in progress
    vol: false, next: 1, sel: null, fiche: true, cfg: false, day: false, fs: false,
    pre: false,            // the full map of the Route Planner as it was when flight mode opened
    syn: false,            // a click Mission Map sends itself to the full-map button
    chartAt: null,         // the point of the card that the charts button was made for
    hide: new Set(),       // the lines of the point card that are hidden (FLINES)
    arm: null,             // { id, until }: a Remove waiting for its second touch
    lyr: [],               // the Leaflet groups drawn for the flights
    leg: null,             // the highlighted leg and the ring on the next point
    wake: null, wakeOn: false, wakeBusy: false,
    lsig: '', storeWarned: false, storePending: false, busy: false, pick: null, armTimer: 0, rt: 0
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
    showToast(tr('err.store'), { type: 'err' });
  }
  function persist() {
    lsSet(KEYS.pk, { format: 'mm-packages-v1', packages: ST.pk.map(function (p) {
      return { id: p.id, file: p.file, openedAt: p.openedAt, theatre: p.theatre, missionDate: p.missionDate, flights: p.flights };
    }) });
    lsSet(KEYS.mine, ST.mines);
    lsSet(KEYS.hidden, { format: 'mm-hidden-v1', keys: Array.from(ST.hidden) });
    lsSet(KEYS.col, { format: 'mm-colors-v1', n: ST.colorN, colors: ST.colors });
    persistVol();
  }
  function persistVol() { lsSet(KEYS.vol, { format: 'mm-vol-v1', on: ST.vol, key: ST.mine, i: ST.next }); }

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
    try { const c = dcsToLl(theatre, q.x, q.y); return !!c && isFinite(c.lat) && isFinite(c.lon) && typeof c.lat === 'number' && typeof c.lon === 'number'; } catch (e) { return false; }
  }
  /* a package file's JSON -> { theatre, missionDate, flights } (the reduced form), or { err, args } */
  function reducePackage(d, file) {
    if (!isObj(d) || FORMATS.indexOf(d.format) < 0) return { err: 'err.format', args: { file: file } };
    if (!theatreKnown(d.theatre) || !dissTheatreOk(d.theatre)) return { err: 'err.theatre', args: { file: file, theatre: String(d.theatre) } };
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
    if (!isObj(p) || typeof p.id !== 'string' || !theatreKnown(p.theatre) || !dissTheatreOk(p.theatre) || !Array.isArray(p.flights)) return null;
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
          const c = dcsToLl(p.theatre, q.x, q.y), pt = { lat: c.lat, lon: c.lon };
          if (i >= 1 && q.speed > 0) pt.gs = Math.round(q.speed * 3.6);
          return pt;
        });
        o.ll = P.map(function (pt) { return [pt.lat, pt.lon]; });
        o.el = rtmCompute(P, 220, 15).el;
        o.tp = o.el.map(tplus);
        o.total = o.el[o.el.length - 1];
      }
      return o;
    });
  }
  function allFlights() { const a = []; ST.pk.forEach(function (p) { p.fl.forEach(function (f) { a.push(f); }); }); return a; }
  function pkHere() { return ST.pk.filter(function (p) { return p.theatre === curTh(); }); }
  function shownFlights() { return allFlights().filter(function (f) { return f.pkg.theatre === curTh(); }); }
  function flightOf(key) { return allFlights().find(function (f) { return f.key === key; }) || null; }
  function total() { return ST.pk.length + CF_LAYERS.filter(function (l) { return l.source && l.source.kind === 'combatflite'; }).length; }

  /* ---------- colours: in the order the flights are opened, then round again; a flight keeps its colour while it is open ---------- */
  function giveColors(p) {
    p.fl.forEach(function (f) {
      if (ST.colors[f.key]) return;
      ST.colors[f.key] = COLORS[ST.colorN % COLORS.length];
      ST.colorN++;
    });
  }
  function colorOf(f) { return ST.colors[f.key] || COLORS[0]; }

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
    try { text = await impZipText(bytes); } catch (e) { return { err: 'err.read' }; }
    if (text !== null) return { text: text };
    if (zipFindEntry(bytes)) return { cf: true };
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
    giveColors(p);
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
    /* what a flight of the same name keeps: colour, ★, hidden, points listed */
    const taken = new Set();
    p.fl.forEach(function (nf) {
      const of = old.fl.find(function (x) { return x.name === nf.name && !taken.has(x.key); });
      if (!of) return;
      taken.add(of.key);
      if (ST.colors[of.key]) ST.colors[nf.key] = ST.colors[of.key];
      if (p.theatre === old.theatre && ST.mines[old.theatre] === of.key) ST.mines[old.theatre] = nf.key;       // the star stays in the theatre of the old package, never follows it elsewhere
      if (ST.hidden.has(of.key)) { ST.hidden.delete(of.key); ST.hidden.add(nf.key); }
      if (ST.open.has(of.key)) { ST.open.delete(of.key); ST.open.add(nf.key); }
    });
    forget(old);
    ST.pk[i] = p;
    giveColors(p);
    clampMine();
    ST.want = p.theatre;
    return { ok: true };
  }
  /* what a package leaves behind when it goes: the state of its flights */
  function forget(p) {
    p.fl.forEach(function (f) {
      delete ST.colors[f.key]; ST.hidden.delete(f.key); ST.open.delete(f.key);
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
    if (!allFlights().length) ST.colorN = 0;
    clampMine();
  }

  /* a CombatFlite layer: cfRead, cfMerge, layersChanged; the RP draws it and keeps it */
  async function openCf(file, bytes) {
    let r;
    try { r = await cfRead(bytes, file.name); } catch (e) { return { err: e && e.message === 'nods' ? 'err.cfBrowser' : 'err.cf' }; }
    if (!r || !Array.isArray(r.layers) || !r.layers.length) return { err: 'err.cf' };
    const raw = String(r.theatre == null ? '' : r.theatre).trim().toLowerCase();
    const th = THEATRES.find(function (x) { return x.id.toLowerCase() === raw; });
    const fresh = r.layers.filter(function (l) { return !CF_LAYERS.some(function (x) { return x.id === l.id; }); });
    if (!fresh.length) return { err: 'err.dupLayer' };
    if (total() + fresh.length > MAX_ITEMS) return { err: 'err.max' };
    cfMerge(fresh);
    layersChanged();
    if (th) ST.want = th.id;
    return { ok: true, layers: true };
  }

  async function openFiles(files, replaceId) {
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
        showToast(msgs.join(' '), { type: bad ? 'err' : 'ok' });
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
    const inp = $('mm-file');
    inp.value = '';
    inp.multiple = !replaceId;
    ST.pick = replaceId || null;
    inp.click();
  }

  /* ---------- the map ---------- */
  function isHidden(f) { return ST.hidden.has(f.key) && !(ST.vol && ST.mine === f.key); }
  function clearDraw() {
    ST.lyr.forEach(function (g) { map.removeLayer(g); });
    ST.lyr = [];
    if (ST.leg) { map.removeLayer(ST.leg); ST.leg = null; }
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
    shownFlights().forEach(function (f) {
      if (f.noRoute || isHidden(f)) return;
      const g = L.layerGroup(), mine = f.key === ST.mine, w = mine ? 6 : 4, col = colorOf(f), tagged = [];
      tagged.push([L.polyline(f.ll, { color: '#111', weight: w + 3, opacity: ST.vol ? 0 : 0.35, interactive: false, className: 'mm-halo' }).addTo(g), null]);
      tagged.push([L.polyline(f.ll, { color: col, weight: w, opacity: mine || !ST.vol ? 1 : 0.55, dashArray: mine ? null : '10 6', interactive: false, className: 'mm-trace ' + (mine ? 'mm-mine' : 'mm-other') }).addTo(g), null]);
      const seen = {};
      f.points.forEach(function (q, i) { const k = q.x + ',' + q.y; (seen[k] = seen[k] || []).push(f.tp[i]); });
      f.points.forEach(function (q, i) {
        const k = q.x + ',' + q.y, first = f.points.findIndex(function (z) { return z.x === q.x && z.y === q.y; }) === i;
        const isSel = ST.vol && ST.sel && ST.sel.key === f.key && ST.sel.i === i;
        const cm = L.circleMarker(f.ll[i], { radius: isSel ? 10 : (mine ? 7 : 5), color: isSel ? '#ffe08a' : '#111', weight: isSel ? 4 : 2, fillColor: col, fillOpacity: 1, bubblingMouseEvents: false, interactive: ST.vol, className: 'mm-pt' });
        cm.on('click', function (ev) { if (!ST.vol) return; L.DomEvent.stop(ev); ST.sel = { key: f.key, i: i }; ST.fiche = true; renderVol(true); });
        cm.addTo(g);
        tagged.push([cm, i]);
        if (!first || !(!ST.vol || mine)) return;
        L.tooltip({ permanent: true, direction: 'right', offset: [8, 0], className: 'mm-lbl' }).setLatLng(f.ll[i])
          .setContent((i === 0 ? mmEsc(f.name) + ' · ' : '') + mmEsc(q.name) + (ST.vol || mine ? '<em>' + seen[k].join(' · ') + '</em>' : '')).addTo(g);
      });
      g.addTo(map);
      tagged.forEach(function (t) { tag(t[0], f.key, t[1]); });
      ST.lyr.push(g);
    });
    const f = ST.vol && ST.mine ? flightOf(ST.mine) : null;
    if (f && !f.noRoute) {
      const a = f.ll[ST.next - 1], b = f.ll[ST.next];
      if (a && b) ST.leg = L.layerGroup([
        L.polyline([a, b], { color: '#ffe08a', weight: 11, opacity: 0.35, interactive: false, className: 'mm-leg-halo' }),
        L.polyline([a, b], { color: '#ffe08a', weight: 3, opacity: 1, dashArray: '2 8', interactive: false, className: 'mm-leg' }),
        L.circleMarker(b, { radius: 13, color: '#ffe08a', weight: 3, fill: false, interactive: false, className: 'mm-next-ring' })]).addTo(map);
    }
  }
  function fitAll() {
    const pts = [];
    shownFlights().forEach(function (f) { if (!f.noRoute && !isHidden(f)) f.ll.forEach(function (ll) { pts.push(ll); }); });
    if (pts.length) map.fitBounds(pts, { padding: [30, 30], animate: false });
  }

  /* ---------- the panel ---------- */
  function armed(id) { return ST.arm && ST.arm.id === id && ST.arm.until > Date.now(); }
  /* what the list of layers shows: the panel is drawn again only when this changes (never at each frame of a freehand stroke) */
  function layersSig() {
    return JSON.stringify(CF_LAYERS.map(function (l) {
      const it = (l.items || []).find(function (x) { return typeof x.color === 'string'; });
      return [l.id, l.name, !!l.visible, it ? it.color : null, l.source ? l.source.kind : null, l.source ? l.source.file : null];
    }));
  }
  function panel() {
    ST.lsig = layersSig();
    const here = pkHere(), nFl = shownFlights().length, one = CURRENT_LANG === 'fr' ? nFl < 2 : nFl === 1;
    let h = '<p class="mm-local">' + mmEsc(tr('local')) + '</p>';
    h += '<div class="mm-sec" id="mm-sec-pk"><div class="mm-sec-h">' + mmEsc(tr('sec.pk')) + '<small>' + mmEsc(tr(one ? 'n.fl.1' : 'n.fl.n', { n: nFl })) + '</small></div>';
    here.forEach(function (p) {
      const arm = armed('pk:' + p.id);
      h += '<div class="mm-pk" data-mm-pk="' + mmEsc(p.id) + '"><div class="mm-pk-h"><b>' + mmEsc(p.file) + '</b><span>' + mmEsc(p.openedAt) + '</span><span class="mm-pk-act">' +
        '<button type="button" data-mm="replace" data-id="' + mmEsc(p.id) + '">' + mmEsc(tr('act.replace')) + '</button>' +
        '<button type="button" data-mm="remove" data-id="' + mmEsc(p.id) + '" class="' + (arm ? 'arm' : '') + '">' + mmEsc(tr(arm ? 'act.confirm' : 'act.remove')) + '</button></span></div>';
      p.fl.forEach(function (f) {
        const off = ST.hidden.has(f.key), mine = f.key === ST.mine, open = ST.open.has(f.key);
        h += '<div class="mm-fl" data-mm-fl="' + mmEsc(f.key) + '"><span class="mm-sw" style="background:' + colorOf(f) + '"></span><span class="mm-fl-x"><span class="mm-fl-n">' + mmEsc(f.name) + '</span><br><span class="mm-fl-t">' +
          mmEsc(f.type ? f.n + '× ' + f.type : f.n + '×') + ' · ' + mmEsc(f.noRoute ? tr('fl.noroute') : f.tp[0] + ' → ' + f.tp[f.tp.length - 1]) + '</span></span>';
        if (f.noRoute) h += '</div>';
        else h += '<span class="mm-fl-b">' +
          '<button type="button" data-mm="star" data-key="' + mmEsc(f.key) + '" class="' + (mine ? 'on' : '') + '" aria-pressed="' + mine + '" title="' + mmEsc(tr('fl.mine')) + '">★</button>' +
          '<button type="button" data-mm="eye" data-key="' + mmEsc(f.key) + '" class="' + (off ? 'off' : '') + '" aria-pressed="' + !off + '" title="' + mmEsc(tr('fl.eye')) + '">' + (off ? '◌' : '●') + '</button>' +
          '<button type="button" data-mm="pts" data-key="' + mmEsc(f.key) + '" aria-expanded="' + open + '" title="' + mmEsc(tr('fl.pts')) + '">' + (open ? '▾' : '▸') + '</button></span></div>';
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
    if (oth.length) h += '<p class="mm-oth">' + mmEsc(tr('th.other')) + ' ' + oth.join(' · ') + '</p>';
    h += '</div>';
    h += '<div class="mm-sec" id="mm-sec-ly"><div class="mm-sec-h">' + mmEsc(tr('sec.ly')) + '<small>' + CF_LAYERS.length + '</small></div>';
    CF_LAYERS.forEach(function (l) {
      const drawn = l.source && l.source.kind === 'drawn', arm = armed('ly:' + l.id);
      const it = l.items.find(function (x) { return typeof x.color === 'string'; });
      h += '<div class="mm-pk" data-mm-ly="' + mmEsc(l.id) + '"><div class="mm-fl"><span class="mm-sw" style="background:' + mmEsc(it ? it.color : '#8a1c12') + '"></span><span class="mm-fl-x"><span class="mm-fl-n">' + mmEsc(l.name) +
        '</span><br><span class="mm-fl-t">' + mmEsc(drawn ? tr('src.drawn') : l.source.file) + '</span></span><span class="mm-fl-b">' +
        '<button type="button" data-mm="lyeye" data-id="' + mmEsc(l.id) + '" class="' + (l.visible ? '' : 'off') + '" aria-pressed="' + !!l.visible + '" title="' + mmEsc(tr('fl.eye')) + '">' + (l.visible ? '●' : '◌') + '</button>' +
        (drawn ? '' : '<button type="button" class="mm-ly-rm ' + (arm ? 'arm' : '') + '" data-mm="lyrm" data-id="' + mmEsc(l.id) + '">' + mmEsc(tr(arm ? 'act.confirm' : 'act.remove')) + '</button>') +
        '</span></div></div>';
    });
    h += '</div><button type="button" class="mm-imp" data-mm="import">' + mmEsc(tr('import')) + '</button><p class="mm-note">' + mmEsc(tr('readonly')) + '</p>';
    $('mm-body').innerHTML = h;
  }
  function scheduleRender() {
    if (ST.rt || layersSig() === ST.lsig) return;
    ST.rt = setTimeout(function () { ST.rt = 0; panel(); }, 0);
  }

  /* ---------- flight mode: the strip, the card ---------- */
  function band() {
    const f = ST.mine ? flightOf(ST.mine) : null, b = $('mm-band');
    const dn = tr(ST.day ? 'night' : 'day');
    const dayBtn = '<button type="button" data-mm="day" title="' + mmEsc(dn) + '" aria-label="' + mmEsc(dn) + '">' + (ST.day ? '☾' : '☀') + '</button>';
    b.classList.toggle('none', !f || f.noRoute);
    if (!f || f.noRoute) { b.innerHTML = dayBtn + '<div class="c none"><span>' + mmEsc(tr('vol.none')) + '</span></div>'; return; }
    const cell = function (cls, lbl, i, attr) {
      const q = f.points[i];
      return q ? '<div class="c ' + cls + '"' + (attr || '') + '><small>' + mmEsc(lbl) + '</small><b>' + mmEsc(q.name) + '</b><span>' + mmEsc(f.tp[i] + ' · ' + altTxt(q)) + '</span></div>'
        : '<div class="c ' + cls + '"' + (attr || '') + '><small>' + mmEsc(lbl) + '</small><b>—</b></div>';
    };
    b.innerHTML = dayBtn +
      '<button type="button" data-mm="prev" title="' + mmEsc(tr('band.back')) + '" aria-label="' + mmEsc(tr('band.back')) + '">◀</button>' + cell('prev', tr('band.prev'), ST.next - 1) +
      cell('next', tr('band.next', { name: f.name }), ST.next, ' data-mm="fo"') + cell('after', tr('band.after'), ST.next + 1) +
      '<button type="button" data-mm="pass" title="' + mmEsc(tr('band.pass')) + '" aria-label="' + mmEsc(tr('band.pass')) + '">▶</button>';
  }
  /* the airfield a point stands on: the nearest icon of the airfields pane within 3 km, measured by Leaflet alone (the position of the icon, then the distance); the Route Planner opens its charts when the icon is clicked */
  const AF_NEAR = 3000;
  function airfieldAt(ll) {
    const pane = map.getPane('airfields');
    let best = null;
    if (!pane || !ll) return null;
    Array.from(pane.querySelectorAll('.af-icon')).forEach(function (el) {
      const pos = L.DomUtil.getPosition(el), name = el.getAttribute('title');
      if (!pos || !name) return;
      const d = map.distance(map.layerPointToLatLng(pos), ll);
      if (d <= AF_NEAR && (!best || d < best.d)) best = { el: el, name: name, d: d };
    });
    return best;
  }
  function selPoint() {
    if (ST.sel) return ST.sel;
    return ST.mine ? { key: ST.mine, i: ST.next } : null;
  }
  function fiche() {
    const el = $('mm-fiche'), sp = selPoint(), f = sp ? flightOf(sp.key) : null;
    if (!ST.vol || !ST.fiche || !f || !f.points[sp.i]) { el.hidden = true; return null; }
    const i = sp.i, q = f.points[i], P = function (k) { return { lat: f.ll[k][0], lon: f.ll[k][1] }; }, p = P(i), fr = CURRENT_LANG === 'fr', th = f.pkg.theatre;
    let ys = null;
    try { ys = RPMM.navYear(); } catch (e) { ys = null; }
    const dv = RPMM.declAt(p, ys), mag = dv != null;       /* magnetic heading and the variation only when the Route Planner really computes a variation */
    const rows = {};
    let h = '<div class="mf-h"><span class="mf-sw" style="background:' + colorOf(f) + '"></span><b>' + mmEsc(f.name) + ' · ' + i + ' · ' + mmEsc(q.name) + '</b>' +
      '<button type="button" data-mm="fg" title="' + mmEsc(tr('f.cfg')) + '" aria-label="' + mmEsc(tr('f.cfg')) + '" aria-pressed="' + ST.cfg + '">⚙</button>' +
      '<button type="button" data-mm="fx" title="' + mmEsc(tr('f.close')) + '" aria-label="' + mmEsc(tr('f.close')) + '">✕</button></div>';
    rows.mgrs = '<div class="mf-r big" data-f="mgrs"><small>MGRS</small><b>' + mmEsc(RPMM.toMGRS(p.lat, p.lon)) + '</b></div>';
    rows.geo = '<div class="mf-r" data-f="geo"><small>' + mmEsc(tr('f.geo')) + '</small><span>' + mmEsc(RPMM.toDMS(p.lat, p.lon)) + '</span></div>';
    if (i > 0) {
      const lg = RPMM.legInfo(P(i - 1), p, ys);
      rows.leg = '<div class="mf-r big" data-f="leg"><small>' + mmEsc(tr('f.leg', { a: i - 1, b: i }) + ' · ' + tr(mag ? 'f.hdg.m' : 'f.hdg.t')) + '</small><b>' + mmEsc(lg.cap + '° · ' + RPMM.fmtDist(lg.km)) + '</b></div>';
    }
    const kind = RPMM.dissKind(f.type);
    if (kind && dissTheatreOk(th) && i > 0) {
      const o = P(0), d0 = RPMM.rpDissD0(o), c = RPMM.dissCells(th, o, p, dissRot(kind, d0), CURRENT_LANG);
      rows.diss = '<div class="mf-r big" data-f="diss"><small>' + mmEsc(tr('f.diss', { name: f.points[0].name }) + tr(kind === 'mag' ? 'f.north.m' : 'f.north.g')) + '</small><b>' + mmEsc(c.fwd + ' · ' + c.right) + '</b></div>';
    }
    rows.alt = '<div class="mf-r three" data-f="alt"><span><small>' + mmEsc(tr('f.alt')) + '</small>' + mmEsc(altTxt(q)) + '</span><span><small>' + mmEsc(tr('f.t')) + '</small>' + mmEsc(f.tp[i]) + '</span>' +
      (dv != null ? '<span><small>' + mmEsc(tr('f.var')) + '</small>' + mmEsc(RPMM.fmtVar(dv)) + '°</span>' : '<span><small>' + mmEsc(tr('f.type')) + '</small>' + mmEsc(f.type) + '</span>') + '</div>';
    const shown = FLINES.filter(function (k) { return !ST.hide.has(k); });
    if (ST.cfg) tr('f.lines').forEach(function (t, k) {
      h += '<label class="mf-c"><input type="checkbox" data-fl="' + FLINES[k] + '"' + (ST.hide.has(FLINES[k]) ? '' : ' checked') + (shown.length === 1 && shown[0] === FLINES[k] ? ' disabled' : '') + '>' + mmEsc(t) + '</label>';
    });
    else shown.forEach(function (k) { if (rows[k]) h += rows[k]; });
    ST.chartAt = null;
    const af = ST.cfg ? null : airfieldAt(f.ll[i]);
    if (af) { ST.chartAt = f.ll[i]; h += '<button type="button" class="mf-charts" data-mm="charts">' + mmEsc(tr('charts', { name: af.name })) + '</button>'; }
    el.innerHTML = h;
    el.hidden = false;
    return { f: f, i: i };
  }
  /* on a phone, the map goes to the point above the card */
  function recenter(sp) {
    if (!sp || !mqPhone() || !ST.vol) return;
    map.invalidateSize({ animate: false });
    const mr = map.getContainer().getBoundingClientRect(), fr = $('mm-fiche').getBoundingClientRect();
    const visH = Math.max(40, Math.min(mr.height, fr.top - mr.top)), pt = map.latLngToContainerPoint(sp.f.ll[sp.i]);
    map.panBy([pt.x - mr.width / 2, pt.y - visH / 2], { animate: false });
  }
  function renderVol(center) {
    persistVol();
    band(); draw();
    const sp = fiche();
    if (center) recenter(sp);
  }

  async function wakeRequest() {
    if (ST.wakeBusy) return;
    ST.wakeBusy = true;
    const w = $('mm-wake');
    try {
      const s = await navigator.wakeLock.request('screen');
      if (!ST.vol) { try { s.release(); } catch (e) { /* already released */ } }
      else {
        ST.wake = s; ST.wakeOn = true;
        if (s.addEventListener) s.addEventListener('release', function () { if (ST.wake === s) { ST.wake = null; ST.wakeOn = false; wakeText(); } });
      }
    } catch (e) { ST.wake = null; ST.wakeOn = false; }
    ST.wakeBusy = false;
    wakeText();
    w.classList.toggle('ok', ST.wakeOn);
  }
  function wakeText() {
    const w = $('mm-wake');
    w.textContent = tr(ST.wakeOn ? 'wake.on' : 'wake.off');
    w.classList.toggle('ok', ST.wakeOn);
  }
  function wakeRelease() {
    const s = ST.wake;
    ST.wake = null; ST.wakeOn = false;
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
    if (fsActive()) return;
    ST.fs = false;
    mapFullTo(false);
  }

  function setVol(on, gesture) {
    const btn = $('mm-vol');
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
    if (on) { ST.sel = null; ST.fiche = true; wakeText(); wakeRequest(); }
    else wakeRelease();
    map.invalidateSize({ animate: false });
    renderVol(on);
    setTimeout(function () { map.invalidateSize({ animate: false }); }, 50);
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
    band();
  }
  /* the profile of the Route Planner hides the themes and makes the theatre inert: Mission Map takes those two rules out of the page */
  function dropRule(sel) {
    Array.from(document.styleSheets).forEach(function (sh) {
      let rs;
      try { rs = sh.cssRules; } catch (e) { return; }
      for (let i = rs.length - 1; i >= 0; i--) if (rs[i].selectorText === sel) sh.deleteRule(i);
    });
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
  }
  function renderAll() { panel(); renderVol(false); }
  function onLang() {
    applyBrand(); wakeText(); renderAll();
  }

  /* ---------- the wiring ---------- */
  function onClick(e) {
    const t = e.target.closest ? e.target.closest('[data-mm]') : null;
    if (!t) return;
    const act = t.dataset.mm, key = t.dataset.key, id = t.dataset.id;
    if (act === 'import') { picker(null); return; }
    if (act === 'replace') { picker(id); return; }
    if (act === 'remove' || act === 'lyrm') {
      const aid = (act === 'remove' ? 'pk:' : 'ly:') + id;
      if (!armed(aid)) {
        ST.arm = { id: aid, until: Date.now() + ARM_MS };
        clearTimeout(ST.armTimer);
        ST.armTimer = setTimeout(function () { ST.arm = null; panel(); }, ARM_MS);
        panel();
        return;
      }
      clearTimeout(ST.armTimer); ST.arm = null;
      if (act === 'remove') { removePackage(id); persist(); renderAll(); if (!ST.vol) fitAll(); }
      else {
        const k = CF_LAYERS.findIndex(function (l) { return l.id === id; });
        if (k >= 0) { CF_LAYERS.splice(k, 1); layersChanged(); }
        panel();
      }
      return;
    }
    if (act === 'star') {
      ST.mine = ST.mine === key ? null : key;
      if (ST.mine) { ST.hidden.delete(key); ST.next = 1; }
      ST.sel = null;
      persist(); panel(); renderVol(false); return;
    }
    if (act === 'eye') { if (ST.hidden.has(key)) ST.hidden.delete(key); else ST.hidden.add(key); persist(); panel(); draw(); return; }
    if (act === 'pts') { if (ST.open.has(key)) ST.open.delete(key); else ST.open.add(key); panel(); return; }
    if (act === 'lyeye') {
      const l = CF_LAYERS.find(function (x) { return x.id === id; });
      if (l) { l.visible = !l.visible; persistLayers(); drawLayers(); panel(); }
      return;
    }
    if (act === 'vol') { setVol(!ST.vol, true); return; }
    if (act === 'th') { goTheatre(id); return; }
    if (act === 'day') { setDay(!ST.day); return; }
    if (act === 'charts') { const af = ST.chartAt ? airfieldAt(ST.chartAt) : null; if (af) af.el.click(); return; }
    if (act === 'fg') { ST.cfg = !ST.cfg; renderVol(true); return; }
    const f = ST.mine ? flightOf(ST.mine) : null;
    if (act === 'fx') { if (ST.cfg) ST.cfg = false; else { ST.fiche = false; ST.sel = null; } renderVol(true); return; }
    if (act === 'fo') { const had = !!ST.sel; ST.sel = null; ST.fiche = !ST.fiche || had; renderVol(true); return; }
    if (act === 'pass' && f) { ST.sel = null; if (ST.next < f.ll.length - 1) ST.next++; renderVol(true); return; }
    if (act === 'prev' && f) { ST.sel = null; if (ST.next > 1) ST.next--; renderVol(true); return; }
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
    const panelEl = $('panel'), pn = document.createElement('div');
    pn.id = 'mm-panel';
    pn.innerHTML = '<div id="mm-body"></div>' +
      '<p class="mm-signature" id="mm-signature"><img src="' + window.MM_BRAND.picto + '" alt="" width="18" height="18">Squadron Ready Room family</p>' +
      '<p class="mm-foot" id="mm-foot">Mission Map <span id="mm-version"></span> · Route Planner <span id="mm-rp"></span></p>' +
      '<p class="mm-attr" id="mm-attr">Based on Mission Map by MirabelleBenou — <a href="https://github.com/MirabelleBenou/dcs-mission-map" target="_blank" rel="noopener">https://github.com/MirabelleBenou/dcs-mission-map</a></p>';
    panelEl.insertBefore(pn, panelEl.firstChild);
    $('mm-version').textContent = window.MM_BUILD.version;
    $('mm-rp').textContent = RPMM.version;
    window.MM_BUILD_MARK($('mm-version'));
    const add = function (tagName, id, cls) { const e = document.createElement(tagName); e.id = id; e.className = cls; document.body.appendChild(e); return e; };
    add('div', 'mm-band', 'mm-band');
    const fc = add('div', 'mm-fiche', 'mm-fiche'); fc.hidden = true;
    add('div', 'mm-wake', 'mm-wake');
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
    document.addEventListener('change', function (e) {
      const t = e.target, k = t && t.dataset ? t.dataset.fl : null;
      if (!k) return;
      if (t.checked) ST.hide.delete(k); else if (FLINES.length - ST.hide.size > 1) ST.hide.add(k);
      lsSet(KEYS.fiche, FLINES.filter(function (x) { return ST.hide.has(x); }));
      renderVol(true);
      const again = document.querySelector('#mm-fiche [data-fl="' + k + '"]');
      if (again) again.focus();
    });
    document.addEventListener('fullscreenchange', onFs);
    document.addEventListener('webkitfullscreenchange', onFs);
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'visible' && ST.vol && !ST.wake) wakeRequest();
    });
    const rd = document.querySelector('#tapmode .tb-btn[data-tap="read"]');
    if (rd) rd.click();
  }

  function restore() {
    const o = lsGet(KEYS.pk);
    if (o && o.format === 'mm-packages-v1' && Array.isArray(o.packages)) {
      o.packages.forEach(function (raw) {
        const p = cleanStored(raw);
        if (!p || ST.pk.length >= MAX_ITEMS || ST.pk.some(function (x) { return x.id === p.id; })) return;
        try { decorate(p); } catch (e) { return; }
        ST.pk.push(p);
      });
    }
    ST.th = curTh();
    const c = lsGet(KEYS.col);
    const known = new Set(allFlights().map(function (f) { return f.key; }));
    if (c && c.format === 'mm-colors-v1' && isObj(c.colors)) {
      Object.keys(c.colors).forEach(function (k) { if (known.has(k) && typeof c.colors[k] === 'string' && /^#[0-9a-f]{6}$/i.test(c.colors[k])) ST.colors[k] = c.colors[k]; });
      ST.colorN = isNum(c.n) && c.n >= 0 ? Math.floor(c.n) : 0;
    }
    ST.pk.forEach(giveColors);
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
    if (Array.isArray(hf) && hf.filter(function (k) { return FLINES.indexOf(k) >= 0; }).length < FLINES.length) hf.forEach(function (k) { if (FLINES.indexOf(k) >= 0) ST.hide.add(k); });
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
    dropRule('#theatre, [aria-controls="tbm-list-theatre"]'); dropRule('[aria-controls="tbm-list-theme"]');
    const tsel = $('theatre'), tbtn = document.querySelector('[aria-controls="tbm-list-theatre"]');
    [tsel, tbtn].forEach(function (e) { if (e) e.removeAttribute('tabindex'); });
    if (tbtn) tbtn.removeAttribute('aria-disabled');
    window.dispatchEvent(new Event('resize'));                          // the bar of the Route Planner is made again, with the themes in it
    tsel.addEventListener('change', onTheatre);
    window.addEventListener('storage', onTheatre);
    const fb = document.querySelector('.rp-full-btn');
    if (fb) fb.addEventListener('click', function () { if (ST.syn) return; if (mapFull()) fsAsk(); else fsLeave(); });
    window.addEventListener('focus', onTheatre);
    const wantVol = restore();
    document.body.classList.toggle('mm-jour', ST.day);
    applyBrand();
    wakeText();
    panel();
    draw();
    band();
    fitAll();
    /* a change of language by the Route Planner redraws what Mission Map writes */
    const rpSetLang = window.setLang;
    window.setLang = function () {
      const r = rpSetLang.apply(this, arguments);
      try { onLang(); } catch (e) { /* the page keeps working */ }
      return r;
    };
    /* the Route Planner draws on its layers (the drawing tool): the list of layers follows */
    const rpPersist = window.persistLayers, rpDraw = window.drawLayers;
    window.persistLayers = function () { const r = rpPersist.apply(this, arguments); scheduleRender(); return r; };
    window.drawLayers = function () { const r = rpDraw.apply(this, arguments); scheduleRender(); return r; };
    if (wantVol) setVol(true);
  }

  if (window.RPMM && window.RPMM.ready) {
    window.RPMM.ready.then(function () {
      if (window.RPMM.contract !== 1) { showToast('Mission Map: unsupported Route Planner contract (' + window.RPMM.contract + ').', { type: 'err' }); return; }
      start();
    });
  }
})();
