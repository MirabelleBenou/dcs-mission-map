"""What the tests of Mission Map share: the paths, the browser, the pages (external requests blocked), the helpers.

Environment: MM_MP is a clone of dcs-mission-plan at the commit of mission_plan_base.json (the build and the tests need it);
MM_CHROMIUM is the Chromium to launch (default: the one of /opt/pw-browsers); MM_BANC, if set, is a folder where the tests write what they measured (one JSON file each)."""
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / 'samples'
DIST = ROOT / 'dist' / 'dcs_mission_map.html'
CHROMIUM = Path(os.environ.get('MM_CHROMIUM', '/opt/pw-browsers/chromium'))
SIZES = [(1280, 800, False), (412, 915, True)]       # width, height, touch
SIZE_IDS = ['1280x800', '412x915']
PACKAGES = ['package_caesar.json', 'package_sokol_grach.json', 'package_berkut_v1.json']
FIVE = PACKAGES + ['package_grom_caucasus.json', 'layer_zones.cf']


def mp_clone():
    """The clone of dcs-mission-plan: MM_MP, or a folder named mp next to this repository."""
    p = os.environ.get('MM_MP') or str(ROOT.parent / 'mp')
    if not os.path.isfile(os.path.join(p, 'build_route_planner.py')):
        raise RuntimeError('MM_MP: a clone of dcs-mission-plan at the pinned commit is needed (got %r)' % p)
    return p


def build_page(out, extra=()):
    """The "Mission Map" profile of the clone WITHOUT mm/ (the page the profile gives alone), written to out."""
    r = subprocess.run([sys.executable, '-B', os.path.join(mp_clone(), 'build_route_planner.py'), '--profile', 'mission-map', '--out', str(out), '--title', 'Mission Map', *extra],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def record(name, data):
    """What a test measured, for the report: written under MM_BANC when it is set."""
    d = os.environ.get('MM_BANC')
    if not d:
        return
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, re.sub(r'[^\w.-]+', '_', name) + '.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


# The messages that Mission Map shows through the toast of the Route Planner, noted in window.__t: the spy is laid on RPMM (a copy of it with its own showToast, which calls the original), where the page reads showToast.
SPY_TOAST = ("window.__t = []; { const o = RPMM.showToast; window.RPMM = Object.freeze(Object.assign({}, RPMM, "
             "{ showToast: function (m) { window.__t.push(String(m)); return o.apply(this, arguments); } })); } 0")


def noise(text):
    """The console messages that are not errors of the page: its external requests are blocked on purpose."""
    return 'Failed to load resource' in text


def _attach(page, errors, blocked, touch):
    page.mm_errors, page.mm_blocked, page.mm_touch = errors, blocked, touch
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' and not noise(m.text) else None)
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))


def new_page(browser, w, h, touch, *, lang='fr-FR', url=None, init=None, mm=True, seed=None, errors=None, blocked=None):
    """A page of the built file (or url), file:// only: every other request is aborted and counted. page.mm_errors lists the console errors and the page errors.
    seed: a dict of storage keys (the real ones, "mm." included) written before the page's own scripts run."""
    ctx = browser.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch, locale=lang, device_scale_factor=1)
    blocked = [] if blocked is None else blocked

    def route(r):
        if r.request.url.startswith('file:'):
            r.continue_()
        else:
            blocked.append(r.request.url)
            r.abort()
    ctx.route('**/*', route)
    ctx.add_init_script("try { window.__realLS = window.localStorage; } catch (e) { window.__realLS = null; }")        # the real storage, before the profile's prefix
    if seed:
        ctx.add_init_script("Object.entries(%s).forEach(([k, v]) => window.__realLS.setItem(k, v));" % json.dumps(seed))
    if init:
        ctx.add_init_script(init)
    page = ctx.new_page()
    _attach(page, [] if errors is None else errors, blocked, touch)
    page.mm_opts = dict(w=w, h=h, touch=touch, lang=lang, url=url, init=init, mm=mm)
    page.goto((url or DIST.as_uri()))
    page.evaluate('RPMM.ready')
    if mm:
        page.wait_for_selector('#mm-panel', state='attached')
    return page


def _png(width, rows):
    """An RGBA PNG from its rows of bytes (the only kind the reader of the elevation tiles takes)."""
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data))
    head = struct.pack('>IIBBBBB', width, len(rows), 8, 6, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head) + chunk(b'IDAT', zlib.compress(b''.join(b'\x00' + r for r in rows))) + chunk(b'IEND', b'')


def serve_relief(ctx, theatre='Syria'):
    """A made-up relief for the theatre (terrain-RGB): a ground at 100 m crossed by north-south ridges of 700 m, served in place of the public one."""
    desc = {'format': 'dcs-relief-tiles-v1', 'theatre': theatre, 'edition': 't', 'minZoom': 5, 'maxNativeZoom': 11, 'tileSize': 256, 'bounds': [[33.5, 31.0], [36.6, 39.0]],
            'layers': {'hillshade': {'path': 'hillshade/{z}/{x}/{y}.webp'}, 'elevation': {'path': 'elevation/{z}/{x}/{y}.png', 'encoding': 'terrain-rgb', 'base_m': -10000, 'step_m': .1}},
            'attribution': 't', 'source': 't', 'tiles_per_zoom': {}}
    head = {'Access-Control-Allow-Origin': '*'}

    def answer(route):
        url = route.request.url
        if url.endswith(theatre + '/relief.json'):
            return route.fulfill(status=200, headers=head, content_type='application/json', body=json.dumps(desc))
        m = re.search(r'elevation/(\d+)/(\d+)/(\d+)', url)
        if not m:
            return route.abort()
        z, x = int(m.group(1)), int(m.group(2))
        row = bytearray()
        for i in range(256):
            lon = (x + (i + .5) / 256) / 2 ** z * 360 - 180
            v = round(((700 if (lon + .06) % .12 < .015 else 100) + 10000) * 10)
            row += bytes((v >> 16, (v >> 8) & 255, v & 255, 255))
        route.fulfill(status=200, headers=head, content_type='image/png', body=_png(256, [bytes(row)] * 256))
    ctx.route('**/relief/**', answer)


def reload(page):
    """The page loaded again with the storage it left: the real keys are read from the page, the page is closed, and a new page opens on the same file with those keys already in place.
    (A plain page.reload() is not used: this Chromium sometimes drops what was written in the last few seconds when the page is reloaded at once, the Route Planner's own keys too.)"""
    entries = page.evaluate("Object.fromEntries(Array.from({ length: __realLS.length }, (_, i) => [__realLS.key(i), __realLS.getItem(__realLS.key(i))]))")
    o = page.mm_opts
    browser, errors, blocked = page.context.browser, page.mm_errors, page.mm_blocked
    page.context.close()
    return new_page(browser, o['w'], o['h'], o['touch'], lang=o['lang'], url=o['url'], init=o['init'], mm=o['mm'], seed=entries, errors=errors, blocked=blocked)


def real_keys(page):
    """The keys that are really in the browser's storage: the profile prefixes every one with "mm.", except the language."""
    return sorted(page.evaluate("Array.from({ length: __realLS.length }, (_, i) => __realLS.key(i))"))


def press(page, sel, **kw):
    """A finger on a phone, a click on a desktop, on a target that is shown."""
    if page.mm_touch:
        page.tap(sel, **kw)
    else:
        page.click(sel, **kw)


def open_legend(page, manage=False):
    """The legend unfolded, "Manage" pressed too if asked, each by its button, as a user does it (for the tests that measure it, or read what it shows).
    Returns a function that puts the legend back as it was."""
    done = []
    if page.evaluate("document.body.classList.contains('mm-plie')"):
        press(page, '.mm-lg-fold')
        done.append('.mm-lg-fold')
    if manage and not page.evaluate("document.body.classList.contains('mm-gerer')"):
        press(page, '.mm-lg-ger')
        done.append('.mm-lg-ger')

    def back():
        for sel in reversed(done):
            press(page, sel)
    return back


def _hidden_in_legend(page, sel):
    """The target is in the legend, the legend stands on the map, and the target is not shown."""
    el = page.query_selector(sel)
    return bool(el) and not el.is_visible() and el.evaluate("e => { const p = e.closest('#panel'); return !!p && getComputedStyle(p).display !== 'none'; }")


def tap(page, sel, **kw):
    """A finger on a phone, a click on a desktop. #mm-vol in flight mode is the tag "In flight". A target hidden in the legend: the legend is unfolded, and "Manage" pressed if it takes it, the target touched, the legend put back."""
    if sel == '#mm-vol' and page.evaluate("document.body.classList.contains('mm-vol')"):
        sel = '#mm-envol'          # in flight mode the bar is gone: the tag that says so leaves the mode
    back = []
    if _hidden_in_legend(page, sel):
        back.append(open_legend(page))
        if _hidden_in_legend(page, sel):
            back.append(open_legend(page, manage=True))
    press(page, sel, **kw)
    for f in reversed(back):
        f()


def wait_idle(page):
    """Opening files is over (the files read, the refusals told)."""
    page.wait_for_function("() => !document.documentElement.hasAttribute('data-mm-busy')", timeout=30000)


def open_files(page, files, via_button=True):
    """Open files through the file picker of Mission Map: by the Open button of the bar (the picker opens, the menu of the Route Planner does not)."""
    paths = [str(p if isinstance(p, Path) and p.is_absolute() else (SAMPLES / p if not os.path.isabs(str(p)) else p)) for p in files]
    if via_button:
        with page.expect_file_chooser() as fc:
            tap(page, '#btn-open')
        fc.value.set_files(paths)
    else:
        page.set_input_files('#mm-file', paths)
    wait_idle(page)


def toast(page):
    return (page.text_content('#toast') or '').strip()


def flights(page):
    """The flights of the panel, in order: [{key, name, meta, mine, hidden, color, open}]."""
    return page.evaluate("""() => [...document.querySelectorAll('[data-mm-fl]')].map(r => {
      const star = r.querySelector('[data-mm=star]'), eye = r.querySelector('[data-mm=eye]'), pts = r.querySelector('[data-mm=pts]');
      return { key: r.dataset.mmFl, name: r.querySelector('.mm-fl-n').textContent, meta: r.querySelector('.mm-fl-t').textContent,
        mine: !!star && star.classList.contains('on'), hidden: !!eye && eye.classList.contains('off'),
        open: !!pts && pts.getAttribute('aria-expanded') === 'true', color: r.querySelector('.mm-sw').style.backgroundColor, noRoute: !star };
    })""")


def traces(page):
    """The traces drawn by Leaflet (its SVG): [{flight, stroke, width, dash, opacity}]."""
    return page.evaluate("""() => [...document.querySelectorAll('.mm-trace')].map(e => ({ flight: e.getAttribute('data-mm-flight'), stroke: e.getAttribute('stroke'),
      width: Number(e.getAttribute('stroke-width')), dash: e.getAttribute('stroke-dasharray'), opacity: Number(e.getAttribute('stroke-opacity')) }))""")


def rp_tplus(page, theatre, flights_json):
    """The T+ of every point of every flight as the page's own rtmCompute gives them (the timing rule), formatted T+h:mm."""
    return page.evaluate("""([theatre, fl]) => fl.map(f => {
      const P = f.points.map((q, i) => { const c = dcsToLl(theatre, q.x, q.y), p = { lat: c.lat, lon: c.lon }; if (i >= 1 && q.speed > 0) p.gs = Math.round(q.speed * 3.6); return p; });
      return rtmCompute(P, 220, 15).el.map(s => { const m = Math.floor(s / 60 + 0.5); return 'T+' + Math.floor(m / 60) + ':' + String(m % 60).padStart(2, '0'); });
    })""", [theatre, flights_json])


def sample_flights(name):
    """The flights of a sample package: [{name, points: [{x, y, speed}]}], read here from the file (route.points sorted numerically)."""
    d = json.loads((SAMPLES / name).read_text(encoding='utf-8'))
    out = []
    for f in d['flights']:
        pts = f['route']['points']
        out.append({'name': f['groupName'], 'points': [{'x': pts[k]['x'], 'y': pts[k]['y'], 'speed': pts[k]['speed']} for k in sorted(pts, key=int)]})
    return d['theatre'], out


def tmp_copy(files):
    """A temporary folder with copies of the given repository files (relative paths); returns its Path."""
    import shutil
    d = Path(tempfile.mkdtemp(prefix='mm_test_'))
    for rel in files:
        dst = d / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        src = ROOT / rel
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__'))
        else:
            shutil.copy2(src, dst)
    return d


def new_shared(browser, w, h, touch, *, lang='fr-FR', host='http://rr.test', path='/outils/mission-map/', query='', state=None, seed=None, init=None, wait=True, clock=False, setup=None):
    """A page of the built file served by a fake Ready Room: the page itself by route.fulfill under host + path, /api/* by a state kept in Python (the routes and the codes of the server),
    the stream by an EventSource replaced before the page's scripts run. Every other request is aborted and counted (page.mm_blocked).
    setup(srv) runs before the page loads. page.mm_srv is the state and its tools: me, missions, depots[(event, occ)] (the most recent first), lecteur, force[key] = (status, detail), down = {keys} (network failure), hold = {keys} (the answers of those requests are made at once, and kept until release()), log (every /api/ request:
    {m, path, q, body}; those of the Battleground layer are apart, in bg_log), bg (the Battleground layer served, a JSON-able object or bytes; None: 404; force, down and hold take the key 'bg'), bg_images ({sha256: PNG}), add(...), sse(msg) / sse_fail() / sse_open() (what the page's EventSource receives), invalidate(event, occ); keys: me, missions, occ (the detail of an occurrence, from srv.occ), list, get, post, put, delete."""
    import hashlib
    import types
    from urllib.parse import urlsplit, parse_qs
    EV, OC = 'e1000000-0000-4000-8000-000000000001', '2026-12-12'
    srv = state or types.SimpleNamespace()
    srv.__dict__.setdefault('me', {'id': '1', 'name': '[P1] GROM', 'name_prefixes': ['P1', 'P2', 'P3'], 'invite': None})
    srv.__dict__.setdefault('missions', [{'event_id': EV, 'occ_date': OC, 'titre': 'Op. Anchor', 'debut': '2026-12-12T20:00:00+00:00', 'map_name': 'Syria', 'paquets': 0, 'calques': 0}])
    srv.__dict__.setdefault('depots', {})
    srv.__dict__.setdefault('occ', {})       # (event, occ) -> the detail of the occurrence ({title, start_at_utc, map_name, roster: {present, maybe, absent}}); absent: 404
    srv.__dict__.setdefault('lecteur', True)
    srv.__dict__.setdefault('force', {})
    srv.__dict__.setdefault('down', set())
    srv.__dict__.setdefault('log', [])
    srv.__dict__.setdefault('bg', None)
    srv.__dict__.setdefault('bg_images', {})
    srv.__dict__.setdefault('bg_log', [])
    srv.__dict__.setdefault('seq', 0)
    srv.EV, srv.OC = EV, OC
    srv.path = path

    def add(kind, nom, body, who='GROM', mien=False, peut_retirer=None, event=EV, occ=OC, le='2026-12-12T19:30:00+00:00'):
        """A deposit put into the state, as the last one (the list is the most recent first: it goes at the head). body: bytes, str or a JSON-able object."""
        import json as _j
        if not isinstance(body, (bytes, str)):
            body = _j.dumps(body)
        raw = body.encode('utf-8') if isinstance(body, str) else body
        srv.seq += 1
        d = {'id': 'd0000000-0000-4000-8000-%012d' % srv.seq, 'kind': kind, 'nom': nom, 'format': (_j.loads(raw).get('format') if raw[:1] == b'{' else ''), 'par': {'profile_id': str(900 + srv.seq), 'nom': who},
             'le': le, 'taille': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'mien': mien, 'peut_retirer': mien if peut_retirer is None else peut_retirer, '_raw': raw}
        srv.depots.setdefault((event, occ), []).insert(0, d)
        return d
    srv.add = add

    def public(d):
        return {k: v for k, v in d.items() if not k.startswith('_')}

    srv.__dict__.setdefault('hold', set())
    srv.held = []
    cur = {}

    def respond(route, status, obj=None, raw=None):
        def go():
            if raw is not None:
                route.fulfill(status=status, body=raw, content_type='application/json')
            elif obj is None:
                route.fulfill(status=status, body='')
            else:
                route.fulfill(status=status, body=_json.dumps(obj), content_type='application/json')
        if cur.get('key') in srv.hold:        # the answer is made now (the state as it is), and goes out at srv.release()
            srv.held.append(go)
        else:
            go()

    def release():
        while srv.held:
            srv.held.pop(0)()
    srv.release = release
    import json as _json
    html = DIST.read_bytes()
    ctx = browser.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch, locale=lang, device_scale_factor=1, timezone_id='Europe/Paris')
    if clock:        # timers under the test's hand: page.clock.fast_forward(ms)
        ctx.clock.install()
    blocked = []

    def api(route, req):
        u = urlsplit(req.url)
        q = {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}
        body = req.post_data_buffer or b''
        if u.path.startswith('/api/calques/battleground/images/'):
            img = srv.bg_images.get(u.path.rsplit('/', 1)[1])
            return route.fulfill(status=200, body=img, content_type='image/png') if img else route.fulfill(status=404, body='')
        if u.path == '/api/calques/battleground':
            srv.bg_log.append({'m': req.method, 'path': u.path, 'q': q, 'body': body})
            cur['key'] = 'bg'
            if 'bg' in srv.down:
                return route.abort('failed')
            if 'bg' in srv.force:
                return respond(route, srv.force['bg'][0], {'detail': srv.force['bg'][1]})
            if srv.bg is None:
                return respond(route, 404, {'detail': 'Introuvable'})
            return respond(route, 200, raw=srv.bg) if isinstance(srv.bg, bytes) else respond(route, 200, srv.bg)
        srv.log.append({'m': req.method, 'path': u.path, 'q': q, 'body': body})
        parts = [x for x in u.path.split('/') if x]
        key = None
        if u.path == '/api/me':
            key = 'me'
        elif u.path == '/api/missions/miennes':
            key = 'missions'
        elif len(parts) == 5 and parts[1] == 'events' and parts[3] == 'occurrences' and req.method == 'GET':
            key = 'occ'
        elif len(parts) == 6 and parts[1] == 'events' and parts[3] == 'occurrences' and parts[5] == 'depots':
            key = {'GET': 'list', 'POST': 'post'}.get(req.method)
        elif len(parts) == 3 and parts[1] == 'depots':
            key = {'GET': 'get', 'PUT': 'put', 'DELETE': 'delete'}.get(req.method)
        cur['key'] = key
        if key is None:
            return respond(route, 404, {'detail': 'Introuvable'})
        if key in srv.down:
            return route.abort('failed')
        if key in srv.force:
            st, detail = srv.force[key]
            return respond(route, st, {'detail': detail})
        if key == 'me':
            return respond(route, 200, srv.me) if srv.me is not None else respond(route, 401, {'detail': 'Non connecté'})
        if key == 'missions':
            return respond(route, 200, {'missions': srv.missions})
        if key == 'occ':
            o = srv.occ.get((parts[2], parts[4]))
            return respond(route, 200, o) if o is not None else respond(route, 404, {'detail': 'Occurrence introuvable'})
        if key == 'list':
            ev, oc = parts[2], parts[4]
            if not srv.lecteur:
                return respond(route, 200, {'depots': [], 'lecteur': False})
            return respond(route, 200, {'depots': [public(d) for d in srv.depots.get((ev, oc), [])], 'lecteur': True})
        if key == 'post':
            ev, oc = parts[2], parts[4]
            try:
                _json.loads(body)
            except ValueError:
                return respond(route, 422, {'detail': "Le fichier n'est pas du JSON valide"})
            if len(body) > 10 * 1024 * 1024:
                return respond(route, 413, {'detail': 'Fichier de plus de 10 Mio'})
            if len(srv.depots.get((ev, oc), [])) >= 30:
                return respond(route, 409, {'detail': 'La mission a déjà 30 paquets et calques'})
            d = add(q.get('kind', ''), q.get('nom', ''), body, who=srv.me['name'], mien=True, event=ev, occ=oc)
            return respond(route, 201, {'id': d['id'], 'sha256': d['sha256']})
        found = next((d for L in srv.depots.values() for d in L if d['id'] == parts[2]), None)
        if found is None:
            return respond(route, 404, {'detail': 'Dépôt introuvable'})
        if key == 'get':
            return respond(route, 200, raw=found['_raw'])
        if key == 'put':
            found['_raw'] = body
            found['sha256'] = hashlib.sha256(body).hexdigest()
            found['taille'] = len(body)
            if 'nom' in q:
                found['nom'] = q['nom']
            return respond(route, 200, {'id': found['id'], 'sha256': found['sha256']})
        for L in srv.depots.values():
            if found in L:
                L.remove(found)
        return respond(route, 204)

    def route(r):
        req = r.request
        u = urlsplit(req.url)
        if req.resource_type == 'document' and u.path.startswith('/outils/') or (req.resource_type == 'document' and u.path == '/autre/'):
            return r.fulfill(status=200, body=html, content_type='text/html; charset=utf-8')
        if u.path.startswith('/api/') and ('%s://%s' % (u.scheme, u.netloc)) == host:
            return api(r, req)
        blocked.append(req.url)
        r.abort()
    ctx.route('**/*', route)
    ctx.add_init_script("try { window.__realLS = window.localStorage; } catch (e) { window.__realLS = null; }")
    ctx.add_init_script("""(function () {
      const all = [], log = [];
      function FES(url) { this.url = url; this.readyState = 0; this.onopen = this.onmessage = this.onerror = null; all.push(this); log.push(url); }
      FES.prototype.close = function () { this.readyState = 2; };
      const live = () => all.filter(e => e.readyState !== 2);
      window.__sse = { all: all, log: log,
        emit: m => live().forEach(e => e.onmessage && e.onmessage({ data: JSON.stringify(m) })),
        fail: () => live().forEach(e => { e.readyState = 0; e.onerror && e.onerror({}); }),
        open: () => live().forEach(e => { e.readyState = 1; e.onopen && e.onopen({}); }) };
      window.EventSource = FES;
    })();""")
    if seed:
        ctx.add_init_script("Object.entries(%s).forEach(([k, v]) => window.__realLS.setItem(k, v));" % json.dumps(seed))
    if init:
        ctx.add_init_script(init)
    page = ctx.new_page()
    _attach(page, [], blocked, touch)
    page.mm_opts = dict(w=w, h=h, touch=touch, lang=lang, url=None, init=init, mm=True)
    page.mm_srv = srv
    srv.ctx = ctx
    srv.page = page
    srv.sse = lambda m: page.evaluate('m => __sse.emit(m)', m)
    srv.sse_fail = lambda: page.evaluate('__sse.fail()')
    srv.sse_open = lambda: page.evaluate('__sse.open()')
    srv.invalidate = lambda ev=EV, oc=OC: srv.sse({'type': 'invalidate', 'scope': 'depots', 'event_id': ev, 'occ_date': oc})
    srv.api = lambda *kinds: [e for e in srv.log if not kinds or e['m'] in kinds]
    if setup:        # the state of the server, put in place before the page loads
        setup(srv)
    page.goto(host + path + (query.replace('EV', EV).replace('OC', OC) if query else ''))
    page.evaluate('RPMM.ready')
    page.wait_for_selector('#mm-panel', state='attached')
    if wait:
        page.wait_for_function("() => document.querySelector('#mm-body').children.length > 0 && !document.documentElement.hasAttribute('data-mm-sync')")
    return page


# ---------------------------------------------------------------- the flight board (flight mode)

def settle(page):
    """Two frames, then what waits for them (the board measured, the places of the top of the screen)."""
    page.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))')


def top_settled(page):
    """In flight mode, before the first measured gesture: what comes and goes at the top of the screen on a timer has taken its last state, so that the free part of the map is the same at the
    gesture and at the measure. The state of the screen is gone (after 4 s) or is one that stays; the banner of the background that cannot be reached is there (after 5 s), or is out for good
    (a tile came, or no background is asked)."""
    page.wait_for_function("""() => { const w = document.getElementById('mm-wake'), f = document.getElementById('fallback');
      return !!w.textContent && (!w.classList.contains('ok') || w.classList.contains('gone')) && (f.classList.contains('show') || tileOk > 0 || S.ui.layer === 'grid'); }""", timeout=20000)
    settle(page)


def board(page):
    """The flight board, read from the DOM, or None when it shows no point (the list of the flights, or out of flight mode):
    open, label (the parts of the small line of its head), name, figs [[label, value]], lines {data-f: text}, foot [{act, text, name, off, shown}], rows [{name, i, key, cls}] (those shown)."""
    return page.evaluate("""() => { const b = document.getElementById('mm-band'), t = b.querySelector('.bd-t'), q = s => [...b.querySelectorAll(s)];
      if (!document.body.classList.contains('mm-vol') || !t || b.classList.contains('pick')) return null;
      const lines = {}; q('[data-f]').forEach(e => { lines[e.dataset.f] = e.textContent; });
      return { open: document.body.classList.contains('mm-bopen'), label: [...t.querySelectorAll('small > span')].map(s => s.textContent), name: t.querySelector(':scope > b').textContent,
        figs: q('.d3 > span').map(s => [s.querySelector('small').textContent, s.querySelector('b').textContent]), lines,
        foot: q('.bd-f button').map(e => ({ act: e.dataset.mm, text: e.textContent, name: e.getAttribute('aria-label'), off: e.disabled, shown: e.getClientRects().length > 0 })),
        rows: q('button.rw').filter(e => e.getClientRects().length).map(e => ({ name: e.querySelector('b').textContent, i: Number(e.dataset.i), key: e.dataset.key, cls: e.className })) }; }""")


def pick_list(page):
    """The list of the flights on the board ("Change flight"), or None: title, open, rows [{key, name, meta, from}]."""
    return page.evaluate("""() => { const b = document.getElementById('mm-band');
      if (!document.body.classList.contains('mm-vol') || !b.classList.contains('pick')) return null;
      return { title: b.querySelector('.bd-t > b').textContent, open: document.body.classList.contains('mm-bopen'),
        rows: [...b.querySelectorAll('button.rw.fl')].map(e => ({ key: e.dataset.key, name: e.querySelector('b').textContent, meta: e.querySelector(':scope > span:not(.mk)').textContent, from: e.querySelector('em').textContent })) }; }""")


def set_open(page, on):
    """The board open or folded, by its button."""
    if page.evaluate("document.body.classList.contains('mm-bopen')") != on:
        press(page, '#mm-band [data-mm=fo]')


def places(page):
    """The map and the board as they are on the screen, and the variables mm.css reads."""
    return page.evaluate("""() => { const R = id => { const r = document.getElementById(id).getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height }; };
      const v = n => parseFloat(getComputedStyle(document.documentElement).getPropertyValue(n)), s = map.getSize();
      return { w: innerWidth, h: innerHeight, side: document.body.classList.contains('mm-side'), open: document.body.classList.contains('mm-bopen'), map: R('map'), band: R('mm-band'), size: [s.x, s.y], col: v('--mm-col'), low: v('--mm-band') }; }""")


def check_places(page, side):
    """The map ends where the board begins, on the right (side) or at the bottom; together they fill the screen; Leaflet knows the size of its map."""
    got = places(page)
    m, b, w, h = got['map'], got['band'], got['w'], got['h']
    near = lambda x, y: abs(x - y) <= 1        # noqa: E731
    assert got['side'] is side, got
    if side:
        assert near(m['right'], b['left']) and near(b['right'], w) and near(b['top'], 0) and near(b['bottom'], h) and near(m['bottom'], h), got
        assert near(got['col'], b['width']) and got['low'] == 0, got
    else:
        assert near(m['bottom'], b['top']) and near(b['bottom'], h) and near(b['left'], 0) and near(b['right'], w) and near(m['right'], w) and b['height'] <= .64 * h + 1, got
        assert near(got['low'], b['height']) and got['col'] == 0, got
    assert near(m['left'], 0) and near(m['top'], 0) and near(got['size'][0], m['width']) and near(got['size'][1], m['height']), got
    return got


def free_area(page):
    """The free part of the map, on the screen: under what stands at the top, the day button included, left of "Recentre" when it is there (the full screen button does not count)."""
    return page.evaluate("""() => { const m = map.getContainer().getBoundingClientRect();
      let top = m.top;
      for (const id of ['mm-envol', 'mm-shst', 'fallback', 'mm-wake', 'tapmode', 'mm-dayb']) { const e = document.getElementById(id), r = e && e.getBoundingClientRect();
        if (r && r.height && !(id === 'mm-wake' && (!e.textContent || e.classList.contains('gone')))) top = Math.max(top, r.bottom); }
      const aim = document.getElementById('mm-aim').getBoundingClientRect();
      return { left: m.left, top, right: aim.width ? Math.min(m.right, aim.left) : m.right, bottom: m.bottom }; }""")


def check_no_board(page):
    """Flight mode without a flight of my own and without a point touched: the board is neither seen, reached by the keyboard nor read, and the map takes the whole screen."""
    got = page.evaluate("""() => { const b = document.getElementById('mm-band'), m = document.getElementById('map').getBoundingClientRect(), s = map.getSize();
      return { vol: document.body.classList.contains('mm-vol'), display: getComputedStyle(b).display, inside: b.children.length, map: [m.left, m.top, m.right, m.bottom], size: [s.x, s.y], screen: [innerWidth, innerHeight] }; }""")
    w, h = got['screen']
    assert got['vol'] and got['display'] == 'none' and got['inside'] == 0 and got['size'] == [w, h] and all(abs(a - b) <= 1 for a, b in zip(got['map'], [0, 0, w, h])), got


def on_screen(page, flight, i):
    """Where the point i of the flight of that name stands on the screen."""
    return page.evaluate("""([name, i]) => { const e = document.querySelector('.mm-pt[data-mm-flight$="|' + name + '"][data-mm-i="' + i + '"]').getBoundingClientRect(); return [e.left + e.width / 2, e.top + e.height / 2]; }""", [flight, i])


def assert_centred(page, flight, i):
    """R7: the leg (the point before and the point shown) stands in the middle of the free part when it holds there, otherwise the point does; in both cases the point is in the free part."""
    a, c = free_area(page), on_screen(page, flight, i)
    assert a['left'] <= c[0] <= a['right'] and a['top'] <= c[1] <= a['bottom'], (c, a)
    if i > 0:
        p = on_screen(page, flight, i - 1)
        if abs(p[0] - c[0]) <= a['right'] - a['left'] - 32 and abs(p[1] - c[1]) <= a['bottom'] - a['top'] - 32:
            c = [(p[0] + c[0]) / 2, (p[1] + c[1]) / 2]
    assert abs(c[0] - (a['left'] + a['right']) / 2) <= 3 and abs(c[1] - (a['top'] + a['bottom']) / 2) <= 3, (c, a)


def resized(page, w, h):
    """The window at another size (the screen turned), and the page settled."""
    page.set_viewport_size({'width': w, 'height': h})
    page.wait_for_function('([w, h]) => innerWidth === w && innerHeight === h', arg=[w, h])
    settle(page)
