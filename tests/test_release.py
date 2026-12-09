"""Tests de tools/release.py : git reel (depot temporaire + origin nu), API simulee, aucun acces au reseau."""
import base64
import hashlib
import json
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import release  # noqa: E402

REPO = 'owner/suite'
TOKEN = 'ghs_TOPSECRETTOKEN0123456789'
TITRE = 'MM-V2.0.0 — 20 November 2026'
PARA = 'Each release is a GitHub release tagged `MM-V<major>.<minor>.<patch>`:\n- **major**: a redesign;\n- **minor**: a new tool;\n- **patch**: fixes.\n\nBetween two releases, the hosted version shows its build number.'
ENTETE = '# Changelog\n\nIntro.\n\n### Version numbers\n\n' + PARA + '\n\n'
NOTES = 'Release text\n\n## Version numbers\n\n' + PARA + '\n'
CHANGELOG = ENTETE + '## [Unreleased]\n\n### Added\n- z\n\n## MM-V2.0.0 — 2026-11-20\n\n### Added\n- y\n\n## [1.4.0] — 2026-11-08\n'
HTML = b'<!DOCTYPE html><html>not really a page but bytes</html>'


@pytest.fixture(autouse=True)
def pas_de_reseau(monkeypatch):
    def interdit(*a, **k):
        raise AssertionError('network access in a test')
    monkeypatch.setattr(urllib.request, 'urlopen', interdit)
    monkeypatch.setattr(socket.socket, 'connect', interdit)


def git(cwd, *args):
    p = subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', *args], cwd=str(cwd),
                       capture_output=True, text=True, encoding='utf-8')
    assert p.returncode == 0, p.stderr
    return p.stdout.strip()


class FakeApi:
    def __init__(self, repo=REPO):
        self.repo = repo
        self.calls = []                 # ('METHODE', chemin)
        self.releases = {}              # id -> dict
        self.tags = {}                  # tag -> sha
        self.assets = {}                # id -> [{'name', 'size'}]
        self.fail = {}                  # (methode, sous-chaine du chemin) -> (statut, objet)
        self.next_id = 100
        self.bodies = []

    @property
    def writes(self):
        return [c for c in self.calls if c[0] != 'GET']

    def request(self, methode, chemin, corps=None, fichier=None):
        self.calls.append((methode, chemin))
        for (m, sub), rep in self.fail.items():
            if m == methode and sub in chemin:
                return rep
        base = f'/repos/{self.repo}'
        if methode == 'GET' and chemin.startswith(f'{base}/git/ref/tags/'):
            t = chemin.rsplit('/', 1)[1]
            return (200, {'object': {'type': 'commit', 'sha': self.tags[t]}}) if t in self.tags else (404, {'message': 'Not Found'})
        if methode == 'GET' and chemin.startswith(f'{base}/releases?'):
            return 200, [dict(r) for r in self.releases.values()]
        if methode == 'POST' and chemin == f'{base}/releases':
            self.bodies.append(corps)
            self.next_id += 1
            self.releases[self.next_id] = dict(corps, id=self.next_id, upload_url=f'https://uploads.github.com{base}/releases/{self.next_id}/assets{{?name,label}}')
            self.assets[self.next_id] = []
            return 201, self.releases[self.next_id]
        if methode == 'POST' and chemin.startswith('https://uploads.github.com/'):
            rid = int(chemin.split('/releases/')[1].split('/')[0])
            nom = chemin.split('name=')[1]
            self.assets[rid].append({'name': nom, 'size': Path(fichier).stat().st_size})
            return 201, {'name': nom}
        if methode == 'GET' and '/assets' in chemin:
            rid = int(chemin.split('/releases/')[1].split('/')[0])
            return 200, self.assets[rid]
        if methode == 'PATCH':
            rid = int(chemin.rsplit('/', 1)[1])
            r = self.releases[rid]
            r.update(corps)
            self.tags[r['tag_name']] = r['target_commitish']
            return 200, r
        if methode == 'GET' and chemin.startswith(f'{base}/releases/tags/'):
            t = chemin.rsplit('/', 1)[1]
            for r in self.releases.values():
                if r['tag_name'] == t and not r['draft']:
                    return 200, r
            return 404, {'message': 'Not Found'}
        if methode == 'DELETE':
            del self.releases[int(chemin.rsplit('/', 1)[1])]
            return 204, None
        raise AssertionError(f'unexpected call {methode} {chemin}')


def monte(tmp_path, *, branche='release/MM-V2.0.0', tag='MM-V2.0.0', changelog=CHANGELOG, notes=NOTES,
          assets=None, manifeste=True, manifest_edit=None, main_avance=False, hors_release=False, extra_asset=None,
          essai=False):
    """Depot origin nu, un commit C sur main, la branche release, puis un clone `action` sur la tete de la branche."""
    origin = tmp_path / 'origin.git'
    subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(origin)], check=True)
    w = tmp_path / 'work'
    subprocess.run(['git', 'clone', '-q', str(origin), str(w)], check=True, capture_output=True)
    git(w, 'checkout', '-q', '-b', 'main')
    (w / 'CHANGELOG.md').write_text(changelog, encoding='utf-8')
    git(w, 'add', 'CHANGELOG.md')
    git(w, 'commit', '-q', '-m', 'C')
    c = git(w, 'rev-parse', 'HEAD')
    git(w, 'push', '-q', 'origin', 'main')
    git(w, 'checkout', '-q', '-b', branche)
    rel = w / '.release'
    (rel / 'assets').mkdir(parents=True)
    (rel / 'notes.md').write_text(notes, encoding='utf-8')
    if assets is None:
        assets = {'dcs_hq.html': HTML, 'dcs_route_planner.html': HTML + b'2'}
    liste = []
    for nom, data in assets.items():
        (rel / 'assets' / nom).write_bytes(data)
        liste.append({'name': nom, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    if extra_asset:
        (rel / 'assets' / extra_asset).write_bytes(b'x')
    man = {'tag': tag, 'title': TITRE, 'commit': c, 'assets': liste}
    if manifest_edit:
        manifest_edit(man)
    if manifeste:
        (rel / 'manifest.json').write_text(json.dumps(man), encoding='utf-8')
    if hors_release:
        (w / 'README.md').write_text('sneaky', encoding='utf-8')
        git(w, 'add', 'README.md')
    git(w, 'add', '-A')
    git(w, 'commit', '-q', '-m', 'release files')
    git(w, 'push', '-q', 'origin', branche)
    if main_avance:
        git(w, 'checkout', '-q', 'main')
        (w / 'CHANGELOG.md').write_text(changelog + '\nmore\n', encoding='utf-8')
        git(w, 'commit', '-q', '-am', 'later')
        git(w, 'push', '-q', 'origin', 'main')
    act = tmp_path / 'action'
    subprocess.run(['git', 'clone', '-q', str(origin), str(act)], check=True, capture_output=True)
    git(act, 'checkout', '-q', '--detach', f'origin/{branche}')
    api = FakeApi()
    deps = release.Deps(release.Git(act), api, REPO, TOKEN, now=lambda: 1795000000)
    return deps, api, origin, c, branche


def sur_origin(origin, branche, chemin):
    p = subprocess.run(['git', 'show', f'{branche}:{chemin}'], cwd=str(origin), capture_output=True, text=True, encoding='utf-8')
    return p.stdout if p.returncode == 0 else None


def branches(origin):
    return subprocess.run(['git', 'branch', '--format=%(refname:short)'], cwd=str(origin), capture_output=True, text=True).stdout.split()


# ------------------------------------------------------------------ publication

def test_publication_reussie(tmp_path):
    deps, api, origin, c, br = monte(tmp_path)
    assert release.run(deps, br) == 0
    base = f'/repos/{REPO}'
    up = f'https://uploads.github.com{base}/releases/101/assets?name='
    assert api.calls == [
        ('GET', f'{base}/git/ref/tags/MM-V2.0.0'),
        ('GET', f'{base}/releases?per_page=100&page=1'),
        ('POST', f'{base}/releases'),
        ('POST', up + 'dcs_hq.html'),
        ('POST', up + 'dcs_route_planner.html'),
        ('GET', f'{base}/releases/101/assets?per_page=100'),
        ('PATCH', f'{base}/releases/101'),
        ('GET', f'{base}/releases/tags/MM-V2.0.0'),
        ('GET', f'{base}/git/ref/tags/MM-V2.0.0'),
    ]
    b = api.bodies[0]
    assert b == {'tag_name': 'MM-V2.0.0', 'target_commitish': c, 'name': TITRE, 'body': NOTES,
                 'draft': True, 'prerelease': False}
    r = api.releases[101]
    assert r['draft'] is False and api.tags['MM-V2.0.0'] == c
    assert br not in branches(origin)


def test_pas_de_manifeste_aucun_appel(tmp_path, capsys):
    deps, api, origin, c, br = monte(tmp_path, manifeste=False)
    assert release.run(deps, br) == 0
    assert api.calls == []
    assert 'Waiting for the manifest' in capsys.readouterr().out
    assert br in branches(origin)
    assert sur_origin(origin, br, '.release/FAILED.md') is None


def _m_tag_branche(m):
    m['tag'] = 'MM-V1.8.0'


def _m_cle_en_trop(m):
    m['extra'] = 1


# (cas, options de monte, controle attendu, API avec une release existante ?)
DEFAUTS = [
    ('1-tag-different-de-la-branche', {'manifest_edit': _m_tag_branche}, '1'),
    ('1-cle-inconnue', {'manifest_edit': _m_cle_en_trop}, '1'),
    ('1-nom-de-branche', {'branche': 'release/autre'}, '1'),
    ('2-fichier-hors-release', {'hors_release': True}, '2'),
    ('2-commit-pas-tete-de-main', {'main_avance': True}, '2'),
    ('3-seulement-unreleased', {'changelog': '# Changelog\n\n## [Unreleased]\n'}, '3'),
    ('3-titre-d-une-autre-version', {'changelog': '# Changelog\n\n## [1.4.0] — 2026-11-08\n'}, '3'),
    ('5-fichier-en-trop', {'extra_asset': 'dcs_extra.html'}, '5'),
    ('5-nom-invalide', {'assets': {'mauvais nom.html': HTML}}, '5'),
    ('6-notes-vides', {'notes': '  \n'}, '6'),
]


@pytest.mark.parametrize('cas,opts,controle', DEFAUTS, ids=[d[0] for d in DEFAUTS])
def test_controle_en_defaut(tmp_path, cas, opts, controle):
    deps, api, origin, c, br = monte(tmp_path, **opts)
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert f is not None and f'Control or step: {controle}' in f
    assert br in branches(origin)


def test_controle_4_tag_existant(tmp_path):
    deps, api, origin, c, br = monte(tmp_path)
    api.tags['MM-V2.0.0'] = 'a' * 40
    assert release.run(deps, br) == 1
    assert api.writes == []
    assert 'Control or step: 4' in sur_origin(origin, br, '.release/FAILED.md')


def test_controle_4_brouillon_existant(tmp_path):
    deps, api, origin, c, br = monte(tmp_path)
    api.releases[7] = {'id': 7, 'tag_name': 'MM-V2.0.0', 'draft': True}
    assert release.run(deps, br) == 1
    assert api.writes == []
    assert 'Control or step: 4' in sur_origin(origin, br, '.release/FAILED.md')


def test_controle_5_sha_different(tmp_path):
    def edit(m):
        m['assets'][0]['sha256'] = '0' * 64
    deps, api, origin, c, br = monte(tmp_path, manifest_edit=edit)
    assert release.run(deps, br) == 1
    assert api.writes == []
    assert 'SHA-256' in sur_origin(origin, br, '.release/FAILED.md')


def test_controle_5_taille_differente(tmp_path):
    def edit(m):
        m['assets'][0]['size'] += 1
    deps, api, origin, c, br = monte(tmp_path, manifest_edit=edit)
    assert release.run(deps, br) == 1
    assert 'size' in sur_origin(origin, br, '.release/FAILED.md')


def test_controle_5_aucune_entree(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, assets={})
    assert release.run(deps, br) == 1
    assert 'no asset' in sur_origin(origin, br, '.release/FAILED.md')


def test_televersement_en_echec_supprime_le_brouillon(tmp_path):
    deps, api, origin, c, br = monte(tmp_path)
    api.fail[('POST', 'uploads.github.com')] = (500, {'message': 'boom'})
    assert release.run(deps, br) == 1
    assert [m for m, _ in api.writes] == ['POST', 'POST', 'DELETE']
    assert api.releases == {}
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'step 2' in f and 'draft release was deleted' in f
    assert br in branches(origin)


# ------------------------------------------------------------------ essai

def test_essai_reussi(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/essai-un', main_avance=True)
    assert release.run(deps, br) == 0
    assert api.writes == []
    check = sur_origin(origin, br, '.release/CHECK.md')
    lignes = check.strip().splitlines()
    assert len(lignes) == 7 and all(' OK ' in l for l in lignes)
    assert 'head of main: no' in lignes[1]
    assert br in branches(origin)
    assert sur_origin(origin, br, '.release/FAILED.md') is None


def test_essai_c_tete_de_main(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/essai-un')
    assert release.run(deps, br) == 0
    assert 'head of main: yes' in sur_origin(origin, br, '.release/CHECK.md')


def test_essai_en_defaut(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/essai-un', notes='')
    assert release.run(deps, br) == 1
    assert api.writes == []
    lignes = sur_origin(origin, br, '.release/CHECK.md').strip().splitlines()
    assert lignes[-1].startswith('6. FAILED') and all(' OK ' in l for l in lignes[:-1])
    assert sur_origin(origin, br, '.release/FAILED.md') is None


# ------------------------------------------------------------------ le jeton

def _b64():
    return base64.b64encode(f'x-access-token:{TOKEN}'.encode()).decode()


@pytest.mark.parametrize('essai', [False, True])
def test_jeton_jamais_ecrit(tmp_path, capsys, essai):
    opts = {'branche': 'release/essai-un'} if essai else {}
    deps, api, origin, c, br = monte(tmp_path, **opts)
    # l'API renvoie des erreurs qui citent le jeton (et sa forme base64) : au controle 4, puis a la creation du brouillon
    api.fail[('GET', 'git/ref/tags')] = (401, {'message': f'Bad credentials {TOKEN} {_b64()}'})
    assert release.run(deps, br) == 1
    sortie = capsys.readouterr().out
    nom = 'CHECK.md' if essai else 'FAILED.md'
    texte = sur_origin(origin, br, f'.release/{nom}')
    assert 'Bad credentials' in texte
    for t in (sortie, texte):
        assert TOKEN not in t and _b64() not in t


def test_jeton_dans_une_exception_et_au_televersement(tmp_path, capsys):
    deps, api, origin, c, br = monte(tmp_path)
    api.fail[('POST', 'uploads.github.com')] = (403, {'message': f'denied for {TOKEN}'})
    assert release.run(deps, br) == 1
    api.fail.clear()

    class Boum(FakeApi):
        def request(self, *a, **k):
            raise OSError(f'connection with {TOKEN} lost')
    deps2, api2, origin2, c2, br2 = monte(tmp_path / 'b')
    deps2.api = Boum()
    assert release.run(deps2, br2) == 1
    sortie = capsys.readouterr().out
    for o, b in ((origin, br), (origin2, br2)):
        assert TOKEN not in sur_origin(o, b, '.release/FAILED.md')
    assert TOKEN not in sortie and 'connection with' in sortie


def test_succes_sans_jeton_dans_la_sortie(tmp_path, capsys):
    deps, api, origin, c, br = monte(tmp_path)
    assert release.run(deps, br) == 0
    assert TOKEN not in capsys.readouterr().out


# ------------------------------------------------------------------ le workflow

def test_workflow():
    yaml = pytest.importorskip('yaml')
    w = yaml.safe_load((ROOT / '.github' / 'workflows' / 'release.yml').read_text(encoding='utf-8'))
    assert w['permissions'] == {'contents': 'write'}
    assert w[True]['push']['branches'] == ['release/**']          # `on` est lu comme True par YAML 1.1
    assert 'group' in w['concurrency']
    usages = [s['uses'] for j in w['jobs'].values() for s in j['steps'] if 'uses' in s]
    assert usages == ['actions/checkout@v4']
    assert all(j['runs-on'] == 'ubuntu-latest' and 'permissions' not in j for j in w['jobs'].values())
    assert any('tools/release.py' in s.get('run', '') for j in w['jobs'].values() for s in j['steps'])


# ------------------------------------------------------------------ fichiers en morceaux

GROS = b'<!DOCTYPE html>' + bytes(range(256)) * 40 + b'tail'
NOM_GROS = 'dcs_mission_map.html'


def _en_morceaux(data, n=3):
    t = -(-len(data) // n)
    return [data[i:i + t] for i in range(0, len(data), t)]


def monte_morceaux(tmp_path, monkeypatch, parts=None, entier=None, sha=None, extra=None, **kw):
    """Depot avec le fichier NOM_GROS en morceaux ; le manifeste decrit le fichier entier."""
    rt = tmp_path / 'runner_temp'
    rt.mkdir()
    monkeypatch.setenv('RUNNER_TEMP', str(rt))
    deps, api, origin, c, br = monte(tmp_path / 'r', assets={'dcs_hq.html': HTML}, **kw)
    # on ajoute les morceaux au depot de l'action, puis on met a jour le manifeste (sur la branche, localement)
    rel = deps.root / '.release'
    man = json.loads((rel / 'manifest.json').read_text(encoding='utf-8'))
    man['assets'].append({'name': NOM_GROS, 'size': len(GROS), 'sha256': sha or hashlib.sha256(GROS).hexdigest()})
    (rel / 'manifest.json').write_text(json.dumps(man), encoding='utf-8')
    morceaux = _en_morceaux(GROS) if parts is None else parts
    for i, d in enumerate(morceaux, 1):
        (rel / 'assets' / f'{NOM_GROS}.part{i:03d}').write_bytes(d)
    if entier:
        (rel / 'assets' / NOM_GROS).write_bytes(GROS)
    for nom in (extra or []):
        (rel / 'assets' / nom).write_bytes(b'x')
    return deps, api, origin, br, rt


class FakeApiCapture(FakeApi):
    def __init__(self):
        super().__init__()
        self.recus = {}

    def request(self, methode, chemin, corps=None, fichier=None):
        if methode == 'POST' and chemin.startswith('https://uploads.github.com/'):
            self.recus[chemin.split('name=')[1]] = Path(fichier).read_bytes()
        return super().request(methode, chemin, corps=corps, fichier=fichier)


def test_publication_en_trois_morceaux(tmp_path, monkeypatch):
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch)
    deps.api = FakeApiCapture()
    api = deps.api
    assert len(_en_morceaux(GROS)) == 3
    assert release.run(deps, br) == 0
    assert api.recus[NOM_GROS] == GROS and api.recus['dcs_hq.html'] == HTML
    assert not any(NOM_GROS + '.part' in n for n in api.recus)
    assert api.assets[101] and sorted(a['name'] for a in api.assets[101]) == sorted([NOM_GROS, 'dcs_hq.html'])
    assert api.releases[101]['draft'] is False
    assert list(rt.iterdir()) == []


def _echec(tmp_path, monkeypatch, attendu, **kw):
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch, **kw)
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = deps.root / '.release' / 'FAILED.md'
    texte = f.read_text(encoding='utf-8')
    assert 'Control or step: 5' in texte and attendu in texte
    assert list(rt.iterdir()) == []
    return texte


def test_morceaux_avec_un_trou(tmp_path, monkeypatch):
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch)
    (deps.root / '.release' / 'assets' / f'{NOM_GROS}.part002').rename(deps.root / '.release' / 'assets' / f'{NOM_GROS}.part004')
    assert release.run(deps, br) == 1
    t = (deps.root / '.release' / 'FAILED.md').read_text(encoding='utf-8')
    assert NOM_GROS in t and 'continuous' in t and api.writes == []
    assert list(rt.iterdir()) == []


def test_morceaux_part001_part003(tmp_path, monkeypatch):
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch, parts=[GROS[:100], GROS[100:]])
    a = deps.root / '.release' / 'assets'
    (a / f'{NOM_GROS}.part002').rename(a / f'{NOM_GROS}.part003')
    assert release.run(deps, br) == 1
    assert f'{NOM_GROS}.part003' in (deps.root / '.release' / 'FAILED.md').read_text(encoding='utf-8')
    assert api.writes == []


def test_morceaux_et_entier_ensemble(tmp_path, monkeypatch):
    _echec(tmp_path, monkeypatch, f'asset {NOM_GROS} is present both whole and in parts', entier=True)


def test_morceau_de_trop_sans_nom(tmp_path, monkeypatch):
    _echec(tmp_path, monkeypatch, 'dcs_autre.html.part001', extra=['dcs_autre.html.part001'])


def test_sha_faux_apres_jonction(tmp_path, monkeypatch):
    _echec(tmp_path, monkeypatch, f'asset {NOM_GROS}: SHA-256 differs', sha='0' * 64)


def test_taille_fausse_apres_jonction(tmp_path, monkeypatch):
    _echec(tmp_path, monkeypatch, f'asset {NOM_GROS}: size', parts=_en_morceaux(GROS[:-1]))


def test_essai_avec_morceaux(tmp_path, monkeypatch):
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch, branche='release/essai-un')
    br = 'release/essai-un'
    assert release.run(deps, br) == 0
    assert api.writes == []
    lignes = (deps.root / '.release' / 'CHECK.md').read_text(encoding='utf-8').strip().splitlines()
    assert len(lignes) == 7 and all(' OK ' in l for l in lignes)
    assert '5. OK' in lignes[4] and 'joined from parts' in lignes[4]
    assert list(rt.iterdir()) == []


def test_jonction_sans_runner_temp(tmp_path, monkeypatch):
    monkeypatch.delenv('RUNNER_TEMP', raising=False)
    monkeypatch.setattr(release.tempfile, 'tempdir', str(tmp_path))
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch)
    monkeypatch.delenv('RUNNER_TEMP', raising=False)
    cree = []
    orig = release.Deps.dossier_temp
    monkeypatch.setattr(release.Deps, 'dossier_temp', lambda self: cree.append(orig(self)) or cree[-1])
    assert release.run(deps, br) == 0
    assert cree and not cree[0].exists() and not str(cree[0]).startswith(str(deps.root))


def test_joints_supprimes_apres_echec_au_televersement(tmp_path, monkeypatch):
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch)
    api.fail[('POST', 'uploads.github.com')] = (500, {'message': 'boom'})
    assert release.run(deps, br) == 1
    assert [m for m, _ in api.writes] == ['POST', 'POST', 'DELETE']
    assert list(rt.iterdir()) == [] and deps.joints == {}


# ------------------------------------------------------------------ adaptations Mission Map (A1 a A3)

def _cl(titre):
    return f'{ENTETE}## [Unreleased]\n\n{titre}\n\n### Added\n- x\n'


# A1 : le tag et la branche

def test_a1_branche_mt_v_publie(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/MM-V2.0.0', tag='MM-V2.0.0')
    assert release.run(deps, br) == 0
    assert api.releases[101]['tag_name'] == 'MM-V2.0.0'


@pytest.mark.parametrize('branche,tag', [('release/V2.0.0', 'V2.0.0'), ('release/MP-V2.0.0', 'MP-V2.0.0'),
                                         ('release/V2.0.0', 'MM-V2.0.0'), ('release/MP-V2.0.0', 'MM-V2.0.0'),
                                         ('release/v2.0.1', 'v2.0.1'), ('release/v2.0.1', 'MM-V2.0.1'),
                                         ('release/MM-v2.0.1', 'MM-V2.0.1'),
                                         ('release/MT-V1.0.0', 'MT-V1.0.0'), ('release/mm-V1.0.0', 'MM-V1.0.0'),
                                         ('release/MM-1.0.0', 'MM-V1.0.0'), ('release/MM-1.0.0', 'MM-1.0.0')])
def test_a1_autres_formes_refusees(tmp_path, branche, tag):
    deps, api, origin, c, br = monte(tmp_path, branche=branche, tag=tag)
    assert release.run(deps, br) == 1
    assert api.calls == [] and api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 1' in f and 'release/MM-V<x.y.z>' in f


@pytest.mark.parametrize('tag', ['MP-V2.0.0', 'MT-V1.0.0'])
def test_a1_manifeste_autre_tag_sur_branche_essai(tmp_path, tag):
    deps, api, origin, c, br = monte(tmp_path, branche='release/essai-x', tag=tag)
    assert release.run(deps, br) == 1
    assert api.calls == []
    t = sur_origin(origin, br, '.release/CHECK.md')
    assert t.strip().splitlines()[-1].startswith('1. FAILED') and 'must look like MM-V<x.y.z>' in t


# A2 : le CHANGELOG du commit C

def test_a2_titre_date_passe(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, changelog=_cl('## MM-V2.0.0 — 2026-11-20'))
    assert release.run(deps, br) == 0


def test_a2_message_de_reussite(tmp_path, capsys):
    deps, api, origin, c, br = monte(tmp_path, branche='release/essai-un')
    assert release.run(deps, br) == 0
    assert '3. OK - CHANGELOG line "## MM-V2.0.0 — 2026-11-20" found for MM-V2.0.0' in sur_origin(origin, br, '.release/CHECK.md')


@pytest.mark.parametrize('ligne', [
    '', '## [1.4.0] — 2026-11-08', '## MM-V2.0.0', '## MM-V2.0.0 - 2026-11-20', '### MM-V2.0.0 — 2026-11-20',
    '## MM-V2.0.0 — 2026-11-20 extra', '## MM-V2x0x0 — 2026-11-20', ' ## MM-V2.0.0 — 2026-11-20', '## MM-V2.0.0 — 2026-11-2',
    '## [2.0.0] — 2026-11-20', '## v2.0.0 — 2026-11-20', '## MM-v2.0.0 — 2026-11-20'])
def test_a2_refus(tmp_path, ligne):
    deps, api, origin, c, br = monte(tmp_path, changelog=_cl(ligne))
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 3' in f
    assert 'CHANGELOG.md at the commit has no line "## MM-V2.0.0 — YYYY-MM-DD"' in f


def test_a2_points_echappes(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, tag='MM-V2.0.0', changelog=_cl('## MM-V2x0x0 — 2026-11-20'))
    assert release.run(deps, br) == 1


def test_a2_changelog_absent(tmp_path):
    deps, api, origin, c, br = monte(tmp_path)
    git(deps.root, 'checkout', '-q', '--detach', f'{c}')
    c2 = c  # le commit C porte CHANGELOG.md : on teste avec un manifeste dont C n'a pas le fichier
    m = {'tag': 'MM-V2.0.0', 'commit': c2}
    git(deps.root, 'rm', '-q', 'CHANGELOG.md')
    git(deps.root, 'commit', '-q', '-m', 'sans changelog')
    m['commit'] = git(deps.root, 'rev-parse', 'HEAD')
    with pytest.raises(release.Echec) as e:
        release._controle_changelog(deps, m)
    assert e.value.quoi == '3' and 'not found' in e.value.message


# Sur les vrais fichiers de la base 71a05f0 : copies gelees dans ce test (la CI clone a la profondeur 1, pas de git show).
# CHANGELOG_BASE est le CHANGELOG.md de la base, en entier ; SCRIPT_DEV_BASE est le morceau de dist/dcs_mission_map.html
# de la base (DEV_BUILD = 3) qui porte la marque ; le test suivant lit le vrai fichier par git show quand le commit est la.
CHANGELOG_BASE = '# Changelog\n\nAll notable changes to **DCS Mission Map**, newest first. Format loosely follows [Keep a Changelog](https://keepachangelog.com).\n\n### Version numbers\n\nEach release is a GitHub release tagged `MM-V<major>.<minor>.<patch>`:\n- **major**: a redesign, or a file format that breaks;\n- **minor**: a new screen or function, or a change visible everywhere;\n- **patch**: fixes.\n\nBetween two releases, the hosted version shows its build number at the bottom of the panel — `MM-V1.0.0+3` is the third update since 1.0.0. A released file shows none.\n\n## Unreleased\n\n**The mission map, read-only**\n- Open one or more flight packages from the Flight Configurator (`dcs-flight-package-v2`, and v1) and see every flight on the map, one colour per flight; routes cannot be edited.\n- Packages from different theatres can stay open together: the map shows one theatre at a time, chosen as in the Route Planner; opening a package moves the map to its theatre, and the panel names the other theatres that have packages.\n- Mark your own flight with ★, one per theatre: it is drawn solid and thicker, the others dashed; hide or show any flight.\n- Each point shows its time since departure (T+), computed from the speeds in the package.\n- What you open stays on this device: reloading the page brings it back.\n\n**Layers**\n- Open CombatFlite layers (`.cf`) and show or hide them; the drawing tools of the Route Planner stay available.\n\n**Flight mode**\n- ✈ Flight: night red theme, or a day mode in the colours of the chosen theme; the map takes the whole screen, and the browser goes full screen where it allows it; your current leg highlighted and the next point circled; the strip at the bottom shows the passed, next and following points; ◀ ▶ move the next point by hand. It opens even before you choose your flight (★): the strip then only says that no flight is chosen.\n- In flight mode, the full-map button shows whether the page is in full screen; touch it to leave full screen and stay in flight mode.\n- The point card: MGRS, latitude and longitude, heading and distance of the leg, DISS-15 from the first point (Mi-24P, Mi-8), altitude, T+ and magnetic variation; on a phone the map recentres on the point above the card; ⚙ chooses the lines it shows, kept on this device; a point on an airfield offers the airfield\'s charts, as the Route Planner shows them.\n- The screen stays on while flight mode is open, where the browser allows it.\n\n**Built on the Route Planner**\n- Mission Map is built from the Route Planner of DCS Mission Plan `MP-V2.2.0` (its "Mission Map" profile): same map backgrounds, themes, display options, ruler and drawing tools.\n- The full-map button of the Route Planner also puts the browser in full screen, where it allows it.\n'
BLOC_BASE = CHANGELOG_BASE.split('### Version numbers\n', 1)[1].split('\n## Unreleased', 1)[0].strip()
SCRIPT_DEV_BASE = 'window.MM_BUILD = Object.freeze({ version: "MM-V0.0.0+3", dev: 3 });\nwindow.MM_BUILD_MARK = function (el) { el.setAttribute("data-dev-build", ""); };\n'
BASE = '71a05f07e2728f668568410127017c64190ac065'


def test_base_changelog_refuse_au_controle_3(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/MM-V1.0.0', tag='MM-V1.0.0', changelog=CHANGELOG_BASE)
    assert release.run(deps, br) == 1                      # seule la section `## Unreleased` existe
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 3' in f and 'has no line "## MM-V1.0.0 — YYYY-MM-DD"' in f


def test_base_bloc_version_numbers_extrait_en_entier(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/MM-V1.0.0', tag='MM-V1.0.0', changelog=CHANGELOG_BASE)
    m = {'tag': 'MM-V1.0.0', 'commit': c}
    bloc = release._paragraphe_changelog(deps, m)
    assert bloc == BLOC_BASE
    assert bloc.startswith('Each release is a GitHub release tagged `MM-V<major>.<minor>.<patch>`:')
    assert bloc.endswith('A released file shows none.') and bloc.count('\n- **') == 3


def test_base_notes_reprenant_le_bloc_passent_le_controle_7(tmp_path):
    notes = 'Release text\n\n## Version numbers\n\n' + BLOC_BASE + '\n'
    deps, api, origin, c, br = monte(tmp_path, branche='release/MM-V1.0.0', tag='MM-V1.0.0', changelog=CHANGELOG_BASE,
                                     notes=notes)
    assert release._controle_numerotation(deps, {'tag': 'MM-V1.0.0', 'commit': c}) == \
        '"Version numbers" paragraph matches the CHANGELOG header'
    deps, api, origin, c, br = monte(tmp_path / 'b', branche='release/MM-V1.0.0', tag='MM-V1.0.0',
                                     changelog=CHANGELOG_BASE, notes=notes.replace('a redesign', 'a redesigned page'))
    with pytest.raises(release.Echec) as e:
        release._controle_numerotation(deps, {'tag': 'MM-V1.0.0', 'commit': c})
    assert e.value.quoi == '7'


def test_base_dist_refuse_au_controle_5_par_sa_marque(tmp_path):
    page = HTML + SCRIPT_DEV_BASE.encode('utf-8')
    deps, api, origin, c, br = monte(tmp_path, assets={'dcs_mission_map.html': page})
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 5' in f and 'asset dcs_mission_map.html carries a development build number' in f


def test_base_dist_reel_refuse_au_controle_5(tmp_path):
    racine = Path(__file__).resolve().parent.parent
    p = subprocess.run(['git', 'show', f'{BASE}:dist/dcs_mission_map.html'], cwd=str(racine), capture_output=True)
    if p.returncode != 0:
        pytest.skip('base commit not in this clone (shallow); the frozen excerpt test covers it')
    f = tmp_path / 'dcs_mission_map.html'
    f.write_bytes(p.stdout)
    assert release._contient(f, release.MARQUE_DEV)
    assert b'dev: 3' in p.stdout


# A3 : textes propres au dépôt, fichiers, téléversement

def test_a3_dcs_mission_map_html_passe(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, assets={'dcs_mission_map.html': HTML})
    assert release.run(deps, br) == 0


@pytest.mark.parametrize('nom', ['DCS_Airfield_Charts_x.zip', 'dcs_mission_map.zip', 'DCS_Hq.html', 'dcs_hq.html.zip', 'dcs_.html'])
def test_a3_noms_refuses(tmp_path, nom):
    deps, api, origin, c, br = monte(tmp_path, assets={nom: HTML})
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 5' in f and 'dcs_<lowercase letters, digits, _>.html' in f


def test_a3_televersement_en_text_html(monkeypatch, tmp_path):
    envoyes = {}

    class Rep:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{}'

    def faux(req, timeout=None):
        envoyes['type'] = req.get_header('Content-type')
        envoyes['ua'] = req.get_header('User-agent')
        return Rep()

    monkeypatch.setattr(urllib.request, 'urlopen', faux)
    f = tmp_path / 'dcs_hq.html'
    f.write_bytes(HTML)
    statut, _ = release.Api('tok').request('POST', 'https://uploads.github.com/x?name=dcs_hq.html', fichier=str(f))
    assert statut == 201
    assert envoyes == {'type': 'text/html', 'ua': 'mission-map-release'}


def test_a3_publication_ordre_des_appels_avec_trois_fichiers(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, assets={'dcs_hq.html': HTML, 'dcs_mission_map.html': HTML + b'1'})
    assert release.run(deps, br) == 0
    ups = [p for m, p in api.calls if m == 'POST' and 'uploads' in p]
    assert [u.split('name=')[1] for u in ups] == ['dcs_hq.html', 'dcs_mission_map.html']


def test_fichier_en_morceaux_part001_part002(tmp_path, monkeypatch):
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch, parts=[GROS[:300], GROS[300:]])
    deps.api = FakeApiCapture()
    assert sorted(p.name for p in (deps.root / '.release' / 'assets').iterdir()) == [
        'dcs_hq.html', 'dcs_mission_map.html.part001', 'dcs_mission_map.html.part002']
    assert release.run(deps, br) == 0
    assert deps.api.recus['dcs_mission_map.html'] == GROS


# Lot release-auto : tags MM-V, CHANGELOG « ## MM-V<x.y.z> », refus d'un numéro de dev

def test_branche_release_v_minuscule_refusee_au_controle_1(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/v2.0.1', tag='v2.0.1')
    assert release.run(deps, br) == 1
    assert api.calls == [] and api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 1' in f and 'release/MM-V<x.y.z>' in f


def test_changelog_ancien_format_refuse_au_controle_3(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/MM-V2.0.1', tag='MM-V2.0.1',
                                     changelog='# Changelog\n\n## Unreleased\n\n## [2.0.1] — 2026-11-30\n')
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 3' in f and 'has no line "## MM-V2.0.1 — YYYY-MM-DD"' in f


PAGE_DEV = HTML + b'<div class="credits-line" data-dev-build>MM-V2.0.0+1</div>'


def test_fichier_avec_numero_de_dev_refuse_au_controle_5(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, assets={'dcs_mission_map.html': PAGE_DEV})
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 5' in f
    assert ('asset dcs_mission_map.html carries a development build number '
            '(set DEV_BUILD = 0 in version_block.py and rebuild)') in f


def test_fichier_en_morceaux_avec_numero_de_dev_refuse_au_controle_5(tmp_path, monkeypatch):
    # la chaîne est coupée entre deux morceaux : seul le fichier joint la contient
    gros = b'<!DOCTYPE html>' + bytes(range(256)) * 4 + b' data-dev-build ' + b'tail'
    monkeypatch.setattr(sys.modules[__name__], 'GROS', gros)
    i = gros.index(b'data-dev-build') + 5
    assert b'data-dev-build' not in gros[:i] and b'data-dev-build' not in gros[i:]
    deps, api, origin, br, rt = monte_morceaux(tmp_path, monkeypatch, parts=[gros[:i], gros[i:]])
    assert release.run(deps, br) == 1
    assert api.writes == []
    texte = (deps.root / '.release' / 'FAILED.md').read_text(encoding='utf-8')
    assert 'Control or step: 5' in texte and f'asset {NOM_GROS} carries a development build number' in texte
    assert list(rt.iterdir()) == []


def test_marque_a_cheval_sur_deux_blocs_de_lecture(tmp_path):
    f = tmp_path / 'x'
    f.write_bytes(b'a' * ((1 << 20) - 5) + b'data-dev-build' + b'b' * 10)
    assert release._contient(f, release.MARQUE_DEV)
    f.write_bytes(b'a' * ((1 << 20) - 5) + b'data-dev-buil' + b'b' * 10)
    assert not release._contient(f, release.MARQUE_DEV)


def test_fichier_sans_numero_de_dev_passe(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, assets={'dcs_mission_map.html': HTML + b' MM-V2.0.0 '})
    assert release.run(deps, br) == 0


# ------------------------------------------------------------------ le controle 7 : « Version numbers » (le paragraphe des notes = l'en-tete du CHANGELOG)

def test_controle_7_paragraphe_juste_passe_en_essai(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, branche='release/essai-un')
    assert release.run(deps, br) == 0
    assert api.writes == []
    lignes = sur_origin(origin, br, '.release/CHECK.md').strip().splitlines()
    assert lignes[-1] == '7. OK - "Version numbers" paragraph matches the CHANGELOG header'


def test_controle_7_paragraphe_absent_des_notes(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, notes='Release text\n')
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 7' in f and 'notes.md has no "## Version numbers" paragraph' in f
    assert br in branches(origin)


def test_controle_7_un_mot_change(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, notes=NOTES.replace('a redesign', 'a redesigned page'))
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 7' in f and 'the "Version numbers" paragraph of notes.md differs from the CHANGELOG header' in f


def test_controle_7_changelog_sans_bloc(tmp_path):
    deps, api, origin, c, br = monte(tmp_path, changelog='# Changelog\n\n## Unreleased\n\n## MM-V2.0.0 — 2026-11-20\n\n**x**\n- y\n')
    assert release.run(deps, br) == 1
    assert api.writes == []
    f = sur_origin(origin, br, '.release/FAILED.md')
    assert 'Control or step: 7' in f and 'CHANGELOG.md at the commit has no "### Version numbers" block before "## Unreleased"' in f


def test_controle_7_bloc_suivi_d_un_titre_de_release(tmp_path):
    cl = ENTETE + '## MM-V2.0.0 — 2026-11-20\n\n**x**\n- y\n'
    deps, api, origin, c, br = monte(tmp_path, changelog=cl)
    assert release.run(deps, br) == 0
    assert api.releases[101]['tag_name'] == 'MM-V2.0.0'
