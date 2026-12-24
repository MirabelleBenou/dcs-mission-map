"""Mission Map shared through the Squadron Ready Room: the durable rules, one test each (a fake server in tests/_banc.py: the page, /api/*, and the stream)."""
import hashlib
import json
import re
from urllib.parse import urlsplit, parse_qs

import pytest

import _banc
from _banc import SAMPLES, new_shared, new_page, tap

CAESAR = (SAMPLES / 'package_caesar.json').read_bytes()
SOKOL = (SAMPLES / 'package_sokol_grach.json').read_bytes()
GROM = (SAMPLES / 'package_grom_caucasus.json').read_bytes()
QUERY = '?event=EV&occ=OC'


@pytest.fixture
def shared(browser):
    """shared(w, h, touch, **options) -> a page of the built file served by the fake Ready Room. At the end of the test: no console error, no page error."""
    made = []

    def make(w=1280, h=800, touch=False, **kw):
        p = new_shared(browser, w, h, touch, **kw)
        made.append(p)
        return p
    yield make
    errs = [e for p in made for e in p.mm_errors]
    for p in made:
        try:
            p.context.close()
        except Exception:
            pass
    assert errs == [], 'console or page errors: %r' % errs


def settle(page):
    """The page has read its list (and the files it was given)."""
    page.wait_for_function("() => !document.documentElement.hasAttribute('data-mm-sync') && !document.documentElement.hasAttribute('data-mm-busy')")


def refresh(page):
    """The server says something changed (the message the stream carries), and the page has read it."""
    page.mm_srv.invalidate()
    page.wait_for_timeout(50)
    settle(page)


def pk_rows(page):
    return page.evaluate("""() => [...document.querySelectorAll('#mm-sec-pk .mm-pk[data-mm-pk]')].map(r => ({
      who: r.querySelector('.mm-pk-h b').textContent, time: r.querySelector('.mm-pk-t').textContent, nom: r.querySelector('.mm-pk-n').textContent,
      mien: !!r.querySelector('.mm-mien'), acts: [...r.querySelectorAll('.mm-pk-act button')].map(b => b.dataset.mm), autre: r.classList.contains('mm-autre'), flights: r.querySelectorAll('.mm-fl').length }))""")


def reqs(srv, method=None, path=None):
    return [e for e in srv.log if (method is None or e['m'] == method) and (path is None or re.search(path, e['path']))]


def draw_point(page, lat=35.1, lon=33.2):
    """What the drawing tool of the Route Planner does for a new object: drAdd, which writes the layers (persistLayers) and draws them."""
    page.evaluate("([la, lo]) => drAdd(drNewPoint({ lat: la, lng: lo }))", [lat, lon])


def seed_depots(srv):
    srv.add('paquet', 'paquet_caesar.json', CAESAR, who='[P1] GROM', mien=True)
    srv.add('paquet', 'paquet_volk.json', SOKOL, who='[P2] VOLK')
    srv.add('paquet', 'paquet_orel.json', GROM, who='OREL', peut_retirer=True)


# ---------------------------------------------------------------- (a) outside the Ready Room, nothing is asked of any server

def test_a_local_pages_make_no_request_to_the_api(pages, shared):
    """file://, a fake host at another path, and ?local=1: the page of today, and no request to /api/ (not even /api/me)."""
    rec = "window.__calls = []; const f = window.fetch; window.fetch = function (u) { window.__calls.push(String(u)); return f.apply(this, arguments); };"
    pg = pages(1280, 800, False, init=rec)
    pg.wait_for_timeout(300)
    assert pg.evaluate('window.__calls') == [] and pg.query_selector('.mm-local') is not None and pg.query_selector('#mm-share') is None
    for path, query in (('/autre/', ''), ('/outils/mission-map/', '?local=1'), ('/outils/mission-map/', '?local=1&event=EV&occ=OC')):
        sp = shared(1280, 800, False, path=path, query=query)
        sp.wait_for_timeout(300)
        assert sp.mm_srv.log == [], (path, query, sp.mm_srv.log)
        assert sp.query_selector('.mm-local') is not None and sp.query_selector('#mm-share') is None and sp.query_selector('.mm-mission') is None
        assert sp.evaluate("window.__sse.log") == []


# ---------------------------------------------------------------- (b) one package per deposit, who dropped it

def test_b_a_package_per_deposit_with_who_dropped_it(shared):
    pg = shared(1280, 800, False, query=QUERY, setup=seed_depots)
    settle(pg)
    rows = pk_rows(pg)
    assert [r['nom'] for r in rows] == ['paquet_caesar.json', 'paquet_volk.json', 'paquet_orel.json']          # the oldest first
    assert [r['who'] for r in rows] == ['Toi', 'VOLK', 'OREL']                                                   # the role prefix is taken off; mine reads « Toi »
    assert [r['mien'] for r in rows] == [True, False, False]
    assert [r['acts'] for r in rows] == [['replace', 'remove'], [], ['remove']]                                   # Replace on mine, Remove where peut_retirer
    assert re.fullmatch(r'\d\d:\d\d', rows[0]['time'])
    band = pg.text_content('.mm-mission')
    assert 'Partagé par la Ready Room · 3 paquet(s), 0 calque(s)' in band and "Tout ce qu'un présent importe est visible de tous." in band
    assert pg.evaluate("[...document.querySelectorAll('#mm-share')].length") == 1 and pg.query_selector('.mm-local') is None


# ---------------------------------------------------------------- (c) importing is depositing

def test_c_importing_a_package_deposits_it_once(shared):
    pg = shared(1280, 800, False, query=QUERY)
    srv = pg.mm_srv
    assert pg.text_content('[data-mm=import]').strip().lower() == '+ importer un paquet ou un calque'
    _banc.open_files(pg, ['package_caesar.json'])
    posts = reqs(srv, 'POST')
    assert len(posts) == 1 and posts[0]['q'] == {'kind': 'paquet', 'nom': 'package_caesar.json'} and posts[0]['body'] == CAESAR
    assert pk_rows(pg) == []                      # the screen changes at the next list only
    refresh(pg)
    assert [r['nom'] for r in pk_rows(pg)] == ['package_caesar.json'] and len(reqs(srv, 'POST')) == 1
    _banc.open_files(pg, ['package_caesar.json'])           # the same package again: refused here, nothing is sent
    assert len(reqs(srv, 'POST')) == 1 and 'déjà ouvert' in _banc.toast(pg)


# ---------------------------------------------------------------- (d) the stream says which occurrence changed

def test_d_a_message_of_another_occurrence_asks_nothing_and_ours_reads_what_changed(shared):
    pg = shared(1280, 800, False, query=QUERY, setup=seed_depots)
    srv = pg.mm_srv
    settle(pg)
    lists0 = len(reqs(srv, 'GET', r'/depots$'))
    srv.add('paquet', 'paquet_late.json', CAESAR.replace(b'CAESAR', b'LATE'), who='VOLK')         # deposited between the first list and the opening of the stream
    srv.sse_open()                                                                                   # the stream opens for the first time: one list, and the deposit shows without a message
    pg.wait_for_function("() => document.querySelector('#mm-sec-pk').textContent.includes('paquet_late.json')")
    settle(pg)
    assert len(reqs(srv, 'GET', r'/depots$')) == lists0 + 1
    n = len(srv.log)
    srv.invalidate('e2000000-0000-4000-8000-000000000002', srv.OC)
    srv.invalidate(srv.EV, '2026-12-13')
    pg.wait_for_timeout(200)
    assert len(srv.log) == n
    srv.depots[(srv.EV, srv.OC)][1]['_raw'] = SOKOL.replace(b'SOKOL', b'SOKOLX')           # the deposit of VOLK changes
    import hashlib
    srv.depots[(srv.EV, srv.OC)][1]['sha256'] = hashlib.sha256(srv.depots[(srv.EV, srv.OC)][1]['_raw']).hexdigest()
    # three messages in the same instant, while the first one's list is on its way: one more list after it, and only one
    pg.evaluate("([ev, oc]) => { for (let i = 0; i < 3; i++) __sse.emit({ type: 'invalidate', scope: 'depots', event_id: ev, occ_date: oc }); }", [srv.EV, srv.OC])
    pg.wait_for_timeout(200)
    settle(pg)
    new = srv.log[n:]
    lists = [e for e in new if re.search(r'/depots$', e['path'])]
    gets = [e['path'] for e in new if e['m'] == 'GET' and '/api/depots/' in e['path']]
    assert len(lists) == 2 and gets == ['/api/depots/' + srv.depots[(srv.EV, srv.OC)][1]['id']]
    assert 'SOKOLX' in pg.text_content('#mm-sec-pk')


# ---------------------------------------------------------------- (e) my drawing is one deposit, sent 3 s after the last change

OTHER_LAYER = {'format': 'dcs-layers-v1', 'layers': [{'id': 'lay-z', 'name': 'Zones', 'visible': True, 'source': {'kind': 'combatflite', 'file': 'z.cf'},
               'items': [{'id': 'it1', 'type': 'point', 'name': 'P0', 'lat': 35.0, 'lon': 33.0, 'kind': 'other', 'note': '', 'color': '#ff0000'}]}]}


def eye(page, layer_id):
    page.click('[data-mm-ly="%s"] [data-mm=lyeye]' % layer_id)


def test_e_the_drawing_is_deposited_after_three_seconds(shared):
    pg = shared(1280, 800, False, query=QUERY, clock=True)
    srv = pg.mm_srv
    draw_point(pg)
    pg.clock.fast_forward(2000)
    assert reqs(srv, 'POST') == []
    draw_point(pg, 35.2, 33.3)
    pg.clock.fast_forward(2000)
    assert reqs(srv, 'POST') == []                          # 3 s from the LAST change
    mine = pg.evaluate("drDrawn()[0].id")
    eye(pg, mine)                                            # the eye is a setting of the screen: it runs nothing out, and starts nothing
    pg.clock.fast_forward(1500)
    pg.wait_for_timeout(150)
    settle(pg)
    posts = reqs(srv, 'POST')
    assert len(posts) == 1 and posts[0]['q'] == {'kind': 'calque', 'nom': 'Dessin de GROM'}
    body = json.loads(posts[0]['body'])
    assert body['format'] == 'dcs-layers-v1' and [l['source']['kind'] for l in body['layers']] == ['drawn'] and len(body['layers'][0]['items']) == 2
    assert [l['visible'] for l in body['layers']] == [True] and pg.evaluate("drDrawn().map(l => l.visible)") == [False]       # hidden here, deposited visible
    n = len(srv.log)
    pg.clock.fast_forward(5000)
    pg.wait_for_timeout(100)
    assert len(srv.log) == n                                 # hiding it again, or showing it, asks nothing
    eye(pg, mine)
    pg.clock.fast_forward(5000)
    pg.wait_for_timeout(100)
    assert len(srv.log) == n
    refresh(pg)
    assert pg.evaluate("drDrawn().map(l => l.visible)") == [True]
    # the layers of the others keep the eye of this screen from one list to the next; one that arrives is visible
    dep = srv.add('calque', 'z.cf', OTHER_LAYER, who='VOLK')
    refresh(pg)
    other = 'd' + dep['id'] + ':lay-z'
    assert pg.evaluate("id => CF_LAYERS.find(l => l.id === id).visible", other) is True
    eye(pg, other)
    assert pg.evaluate("id => CF_LAYERS.find(l => l.id === id).visible", other) is False
    changed = dict(OTHER_LAYER, layers=[dict(OTHER_LAYER['layers'][0], name='Zones 2')])
    dep['_raw'] = json.dumps(changed).encode()
    dep['sha256'] = hashlib.sha256(dep['_raw']).hexdigest()
    refresh(pg)
    assert pg.evaluate("id => { const l = CF_LAYERS.find(l => l.id === id); return [l.name, l.visible]; }", other) == ['Zones 2', False]
    assert len(reqs(srv, 'POST')) == 1 and reqs(srv, 'PUT') == []
    # three changes inside 2 s: one PUT, 3 s after the last
    draw_point(pg, 35.3, 33.4)
    pg.clock.fast_forward(700)
    draw_point(pg, 35.4, 33.5)
    pg.clock.fast_forward(700)
    draw_point(pg, 35.5, 33.6)
    pg.clock.fast_forward(2900)
    assert reqs(srv, 'PUT') == []
    pg.clock.fast_forward(200)
    pg.wait_for_timeout(150)
    settle(pg)
    puts = reqs(srv, 'PUT')
    mine_dep = [d for d in srv.depots[(srv.EV, srv.OC)] if d['mien']][0]
    assert len(puts) == 1 and puts[0]['path'] == '/api/depots/' + mine_dep['id'] and 'nom' not in puts[0]['q'] and len(reqs(srv, 'POST')) == 1
    assert len(json.loads(puts[0]['body'])['layers'][0]['items']) == 5
    pg.evaluate("CF_LAYERS.filter(l => l.source.kind === 'drawn').forEach(l => { l.items = []; }); persistLayers()")        # everything erased
    pg.clock.fast_forward(3500)
    pg.wait_for_timeout(150)
    settle(pg)
    assert len(reqs(srv, 'DELETE')) == 1 and [d for d in srv.depots[(srv.EV, srv.OC)] if d['mien']] == []
    # a list that was asked for before my drawing was sent, and is read after: it says nothing of my drawing
    srv.hold.add('list')
    n_lists = len(reqs(srv, 'GET', r'/depots$'))
    srv.invalidate()
    pg.wait_for_timeout(150)
    assert len(reqs(srv, 'GET', r'/depots$')) == n_lists + 1          # on its way, answered with a state that has no drawing of mine
    posts0, puts0 = len(reqs(srv, 'POST')), len(reqs(srv, 'PUT'))
    draw_point(pg, 35.6, 33.7)
    pg.clock.fast_forward(3500)
    pg.wait_for_timeout(150)
    draw_point(pg, 35.7, 33.8)
    pg.clock.fast_forward(3500)
    pg.wait_for_timeout(150)
    assert len(reqs(srv, 'POST')) == posts0 + 1 and len(reqs(srv, 'PUT')) == puts0 + 1
    srv.release()                                                      # the old list arrives, after the POST and the PUT
    pg.wait_for_timeout(150)
    assert pg.evaluate("drDrawn().map(l => l.items.length)") == [2]       # my last drawing is still on the screen
    draw_point(pg, 35.8, 33.9)
    pg.clock.fast_forward(3500)
    pg.wait_for_timeout(150)
    srv.hold.clear()
    srv.release()
    pg.wait_for_timeout(150)
    settle(pg)
    pg.clock.fast_forward(5000)
    pg.wait_for_timeout(150)
    assert len(reqs(srv, 'POST')) == posts0 + 1 and len(reqs(srv, 'PUT')) == puts0 + 2          # no second POST: the deposit is the one that was made
    assert pg.evaluate("drDrawn().map(l => l.items.length)") == [3]
    assert len([d for d in srv.depots[(srv.EV, srv.OC)] if d['mien']]) == 1


# ---------------------------------------------------------------- (f) the connection drops and comes back

def test_f_interruption_and_return(shared):
    pg = shared(1280, 800, False, query=QUERY, setup=seed_depots, clock=True)
    srv = pg.mm_srv
    settle(pg)
    flights = pg.evaluate("document.querySelectorAll('.mm-trace').length")
    assert flights >= 2 and not pg.evaluate("document.querySelector('#mm-share').classList.contains('off')")
    pg.evaluate(_banc.SPY_TOAST)
    srv.sse_fail()
    srv.sse_fail()
    srv.sse_fail()
    assert pg.evaluate("document.querySelector('#mm-share').classList.contains('off')")
    assert pg.text_content('#mm-share span') == 'Partage interrompu' and _banc.toast(pg) == "Partage interrompu : la carte garde ce qu'elle a."
    assert pg.evaluate("document.querySelectorAll('.mm-trace').length") == flights                  # the map keeps what it has
    srv.down.add('list')
    draw_point(pg)                                                                                  # drawn during the interruption: it waits
    n = len(srv.log)
    pg.clock.fast_forward(15500)
    pg.wait_for_timeout(100)
    assert len(srv.log) > n and pg.evaluate("document.querySelector('#mm-share').classList.contains('off')")
    assert reqs(srv, 'POST') == []
    srv.down.discard('list')
    srv.sse_open()
    pg.wait_for_function("() => !document.querySelector('#mm-share').classList.contains('off')")
    assert _banc.toast(pg) == 'Partage rétabli.'
    pg.wait_for_timeout(150)
    assert len(reqs(srv, 'POST')) == 1                                                              # and it goes when the sharing is back
    lost = pg.evaluate("window.__t.filter(m => m.indexOf('interrompu') >= 0)")
    assert lost == ["Partage interrompu : la carte garde ce qu'elle a."]                           # said once for the whole interruption and pg.text_content('#mm-share span').startswith('Partagé')
    settle(pg)
    assert pg.evaluate("document.querySelectorAll('.mm-trace').length") == flights


@pytest.mark.parametrize('w,h,touch', [(1280, 800, False), (412, 915, True)], ids=['1280x800', '412x915'])
def test_f2_the_state_of_the_sharing_in_flight_mode(shared, w, h, touch):
    """Out of flight mode the pill lines up with the buttons of the bar. In flight mode a label under the tag says Shared, or Sharing interrupted, as soon as it changes, by day (never red) and at night."""
    pg = shared(w, h, touch, query=QUERY, setup=seed_depots)
    settle(pg)
    boxes = pg.evaluate("[...document.querySelectorAll('.toolbar button, #mm-share')].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return [r.top, r.height]; })")
    assert len(boxes) > 2 and len({tuple(b) for b in boxes}) == 1, boxes
    assert not pg.is_visible('#mm-shst')
    tap(pg, '#mm-vol')
    srv = pg.mm_srv
    seen = """(() => { const l = document.getElementById('mm-shst'), i = l.querySelector('i'), s = getComputedStyle(l), d = getComputedStyle(i), r = l.getBoundingClientRect();
      return { text: l.textContent, role: l.getAttribute('role'), color: s.color, back: s.backgroundColor, dot: d.backgroundColor, ring: d.borderTopColor, touch: s.pointerEvents,
        under: r.top - document.getElementById('mm-envol').getBoundingClientRect().bottom }; })()"""
    clear = 'rgba(0, 0, 0, 0)'
    for day in (False, True):
        if day:
            _banc.press(pg, '#mm-band [data-mm=day]')
        on = pg.evaluate(seen)
        assert (on['text'], on['role'], on['touch']) == ('Partagé', 'status', 'none') and on['under'] >= 4 and on['dot'] != clear, on
        srv.sse_fail()
        off = pg.evaluate(seen)
        assert off['text'] == 'Partage interrompu' and off['dot'] == clear, off
        if day:
            assert on['dot'] == 'rgb(123, 211, 90)' and off['back'] == 'rgb(232, 176, 74)' and off['ring'] == 'rgb(29, 36, 22)', (on, off)
        else:
            assert (on['color'], on['dot'], off['color'], off['ring']) == ('rgb(216, 74, 44)', 'rgb(216, 74, 44)', 'rgb(216, 92, 24)', 'rgb(216, 92, 24)'), (on, off)
        srv.sse_open()
        pg.wait_for_function("() => document.getElementById('mm-shst').textContent === 'Partagé'")


# ---------------------------------------------------------------- (g) my missions of the week

def test_g_choosing_a_mission(shared):
    def three(srv):
        srv.missions = [{'event_id': 'e1000000-0000-4000-8000-00000000000%d' % i, 'occ_date': '2026-12-1%d' % i, 'titre': 'Mission %d' % i, 'debut': '2026-12-1%dT19:00:00+00:00' % i,
                         'map_name': 'Caucasus', 'paquets': i, 'calques': 1} for i in (1, 2, 3)]
    pg = shared(1280, 800, False, setup=three)
    assert pg.query_selector('#mm-share') is None and pg.query_selector('#mm-sec-pk') is None
    items = pg.evaluate("[...document.querySelectorAll('.mm-msn')].map(b => ({ t: b.querySelector('.mm-msn-t').textContent, next: !!b.querySelector('.mm-next'), c: b.querySelector('.mm-msn-c').textContent }))")
    assert [i['next'] for i in items] == [True, False, False] and items[0]['t'].startswith('Mission 1') and items[1]['c'] == '2 paquet(s), 1 calque(s)'
    assert pg.text_content('.mm-choix') == 'Mes missions de la semaine'
    assert pg.evaluate("window.__sse.log") == []
    pg.click('.mm-msn >> nth=1')
    pg.wait_for_url(re.compile(r'\?event=e1000000-0000-4000-8000-000000000002&occ=2026-12-12$'))
    pg.wait_for_selector('#mm-share')
    assert pg.evaluate("window.__sse.log") == ['/api/stream']


# ---------------------------------------------------------------- (g2) back to my missions from the local files

def test_g2_my_missions_button_of_the_local_files(shared):
    """At the Ready Room's address, the local mode carries My missions (no request before the press, the press leads to the list of missions); anywhere else, no button."""
    pg = shared(412, 915, True, query='?local=1')
    pg.wait_for_timeout(300)
    _banc.open_legend(pg)                     # the band and its button show in the drawer, without "Manage"
    bt = pg.evaluate("""() => { const b = document.querySelector('.mm-local [data-mm=choose]'), l = document.querySelector('.mm-local'); const r = b.getBoundingClientRect();
      const rg = document.createRange(); rg.selectNodeContents(l.firstChild); return { text: b.textContent, h: r.height, below: r.top >= rg.getBoundingClientRect().bottom - 0.5,
        band: l.classList.contains('mm-mission'), sw: document.getElementById('mm-body').scrollWidth, cw: document.getElementById('mm-body').clientWidth }; }""")
    assert bt == {'text': 'Mes missions', 'h': bt['h'], 'below': True, 'band': False, 'sw': bt['cw'], 'cw': bt['cw']} and bt['h'] >= 44, bt
    assert pg.mm_srv.log == [] and pg.evaluate("window.__sse.log") == []
    tap(pg, '.mm-local [data-mm=choose]')
    pg.wait_for_selector('.mm-choix')
    assert urlsplit(pg.url).path == '/outils/mission-map/' and urlsplit(pg.url).query == '' and len(pg.query_selector_all('.mm-msn')) == 1
    en = shared(1280, 800, False, lang='en-US', query='?local=1')
    en.wait_for_timeout(300)
    assert en.text_content('.mm-local [data-mm=choose]') == 'My missions'
    other = shared(1280, 800, False, path='/autre/')
    other.wait_for_timeout(300)
    assert other.query_selector('.mm-local') is not None and other.query_selector('.mm-local [data-mm=choose]') is None and other.mm_srv.log == []


# ---------------------------------------------------------------- (g3) what the shared legend shows without "Manage"

@pytest.mark.parametrize('w, h, touch', _banc.SIZES, ids=_banc.SIZE_IDS)
def test_g3_the_shared_legend_and_the_choice_of_a_mission(shared, w, h, touch):
    count = """s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden').length"""
    pg = shared(w, h, touch, query=QUERY, setup=seed_depots)
    settle(pg)
    _banc.open_legend(pg)
    band = pg.inner_text('.mm-mission')
    assert 'Partagé par la Ready Room' in band and 'Changer de mission' not in band
    assert [pg.evaluate(count, s) for s in ('#mm-share', '.mm-pk-h b', '.mm-mien', '.mm-imp')] == [1, 3, 1, 1]           # who dropped each package, mine, the import
    manage = '.mm-pk-t, .mm-pk-n, [data-mm=replace], [data-mm=remove], [data-mm=choose], .mm-note, .mm-attr'
    assert pg.evaluate(count, manage) == 0
    _banc.open_legend(pg, manage=True)
    assert pg.evaluate(count, manage) == 3 + 3 + 1 + 2 + 1 + 1 + 1
    # the choice of a mission is open, on a phone too: its list and the version at its foot, no "Manage"
    ch = shared(w, h, touch)
    ch.wait_for_selector('.mm-choix')
    assert not ch.evaluate("document.body.classList.contains('mm-plie')")
    assert ch.text_content('.mm-lg-h b') == 'Missions' and ch.evaluate(count, '.mm-lg-ger') == 0
    assert ch.is_visible('.mm-msn') and ch.evaluate(count, '.mm-foot') == 1 and ch.evaluate(count, '#mm-rp') == 1


# ---------------------------------------------------------------- (h) the files of the device do not move

def test_h_the_local_files_do_not_change_in_a_shared_session(shared):
    seed = {'mm.mm_packages_v1': json.dumps({'format': 'mm-packages-v1', 'packages': []}) + ' ', 'mm.route_layers_v1': json.dumps({'format': 'dcs-layers-v1', 'layers': [{'id': 'L1', 'name': 'Local', 'visible': True, 'source': {'kind': 'drawn', 'file': ''}, 'items': []}]}) + ' '}
    pg = shared(1280, 800, False, query=QUERY, setup=seed_depots, seed=seed, clock=True)
    settle(pg)
    keys = ('mm.mm_packages_v1', 'mm.route_layers_v1')
    before = pg.evaluate("ks => ks.map(k => __realLS.getItem(k))", list(keys))
    assert before == [seed[k] for k in keys]
    _banc.open_files(pg, ['package_berkut_v1.json'])
    refresh(pg)
    tap(pg, '[data-mm=star]')
    draw_point(pg)
    pg.clock.fast_forward(3500)
    settle(pg)
    assert pg.evaluate("CF_LAYERS.every(l => l.id !== 'L1')")                # the layer of the device is not in the page's list
    assert pg.evaluate("ks => ks.map(k => __realLS.getItem(k))", list(keys)) == before


# ---------------------------------------------------------------- (i) removing my own drawing

def mine_row(page):
    """The buttons of the row of my drawing: the first of my layers."""
    return page.evaluate("""() => { const l = drDrawn()[0]; const r = l && document.querySelector('[data-mm-ly="' + l.id + '"]');
      return r ? { id: l.id, acts: [...r.querySelectorAll('.mm-fl-b button')].map(b => b.dataset.mm) } : null; }""")


def until(page, js, tries=60):
    for _ in range(tries):
        if page.evaluate(js):
            return
        page.wait_for_timeout(50)
    raise AssertionError('never true: ' + js)


def test_i_remove_takes_my_whole_drawing_away(shared):
    pg = shared(1280, 800, False, query=QUERY, clock=True)
    srv = pg.mm_srv
    draw_point(pg)
    draw_point(pg, 35.2, 33.3)
    pg.clock.fast_forward(3500)
    pg.wait_for_timeout(150)
    settle(pg)
    refresh(pg)                                                               # the server says it has my deposit
    row = mine_row(pg)
    assert row['acts'] == ['lyeye', 'rename', 'drrm']                       # Remove comes after Rename
    mine_dep = [d for d in srv.depots[(srv.EV, srv.OC)] if d['mien']][0]
    sel = '[data-mm-ly="%s"] [data-mm=drrm]' % row['id']
    assert pg.text_content(sel) == 'Retirer' and 'mm-ly-rm' in pg.get_attribute(sel, 'class')
    tap(pg, sel)
    assert pg.text_content(sel) == 'Confirmer' and 'arm' in pg.get_attribute(sel, 'class').split()
    assert reqs(srv, 'DELETE') == []                                          # the first press sends nothing
    draw_point(pg, 35.3, 33.4)                                                # a change waits for its 3 s: Remove cancels it
    tap(pg, sel)
    until(pg, "drDrawn().length === 0")
    dels = reqs(srv, 'DELETE')
    assert len(dels) == 1 and dels[0]['path'] == '/api/depots/' + mine_dep['id']
    assert [d for d in srv.depots[(srv.EV, srv.OC)] if d['mien']] == []
    assert pg.query_selector('[data-mm=drrm]') is None and pg.query_selector('[data-mm=rename]') is None
    n_post, n_put = len(reqs(srv, 'POST')), len(reqs(srv, 'PUT'))
    pg.clock.fast_forward(5000)
    pg.wait_for_timeout(150)
    settle(pg)
    assert len(reqs(srv, 'POST')) == n_post and len(reqs(srv, 'PUT')) == n_put and len(reqs(srv, 'DELETE')) == 1
    draw_point(pg, 35.4, 33.5)
    pg.clock.fast_forward(3500)
    pg.wait_for_timeout(150)
    settle(pg)
    posts = reqs(srv, 'POST')
    assert len(posts) == n_post + 1 and posts[-1]['q'] == {'kind': 'calque', 'nom': 'Dessin de GROM'}
    assert [len(l['items']) for l in json.loads(posts[-1]['body'])['layers']] == [1]
    refresh(pg)
    assert len(reqs(srv, 'PUT')) == n_put and mine_row(pg)['acts'] == ['lyeye', 'rename', 'drrm']


def test_j_my_other_device_follows_the_removal(shared):
    a = shared(1280, 800, False, query=QUERY, clock=True)
    srv = a.mm_srv
    draw_point(a)
    a.clock.fast_forward(3500)
    a.wait_for_timeout(150)
    settle(a)
    refresh(a)
    b = shared(1280, 800, False, query=QUERY, clock=True, state=srv)
    settle(b)
    assert b.evaluate("drDrawn().map(l => l.items.length)") == [1]            # my drawing, found again on the other device

    def poke(p):
        p.evaluate("([e, o]) => __sse.emit({ type: 'invalidate', scope: 'depots', event_id: e, occ_date: o })", [srv.EV, srv.OC])
        p.wait_for_timeout(100)
        settle(p)

    def remove(p):
        tap(p, '[data-mm-ly="%s"] [data-mm=drrm]' % mine_row(p)['id'])
        tap(p, '[data-mm=drrm]')
        until(p, "drDrawn().length === 0")
    # a change waiting on the other device: the removal does not take it away, it goes as a new deposit
    draw_point(b, 35.2, 33.3)
    remove(a)
    poke(b)
    assert b.evaluate("drDrawn().reduce((n, l) => n + l.items.length, 0)") == 2
    n_post = len(reqs(srv, 'POST'))
    b.clock.fast_forward(3500)
    b.wait_for_timeout(150)
    settle(b)
    assert len(reqs(srv, 'POST')) == n_post + 1 and len([d for d in srv.depots[(srv.EV, srv.OC)] if d['mien']]) == 1
    poke(b)
    # nothing waiting: the drawing goes from the screen, and nothing is sent
    poke(a)
    assert a.evaluate("drDrawn().reduce((n, l) => n + l.items.length, 0)") == 2
    remove(a)
    n_post, n_put = len(reqs(srv, 'POST')), len(reqs(srv, 'PUT'))
    poke(b)
    assert b.evaluate("drDrawn().length") == 0 and b.query_selector('[data-mm=drrm]') is None
    b.clock.fast_forward(5000)
    b.wait_for_timeout(150)
    settle(b)
    assert len(reqs(srv, 'POST')) == n_post and len(reqs(srv, 'PUT')) == n_put


# ---------------------------------------------------------------- (k) a pilot present at a mission outside the window of "My missions"

def _outside(roster_key):
    """A mission that is not in my missions (the week the list covers): the occurrence says where I am in its roster."""
    def setup(srv):
        srv.missions = []
        srv.occ[(srv.EV, srv.OC)] = {'title': 'Op. Far Away', 'start_at_utc': '2027-01-20T19:00:00+00:00', 'map_name': 'Syria',
                                     'roster': {'present': [], 'maybe': [], 'absent': [], roster_key: [{'profile_id': '1', 'name': '[P1] GROM'}]}}
    return setup


def test_k_present_outside_the_week_deposits_a_maybe_stays_a_reader(shared):
    """Present in the roster of an occurrence out of the week: the title and day of the mission, no note of the maybe, a package goes to the list. Maybe: a reader, nothing sent.
    A mission within the week: the occurrence is never read."""
    pg = shared(1280, 800, False, query=QUERY, setup=_outside('present'))
    settle(pg)
    assert 'Op. Far Away · 20 JANV. · 20:00' in pg.text_content('.mm-mission') and pg.query_selector('.mm-maybe') is None
    assert len(reqs(pg.mm_srv, 'GET', r'/occurrences/[^/]+$')) == 1
    _banc.open_files(pg, ['package_caesar.json'])
    posts = reqs(pg.mm_srv, 'POST')
    assert len(posts) == 1 and posts[0]['q'] == {'kind': 'paquet', 'nom': 'package_caesar.json'} and posts[0]['body'] == CAESAR
    rd = shared(1280, 800, False, query=QUERY, setup=_outside('maybe'))
    settle(rd)
    assert rd.query_selector('.mm-maybe') is not None and 'Op. Far Away' not in rd.text_content('.mm-mission')
    assert len(reqs(rd.mm_srv, 'GET', r'/occurrences/[^/]+$')) == 1
    _banc.tap(rd, '#btn-open')              # a reader: the toast of the maybe, no file picker
    rd.wait_for_function("() => document.querySelector('#toast').textContent.includes('peut-être')")
    assert reqs(rd.mm_srv, 'POST') == []
    inside = shared(1280, 800, False, query=QUERY)
    settle(inside)
    assert inside.query_selector('.mm-maybe') is None and reqs(inside.mm_srv, 'GET', r'/occurrences/[^/]+$') == []
