"""The flight board of flight mode: it follows the screen (on the right of a wide one, at the bottom of an upright one), folds and opens, is absent without a flight, shows another point; the
place of the day button and of the full screen button.

Same rules as test_mission_map.py: the DOM and what Leaflet drew, never a screenshot; external requests blocked. The window is resized to turn the screen."""
import json

import pytest

from _banc import (PACKAGES, SIZE_IDS, SIZES, assert_centred, board, check_no_board, check_places, free_area, on_screen, open_files, pick_list, press, reload, resized, set_open, settle, tap, top_settled)


@pytest.fixture(params=SIZES, ids=SIZE_IDS)
def size(request):
    return request.param


def flight(pages, w, h, touch, star='CAESAR', files=PACKAGES):
    """A page in flight mode, with the flight of that name starred (or none)."""
    pg = pages(w, h, touch)
    open_files(pg, files)
    if star:
        tap(pg, '[data-mm-fl$="|%s"] [data-mm=star]' % star)
    tap(pg, '#mm-vol')
    settle(pg)
    return pg


def mine(pg):
    return json.loads(pg.evaluate("localStorage.getItem('mm_mine_v2')") or '{}').get('Syria', '').split('|')[-1]


def focused(pg):
    return pg.evaluate("document.activeElement && (document.activeElement.dataset.mm || document.activeElement.id)")


@pytest.mark.parametrize('upright,wide', [((820, 1180), (1180, 820)), ((412, 915), (915, 412))], ids=['820x1180', '412x915'])
def test_the_board_follows_the_screen(pages, upright, wide):
    """Turned one way then the other: the form changes at once, settings open, with or without a flight, and open or folded never changes; the map takes its new place and goes to the leg,
    at its zoom. Without a flight and without a point touched, no board appears.
    While a text field has the focus, the height that the virtual keyboard takes does not turn the board, a width that changes does; the field left, the shape is read at the next resize or
    half a second later, never at once. A resize that changes nothing leaves the content of the board alone."""
    pg = flight(pages, *upright, True)
    pg.evaluate("map.setZoom(9, { animate: false })")
    top_settled(pg)

    def look(side, open_):
        got = check_places(pg, side)
        assert got['open'] is open_, got
        return got

    def turn(open_, leg=True):
        forms = [(wide, True), (upright, False)]
        if pg.evaluate('innerWidth') == wide[0]:
            forms.reverse()                                               # the first turn is a change
        for _ in range(2):
            for shape, side in forms:
                pg.evaluate("map.panBy([260, 190], { animate: false })")          # the map moved by hand: turning brings the leg back
                resized(pg, *shape)
                look(side, open_)
                if leg:
                    assert_centred(pg, 'CAESAR', 1)
                    assert pg.evaluate('map.getZoom()') == 9
    for shape, side in ((upright, False), (wide, True)):          # one state for both forms: told in one, it is found in the other
        for open_ in (False, True):
            resized(pg, *shape)
            set_open(pg, open_)
            look(side, open_)
            turn(open_)
    resized(pg, *upright)
    press(pg, '#mm-band [data-mm=fg]')       # the settings open, turned too
    turn(True)
    assert pg.evaluate("document.querySelectorAll('#mm-band input[type=checkbox]').length") == 4
    press(pg, '#mm-band [data-mm=fg]')
    # a resize that changes nothing in the board: the same elements, the map measured again
    pg.evaluate("window.__head = document.querySelector('#mm-band .bd-h')")
    resized(pg, upright[0], upright[1] - 20)
    assert pg.evaluate("window.__head === document.querySelector('#mm-band .bd-h')")
    look(False, True)
    resized(pg, *upright)
    side_now = 'document.body.classList.contains("mm-side")'
    # the search field has the focus: a width that changes is a turned screen, the board follows at once; the keyboard then takes height away and nothing turns
    press(pg, '.rp-search-btn')
    pg.focus('#sr-in')
    resized(pg, *wide)
    assert focused(pg) == 'sr-in' and pg.evaluate(side_now)
    check_places(pg, True)
    resized(pg, *upright)
    assert focused(pg) == 'sr-in' and not pg.evaluate(side_now)
    short = (upright[0], upright[0] - 60)
    resized(pg, *short)
    assert focused(pg) == 'sr-in' and pg.evaluate('innerWidth > innerHeight && !document.body.classList.contains("mm-side") && !document.body.classList.contains("mm-low")')
    check_places(pg, False)
    # the field left, the keyboard still there: not at once; at the resize that closes it, and the map is not taken back to the leg
    pg.evaluate("map.panBy([200, 0], { animate: false })")
    center = "[map.getCenter().lat, map.getCenter().lng]"
    before = pg.evaluate(center)
    assert pg.evaluate("document.activeElement.blur(), " + side_now) is False
    resized(pg, *upright)
    pg.wait_for_timeout(600)
    assert not pg.evaluate(side_now) and all(abs(a - b) < .002 for a, b in zip(pg.evaluate(center), before)), (pg.evaluate(center), before)
    # the field left and no resize follows: half a second later
    pg.focus('#sr-in')
    resized(pg, *short)
    assert pg.evaluate("document.activeElement.blur(), " + side_now) is False
    pg.wait_for_timeout(200)
    assert not pg.evaluate(side_now)
    pg.wait_for_function(side_now, timeout=3000)
    settle(pg)
    check_places(pg, True)
    # without a flight: no board, however the screen turns; a point touched brings it, and its state is kept the same way
    resized(pg, *upright)
    tap(pg, '#mm-vol')
    tap(pg, '[data-mm-fl$="|CAESAR"] [data-mm=star]')
    tap(pg, '#mm-vol')
    settle(pg)
    for shape in (wide, upright, wide, upright):
        resized(pg, *shape)
        check_no_board(pg)
    pg.locator('.mm-pt[data-mm-flight$="|CAESAR"][data-mm-i="2"]').dispatch_event('click')
    settle(pg)
    for open_ in (True, False):
        set_open(pg, open_)
        turn(open_, leg=False)


def test_fold_and_open(pages, size):
    """"Fold" and "Open" are one button, in the same corner of the board in both states, its chevron above its word; the map takes the place the board leaves and gives it back; the
    focus stays on the button, and on a button of the foot when the one touched becomes inactive."""
    w, h, touch = size
    pg = flight(pages, w, h, touch)
    side = w > h
    button = """() => { const R = e => e.getBoundingClientRect(), b = document.getElementById('mm-band'), e = b.querySelector('[data-mm=fo]');
      return { at: [Math.round(R(b).right - R(e).right), Math.round(R(e).top - R(b).top)], text: e.textContent, expanded: e.getAttribute('aria-expanded'), size: [R(e).width, R(e).height],
        above: R(e.querySelector('svg')).bottom <= R(e.querySelector('span')).top + .5 }; }"""
    seen = {}
    # the settings open where their boxes are seen, also on a low screen
    low = flight(pages, 640, 360, True)
    press(low, '#mm-band [data-mm=fg]')
    settle(low)
    assert low.evaluate("""() => { const i = document.querySelector('#mm-band input[data-fl=mgrs]').parentElement, r = i.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return e === i || i.contains(e); }""")
    assert focused(low) == 'fg'
    for open_ in (True, False, True):
        set_open(pg, open_)
        settle(pg)
        got, places = pg.evaluate(button), check_places(pg, side)
        assert got['text'] == ('Replier' if open_ else 'Ouvrir') and got['expanded'] == str(open_).lower() and got['above'] and min(got['size']) >= 44, got
        seen[open_] = (got['at'], places['map']['width'] * places['map']['height'])
        assert pg.evaluate("document.getElementById('mm-band').getBoundingClientRect().bottom - document.querySelector('#mm-band .bd-f').getBoundingClientRect().bottom") <= 1, open_
    assert seen[True][0] == seen[False][0] and seen[False][1] > seen[True][1], seen
    fabs = "['mm-dayb', 'mm-aim'].map(i => getComputedStyle(document.getElementById(i)).visibility)"
    press(pg, '.rp-search-btn')                               # the results of the search take the room of the two buttons
    assert pg.evaluate(fabs) == ['hidden', 'hidden']
    pg.keyboard.press('Escape')
    assert pg.evaluate(fabs) == ['visible', 'visible']
    pg.evaluate("document.getElementById('dr-sheet').hidden = false")          # and the sheet of a drawing, when Route Planner shows it
    assert pg.evaluate(fabs) == ['visible', 'hidden']          # "Recentre" alone gives its room: the day button stands at the top
    pg.evaluate("document.getElementById('dr-sheet').hidden = true")
    assert pg.evaluate(fabs) == ['visible', 'visible']
    press(pg, '#mm-band [data-mm=fo]')
    assert focused(pg) == 'fo'
    # folded, a point touched on the map opens the board
    pg.locator('.mm-pt[data-mm-flight$="|CAESAR"][data-mm-i="3"]').dispatch_event('click')
    assert board(pg)['open'] and board(pg)['name'] == 'IP'
    press(pg, '#mm-band [data-mm=nx]')
    assert focused(pg) in ('prev', 'pass')                    # "Next: …" is gone: the first button of the foot that can be used
    for _ in range(4):
        press(pg, '#mm-band [data-mm=pass]')
    assert board(pg)['foot'][1]['off'] and focused(pg) == 'prev'
    press(pg, '#mm-band [data-mm=prev]')
    assert focused(pg) == 'prev'


def test_which_flight_is_mine(pages, size):
    """Without a chosen flight there is no board; a point touched brings it, with "Close" and "This is my flight" (left out by a folded column), which does what the star does. "Change
    flight" shows the list without taking the star off: the same flight comes back at the point where I was, another one at its first point, and "Fold" gives the change up."""
    w, h, touch = size
    side = w > h
    pg = flight(pages, w, h, touch, star=None)
    top_settled(pg)
    check_no_board(pg)

    def touch_point():
        pg.locator('.mm-pt[data-mm-flight$="|SOKOL"][data-mm-i="2"]').dispatch_event('click')
        settle(pg)
    feet = lambda: [(x['act'], x['text']) for x in board(pg)['foot']]        # noqa: E731
    both = [('nx', 'Fermer'), ('pick', "C'est mon vol")]
    touch_point()
    b = board(pg)
    assert b['open'] and b['label'][0].startswith('Point 2/') and feet() == both and {r['key'].split('|')[-1] for r in b['rows']} == {'SOKOL'}, b
    centre = "[map.getCenter().lat, map.getCenter().lng, map.getZoom()]"
    press(pg, '#mm-band [data-mm=nx]')                                  # "Close": the map alone comes back
    settle(pg)
    check_no_board(pg)
    touch_point()
    press(pg, '#mm-band [data-mm=fo]')
    assert feet() == (both[:1] if side else both)
    press(pg, '#mm-band [data-mm=fo]')
    zoom = pg.evaluate(centre)[2]
    press(pg, '#mm-band [data-mm=pick]')
    settle(pg)
    b = board(pg)
    assert mine(pg) == 'SOKOL' and b['label'][0].startswith('Prochain 1/') and b['open'], b
    assert focused(pg) == 'pass' and pg.evaluate('map.getZoom()') != zoom
    area = free_area(pg)
    for i in (0, 1):                                                    # the current leg is framed
        x, y = on_screen(pg, 'SOKOL', i)
        assert area['left'] <= x <= area['right'] and area['top'] <= y <= area['bottom'], (i, x, y, area)
    press(pg, '#mm-band [data-mm=pass]')
    there = board(pg)['name']

    def change():
        set_open(pg, True)
        press(pg, '#mm-band [data-mm=fg]')
        press(pg, '#mm-band [data-mm=chg]')
        got = pick_list(pg)
        assert got['title'] == 'Quel est ton vol\xa0?' and got['open'] and [r['name'] for r in got['rows']] == ['CAESAR', 'SOKOL', 'GRACH', 'BERKUT'], got
        assert got['rows'][1]['meta'].endswith('× MiG-21Bis') and got['rows'][0]['from'] == 'AKROTIRI'
        assert mine(pg) != ''                                           # the star stays while the list shows
    change()
    press(pg, '#mm-band [data-mm=fo]')                                  # "Fold" on the list: the change is given up, the board of my flight, folded
    b = board(pg)
    assert pick_list(pg) is None and b['open'] is False and b['name'] == there and mine(pg) == 'SOKOL', b
    change()
    press(pg, '#mm-band .rw.fl[data-key$="|SOKOL"]')
    assert mine(pg) == 'SOKOL' and board(pg)['name'] == there and board(pg)['label'][0].startswith('Prochain 2/') and board(pg)['open'] is True
    change()
    press(pg, '#mm-band .rw.fl[data-key$="|CAESAR"]')
    assert mine(pg) == 'CAESAR' and board(pg)['name'] == 'WP1'
    press(pg, '#mm-band [data-mm=pass]')
    change()
    tap(pg, '#mm-vol')                                                  # left without choosing: the flight and the point are kept
    tap(pg, '#mm-vol')
    assert board(pg)['name'] == 'POLIS'
    change()
    pg = reload(pg)
    pg.wait_for_selector('#mm-band .d3')
    assert mine(pg) == 'CAESAR' and board(pg)['name'] == 'POLIS'


def test_another_point_and_the_ends(pages, size, tmp_path):
    """A point touched in the list is shown with its own list, and one button leads back to my next point; "Previous" is inactive on the first point, the big button on the last one;
    after each point passed the next one is in sight in the list, and the map follows at the same zoom."""
    w, h, touch = size
    pg = flight(pages, w, h, touch)
    top_settled(pg)
    set_open(pg, True)
    settle(pg)
    seen = """() => { const r = document.querySelector('#mm-band .rw.nx'); let s = r.parentElement; while (!/auto|scroll/.test(getComputedStyle(s).overflowY)) s = s.parentElement;
      const a = r.getBoundingClientRect(), b = s.getBoundingClientRect(); return a.top >= b.top - 1 && a.bottom <= b.bottom + 1; }"""
    b = board(pg)
    assert b['foot'][0]['off'] and not b['foot'][1]['off'] and pg.evaluate(seen)
    press(pg, '#mm-band button.rw[data-i="3"]')
    settle(pg)
    b = board(pg)
    assert b['name'] == 'IP' and b['label'][0] == 'Point 3/5' and [(x['act'], x['name']) for x in b['foot']] == [('nx', 'Prochain\xa0: WP1')]
    assert pg.get_attribute('#mm-band button.rw[data-i="3"]', 'aria-current') == 'true'
    area, (x, y) = free_area(pg), on_screen(pg, 'CAESAR', 3)
    assert area['left'] <= x <= area['right'] and area['top'] <= y <= area['bottom']
    press(pg, '#mm-band [data-mm=nx]')
    assert board(pg)['name'] == 'WP1'
    pg.evaluate("map.setZoom(9, { animate: false })")
    for i in (2, 3, 4, 5):
        press(pg, '#mm-band [data-mm=pass]')
        settle(pg)
        assert board(pg)['label'][0] == 'Prochain %d/5' % i and pg.evaluate(seen), i
        assert pg.evaluate('map.getZoom()') == 9
        assert_centred(pg, 'CAESAR', i)
    b = board(pg)
    assert b['foot'][1]['off'] and b['foot'][1]['text'] == 'Dernier point' and not b['foot'][0]['off']
    # folded on the right of the map, the big button says "Passed" alone and its read name keeps the point
    press(pg, '#mm-band [data-mm=prev]')
    set_open(pg, False)
    go = board(pg)['foot'][1]
    assert go['name'] == 'KARAVOSTASI passé' and go['text'] == ('Passé' if w > h else 'KARAVOSTASI passé'), go
    # a long flight: where the list scrolls by itself the next point is brought into sight, also on entering, on a reload, on a flight chosen and on the settings closed, and the data
    # stay; elsewhere all scrolls together and comes back to its top when the point shown changes
    long_ = {str(i + 1): {'x': -35775.0 + 2500 * i, 'y': -268903.0 - 2500 * i, 'name': 'P%d' % i, 'alt': 10, 'alt_type': 'BARO', 'speed': 50} for i in range(24)}
    path = tmp_path / 'many.json'
    path.write_text(json.dumps({'format': 'dcs-flight-package-v2', 'theatre': 'Syria', 'missionDate': '2026-12-12',
                                'flights': [{'groupName': 'MANY', 'coalition': 'red', 'route': {'points': long_}, 'units': [{'type': 'Mi-24P', 'name': 'MANY 1-1'}]}]}), encoding='utf-8')
    pg = flight(pages, w, h, touch, star='MANY', files=[path])
    set_open(pg, True)
    for _ in range(14):
        press(pg, '#mm-band [data-mm=pass]')
    settle(pg)
    data = """() => { const b = document.getElementById('mm-band'), m = b.querySelector('[data-f=mgrs]').getBoundingClientRect(), t = b.querySelector('.d3').getBoundingClientRect(),
      e = document.elementFromPoint(m.left + m.width / 2, m.top + m.height / 2); return m.top >= t.bottom - 1 && !!e && !!e.closest('[data-f=mgrs]'); }"""
    assert pg.evaluate(data)                                                      # after "passed", MGRS is in sight, at every size
    if w >= 720:
        assert pg.evaluate(seen) and pg.evaluate("document.querySelector('#mm-band .bd-r').scrollTop") > 0
        for act in ('reload', 'enter', 'settings', 'flight'):
            if act == 'reload':
                pg = reload(pg)
                pg.wait_for_selector('#mm-band .d3')
            elif act == 'enter':
                tap(pg, '#mm-vol')
                tap(pg, '#mm-vol')
            elif act == 'settings':
                press(pg, '#mm-band [data-mm=fg]')
                press(pg, '#mm-band [data-mm=fg]')
            else:
                press(pg, '#mm-band [data-mm=fg]')
                press(pg, '#mm-band [data-mm=chg]')
                press(pg, '#mm-band .rw.fl')
            settle(pg)
            assert pg.evaluate(seen) and pg.evaluate(data), act
    else:
        pg.evaluate("document.querySelector('#mm-band .bd-b').scrollTop = 500")
        press(pg, '#mm-band [data-mm=prev]')
        assert pg.evaluate("document.querySelector('#mm-band .bd-b').scrollTop") == 0 and pg.evaluate(data)
    # names of thirty characters: the name is cut, never "passé"; the board holds in its place; "Last point" stands whole in the folded board
    names = [('Point de passage numéro %d xxxxxxxxxxxx' % i)[:30] for i in range(3)]
    points = {str(i + 1): {'x': -35775.0 + 9000 * i, 'y': -268903.0 - 9000 * i, 'name': n, 'alt': 10, 'alt_type': 'BARO', 'speed': 50} for i, n in enumerate(names)}
    path = tmp_path / 'long.json'
    path.write_text(json.dumps({'format': 'dcs-flight-package-v2', 'theatre': 'Syria', 'missionDate': '2026-12-12',
                                'flights': [{'groupName': 'LONG', 'coalition': 'red', 'route': {'points': points}, 'units': [{'type': 'Mi-24P', 'name': 'LONG 1-1'}]}]}), encoding='utf-8')
    pg = flight(pages, w, h, touch, star='LONG', files=[path])
    whole = """() => { const b = document.getElementById('mm-band'), go = b.querySelector('.bd-f button.go').getBoundingClientRect(), words = [...b.querySelectorAll('.bd-f button.go .w')].map(e => e.getBoundingClientRect());
      return words.length > 0 && words.every(r => r.left >= go.left - .5 && r.right <= go.right + .5 && r.top >= go.top - .5 && r.bottom <= go.bottom + .5) && b.scrollWidth <= b.clientWidth + 1 && b.scrollHeight <= b.clientHeight + 1; }"""
    for open_ in (True, False):
        set_open(pg, open_)
        settle(pg)
        assert pg.evaluate(whole), open_
    press(pg, '#mm-band [data-mm=pass]')
    for open_ in (True, False):                                         # the last point: the big button says so, whole
        set_open(pg, open_)
        settle(pg)
        assert board(pg)['foot'][1]['off'] and pg.evaluate(whole), open_


@pytest.mark.parametrize('w,h,touch', [(412, 915, True), (1280, 800, False)], ids=SIZE_IDS[::-1])
def test_the_day_button_under_the_search(pages, w, h, touch):
    """Day or night stands at the top left, under the search, with a flight and without; the full screen button, when it shows in flight mode, goes under it. Outside flight mode it stays."""
    pg = pages(w, h, touch)
    open_files(pg, PACKAGES)
    rect = "s => { const e = document.querySelector(s); if (!e.getClientRects().length) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom, r.width, r.height]; }"
    outside = pg.evaluate(rect, '.rp-full-btn')
    for star in (False, True):
        if star:
            tap(pg, '#mm-vol')
            tap(pg, '[data-mm-fl$="|CAESAR"] [data-mm=star]')
        tap(pg, '#mm-vol')
        settle(pg)
        day, search = pg.evaluate(rect, '#mm-dayb'), pg.evaluate(rect, '.rp-search-btn')
        assert day == [10, 66, 58, 114, 48, 48] and search[3] <= day[1], (day, search)
        assert pg.evaluate(rect, '.rp-full-btn') is None
        pg.evaluate("document.body.classList.add('mm-fsoff')")          # the browser has left the full screen
        full = pg.evaluate(rect, '.leaflet-control.rp-full')        # the control as it is seen, its border included
        assert full[0] == 10 and full[1] == day[3] + 8 and pg.evaluate(rect, '#mm-dayb') == day, (full, day)
        assert free_area(pg)['top'] >= day[3]
        pg.evaluate("document.body.classList.remove('mm-fsoff')")
    tap(pg, '#mm-vol')
    assert pg.evaluate(rect, '.rp-full-btn') == outside
