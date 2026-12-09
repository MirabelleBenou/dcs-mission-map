"""The build of Mission Map: the pinned clone, byte-for-byte reproducibility, --check, the closed list of names, the dev mark, the files of the repository.

Every build that is not the repository's own runs in a temporary folder (a copy of the sources, or a copy of the clone): the repository is never modified."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import _banc
from _banc import DIST, ROOT, mp_clone, tmp_copy

SOURCES = ['build_mission_map.py', 'version_block.py', 'mission_plan_base.json', 'mm', 'dist']
COMMIT = 'cf92832cc82f6599f78a19be45ca50eaa9267c80'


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


CASES = [('zipFindEntry', 'build_route_planner.py', 'function zipFindEntry(', 'function zipFindEntryX('),
         ('rtmCompute', 'route_timing_block.py', 'function rtmCompute(', 'function rtmComputeX('),
         ('dcsToLl', 'projection_block.py', 'function dcsToLl(', 'function dcsToLlX('),
         ('dissRot', 'diss_block.py', 'function dissRot(', 'function dissRotX('),
         ('impZipText', 'import_block.py', 'function impZipText(', 'function impZipTextX('),
         ('CF_LAYERS', 'build_route_planner.py', 'let CF_LAYERS = [];', 'let CF_LAYERSX = [];'),
         ('THEATRES', 'build_route_planner.py', 'const THEATRES = [', 'const THEATRESX = ['),
         ('RPMM.fmtVar', 'build_route_planner.py', 'fmtDist, fmtVar,', 'fmtDist,')]


@pytest.mark.parametrize('name,file,old,new', CASES, ids=[c[0] for c in CASES])
def test_a_name_removed_from_the_clone_fails_the_build(mp, clone_copy, name, file, old, new):
    target = clone_copy / file
    text = target.read_text(encoding='utf-8')
    assert old in text, (file, old)
    target.write_text(text.replace(old, new, 1), encoding='utf-8')
    try:
        work = tmp_copy(SOURCES)
        before = sha(work / 'dist' / 'dcs_mission_map.html')
        r = build(work, clone_copy)
        assert r.returncode != 0 and name in r.stderr and 'no longer has what Mission Map reads' in r.stderr, r.stderr
        assert sha(work / 'dist' / 'dcs_mission_map.html') == before            # nothing written
    finally:
        git('checkout', '-q', '--', '.', cwd=clone_copy)


# ---------------------------------------------------------------- the dev mark

@pytest.mark.parametrize('dev', [1, 0], ids=['DEV_BUILD=1', 'DEV_BUILD=0'])
def test_dev_mark_only_with_a_dev_build(mp, dev):
    work = tmp_copy(SOURCES)
    shutil.rmtree(work / 'dist')
    vb = work / 'version_block.py'
    vb.write_text(re.sub(r'(?m)^DEV_BUILD = \d+', 'DEV_BUILD = %d' % dev, vb.read_text(encoding='utf-8')), encoding='utf-8')
    r = build(work, mp)
    assert r.returncode == 0, r.stderr
    page = (work / 'dist' / 'dcs_mission_map.html').read_bytes()
    if dev:
        assert b'data-dev-build' in page and b'MM-V0.0.0+1' in page and b'dev: 1' in page
    else:
        assert b'data-dev-build' not in page and b'MM-V0.0.0+' not in page and b'"MM-V0.0.0", dev: 0' in page


@pytest.mark.parametrize('dev', [1, 0], ids=['DEV_BUILD=1', 'DEV_BUILD=0'])
def test_dev_mark_in_the_running_page(browser, mp, dev):
    """The version element carries the mark (the attribute is put by the build's own script) only in a dev build."""
    work = tmp_copy(SOURCES)
    shutil.rmtree(work / 'dist')
    vb = work / 'version_block.py'
    vb.write_text(re.sub(r'(?m)^DEV_BUILD = \d+', 'DEV_BUILD = %d' % dev, vb.read_text(encoding='utf-8')), encoding='utf-8')
    assert build(work, mp).returncode == 0
    pg = _banc.new_page(browser, 1280, 800, False, url=(work / 'dist' / 'dcs_mission_map.html').as_uri())
    got = pg.evaluate("[document.getElementById('mm-version').textContent, document.getElementById('mm-version').hasAttribute('data-dev-build'), document.querySelectorAll('[data-dev-build]').length, MM_BUILD.dev]")
    pg.context.close()
    assert got == (['MM-V0.0.0+1', True, 1, 1] if dev else ['MM-V0.0.0', False, 0, 0])


# ---------------------------------------------------------------- what mm/*.js calls of the Route Planner

CLOSED = {'dcsToLl', 'rtmCompute', 'dissTheatreOk', 'dissRot', 'impZipText', 'zipFindEntry', 'cfRead', 'cfLayer', 'cfMerge', 'CF_LAYERS', 'persistLayers', 'layersChanged',
          'drawLayers', 'showToast', 'THEATRES', 'CURRENT_LANG', 'setLang', 'map', 'L'}
RPMM_KEYS = {'contract', 'version', 'setTheatre', 'toMGRS', 'toDMS', 'legInfo', 'declAt', 'navYear', 'rpDissD0', 'dissCells', 'dissKind', 'fmtDist', 'fmtVar', 'map', 'state', 'ready'}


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
    assert 'rtmCompute' in fn and 'CF_LAYERS' in var and 'showToast' in fn         # the reading of the page works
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


# ---------------------------------------------------------------- the files of the repository

PIECES = {
    'CHANGELOG.md': 'd8d95c604148571cae6ea4d829baf4c16bd23c0d5308272846695a8b86303024',
    'mission_plan_base.json': '1cf021c1a641eef72d42387d376770727598c9dd284aa2ee86a776a9533cc4e4',
    'LICENSE': 'dfd60e245fdbd72935af1423c8fe6eec6ee80712cd62853029b4cb0e939510a6',
    'samples/layer_zones.cf': 'b6d1e20a165ae788cf404b44d76d37fa978defcaa65bf1fd669839abb4193ee8',
    'samples/package_berkut_v1.json': '9295696405c26b5b5c70adadeb7346c2f8bc48e7b5a0848df9223c11b098148e',
    'samples/package_caesar.json': '4001cccdc667da5391eb887c625623884ec830453770305a5e07b2ec69c1470d',
    'samples/package_grom_caucasus.json': '876082cf205e8c8842c3abd859b7de5d9738c3bf574fec30aeb97232c2fcccbd',
    'samples/package_sokol_grach.json': 'cc9cd0fa09601406fdaea03bc9ac3c08dbb22429d8c4d77ff76e40ee9f32da58',
}


def test_the_pieces_are_the_given_bytes():
    for rel, want in PIECES.items():
        assert sha(ROOT / rel) == want, rel


def test_the_pinned_base_names_the_commit():
    import json
    assert json.loads((ROOT / 'mission_plan_base.json').read_text(encoding='utf-8')) == {
        'repo': 'https://github.com/MirabelleBenou/dcs-mission-plan', 'tag': 'MP-V2.2.0', 'commit': COMMIT}


def test_the_license_is_that_of_mission_plan(mp):
    assert sha(ROOT / 'LICENSE') == sha(Path(mp) / 'LICENSE')


def test_tracked_files_are_the_expected_ones():
    if not (ROOT / '.git').exists():
        pytest.skip('not a git checkout')
    files = git('ls-files', cwd=ROOT).split('\n')
    files = [f for f in files if f]
    top = {'.gitignore', 'CHANGELOG.md', 'LICENSE', 'README.md', 'build_mission_map.py', 'mission_plan_base.json', 'version_block.py', 'dist/dcs_mission_map.html',
           '.github/workflows/tests.yml'}
    extra = [f for f in files if f not in top and not f.startswith(('mm/', 'tests/', 'samples/'))]
    assert extra == [], extra
    missing = [f for f in top if f not in files and f != 'dist/dcs_mission_map.html']
    assert missing == [], missing
    assert sorted(f for f in files if f.startswith('samples/')) == sorted(k for k in PIECES if k.startswith('samples/'))
    assert not [f for f in files if f.endswith('.pyc') or '__pycache__' in f]


def test_the_workflow_runs_what_the_cadrage_says():
    wf = (ROOT / '.github' / 'workflows' / 'tests.yml').read_text(encoding='utf-8')
    for needed in ("'lot/**'", 'workflow_dispatch', "python-version: '3.13'", "node-version: '22'", 'mission_plan_base.json', '--check', 'pytest-xdist', 'playwright', 'pytest -n 4', '--durations=10'):
        assert needed in wf, needed
    assert '[skip ci]' not in wf


# ---------------------------------------------------------------- nothing of the wing in the public repository

FAMILY = 'Part of the Squadron Ready' + ' Room family'
WORDS = ['4' + 'th', 've' + 'aw', 'kh' + 'r', 'esca' + 'dre', 'squadron ready' + ' room', '-lo' + 'ts', 'beno' + 'it']


def test_no_reference_to_the_wing_in_what_this_repository_adds():
    """git grep -i on the files written for this repository. Left out: the LICENSE (the bytes of the license of Mission Plan, with its attribution line) and dist/ (the Route Planner's own text)."""
    if not (ROOT / '.git').exists():
        pytest.skip('not a git checkout')
    args = ['grep', '-i', '-n'] + [x for w in WORDS for x in ('-e', w)] + ['--', '.', ':!dist', ':!LICENSE']
    r = subprocess.run(['git', *args], capture_output=True, text=True, cwd=str(ROOT))
    lines = [ln for ln in r.stdout.split('\n') if ln]
    family = [ln for ln in lines if ln.startswith('README.md:') and FAMILY in ln]
    assert len(family) <= 1
    assert [ln for ln in lines if ln not in family] == [], lines
