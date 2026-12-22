"""분석 공간의 영어 — 코어의 tests/test_i18n.py 와 같은 약속. 문구는 코어의 사전에 있으면 그것을, 없으면 studio 의 사전을 쓴다 (겹쳐 두지 않는다)."""
from __future__ import annotations

import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

from lectern import i18n
from studio.i18n import EN

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('core_i18n', ROOT / 'tests' / 'test_i18n.py')
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)
WEB = ROOT / 'studio' / 'web'


def dictionary() -> tuple[str, dict]:
    text = (WEB / 'lang' / 'en.js').read_text(encoding='utf-8')
    body = '\n'.join(x for x in text.splitlines() if not x.startswith('//')).replace('export default', '', 1).strip().rstrip(';')
    return text, json.loads(body)


def test_js_phrases_are_wrapped_and_translated() -> None:
    keys, bare = core.js_keys(sorted((WEB / 'js').glob('*.js')))
    assert not bare, 'JS 의 한국어는 t() 로 감싼다:\n' + '\n'.join(bare)
    text, en = dictionary()
    shared = core.english()
    used = {k for k in keys if core.HANGUL.search(k)}
    assert not sorted(k for k in used if k not in en and k not in shared), '영어가 없는 문구'
    assert not sorted(k for k in en if k not in keys), '쓰지 않는 항목'
    assert not sorted(k for k in en if k in shared), '코어의 사전에 이미 있는 항목 — 한쪽에만 둔다'
    twice = [k for k, n in Counter(re.findall(r'^("(?:[^"\\]|\\.)*"):\s', text, re.M)).items() if n > 1]
    assert not twice, twice
    assert all(not core.HANGUL.search(json.dumps(v, ensure_ascii=False)) for v in en.values()), '영어 값에 한국어가 남음'


def test_python_phrases_are_wrapped_and_translated() -> None:
    files = [p for p in sorted((ROOT / 'studio').glob('*.py')) if p.name not in ('i18n.py', 'build.py')]   # build.py 는 만드는 사람의 도구
    keys, bare = core.python_strings(files)
    assert not bare, bare
    assert not sorted(k for k in set(keys) if k not in EN and k not in i18n.EN), '영어가 없는 문구'
    assert not sorted(k for k in EN if k not in keys), '쓰지 않는 항목'
    assert not sorted(k for k in EN if k in i18n.EN), '코어의 사전에 이미 있는 항목'
