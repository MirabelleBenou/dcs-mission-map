"""The changes of the first try-out (build 2): the theatre of the Route Planner, the themes, the day mode, the lines of the flight board, the real full screen.

Same rules as test_mission_map.py: the DOM and what Leaflet drew, never a screenshot; external requests blocked; two sizes (1280 x 800 and 412 x 915 with a finger)
where a size matters. Every test ends with no console error and no page error (the `pages` fixture). What each test measured goes to MM_BANC (`record`)."""
import json

import pytest

import _banc
from _banc import (PACKAGES, SIZE_IDS, SIZES, assert_centred, board, check_places, flights, free_area, on_screen, open_files, pick_list, real_keys, record, reload, set_open, settle, tap,
                   toast, traces, top_settled)
from test_mission_map import GOOD, WAKE, fl_json, pkg, row

MOVED = 'Carte passée sur Caucase (Caucasus).'
CAUCASUS_ONLY = ['GROM']
SYRIA_FLIGHTS = ['CAESAR', 'SOKOL', 'GRACH', 'BERKUT']


@pytest.fixture(params=SIZES, ids=SIZE_IDS)
def size(request):
    return request.param


def theatre(pg):
    return pg.evaluate('RPMM.state().theatre')


def names(pg):
    return [f['name'] for f in flights(pg)]


def other_line(pg):
    e = pg.query_selector('.mm-oth')
    return e.text_content().strip() if e else None


def two_theatres(pages, size, **kw):
    """The three Syria packages, then the Caucasus one: the map is on Caucasus."""
    w, h, touch = size
    pg = pages(w, h, touch, **kw)
    open_files(pg, PACKAGES)
    open_files(pg, ['package_grom_caucasus.json'])
    return pg


def bar_pick(pg, kind, index):
    """The list of the bar (theatre or theme): by its button when the bar shows it, else by the ⋯ menu; the option at index."""
    trig = '[aria-controls="tbm-list-%s"]' % kind
    if pg.evaluate("(s => { const e = document.querySelector(s); return !!e && getComputedStyle(e).display !== 'none'; })", trig):
        tap(pg, trig)
    else:
        tap(pg, '#tb-more-btn')
        label = {'theatre': 'Théâtre', 'theme': 'Thème'}[kind]
        tap(pg, '.tb-more-panel li:has-text("%s")' % label)
    pg.wait_for_selector('#tbm-list-%s' % kind)
    tap(pg, '#tbm-list-%s li[data-i="%d"]' % (kind, index))


def option_index(pg, value):
    return pg.evaluate("v => [...document.getElementById('theatre').options].findIndex(o => o.value === v)", value)


# ---------------------------------------------------------------- 1 · the theatre, as the Route Planner with its routes

def test_theatres_one_at_a_time(pages, size):
    pg = two_theatres(pages, size)
    assert MOVED in toast(pg) and theatre(pg) == 'Caucasus'
    assert names(pg) == CAUCASUS_ONLY and pg.evaluate('document.querySelectorAll("[data-mm-pk]").length') == 1
    assert pg.text_content('#mm-sec-pk .mm-sec-h small') == '1 vol'
    assert len(traces(pg)) == 1 and {t['flight'].split('|')[1] for t in traces(pg)} == {'GROM'}
    assert other_line(pg) == 'Autres théâtres : Syrie (3)'
    back = _banc.open_legend(pg)
    btn = pg.evaluate("(b => [b.getBoundingClientRect().height, b.dataset.id])(document.querySelector('.mm-oth button'))")
    back()
    assert btn[0] >= 44 and btn[1] == 'Syria'
    tap(pg, '.mm-oth button')                                              # its name: the map goes there, with its flights and its traces only
    assert theatre(pg) == 'Syria' and names(pg) == SYRIA_FLIGHTS
    assert {t['flight'].split('|')[1] for t in traces(pg)} == set(SYRIA_FLIGHTS) and len(traces(pg)) == 4
    assert pg.text_content('#mm-sec-pk .mm-sec-h small') == '4 vols' and other_line(pg) == 'Autres théâtres : Caucase (1)'
    record('theatres_syria_%dx%d' % size[:2], {'theatre': theatre(pg), 'packages_listed': pg.evaluate('document.querySelectorAll("[data-mm-pk]").length'), 'traces': len(traces(pg)), 'line': other_line(pg)})
    pg.evaluate("setLang('en')")
    assert other_line(pg) == 'Other theatres: Caucasus (1)'
    record('theatres_%dx%d' % size[:2], {'caucasus': CAUCASUS_ONLY, 'syria': SYRIA_FLIGHTS, 'line': other_line(pg), 'button_height': btn[0], 'toast': MOVED})


def test_the_other_theatres_line_follows_the_order_of_the_list(pages, tmp_path):
    pg = pages(1280, 800, False)
    gulf = tmp_path / 'gulf.json'
    gulf.write_text(json.dumps(pkg('x', [fl_json('GULF', GOOD)], theatre='PersianGulf')), encoding='utf-8')
    open_files(pg, ['package_caesar.json', 'package_sokol_grach.json', gulf, 'package_grom_caucasus.json'])
    assert theatre(pg) == 'Caucasus' and other_line(pg) == 'Autres théâtres : Syrie (2) · Golfe Persique (1)'      # the packages, not the flights; the order of the options
    assert pg.evaluate("[...document.querySelectorAll('.mm-oth button')].map(b => b.dataset.id)") == ['Syria', 'PersianGulf']
    tap(pg, '.mm-oth button:nth-of-type(2)')
    assert theatre(pg) == 'PersianGulf' and names(pg) == ['GULF'] and other_line(pg) == 'Autres théâtres : Caucase (1) · Syrie (2)'


def two_tabs_one_storage(pages, size, tries=8):
    """The page of two_theatres and a second tab of the same browser on the same file, the two on the same localStorage.
    The pages are file:// pages (origin "null" for the page, shared storage only by Chromium's grace): in about one launch out of six or eight this Chromium
    gives the second tab a storage of its own (it stays so for the life of both tabs, and a reload does not always mend it), and then no `storage` event
    can ever cross. That is a property of the browser, not of the page: it shows at once, as the second tab not finding the packages the first one
    wrote. Such a pair is dropped and a new one is made; nothing is waited for blindly."""
    for _ in range(tries):
        pg = two_theatres(pages, size)
        pg2 = pg.context.new_page()
        pg2.on('pageerror', lambda e: pg.mm_errors.append('tab2: ' + str(e)))
        pg2.goto(_banc.DIST.as_uri())
        pg2.evaluate('RPMM.ready')
        if pg.evaluate("__realLS.getItem('mm.mm_packages_v1')") is not None and pg2.evaluate("__realLS.getItem('mm.mm_packages_v1')") is not None:
            return pg, pg2
        pg.context.close()                                                  # a context of its own: it takes both tabs
    pytest.fail('second tab never shared the storage of the first in %d tries' % tries)


def test_theatre_changes_from_everywhere(pages, size):
    """The <select>, the list of the bar, another tab, the page itself: the panel and the map follow each time."""
    pg, pg2 = two_tabs_one_storage(pages, size)
    assert theatre(pg) == 'Caucasus' and names(pg) == CAUCASUS_ONLY
    sel = pg.evaluate("el => [getComputedStyle(el).pointerEvents, el.tabIndex, el.hasAttribute('aria-disabled')]", pg.query_selector('#theatre'))
    trig = pg.evaluate("el => [getComputedStyle(el).pointerEvents, el.tabIndex, el.hasAttribute('aria-disabled')]", pg.query_selector('[aria-controls="tbm-list-theatre"]'))
    assert sel == ['auto', 0, False] and trig == ['auto', 0, False]       # the selector is no longer inert
    pg.evaluate("el => { el.value = 'Syria'; el.dispatchEvent(new Event('change', { bubbles: true })); }", pg.query_selector('#theatre'))
    assert theatre(pg) == 'Syria' and names(pg) == SYRIA_FLIGHTS and len(traces(pg)) == 4
    bar_pick(pg, 'theatre', option_index(pg, 'Caucasus'))                   # the list of the bar
    assert theatre(pg) == 'Caucasus' and names(pg) == CAUCASUS_ONLY and len(traces(pg)) == 1
    # another tab of the same browser changes the theatre
    pg2.evaluate("RPMM.setTheatre('Syria')")
    pg.wait_for_function("() => RPMM.state().theatre === 'Syria'")
    pg.wait_for_function("() => document.querySelectorAll('[data-mm-fl]').length === 4")
    assert names(pg) == SYRIA_FLIGHTS and len(traces(pg)) == 4 and other_line(pg) == 'Autres théâtres : Caucase (1)'
    record('theatre_from_everywhere_%dx%d' % size[:2], {'select': sel, 'trigger': trig, 'after_other_tab': {'theatre': theatre(pg), 'flights': names(pg), 'traces': len(traces(pg))}})
    pg2.close()


def test_open_many_files_the_last_theatre_wins(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_grom_caucasus.json', 'package_caesar.json'])
    assert theatre(pg) == 'Syria' and toast(pg) == 'Carte passée sur Syrie (Syria).' and names(pg) == ['CAESAR']
    assert other_line(pg) == 'Autres théâtres : Caucase (1)'
    pg.evaluate('document.getElementById("toast").textContent = ""')
    open_files(pg, ['package_sokol_grach.json'])                                # the map is on that theatre already: no message
    assert toast(pg) == '' and theatre(pg) == 'Syria' and names(pg) == ['CAESAR', 'SOKOL', 'GRACH']


def test_replace_by_another_theatre(pages, tmp_path):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json', 'package_sokol_grach.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, row('GRACH') + ' [data-mm=eye]')
    caesar_pk = '[data-mm-pk]:has([data-mm-fl$="|CAESAR"])'
    with pg.expect_file_chooser() as fc:
        tap(pg, caesar_pk + ' [data-mm=replace]')
    fc.value.set_files([str(_banc.SAMPLES / 'package_grom_caucasus.json')])
    _banc.wait_idle(pg)
    assert toast(pg) == MOVED and theatre(pg) == 'Caucasus' and names(pg) == CAUCASUS_ONLY
    assert json.loads(pg.evaluate("localStorage.getItem('mm_mine_v2')")) == {}          # the star of the old package is lost
    assert other_line(pg) == 'Autres théâtres : Syrie (1)'
    # a flight of the same name keeps its hidden state, even across theatres; the colour and the letter follow its rank, not its name
    d = json.loads((_banc.SAMPLES / 'package_sokol_grach.json').read_text(encoding='utf-8'))
    d['theatre'] = 'Caucasus'
    d['missionDate'] = '2026-12-13'
    p = tmp_path / 'sg_cauc.json'
    p.write_text(json.dumps(d), encoding='utf-8')
    tap(pg, '.mm-oth button')
    hid = {f['name']: f['hidden'] for f in flights(pg)}
    assert hid['GRACH'] is True
    sg = '[data-mm-pk]:has([data-mm-fl$="|SOKOL"])'
    with pg.expect_file_chooser() as fc2:
        tap(pg, sg + ' [data-mm=replace]')
    fc2.value.set_files([str(p)])
    _banc.wait_idle(pg)
    assert theatre(pg) == 'Caucasus'
    now = {f['name']: (f['color'], f['hidden']) for f in flights(pg)}
    ranks = pg.evaluate("Array.from({ length: 6 }, (_, k) => routeMark(k).color)")
    assert now['GRACH'][1] is True and [c for c, _ in now.values()] == ['rgb(%d, %d, %d)' % tuple(bytes.fromhex(c[1:])) for c in ranks[:len(now)]], now


def test_one_star_per_theatre(pages, size):
    pg = two_theatres(pages, size)
    tap(pg, row('GROM') + ' [data-mm=star]')                                # the star of Caucasus
    tap(pg, '.mm-oth button')
    tap(pg, row('CAESAR') + ' [data-mm=star]')                              # the star of Syria: the other one stays
    stored = json.loads(pg.evaluate("localStorage.getItem('mm_mine_v2')"))
    assert sorted(stored) == ['Caucasus', 'Syria'] and stored['Syria'].endswith('|CAESAR') and stored['Caucasus'].endswith('|GROM')
    assert [f['name'] for f in flights(pg) if f['mine']] == ['CAESAR']
    pg = reload(pg)                                                          # the Route Planner reopens its theatre: Syria
    back = _banc.open_legend(pg)
    pg.wait_for_selector('[data-mm-fl]')
    back()
    assert theatre(pg) == 'Syria' and names(pg) == SYRIA_FLIGHTS and [f['name'] for f in flights(pg) if f['mine']] == ['CAESAR']
    tap(pg, '.mm-oth button')
    assert names(pg) == CAUCASUS_ONLY and [f['name'] for f in flights(pg) if f['mine']] == ['GROM']
    # a star on a flight chooses it for its theatre only; ✈ Flight takes the star of the theatre shown
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.body.classList.contains("mm-vol")')
    set_open(pg, True)
    b = board(pg)
    assert b['label'][0].startswith('Prochain 1/') and {r['key'].split('|')[-1] for r in b['rows']} == {'GROM'}
    tap(pg, '#mm-vol')
    tap(pg, '.mm-oth button')
    tap(pg, row('CAESAR') + ' [data-mm=star]')                              # off: no star left in Syria
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.body.classList.contains("mm-vol")')
    got = pick_list(pg)
    assert got['title'] == 'Quel est ton vol ?' and [r['name'] for r in got['rows']] == SYRIA_FLIGHTS, got
    tap(pg, '#mm-vol')
    assert sorted(json.loads(pg.evaluate("localStorage.getItem('mm_mine_v2')"))) == ['Caucasus']
    record('stars_%dx%d' % size[:2], {'stored': stored})


def test_the_first_star_key_is_migrated(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json', 'package_grom_caucasus.json'])
    tap(pg, row('GROM') + ' [data-mm=star]')
    key = json.loads(pg.evaluate("localStorage.getItem('mm_mine_v2')"))['Caucasus']
    pg.evaluate("""key => { __realLS.removeItem('mm.mm_mine_v2'); __realLS.setItem('mm.mm_mine_v1', JSON.stringify({ format: 'mm-mine-v1', key })); }""", key)
    pg = reload(pg)
    pg.wait_for_selector('[data-mm-fl]')
    assert json.loads(pg.evaluate("localStorage.getItem('mm_mine_v2')")) == {'Caucasus': key}
    assert pg.evaluate("localStorage.getItem('mm_mine_v1')") is None and 'mm.mm_mine_v1' not in real_keys(pg)
    assert [f['name'] for f in flights(pg) if f['mine']] == ['GROM']


def test_a_theatre_change_ends_flight_mode(pages, size):
    pg = two_theatres(pages, size, init=WAKE)
    tap(pg, row('GROM') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.body.classList.contains("mm-vol")')
    pg.evaluate("el => { el.value = 'Syria'; el.dispatchEvent(new Event('change', { bubbles: true })); }", pg.query_selector('#theatre'))
    assert not pg.evaluate('document.body.classList.contains("mm-vol")') and theatre(pg) == 'Syria'
    assert pg.evaluate('__wake.sentinels.every(s => s.released)')
    assert names(pg) == SYRIA_FLIGHTS


# ---------------------------------------------------------------- 2 · the themes, the bar, the day mode

def bar_state(pg):
    return pg.evaluate("""() => { const tb = document.querySelector('.toolbar'), tr = tb.getBoundingClientRect(), v = document.getElementById('mm-vol'), vr = v.getBoundingClientRect();
      const th = document.querySelector('[aria-controls="tbm-list-theme"]'), thr = th.getBoundingClientRect();
      let off = false; for (let e = v; e && e !== tb; e = e.parentElement) if (e.hasAttribute('data-mp-off')) off = true;
      return { client: tb.clientWidth, scroll: tb.scrollWidth, vol: [getComputedStyle(v).display !== 'none', !off, Math.round(vr.left), Math.round(vr.right), Math.round(vr.width)],
        in_bar: vr.left >= tr.left && vr.right <= tr.right, theme: [getComputedStyle(th).display !== 'none', Math.round(thr.right)],
        more: !!document.getElementById('tb-more-btn') && !document.getElementById('tb-more-btn').hasAttribute('data-mp-off') }; }""")


@pytest.mark.parametrize('w,touch', [(360, True), (412, True), (768, True), (1280, False)], ids=['360', '412', '768', '1280'])
@pytest.mark.parametrize('lang', ['fr-FR', 'en-US'])
def test_the_bar_keeps_flight_mode_and_has_the_theme(pages, w, touch, lang):
    pg = pages(w, 915 if touch else 800, touch, lang=lang)
    st = bar_state(pg)
    assert st['scroll'] <= st['client'], st                                    # no overflow
    assert st['vol'][:2] == [True, True] and st['in_bar'] and st['vol'][4] >= 44, st          # ✈ Flight is in the bar, never in ⋯
    assert st['theme'][0] is (w >= 768), st                                    # the theme button is in the bar on a wide screen, in ⋯ on a phone
    assert st['more'] is (w < 768), st
    if w >= 768:
        assert st['theme'][1] <= st['client']
    record('bar_%d_%s' % (w, lang[:2]), st)


@pytest.mark.parametrize('w,touch', [(412, True), (1280, False)], ids=['412', '1280'])
def test_the_theme_is_chosen_and_kept(pages, w, touch):
    pg = pages(w, 915 if touch else 800, touch)
    assert pg.evaluate('document.body.dataset.theme') == 'cw-nato'
    if w < 768:                                                                # on a phone, the ⋯ menu has the entry that opens the list of themes
        tap(pg, '#tb-more-btn')
        assert pg.evaluate("[...document.querySelectorAll('.tb-more-panel li')].map(l => l.textContent)")[0].startswith('Thème graphique')
        tap(pg, '#tb-more-btn')
    bar_pick(pg, 'theme', 1)
    assert pg.evaluate('document.body.dataset.theme') == 'cw-soviet'
    pg = reload(pg)
    record('theme_%d' % w, {'theme_after_reload': pg.evaluate('document.body.dataset.theme'), 'theme_v1': pg.evaluate("localStorage.getItem('theme_v1')")})
    assert pg.evaluate('document.body.dataset.theme') == 'cw-soviet' and pg.evaluate("localStorage.getItem('theme_v1')") == 'cw-soviet'
    assert pg.evaluate("localStorage.getItem('mm.theme_v1')") is None and 'mm.theme_v1' in real_keys(pg)


def var_color(pg, name):
    return pg.evaluate("""n => { const d = document.createElement('div'); d.style.background = 'var(' + n + ')'; document.body.appendChild(d);
      const c = getComputedStyle(d).backgroundColor; d.remove(); return c; }""", name)


def test_day_mode(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch, init=WAKE)
    open_files(pg, ['package_caesar.json'])
    bar_pick(pg, 'theme', 1)                                                   # cw-soviet: not the default colours
    tb_plain = pg.evaluate("(() => { const s = getComputedStyle(document.querySelector('.toolbar')); return [s.backgroundColor, s.backgroundImage]; })()")
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert pg.query_selector('#mm-band [data-mm=day]') is None                  # the day button stands on the map, not on the board
    night = pg.evaluate("""() => { const q = s => getComputedStyle(document.querySelector(s)), b = document.getElementById('mm-dayb'), r = b.getBoundingClientRect(), m = document.getElementById('map').getBoundingClientRect();
      return { tag: q('#mm-envol').backgroundColor, band: q('#mm-band').backgroundColor, tiles: q('#map .leaflet-tile-pane').filter, icon: b.innerHTML, title: b.title, aria: b.getAttribute('aria-label'),
        size: [r.width, r.height], on_map: r.left >= m.left && r.right <= m.right && r.top >= m.top && r.bottom <= m.bottom, jour: document.body.classList.contains('mm-jour') }; }""")
    assert night['tag'] == 'rgb(36, 16, 11)' and night['band'] != var_color(pg, '--paper-light') and night['tiles'] != 'none' and night['jour'] is False
    assert night['icon'].startswith('<svg') and (night['title'], night['aria']) == ('Mode jour', 'Mode jour') and night['size'][0] >= 44 and night['size'][1] >= 44 and night['on_map']
    tap(pg, '#mm-dayb')
    day = pg.evaluate("""() => { const q = s => getComputedStyle(document.querySelector(s)), b = document.getElementById('mm-dayb');
      return { bar: q('.toolbar').display, tag: q('#mm-envol').backgroundColor, band: q('#mm-band').backgroundColor, ink: q('#mm-band .bd-t > b').color, tiles: q('#map .leaflet-tile-pane').filter, mapbg: q('#map').backgroundColor,
        icon: b.innerHTML, title: b.title, aria: b.getAttribute('aria-label'), vol: document.body.classList.contains('mm-vol'), jour: document.body.classList.contains('mm-jour'),
        panel: document.getElementById('panel').offsetParent }; }""")
    assert day['jour'] and day['vol'] and day['bar'] == 'none' and day['tag'] == 'rgb(232, 176, 74)'      # no bar; the tag is amber by day
    assert day['band'] == var_color(pg, '--paper-light') and day['ink'] == var_color(pg, '--ink')
    assert day['tiles'] == 'none' and day['mapbg'] != 'rgb(13, 8, 6)' and day['panel'] is None          # same layout, no darkening
    settle(pg)
    check_places(pg, w > h)
    assert day['icon'].startswith('<svg') and day['icon'] != night['icon'] and (day['title'], day['aria']) == ('Mode nuit', 'Mode nuit')
    assert pg.evaluate("localStorage.getItem('mm_day_v1')") == '1'
    assert pg.evaluate('document.querySelectorAll(".mm-leg").length') == 1 and board(pg)['name'] == 'WP1'     # the leg and the next point are still there
    pg = reload(pg)
    pg.wait_for_selector('#mm-band .d3')
    assert pg.evaluate('document.body.classList.contains("mm-jour") && document.body.classList.contains("mm-vol")') and pg.evaluate("localStorage.getItem('mm_day_v1')") == '1'
    tap(pg, '#mm-dayb')                                                         # back to the night
    back = pg.evaluate("[getComputedStyle(document.querySelector('#mm-envol')).backgroundColor, getComputedStyle(document.querySelector('#map .leaflet-tile-pane')).filter, localStorage.getItem('mm_day_v1')]")
    assert back[0] == 'rgb(36, 16, 11)' and back[1] != 'none' and back[2] is None and not pg.evaluate('document.body.classList.contains("mm-jour")')
    tap(pg, '#mm-vol')                                                          # out of flight mode, the bar is the one of the page without it, for the same theme
    assert pg.evaluate("(() => { const s = getComputedStyle(document.querySelector('.toolbar')); return [s.backgroundColor, s.backgroundImage]; })()") == tb_plain
    record('day_%dx%d' % (w, h), {'night': night, 'day': day, 'back': back})


# ---------------------------------------------------------------- 3 · the lines of the board

def card_lines(pg):
    return pg.evaluate("[...document.querySelectorAll('#mm-band [data-f]')].map(e => e.dataset.f)")


def boxes(pg):
    return pg.evaluate("[...document.querySelectorAll('#mm-band input[type=checkbox]')].map(i => [i.dataset.fl, i.checked, i.disabled, i.parentElement.textContent.trim(), i.parentElement.getBoundingClientRect().height])")


def stored_lines(pg):
    return json.loads(pg.evaluate("localStorage.getItem('mm_fiche_v1')"))


def test_the_gear_of_the_card(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    set_open(pg, True)
    tap(pg, '#mm-band [data-mm=pass]')                                          # the second leg: the lines that the default settings offer (no variation: true heading)
    assert card_lines(pg) == ['mgrs', 'diss', 'geo']
    g = pg.evaluate("""() => { const g = document.querySelector('#mm-band [data-mm=fg]'), r = g.getBoundingClientRect();
      return { text: g.textContent, pressed: g.getAttribute('aria-pressed'), size: [r.width, r.height] }; }""")
    assert g['text'] == 'Lignes de la planchette' and g['pressed'] == 'false' and g['size'][0] >= 44 and g['size'][1] >= 44
    tap(pg, '#mm-band [data-mm=fg]')
    got = boxes(pg)
    assert [b[0] for b in got] == ['mgrs', 'diss', 'geo', 'var'] and all(b[1] and not b[2] and b[4] >= 44 for b in got)
    assert [b[3] for b in got] == ['MGRS', 'DISS-15', 'Géographiques', 'Déclinaison'] and card_lines(pg) == []
    assert pg.get_attribute('#mm-band [data-mm=fg]', 'aria-pressed') == 'true' and pg.text_content('#mm-band [data-mm=chg]') == 'Changer de vol'
    tap(pg, '#mm-band [data-fl=geo]')
    tap(pg, '#mm-band [data-fl=diss]')
    assert sorted(stored_lines(pg)) == ['diss', 'geo']
    tap(pg, '#mm-band [data-mm=fg]')                                            # the gear again: the lines, without the two
    assert card_lines(pg) == ['mgrs']
    # every box can be empty
    tap(pg, '#mm-band [data-mm=fg]')
    tap(pg, '#mm-band [data-fl=mgrs]')
    tap(pg, '#mm-band [data-fl=var]')
    assert [b[1:3] for b in boxes(pg)] == [[False, False]] * 4
    assert sorted(stored_lines(pg)) == ['diss', 'geo', 'mgrs', 'var']
    pg = reload(pg)
    pg.wait_for_selector('#mm-band .d3')
    set_open(pg, True)
    assert card_lines(pg) == [] and board(pg)['figs'][0][0] == 'cap vrai'       # no line: the three figures and the list stay
    # a line that the type, the theatre or the point does not offer stays absent, ticked or not: the departure has no DISS-15 line, a true heading no variation
    tap(pg, '#mm-band [data-mm=fg]')
    tap(pg, '#mm-band [data-fl=diss]')
    tap(pg, '#mm-band [data-fl=var]')
    tap(pg, '#mm-band [data-mm=fg]')
    assert card_lines(pg) == ['diss']
    point(pg, 'CAESAR', 0)
    assert card_lines(pg) == []
    pg.evaluate("Object.assign(RPMM.state().navDisplay, { ref: 'mag', mode: 'manual', decl: '5' })")
    tap(pg, '#mm-band [data-mm=nx]')
    assert card_lines(pg) == ['diss', 'var']
    record('gear_%dx%d' % (w, h), {'lines': card_lines(pg), 'stored': pg.evaluate("localStorage.getItem('mm_fiche_v1')")})


def test_a_stored_list_with_the_values_of_an_earlier_version_is_read(pages):
    """The list stored by the card of an earlier version may name the lines that are gone (the leg, the altitude): they are ignored without error, the others are kept, and the list
    may hide every line."""
    for stored, lines, ticked in ((['mgrs', 'geo', 'leg', 'diss', 'alt'], [], [False, False, False, True]), (['leg', 'alt'], ['mgrs', 'diss', 'geo'], [True, True, True, True])):
        pg = pages(1280, 800, False, seed={'mm.mm_fiche_v1': json.dumps(stored)})
        open_files(pg, ['package_caesar.json'])
        tap(pg, row('CAESAR') + ' [data-mm=star]')
        tap(pg, '#mm-vol')
        tap(pg, '#mm-band [data-mm=pass]')
        assert card_lines(pg) == lines, stored
        tap(pg, '#mm-band [data-mm=fg]')
        assert [b[1] for b in boxes(pg)] == ticked, stored


def test_the_card_recentres_after_the_settings_open(pages):
    """The settings take height on an upright screen: the map moves only if the point was in its free part before the gesture and is not any more. With no line ticked the board is low, so
    that the settings make it grow."""
    pg = pages(412, 915, True, seed={'mm.mm_fiche_v1': json.dumps(['mgrs', 'diss', 'geo', 'var'])})
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    top_settled(pg)
    set_open(pg, True)
    tap(pg, '#mm-band [data-mm=pass]')
    settle(pg)
    at = lambda: on_screen(pg, 'CAESAR', 2)          # noqa: E731
    center = "[map.getCenter().lat, map.getCenter().lng, map.getZoom()]"
    free = lambda c, a: a['left'] <= c[0] <= a['right'] and a['top'] <= c[1] <= a['bottom']          # noqa: E731

    def place(y):
        """The map moved by hand: the next point at that height of the screen."""
        x0, y0 = at()
        pg.evaluate('d => map.panBy(d, { animate: false })', [x0 - 150, y0 - y])
        settle(pg)
    place(free_area(pg)['bottom'] - 20)                     # near the foot of the free part: the settings will cover it
    low, before, height = at(), pg.evaluate(center), check_places(pg, False)['band']['height']
    assert free(low, free_area(pg))
    tap(pg, '#mm-band [data-mm=fg]')
    settle(pg)
    got = check_places(pg, False)
    assert got['band']['height'] > height + 40 and low[1] > got['band']['top'], (got['band'], low)          # where the point stood is now under the board
    assert pg.evaluate(center) != before and free(at(), free_area(pg)), (at(), free_area(pg))
    assert pg.evaluate(center)[2] == before[2]
    tap(pg, '#mm-band [data-mm=fg]')                        # closed: the point was in the free part and stays in it, nothing moves
    settle(pg)
    assert free(at(), free_area(pg))
    # a second case: the map moved by hand, the point out of the free part: neither the settings nor a box bring it back
    place(free_area(pg)['top'] - 60)
    away = at()
    assert not free(away, free_area(pg))
    for act in ('[data-mm=fg]', '[data-fl=mgrs]', '[data-mm=fg]'):
        tap(pg, '#mm-band ' + act)
        settle(pg)
        assert all(abs(a - b) <= 1 for a, b in zip(at(), away)), (act, at(), away)          # the point has not moved on the screen
    record('recentre_card', {'low': low, 'after': at(), 'away': away})


def test_the_new_texts_follow_the_language(pages):
    pg = pages(1280, 800, False, lang='en-US')
    open_files(pg, ['package_caesar.json', 'package_grom_caucasus.json'])
    tap(pg, '.mm-oth button')
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert pg.evaluate("[document.getElementById('mm-dayb').title, document.querySelector('#mm-band [data-mm=fg]').textContent, document.getElementById('mm-aim').title]") == ['Day mode', 'Board lines', 'Recentre']
    tap(pg, '#mm-band [data-mm=fg]')
    assert pg.evaluate("[...document.querySelectorAll('#mm-band label')].map(l => l.textContent.trim())") == ['MGRS', 'DISS-15', 'Latitude/longitude', 'Variation']
    assert pg.text_content('#mm-band [data-mm=chg]') == 'Change flight'
    tap(pg, '#mm-dayb')
    assert pg.get_attribute('#mm-dayb', 'aria-label') == 'Night mode'
    tap(pg, '#mm-vol')
    assert other_line(pg) == 'Other theatres: Caucasus (1)'
    pg.evaluate("setLang('fr')")
    assert other_line(pg) == 'Autres théâtres : Caucase (1)'


# ---------------------------------------------------------------- 4 · the full screen

SPY = """
(() => {
  const fs = window.__fs = { req: 0, exit: 0, el: null, reject: false, calls: [] };
  Object.defineProperty(Document.prototype, 'fullscreenElement', { configurable: true, get() { return fs.el; } });
  Element.prototype.requestFullscreen = function () {
    fs.req++; fs.calls.push('request:' + this.tagName);
    if (fs.reject) return Promise.reject(new TypeError('denied'));
    fs.el = this; document.dispatchEvent(new Event('fullscreenchange'));
    return Promise.resolve();
  };
  Document.prototype.exitFullscreen = function () {
    fs.exit++; fs.calls.push('exit');
    fs.el = null; document.dispatchEvent(new Event('fullscreenchange'));
    return Promise.resolve();
  };
})();
"""


def fs(pg):
    return pg.evaluate('[__fs.req, __fs.exit, !!__fs.el]')


def test_the_map_button_asks_for_the_full_screen(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch, init=SPY + WAKE)
    open_files(pg, ['package_caesar.json'])
    assert pg.evaluate('document.fullscreenEnabled') in (True, False)
    full = lambda: pg.evaluate('document.body.classList.contains("rp-mapfull")')       # noqa: E731
    tap(pg, '.rp-full-btn')
    settle(pg)
    assert full() and fs(pg) == [1, 0, True] and pg.evaluate('__fs.calls') == ['request:HTML']      # the button keeps its job, and asks for the whole page
    tap(pg, '.rp-full-btn')
    settle(pg)
    assert not full() and fs(pg) == [1, 1, False]
    # flight mode: asked inside the touch, and left with the mode
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert fs(pg) == [2, 1, True]
    tap(pg, '#mm-vol')
    assert fs(pg) == [2, 2, False] and not pg.evaluate('document.body.classList.contains("mm-vol")')
    # the system leaves the full screen (Android back, Esc): outside flight mode the full map goes with it, inside it the mode stays
    tap(pg, '.rp-full-btn')
    settle(pg)
    assert full() and fs(pg) == [3, 2, True]
    pg.evaluate("() => { __fs.el = null; document.dispatchEvent(new Event('fullscreenchange')); }")
    assert not full() and fs(pg) == [3, 2, False]                                # no exit call: the system had left already
    tap(pg, '#mm-vol')
    assert fs(pg) == [4, 2, True]
    pg.evaluate("() => { __fs.el = null; document.dispatchEvent(new Event('fullscreenchange')); }")
    assert pg.evaluate('document.body.classList.contains("mm-vol")') and fs(pg)[1] == 2
    tap(pg, '#mm-vol')                                                           # nothing of Mission Map's is left active: no exit call
    assert fs(pg) == [4, 2, False]
    record('fullscreen_spy_%dx%d' % (w, h), {'calls': pg.evaluate('__fs.calls'), 'fullscreenElement_real': None})


def test_a_refused_full_screen_changes_nothing_and_says_nothing(pages):
    pg = pages(412, 915, True, init=SPY)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    pg.evaluate('__fs.reject = true')
    tap(pg, '.rp-full-btn')
    settle(pg)
    pg.wait_for_function('() => __fs.req === 1')
    assert pg.evaluate('document.body.classList.contains("rp-mapfull")')       # the Route Planner's own behaviour stays
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.body.classList.contains("mm-vol")') and pg.evaluate('__fs.req') == 2
    tap(pg, '#mm-vol')
    assert pg.evaluate('__fs.exit') == 0                                          # nothing was entered: nothing to leave
    tap(pg, '.rp-full-btn')
    settle(pg)
    assert pg.evaluate('__fs.exit') == 0 and not pg.evaluate('document.body.classList.contains("rp-mapfull")')


def test_without_a_full_screen_api_nothing_more_happens(pages):
    init = "Object.defineProperty(Document.prototype, 'fullscreenEnabled', { configurable: true, get() { return false; } }); Object.defineProperty(Document.prototype, 'webkitFullscreenEnabled', { configurable: true, get() { return false; } });" + SPY
    pg = pages(412, 915, True, init=init)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '.rp-full-btn')
    settle(pg)
    assert pg.evaluate('document.body.classList.contains("rp-mapfull")') and pg.evaluate('__fs.req') == 0
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.body.classList.contains("mm-vol")') and pg.evaluate('__fs.req') == 0


def test_the_full_screen_in_real_chromium(pages):
    """No spy on the request: what headless Chromium does is read and given to the report (it may refuse); the page must stay clean either way."""
    pg = pages(412, 915, True, init="window.__calls = []; const r = Element.prototype.requestFullscreen; Element.prototype.requestFullscreen = function () { __calls.push('request'); return r.apply(this, arguments); };")
    open_files(pg, ['package_caesar.json'])
    tap(pg, '.rp-full-btn')
    settle(pg)
    pg.wait_for_timeout(500)
    state = pg.evaluate("({ enabled: document.fullscreenEnabled, element: document.fullscreenElement && document.fullscreenElement.tagName, calls: __calls, mapfull: document.body.classList.contains('rp-mapfull') })")
    assert state['calls'] == ['request'] and state['mapfull'] is True
    tap(pg, '.rp-full-btn')
    settle(pg)
    pg.wait_for_timeout(300)
    after = pg.evaluate("({ element: document.fullscreenElement && document.fullscreenElement.tagName, mapfull: document.body.classList.contains('rp-mapfull') })")
    assert after['mapfull'] is False and after['element'] is None
    record('fullscreen_real', {'after_request': state, 'after_leave': after})


def test_the_full_screen_button_is_reachable_in_flight_mode(pages, size):
    """In flight mode the button only shows once the system has left the full screen: then it is neither hidden nor covered, and a touch asks for the full screen again."""
    w, h, touch = size
    pg = pages(w, h, touch, init=SPY)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert fs(pg) == [1, 0, True] and not pg.is_visible('.rp-full-btn')           # obtained: nothing to ask
    pg.evaluate("() => { __fs.el = null; document.dispatchEvent(new Event('fullscreenchange')); }")
    top = pg.evaluate("""() => { const b = document.querySelector('.rp-full-btn'), r = b.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return { shown: b.getClientRects().length > 0, size: [r.width, r.height], hit: e === b || b.contains(e) }; }""")
    assert top['shown'] and top['hit'] and top['size'][0] >= 30
    tap(pg, '.rp-full-btn')
    settle(pg)
    assert fs(pg) == [2, 0, True] and not pg.is_visible('.rp-full-btn')
    record('fullscreen_button_in_flight_%dx%d' % (w, h), top)


# ================================================================ the second try-out (build 3)

def in_vol(pg):
    return pg.evaluate('document.body.classList.contains("mm-vol")')


def no_flight(pg):
    """Flight mode without a chosen flight: the list of the flights on the board, and what stands on the map."""
    got = pick_list(pg)
    assert got is not None, 'the board does not show the list of the flights'
    got.update(pg.evaluate("""() => { const vis = e => !!e && e.getClientRects().length > 0, day = document.getElementById('mm-dayb');
      return { day: vis(day), dayAria: day.getAttribute('aria-label'), aim: vis(document.getElementById('mm-aim')), prev: !!document.querySelector('#mm-band [data-mm=prev]'),
        pass: !!document.querySelector('#mm-band [data-mm=pass]'), fits: [...document.querySelectorAll('#mm-band .bd-t > b, #mm-band .bd-no, #mm-band .rw.fl')].every(c => c.scrollWidth <= c.clientWidth + 1) }; }"""))
    return got


def point(pg, name, i):
    pg.locator('.mm-pt[data-mm-flight$="|%s"][data-mm-i="%d"]' % (name, i)).dispatch_event('click')


# ---------------------------------------------------------------- 1 · flight mode without a chosen flight

def test_flight_mode_opens_without_a_star(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch, init=SPY + WAKE)
    tap(pg, '#mm-vol')                                                          # an empty page: no package, no star
    pg.wait_for_function('() => __wake.requests === 1')
    empty = no_flight(pg)
    assert in_vol(pg) and not toast(pg) and fs(pg) == [1, 0, True]              # red night, the full screen asked in the touch, the screen kept on
    assert empty['day'] and empty['dayAria'] == 'Mode jour' and empty['title'] == 'Quel est ton vol ?' and empty['none'] == 'Aucun vol sur ce théâtre' and empty['rows'] == []
    assert empty['open'] and empty['fits'] and not (empty['prev'] or empty['pass'] or empty['aim'])          # open at every size, so that the question has its answer
    assert pg.evaluate("getComputedStyle(document.getElementById('mm-envol')).backgroundColor") == 'rgb(36, 16, 11)'
    settle(pg)
    check_places(pg, w > h)
    assert pg.evaluate('document.querySelectorAll(".mm-leg, .mm-next-ring").length') == 0
    tap(pg, '#mm-dayb')                                                         # the day button: day mode, then night again
    assert pg.evaluate('document.body.classList.contains("mm-jour")') and no_flight(pg)['dayAria'] == 'Mode nuit'
    tap(pg, '#mm-dayb')
    pg = reload(pg)                                                             # reloaded in flight mode with no star: it opens again, still without one
    assert in_vol(pg) and no_flight(pg)['rows'] == []
    # packages opened, no star: the list of the flights; touching a point opens it on the board
    tap(pg, '#mm-vol')
    assert not in_vol(pg)
    open_files(pg, ['package_caesar.json', 'package_sokol_grach.json'])
    tap(pg, '#mm-vol')
    got = no_flight(pg)
    assert in_vol(pg) and [r['name'] for r in got['rows']] == ['CAESAR', 'SOKOL', 'GRACH'] and got['none'] == '' and got['day'] and got['fits'] and not (got['prev'] or got['pass'])
    assert board(pg) is None and len(traces(pg)) == 3
    point(pg, 'CAESAR', 2)
    b = board(pg)
    assert b['name'] == 'POLIS' and b['label'][0] == 'Point 2/5' and [(x['act'], x['text']) for x in b['foot']] == [('nx', 'Fermer')]
    pg = reload(pg)
    assert in_vol(pg) and no_flight(pg)['title'] == 'Quel est ton vol ?' and len(traces(pg)) == 3
    # out of flight mode, a star: the board of my next point
    tap(pg, '#mm-vol')
    assert not in_vol(pg)
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    full = board(pg)
    assert in_vol(pg) and full['name'] == 'WP1' and full['label'][0] == 'Prochain 1/5' and [x['act'] for x in full['foot']] == ['prev', 'pass']
    record('vol_without_star_%dx%d' % (w, h), {'empty': empty, 'packages_no_star': got, 'with_star': full, 'fullscreen_calls': pg.evaluate('__fs.calls')})


def test_flight_mode_without_a_star_in_english(pages):
    pg = pages(412, 915, True, lang='en-US')
    tap(pg, '#mm-vol')
    got = no_flight(pg)
    assert (got['title'], got['none'], got['dayAria']) == ('Which flight is yours?', 'No flight on this theatre', 'Day mode')
    pg.evaluate("setLang('fr')")
    got = no_flight(pg)
    assert (got['title'], got['none']) == ('Quel est ton vol ?', 'Aucun vol sur ce théâtre')


# ---------------------------------------------------------------- 2 · the full-screen button in flight mode

def icon_state(pg):
    return pg.evaluate("""() => { const b = document.querySelector('.rp-full-btn'), pathOf = h => { const t = document.createElement('template'); t.innerHTML = h; const p = t.content.querySelector('path'); return p ? p.getAttribute('d') : null; };
      return { pressed: b.getAttribute('aria-pressed'), icon: pathOf(b.innerHTML) === pathOf(RP_FULL_ICON.off) ? 'leave' : (pathOf(b.innerHTML) === pathOf(RP_FULL_ICON.on) ? 'enter' : 'other'), full: document.body.classList.contains('rp-mapfull'), vol: document.body.classList.contains('mm-vol'),
        across: Math.round(map.getSize().x + (document.body.classList.contains('mm-side') ? document.getElementById('mm-band').getBoundingClientRect().width : 0)) }; }""")


@pytest.mark.parametrize('before_full', [False, True], ids=['map_not_full_before', 'map_full_before'])
def test_the_full_screen_icon_follows_the_full_screen_in_flight_mode(pages, size, before_full):
    w, h, touch = size
    pg = pages(w, h, touch, init=SPY + WAKE)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    seen = {}
    if before_full:
        tap(pg, '.rp-full-btn')
        settle(pg)
        assert fs(pg) == [1, 0, True] and icon_state(pg)['pressed'] == 'true'
    base = 1 if before_full else 0
    tap(pg, '#mm-vol')                                                           # in the touch: the full screen asked, the map full, the icon "leave"
    seen['entered'] = icon_state(pg)
    assert seen['entered'] == {'pressed': 'true', 'icon': 'leave', 'full': True, 'vol': True, 'across': w} and fs(pg) == [base + 1, 0, True]
    assert not pg.is_visible('.rp-full-btn')
    # the system leaves the full screen (Android back, Esc) in flight mode: the button shows, its icon says so, the mode stays; a touch asks again, in the touch
    for n in (1, 2):
        pg.evaluate("() => { __fs.el = null; document.dispatchEvent(new Event('fullscreenchange')); }")
        seen['system'] = icon_state(pg)
        assert seen['system']['pressed'] == 'false' and seen['system']['icon'] == 'enter' and seen['system']['vol'] and seen['system']['across'] == w and fs(pg) == [base + n, 0, False]
        assert pg.is_visible('.rp-full-btn')
        tap(pg, '.rp-full-btn')
        settle(pg)
        pg.wait_for_function("() => document.body.classList.contains('rp-mapfull')")
        seen['back'] = icon_state(pg)
        assert seen['back'] == {'pressed': 'true', 'icon': 'leave', 'full': True, 'vol': True, 'across': w} and fs(pg) == [base + n + 1, 0, True]
        assert not pg.is_visible('.rp-full-btn')
    # out of flight mode: what it was before comes back (the map full or not)
    tap(pg, '#mm-vol')
    seen['after'] = icon_state(pg)
    assert not seen['after']['vol'] and seen['after']['full'] is before_full and seen['after']['pressed'] == str(before_full).lower()
    assert seen['after']['icon'] == ('leave' if before_full else 'enter') and pg.is_visible('.rp-full-btn')
    assert fs(pg) == ([base + 3, 0, True] if before_full else [base + 3, 1, False])
    # no loop: one request per gesture, one exit per leaving (the spy counts them all)
    assert pg.evaluate('__fs.calls.filter(c => c.startsWith("request")).length') == base + 3 and pg.evaluate('__fs.calls.filter(c => c === "exit").length') == (0 if before_full else 1)
    record('fullscreen_icon_%dx%d_%s' % (w, h, 'full' if before_full else 'notfull'), {'seen': seen, 'calls': pg.evaluate('__fs.calls')})


def test_the_icon_follows_the_map_alone_when_the_full_screen_is_refused(pages):
    pg = pages(412, 915, True, init=SPY)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    pg.evaluate('__fs.reject = true')
    tap(pg, '#mm-vol')
    pg.wait_for_function('() => __fs.req === 1')
    assert icon_state(pg)['icon'] == 'leave' and in_vol(pg) and pg.is_visible('.rp-full-btn')     # refused: the button stays, the icon follows the full map of the Route Planner
    tap(pg, '.rp-full-btn')                                                                        # refused again: still there, the map still full
    settle(pg)
    pg.wait_for_function('() => __fs.req === 2')
    pg.wait_for_timeout(50)
    assert icon_state(pg)['icon'] == 'leave' and in_vol(pg) and pg.is_visible('.rp-full-btn') and pg.evaluate('__fs.exit') == 0
    pg.evaluate('__fs.reject = false')
    tap(pg, '.rp-full-btn')
    settle(pg)
    assert fs(pg) == [3, 0, True] and not pg.is_visible('.rp-full-btn')
    pg.evaluate('() => new Promise(r => setTimeout(r, 0))')
    assert icon_state(pg)['icon'] == 'leave'
    tap(pg, '#mm-vol')
    assert not in_vol(pg) and not icon_state(pg)['full']


def test_the_icon_without_a_full_screen_api(pages):
    init = "Object.defineProperty(Document.prototype, 'fullscreenEnabled', { configurable: true, get() { return false; } }); Object.defineProperty(Document.prototype, 'webkitFullscreenEnabled', { configurable: true, get() { return false; } });" + SPY
    pg = pages(412, 915, True, init=init)
    open_files(pg, ['package_caesar.json'])
    tap(pg, '#mm-vol')
    assert in_vol(pg) and pg.evaluate('__fs.req') == 0 and icon_state(pg)['icon'] == 'enter'      # nothing asked: the icon follows the map of the Route Planner alone
    assert not pg.is_visible('.rp-full-btn')                                                       # no full screen to offer: no button in flight mode
    tap(pg, '#mm-vol')
    assert pg.is_visible('.rp-full-btn')
    assert not in_vol(pg) and not icon_state(pg)['full']


# ---------------------------------------------------------------- 3 · the charts from the card of a point

def nearest_icon_name(pg, name, i):
    """The expected name, read the other way round from the code: the title of the airfield icon nearest to the circle of the point on the screen."""
    return pg.evaluate("""([name, i]) => { const c = document.querySelector('.mm-pt[data-mm-flight$="|' + name + '"][data-mm-i="' + i + '"]').getBoundingClientRect(), cx = c.x + c.width / 2, cy = c.y + c.height / 2;
      let best = null; document.querySelectorAll('.af-icon').forEach(e => { const r = e.getBoundingClientRect(), d = Math.hypot(r.x + r.width / 2 - cx, r.y + r.height / 2 - cy); if (!best || d < best.d) best = { d, n: e.getAttribute('title') }; });
      return best.n; }""", [name, i])


def charts_button(pg):
    return pg.evaluate("""() => { const b = document.querySelector('#mm-band [data-mm=charts]'); if (!b) return null; const r = b.getBoundingClientRect(), cs = getComputedStyle(b);
      let d = b.parentElement; while (getComputedStyle(d).display === 'contents') d = d.parentElement;            // on the right of the map, the data and the list scroll as one
      const ds = getComputedStyle(d);
      return { text: b.textContent, h: r.height, w: Math.round(r.width), dw: Math.round(d.clientWidth - parseFloat(ds.paddingLeft) - parseFloat(ds.paddingRight)), inLines: !!b.closest('[data-f]'),
        color: cs.color, bg: cs.backgroundColor, lines_above: [...d.querySelectorAll('[data-f]')].every(l => l.getBoundingClientRect().bottom <= r.top + .5),
        gear_below: d.querySelector('[data-mm=fg]').getBoundingClientRect().top >= r.bottom - .5 }; }""")


def test_the_charts_of_an_airfield_from_the_card_of_a_point(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.querySelectorAll(".af-icon").length') > 0
    point(pg, 'CAESAR', 0)                                                         # the departure, on an airfield
    expect = nearest_icon_name(pg, 'CAESAR', 0)
    b = charts_button(pg)
    assert b and b['text'] == 'Charts — ' + expect and expect == 'Akrotiri'
    assert b['h'] >= 44 and abs(b['w'] - b['dw']) <= 1 and not b['inLines'] and b['lines_above'] and b['gear_below']       # full width of the data of the board, under its lines
    night = (b['color'], b['bg'])
    tap(pg, '#mm-dayb')                                                            # the colours of the board, by day
    day = charts_button(pg)
    assert (day['color'], day['bg']) != night
    tap(pg, '#mm-dayb')
    # the touch is a click on the icon of the airfield: the Route Planner opens its window
    assert pg.evaluate("getComputedStyle(document.getElementById('fiche')).display") == 'none'
    tap(pg, '#mm-band [data-mm=charts]')
    pg.wait_for_function("() => getComputedStyle(document.getElementById('fiche')).display !== 'none'")
    assert pg.evaluate("document.getElementById('fiche-titre').textContent") == expect and in_vol(pg)
    # the board stays what it was: the settings do not list the button, and a hidden line does not take it away
    pg.evaluate("document.getElementById('fiche-fermer') && document.getElementById('fiche-fermer').click()")
    pg.wait_for_function("() => getComputedStyle(document.getElementById('fiche')).display === 'none'")
    tap(pg, '#mm-band [data-mm=fg]')
    assert charts_button(pg) is None and pg.evaluate('document.querySelectorAll("#mm-band .bd-c").length') == 4
    tap(pg, '#mm-band [data-fl=mgrs]')
    tap(pg, '#mm-band [data-mm=fg]')
    assert charts_button(pg)['text'] == 'Charts — ' + expect and pg.evaluate('document.querySelector("#mm-band [data-f=mgrs]")') is None
    # a point far from any airfield: no button
    point(pg, 'CAESAR', 3)
    assert charts_button(pg) is None and board(pg)['name'] == 'IP'
    record('charts_%dx%d' % (w, h), {'expected': expect, 'button': b, 'day': day, 'fiche_title': expect})


def test_no_charts_button_with_the_airfields_hidden(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#btn-display')                                                        # Display menu: Airfields
    tap(pg, '[data-k="airfields"]')
    pg.keyboard.press('Escape')
    assert pg.evaluate('document.querySelectorAll(".af-icon").length') == 0
    tap(pg, '#mm-vol')
    point(pg, 'CAESAR', 0)
    assert board(pg)['open'] and board(pg)['name'] == 'AKROTIRI' and board(pg)['label'][0] == 'Point 0/5' and charts_button(pg) is None
    record('charts_hidden_%dx%d' % (w, h), {'icons': 0, 'button': None})


def test_the_charts_button_is_not_there_outside_flight_mode(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json'])
    assert pg.evaluate('document.querySelector("[data-mm=charts]")') is None and pg.evaluate("document.getElementById('mm-band').children.length") == 0
    assert not pg.is_visible('#mm-band')


# ---------------------------------------------------------------- 4 · what mm-retours-1 left

def test_the_theatre_message_says_the_label(pages):
    pg = two_theatres(pages, SIZES[0])
    assert toast(pg) == 'Carte passée sur Caucase (Caucasus).'
    pg = pages(1280, 800, False, lang='en-US')
    open_files(pg, ['package_caesar.json'])
    assert toast(pg) == 'Map moved to Syria.'                                        # the label is the identifier: said once
    record('theatre_message', {'fr': 'Carte passée sur Caucase (Caucasus).', 'en': toast(pg)})


def test_a_focus_follows_the_theatre_changed_elsewhere(pages, size):
    pg = two_theatres(pages, size)
    assert theatre(pg) == 'Caucasus' and names(pg) == CAUCASUS_ONLY
    pg.evaluate("__realLS.setItem('mm.mp_theatre_v1', JSON.stringify({ theatre: 'Syria' }))")      # written by another tab: no storage event reaches this page
    assert theatre(pg) == 'Caucasus'
    pg.evaluate("window.dispatchEvent(new Event('focus'))")
    pg.wait_for_function("() => RPMM.state().theatre === 'Syria'")
    pg.wait_for_function("() => document.querySelectorAll('[data-mm-fl]').length === 4")
    assert names(pg) == SYRIA_FLIGHTS and other_line(pg) == 'Autres théâtres : Caucase (1)' and len(traces(pg)) == 4
    record('focus_theatre_%dx%d' % size[:2], {'theatre': theatre(pg), 'flights': names(pg)})
