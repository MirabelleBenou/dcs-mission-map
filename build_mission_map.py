#!/usr/bin/env python3
"""Build Mission Map: the "Mission Map" profile of the Route Planner of DCS Mission Plan, plus what is specific to Mission Map (mm/).

    python3 -B build_mission_map.py --mp <clone of dcs-mission-plan>          writes dist/dcs_mission_map.html
    python3 -B build_mission_map.py --mp <clone of dcs-mission-plan> --check  builds in a temporary folder and compares with dist/

The clone must be at the commit pinned in mission_plan_base.json, and unmodified (otherwise nothing is written and the exit code is not zero).
The pictogram of the Squadron Ready Room family is read from assets/brand/pictogramme.svg (the build stops, before writing anything, if it is missing) and enters the page as window.MM_BRAND (mm_brand.js).
The Route Planner code is never copied nor patched here: it enters the page through the build of the clone. Standard library only.
"""
import argparse
import base64
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from version_block import SUITE_VERSION, DEV_BUILD  # noqa: E402

DIST = os.path.join(HERE, 'dist', 'dcs_mission_map.html')
BASE = os.path.join(HERE, 'mission_plan_base.json')
PICTO = os.path.join(HERE, 'assets', 'brand', 'pictogramme.svg')
TITLE = 'Mission Map'
DEV_MARK = 'data-dev-build'      # only a build with DEV_BUILD > 0 carries it: the release action refuses a page that contains it

# What mm/*.js may use of the Route Planner: everything goes through window.RPMM (contract 2, MIN_CONTRACT or more). The closed list left is the three globals that mm/*.js wraps
# (the Route Planner calls them by their global names, declared at the head of its script) and L (Leaflet); their originals are taken from RPMM.
MIN_CONTRACT = 2
CLOSED_FUNCTIONS = ['persistLayers', 'drawLayers', 'setLang']
CLOSED_VARIABLES = []
RPMM_NAMES = ['setTheatre', 'toMGRS', 'toDMS', 'legInfo', 'declAt', 'navYear', 'rpDissD0', 'dissCells', 'dissKind', 'fmtDist', 'fmtVar',
              'dcsToLl', 'rtmCompute', 'dissTheatreOk', 'dissRot', 'impZipText', 'zipFindEntry', 'cfRead', 'cfLayer', 'cfMerge', 'persistLayers', 'layersChanged', 'drawLayers', 'showToast', 'setLang',
              'map', 'state', 'layers', 'lang', 'theatres', 'ready', 'version', 'contract']


def die(msg):
    raise SystemExit('[ERROR] ' + msg)


def read_base():
    try:
        with open(BASE, encoding='utf-8') as f:
            base = json.load(f)
        return base['repo'], base['tag'], base['commit']
    except (OSError, ValueError, KeyError) as e:
        die('mission_plan_base.json unreadable (%s)' % e)


def check_clone(mp):
    """The HEAD of the clone must be the pinned commit: otherwise nothing is built."""
    _repo, tag, commit = read_base()
    if not os.path.isfile(os.path.join(mp, 'build_route_planner.py')):
        die('%s is not a clone of dcs-mission-plan (build_route_planner.py missing)' % mp)
    try:
        r = subprocess.run(['git', '-C', mp, 'rev-parse', 'HEAD'], capture_output=True, text=True)
    except OSError as e:
        die('git is needed to read the commit of the clone (%s)' % e)
    head = r.stdout.strip()
    if r.returncode != 0 or head != commit:
        die('the clone %s is at %s, not at %s (%s): nothing written' % (mp, head or '?', commit, tag))
    try:
        st = subprocess.run(['git', '-C', mp, 'status', '--porcelain'], capture_output=True, text=True)
    except OSError as e:
        die('git is needed to read the state of the clone (%s)' % e)
    if st.returncode != 0 or st.stdout.strip():
        die('the clone %s has changes of its own (git status is not clean): nothing written' % mp)


def version_js():
    """The build number as the page reads it. In a dev build, window.MM_BUILD_MARK also carries the dev mark onto the version element: the mark is written here, never in mm.js."""
    if type(DEV_BUILD) is not int or DEV_BUILD < 0:
        die('DEV_BUILD of version_block.py must be an integer >= 0 (%r)' % (DEV_BUILD,))
    if DEV_BUILD > 0:
        v = 'MM-V%s+%d' % (SUITE_VERSION, DEV_BUILD)
        return ('window.MM_BUILD = Object.freeze({ version: %s, dev: %d });\n'
                'window.MM_BUILD_MARK = function (el) { el.setAttribute(%s, ""); };\n') % (json.dumps(v), DEV_BUILD, json.dumps(DEV_MARK))
    return ('window.MM_BUILD = Object.freeze({ version: %s, dev: 0 });\n'
            'window.MM_BUILD_MARK = function () {};\n') % json.dumps('MM-V%s' % SUITE_VERSION)


def verify_names(html):
    """The contract of window.RPMM must be MIN_CONTRACT or more; every name of the closed list, and every name of RPMM, must exist in the page: otherwise the build fails."""
    missing = []
    for n in CLOSED_FUNCTIONS:
        if not re.search(r'(?m)^(?:async\s+)?function\s+%s\s*\(' % re.escape(n), html):
            missing.append(n)
    for n in CLOSED_VARIABLES:
        if not re.search(r'(?m)^(?:let|const|var)\s+%s\b' % re.escape(n), html):
            missing.append(n)
    if not re.search(r'Leaflet\s+\d+\.\d+', html):
        missing.append('L')
    m = re.search(r'window\.RPMM\s*=\s*Object\.freeze\(\{(.*?)\n  \}\);', html, re.S)
    if not m:
        missing.append('window.RPMM')
    else:
        body = m.group(1)
        c = re.search(r'(?<![\w$])contract\s*:\s*(\d+)', body)
        if not c:
            die('window.RPMM of the clone has no "contract: <n>" (the build stops)')
        if int(c.group(1)) < MIN_CONTRACT:
            die('window.RPMM of the clone is at contract %s, Mission Map needs %d or more (the build stops)' % (c.group(1), MIN_CONTRACT))
        for n in RPMM_NAMES:
            if not re.search(r'(?<![\w$])%s(?![\w$])' % re.escape(n), body):
                missing.append('RPMM.' + n)
    if missing:
        die('the Route Planner of the clone no longer has what Mission Map reads: %s (the build stops)' % ', '.join(missing))


def brand_js():
    """The pictogram of the family, as the page reads it: window.MM_BRAND.picto, a data: URL of assets/brand/pictogramme.svg (the bytes of the file, base64). One line."""
    try:
        with open(PICTO, 'rb') as f:
            raw = f.read()
    except OSError as e:
        die('assets/brand/pictogramme.svg unreadable (%s)' % e)
    return 'window.MM_BRAND = Object.freeze({ picto: %s });\n' % json.dumps('data:image/svg+xml;base64,' + base64.b64encode(raw).decode('ascii'))


def build_page(mp, tmp, brand=None):
    """The page, as text, built by the clone's build_route_planner.py in the temporary folder tmp: mm_version.js and mm_brand.js (the pictogram, read here unless main() has already read it: brand) come before the files of mm/."""
    if brand is None:
        brand = brand_js()
    vjs = os.path.join(tmp, 'mm_version.js')
    with open(vjs, 'w', encoding='utf-8', newline='\n') as f:
        f.write(version_js())
    bjs = os.path.join(tmp, 'mm_brand.js')
    with open(bjs, 'w', encoding='utf-8', newline='\n') as f:
        f.write(brand)
    out = os.path.join(tmp, 'page.html')
    cmd = [sys.executable, '-B', os.path.join(mp, 'build_route_planner.py'), '--profile', 'mission-map', '--out', out, '--title', TITLE]
    for css in sorted(glob.glob(os.path.join(HERE, 'mm', '*.css'))):
        cmd += ['--add-css', css]
    cmd += ['--add-js', vjs, '--add-js', bjs]
    for js in sorted(glob.glob(os.path.join(HERE, 'mm', '*.js'))):
        cmd += ['--add-js', js]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp)
    if r.returncode != 0:
        die('the Route Planner build failed:\n' + (r.stdout + r.stderr).strip())
    with open(out, 'rb') as f:
        data = f.read()
    html = data.decode('utf-8')
    verify_names(html)
    has_mark = DEV_MARK in html
    if has_mark != (DEV_BUILD > 0):
        die('%s is %s in the page with DEV_BUILD = %d' % (DEV_MARK, 'present' if has_mark else 'absent', DEV_BUILD))
    return data


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build dist/dcs_mission_map.html from the Route Planner of a clone of dcs-mission-plan.')
    ap.add_argument('--mp', required=True, help='a clone of dcs-mission-plan, at the commit of mission_plan_base.json')
    ap.add_argument('--check', action='store_true', help='build in a temporary folder and compare with dist/ (exit code 1 if it differs)')
    a = ap.parse_args(argv)
    mp = os.path.abspath(a.mp)
    check_clone(mp)
    brand = brand_js()          # read before anything is written (no dist/, no temporary folder)
    with tempfile.TemporaryDirectory(prefix='mm_build_') as tmp:
        data = build_page(mp, tmp, brand)
        if a.check:
            try:
                with open(DIST, 'rb') as f:
                    cur = f.read()
            except OSError:
                die('dist/dcs_mission_map.html is missing')
            if cur != data:
                die('dist/dcs_mission_map.html is not what this source builds: run build_mission_map.py and commit it')
            print('[OK] dist/dcs_mission_map.html is up to date (%d bytes)' % len(data))
            return
        os.makedirs(os.path.dirname(DIST), exist_ok=True)
        part = DIST + '.part'
        try:
            with open(part, 'wb') as f:
                f.write(data)
            os.replace(part, DIST)
        finally:
            if os.path.exists(part):
                os.remove(part)
    print('[OK] dist/dcs_mission_map.html - %d bytes - %s' % (len(data), 'MM-V%s+%d' % (SUITE_VERSION, DEV_BUILD) if DEV_BUILD > 0 else 'MM-V%s' % SUITE_VERSION))


if __name__ == '__main__':
    main()
