"""The build of Mission Map: the pinned clone, byte-for-byte reproducibility, --check, the closed list of names, the dev mark, the files of the repository.

Every build that is not the repository's own runs in a temporary folder (a copy of the sources, or a copy of the clone): the repository is never modified."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import _banc
from _banc import DIST, ROOT, mp_clone, tmp_copy

SOURCES = ['build_mission_map.py', 'version_block.py', 'mission_plan_base.json', 'mm', 'dist', 'assets']
COMMIT = json.loads((ROOT / 'mission_plan_base.json').read_text(encoding='utf-8'))['commit']     # the pinned commit, read where it is pinned


def build(folder, mp, *args):
    return subprocess.run([sys.executable, '-B', str(Path(folder) / 'build_mission_map.py'), '--mp', str(mp), *args], capture_output=True, text=True)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args, cwd=None):
    r = subprocess.run(['git', *args], capture_output=True, text=True, cwd=str(cwd) if cwd else None)
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.fixture(scope='module')
def mp():
    p = mp_clone()
    assert git('rev-parse', 'HEAD', cwd=p).strip() == COMMIT, 'the clone must be at the pinned commit'
    return p


# ---------------------------------------------------------------- the pinned commit, the same bytes twice, --check

def test_refuses_a_clone_at_another_commit(mp, tmp_path):
    work = tmp_copy(SOURCES)
    other = tmp_path / 'other'
    git('clone', '-q', '--no-hardlinks', mp, str(other))
    git('-c', 'user.name=t', '-c', 'user.email=t@example.com', 'commit', '-q', '--allow-empty', '-m', 'another commit', cwd=other)
    assert git('rev-parse', 'HEAD', cwd=other).strip() != COMMIT
    before = sha(work / 'dist' / 'dcs_mission_map.html')
    for args in ([], ['--check']):
        r = build(work, other, *args)
        assert r.returncode != 0, args
        assert COMMIT in r.stderr and 'nothing written' in r.stderr and 'not at' in r.stderr, r.stderr
    assert sha(work / 'dist' / 'dcs_mission_map.html') == before                 # nothing written
    shutil.rmtree(work / 'dist')
    r = build(work, other)
    assert r.returncode != 0 and not (work / 'dist').exists()                    # not even a folder
    # a folder that is not a clone at all
    r = build(work, tmp_path)
    assert r.returncode != 0 and 'not a clone' in r.stderr


def test_refuses_a_clone_with_changes_of_its_own(mp, tmp_path):
    work = tmp_copy(SOURCES)
    mine = tmp_path / 'dirty'
    git('clone', '-q', '--no-hardlinks', mp, str(mine))
    assert git('rev-parse', 'HEAD', cwd=mine).strip() == COMMIT                  # at the pinned commit, but modified
    before = sha(work / 'dist' / 'dcs_mission_map.html')
    for change in ('modified', 'untracked'):
        if change == 'modified':
            (mine / 'build_route_planner.py').write_text((mine / 'build_route_planner.py').read_text(encoding='utf-8') + '\n', encoding='utf-8')
        else:
            git('checkout', '-q', '--', '.', cwd=mine)
            (mine / 'stray.txt').write_text('x', encoding='utf-8')
        for args in ([], ['--check']):
            r = build(work, mine, *args)
            assert r.returncode != 0 and 'changes of its own' in r.stderr and 'nothing written' in r.stderr, r.stderr
    assert sha(work / 'dist' / 'dcs_mission_map.html') == before


def test_two_builds_give_the_same_bytes(mp):
    work = tmp_copy(SOURCES)
    shutil.rmtree(work / 'dist')
    out = []
    for _ in range(2):
        r = build(work, mp)
        assert r.returncode == 0, r.stderr
        out.append((work / 'dist' / 'dcs_mission_map.html').read_bytes())
        (work / 'dist' / 'dcs_mission_map.html').unlink()
    assert out[0] == out[1] == DIST.read_bytes()                                 # and it is the file of the repository
    _banc.record('build', {'sha256': hashlib.sha256(out[0]).hexdigest(), 'bytes': len(out[0])})


def test_check_is_green_on_dist_and_red_when_it_differs(mp):
    work = tmp_copy(SOURCES)
    r = build(work, mp, '--check')
    assert r.returncode == 0 and 'up to date' in r.stdout, r.stdout + r.stderr
    with open(work / 'dist' / 'dcs_mission_map.html', 'ab') as f:
        f.write(b' ')
    r = build(work, mp, '--check')
    assert r.returncode != 0 and 'not what this source builds' in r.stderr
    (work / 'dist' / 'dcs_mission_map.html').unlink()
    r = build(work, mp, '--check')
    assert r.returncode != 0 and 'missing' in r.stderr


# ---------------------------------------------------------------- the closed list: a name that goes makes the build fail

@pytest.fixture(scope='module')
def clone_copy(mp, tmp_path_factory):
    d = tmp_path_factory.mktemp('clone') / 'mp'
    git('clone', '-q', '--no-hardlinks', mp, str(d))
    return d


CASES = [('persistLayers', 'build_route_planner.py', 'function persistLayers(', 'function persistLayersX('),
         ('drawLayers', 'build_route_planner.py', 'function drawLayers(', 'function drawLayersX('),
         ('setLang', 'build_route_planner.py', 'function setLang(', 'function setLangX('),
         ('RPMM.dcsToLl', 'build_route_planner.py', 'dcsToLl, rtmCompute,', 'rtmCompute,'),
         ('RPMM.rtmCompute', 'build_route_planner.py', 'rtmCompute, dissTheatreOk,', 'dissTheatreOk,'),
         ('RPMM.showToast', 'build_route_planner.py', 'drawLayers, showToast, setLang,', 'drawLayers, setLang,'),
         ('RPMM.layers', 'build_route_planner.py', '    layers: () => CF_LAYERS,\n', ''),
         ('RPMM.lang', 'build_route_planner.py', '    lang: () => CURRENT_LANG,\n', ''),
         ('RPMM.theatres', 'build_route_planner.py', '    theatres: () => THEATRES,\n', ''),
         ('RPMM.fmtVar', 'build_route_planner.py', 'fmtDist, fmtVar,', 'fmtDist,')]


@pytest.mark.parametrize('name,file,old,new', CASES, ids=[c[0] for c in CASES])
def test_a_name_removed_from_the_clone_fails_the_build(mp, clone_copy, name, file, old, new):
    target = clone_copy / file
    text = target.read_text(encoding='utf-8')
    assert old in text, (file, old)
    target.write_text(text.replace(old, new, 1), encoding='utf-8')
    try:
        # a clone with a change of its own is refused before anything is read: the check of the names is called directly, on the modified clone
        work = tmp_copy(SOURCES)
        before = sha(work / 'dist' / 'dcs_mission_map.html')
        spec = importlib.util.spec_from_file_location('mm_build_under_test', work / 'build_mission_map.py')
        mod = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(work))
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(work))
        tmp = work / 'scratch'
        tmp.mkdir()
        with pytest.raises(SystemExit) as e:
            mod.build_page(str(clone_copy), str(tmp))
        msg = str(e.value)
        assert name in msg and 'no longer has what Mission Map reads' in msg, msg
        assert sha(work / 'dist' / 'dcs_mission_map.html') == before            # nothing written
    finally:
        git('checkout', '-q', '--', '.', cwd=clone_copy)


# ---------------------------------------------------------------- the dev mark

def test_the_build_stops_without_the_pictogram_and_writes_nothing(mp):
    work = tmp_copy(SOURCES)
    (work / 'assets' / 'brand' / 'pictogramme.svg').unlink()
    before = sha(work / 'dist' / 'dcs_mission_map.html')
    r = build(work, mp)
    assert r.returncode != 0 and '[ERROR]' in (r.stdout + r.stderr) and 'assets/brand/pictogramme.svg' in (r.stdout + r.stderr), r.stdout + r.stderr
    assert sha(work / 'dist' / 'dcs_mission_map.html') == before                 # dist/ of the copy unchanged


@pytest.mark.parametrize('dev', [1, 0], ids=['DEV_BUILD=1', 'DEV_BUILD=0'])
def test_dev_mark_only_with_a_dev_build(mp, dev):
    work = tmp_copy(SOURCES)
    shutil.rmtree(work / 'dist')
    vb = work / 'version_block.py'
    vb.write_text(re.sub(r'(?m)^DEV_BUILD = \d+', 'DEV_BUILD = %d' % dev, vb.read_text(encoding='utf-8')), encoding='utf-8')
    r = build(work, mp)
    assert r.returncode == 0, r.stderr
    page = (work / 'dist' / 'dcs_mission_map.html').read_bytes()
    suite = re.search(r'(?m)^SUITE_VERSION = "([^"]+)"', vb.read_text(encoding='utf-8')).group(1)
    if dev:
        assert b'data-dev-build' in page and ('MM-V%s+%d' % (suite, dev)).encode() in page and ('dev: %d' % dev).encode() in page
    else:
        assert b'data-dev-build' not in page and ('MM-V%s+' % suite).encode() not in page and ('"MM-V%s", dev: 0' % suite).encode() in page


@pytest.mark.parametrize('dev', [1, 0], ids=['DEV_BUILD=1', 'DEV_BUILD=0'])
def test_dev_mark_in_the_running_page(browser, mp, dev):
    """The version element carries the mark (the attribute is put by the build's own script) only in a dev build."""
    work = tmp_copy(SOURCES)
    shutil.rmtree(work / 'dist')
    vb = work / 'version_block.py'
    vb.write_text(re.sub(r'(?m)^DEV_BUILD = \d+', 'DEV_BUILD = %d' % dev, vb.read_text(encoding='utf-8')), encoding='utf-8')
    assert build(work, mp).returncode == 0
    pg = _banc.new_page(browser, 1280, 800, False, url=(work / 'dist' / 'dcs_mission_map.html').as_uri())
    got = pg.evaluate("[document.getElementById('mm-version').textContent, MM_BUILD.version, document.getElementById('mm-version').hasAttribute('data-dev-build'), document.querySelectorAll('[data-dev-build]').length, MM_BUILD.dev]")
    pg.context.close()
    assert got[0] == got[1] and got[1].startswith('MM-V')                       # the page shows the version the build wrote
    assert got[2:] == ([True, 1, dev] if dev else [False, 0, 0])


# ---------------------------------------------------------------- what mm/*.js calls of the Route Planner

CLOSED = {'persistLayers', 'drawLayers', 'setLang', 'L'}          # the three globals that mm/*.js wraps, and Leaflet
CONTRACT_FUNCTIONS = ['dcsToLl', 'rtmCompute', 'dissTheatreOk', 'dissRot', 'impZipText', 'zipFindEntry', 'cfRead', 'cfLayer', 'cfMerge', 'persistLayers', 'layersChanged',
                      'drawLayers', 'showToast', 'setLang']
CONTRACT_NAMES = CONTRACT_FUNCTIONS + ['CF_LAYERS', 'CURRENT_LANG', 'THEATRES']          # what the contract 2 of RPMM gives: the functions, and layers(), lang(), theatres()
RPMM_KEYS = {'contract', 'version', 'setTheatre', 'toMGRS', 'toDMS', 'legInfo', 'declAt', 'navYear', 'rpDissD0', 'dissCells', 'dissKind', 'fmtDist', 'fmtVar', 'map', 'state', 'ready',
             'layers', 'lang', 'theatres', *CONTRACT_FUNCTIONS}


def strip_js(src):
    """The source without comments and without the text of strings (a string becomes ''), so that only code is left to read."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith('/*', i):
            i = src.index('*/', i) + 2
        elif src.startswith('//', i):
            i = src.index('\n', i) if '\n' in src[i:] else n
        elif c in '\'"`':
            q, i = c, i + 1
            while src[i] != q:
                i += 2 if src[i] == '\\' else 1
            i += 1
            out.append(q + q)
        elif c == '/' and re.search(r'[(=:,!&|?{};\n]\s*$', ''.join(out[-20:])):          # a regular expression literal
            i += 1
            while src[i] != '/' or src[i - 1] == '\\':
                i += 1
            i += 1
            while i < n and src[i].isalpha():
                i += 1
            out.append('/r/')
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def rp_names(html):
    """The names the Route Planner declares at the head of its script (functions, let and const)."""
    fn = set(re.findall(r'(?m)^(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(', html))
    var = set(re.findall(r'(?m)^(?:let|const|var)\s+([A-Za-z_$][\w$]*)', html))
    return fn, var


def local_names(code):
    d = set()
    for m in re.finditer(r'function\s*([A-Za-z_$][\w$]*)?\s*\(([^)]*)\)', code):
        if m.group(1):
            d.add(m.group(1))
        d.update(x.strip() for x in m.group(2).split(',') if x.strip())
    d.update(re.findall(r'(?:const|let|var)\s+([A-Za-z_$][\w$]*)', code))
    d.update(re.findall(r',\s*([A-Za-z_$][\w$]*)\s*=(?!=)', code))
    d.update(re.findall(r'catch\s*\(\s*([\w$]+)\s*\)', code))
    d.update(re.findall(r'([A-Za-z_$][\w$]*)\s*=>', code))
    for m in re.finditer(r'\(([^()]*)\)\s*=>', code):
        d.update(x.strip() for x in m.group(1).split(',') if x.strip())
    return d


def test_mm_uses_only_rpmm_and_the_closed_list(tmp_path):
    page = tmp_path / 'profile.html'
    _banc.build_page(page)                                  # the Route Planner alone: what it declares
    fn, var = rp_names(page.read_text(encoding='utf-8'))
    assert 'rtmCompute' in fn and 'CF_LAYERS' in var and 'showToast' in fn         # the reading of the page works (the Route Planner still declares them: only Mission Map no longer names them)
    used, bad, rpmm = {}, [], set()
    for js in sorted((ROOT / 'mm').glob('*.js')):
        code = strip_js(js.read_text(encoding='utf-8'))
        mine = local_names(code)
        rpmm.update(re.findall(r'RPMM\.([A-Za-z_$][\w$]*)', code))
        for m in re.finditer(r'(?<![.\w$])([A-Za-z_$][\w$]*)(\s*\()?', code):
            tok, call = m.group(1), bool(m.group(2))
            before = code[:m.start()].rstrip()
            after = code[m.end():].lstrip()
            if tok in mine or tok in ('RPMM', 'window', 'document'):
                continue
            if after.startswith(':') and (before.endswith('{') or before.endswith(',')) and not after.startswith('::'):          # an object key
                continue
            if tok in CLOSED:
                used[tok] = used.get(tok, 0) + 1
            elif (call and tok in fn) or tok in var or tok in fn:
                bad.append((js.name, tok))
    assert bad == [], 'mm/*.js uses names of the Route Planner outside the closed list: %r' % bad
    assert rpmm <= RPMM_KEYS, rpmm - RPMM_KEYS
    assert used and set(used) <= CLOSED
    _banc.record('closed_list_use', {'used_from_the_closed_list': used, 'rpmm': sorted(rpmm)})


def test_mm_names_no_name_of_the_contract_outside_rpmm_and_window():
    """In the code of mm/*.js (comments and the text of strings left out), a name of the contract 2 is written only as RPMM.<name>, or as window.<name> for the three wrapped globals."""
    wrapped = {'setLang', 'persistLayers', 'drawLayers'}
    found, bad = {}, []
    for js in sorted((ROOT / 'mm').glob('*.js')):
        code = strip_js(js.read_text(encoding='utf-8'))
        for m in re.finditer(r'(?<![\w$])(%s)(?![\w$])' % '|'.join(CONTRACT_NAMES), code):
            before = code[:m.start()]
            if before.endswith('RPMM.') or (before.endswith('window.') and m.group(1) in wrapped):
                found[m.group(1)] = found.get(m.group(1), 0) + 1
            else:
                bad.append((js.name, m.group(1), code.count('\n', 0, m.start()) + 1))
    assert bad == [], bad
    assert {'dcsToLl', 'showToast', 'persistLayers'} <= set(found)                   # the reading of the code works
    assert 'dropRule' not in (ROOT / 'mm' / 'mm.js').read_text(encoding='utf-8')


def test_the_build_stops_on_a_page_that_says_contract_1(mp, tmp_path):
    """The block window.RPMM of the page says contract 1 (or no contract): the build stops with nothing written."""
    work = tmp_copy(SOURCES)
    before = sha(work / 'dist' / 'dcs_mission_map.html')
    spec = importlib.util.spec_from_file_location('mm_build_contract', work / 'build_mission_map.py')
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(work))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(work))
    page = tmp_path / 'profile.html'
    _banc.build_page(page)                                                      # the page of the clone, as the Route Planner gives it
    html = page.read_text(encoding='utf-8')
    assert html.count('contract: 2,') == 1
    mod.verify_names(html)                                                      # contract 2: accepted
    for bad, said in ((html.replace('contract: 2,', 'contract: 1,'), 'contract 1'), (html.replace('contract: 2,', ''), 'no "contract')):
        with pytest.raises(SystemExit) as e:
            mod.verify_names(bad)
        assert said in str(e.value) and 'the build stops' in str(e.value), str(e.value)
    # and the whole build, with a Mission Map that wants a later contract than the clone gives: nothing written
    text = (work / 'build_mission_map.py').read_text(encoding='utf-8')
    assert 'MIN_CONTRACT = 2\n' in text
    (work / 'build_mission_map.py').write_text(text.replace('MIN_CONTRACT = 2\n', 'MIN_CONTRACT = 3\n'), encoding='utf-8')
    r = build(work, mp)
    assert r.returncode != 0 and 'contract 2, Mission Map needs 3 or more' in r.stderr, r.stderr
    assert sha(work / 'dist' / 'dcs_mission_map.html') == before                 # nothing written


# ---------------------------------------------------------------- the files of the repository

def test_the_pinned_base_names_the_commit():
    base = json.loads((ROOT / 'mission_plan_base.json').read_text(encoding='utf-8'))
    assert set(base) == {'repo', 'tag', 'commit'} and re.fullmatch(r'[0-9a-f]{40}', base['commit'])


def test_tracked_files_are_the_expected_ones():
    if not (ROOT / '.git').exists():
        pytest.skip('not a git checkout')
    files = git('ls-files', cwd=ROOT).split('\n')
    files = [f for f in files if f]
    top = {'.gitignore', 'CHANGELOG.md', 'LICENSE', 'README.md', 'build_mission_map.py', 'mission_plan_base.json', 'version_block.py', 'dist/dcs_mission_map.html',
           '.github/FUNDING.yml', '.github/workflows/tests.yml',
           '.github/workflows/release.yml', '.github/workflows/menage-branches.yml', 'tools/release.py', 'tools/menage_branches.py',
           'assets/brand/pictogramme.svg', 'assets/brand/banniere-mission-map.png', 'assets/brand/apercu-github-mission-map.png', 'assets/brand/OFL-Oswald.txt',
           'docs/index.html', 'docs/screenshots/landing.jpg',
           'docs/screenshots/flight_night.jpg', 'docs/screenshots/flight_day.jpg'}
    extra = [f for f in files if f not in top and not f.startswith(('mm/', 'tests/', 'samples/'))]
    assert extra == [], extra
    missing = [f for f in top if f not in files and f != 'dist/dcs_mission_map.html']
    assert missing == [], missing
    assert sorted(f for f in files if f.startswith('samples/')) == sorted('samples/' + f.name for f in (ROOT / 'samples').iterdir())
    assert not [f for f in files if f.endswith('.pyc') or '__pycache__' in f]


def test_the_workflow_runs_what_it_should():
    wf = (ROOT / '.github' / 'workflows' / 'tests.yml').read_text(encoding='utf-8')
    for needed in ("'lot/**'", 'workflow_dispatch', "python-version: '3.13'", "node-version: '22'", 'mission_plan_base.json', '--check', 'pytest-xdist', 'playwright', 'pytest -n 4', '--durations=10'):
        assert needed in wf, needed
    assert '[skip ci]' not in wf
