"""함께 넣는 equion 의 판 (S4) — components.toml 과 코드, 짓는 표가 서로 맞는지. 짓는 일 자체는 studio/build.py 가 한다."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from studio import engine  # noqa: E402

TEXT = (ROOT / 'studio' / 'components.toml').read_text(encoding='utf-8')


def value(key: str) -> str:
    m = re.search(rf'^{key}\s*=\s*"?([^"\s#]+)"?', TEXT, re.M)
    assert m, f'components.toml 에 {key} 가 없다'
    return m.group(1)


def version(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in text.split('.'))


def test_the_pinned_engine_fits_the_code():
    assert version(value('version')) >= version(engine.NEEDS), 'engine.NEEDS 보다 옛 equion 을 넣고 있다'
    assert int(value('protocol')) == engine.PROTOCOL
    assert re.fullmatch(r'[0-9a-f]{40}', value('commit')), '태그가 아니라 커밋 전체로 못박는다'
    assert value('source') == 'https://github.com/samiblog/equion.git'


def test_the_builder_reads_the_same_keys():
    code = (ROOT / 'studio' / 'build.py').read_text(encoding='utf-8')
    assert 'components.toml' in code
    for key in ('version', 'commit', 'source'):
        assert re.search(rf"\[?['\"]{key}['\"]\]?", code), key


def test_a_built_bundle_matches_the_pin():
    """이 PC 에서 지은 것이 있을 때만"""
    app = ROOT / 'dist' / 'Lectern Studio' / '_internal' / 'equion' / 'bundle.json'
    if not app.is_file():
        pytest.skip('지은 Studio 가 없다')
    import json
    got = json.loads(app.read_text(encoding='utf-8'))
    if got.get('commit') != value('commit'):
        pytest.skip('지난 판의 빌드본이다')
    assert got['version'] == value('version')
    base = app.parent
    assert (base / 'bin' / 'equion.exe').is_file() or (base / 'runtime' / 'python.exe').is_file()
    assert (base / got['skill'] / 'SKILL.md').is_file()
