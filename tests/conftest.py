"""Shared fixtures: one Chromium per test file; every page is opened by a factory and closed after the test, which also checks the console stayed clean."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _banc  # noqa: E402


@pytest.fixture(scope='module')
def browser():
    from playwright.sync_api import sync_playwright
    if not _banc.CHROMIUM.exists():
        pytest.fail('Chromium not found: %s (MM_CHROMIUM)' % _banc.CHROMIUM)
    with sync_playwright() as p:
        # no subpixel smoothing: where the fonts ask for it, the letters get coloured fringes, which the tests that read pixels would take for colours of the page
        b = p.chromium.launch(executable_path=str(_banc.CHROMIUM), args=['--no-sandbox', '--disable-lcd-text'])
        yield b
        b.close()


@pytest.fixture
def pages(browser):
    """pages(w, h, touch, **options) -> a page of the built file. At the end of the test: no console error, no page error."""
    made = []

    def make(w, h, touch=False, **kw):
        p = _banc.new_page(browser, w, h, touch, **kw)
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
