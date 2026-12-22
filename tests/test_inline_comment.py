"""글 줄 안의 주석(<!-- … -->)은 화면에서 보이지 않는 글이다 — Word 와 pptx 로 낼 때도 넣지 않는다 (D257). 두 스킬의 lectern_md.py 는 같은 파일이다."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / 'skills'


@pytest.fixture(params=['lectern-to-docx', 'lectern-to-pptx'])
def inline(request):
    spec = importlib.util.spec_from_file_location(f'lectern_md_{request.param[-4:]}', SKILLS / request.param / 'scripts' / 'lectern_md.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return lambda s: ''.join(('`%s`' % r['t'] if r.get('code') else '**%s**' % r['t'] if r.get('b') else r['t']) for r in mod.inline(s))


@pytest.mark.parametrize(('text', 'want'), [
    ('자료: 한국은행 <!-- 출처 메모 -->', '자료: 한국은행'),
    ('자료: 가 <!-- a="1" b="*굵게*" --> 뒤', '자료: 가 뒤'),
    ('<!-- 앞 -->글', '글'),
    ('**굵은 <!-- x -->글**', '**굵은글**'),
    ('`<!-- 코드 -->` 는 그대로', '`<!-- 코드 -->` 는 그대로'),
    ('가 <!-- 하나 --> 나 <!-- 둘 -->', '가 나'),
    ('닫지 않은 <!-- 글', '닫지 않은 <!-- 글'),
    ('a < b --> c', 'a < b --> c')])
def test_comments_in_text_are_dropped(inline, text, want):
    assert inline(text) == want
