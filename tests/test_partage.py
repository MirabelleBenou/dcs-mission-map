"""Mission Map shared through the Squadron Ready Room: the durable rules, one test each (a fake server in tests/_banc.py: the page, /api/*, and the stream)."""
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
    assert [r['who'] for r in rows] == ['Toi', 'VOLK', 'OREL']                                                   # the squadron prefix is taken off; mine reads « Toi »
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

def test_e_the_drawing_is_deposited_after_three_seconds(shared):
    pg = shared(1280, 800, False, query=QUERY, clock=True)
    srv = pg.mm_srv
    draw_point(pg)
    pg.clock.fast_forward(2000)
    assert reqs(srv, 'POST') == []
    draw_point(pg, 35.2, 33.3)
    pg.clock.fast_forward(2000)
    assert reqs(srv, 'POST') == []                          # 3 s from the LAST change
    pg.clock.fast_forward(1500)
    pg.wait_for_function("() => true")
    settle(pg)
    posts = reqs(srv, 'POST')
    assert len(posts) == 1 and posts[0]['q'] == {'kind': 'calque', 'nom': 'Dessin de GROM'}
    body = json.loads(posts[0]['body'])
    assert body['format'] == 'dcs-layers-v1' and [l['source']['kind'] for l in body['layers']] == ['drawn'] and len(body['layers'][0]['items']) == 2
    refresh(pg)
    draw_point(pg, 35.3, 33.4)
    pg.clock.fast_forward(3500)
    settle(pg)
    puts = reqs(srv, 'PUT')
    assert len(puts) == 1 and puts[0]['path'] == '/api/depots/' + srv.depots[(srv.EV, srv.OC)][0]['id'] and 'nom' not in puts[0]['q'] and len(reqs(srv, 'POST')) == 1
    pg.evaluate("CF_LAYERS.forEach(l => { l.items = []; }); persistLayers()")        # everything erased
    pg.clock.fast_forward(3500)
    settle(pg)
    assert len(reqs(srv, 'DELETE')) == 1 and srv.depots[(srv.EV, srv.OC)] == []


# ---------------------------------------------------------------- (f) the connection drops and comes back

def test_f_interruption_and_return(shared):
    pg = shared(1280, 800, False, query=QUERY, setup=seed_depots, clock=True)
    srv = pg.mm_srv
    settle(pg)
    flights = pg.evaluate("document.querySelectorAll('.mm-trace').length")
    assert flights >= 2 and not pg.evaluate("document.querySelector('#mm-share').classList.contains('off')")
    srv.sse_fail()
    assert pg.evaluate("document.querySelector('#mm-share').classList.contains('off')")
    assert pg.text_content('#mm-share span') == 'Partage interrompu' and _banc.toast(pg) == "Partage interrompu : la carte garde ce qu'elle a."
    assert pg.evaluate("document.querySelectorAll('.mm-trace').length") == flights                  # the map keeps what it has
    srv.down.add('list')
    n = len(srv.log)
    pg.clock.fast_forward(15500)
    pg.wait_for_timeout(100)
    assert len(srv.log) > n and pg.evaluate("document.querySelector('#mm-share').classList.contains('off')")
    srv.down.discard('list')
    srv.sse_open()
    pg.wait_for_function("() => !document.querySelector('#mm-share').classList.contains('off')")
    assert _banc.toast(pg) == 'Partage rétabli.' and pg.text_content('#mm-share span').startswith('Partagé')
    settle(pg)
    assert pg.evaluate("document.querySelectorAll('.mm-trace').length") == flights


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
