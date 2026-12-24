"""The coordinates of a point (bubble and strip of the Route Planner) in flight mode, at 1280 x 800 with a mouse and at 412 x 915 with a finger.

What is read: the styles computed by the browser and the rectangles of the DOM, never a screenshot.
The gesture: a right click with the mouse; with a finger, a "contextmenu" event sent to the element under the point aimed at (what the long press of a touch screen ends in)."""
import re

import pytest

from _banc import PACKAGES, SIZE_IDS, SIZES, open_files, record, tap

RECT = "e => { const r = e.getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, bottom: r.bottom }; }"
WRAP = '.co-popup .leaflet-popup-content-wrapper'

# the night red of flight mode (mm/mm.css), and the colours of the Route Planner's own bubble and strip
BG, EDGE, TEXT, LABEL, VALUE, PRESSED, PRESSED_TEXT = 'rgb(13, 8, 6)', 'rgb(58, 29, 21)', 'rgb(216, 74, 44)', 'rgb(216, 74, 44)', 'rgb(224, 77, 45)', 'rgb(36, 16, 11)', 'rgb(224, 77, 45)'
PAPER, INK = 'rgb(227, 214, 181)', 'rgb(31, 28, 22)'


@pytest.fixture(params=SIZES, ids=SIZE_IDS)
def size(request):
    return request.param


def ask(pg, x, y):
    """The coordinates bubble asked at the point (x, y) of the page."""
    if pg.mm_touch:
        pg.evaluate("""([x, y]) => { const e = document.elementFromPoint(x, y);
          e.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: x, clientY: y, button: 2 })); }""", [x, y])
    else:
        pg.mouse.click(x, y, button='right')
    pg.wait_for_selector('.co-popup')


def in_map(pg, fx, fy):
    """A point of the page at the fraction (fx, fy) of the map as it is now."""
    r = pg.evaluate("map.getContainer().getBoundingClientRect().toJSON()")
    return r['left'] + r['width'] * fx, r['top'] + r['height'] * fy


def style(pg, sel, *props):
    return pg.evaluate("([sel, props]) => { const s = getComputedStyle(document.querySelector(sel)); return props.map(p => s[p]); }", [sel, list(props)])


def flight_mode(pg):
    """Caesar's package opened, its flight starred, flight mode open (night): the card of the next point is shown."""
    open_files(pg, PACKAGES)
    tap(pg, '[data-mm-fl$="|CAESAR"] [data-mm=star]')
    tap(pg, '#mm-vol')
    pg.wait_for_selector('#mm-fiche:not([hidden])')


def test_bubble_colours(pages, size):
    """R1: at night in flight mode the bubble is in the red of the mode; by day and outside flight mode, in the colours of the Route Planner."""
    w, h, touch = size
    pg = pages(w, h, touch)
    open_files(pg, PACKAGES)
    tap(pg, '[data-mm-fl$="|CAESAR"] [data-mm=star]')
    # outside flight mode: the Route Planner's colours, as measured on the base
    ask(pg, *in_map(pg, .5, .5))
    assert style(pg, WRAP, 'backgroundColor', 'color') == [PAPER, INK]
    out = {'bg': style(pg, WRAP, 'backgroundColor', 'color')}
    pg.keyboard.press('Escape')
    pg.wait_for_selector('.co-popup', state='detached')
    # flight mode at night
    tap(pg, '#mm-vol')
    if w < 720:
        tap(pg, '#mm-band [data-mm=fo]')
    pg.wait_for_selector('#mm-fiche:not([hidden])')
    ask(pg, *in_map(pg, .3, .4))
    got = {
        'wrapper': style(pg, WRAP, 'backgroundColor', 'borderTopColor', 'borderTopWidth', 'color'),
        'tip': style(pg, '.co-popup .leaflet-popup-tip', 'backgroundColor'),
        'title': style(pg, '.co-h', 'color'), 'sigla': style(pg, '.co-k', 'color'), 'value': style(pg, '.co-v', 'color'),
        'row': style(pg, '.co-row', 'borderTopColor'), 'close': style(pg, '.co-popup a.leaflet-popup-close-button', 'color'),
        'button': style(pg, '.co-cp', 'color', 'borderTopColor', 'backgroundColor'),
    }
    assert got['wrapper'] == [BG, EDGE, '1px', VALUE] and got['tip'] == [BG]
    assert got['title'] == [LABEL] and got['sigla'] == [LABEL] and got['value'] == [VALUE]
    assert got['row'] == [EDGE] and got['close'] == [TEXT]
    assert got['button'] == [TEXT, EDGE, 'rgba(0, 0, 0, 0)']
    assert pg.evaluate("[...document.querySelectorAll('.co-v')].map(e => getComputedStyle(e).color)") == [VALUE] * 3
    # pressed: the mouse hovers the first button; the copy turns the button to "Copié"
    if not touch:
        pg.hover('.co-cp')
        pg.wait_for_function("() => getComputedStyle(document.querySelector('.co-cp')).backgroundColor === '%s'" % PRESSED)        # the hover state comes with the next frame
        assert style(pg, '.co-cp', 'backgroundColor', 'color') == [PRESSED, PRESSED_TEXT]
    tap(pg, '.co-cp')
    pg.wait_for_selector('.co-cp.ok')
    pg.wait_for_function("() => getComputedStyle(document.querySelector('.co-cp.ok')).borderTopColor === '%s'" % TEXT)        # the copied state is painted with the next frame
    assert pg.text_content('.co-cp.ok').strip() == 'Copié'
    got['copied'] = style(pg, '.co-cp.ok', 'backgroundColor', 'borderTopColor', 'color')
    assert got['copied'] == [PRESSED, TEXT, PRESSED_TEXT]
    # by day: the bubble goes back to the paper of the theme (the bubble stays open)
    tap(pg, '#mm-band [data-mm=day]')
    assert pg.evaluate('document.body.classList.contains("mm-jour")')
    paper = pg.evaluate("""() => { const e = document.createElement('i'); e.style.background = 'var(--paper-light)'; document.body.appendChild(e);
      const c = getComputedStyle(e).backgroundColor; e.remove(); return c; }""")
    got['day'] = style(pg, WRAP, 'backgroundColor', 'color')
    assert got['day'][0] == paper == PAPER and got['day'][1] != VALUE
    assert style(pg, '.co-v', 'color') != [VALUE] and style(pg, '.co-cp', 'borderTopColor') != [EDGE]
    record('coordonnees_bulle_%dx%d' % (w, h), {'outside_flight_mode': out, 'night': got})


def test_strip_and_bubble_clear_of_the_card(pages):
    """R2 and R3 at 1280 x 800: the strip stands in the bottom left corner in flight mode, in the red at night, and goes back to the bottom right (before the attribution) when the mode
    closes; a bubble asked just left of the card of a point does not cut it."""
    pg = pages(1280, 800, False)
    open_files(pg, PACKAGES)
    tap(pg, '[data-mm-fl$="|CAESAR"] [data-mm=star]')
    corner = "() => { const b = document.getElementById('co-bar'); return { parent: b.parentNode.className, siblings: [...b.parentNode.children].map(e => e.id || e.className) }; }"
    before = pg.evaluate(corner)
    assert before['parent'] == 'leaflet-bottom leaflet-right' and before['siblings'][0] == 'co-bar'
    assert any('rp-infoctl' in s for s in before['siblings'][1:])            # the strip is before the "i" of the credits
    # outside flight mode the strip follows the pointer, in the colours of the Route Planner
    pg.mouse.move(*in_map(pg, .5, .5))
    pg.wait_for_function("() => !document.getElementById('co-bar').hidden")
    assert pg.evaluate("document.getElementById('co-bar').textContent").startswith('MGRS')
    assert style(pg, '#co-bar', 'backgroundColor', 'color') == ['rgba(26, 28, 20, 0.88)', 'rgb(232, 220, 184)']
    # flight mode at night
    tap(pg, '#mm-vol')
    pg.wait_for_selector('#mm-fiche:not([hidden])')
    assert pg.evaluate(corner)['parent'] == 'leaflet-bottom leaflet-left'
    pg.mouse.move(*in_map(pg, .4, .4))
    pg.wait_for_function("() => !document.getElementById('co-bar').hidden")
    mgrs = pg.evaluate("document.getElementById('co-bar').textContent")
    assert mgrs.startswith('MGRS') and len(mgrs) > 8
    ground, edge, text = style(pg, '#co-bar', 'backgroundColor', 'borderTopColor', 'color')
    assert re.fullmatch(r'color\(srgb 0\.0509\d* 0\.0313\d* 0\.0235\d* / 0\.88\)', ground) and [edge, text] == [EDGE, VALUE]       # the ground of the night, 88 %
    bar = pg.eval_on_selector('#co-bar', RECT)
    mapr = pg.evaluate("map.getContainer().getBoundingClientRect().toJSON()")
    fiche = pg.eval_on_selector('#mm-fiche', RECT)
    assert bar['left'] < mapr['left'] + 40 and bar['bottom'] > mapr['bottom'] - 40 and bar['right'] < fiche['left']
    # by day the strip is still on the left, in the colours of the Route Planner
    tap(pg, '#mm-band [data-mm=day]')
    assert pg.evaluate(corner)['parent'] == 'leaflet-bottom leaflet-left'
    assert style(pg, '#co-bar', 'backgroundColor', 'color') == ['rgba(26, 28, 20, 0.88)', 'rgb(232, 220, 184)']
    tap(pg, '#mm-band [data-mm=day]')
    # a bubble asked just left of the card, at its height: the map moves, and the bubble clears the card by 8 px and stays inside the map
    f = pg.eval_on_selector('#mm-fiche', RECT)
    x, y = f['left'] - 20, (f['top'] + f['bottom']) / 2
    c0 = pg.evaluate("[map.project(map.getCenter()).x, map.project(map.getCenter()).y]")
    ask(pg, x, y)
    pg.wait_for_timeout(500)                                                # the bubble's own pan, if any, is over
    c1 = pg.evaluate("[map.project(map.getCenter()).x, map.project(map.getCenter()).y]")

    def rect():
        a, t = pg.eval_on_selector(WRAP, RECT), pg.eval_on_selector('.co-popup .leaflet-popup-tip-container', RECT)
        return {'left': min(a['left'], t['left']), 'top': min(a['top'], t['top']), 'right': max(a['right'], t['right']), 'bottom': max(a['bottom'], t['bottom'])}

    def cut(a, b):
        return not (a['right'] <= b['left'] or a['left'] >= b['right'] or a['bottom'] <= b['top'] or a['top'] >= b['bottom'])
    after = rect()
    dx, dy = c1[0] - c0[0], c1[1] - c0[1]
    prior = {'left': after['left'] + dx, 'right': after['right'] + dx, 'top': after['top'] + dy, 'bottom': after['bottom'] + dy}      # where the bubble opened, before the map moved
    assert cut(prior, f), (prior, f)                                       # it did cover the card
    assert (dx or dy) and not cut(after, f)
    assert after['right'] <= f['left'] - 8 or after['bottom'] <= f['top'] - 8, (after, f)
    assert after['top'] >= mapr['top'] + 72 and after['left'] >= mapr['left'] + 64
    record('coordonnees_bulle_fiche_1280x800', {'fiche': f, 'bubble_before': prior, 'bubble_after': after, 'map_moved_px': [dx, dy]})
    pg.keyboard.press('Escape')
    # leaving flight mode: the strip goes back to its corner, in its place, in the colours of the Route Planner
    tap(pg, '#mm-vol')
    assert pg.evaluate(corner) == before
    pg.mouse.move(*in_map(pg, .5, .5))
    pg.wait_for_function("() => !document.getElementById('co-bar').hidden")
    assert style(pg, '#co-bar', 'backgroundColor', 'color') == ['rgba(26, 28, 20, 0.88)', 'rgb(232, 220, 184)']
