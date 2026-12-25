"""The page of Mission Map, in Chromium (file://, every external request blocked), at 1280 x 800 and at 412 x 915 with a finger.

What is read: the DOM (the panel, the flight board, the toast) and what Leaflet drew (its SVG), the storage, and the page's own functions
(RPMM, rtmCompute, dcsToLl) for the expected values. Never a screenshot. One test = one verification of the contract of the page."""
import base64
import json
import math
import re
import zipfile
from pathlib import Path

import pytest

import _banc
from _banc import (DIST, FIVE, PACKAGES, SAMPLES, SIZE_IDS, SIZES, assert_centred, board, check_no_board, check_places, flights, free_area, on_screen, open_files, press, real_keys, record, reload,
                   resized, rp_tplus, sample_flights, serve_relief, set_open, settle, tap, toast, traces, wait_idle, top_settled)

# the marks of the Route Planner (routeMark) by rank: [colour, dash pattern]; test_marks_of_ten_flights compares them with the page's own routeMark
MARKS = [['#7f5000', '9 5'], ['#1f6b45', '12 4 2.5 4'], ['#7a2f5a', '2.5 4.5'], ['#4f5a10', '20 6']]
MSG_CAUCASUS = 'Carte passée sur Caucase (Caucasus).'


def tplus(sec):
    m = math.floor(sec / 60 + 0.5)
    return 'T+%d:%02d' % (m // 60, m % 60)


def rgb(hexa):
    return 'rgb(%d, %d, %d)' % tuple(int(hexa[i:i + 2], 16) for i in (1, 3, 5))


@pytest.fixture(params=SIZES, ids=SIZE_IDS)
def size(request):
    return request.param


def open3(pages, size, **kw):
    w, h, touch = size
    pg = pages(w, h, touch, **kw)
    open_files(pg, PACKAGES)
    return pg


def row(name):
    return '[data-mm-fl$="|%s"]' % name


def framed(pg, names):
    """Every point of the packages is inside the map as it is now."""
    ok = []
    for n in names:
        theatre, fls = sample_flights(n)
        ok.append(pg.evaluate("([th, pts]) => pts.every(p => { const c = dcsToLl(th, p.x, p.y); return map.getBounds().contains([c.lat, c.lon]); })",
                              [theatre, [q for f in fls for q in f['points']]]))
    return all(ok)


def points_table(pg, name):
    """The rows of the points list of a flight: [[n, point, alt, t]]."""
    return pg.evaluate("""(name) => { const r = [...document.querySelectorAll('[data-mm-fl]')].find(e => e.dataset.mmFl.endsWith('|' + name));
      const t = r && r.nextElementSibling; if (!t || !t.classList.contains('mm-pts')) return null;
      return { head: [...t.querySelectorAll('th')].map(x => x.textContent), rows: [...t.querySelectorAll('tr')].slice(1).map(tr => [...tr.children].map(td => td.textContent)) }; }""", name)


# ---------------------------------------------------------------- the five pieces, the Open button, the title

def test_open_the_five_pieces(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    # the bar: the title is text, Open keeps its place and its label, the Flight button sits before the spring
    bar = pg.evaluate("""() => ({ main: document.querySelector('.tb-brand-main').textContent, sub: document.querySelector('.tb-brand-sub').textContent,
      short: document.querySelector('.tb-brand-short').textContent, title: document.title, open: document.getElementById('btn-open').textContent.trim(),
      order: [...document.querySelector('.toolbar').children].map(e => e.id || (e.querySelector('#mm-vol') ? 'mm-vol' : e.className)).filter(x => ['btn-open', 'mm-vol', 'tb-spacer'].includes(x)) })""")
    assert (bar['main'], bar['sub'], bar['short'], bar['title']) == ('MISSION MAP', 'CARTE DE LA MISSION', 'M·M', 'Mission Map')
    assert bar['open'] == 'Ouvrir' and bar['order'] == ['btn-open', 'mm-vol', 'tb-spacer']
    shown = pg.evaluate("['.tb-brand-main', '.tb-brand-short'].map(s => getComputedStyle(document.querySelector(s)).display !== 'none')")
    assert shown == ([False, True] if w < 600 else [True, False])         # the full title on a wide bar, M·M on a phone
    vb = pg.evaluate("(() => { const b = document.getElementById('mm-vol').getBoundingClientRect(); return [b.left >= 0, b.right <= innerWidth, b.width >= 44, b.height >= 40]; })()")
    assert vb == [True] * 4                                                  # the Flight button is on the bar, within reach of a finger
    hidden = pg.evaluate("""() => ['btn-save', 'btn-export-menu', 'btn-clear', 'theme'].map(i => getComputedStyle(document.getElementById(i)).display)""")
    assert hidden == ['none'] * 4
    # the Open button opens the picker of Mission Map (several files), never the menu of the Route Planner
    with pg.expect_file_chooser() as fc:
        tap(pg, '#btn-open')
    assert fc.value.is_multiple()
    assert pg.query_selector('#op-panel') is None and pg.get_attribute('#btn-open', 'aria-expanded') is None
    fc.value.set_files([])
    pg.focus('#btn-open')
    pg.keyboard.press('ArrowDown')                                           # the key that opens the Route Planner's menu
    assert pg.query_selector('#op-panel') is None
    with pg.expect_file_chooser() as fc2:                                    # the panel's own button does the same
        tap(pg, '[data-mm=import]')
    assert fc2.value.is_multiple()
    fc2.value.set_files([str(SAMPLES / n) for n in FIVE])
    wait_idle(pg)
    assert toast(pg) == 'Carte passée sur Syrie (Syria).'                           # the Caucasus package is accepted, the layer (the last file that names a theatre) brings the map back to Syria
    assert pg.evaluate('RPMM.state().theatre') == 'Syria'
    fl = flights(pg)
    assert [f['name'] for f in fl] == ['CAESAR', 'SOKOL', 'GRACH', 'BERKUT']
    metas = {f['name']: f['meta'] for f in fl}
    assert metas['CAESAR'].startswith('2× Mi-24P · T+0:00 → T+0:42')
    assert metas['SOKOL'].startswith('2× MiG-21Bis · T+0:00 → ') and metas['GRACH'].startswith('2× Su-25 · T+0:00 → ')
    assert metas['BERKUT'].startswith('2× Mi-8MTV2 · T+0:00 → ')          # the v1 package: aircraftType
    assert pg.text_content('#mm-sec-pk .mm-sec-h small') == '4 vols'
    assert framed(pg, PACKAGES)                                              # the map is framed on every flight opened
    assert pg.eval_on_selector_all('#mm-sec-ly .mm-fl-n', 'e => e.map(x => x.textContent)') == ['ZONES']
    assert pg.eval_on_selector_all('#mm-sec-ly .mm-fl-t', 'e => e.map(x => x.textContent)') == ['layer_zones.cf']
    assert pg.text_content('#mm-sec-ly .mm-sec-h small') == '1'
    assert pg.evaluate('document.querySelectorAll("[data-mm-pk]").length') == 3
    assert pg.evaluate('CF_LAYERS.length') == 1
    foot = pg.text_content('#mm-foot')
    ver = pg.evaluate('[MM_BUILD.version, RPMM.version, Object.isFrozen(MM_BUILD), RPMM.contract]')
    assert foot == 'Mission Map %s · Route Planner %s' % (ver[0], ver[1]) and ver[2] is True and ver[3] == 2
    # what the license asks of every interface: the attribution, with its link (a new tab), in English in both languages
    assert pg.text_content('#mm-attr').strip() == 'Based on Mission Map by MirabelleBenou — https://github.com/MirabelleBenou/dcs-mission-map'
    assert pg.evaluate('(a => [a.href, a.target])(document.querySelector("#mm-attr a"))') == ['https://github.com/MirabelleBenou/dcs-mission-map', '_blank']
    assert pg.evaluate('["aria-haspopup", "aria-controls"].map(a => document.getElementById("btn-open").hasAttribute(a))')[0] is False
    assert pg.query_selector('#btn-open .dsp-chev') is None and pg.text_content('#btn-open .tb-btn-label').strip() == 'Ouvrir'
    record('open_five_%dx%d' % (w, h), {'toast': toast(pg), 'flights': fl, 'foot': foot, 'blocked_requests': len(pg.mm_blocked)})


# ---------------------------------------------------------------- T+ : the timing rule of the Route Planner

def test_tplus_equal_rtmcompute(pages, size):
    pg = open3(pages, size)
    out = {}
    for name in PACKAGES:
        theatre, fls = sample_flights(name)
        exp = rp_tplus(pg, theatre, fls)
        for f, e in zip(fls, exp):
            tap(pg, row(f['name']) + ' [data-mm=pts]')
            tb = points_table(pg, f['name'])
            assert tb['head'] == ['N°', 'Point', 'Alt.', 'T+']
            assert [r[0] for r in tb['rows']] == [str(i) for i in range(len(e))]
            assert [r[3] for r in tb['rows']] == e, f['name']
            meta = [x for x in flights(pg) if x['name'] == f['name']][0]['meta']
            assert meta.endswith('%s → %s' % (e[0], e[-1]))
            out[f['name']] = {'T+': e, 'points': [r[1] for r in tb['rows']], 'alt': [r[2] for r in tb['rows']]}
    assert out['CAESAR']['T+'][0] == 'T+0:00' and out['CAESAR']['T+'][-1] == 'T+0:42'
    assert out['CAESAR']['T+'][2] == 'T+0:21'                  # POLIS, the first time (the reference figure)
    assert out['CAESAR']['alt'][:3] == ['0 m', '30 m sol', '30 m sol']        # BARO: m ; RADIO: m sol
    assert out['SOKOL']['alt'][1] == '6000 m'
    record('tplus_%dx%d' % size[:2], out)


# ---------------------------------------------------------------- the traces: colours, star, hide, reload, storage

def read_state(pg):
    return {'flights': flights(pg), 'traces': traces(pg),
            'points': pg.evaluate('document.querySelectorAll(".mm-pt").length')}


def legend(pg):
    """What the legend and the map are on the screen now."""
    return pg.evaluate("""() => { const box = e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom].map(Math.round); };
      const shown = s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden').length;
      const m = map.getContainer().getBoundingClientRect(), s = map.getSize(), c = document.body.classList;
      return { map: box(map.getContainer()), size: [s.x, s.y], rect: [Math.round(m.width), Math.round(m.height)], bar: Math.round(document.querySelector('.toolbar').getBoundingClientRect().bottom),
        legend: box(document.getElementById('panel')), folded: c.contains('mm-plie'), manage: c.contains('mm-gerer'), head: document.querySelector('.mm-lg-h b').textContent,
        lines: shown('.mm-fl'), acts: shown('[data-mm=remove], [data-mm=replace], .mm-attr'),
        stored: __realLS.getItem('mm.mm_legend_v1'), at: ((a) => [a.x, a.y, map.getZoom()])(map.latLngToContainerPoint([35, 33])) }; }""")


def test_the_map_takes_the_screen_and_the_legend_folds(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, PACKAGES + ['layer_zones.cf'])
    st = legend(pg)
    bottom = h - 48 if touch else h                   # a phone keeps the 48 px of the header of its drawer
    assert st['map'] == [0, st['bar'], w, bottom] and st['size'] == st['rect'] == [w, bottom - st['bar']], st
    assert st['head'] == '4 vols · 1 calque' and st['stored'] is None and not st['manage']
    # the state at the start: unfolded on the right of a wide screen, folded at the bottom of a phone
    assert st['folded'] == touch and (st['lines'] > 0) != touch
    assert st['legend'] == ([0, h - 48, w, h] if touch else [w - 350, st['bar'] + 58, w - 10, st['legend'][3]]), st
    _banc.press(pg, '.mm-lg-fold')
    other = legend(pg)
    assert other['folded'] != touch and other['map'] == st['map'] and other['at'] == st['at']          # the map neither moves nor changes
    assert other['stored'] == (None if touch else 'true')
    # a reload: as it was left on a wide screen, folded on a phone
    pg = reload(pg)
    pg.wait_for_selector('[data-mm-fl]', state='attached')
    assert legend(pg)['folded'] is True
    _banc.press(pg, '.mm-lg-fold')
    st = legend(pg)
    assert not st['folded'] and st['lines'] == 5 and st['acts'] == 0
    if touch:
        assert st['legend'][0] == 0 and st['legend'][2] == w and st['legend'][3] - st['legend'][1] <= .58 * h + 1
    # "Manage" shows the rest; folding leaves it
    _banc.press(pg, '.mm-lg-ger')
    assert legend(pg)['manage'] and legend(pg)['acts'] == 3 * 2 + 1
    assert pg.get_attribute('.mm-lg-ger', 'aria-pressed') == 'true'
    _banc.press(pg, '.mm-lg-fold')
    _banc.press(pg, '.mm-lg-fold')
    assert not legend(pg)['manage'] and legend(pg)['acts'] == 0
    # the boxes are the filter: a flight, then a layer, unticked and ticked again
    for line, box, drawn in ((row('SOKOL'), '[data-mm=eye]', '.mm-trace[data-mm-flight$="|SOKOL"]'), ('[data-mm-ly] .mm-fl', '[data-mm=lyeye]', None)):
        count = lambda: pg.evaluate("s => { let n = 0; map.eachLayer(l => n++); return s ? document.querySelectorAll(s).length : n; }", drawn)
        before = count()
        for on in ('false', 'true'):
            _banc.press(pg, line + ' ' + box)
            assert pg.get_attribute(line + ' ' + box, 'aria-pressed') == on
            assert ('mm-off' in pg.get_attribute(line, 'class')) == (on == 'false')
            assert (count() < before) == (on == 'false')


def test_the_flights_and_a_bubble_clear_of_the_legend(pages, size):
    w, h, touch = size
    pg = open3(pages, size)
    under = []
    for n in PACKAGES:
        theatre, fls = sample_flights(n)
        under += pg.evaluate("""([th, pts]) => { const m = map.getContainer().getBoundingClientRect(), p = document.getElementById('panel').getBoundingClientRect();
          return pts.map(q => { const c = dcsToLl(th, q.x, q.y), a = map.latLngToContainerPoint([c.lat, c.lon]); return [m.left + a.x, m.top + a.y]; })
            .filter(([x, y]) => x < m.left || x > m.right || y < m.top || y > m.bottom || (x >= p.left && x <= p.right && y >= p.top && y <= p.bottom)); }""",
                             [theatre, [q for f in fls for q in f['points']]])
    assert under == []                        # every point on the map at the opening, none under the legend
    _banc.open_legend(pg)
    lg = legend(pg)['legend']
    x, y = (lg[0] + 40, lg[1] - 8) if touch else (lg[0] - 8, lg[1] + 60)          # next to the legend: the bubble would open on it
    if touch:
        pg.evaluate("([x, y]) => document.elementFromPoint(x, y).dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: x, clientY: y, button: 2 }))", [x, y])
    else:
        pg.mouse.click(x, y, button='right')
    pg.wait_for_selector('.leaflet-popup')
    pg.wait_for_function("""() => { const e = document.querySelector('.leaflet-popup'), p = document.getElementById('panel').getBoundingClientRect();
      return [...e.querySelectorAll('.leaflet-popup-content-wrapper, .leaflet-popup-tip-container')].every(x => { const r = x.getBoundingClientRect(); return r.right <= p.left || r.bottom <= p.top; }); }""", timeout=5000)


def test_traces_star_eye_reload(pages, size):
    pg = open3(pages, size)
    st = read_state(pg)
    assert [t['flight'].split('|')[1] for t in st['traces']] == ['CAESAR', 'SOKOL', 'GRACH', 'BERKUT']
    assert [[t['stroke'], t['dash']] for t in st['traces']] == MARKS                  # nothing starred: every flight has its colour and its pattern
    assert all(t['width'] == 2.5 and t['opacity'] == 1 for t in st['traces'])
    assert [f['color'] for f in st['flights']] == [rgb(c) for c, _ in MARKS]
    assert st['points'] == 6 + 5 + 5 + 5
    # ★ CAESAR: ink, solid and thicker, the others as before
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    t1 = traces(pg)
    mine = [t for t in t1 if t['flight'].endswith('|CAESAR')][0]
    assert mine['width'] == 4 and mine['dash'] is None and mine['stroke'] == '#1a1a1a'
    assert [[t['stroke'], t['dash']] for t in t1 if t is not mine] == MARKS[1:]
    assert all(t['width'] == 2.5 for t in t1 if t is not mine)
    radius = pg.evaluate("""() => [...document.querySelectorAll('.mm-pt')].map(e => [e.getAttribute('data-mm-flight').split('|')[1], Number(/a(\\d+),/.exec(e.getAttribute('d'))[1])])""")
    assert {r[1] for r in radius if r[0] == 'CAESAR'} == {6} and {r[1] for r in radius if r[0] != 'CAESAR'} == {4}
    # ● SOKOL: gone from the map, and from the count
    tap(pg, row('SOKOL') + ' [data-mm=eye]')
    t2 = traces(pg)
    assert [t['flight'].split('|')[1] for t in t2] == ['GRACH', 'BERKUT', 'CAESAR']      # my flight is drawn last, the others in the order opened
    assert [f['hidden'] for f in flights(pg)] == [False, True, False, False]
    before = read_state(pg)
    # what is kept, and nothing else of the package
    keys = sorted(k for k in ls_keys(pg) if k.startswith('mm_'))
    assert keys == ['mm_hidden_v1', 'mm_mine_v2', 'mm_packages_v1', 'mm_vol_v1']
    raw = pg.evaluate("localStorage.getItem('mm_packages_v1')")
    o = json.loads(raw)
    assert o['format'] == 'mm-packages-v1' and len(o['packages']) == 3
    for p in o['packages']:
        assert sorted(p) == ['file', 'flights', 'id', 'missionDate', 'openedAt', 'theatre']
        assert re.fullmatch(r'\d\d:\d\d', p['openedAt']) and p['theatre'] == 'Syria' and p['missionDate'] == '2026-12-12'
        for f in p['flights']:
            assert sorted(f) == ['coalition', 'n', 'name', 'points', 'type']
            assert all(sorted(q) == ['alt', 'altType', 'name', 'speed', 'x', 'y'] for q in f['points'])
    assert not re.search(r'radios|payload|liveryId|callsign', raw)
    # reload: the same packages, colours, ★, hidden flights
    pg = reload(pg)
    back = _banc.open_legend(pg)                  # the drawer of a phone is folded at each load: its lines are shown once it is unfolded
    pg.wait_for_selector('[data-mm-fl]')
    back()
    after = read_state(pg)
    assert after == before
    record('traces_%dx%d' % size[:2], {'initial': st, 'star_caesar': t1, 'hide_sokol': t2, 'after_reload': after['traces'], 'storage_keys': keys})


def ls_keys(pg):
    """The keys the page sees (the profile hides its "mm." prefix)."""
    return pg.evaluate("Array.from({ length: localStorage.length }, (_, i) => localStorage.key(i))")


def test_storage_is_prefixed(pages):
    pg = open3(pages, (1280, 800, False))
    open_files(pg, ['layer_zones.cf'])
    tap(pg, '[data-mm=star]')
    keys = real_keys(pg)
    assert [k for k in keys if k.startswith('mm.mm_')] == ['mm.mm_hidden_v1', 'mm.mm_mine_v2', 'mm.mm_packages_v1', 'mm.mm_vol_v1']
    assert all(k.startswith('mm.') or k == 'lang_v1' for k in keys), keys
    assert 'mm.route_layers_v1' in keys


# ---------------------------------------------------------------- the CombatFlite layer

def cf_paths(pg):
    return pg.evaluate("map.getPane('layers') ? map.getPane('layers').querySelectorAll('path').length : -1")


def test_layer_cf(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json', 'layer_zones.cf'])
    assert pg.eval_on_selector_all('#mm-sec-ly .mm-fl-n', 'e => e.map(x => x.textContent)') == ['ZONES']
    assert pg.evaluate('CF_LAYERS.map(l => [l.name, l.visible, l.source.kind, l.source.file])') == [['ZONES', True, 'combatflite', 'layer_zones.cf']]
    shown = cf_paths(pg)
    assert shown > 0                                           # the Route Planner draws it
    saved = json.loads(pg.evaluate("localStorage.getItem('route_layers_v1')"))
    assert saved['layers'][0]['name'] == 'ZONES' and saved['layers'][0]['visible'] is True
    tap(pg, '[data-mm=lyeye]')
    assert pg.evaluate('CF_LAYERS[0].visible') is False and cf_paths(pg) == 0
    assert json.loads(pg.evaluate("localStorage.getItem('route_layers_v1')"))['layers'][0]['visible'] is False
    assert pg.get_attribute('[data-mm=lyeye]', 'aria-pressed') == 'false'
    pg = reload(pg)
    back = _banc.open_legend(pg)
    pg.wait_for_selector('[data-mm-ly]')
    back()
    assert pg.evaluate('CF_LAYERS.map(l => [l.name, l.visible])') == [['ZONES', False]] and cf_paths(pg) == 0
    tap(pg, '[data-mm=lyeye]')
    assert cf_paths(pg) == shown
    # Remove: a first touch arms (Confirm), the second removes
    tap(pg, '[data-mm=lyrm]')
    assert pg.text_content('[data-mm=lyrm]').strip() == 'Confirmer'
    tap(pg, '[data-mm=lyrm]')
    assert pg.evaluate('CF_LAYERS.length') == 0 and pg.query_selector('[data-mm-ly]') is None
    assert json.loads(pg.evaluate("localStorage.getItem('route_layers_v1')"))['layers'] == []
    record('layer_%dx%d' % (w, h), {'paths_shown': shown, 'paths_hidden': 0})


def make_zip(path, name, data, method=zipfile.ZIP_DEFLATED):
    with zipfile.ZipFile(path, 'w', method) as z:
        z.writestr(name, data)
    return path


def test_layer_errors(pages, tmp_path):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json'])
    # a layer of another theatre is accepted: the map goes to that theatre, and the layer stays listed whatever the theatre
    xml = zipfile.ZipFile(SAMPLES / 'layer_zones.cf').read('mission.xml').decode('utf-8')
    other = make_zip(tmp_path / 'caucase.cf', 'mission.xml', xml.replace('<Theater>Syria</Theater>', '<Theater>Caucasus</Theater>'))
    open_files(pg, [other])
    assert toast(pg) == MSG_CAUCASUS and pg.evaluate('CF_LAYERS.length') == 1 and pg.evaluate('RPMM.state().theatre') == 'Caucasus'
    pg.evaluate("CF_LAYERS.length = 0; layersChanged()")
    open_files(pg, ['layer_zones.cf'])                                       # back on Syria, with its own layer
    assert pg.evaluate('RPMM.state().theatre') == 'Syria' and pg.evaluate('CF_LAYERS.length') == 1
    pg.evaluate("CF_LAYERS.length = 0; layersChanged()")
    # a file that is not a layer
    junk = make_zip(tmp_path / 'junk.cf', 'mission.xml', 'not xml at all')
    open_files(pg, [junk])
    assert toast(pg) == pg.evaluate("t('err.cf')")
    # the same layer twice
    open_files(pg, ['layer_zones.cf'])
    open_files(pg, ['layer_zones.cf'])
    assert toast(pg) == 'Ce calque est déjà ouvert.' and pg.evaluate('CF_LAYERS.length') == 1
    # a browser without DecompressionStream: the message of the Route Planner
    pg.evaluate("CF_LAYERS.length = 0; layersChanged(); Object.defineProperty(window, 'DecompressionStream', { value: undefined, configurable: true })")
    open_files(pg, ['layer_zones.cf'])
    assert toast(pg) == pg.evaluate("t('err.cfBrowser')")


def test_controls_are_finger_sized(pages, size):
    """On the phone, and on the wide screen too: every control of the legend (unfolded, "Manage" on) is at least 44 px each way, the strip and the card too."""
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json', 'layer_zones.cf'])
    tap(pg, row('CAESAR') + ' [data-mm=pts]')
    back = _banc.open_legend(pg, manage=True)
    shown = pg.evaluate("""() => [...document.querySelectorAll('#panel button')].filter(b => b.offsetParent).map(b => [b.dataset.mm, b.getBoundingClientRect().width, b.getBoundingClientRect().height])""")
    assert {'fold', 'ger', 'eye', 'star', 'pts', 'replace', 'remove', 'lyeye', 'lyrm', 'import'} <= {x[0] for x in shown}, shown      # measured, not left out because hidden
    small = [x for x in shown if x[1] < 44 or x[2] < 44]
    assert small == [], small
    back()
    tap(pg, '[data-mm=star]')
    tap(pg, '#mm-vol')

    def small_controls():
        """The controls of flight mode under 44 px, and the least gap between two buttons of the foot of the board."""
        settle(pg)
        return pg.evaluate("""() => { const all = [...document.querySelectorAll('#mm-band button, #mm-band label.bd-c, .mm-fab, #mm-envol')].filter(b => b.getClientRects().length);
          const small = all.map(b => [b.id || b.dataset.mm || b.textContent, b.getBoundingClientRect().width, b.getBoundingClientRect().height]).filter(x => x[1] < 43.99 || x[2] < 43.99);
          const foot = [...document.querySelectorAll('#mm-band .bd-f button')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect());
          const gaps = foot.slice(1).map((r, i) => Math.max(r.left - foot[i].right, r.top - foot[i].bottom));
          return { n: all.length, small, gap: gaps.length ? Math.min(...gaps) : null }; }""")
    for state in ('start', 'other form', 'settings', 'flights'):
        if state == 'other form':
            set_open(pg, not board(pg)['open'])
        elif state == 'settings':
            set_open(pg, True)
            tap(pg, '#mm-band [data-mm=fg]')
        elif state == 'flights':
            tap(pg, '#mm-band [data-mm=chg]')
        got = small_controls()
        assert got['n'] >= 4 and got['small'] == [] and (got['gap'] is None or got['gap'] >= 7.99), (state, got)


def test_a_flight_without_a_type(pages, tmp_path):
    pg = pages(1280, 800, False)
    f = fl_json('NOTYPE', GOOD)
    f['units'] = []
    p = tmp_path / 'notype.json'
    p.write_text(json.dumps(pkg('x', [f])), encoding='utf-8')
    open_files(pg, [p])
    assert flights(pg)[0]['meta'].startswith('1× · T+0:00')


def test_drawn_layers_are_listed(pages):
    """A layer made with the drawing tool of the Route Planner is listed as drawn, without a Remove button; it follows persistLayers and the visibility toggle."""
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json'])
    pg.evaluate("""() => { CF_LAYERS.push({ id: 'd1', name: 'Dessin 1', visible: true, source: { kind: 'drawn', file: '' }, items: [{ id: 'i1', type: 'point', name: 'X', lat: 34.8, lon: 32.9, kind: 'other', note: '', color: '#112233' }] }); persistLayers(); }""")
    pg.wait_for_selector('[data-mm-ly="d1"]')
    assert pg.text_content('[data-mm-ly="d1"] .mm-fl-t') == 'dessiné' and pg.query_selector('[data-mm-ly="d1"] [data-mm=lyrm]') is None
    assert pg.text_content('#mm-sec-ly .mm-sec-h small') == '1'
    assert pg.evaluate("document.querySelector('[data-mm-ly=\"d1\"] .mm-sw').style.backgroundColor") == 'rgb(17, 34, 51)'
    tap(pg, '[data-mm-ly="d1"] [data-mm=lyeye]')
    assert pg.evaluate('CF_LAYERS[0].visible') is False
    pg.evaluate("CF_LAYERS.length = 0; layersChanged();")                     # removed from the drawing tool
    pg.wait_for_function("() => !document.querySelector('[data-mm-ly]')")


def test_layer_alone_follows_its_theatre(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['layer_zones.cf'])
    assert pg.evaluate('RPMM.state().theatre') == 'Syria' and pg.evaluate('CF_LAYERS.length') == 1
    # a package of another theatre is accepted and takes the map to its theatre; the layer stays listed, drawn whatever the theatre
    open_files(pg, ['package_grom_caucasus.json'])
    assert toast(pg) == MSG_CAUCASUS and [f['name'] for f in flights(pg)] == ['GROM'] and pg.evaluate('RPMM.state().theatre') == 'Caucasus'
    assert pg.evaluate('CF_LAYERS.length') == 1 and pg.eval_on_selector_all('#mm-sec-ly .mm-fl-n', 'e => e.map(x => x.textContent)') == ['ZONES']
    open_files(pg, ['package_caesar.json'])
    assert [f['name'] for f in flights(pg)] == ['CAESAR'] and pg.evaluate('RPMM.state().theatre') == 'Syria'


# ---------------------------------------------------------------- the theatre follows the packages

def tap_confirm(pg, sel):
    tap(pg, sel)
    tap(pg, sel)


def test_theatre_rules(pages):
    pg = pages(1280, 800, False)
    assert pg.evaluate('RPMM.state().theatre') != 'Syria'
    open_files(pg, ['package_caesar.json'])
    assert pg.evaluate('RPMM.state().theatre') == 'Syria'                # a package takes the map to its theatre
    open_files(pg, ['package_grom_caucasus.json'])
    assert toast(pg) == MSG_CAUCASUS and [f['name'] for f in flights(pg)] == ['GROM']
    tap_confirm(pg, '[data-mm=remove]')
    assert flights(pg) == [] and pg.evaluate('RPMM.state().theatre') == 'Caucasus'      # removing the package does not move the map
    assert pg.text_content('.mm-oth').strip().startswith('Autres théâtres :')           # Syria still has its package
    tap(pg, '.mm-oth button')                                                           # its name takes the map back there
    assert pg.evaluate('RPMM.state().theatre') == 'Syria' and [f['name'] for f in flights(pg)] == ['CAESAR'] and pg.query_selector('.mm-oth') is None


# ---------------------------------------------------------------- refusals

def pkg(name, flights_, theatre='Syria', fmt='dcs-flight-package-v2'):
    return {'format': fmt, 'theatre': theatre, 'missionDate': '2026-12-12', 'flights': flights_}


def fl_json(name, pts, units=1, typ='Mi-24P'):
    return {'groupName': name, 'coalition': 'red', 'route': {'points': {str(i + 1): dict(p, name='P%d' % i, alt=10, alt_type='BARO', speed=50) for i, p in enumerate(pts)}},
            'units': [{'type': typ, 'name': name + ' 1-%d' % (k + 1)} for k in range(units)]}


GOOD = [{'x': -35775.0, 'y': -268903.0}, {'x': -26026.0, 'y': -297606.0}, {'x': 16978.0, 'y': -317184.0}]


def test_refusals_and_readable_cases(pages, tmp_path):
    pg = pages(1280, 800, False)
    files = {}

    def w(name, obj=None, raw=None):
        p = tmp_path / name
        p.write_text(raw if raw is not None else json.dumps(obj), encoding='utf-8')
        files[name] = p
        return p
    w('notjson.json', raw='this is not json')
    w('noformat.json', {'theatre': 'Syria', 'flights': [fl_json('A', GOOD)]})
    w('badtheatre.json', pkg('x', [fl_json('A', GOOD)], theatre='Atlantis'))
    w('noflight.json', pkg('x', []))
    w('onepoint.json', pkg('x', [fl_json('A', GOOD[:1])]))
    w('nameless.json', pkg('x', [{'route': {'points': {'1': GOOD[0], '2': GOOD[1]}}}]))
    w('nan.json', pkg('x', [fl_json('A', [{'x': None, 'y': 1}, {'x': 'a', 'y': 2}, GOOD[0]])]))
    (tmp_path / 'broken.zip').write_bytes(b'PK\x03\x04 this is not a zip')
    for n in ['notjson.json', 'noformat.json', 'badtheatre.json', 'noflight.json', 'onepoint.json', 'nameless.json', 'nan.json']:
        open_files(pg, [files[n]])
        msg = toast(pg)
        assert msg and (n in msg), (n, msg)
        assert flights(pg) == [], n
    open_files(pg, [tmp_path / 'broken.zip'])
    assert 'broken.zip' in toast(pg) and flights(pg) == []
    # a flight without a readable route stays in the list, marked, never drawn
    w('mixed.json', pkg('x', [fl_json('AAA', GOOD, units=3), fl_json('BBB', GOOD[:1], units=2, typ='Su-25')]))
    open_files(pg, [files['mixed.json']])
    fl = flights(pg)
    assert [f['name'] for f in fl] == ['AAA', 'BBB'] and fl[1]['noRoute'] and not fl[0]['noRoute']
    assert fl[0]['meta'].startswith('3× Mi-24P') and fl[1]['meta'] == '2× Su-25 · sans route'
    assert [t['flight'].split('|')[1] for t in traces(pg)] == ['AAA']
    assert pg.query_selector('[data-mm-fl$="|BBB"] [data-mm=star]') is None
    # a package in a zip (package.json)
    make_zip(tmp_path / 'zipped.zip', 'package.json', json.dumps(pkg('x', [fl_json('ZIPPED', GOOD)])))
    open_files(pg, [tmp_path / 'zipped.zip'])
    assert [f['name'] for f in flights(pg)] == ['AAA', 'BBB', 'ZIPPED']
    # the same content twice
    open_files(pg, [tmp_path / 'zipped.zip'])
    assert toast(pg) == 'Ce paquet est déjà ouvert.' and len(flights(pg)) == 3
    # the same package under another file name is the same package
    w('mixed_copy.json', pkg('x', [fl_json('AAA', GOOD, units=3), fl_json('BBB', GOOD[:1], units=2, typ='Su-25')]))
    open_files(pg, [files['mixed_copy.json']])
    assert toast(pg) == 'Ce paquet est déjà ouvert.'


def test_thirty_at_most(pages, tmp_path):
    pg = pages(1280, 800, False)
    paths = []
    for i in range(31):
        p = tmp_path / ('f%02d.json' % i)
        p.write_text(json.dumps(pkg('x', [fl_json('F%02d' % i, GOOD)])), encoding='utf-8')
        paths.append(p)
    open_files(pg, paths)
    assert pg.evaluate('document.querySelectorAll("[data-mm-pk]").length') == 30
    assert toast(pg).startswith("Trente paquets et calques au plus : retirez-en un d'abord.")
    # a layer counts as one of the thirty
    open_files(pg, ['layer_zones.cf'])
    assert pg.evaluate('CF_LAYERS.length') == 0 and toast(pg).startswith('Trente')
    tap_confirm(pg, '[data-mm-pk] [data-mm=remove]')
    open_files(pg, ['layer_zones.cf'])
    assert pg.evaluate('CF_LAYERS.length') == 1


# ---------------------------------------------------------------- Replace and Remove

def test_replace_and_remove(pages, size, tmp_path):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json', 'package_sokol_grach.json'])
    tap(pg, row('GRACH') + ' [data-mm=star]')
    tap(pg, row('SOKOL') + ' [data-mm=eye]')
    tap(pg, row('CAESAR') + ' [data-mm=pts]')
    before = {f['name']: f for f in flights(pg)}
    # a second version of the package of SOKOL and GRACH: SOKOL flies another route, GRACH the same
    d = json.loads((SAMPLES / 'package_sokol_grach.json').read_text(encoding='utf-8'))
    pts = d['flights'][0]['route']['points']
    pts['3']['x'] += 20000
    for q in pts.values():
        q['speed'] = 100
    (tmp_path / 'package_sokol_grach_v2.json').write_text(json.dumps(d), encoding='utf-8')
    sokol_pk = '[data-mm-pk]:has([data-mm-fl$="|SOKOL"])'
    with pg.expect_file_chooser() as fc:
        tap(pg, sokol_pk + ' [data-mm=replace]')
    assert not fc.value.is_multiple()                         # one file
    fc.value.set_files([str(tmp_path / 'package_sokol_grach_v2.json')])
    wait_idle(pg)
    after = {f['name']: f for f in flights(pg)}
    assert list(after) == ['CAESAR', 'SOKOL', 'GRACH']
    assert [p for p in pg.eval_on_selector_all('[data-mm-pk] .mm-pk-h b', 'e => e.map(x => x.textContent)')] == ['package_caesar.json', 'package_sokol_grach_v2.json']
    for n in ('SOKOL', 'GRACH', 'CAESAR'):
        assert after[n]['color'] == before[n]['color'] and after[n]['hidden'] == before[n]['hidden'] and after[n]['mine'] == before[n]['mine'], n
    assert after['GRACH']['mine'] and after['SOKOL']['hidden'] and after['CAESAR']['open']
    assert after['SOKOL']['meta'] != before['SOKOL']['meta']        # the new route
    assert after['GRACH']['meta'] == before['GRACH']['meta']
    assert [t['flight'].split('|')[1] for t in traces(pg)] == ['CAESAR', 'GRACH']
    # Remove: a first touch arms, the second removes; left alone, the button goes back after three seconds
    pk = '[data-mm-pk]:has([data-mm-fl$="|GRACH"])'
    tap(pg, pk + ' [data-mm=remove]')
    assert pg.text_content(pk + ' [data-mm=remove]').strip() == 'Confirmer'
    pg.wait_for_function("() => document.querySelector('[data-mm-pk]:has([data-mm-fl$=\"|GRACH\"]) [data-mm=remove]').textContent.trim() === 'Retirer'", timeout=6000)
    assert len(flights(pg)) == 3
    tap(pg, pk + ' [data-mm=remove]')
    tap(pg, pk + ' [data-mm=remove]')
    assert [f['name'] for f in flights(pg)] == ['CAESAR'] and [t['flight'].split('|')[1] for t in traces(pg)] == ['CAESAR']
    stored = json.loads(pg.evaluate("localStorage.getItem('mm_mine_v2')"))
    assert stored == {}                                           # ★ was on GRACH, which went away
    tap_confirm(pg, '[data-mm=remove]')
    assert flights(pg) == [] and pg.text_content('#mm-sec-pk .mm-sec-h small') == '0 vol'
    record('replace_remove_%dx%d' % (w, h), {'before': before, 'after': after})


# ---------------------------------------------------------------- flight mode

WAKE = """
(() => {
  const log = { requests: 0, releases: 0, sentinels: [] };
  window.__wake = log;
  Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: { request: async (t) => {
    log.requests++;
    const s = new EventTarget(); s.type = t; s.released = false; s.release = async () => { if (!s.released) { s.released = true; log.releases++; s.dispatchEvent(new Event('release')); } };
    log.sentinels.push(s); return s; } } });
})();
"""


def point_expect(pg, theatre, p):
    return pg.evaluate("""([theatre, p]) => { const c = dcsToLl(theatre, p.x, p.y); return { mgrs: RPMM.toMGRS(c.lat, c.lon), dms: RPMM.toDMS(c.lat, c.lon) }; }""", [theatre, p])


def test_flight_mode(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch, init=WAKE)
    open_files(pg, ['package_caesar.json', 'package_sokol_grach.json'])
    # without my flight: flight mode opens all the same (no board, the map takes the screen), and closes
    tap(pg, '#mm-vol')
    pg.wait_for_function('() => __wake.requests === 1')
    settle(pg)
    check_no_board(pg)
    tap(pg, '#mm-vol')
    assert not pg.evaluate('document.body.classList.contains("mm-vol")')
    theatre, cf = sample_flights('package_caesar.json')
    caesar = cf[0]['points']
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    pg.wait_for_function('() => __wake.requests === 2')
    assert pg.evaluate('document.body.classList.contains("mm-vol")')
    dark = pg.evaluate("getComputedStyle(document.getElementById('mm-envol')).backgroundColor")
    assert dark == 'rgb(36, 16, 11)'
    settle(pg)
    geo = check_places(pg, w > h)                                   # the map ends where the board begins: on the right of a wide screen, at the bottom of an upright one
    assert pg.evaluate("document.getElementById('panel').offsetParent") is None
    assert pg.text_content('#mm-wake').strip() == 'ÉCRAN GARDÉ ALLUMÉ'
    # the board: the next point is the second one; folded at first on an upright phone, open otherwise
    b = board(pg)
    assert b['open'] is (w >= 720)
    assert b['label'] == (['Prochain 1/5', '· 30 m sol'] if w > h else ['Prochain 1/5', '· CAESAR', '· 30 m sol'])
    assert b['name'] == 'WP1' and b['figs'][2] == ['T+', '0:08'] and [f[0] for f in b['figs']] == ['cap vrai', 'Distance', 'T+']
    assert [(x['act'], x['text'], x['off']) for x in b['foot']] == [('prev', 'Précédent', True), ('pass', 'WP1 passé', False)]
    if not b['open']:
        assert b['lines'] == {} and b['rows'] == []
        set_open(pg, True)
    b = board(pg)
    assert [r['name'] for r in b['rows']][:3] == (['AKROTIRI', 'WP1', 'POLIS'] if w >= 720 else ['WP1', 'POLIS', 'IP'])       # upright under 720 px the points passed are not listed
    if w >= 720:
        assert 'ps' in b['rows'][0]['cls'] and 'nx' in b['rows'][1]['cls'] and 'se' in b['rows'][1]['cls']
    exp = point_expect(pg, theatre, caesar[1])
    assert b['lines']['mgrs'] == 'MGRS' + exp['mgrs'] and b['lines']['geo'].endswith(exp['dms'])
    # passed: POLIS, the figures of the reference rendering
    tap(pg, '#mm-band [data-mm=pass]')
    b = board(pg)
    assert b['name'] == 'POLIS' and b['label'][0] == 'Prochain 2/5' and b['label'][-1] == '· 30 m sol'
    assert b['figs'] == [['cap vrai', '336°'], ['Distance', '47,1 km'], ['T+', '0:21']]
    assert b['lines']['mgrs'] == 'MGRS36S VD 47735 77185' and b['lines']['geo'] == 'Géographiques' + "N35°02'10\" E032°25'37\""
    assert b['lines']['diss'].endswith('AV 52,8 · G 48,3') and 'DISS-15 · depuis AKROTIRI · nord grille' in b['lines']['diss']
    exp = point_expect(pg, theatre, caesar[2])
    assert b['lines']['mgrs'] == 'MGRS' + exp['mgrs']
    polis = b
    # the highlighted leg and the ring on the next point; mine full, the others softer
    assert pg.evaluate('document.querySelectorAll(".mm-leg").length') == 1 and pg.evaluate('document.querySelectorAll(".mm-next-ring").length') == 1
    t = {x['flight'].split('|')[1]: x for x in traces(pg)}
    assert t['CAESAR']['opacity'] == 1 and t['CAESAR']['dash'] is None and t['SOKOL']['opacity'] == 1 and t['SOKOL']['dash'] == MARKS[1][1]
    # only my flight is labelled, with T+ ; a point passed again carries both
    labels = pg.evaluate("[...document.querySelectorAll('.leaflet-tooltip.mm-lbl')].map(e => [[...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(''), (e.querySelector('em') || {}).textContent])")
    assert [l[0] for l in labels] == ['CAESAR · AKROTIRI', 'WP1', 'POLIS', 'IP', 'KARAVOSTASI']
    assert dict(labels)['POLIS'] == 'T+0:21 · T+0:42' and dict(labels)['WP1'] == 'T+0:08'
    # "Previous" and "passed" move the next point by hand, within the route
    tap(pg, '#mm-band [data-mm=prev]')
    assert board(pg)['name'] == 'WP1' and board(pg)['foot'][0]['off']                     # the first point: "Previous" is inactive
    for _ in range(4):
        tap(pg, '#mm-band [data-mm=pass]')
    b = board(pg)
    assert b['name'] == 'POLIS' and b['figs'][2] == ['T+', '0:42'] and b['label'][-1] == '· 0 m sol'                 # the last point
    assert b['foot'][1]['text'] == 'Dernier point' and b['foot'][1]['off']
    assert pg.evaluate('document.querySelectorAll(".mm-leg").length') == 1
    for _ in range(4):
        tap(pg, '#mm-band [data-mm=prev]')
    # the board follows any point touched on the map (any flight), ringed; its foot then leads back to my next point
    set_open(pg, False)
    top_settled(pg)
    pg.locator('.mm-pt[data-mm-flight$="|SOKOL"][data-mm-i="2"]').dispatch_event('click')
    settle(pg)
    b = board(pg)
    assert b['open'] and b['name'] == 'CAP OUEST' and b['label'][0].startswith('Point 2/') and 'diss' not in b['lines']
    assert [(x['act'], x['name']) for x in b['foot']] == [('nx', 'Prochain\xa0: WP1')]
    theatre2, sg = sample_flights('package_sokol_grach.json')
    assert b['lines']['mgrs'] == 'MGRS' + point_expect(pg, theatre2, sg[0]['points'][2])['mgrs']
    ring = pg.evaluate("[...document.querySelectorAll('.mm-pt')].filter(e => e.getAttribute('stroke') === '#ff3a1a').map(e => [e.getAttribute('data-mm-flight').split('|')[1], e.getAttribute('data-mm-i')])")
    assert ring == [['SOKOL', '2']]
    area, spot = free_area(pg), on_screen(pg, 'SOKOL', 2)              # the point is seen: in the part of the map that nothing covers
    assert area['left'] <= spot[0] <= area['right'] and area['top'] <= spot[1] <= area['bottom'], (spot, area)
    tap(pg, '#mm-band [data-mm=nx]')                                    # back to the next point
    assert board(pg)['name'] == 'WP1'
    set_open(pg, False)
    assert board(pg)['open'] is False and board(pg)['name'] == 'WP1'
    set_open(pg, True)
    pg.locator('.mm-pt[data-mm-flight$="|CAESAR"][data-mm-i="3"]').dispatch_event('click')
    assert board(pg)['name'] == 'IP' and board(pg)['label'][0] == 'Point 3/5'
    tap(pg, '#mm-band [data-mm=nx]')
    tap(pg, '#mm-band [data-mm=pass]')
    assert board(pg)['name'] == 'POLIS'
    # the next point is kept (flight and index), flight mode too
    assert json.loads(pg.evaluate("localStorage.getItem('mm_vol_v1')")) == {'format': 'mm-vol-v1', 'on': True, 'key': json.loads(pg.evaluate("localStorage.getItem('mm_mine_v2')"))['Syria'], 'i': 2}
    pg = reload(pg)
    pg.wait_for_selector('#mm-band .d3')
    assert pg.evaluate('document.body.classList.contains("mm-vol")')
    assert board(pg)['name'] == 'POLIS' and board(pg)['open'] is (w >= 720)
    # the screen: kept on while in flight mode, released on leaving, asked again when the page is back
    pg.wait_for_function('() => __wake.requests === 1')
    sent = pg.evaluate('__wake.requests')
    tap(pg, '#mm-vol')
    assert not pg.evaluate('document.body.classList.contains("mm-vol")') and pg.evaluate('__wake.sentinels.every(s => s.released)')
    assert pg.evaluate("getComputedStyle(document.getElementById('mm-band')).display") == 'none'
    assert pg.is_visible('.toolbar') and not pg.is_visible('#mm-envol')
    tap(pg, '#mm-vol')
    pg.wait_for_function('(n) => __wake.requests === n + 1', arg=sent)
    pg.evaluate("__wake.sentinels[__wake.sentinels.length - 1].release()")             # the system lets the screen go
    pg.wait_for_function("() => document.getElementById('mm-wake').textContent.trim() === 'ÉCRAN : VEILLE DU SYSTÈME'")
    n = pg.evaluate('__wake.requests')
    pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    pg.wait_for_function('(n) => __wake.requests === n + 1', arg=n)
    pg.wait_for_function("() => document.getElementById('mm-wake').textContent.trim() === 'ÉCRAN GARDÉ ALLUMÉ'")
    record('flight_mode_%dx%d' % (w, h), {'board_polis': polis, 'map': geo['map'], 'band': geo['band']})


def test_the_card_stays_inside_a_short_screen(pages):
    """A short screen held sideways, by night and by day: the board stays on the right of the map within the window, its inside scrolls, its head (with "Fold") and its foot stay,
    and a finger on "Fold" folds it. The tag "In flight" stays 8 px clear of the buttons at the top of the map (Read, Draw, Ruler), in both languages, and keeps "Leave" when there is room."""
    rect = """(s) => { const r = document.querySelector(s).getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right }; }"""
    for w, h in ((780, 360), (640, 360), (915, 412)):
        for day in (False, True):
            pg = pages(w, h, True, init=WAKE)
            open_files(pg, ['package_caesar.json'])
            tap(pg, '[data-mm=star]')
            tap(pg, '#mm-vol')
            pg.wait_for_selector('#mm-band .bd-d')                        # open from the start: the screen is wider than high
            if day:
                tap(pg, '#mm-dayb')
            for lang in ('fr', 'en'):
                pg.evaluate('l => setLang(l)', lang)
                settle(pg)
                tag, modes = pg.evaluate(rect, '#mm-envol'), pg.evaluate(rect, '#tapmode')
                assert tag['right'] <= modes['left'] - 8 + 0.01, (w, h, day, lang, tag, modes)
                if w >= 780:
                    assert pg.is_visible('#mm-envol .mm-envol-x > span'), (w, h, lang)
                check_places(pg, True)
            pg.evaluate("setLang('fr')")
            settle(pg)
            band, fo, foot = pg.evaluate(rect, '#mm-band'), pg.evaluate(rect, '#mm-band [data-mm=fo]'), pg.evaluate(rect, '#mm-band .bd-f')
            assert band['top'] >= -0.5 and band['bottom'] <= h + 0.5 and fo['top'] >= 0 and fo['right'] <= w and foot['bottom'] <= h + 0.5, (w, h, day, band, fo, foot)
            sc = pg.evaluate("""() => [...document.querySelectorAll('#mm-band *')].filter(e => /auto|scroll/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 1)
              .map(e => { e.scrollTop = e.scrollHeight; return e.scrollTop; })""")
            assert sc and max(sc) > 0, (w, h, day, sc)
            assert pg.evaluate(rect, '#mm-band [data-mm=fo]') == fo and pg.evaluate(rect, '#mm-band .bd-f') == foot
            tap(pg, '#mm-band [data-mm=fo]')
            assert board(pg)['open'] is False and pg.evaluate(rect, '#mm-band [data-mm=fo]')['top'] == fo['top']


def test_flight_mode_without_wake_lock(pages):
    pg = pages(1280, 800, False, init="Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: undefined });")
    open_files(pg, ['package_caesar.json'])
    tap(pg, '[data-mm=star]')
    tap(pg, '#mm-vol')
    pg.wait_for_function("() => document.getElementById('mm-wake').textContent.trim() === 'ÉCRAN : VEILLE DU SYSTÈME'")
    assert pg.evaluate('document.body.classList.contains("mm-vol")')


def test_flight_mode_hidden_flight_still_drawn(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json'])
    tap(pg, '[data-mm=star]')
    tap(pg, '[data-mm=eye]')
    assert traces(pg) == []
    tap(pg, '#mm-vol')
    assert len(traces(pg)) == 1


def test_no_flight_left_flight_mode_opens_without_one(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json'])
    tap(pg, '[data-mm=star]')
    tap(pg, '#mm-vol')
    pg.evaluate("document.body.classList.contains('mm-vol')")
    # the panel is hidden in flight mode: leave it, remove from the list, come back
    tap(pg, '#mm-vol')
    tap_confirm(pg, '[data-mm=remove]')
    assert not pg.evaluate('document.body.classList.contains("mm-vol")')
    tap(pg, '#mm-vol')                                                  # no package, no star: the mode opens all the same
    assert pg.evaluate('document.body.classList.contains("mm-vol")')
    settle(pg)
    check_no_board(pg)


# ---------------------------------------------------------------- the two languages

def test_language(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json', 'layer_zones.cf'])
    tap(pg, '[data-mm=star]')
    tap(pg, '#mm-vol')
    fr = {'sub': pg.text_content('.tb-brand-sub'), 'sec': pg.text_content('#mm-sec-pk .mm-sec-h').strip(), 'vol': pg.text_content('#mm-vol').strip(), 'geo': board(pg)['lines']['geo'][:13]}
    assert fr['sub'] == 'CARTE DE LA MISSION' and fr['sec'].startswith('01 Paquets') and fr['geo'] == 'Géographiques' and fr['vol'].endswith('Vol')
    said = "[document.getElementById('mm-band').getAttribute('aria-label'), document.querySelector('#mm-band .rw.ps .vh').textContent]"
    assert board(pg)['label'] == ['Prochain 1/5', '· 30 m sol'] and [x['text'] for x in board(pg)['foot']] == ['Précédent', 'WP1 passé']
    assert pg.evaluate(said) == ['Planchette de vol', 'Passé']
    pg.evaluate("setLang('en')")                                  # the Route Planner's own function: the panel and the board follow
    assert pg.evaluate('CURRENT_LANG') == 'en'
    assert pg.text_content('.tb-brand-sub') == 'THE MISSION MAP' and pg.text_content('.tb-brand-main') == 'MISSION MAP'
    assert board(pg)['label'] == ['Next 1/5', '· 30 m AGL'] and [x['text'] for x in board(pg)['foot']] == ['Previous', 'WP1 passed']
    assert pg.evaluate(said) == ['Flight board', 'Passed']
    assert board(pg)['lines']['geo'].startswith('Lat / long') and [f[0] for f in board(pg)['figs']] == ['true hdg', 'Distance', 'T+']
    tap(pg, '#mm-vol')                                           # leave flight mode: the panel in English
    assert pg.text_content('#mm-sec-pk .mm-sec-h').strip().startswith('01 Packages') and pg.text_content('#mm-sec-ly .mm-sec-h').strip().startswith('02 Layers')
    assert pg.text_content('[data-mm=import]').strip() == '+ Open a package or a layer'
    assert pg.get_attribute('#mm-vol', 'title') == 'Flight mode'
    assert 'Read-only' in pg.text_content('.mm-note')
    pg.evaluate("window.__r = null")
    open_files(pg, ['package_grom_caucasus.json'])
    assert toast(pg) == 'Map moved to Caucasus.'
    tap(pg, '#btn-lang')                                         # and the flag of the bar, back to French
    assert pg.text_content('.tb-brand-sub') == 'CARTE DE LA MISSION' and pg.text_content('#mm-sec-pk .mm-sec-h').strip().startswith('01 Paquets')


def test_english_by_default_in_an_english_browser(pages):
    pg = pages(1280, 800, False, lang='en-US')
    assert pg.text_content('.tb-brand-sub') == 'THE MISSION MAP' and pg.text_content('#mm-sec-pk .mm-sec-h').strip().startswith('01 Packages')


def test_flight_mode_on_a_phone_without_base_map(pages):
    """At night on a phone, the tag of the base map that cannot be reached (the tests cut the network) and the "i" of the credits are red, the tag clear of "Screen kept on";
    the list of themes holds four, in the list of the bar and in the one of its ... menu, in both languages."""
    pg = pages(412, 915, True)
    themes = "[...document.getElementById('theme').options].map(o => o.value)"
    four = ['cw-nato', 'cw-soviet', 'modern-nato', 'modern-east']
    assert pg.evaluate(themes) == four
    tap(pg, '#tb-more-btn')
    pg.locator('.tb-more-panel .tbm-opt', has_text='Cold War').click()
    assert pg.locator('.tbm-panel [role=option]').count() == 4
    pg.keyboard.press('Escape')
    tap(pg, '#mm-vol')
    pg.wait_for_selector('#fallback.show')
    assert pg.evaluate("['#fallback .fb-m', '.rp-info'].map(s => getComputedStyle(document.querySelector(s)).color)") == ['rgb(216, 74, 44)'] * 2
    for lang in ('fr', 'en'):
        pg.evaluate('l => setLang(l)', lang)
        assert pg.evaluate(themes) == four
        tag, wake = pg.evaluate("['#fallback', '#mm-wake'].map(s => document.querySelector(s).getBoundingClientRect().toJSON())")
        assert tag['width'] > 0 and wake['width'] > 0
        assert max(wake['top'] - tag['bottom'], tag['top'] - wake['bottom'], wake['left'] - tag['right'], tag['left'] - wake['right']) >= 8, (lang, tag, wake)


def test_the_card_starts_closed_on_a_phone_and_the_screen_state_fades(pages):
    pg = pages(412, 915, True, init=WAKE)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    wake = "(() => { const e = document.getElementById('mm-wake'); return [e.textContent, e.getAttribute('role'), getComputedStyle(e).opacity, getComputedStyle(e).display]; })()"
    pg.wait_for_function('() => __wake.requests === 1')
    assert board(pg)['open'] is False and board(pg)['name'] == 'WP1'
    assert pg.evaluate(wake) == ['ÉCRAN GARDÉ ALLUMÉ', 'status', '1', 'block']
    tap(pg, '#mm-band [data-mm=fo]')
    assert board(pg)['open'] and board(pg)['lines']['mgrs'].startswith('MGRS')
    tap(pg, '#mm-band [data-mm=pass]')                                    # kept open from one point to the next, and when the window turns and turns back
    resized(pg, 915, 412)
    resized(pg, 412, 915)
    assert board(pg)['open'] and board(pg)['name'] == 'POLIS'
    pg.wait_for_function("() => getComputedStyle(document.getElementById('mm-wake')).opacity === '0'", timeout=8000)
    pg.evaluate("setLang('en')")                                          # another language does not bring it back
    assert pg.evaluate(wake) == ['SCREEN KEPT ON', 'status', '0', 'block']
    pg.evaluate("__wake.sentinels[0].release()")                          # the system lets the screen go: this one stays
    pg.wait_for_timeout(4500)
    assert pg.evaluate(wake) == ['SCREEN: SYSTEM SLEEP', 'status', '1', 'block']
    pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    pg.wait_for_function("() => document.getElementById('mm-wake').textContent === 'SCREEN KEPT ON'")
    assert pg.evaluate(wake)[2] == '1'


@pytest.mark.parametrize('size', [(412, 915, True), (1280, 800, False)], ids=['412x915', '1280x800'])
def test_the_map_ends_at_the_strip_and_my_flight_is_on_top(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    def meets():
        settle(pg)
        check_places(pg, w > h)                                           # at the bottom of an upright screen, on the right of a wide one

    open_files(pg, PACKAGES)
    tap(pg, '#mm-vol')
    settle(pg)
    check_no_board(pg)                                                    # no flight chosen: no board, the whole screen
    tap(pg, '#mm-vol')
    tap(pg, row('CAESAR') + ' [data-mm=star]')                            # CAESAR is opened before SOKOL
    tap(pg, '#mm-vol')
    meets()
    last = """(() => ['.mm-halo', '.mm-trace', '.mm-pt', '.leaflet-tooltip.mm-lbl'].map(s => { const all = [...document.querySelectorAll(s)];
      const mine = e => (e.getAttribute('data-mm-flight') || (e.textContent.includes('CAESAR') ? '|CAESAR' : '')).endsWith('|CAESAR');
      const i = all.findIndex(mine); return i >= 0 && all.slice(i).every(e => mine(e) || s.includes('lbl')); }))()"""
    assert pg.evaluate(last) == [True] * 4
    tap(pg, '#mm-vol')                                                    # outside flight mode, every flight labelled: mine is drawn after the others
    assert pg.evaluate("(() => { const a = [...document.querySelectorAll('.leaflet-tooltip.mm-lbl.mk-dep')]; return a[a.length - 1].textContent; })()").count('CAESAR') == 1


# ---------------------------------------------------------------- storage that is full or missing

def test_storage_full_is_told_once(pages):
    init = """(() => { const set = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) {
      if (String(k).indexOf('mm_') === 0 || String(k).indexOf('mm.mm_') === 0) throw new DOMException('full', 'QuotaExceededError'); return set.call(this, k, v); }; })();"""
    pg = pages(1280, 800, False, init=init)
    pg.evaluate(_banc.SPY_TOAST)
    open_files(pg, ['package_caesar.json'])
    open_files(pg, ['package_sokol_grach.json'])
    assert [f['name'] for f in flights(pg)] == ['CAESAR', 'SOKOL', 'GRACH'] and len(traces(pg)) == 3
    warn = [m for m in pg.evaluate('__t') if m.startswith('Stockage plein ou absent')]
    assert len(warn) == 1


def test_storage_absent(pages):
    init = "Object.defineProperty(window, 'localStorage', { configurable: true, get() { throw new DOMException('denied', 'SecurityError'); } });"
    pg = pages(1280, 800, False, init=init)
    pg.evaluate(_banc.SPY_TOAST)
    open_files(pg, ['package_caesar.json'])
    assert [f['name'] for f in flights(pg)] == ['CAESAR'] and len(traces(pg)) == 1
    assert len([m for m in pg.evaluate('__t') if m.startswith('Stockage plein ou absent')]) == 1


# ---------------------------------------------------------------- the page next to the profile alone

def test_nothing_the_profile_alone_does_not_do(pages, browser, tmp_path):
    """Opened alone, the page of the profile (without mm/) gives the console errors and the external requests the page of Mission Map may give: no more."""
    base = tmp_path / 'base.html'
    _banc.build_page(base)
    p0 = _banc.new_page(browser, 1280, 800, False, url=base.as_uri(), mm=False)
    p0.wait_for_timeout(800)
    assert p0.evaluate("typeof MM_BUILD") == 'undefined' and p0.query_selector('#mm-panel') is None          # no mm/ in that one
    base_errors, base_hosts = list(p0.mm_errors), {re.match(r'https?://[^/]+', u).group(0) for u in p0.mm_blocked}
    p0.context.close()
    pg = pages(1280, 800, False)
    open_files(pg, FIVE)
    tap(pg, '[data-mm=star]')
    tap(pg, '#mm-vol')
    tap(pg, '#mm-vol')
    tap(pg, '#btn-lang')          # the language is changed out of flight mode, where its button is
    tap(pg, '#mm-vol')
    hosts = {re.match(r'https?://[^/]+', u).group(0) for u in pg.mm_blocked}
    assert set(pg.mm_errors) <= set(base_errors) and hosts <= base_hosts
    record('console', {'profile_alone': base_errors, 'mission_map': pg.mm_errors, 'hosts_profile_alone': sorted(base_hosts), 'hosts_mission_map': sorted(hosts)})


# ---------------------------------------------------------------- what the second pass adds

def test_the_card_heading_follows_the_variation(pages):
    """'mag. hdg' and the variation only when the Route Planner really computes one; a magnetic setting with no variation typed gives the true heading."""
    pg = pages(1280, 800, False, init=WAKE)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')

    def card():
        tap(pg, '#mm-band [data-mm=prev]')
        tap(pg, '#mm-band [data-mm=pass]')
        b = board(pg)
        return b['figs'][0][0], b['lines'].get('var')
    tap(pg, '#mm-band [data-mm=pass]')
    b = board(pg)
    assert (b['figs'][0][0], b['lines'].get('var')) == ('cap vrai', None)          # the default: true heading
    pg.evaluate("Object.assign(RPMM.state().navDisplay, { ref: 'mag', mode: 'calc' })")
    head, var = card()
    assert head == 'cap mag.' and re.fullmatch(r'Déclinaison[+−]\d+,\d°', var), var
    dv = pg.evaluate("RPMM.declAt({ lat: 35, lon: 32 }, RPMM.navYear())")
    assert dv is not None
    pg.evaluate("Object.assign(RPMM.state().navDisplay, { ref: 'mag', mode: 'manual', decl: '' })")      # magnetic asked, no variation typed
    assert pg.evaluate("RPMM.declAt({ lat: 35, lon: 32 }, RPMM.navYear())") is None
    assert card() == ('cap vrai', None)
    pg.evaluate("Object.assign(RPMM.state().navDisplay, { ref: 'mag', mode: 'manual', decl: '5' })")      # typed: the variation of the board is the one typed
    assert card() == ('cap mag.', 'Déclinaison+5,0°')


def test_a_zip_without_package_or_layer(pages, tmp_path):
    pg = pages(1280, 800, False)
    make_zip(tmp_path / 'nothing.zip', 'readme.txt', 'neither a package nor a layer')
    open_files(pg, [tmp_path / 'nothing.zip'])
    assert toast(pg) == 'Fichier illisible : nothing.zip.' and flights(pg) == [] and pg.evaluate('CF_LAYERS.length') == 0


def test_replace_refused_and_its_state_after_a_reload(pages, tmp_path):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json', 'package_sokol_grach.json'])
    tap(pg, row('GRACH') + ' [data-mm=star]')
    tap(pg, row('SOKOL') + ' [data-mm=eye]')
    caesar_pk = '[data-mm-pk]:has([data-mm-fl$="|CAESAR"])'
    sokol_pk = '[data-mm-pk]:has([data-mm-fl$="|SOKOL"])'
    before = flights(pg)

    def replace_with(sel, path):
        with pg.expect_file_chooser() as fc:
            tap(pg, sel + ' [data-mm=replace]')
        fc.value.set_files([str(path if Path(str(path)).is_absolute() else SAMPLES / path)])
        wait_idle(pg)
        return toast(pg)
    assert replace_with(caesar_pk, 'layer_zones.cf') == 'Remplacer attend un paquet de vol.'          # a layer is no package
    assert flights(pg) == before and pg.evaluate('CF_LAYERS.length') == 0
    assert replace_with(caesar_pk, 'package_caesar.json') == 'Ce paquet est déjà ouvert.'              # the same content
    assert flights(pg) == before
    d = json.loads((SAMPLES / 'package_sokol_grach.json').read_text(encoding='utf-8'))
    d['flights'][0]['route']['points']['3']['x'] += 20000
    (tmp_path / 'sg2.json').write_text(json.dumps(d), encoding='utf-8')
    replace_with(sokol_pk, tmp_path / 'sg2.json')
    done = flights(pg)
    assert done != before and [f['name'] for f in done] == ['CAESAR', 'SOKOL', 'GRACH']
    pg2 = reload(pg)
    again = flights(pg2)
    assert [(f['name'], f['meta'], f['color'], f['mine'], f['hidden']) for f in again] == [(f['name'], f['meta'], f['color'], f['mine'], f['hidden']) for f in done]
    assert [t['flight'].split('|')[1] for t in traces(pg2)] == ['CAESAR', 'GRACH']
    pg2.context.close()


def test_recentring_on_a_wide_screen(pages):
    """A large screen recentres too: after each point passed the leg stands in the middle of the free part of the map, at the zoom it had when the leg holds there; otherwise the map zooms
    out by the smallest step that makes it hold. It never zooms in by itself."""
    pg = pages(1280, 800, False, init=WAKE)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    top_settled(pg)
    view = '[map.getCenter().lat, map.getCenter().lng, map.getZoom()]'
    pg.evaluate("map.setView(map.getCenter(), 9, { animate: false })")
    seen = [pg.evaluate(view)]
    for i in (2, 3):
        tap(pg, '#mm-band [data-mm=pass]')
        settle(pg)
        seen.append(pg.evaluate(view))
        assert_centred(pg, 'CAESAR', i)
    assert [v[2] for v in seen] == [9, 9, 9], seen
    assert seen[1][:2] != seen[0][:2] and seen[2][:2] != seen[1][:2], seen
    # closer than the leg holds: "Previous", a point of the list, "Next: …" and "passed" zoom out to it, by the smallest step; a shorter leg is then left at that zoom
    ends = lambda i: [on_screen(pg, 'CAESAR', i - 1), on_screen(pg, 'CAESAR', i)]          # noqa: E731

    def held(i):
        a, (p, c) = free_area(pg), ends(i)
        for x, y in (p, c):
            assert a['left'] <= x <= a['right'] and a['top'] <= y <= a['bottom'], (i, p, c, a)
        return abs(p[0] - c[0]) * 2 > a['right'] - a['left'] - 32 or abs(p[1] - c[1]) * 2 > a['bottom'] - a['top'] - 32       # one step closer it would not hold
    out = []
    for act, i in (('[data-mm=prev]', 2), ('button.rw[data-i="1"]', 1), ('[data-mm=nx]', 2), ('[data-mm=pass]', 3)):
        pg.evaluate("map.setView(map.getCenter(), 13, { animate: false })")
        tap(pg, '#mm-band ' + act)
        settle(pg)
        z = pg.evaluate('map.getZoom()')
        assert z < 13 and held(i), (act, z)
        assert_centred(pg, 'CAESAR', i)
        out.append(z)
    pg.evaluate("map.setView(map.getCenter(), 8, { animate: false })")
    for act, i in (('[data-mm=prev]', 2), ('[data-mm=pass]', 3)):          # every leg holds from far: the zoom stays
        tap(pg, '#mm-band ' + act)
        settle(pg)
        assert pg.evaluate('map.getZoom()') == 8, act
        assert_centred(pg, 'CAESAR', i)
    record('recentre_1280x800', {'views': seen, 'zoomed_out_to': out})


def test_a_theatre_without_projection_is_refused(pages, tmp_path):
    pg = pages(1280, 800, False)
    names = ['Iraq', 'MarianaIslandsWWII']
    known = pg.evaluate("(names) => names.map(t => [t, THEATRES.some(x => x.id === t), dissTheatreOk(t)])", names)
    assert [k for k in known if k[1] and k[2]] == [], known                 # none of them has a projection
    for n in names:
        p = tmp_path / ('%s.json' % n)
        p.write_text(json.dumps(pkg('x', [fl_json('A', GOOD)], theatre=n)), encoding='utf-8')
        open_files(pg, [p])
        assert toast(pg) == '%s.json : théâtre inconnu ou sans projection DCS (%s).' % (n, n) and flights(pg) == [], n
    # Afghanistan has its projection (Mission Plan 2.3.0): its package opens, without the refusal, and its flight is listed
    assert pg.evaluate("[THEATRES.some(x => x.id === 'Afghanistan'), dissTheatreOk('Afghanistan')]") == [True, True]
    p = tmp_path / 'Afghanistan.json'
    p.write_text(json.dumps(pkg('x', [fl_json('A', GOOD)], theatre='Afghanistan')), encoding='utf-8')
    open_files(pg, [p])
    assert 'sans projection' not in toast(pg) and len(flights(pg)) == 1


def test_a_point_that_does_not_project_is_left_out(pages, tmp_path):
    pg = pages(1280, 800, False)
    far = pg.evaluate("(() => { const c = dcsToLl('Syria', 1e300, 1e300); return [c.lat, c.lon]; })()")
    bad = {'x': 1e300, 'y': 1e300}
    if all(isinstance(v, (int, float)) and math.isfinite(v) for v in far):
        pytest.skip('this value projects here: %r' % far)
    p = tmp_path / 'p.json'
    p.write_text(json.dumps(pkg('x', [fl_json('AAA', [GOOD[0], bad, GOOD[1], GOOD[2]]), fl_json('BBB', [GOOD[0], bad])])), encoding='utf-8')
    open_files(pg, [p])
    fl = flights(pg)
    assert [f['name'] for f in fl] == ['AAA', 'BBB'] and fl[1]['noRoute'] and not fl[0]['noRoute']               # BBB has only one readable point left
    tap(pg, row('AAA') + ' [data-mm=pts]')
    assert pg.eval_on_selector_all('.mm-pts tr td:nth-child(2)', 'e => e.map(x => x.textContent)') == ['P0', 'P2', 'P3']
    assert pg.evaluate('document.querySelectorAll(".mm-pts tr").length') == 4          # the header and three points
    assert len(traces(pg)) == 1
    # the same package as the storage kept it
    pg.evaluate("""() => { const o = JSON.parse(localStorage.getItem('mm_packages_v1')); o.packages[0].flights[0].points.splice(1, 0, { name: 'X', x: 1e300, y: 1e300, alt: 0, altType: 'BARO', speed: 0 });
      localStorage.setItem('mm_packages_v1', JSON.stringify(o)); }""")
    pg2 = reload(pg)
    assert [f['name'] for f in flights(pg2)] == ['AAA', 'BBB'] and len(traces(pg2)) == 1
    assert pg2.evaluate('document.querySelectorAll("[data-mm-pk]").length') == 1 and pg2.mm_errors == []
    pg2.context.close()


def test_a_point_of_a_route_takes_the_ruler_outside_flight_mode(pages):
    """Outside flight mode the points of a trace let the touch through to the ruler of the Route Planner; in flight mode they answer it."""
    pg = pages(412, 915, True, init=WAKE)
    open_files(pg, ['package_caesar.json'])
    assert pg.evaluate('document.querySelectorAll(".mm-pt.leaflet-interactive").length') == 0
    tap(pg, '#tapmode .tb-btn[data-tap="ruler"]')
    assert pg.evaluate('tapMode') == 'ruler'
    xy = pg.evaluate("(() => { const mk = [...document.querySelectorAll('.mm-pt')][2].getBoundingClientRect(); return [mk.left + mk.width / 2, mk.top + mk.height / 2]; })()")
    pg.touchscreen.tap(xy[0], xy[1])
    pg.wait_for_function('() => RL.pts.length === 1')
    tap(pg, '#tapmode .tb-btn[data-tap="read"]')
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.querySelectorAll(".mm-pt.leaflet-interactive").length') > 0


def test_the_storage_warning_is_not_covered(pages, tmp_path):
    """The warning joins the other messages of the same opening, and is counted as said only once it was shown."""
    init = """(() => { const set = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) {
      if (String(k).indexOf('mm_') === 0 || String(k).indexOf('mm.mm_') === 0) throw new DOMException('full', 'QuotaExceededError'); return set.call(this, k, v); }; })();"""
    pg = pages(1280, 800, False, init=init)
    pg.evaluate(_banc.SPY_TOAST)
    (tmp_path / 'bad.json').write_text('not json', encoding='utf-8')
    open_files(pg, ['package_caesar.json', tmp_path / 'bad.json'])
    shown = [m for m in pg.evaluate('__t') if m != 'null']                      # the Route Planner also calls showToast to clear it
    assert len(shown) == 1 and 'bad.json' in shown[0] and 'Stockage plein ou absent' in shown[0], shown
    open_files(pg, ['package_sokol_grach.json'])
    assert len([m for m in pg.evaluate('__t') if m != 'null']) == 1            # said once only


def test_the_contract_is_checked(pages, tmp_path):
    """mm.js starts from contract 2 on: with an earlier one the page tells it and nothing else of Mission Map is there."""
    page = tmp_path / 'other.html'
    html = DIST.read_text(encoding='utf-8')
    assert html.count('contract: 2,') == 1
    page.write_text(html.replace('contract: 2,', 'contract: 1,'), encoding='utf-8')
    pg = pages(1280, 800, False, url=page.as_uri(), mm=False)
    pg.wait_for_function("() => document.getElementById('toast') && document.getElementById('toast').textContent.indexOf('contract') >= 0", timeout=15000)
    assert pg.query_selector('#mm-panel') is None and pg.query_selector('#mm-vol') is None


def test_a_package_that_throws_when_drawn_does_not_break_the_page(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json'])
    pg.evaluate("window.__L = L.circleMarker; L.circleMarker = function () { throw new Error('boom'); }; 0")
    tap(pg, row('CAESAR') + ' [data-mm=eye]')                                  # the drawing is done again and fails inside
    tap(pg, row('CAESAR') + ' [data-mm=eye]')
    pg.evaluate("L.circleMarker = window.__L; 0")
    tap(pg, row('CAESAR') + ' [data-mm=eye]')
    tap(pg, row('CAESAR') + ' [data-mm=eye]')
    assert len(traces(pg)) == 1 and len(flights(pg)) == 1


def test_the_layer_remove_button_looks_like_the_package_one(pages, size):
    """Remove of an open layer, at rest and armed: inside its row, its text inside the button, the font of Remove of a package."""
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json', 'layer_zones.cf'])
    _banc.open_legend(pg, manage=True)          # Remove is under "Manage"
    measure = """() => { const b = document.querySelector('.mm-ly-rm'), row = b.closest('.mm-pk'), r = b.getBoundingClientRect(), q = row.getBoundingClientRect(), pn = document.getElementById('mm-panel').getBoundingClientRect();
      const ref = document.querySelector('.mm-pk-act button'), cs = getComputedStyle(b), cr = getComputedStyle(ref);
      return { text: b.textContent.trim(), left: r.left, right: r.right, width: r.width, height: r.height, rowLeft: q.left, rowRight: q.right, panelRight: pn.right,
        scroll: b.scrollWidth, client: b.clientWidth, font: cs.fontSize, refFont: cr.fontSize, weight: cs.fontWeight, refWeight: cr.fontWeight, refHeight: ref.getBoundingClientRect().height }; }"""
    got = {}
    for state in ('rest', 'armed'):
        if state == 'armed':
            tap(pg, '.mm-ly-rm')
        m = pg.evaluate(measure)
        got[state] = m
        assert m['text'] == ('Confirmer' if state == 'armed' else 'Retirer'), m
        assert m['left'] >= m['rowLeft'] - 0.5 and m['right'] <= m['rowRight'] + 0.5 and m['right'] <= m['panelRight'] + 0.5, m
        assert m['scroll'] <= m['client'] and m['height'] >= 44 and m['width'] >= 44, m
        assert m['font'] == m['refFont'] and m['weight'] == m['refWeight'], m
    record('layer_remove_%dx%d' % (w, h), got)


# ---------------------------------------------------------------- the marks of the flights: colour, pattern, letter; the night

def ten_flights(tmp_path):
    """A package of ten flights F0 to F9 that leave from the same point, two by two with the same first leg."""
    d = json.loads((SAMPLES / 'package_caesar.json').read_text(encoding='utf-8'))
    base = d['flights'][0]
    d['flights'] = []
    for k in range(10):
        f = json.loads(json.dumps(base))
        f['groupName'] = 'F%d' % k
        for n, q in f['route']['points'].items():
            if n != min(f['route']['points'], key=int):
                q['x'] += 9000 * (k // 2)
                q['y'] += 4000 * (k // 2)
        d['flights'].append(f)
    p = tmp_path / 'ten.json'
    p.write_text(json.dumps(d), encoding='utf-8')
    return p


def overlaps(pg, sel, gap):
    """The pairs of elements of sel that are less than gap px apart."""
    return pg.evaluate("""([sel, gap]) => { const r = [...document.querySelectorAll(sel)].map(e => e.getBoundingClientRect()), out = [];
      r.forEach((a, i) => r.forEach((b, j) => { if (j > i && a.left < b.right + gap && b.left < a.right + gap && a.top < b.bottom + gap && b.top < a.bottom + gap) out.push([i, j]); }));
      return { n: r.length, close: out }; }""", [sel, gap])


def test_marks_of_ten_flights(pages, size, tmp_path):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, [ten_flights(tmp_path)])
    want = pg.evaluate("Array.from({ length: 10 }, (_, k) => routeMark(k))")
    assert [[t['stroke'], t['dash']] for t in traces(pg)] == [[m['color'], m['dash']] for m in want]
    letters = [m['letter'] for m in want]
    in_panel = "[...document.querySelectorAll('[data-mm-fl] .mm-sw')].map(e => e.textContent)"
    in_labels = "[...document.querySelectorAll('.mm-lbl.mk-dep')].map(e => [e.querySelector('.mk-in').textContent, e.childNodes[1].textContent.split(' · ')[0]])"
    assert pg.evaluate(in_panel) == letters
    assert pg.evaluate(in_labels) == [[c, 'F%d' % k] for k, c in enumerate(letters)]
    for z in (6, 9, 13):                                                     # one under the other, whatever the zoom
        pg.evaluate('z => map.setView(dcsToLl("Syria", -35775.78, -268903.87), z, { animate: false })', z)
        got = overlaps(pg, '.mm-lbl.mk-dep', 2)
        assert got == {'n': 10, 'close': []}, (z, got)
    # a hidden flight keeps its letter: the others do not move up
    tap(pg, row('F1') + ' [data-mm=eye]')
    assert [c for c, _ in pg.evaluate(in_labels)] == letters[:1] + letters[2:]
    tap(pg, row('F1') + ' [data-mm=eye]')
    # flight mode: my label, and a letter square at the departure of each of the others
    tap(pg, row('F2') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert pg.evaluate("[...document.querySelectorAll('.mk-sq')].map(e => e.textContent)") == letters[:2] + letters[3:]
    for z in (6, 9, 13):
        pg.evaluate('z => map.setZoom(z, { animate: false })', z)
        got = overlaps(pg, '.mk-sq', 2)
        assert got == {'n': 9, 'close': []}, (z, got)
        assert overlaps(pg, '.mk-sq, .mm-lbl.mk-dep', 2) == {'n': 10, 'close': []}, z
    record('marks_%dx%d' % (w, h), {'letters': letters, 'marks': want})


# ---------------------------------------------------------------- the labels of the points, the search on a narrow screen

# every label of a point: its text, whether it is shown, mine (it carries the times), its box in the map, whether its point is 60 px or more inside the map
LABELS = """() => { const size = map.getSize(), box = map.getContainer().getBoundingClientRect(), out = [];
  map.eachLayer(l => { const e = l instanceof L.Tooltip && l.getElement();
    if (!e || !e.classList.contains('mm-lbl')) return;
    const r = e.getBoundingClientRect(), p = map.latLngToContainerPoint(l.getLatLng());
    out.push({ t: e.textContent, mine: !!e.querySelector('em'), shown: getComputedStyle(e).visibility !== 'hidden', r: [r.left - box.left, r.top - box.top, r.right - box.left, r.bottom - box.top],
      far: p.x >= 60 && p.y >= 60 && p.x <= size.x - 60 && p.y <= size.y - 60 }); });
  return { w: size.x, h: size.y, labels: out }; }"""


def check_labels(pg, where):
    """No shown label over another; whole in the map when its point is well inside; all of mine shown."""
    got = pg.evaluate(LABELS)
    w, h = got['w'], got['h']
    seen = [a for a in got['labels'] if a['shown'] and a['r'][2] > 0 and a['r'][3] > 0 and a['r'][0] < w and a['r'][1] < h]
    over = [(a['t'], b['t']) for i, a in enumerate(seen) for b in seen[i + 1:]
            if a['r'][0] < b['r'][2] and b['r'][0] < a['r'][2] and a['r'][1] < b['r'][3] and b['r'][1] < a['r'][3]]
    assert not over, (where, over)
    out = [a for a in got['labels'] if a['shown'] and a['far'] and not (a['r'][0] >= 0 and a['r'][1] >= 0 and a['r'][2] <= w and a['r'][3] <= h)]
    assert not out, (where, out, w, h)
    assert [a for a in got['labels'] if a['mine']] and all(a['shown'] for a in got['labels'] if a['mine']), (where, got['labels'])
    return got['labels']


def test_the_labels_of_the_points_keep_clear_of_each_other(pages, size, tmp_path):
    w, h, touch = size
    pg = pages(w, h, touch)
    d = json.loads((SAMPLES / 'package_caesar.json').read_text(encoding='utf-8'))
    points = d['flights'][0]['route']['points']
    points[sorted(points, key=int)[1]]['name'] = 'ABCDEFGHIJKLMNOPQRST'
    long_name = tmp_path / 'long.json'
    long_name.write_text(json.dumps(d), encoding='utf-8')
    open_files(pg, [long_name, 'package_sokol_grach.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    counts = {}
    for vol in (False, True):
        if vol:
            tap(pg, '#mm-vol')
        settle(pg)
        zoom, centre = pg.evaluate('map.getZoom()'), pg.evaluate('map.getCenter()')
        for z in (zoom - 1, zoom, zoom + 2):
            view = 'a => map.setView(a[0], a[1], { animate: false })'
            pg.evaluate(view, [centre, z])
            first = check_labels(pg, (vol, z))
            pg.evaluate(view, [centre, z + 1])
            pg.evaluate(view, [centre, z])
            places = lambda labels: [(a['t'], a['shown'], a['r'] if a['shown'] else None) for a in labels]
            assert places(pg.evaluate(LABELS)['labels']) == places(first), (vol, z)          # the same view, the same places
            texts = [a['t'] for a in first]
            assert any('ABCDEFGHIJKLMNO…' in t for t in texts) and not any('ABCDEFGHIJKLMNOP' in t for t in texts), texts
            counts['%s %d' % ('flight' if vol else 'ground', z)] = [sum(a['shown'] for a in first), len(first)]
        pg.evaluate('a => map.setView(a[0], a[1], { animate: false })', [centre, zoom])
    record('labels_%dx%d' % (w, h), counts)


def test_the_search_opens_clear_of_the_modes(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json'])
    press(pg, '.rp-search-btn')
    pg.wait_for_selector('#sr-panel', state='visible')
    pg.fill('#sr-in', 'pa')
    settle(pg)
    boxes = pg.evaluate("['#sr-in', '#sr-x', '#tapmode'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
    tm = boxes[2]
    for a in boxes[:2]:
        assert a[2] > a[0] and a[0] >= 0 and a[2] <= w, boxes
        assert not (a[0] < tm[2] and tm[0] < a[2] and a[1] < tm[3] and tm[1] < a[3]), boxes


def my_look(pg):
    """My flight (CAESAR) and another (SOKOL): the trace, the casing and the points as drawn, and the letters."""
    return pg.evaluate("""() => Object.fromEntries(['CAESAR', 'SOKOL'].map(n => {
      const of = c => [...document.querySelectorAll(c)].find(e => (e.getAttribute('data-mm-flight') || '').endsWith('|' + n));
      const line = e => [e.getAttribute('stroke'), Number(e.getAttribute('stroke-width')), Number(e.getAttribute('stroke-opacity')), e.getAttribute('stroke-dasharray'),
        e.getAttribute('stroke-linecap'), e.getAttribute('stroke-linejoin')];
      const pt = of('.mm-pt');
      return [n, { trace: line(of('.mm-trace')), casing: line(of('.mm-halo')), point: [pt.getAttribute('fill'), pt.getAttribute('stroke')] }]; }))""")


def test_my_flight_by_day_and_at_night(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch, seed={'mm.mm_colors_v1': 'left by an earlier version'})
    open_files(pg, PACKAGES)
    tap(pg, row('CAESAR') + ' [data-mm=star]')

    def look(mine, other, edge):
        return {'CAESAR': {'trace': [mine, 4, 1, None, 'butt', 'round'], 'casing': [edge, 8, 1, None, 'butt', 'round'], 'point': [mine, edge]},
                'SOKOL': {'trace': [other, 2.5, 1, MARKS[1][1], 'butt', 'round'], 'casing': [edge, 6.5, 0.85, None, 'butt', 'round'], 'point': [other, edge]}}
    day, night = look('#1a1a1a', MARKS[1][0], '#f4ecd8'), look('#ff3a1a', '#b8462a', '#0d0806')
    assert my_look(pg) == day
    tap(pg, '#mm-vol')                                                       # entering flight mode redraws at once
    assert my_look(pg) == night
    if w < 720:
        tap(pg, '#mm-band [data-mm=fo]')
    card = "[(e => [e.textContent, e.style.backgroundColor, e.style.color])(document.querySelector('#mm-band .bd-h .mm-sw')), document.querySelector('#mm-band .bd-h .mk-line').getAttribute('stroke')]"
    square = "(e => [e.textContent, e.style.backgroundColor, e.style.color])(document.querySelector('.mk-sq'))"
    assert pg.evaluate(card) == [['A', rgb('#ff3a1a'), rgb('#0d0806')], '#ff3a1a']
    assert pg.evaluate(square) == ['B', rgb('#b8462a'), rgb('#0d0806')]
    # at night the current leg (casing, wide line, dark dashes) lies over my trace and under my points, the ring above; no halo
    order = """sel => { const all = [...document.querySelectorAll('.leaflet-overlay-pane path')]; return sel.map(s => all.indexOf(document.querySelector(s))); }"""
    casing, trace, point = ['.mm-halo[data-mm-flight$="|CAESAR"]', '.mm-trace[data-mm-flight$="|CAESAR"]', '.mm-pt[data-mm-flight$="|CAESAR"]']
    at = pg.evaluate(order, [casing, trace, '.mm-leg-casing', '.mm-leg-wide', '.mm-leg', point, '.mm-next-ring'])
    assert at == sorted(at) and at[0] >= 0 and pg.evaluate('document.querySelectorAll(".mm-leg-halo").length') == 0, at
    tap(pg, '#mm-dayb')                                        # the day button redraws the map and the card
    assert my_look(pg) == day
    assert pg.evaluate(card) == [['A', rgb('#1a1a1a'), rgb('#f4ecd8')], '#1a1a1a']
    assert pg.evaluate(square) == ['B', rgb(MARKS[1][0]), rgb('#f4ecd8')]
    # by day the leg is unchanged: its halo under the casing of my flight, the dashes and the ring above everything
    at = pg.evaluate(order, ['.mm-leg-halo', casing, trace, point, '.mm-leg', '.mm-next-ring'])
    assert at == sorted(at) and at[0] >= 0 and pg.evaluate('document.querySelectorAll(".mm-leg-wide").length') == 0, at
    tap(pg, '#mm-dayb')
    assert my_look(pg) == night and pg.evaluate(card)[1] == '#ff3a1a'
    tap(pg, '#mm-vol')                                                       # leaving it too
    assert my_look(pg) == day and pg.evaluate('document.querySelectorAll(".mk-sq").length') == 0
    # the colours are not kept any more: the key an earlier version left is neither read nor written
    assert pg.evaluate("__realLS.getItem('mm.mm_colors_v1')") == 'left by an earlier version'
    record('look_%dx%d' % (w, h), {'day': day, 'night': night})


# ---------------------------------------------------------------- the night, between its two bounds

# A screenshot read in the page (no dependency): how many pixels are above 0.25 of relative luminance, how many are lit outside red-orange, and the share above 0.01
PIXELS = """async url => { const img = new Image(); img.src = url; await img.decode();
  const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
  const g = c.getContext('2d'); g.drawImage(img, 0, 0);
  const d = g.getImageData(0, 0, c.width, c.height).data, lin = v => v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4);
  let over = 0, off = 0, lit = 0, max = 0;
  for (let i = 0; i < d.length; i += 4) {
    const r = d[i] / 255, v = d[i + 1] / 255, b = d[i + 2] / 255, l = .2126 * lin(r) + .7152 * lin(v) + .0722 * lin(b), hi = Math.max(r, v, b), span = hi - Math.min(r, v, b);
    max = Math.max(max, l);
    if (l > .25) over++;
    if (l > .01) lit++;
    if (l > .004) {
      const h = span ? 60 * (hi === r ? ((v - b) / span + 6) % 6 : hi === v ? (b - r) / span + 2 : (r - v) / span + 4) : 0;
      if ((h > 33 && h < 340) || span < .3 * hi) off++;
    }
  }
  return { over: over, off: off, max: max, lit: lit / (d.length / 4) }; }"""


def pixels(pg):
    return pg.evaluate(PIXELS, 'data:image/png;base64,' + base64.b64encode(pg.screenshot()).decode('ascii'))


def test_the_night_stays_between_its_bounds(pages, size):
    """Three packages, a layer, military symbols and a white picture in the tile pane: nothing above the ceiling, nothing outside red-orange, on the bare map and with the Display menu open."""
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, PACKAGES + ['layer_zones.cf'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    pg.evaluate("""async () => { const l = RPMM.layers()[0], c = RPMM.map().getCenter();
      [['fill', -.25], ['line', .25]].forEach((s, i) => l.items.push({ type: 'symbol', id: 'night' + i, lat: c.lat + .2, lon: c.lng + s[1], sidc: 'SHGPUCD----D---', style: s[0], size: 'm', name: 'SA-6', formation: '' }));
      l.items.push({ type: 'symbol', id: 'night-sam', lat: c.lat - .05, lon: c.lng, sidc: 'SHGPEWMS---D---', style: 'fill', size: 'm', name: 'SA-6', formation: '', threat: 'sa-6' });
      RPMM.drawLayers();
      const cv = document.createElement('canvas'); cv.width = cv.height = 8;
      const g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 8, 8);
      const white = L.imageOverlay(cv.toDataURL(), RPMM.map().getBounds().pad(.5), { pane: 'tilePane' }).addTo(RPMM.map());
      await white.getElement().decode(); }""")
    pg.wait_for_selector('.ms-ic')
    pg.wait_for_selector('#rp-thr', state='visible')
    pg.wait_for_timeout(500)
    bare = pixels(pg)
    assert bare['over'] == 0 and bare['off'] == 0 and bare['lit'] < .2, bare       # the white picture comes out under 0.01: only lines and texts are above
    pg.evaluate('dspOpen()')       # flight mode has no bar, hence no button for this menu: it is opened by its function, its rules of the night still hold
    pg.wait_for_selector('.dsp-opt')
    pg.wait_for_timeout(300)
    menu = pixels(pg)
    assert menu['over'] == 0 and menu['off'] == 0, menu
    record('night_bounds_%dx%d' % (w, h), {'bare': bare, 'menu': menu})


# every ink the grid canvas really receives, noted on the context itself
INKS = """window.__inks = { fillStyle: new Set(), strokeStyle: new Set() };
for (const k of ['fillStyle', 'strokeStyle']) {
  const d = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, k);
  Object.defineProperty(CanvasRenderingContext2D.prototype, k, { configurable: true, get: d.get,
    set(v) { if (this.canvas.className === 'mgrs-canvas') window.__inks[k].add(String(v).replace(/ /g, '')); d.set.call(this, v); } });
}"""


def test_the_inks_of_the_night(pages, size):
    """The grid receives the tokens of the night at night and the inks of the Route Planner by day, at once when the day button is touched; NIGHT of mm.js equals the variables of mm.css."""
    w, h, touch = size
    pg = pages(w, h, touch, init=INKS)
    js = (_banc.ROOT / 'mm' / 'mm.js').read_text(encoding='utf-8')
    night = dict(re.findall(r"(\w+): '(#[0-9a-f]{6})'", re.search(r'const NIGHT = \{(.*?)\};', js).group(1)))
    names = {'edge': 'bg', 'mine': 'mine', 'other': 'other', 'label': 'label', 'grid': 'grid', 'coast': 'coast'}
    assert set(night) == set(names)
    assert {k: pg.evaluate("n => getComputedStyle(document.body).getPropertyValue('--mm-n-' + n).trim()", names[k]) for k in night} == night
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')

    def inks(move):
        """The inks used while `move` draws the grid again."""
        pg.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => { __inks.fillStyle.clear(); __inks.strokeStyle.clear(); r(); })))')
        move()
        pg.wait_for_function('__inks.strokeStyle.size > 0')
        pg.wait_for_timeout(200)
        return pg.evaluate('({ fill: [...__inks.fillStyle].sort(), stroke: [...__inks.strokeStyle].sort() })')

    def zooms():
        for z in (6, 10):               # 100 km letters and zone limits, then the figures of the 10 km lines
            pg.evaluate('z => RPMM.map().setView([34.6, 36.05], z, { animate: false })', z)
            pg.wait_for_timeout(200)

    tap(pg, '#mm-vol')
    pg.wait_for_selector('body.mm-vol')
    got = inks(zooms)
    bg_90, bg_60 = night['edge'] + 'e6', night['edge'] + '99'                    # the ground of the night, let through by a tenth and by four tenths
    assert got['fill'] == sorted([bg_90, night['label'], night['coast']]), got
    assert got['stroke'] == sorted([night['grid'], bg_60, night['coast']]), got
    day = inks(lambda: tap(pg, '#mm-dayb'))                        # the map does not move: the button alone redraws the grid
    # the default base map of the page is a dark one: the Route Planner's own inks for it, unchanged
    assert day == {'fill': sorted(['#f0e8d6', 'rgba(20,20,16,.7)', 'rgba(240,232,214,.55)']),
                   'stroke': sorted(['rgba(240,232,214,.85)', 'rgba(20,20,16,.45)', 'rgba(168,53,36,.75)'])}, day
    again = inks(lambda: tap(pg, '#mm-dayb'))
    assert set(again['stroke']) <= {night['grid'], bg_60, night['coast']}, again
    # an ink nobody listed never stays light at night
    assert pg.evaluate("(() => { const g = document.querySelector('.mgrs-canvas').getContext('2d'); g.fillStyle = '#ffffff'; return g.fillStyle; })()") == night['grid']
    record('night_inks_%dx%d' % (w, h), {'night': got, 'day': day})


# ---------------------------------------------------------------- the threats

# [system, symbol code, name, offset in latitude, offset in longitude from the centre of the map]
SAM = ['sa-6', 'SHGPEWMS---D---', 'SA-6', 0, -.3]
RADAR = ['p-19', 'SHGPESR----D---', 'P-19', 0, .35]
ADD_THREATS = """list => { RPMM.map().setView([34.6, 36.3], 9, { animate: false }); const l = RPMM.layers()[0];
  list.forEach((s, i) => l.items.push({ type: 'symbol', id: 'thr' + i, lat: 34.6 + s[3], lon: 36.3 + s[4], sidc: s[1], style: 'fill', size: 'm', name: s[2], formation: '', threat: s[0] }));
  RPMM.drawLayers(); }"""
CIRCLES = """() => [...document.querySelectorAll('.leaflet-threats-pane path')].map(e => { const s = getComputedStyle(e);
  return { cls: ['mm-thr-fire', 'mm-thr-det', 'mm-thr-edge'].find(c => e.classList.contains(c)), fill: s.fill, width: parseFloat(s.strokeWidth), dash: s.strokeDasharray, stroke: s.stroke }; })"""
TAGS = "() => [...document.querySelectorAll('.mm-thr-tag')].filter(e => e.style.display !== 'none').map(e => e.textContent).sort()"
LEFT = "document.querySelectorAll('.leaflet-threats-pane path, .leaflet-threats-pane canvas, .mm-thr-tag').length"
# the pixels of the tiles of the seen zone, told apart by the fire circle drawn (2 px on each side of it left out). Within: empty, translucent, the lines (and their mean
# colour), the rest; outside: how many are painted, between which alphas
ZONE = """() => { const fire = [...document.querySelectorAll('.leaflet-threats-pane path.mm-thr-fire')].map(e => e.getBoundingClientRect());
  const into = { empty: 0, veil: 0, ink: 0, rest: 0, rgb: [0, 0, 0] }, out = { n: 0, min: 255, max: 0 };
  for (const cv of document.querySelectorAll('.leaflet-threats-pane canvas')) { const d = cv.getContext('2d').getImageData(0, 0, 256, 256).data, b = cv.getBoundingClientRect();
    for (let i = 0; i < d.length; i += 4) { const a = d[i + 3], x = b.left + ((i / 4) % 256 + .5) * b.width / 256, y = b.top + (Math.floor(i / 1024) + .5) * b.height / 256;
      const far = fire.map(f => Math.hypot(x - f.left - f.width / 2, y - f.top - f.height / 2) - f.width / 2), depth = Math.min(Infinity, ...far);
      if (depth > 2) { if (a) { out.n++; out.min = Math.min(out.min, a); out.max = Math.max(out.max, a); } }
      else if (depth < -2) { if (a > 120) { into.ink++; for (let k = 0; k < 3; k++) into.rgb[k] += d[i + k]; } else { into.rest++; if (!a) into.empty++; else if (a < 80) into.veil++; } } } }
  into.rgb = into.rgb.map(v => Math.round(v / (into.ink || 1)));
  return { in: into, out: out }; }"""


def threats_display(pg):
    tap(pg, '#btn-display')
    tap(pg, '.dsp-opt[data-k="threats"]')
    pg.keyboard.press('Escape')


def test_threats_without_relief(pages, size):
    """The fire range alone is hatched, detection and radar are dashed, each threat has one label that follows the unit; the box of the menu unticked leaves nothing."""
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json', 'layer_zones.cf'])
    pg.evaluate(ADD_THREATS, [SAM, RADAR])
    pg.wait_for_selector('.mm-thr-tag', state='attached')
    got = pg.evaluate(CIRCLES)
    kinds = [c['cls'] for c in got]
    assert sorted(kinds) == ['mm-thr-det'] * 2 + ['mm-thr-edge'] * 3 + ['mm-thr-fire'], kinds
    assert kinds[:3] == ['mm-thr-edge'] * 3, kinds                                   # an edge is never above a circle
    for c in got:
        if c['cls'] == 'mm-thr-fire':
            assert c['fill'].startswith('url(') and 'mm-hatch' in c['fill'] and c['width'] == 2.4 and c['dash'] == 'none', c
        elif c['cls'] == 'mm-thr-det':
            assert c['fill'] == 'none' and c['width'] == 2 and c['dash'].replace('px', '').replace(',', '') == '7 6', c
        else:
            assert c['fill'] == 'none' and c['width'] == 5, c
    km = pg.evaluate(TAGS)
    assert len(km) == 2 and km[0].startswith('P-19') and km[1].startswith('SA-6') and all(t.endswith('km') for t in km), km
    assert pg.evaluate("[...document.querySelectorAll('.mm-thr-tag span')].every(e => getComputedStyle(e).pointerEvents === 'none')")
    # the label of the fire range stands clear of the symbol
    assert pg.evaluate("""() => { const t = [...document.querySelectorAll('.mm-thr-tag span')].find(e => e.textContent.startsWith('SA-6')).getBoundingClientRect();
      return [...document.querySelectorAll('.ms-ic svg')].every(s => { const r = s.getBoundingClientRect(); return r.bottom <= t.top || r.top >= t.bottom || r.right <= t.left || r.left >= t.right; }); }""")
    if w >= 1280:       # the card and its legend (a narrow map has the pill instead): the firing range is drawn hatched there too
        assert 'gradient' in pg.evaluate("getComputedStyle(document.querySelector('#rp-thr .thr-sw.fire')).backgroundImage")
    tap(pg, '#btn-display')
    tap(pg, '[data-un="nm"]')
    pg.wait_for_function("[...document.querySelectorAll('.mm-thr-tag')].every(e => e.textContent.endsWith('NM'))")
    nm = pg.evaluate(TAGS)
    pg.keyboard.press('Escape')
    pg.evaluate('RPMM.map().setZoom(6, { animate: false })')
    pg.wait_for_function("[...document.querySelectorAll('.mm-thr-tag')].some(e => e.style.display === 'none')")      # the fire range is under 24 px
    pg.evaluate('RPMM.map().setZoom(9, { animate: false })')
    pg.wait_for_function("[...document.querySelectorAll('.mm-thr-tag')].every(e => e.style.display !== 'none')")
    threats_display(pg)
    assert pg.evaluate(LEFT) == 0
    threats_display(pg)
    assert pg.evaluate(TAGS) == nm
    record('threats_%dx%d' % (w, h), {'km': km, 'nm': nm, 'circles': got})


def test_threats_on_a_relief(pages, size):
    """With a relief (made up here), the seen zone alone is drawn: hatched within the fire range; where only the radar sees, a plain veil by day and dots at night, without a reload."""
    w, h, touch = size
    pg = pages(w, h, touch)
    serve_relief(pg.context)
    open_files(pg, ['package_caesar.json', 'layer_zones.cf'])
    pg.evaluate(ADD_THREATS, [SAM, RADAR])

    def zone(red, green):
        """The tiles once painted in the ink of that red and green, the radar's part included."""
        pg.wait_for_function("([r, g]) => { const z = (%s)(); return z.out.n > 1000 && z.in.ink > 500 && Math.abs(z.in.rgb[0] - r) < 6 && Math.abs(z.in.rgb[1] - g) < 6; }" % ZONE,
                             arg=[red, green], timeout=30000)
        return pg.evaluate(ZONE)

    def check(z, veil):
        assert z['out']['max'] - z['out']['min'] <= 1 and abs(z['out']['max'] - veil) <= 2, z       # out of the fire range: one ink, no hatching
        assert z['in']['ink'] > 500 and z['in']['rest'] > 500, z                                    # within: the lines, and what is between them
    day = zone(200, 16)
    check(day, .16 * 252)
    assert day['in']['empty'] == 0 or day['in']['veil'] > day['in']['ink'] / 4, day
    fire = [c for c in pg.evaluate(CIRCLES) if c['cls'] == 'mm-thr-fire']
    assert len(fire) == 1 and fire[0]['fill'] == 'none', fire
    if w >= 1280:       # the legend: an empty firing circle, a hatched zone, no route seen
        assert pg.evaluate("['fire', 'zone', 'halo'].map(k => { const s = getComputedStyle(document.querySelector('#rp-thr .thr-sw.' + k)); return [s.backgroundImage.includes('gradient'), "
                           "getComputedStyle(document.querySelector('#rp-thr .thr-sw.' + k).parentElement).display !== 'none']; })") == [[False, True], [True, True], [False, False]]
    tap(pg, '#mm-vol')
    night = zone(216, 92)
    assert night['in']['ink'] > 500 and night['in']['rest'] > 500, night
    assert night['out']['max'] > 150, night
    lit = lambda z: z['in']['ink'] + z['in']['rest'] - z['in']['empty']
    assert lit(night) < .7 * lit(day), (day, night)                                                 # no veil under the hatching at night
    assert [c['stroke'] for c in pg.evaluate(CIRCLES) if c['cls'] == 'mm-thr-fire'] == ['rgb(216, 92, 24)']
    tap(pg, '#mm-dayb')
    again = zone(200, 16)          # by day in flight mode: the same tiles as at night, every pixel of the zone painted
    check(again, .16 * 252)
    assert .1 < night['out']['n'] / again['out']['n'] < .15, (again, night)       # out of the fire range at night: dots (8 pixels in 64) and nothing between them
    tap(pg, '#mm-vol')             # the Display menu is in the bar: out of flight mode
    threats_display(pg)
    tap(pg, '#mm-vol')
    assert pg.evaluate(LEFT) == 0 and not pg.evaluate("document.querySelector('.leaflet-threats-pane').classList.contains('mm-thr-seen')")
    record('threats_relief_%dx%d' % (w, h), {'day': day, 'night': night, 'day_again': again})


def test_flight_mode_has_no_bar_and_a_tag_to_leave_it(pages, size):
    """In flight mode: no bar (not seen, not reached by the keyboard, no menu left open), the map up to the edge; the tag "In flight" says so, leaves the mode, and takes the focus of ✈ and gives it back."""
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json'])
    assert not pg.is_visible('#mm-envol')
    tap(pg, '#btn-display')
    pg.wait_for_selector('.dsp-opt')
    pg.focus('#mm-vol')
    pg.keyboard.press('Enter')
    pg.wait_for_selector('body.mm-vol')
    st = pg.evaluate("""() => { const t = document.getElementById('mm-envol'), r = t.getBoundingClientRect(), m = map.getContainer().getBoundingClientRect(), s = map.getSize(),
        modes = document.getElementById('tapmode').getBoundingClientRect();
      return { bar: document.querySelector('.toolbar').getClientRects().length, menus: document.querySelectorAll('.tbm-panel').length, mapTop: m.top, size: s.y - Math.round(m.height),
        tag: [r.left, r.top, r.height], clear: Math.max(modes.left - r.right, modes.top - r.bottom), name: t.getAttribute('aria-label'), text: t.innerText.replace(/\\s+/g, ' ').trim(), focus: document.activeElement === t }; }""")
    assert st['bar'] == 0 and st['menus'] == 0 and st['mapTop'] == 0 and st['size'] == 0, st
    assert st['tag'] == [66, 10, 48] and st['clear'] >= 8 and st['focus'] and st['name'] == 'Quitter le mode vol', st
    assert st['text'] == ('✈ EN VOL ✕' if w < 600 else '✈ EN VOL ✕ QUITTER'), st
    for _ in range(40):
        pg.keyboard.press('Tab')
        assert not pg.evaluate("!!document.activeElement.closest('.toolbar')")
    pg.evaluate("setLang('en')")
    assert pg.get_attribute('#mm-envol', 'aria-label') == 'Leave flight mode' and 'IN FLIGHT' in pg.inner_text('#mm-envol')
    pg.focus('#mm-envol')
    pg.keyboard.press('Enter')
    assert not pg.evaluate("document.body.classList.contains('mm-vol')") and pg.is_visible('.toolbar') and not pg.is_visible('#mm-envol')
    assert pg.evaluate("document.activeElement.id") == 'mm-vol'

    # round trips leave the view where it was (the focus changes hands at each one)
    view = "(() => { const c = map.getCenter(); return [c.lat, c.lng, map.getZoom()]; })()"

    def trip():
        for sel in ('#mm-vol', '#mm-envol'):
            tap(pg, sel)
            pg.wait_for_timeout(150)
    trip()
    before = pg.evaluate(view)
    for _ in range(3):
        trip()
    assert pg.evaluate(view) == pytest.approx(before, abs=1e-3)
