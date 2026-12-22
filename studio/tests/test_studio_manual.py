"""사용설명서의 분석 장 (studio/web/manual) — 코어의 설명서와 같은 약속(tests/test_manual.py)에, 앱이 쪽 목록을 끼우는 자리."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('core_manual', ROOT / 'tests' / 'test_manual.py')
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)

PAGES = {'index.json': '11-분석.md', 'index.en.json': '11-analysis.en.md'}   # i18n-ok (파일 이름)
FROM_EQUION = {'follow-01-quarterly.md', 'follow-02-monthly.md', 'follow-03-annual.md', 'follow-04-with-claude.md'}   # equion 이 내는 쪽 (docs 요청)


@pytest.mark.parametrize('index', PAGES)
def test_chapter_page(index: str) -> None:
    text = (ROOT / 'studio' / 'web' / 'manual' / PAGES[index]).read_text(encoding='utf-8')
    lines = [x for x in text.split('\n') if x.strip()]
    assert lines[0].startswith('# ') and lines[1].startswith('> ') and len(lines) <= 160
    assert text.count('<!-- 분석 쪽 -->') == 1   # i18n-ok
    files = {d['file'] for d in core.load(index)}
    assert not [d for d in files if core.num_of(d).split('.')[0] == '11'], '코어의 설명서는 10장까지 — 11장은 Studio 의 것'
    for href in core.LINK.findall(re.sub(r'`[^`\n]*`', '', text)):
        assert unquote(href).partition('#')[0] in files | FROM_EQUION, href


def test_english_chapter_has_no_korean() -> None:
    text = (ROOT / 'studio' / 'web' / 'manual' / PAGES['index.en.json']).read_text(encoding='utf-8').replace('<!-- 분석 쪽 -->', '')   # i18n-ok
    assert not [x for x in text.split('\n') if re.search(r'[가-힣]', x)]


def test_both_chapters_have_the_same_shape() -> None:
    ko, en = ((ROOT / 'studio' / 'web' / 'manual' / f).read_text(encoding='utf-8') for f in PAGES.values())
    shape = lambda s: [re.match(r'#+|\||-|>|', x)[0] for x in s.split('\n')]
    assert shape(ko) == shape(en)
