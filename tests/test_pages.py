"""내려받기 페이지(.github/pages/build.py) — 한 릴리스의 두 설치 파일(D256)을 바꿔 싣지 않는지. 네트워크 없이 가짜 릴리스로."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def build(tmp_path, names):
    work, out = tmp_path / 'work', tmp_path / 'site'
    (out / 'download').mkdir(parents=True)
    work.mkdir()
    (work / 'release.json').write_text(json.dumps({'tagName': 'v9.9.9', 'name': 'Lectern 9.9.9 — 시험 <판>', 'publishedAt': '2026-12-22T00:00:00Z', 'body': '', 'url': '',
                                                   'assets': [{'name': n} for n in names]}), encoding='utf-8')
    (work / 'releases.json').write_text('[]', encoding='utf-8')
    (work / 'notes.html').write_text('<h2>바뀐 것</h2>', encoding='utf-8')
    for n in names:
        (out / 'download' / n).write_bytes(n.encode())
    r = subprocess.run([sys.executable, str(ROOT / '.github' / 'pages' / 'build.py'), str(work), str(out)], capture_output=True, text=True, encoding='utf-8',
                       env={**__import__('os').environ, 'PYTHONIOENCODING': 'utf-8'})
    return r, out


@pytest.mark.parametrize('names', [['Lectern-9.9.9-setup.exe', 'Lectern-Studio-9.9.9-setup.exe'], ['Lectern-Studio-9.9.9-setup.exe', 'Lectern-9.9.9-setup.exe']])
def test_both_setups_keep_their_places(tmp_path, names):
    r, out = build(tmp_path, names)
    assert r.returncode == 0, r.stderr
    page, latest = (out / 'index.html').read_text(encoding='utf-8'), json.loads((out / 'latest.json').read_text(encoding='utf-8'))
    assert latest['file'] == 'Lectern-9.9.9-setup.exe' and latest['studio']['file'] == 'Lectern-Studio-9.9.9-setup.exe'
    assert latest['sha256'] == hashlib.sha256(b'Lectern-9.9.9-setup.exe').hexdigest() != latest['studio']['sha256']
    assert page.index('class="btn-download" href="download/Lectern-9.9.9-setup.exe"') < page.index('class="btn-second" href="download/Lectern-Studio-9.9.9-setup.exe"')
    assert '$' not in page.split('</style>')[1].replace('US$', '')


def test_a_release_without_studio_has_no_card(tmp_path):
    r, out = build(tmp_path, ['Lectern-9.9.9-setup.exe'])
    page = (out / 'index.html').read_text(encoding='utf-8')
    assert r.returncode == 0 and 'studio-title' not in page and 'studio' not in json.loads((out / 'latest.json').read_text(encoding='utf-8'))


def test_studio_alone_is_not_taken_for_lectern(tmp_path):
    r, _ = build(tmp_path, ['Lectern-Studio-9.9.9-setup.exe'])
    assert r.returncode != 0


def test_workflow_tells_the_two_apart():
    y = (ROOT / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'startswith("Lectern-Studio-") | not' in y and 'Lectern-Studio-setup.exe' in y
