"""The changes of the first try-out (build 2): the theatre of the Route Planner, the themes, the day mode, the lines of the point card, the real full screen.

Same rules as test_mission_map.py: the DOM and what Leaflet drew, never a screenshot; external requests blocked; two sizes (1280 x 800 and 412 x 915 with a finger)
where a size matters. Every test ends with no console error and no page error (the `pages` fixture). What each test measured goes to MM_BANC (`record`)."""
import json

import pytest

import _banc
from _banc import PACKAGES, SIZE_IDS, SIZES, flights, open_files, real_keys, record, reload, tap, toast, traces
from test_mission_map import GOOD, WAKE, band_cells, fiche_text, fl_json, pkg, row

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
    assert pg.evaluate('document.body.classList.contains("mm-vol")') and pg.evaluate('document.querySelector("#mm-band .c.next small").textContent') == 'Prochain · GROM'
    tap(pg, '#mm-vol')
    tap(pg, '.mm-oth button')
    tap(pg, row('CAESAR') + ' [data-mm=star]')                              # off: no star left in Syria
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.body.classList.contains("mm-vol")') and pg.evaluate('document.querySelector("#mm-band .c.none span").textContent') == 'Aucun vol choisi — ★ dans la liste'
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
    assert pg.evaluate('document.querySelector("#mm-band button").dataset.mm') == 'day'          # left of ◀
    night = pg.evaluate("""() => { const q = s => getComputedStyle(document.querySelector(s)), b = document.querySelector('#mm-band [data-mm=day]'), r = b.getBoundingClientRect();
      return { tag: q('#mm-envol').backgroundColor, band: q('#mm-band').backgroundColor, tiles: q('#map .leaflet-tile-pane').filter, text: b.textContent, title: b.title, aria: b.getAttribute('aria-label'),
        size: [r.width, r.height], next: document.querySelector('#mm-band [data-mm=prev]').getBoundingClientRect().left >= r.right, jour: document.body.classList.contains('mm-jour') }; }""")
    assert night['tag'] == 'rgb(36, 16, 11)' and night['band'] != var_color(pg, '--paper-light') and night['tiles'] != 'none' and night['jour'] is False
    assert (night['text'], night['title'], night['aria']) == ('☀', 'Mode jour', 'Mode jour') and night['size'][0] >= 44 and night['size'][1] >= 44 and night['next']
    tap(pg, '#mm-band [data-mm=day]')
    day = pg.evaluate("""() => { const q = s => getComputedStyle(document.querySelector(s)), b = document.querySelector('#mm-band [data-mm=day]');
      return { bar: q('.toolbar').display, tag: q('#mm-envol').backgroundColor, band: q('#mm-band').backgroundColor, ink: q('#mm-band .c.next b').color, tiles: q('#map .leaflet-tile-pane').filter, mapbg: q('#map').backgroundColor,
        text: b.textContent, title: b.title, aria: b.getAttribute('aria-label'), vol: document.body.classList.contains('mm-vol'), jour: document.body.classList.contains('mm-jour'),
        fiche: q('#mm-fiche').backgroundColor, panel: document.getElementById('panel').offsetParent, mapw: map.getSize().x }; }""")
    assert day['jour'] and day['vol'] and day['bar'] == 'none' and day['tag'] == 'rgb(232, 176, 74)'      # no bar; the tag is amber by day
    assert day['band'] == var_color(pg, '--paper-light') and day['fiche'] == var_color(pg, '--paper-light') and day['ink'] == var_color(pg, '--ink')
    assert day['tiles'] == 'none' and day['mapbg'] != 'rgb(13, 8, 6)' and day['panel'] is None and day['mapw'] == w         # same layout, no darkening
    assert (day['text'], day['title'], day['aria']) == ('☾', 'Mode nuit', 'Mode nuit')
    assert pg.evaluate("localStorage.getItem('mm_day_v1')") == '1'
    assert pg.evaluate('document.querySelectorAll(".mm-leg").length') == 1 and band_cells(pg)[1]['name'] == 'WP1'     # the leg and the next point are still there
    pg = reload(pg)
    pg.wait_for_selector('#mm-band .c.next')
    assert pg.evaluate('document.body.classList.contains("mm-jour") && document.body.classList.contains("mm-vol")') and pg.evaluate("localStorage.getItem('mm_day_v1')") == '1'
    tap(pg, '#mm-band [data-mm=day]')                                           # back to the night
    back = pg.evaluate("[getComputedStyle(document.querySelector('#mm-envol')).backgroundColor, getComputedStyle(document.querySelector('#map .leaflet-tile-pane')).filter, localStorage.getItem('mm_day_v1')]")
    assert back[0] == 'rgb(36, 16, 11)' and back[1] != 'none' and back[2] is None and not pg.evaluate('document.body.classList.contains("mm-jour")')
    tap(pg, '#mm-vol')                                                          # out of flight mode, the bar is the one of the page without it, for the same theme
    assert pg.evaluate("(() => { const s = getComputedStyle(document.querySelector('.toolbar')); return [s.backgroundColor, s.backgroundImage]; })()") == tb_plain
    record('day_%dx%d' % (w, h), {'night': night, 'day': day, 'back': back})


# ---------------------------------------------------------------- 3 · the lines of the card

def card_lines(pg):
    return pg.evaluate("[...document.querySelectorAll('#mm-fiche [data-f]')].map(e => e.dataset.f)")


def test_the_gear_of_the_card(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    if w < 720:
        tap(pg, '#mm-band [data-mm=fo]')
    tap(pg, '[data-mm=pass]')                                                   # the second leg: every line is there (the leg, DISS-15)
    assert card_lines(pg) == ['mgrs', 'geo', 'leg', 'diss', 'alt']
    g = pg.evaluate("""() => { const g = document.querySelector('#mm-fiche [data-mm=fg]'), x = document.querySelector('#mm-fiche [data-mm=fx]'), a = g.getBoundingClientRect(), b = x.getBoundingClientRect();
      return { title: g.title, aria: g.getAttribute('aria-label'), size: [a.width, a.height], before: a.right <= b.left, same: [a.width === b.width, a.height === b.height], text: g.textContent }; }""")
    assert g['title'] == g['aria'] == 'Lignes de la fiche' and g['text'] == '⚙' and g['before'] and g['size'][0] >= 44 and g['size'][1] >= 44 and g['same'] == [True, True]
    tap(pg, '#mm-fiche [data-mm=fg]')
    boxes = pg.evaluate("[...document.querySelectorAll('#mm-fiche input[type=checkbox]')].map(i => [i.dataset.fl, i.checked, i.disabled, i.parentElement.textContent.trim(), i.parentElement.getBoundingClientRect().height])")
    assert [b[0] for b in boxes] == ['mgrs', 'geo', 'leg', 'diss', 'alt'] and all(b[1] and not b[2] and b[4] >= 44 for b in boxes)
    assert [b[3] for b in boxes] == ['MGRS', 'Géographiques', 'Branche', 'DISS-15', 'Alt., T+ et décl.'] and card_lines(pg) == []
    tap(pg, '#mm-fiche [data-fl=geo]')
    tap(pg, '#mm-fiche [data-fl=diss]')
    assert json.loads(pg.evaluate("localStorage.getItem('mm_fiche_v1')")) == ['geo', 'diss']
    tap(pg, '#mm-fiche [data-mm=fg]')                                           # the gear again: the lines, without the two
    assert card_lines(pg) == ['mgrs', 'leg', 'alt']
    tap(pg, '#mm-fiche [data-mm=fg]')
    tap(pg, '#mm-fiche [data-mm=fx]')                                           # ✕ in the settings: back to the lines, the card stays
    assert card_lines(pg) == ['mgrs', 'leg', 'alt'] and not pg.evaluate("document.getElementById('mm-fiche').hidden")
    # at least one line: the last box ticked is disabled while it is alone
    tap(pg, '#mm-fiche [data-mm=fg]')
    tap(pg, '#mm-fiche [data-fl=mgrs]')
    tap(pg, '#mm-fiche [data-fl=leg]')
    state = pg.evaluate("[...document.querySelectorAll('#mm-fiche input')].map(i => [i.dataset.fl, i.checked, i.disabled])")
    assert state == [['mgrs', False, False], ['geo', False, False], ['leg', False, False], ['diss', False, False], ['alt', True, True]]
    assert json.loads(pg.evaluate("localStorage.getItem('mm_fiche_v1')")) == ['mgrs', 'geo', 'leg', 'diss']
    pg = reload(pg)
    if w < 720:
        tap(pg, '#mm-band [data-mm=fo]')
    pg.wait_for_selector('#mm-fiche [data-f]')
    assert card_lines(pg) == ['alt']
    # a line the type or the theatre does not offer stays absent, ticked or not: the first leg has no DISS-15 line
    tap(pg, '#mm-band [data-mm=prev]')
    tap(pg, '#mm-fiche [data-mm=fg]')
    tap(pg, '#mm-fiche [data-fl=diss]')
    tap(pg, '#mm-fiche [data-fl=leg]')
    tap(pg, '#mm-fiche [data-mm=fg]')
    assert card_lines(pg) == ['leg', 'diss', 'alt']
    record('gear_%dx%d' % (w, h), {'lines': card_lines(pg), 'stored': pg.evaluate("localStorage.getItem('mm_fiche_v1')")})


def test_a_stored_list_that_hides_everything_shows_everything(pages):
    pg = pages(1280, 800, False, seed={'mm.mm_fiche_v1': json.dumps(['mgrs', 'geo', 'leg', 'diss', 'alt'])})
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    tap(pg, '[data-mm=pass]')
    assert card_lines(pg) == ['mgrs', 'geo', 'leg', 'diss', 'alt']


def test_the_card_recentres_after_the_settings_open(pages):
    pg = pages(412, 915, True)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    tap(pg, '#mm-band [data-mm=fo]')
    tap(pg, '[data-mm=pass]')

    def gap():
        return pg.evaluate("""() => { const sp = [...document.querySelectorAll('.mm-next-ring')][0].getBoundingClientRect(), f = document.getElementById('mm-fiche').getBoundingClientRect();
          return [Math.round(sp.top + sp.height / 2), Math.round(f.top), Math.round(f.height)]; }""")
    before = gap()
    assert before[0] < before[1]                                                # the point is above the card
    tap(pg, '#mm-fiche [data-mm=fg]')
    after = gap()
    assert after[0] < after[1] and after[2] != before[2]                        # the card changed its height, the point is still above it
    record('recentre_card', {'before': before, 'after': after})


def test_the_new_texts_follow_the_language(pages):
    pg = pages(1280, 800, False, lang='en-US')
    open_files(pg, ['package_caesar.json', 'package_grom_caucasus.json'])
    tap(pg, '.mm-oth button')
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert pg.evaluate("[document.querySelector('#mm-band [data-mm=day]').title, document.querySelector('#mm-fiche [data-mm=fg]').title]") == ['Day mode', 'Card lines']
    tap(pg, '#mm-fiche [data-mm=fg]')
    assert pg.evaluate("[...document.querySelectorAll('#mm-fiche label')].map(l => l.textContent.trim())") == ['MGRS', 'Latitude/longitude', 'Leg', 'DISS-15', 'Alt., T+ and var.']
    tap(pg, '#mm-band [data-mm=day]')
    assert pg.evaluate("document.querySelector('#mm-band [data-mm=day]').getAttribute('aria-label')") == 'Night mode'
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
    assert full() and fs(pg) == [1, 0, True] and pg.evaluate('__fs.calls') == ['request:HTML']      # the button keeps its job, and asks for the whole page
    tap(pg, '.rp-full-btn')
    assert not full() and fs(pg) == [1, 1, False]
    # flight mode: asked inside the touch, and left with the mode
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    assert fs(pg) == [2, 1, True]
    tap(pg, '#mm-vol')
    assert fs(pg) == [2, 2, False] and not pg.evaluate('document.body.classList.contains("mm-vol")')
    # the system leaves the full screen (Android back, Esc): outside flight mode the full map goes with it, inside it the mode stays
    tap(pg, '.rp-full-btn')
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
    pg.wait_for_function('() => __fs.req === 1')
    assert pg.evaluate('document.body.classList.contains("rp-mapfull")')       # the Route Planner's own behaviour stays
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.body.classList.contains("mm-vol")') and pg.evaluate('__fs.req') == 2
    tap(pg, '#mm-vol')
    assert pg.evaluate('__fs.exit') == 0                                          # nothing was entered: nothing to leave
    tap(pg, '.rp-full-btn')
    assert pg.evaluate('__fs.exit') == 0 and not pg.evaluate('document.body.classList.contains("rp-mapfull")')


def test_without_a_full_screen_api_nothing_more_happens(pages):
    init = "Object.defineProperty(Document.prototype, 'fullscreenEnabled', { configurable: true, get() { return false; } }); Object.defineProperty(Document.prototype, 'webkitFullscreenEnabled', { configurable: true, get() { return false; } });" + SPY
    pg = pages(412, 915, True, init=init)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '.rp-full-btn')
    assert pg.evaluate('document.body.classList.contains("rp-mapfull")') and pg.evaluate('__fs.req') == 0
    tap(pg, '#mm-vol')
    assert pg.evaluate('document.body.classList.contains("mm-vol")') and pg.evaluate('__fs.req') == 0


def test_the_full_screen_in_real_chromium(pages):
    """No spy on the request: what headless Chromium does is read and given to the report (it may refuse); the page must stay clean either way."""
    pg = pages(412, 915, True, init="window.__calls = []; const r = Element.prototype.requestFullscreen; Element.prototype.requestFullscreen = function () { __calls.push('request'); return r.apply(this, arguments); };")
    open_files(pg, ['package_caesar.json'])
    tap(pg, '.rp-full-btn')
    pg.wait_for_timeout(500)
    state = pg.evaluate("({ enabled: document.fullscreenEnabled, element: document.fullscreenElement && document.fullscreenElement.tagName, calls: __calls, mapfull: document.body.classList.contains('rp-mapfull') })")
    assert state['calls'] == ['request'] and state['mapfull'] is True
    tap(pg, '.rp-full-btn')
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
    assert fs(pg) == [2, 0, True] and not pg.is_visible('.rp-full-btn')
    record('fullscreen_button_in_flight_%dx%d' % (w, h), top)


# ================================================================ the second try-out (build 3)

def in_vol(pg):
    return pg.evaluate('document.body.classList.contains("mm-vol")')


def band_none(pg):
    """The strip of flight mode without a chosen flight: what it holds, read from the DOM."""
    return pg.evaluate("""() => { const b = document.getElementById('mm-band'), vis = e => !!e && getComputedStyle(e).display !== 'none' && e.getBoundingClientRect().width > 0;
      const day = b.querySelector('[data-mm=day]'), cells = [...b.querySelectorAll('.c')];
      return { day: vis(day), dayAria: day && day.getAttribute('aria-label'), cells: cells.map(c => c.textContent.trim()), prev: !!b.querySelector('[data-mm=prev]'), pass: !!b.querySelector('[data-mm=pass]'),
        next: !!b.querySelector('.c.next'), cellVisible: cells.every(vis), cellFits: cells.every(c => c.scrollWidth <= c.clientWidth && c.scrollHeight <= c.clientHeight), height: Math.round(b.getBoundingClientRect().height), bottom: Math.round(b.getBoundingClientRect().bottom), vh: innerHeight }; }""")


NONE_TEXT = 'Aucun vol choisi — ★ dans la liste'


def point(pg, name, i):
    pg.locator('.mm-pt[data-mm-flight$="|%s"][data-mm-i="%d"]' % (name, i)).dispatch_event('click')


# ---------------------------------------------------------------- 1 · flight mode without a chosen flight

def test_flight_mode_opens_without_a_star(pages, size):
    w, h, touch = size
    pg = pages(w, h, touch, init=SPY + WAKE)
    tap(pg, '#mm-vol')                                                          # an empty page: no package, no star
    pg.wait_for_function('() => __wake.requests === 1')
    empty = band_none(pg)
    assert in_vol(pg) and not toast(pg) and fs(pg) == [1, 0, True]              # red night, the full screen asked in the touch, the screen kept on
    assert empty['day'] and empty['dayAria'] == 'Mode jour' and empty['cells'] == [NONE_TEXT] and empty['cellVisible'] and empty['cellFits']
    assert not (empty['prev'] or empty['pass'] or empty['next'])
    assert pg.evaluate("getComputedStyle(document.getElementById('mm-envol')).backgroundColor") == 'rgb(36, 16, 11)' and pg.evaluate('map.getSize().x') == w
    assert pg.evaluate('document.querySelectorAll(".mm-leg, .mm-next-ring").length') == 0
    tap(pg, '#mm-band [data-mm=day]')                                           # the button is where it was: day mode, then night again
    assert pg.evaluate('document.body.classList.contains("mm-jour")') and band_none(pg)['dayAria'] == 'Mode nuit'
    tap(pg, '#mm-band [data-mm=day]')
    pg = reload(pg)                                                             # reloaded in flight mode with no star: it opens again, still without one
    assert in_vol(pg) and band_none(pg)['cells'] == [NONE_TEXT]
    # packages opened, no star: the same strip; touching a point opens its card
    tap(pg, '#mm-vol')
    assert not in_vol(pg)
    open_files(pg, ['package_caesar.json', 'package_sokol_grach.json'])
    tap(pg, '#mm-vol')
    got = band_none(pg)
    assert in_vol(pg) and got['cells'] == [NONE_TEXT] and got['day'] and not (got['prev'] or got['pass'] or got['next'])
    assert pg.evaluate('document.getElementById("mm-fiche").hidden') is True and len(traces(pg)) == 3
    point(pg, 'CAESAR', 2)
    assert fiche_text(pg)['head'] == 'CAESAR · 2 · POLIS'
    pg = reload(pg)
    assert in_vol(pg) and band_none(pg)['cells'] == [NONE_TEXT] and len(traces(pg)) == 3
    # out of flight mode, a star: the whole strip
    tap(pg, '#mm-vol')
    assert not in_vol(pg)
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    tap(pg, '#mm-vol')
    full = band_none(pg)
    assert in_vol(pg) and full['next'] and full['prev'] and full['pass'] and len(full['cells']) == 3 and NONE_TEXT not in full['cells']
    assert pg.evaluate('document.querySelector("#mm-band .c.next small").textContent') == 'Prochain · CAESAR'
    record('vol_without_star_%dx%d' % (w, h), {'empty': empty, 'packages_no_star': got, 'with_star': full, 'fullscreen_calls': pg.evaluate('__fs.calls')})


def test_flight_mode_without_a_star_in_english(pages):
    pg = pages(412, 915, True, lang='en-US')
    tap(pg, '#mm-vol')
    assert band_none(pg)['cells'] == ['No flight chosen — ★ in the list'] and band_none(pg)['dayAria'] == 'Day mode'
    pg.evaluate("setLang('fr')")
    assert band_none(pg)['cells'] == [NONE_TEXT]


# ---------------------------------------------------------------- 2 · the full-screen button in flight mode

def icon_state(pg):
    return pg.evaluate("""() => { const b = document.querySelector('.rp-full-btn'), pathOf = h => { const t = document.createElement('template'); t.innerHTML = h; const p = t.content.querySelector('path'); return p ? p.getAttribute('d') : null; };
      return { pressed: b.getAttribute('aria-pressed'), icon: pathOf(b.innerHTML) === pathOf(RP_FULL_ICON.off) ? 'leave' : (pathOf(b.innerHTML) === pathOf(RP_FULL_ICON.on) ? 'enter' : 'other'), full: document.body.classList.contains('rp-mapfull'), vol: document.body.classList.contains('mm-vol'),
        mapw: map.getSize().x }; }""")


@pytest.mark.parametrize('before_full', [False, True], ids=['map_not_full_before', 'map_full_before'])
def test_the_full_screen_icon_follows_the_full_screen_in_flight_mode(pages, size, before_full):
    w, h, touch = size
    pg = pages(w, h, touch, init=SPY + WAKE)
    open_files(pg, ['package_caesar.json'])
    tap(pg, row('CAESAR') + ' [data-mm=star]')
    seen = {}
    if before_full:
        tap(pg, '.rp-full-btn')
        assert fs(pg) == [1, 0, True] and icon_state(pg)['pressed'] == 'true'
    base = 1 if before_full else 0
    tap(pg, '#mm-vol')                                                           # in the touch: the full screen asked, the map full, the icon "leave"
    seen['entered'] = icon_state(pg)
    assert seen['entered'] == {'pressed': 'true', 'icon': 'leave', 'full': True, 'vol': True, 'mapw': w} and fs(pg) == [base + 1, 0, True]
    assert not pg.is_visible('.rp-full-btn')
    # the system leaves the full screen (Android back, Esc) in flight mode: the button shows, its icon says so, the mode stays; a touch asks again, in the touch
    for n in (1, 2):
        pg.evaluate("() => { __fs.el = null; document.dispatchEvent(new Event('fullscreenchange')); }")
        seen['system'] = icon_state(pg)
        assert seen['system']['pressed'] == 'false' and seen['system']['icon'] == 'enter' and seen['system']['vol'] and seen['system']['mapw'] == w and fs(pg) == [base + n, 0, False]
        assert pg.is_visible('.rp-full-btn')
        tap(pg, '.rp-full-btn')
        pg.wait_for_function("() => document.body.classList.contains('rp-mapfull')")
        seen['back'] = icon_state(pg)
        assert seen['back'] == {'pressed': 'true', 'icon': 'leave', 'full': True, 'vol': True, 'mapw': w} and fs(pg) == [base + n + 1, 0, True]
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
    pg.wait_for_function('() => __fs.req === 2')
    pg.wait_for_timeout(50)
    assert icon_state(pg)['icon'] == 'leave' and in_vol(pg) and pg.is_visible('.rp-full-btn') and pg.evaluate('__fs.exit') == 0
    pg.evaluate('__fs.reject = false')
    tap(pg, '.rp-full-btn')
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
    return pg.evaluate("""() => { const b = document.querySelector('#mm-fiche .mf-charts'); if (!b) return null; const r = b.getBoundingClientRect(), f = document.getElementById('mm-fiche').getBoundingClientRect(), cs = getComputedStyle(b);
      return { text: b.textContent, h: r.height, w: Math.round(r.width), fw: Math.round(f.width), inLines: !!b.closest('[data-f]'), color: cs.color, bg: cs.backgroundColor, last: b === document.getElementById('mm-fiche').lastElementChild }; }""")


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
    assert b['h'] >= 44 and b['w'] == b['fw'] - 4 and not b['inLines'] and b['last']       # full width of the card (inside its 2 px border), under its lines
    night = (b['color'], b['bg'])
    tap(pg, '#mm-band [data-mm=day]')                                              # the colours of the card, by day
    day = charts_button(pg)
    assert (day['color'], day['bg']) != night
    tap(pg, '#mm-band [data-mm=day]')
    # the touch is a click on the icon of the airfield: the Route Planner opens its window
    assert pg.evaluate("getComputedStyle(document.getElementById('fiche')).display") == 'none'
    tap(pg, '#mm-fiche .mf-charts')
    pg.wait_for_function("() => getComputedStyle(document.getElementById('fiche')).display !== 'none'")
    assert pg.evaluate("document.getElementById('fiche-titre').textContent") == expect and in_vol(pg)
    # the card stays what it was: the gear does not list the button, and a hidden line does not take it away
    pg.evaluate("document.getElementById('fiche-fermer') && document.getElementById('fiche-fermer').click()")
    pg.wait_for_function("() => getComputedStyle(document.getElementById('fiche')).display === 'none'")
    tap(pg, '#mm-fiche [data-mm=fg]')
    assert pg.evaluate("document.querySelector('#mm-fiche .mf-charts')") is None and pg.evaluate('document.querySelectorAll("#mm-fiche .mf-c").length') == 5
    tap(pg, '#mm-fiche [data-fl=mgrs]')
    tap(pg, '#mm-fiche [data-mm=fg]')
    assert charts_button(pg)['text'] == 'Charts — ' + expect and pg.evaluate('document.querySelector("#mm-fiche [data-f=mgrs]")') is None
    # a point far from any airfield: no button
    point(pg, 'CAESAR', 3)
    assert charts_button(pg) is None and fiche_text(pg)['head'] == 'CAESAR · 3 · IP'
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
    assert fiche_text(pg)['head'] == 'CAESAR · 0 · AKROTIRI' and charts_button(pg) is None
    record('charts_hidden_%dx%d' % (w, h), {'icons': 0, 'button': None})


def test_the_charts_button_is_not_there_outside_flight_mode(pages):
    pg = pages(1280, 800, False)
    open_files(pg, ['package_caesar.json'])
    assert pg.evaluate('document.querySelector(".mf-charts")') is None and pg.evaluate('document.getElementById("mm-fiche").hidden') is True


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
