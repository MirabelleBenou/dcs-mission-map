"""What the tests of Mission Map share: the paths, the browser, the pages (external requests blocked), the helpers.

Environment: MM_MP is a clone of dcs-mission-plan at the commit of mission_plan_base.json (the build and the tests need it);
MM_CHROMIUM is the Chromium to launch (default: the one of /opt/pw-browsers); MM_BANC, if set, is a folder where the tests write what they measured (one JSON file each)."""
import json
import os
import re
import subprocess
import sys
import tempfile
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


def tap(page, sel, **kw):
    """A finger on a phone, a click on a desktop."""
    if page.mm_touch:
        page.tap(sel, **kw)
    else:
        page.click(sel, **kw)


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
