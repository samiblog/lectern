"""문서의 출처를 다시 보는 요청 (S5): 문서의 글은 믿을 수 없다 — 보기 명령만, 프로젝트 안의 .equion 만, 파일을 고치지 않는다."""
from __future__ import annotations

import pytest

from studio import engine


class Fake:
    """equion 이 readonly 줄에 답하는 꼴만 흉내 낸다. 한 요청을 calls 에"""

    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def call(self, op, args, timeout=0, wait=None):
        self.calls.append((op, args, wait))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture
def root(tmp_path):
    (tmp_path / '분석').mkdir()
    (tmp_path / '분석' / '소비.equion').write_bytes(b'x')
    (tmp_path / '.숨김').mkdir()
    (tmp_path / '.숨김' / 'a.equion').write_bytes(b'x')
    return tmp_path


def test_a_view_runs_read_only(root):
    w = Fake({'md': '표', 'changed': False})
    assert engine.look(w, root, {'path': '분석/소비.equion', 'text': 'show Y'}, wait=3.0) == {'md': '표', 'changed': False}
    args = {'path': '분석/소비.equion', 'text': 'show Y'}
    assert w.calls == [('line', {**args, 'readonly': True}, 3.0)]


@pytest.mark.parametrize('answer', [engine.EquionError('파일을 고치는 줄입니다', 'denied'), {'changed': True, 'md': '#'}, {'help': True, 'changed': False, 'md': '#'}, {'md': '#'}, {'changed': 0}, 'x', None])
def test_anything_else_is_not_shown(root, answer):
    """고치는 명령(equion 이 거절한다) · 설명서('? est') · 모르는 답"""
    w = Fake(answer)
    with pytest.raises(engine.EquionError) as e:
        engine.look(w, root, {'path': '분석/소비.equion', 'text': 'delete Y'})
    assert e.value.kind == 'denied' and len(w.calls) == 1


@pytest.mark.parametrize('args', [
    {'path': '../밖.equion', 'text': 'show'}, {'path': '//서버/공유/a.equion', 'text': 'show'}, {'path': '.숨김/a.equion', 'text': 'show'}, {'path': '분석/소비.py', 'text': 'show'},
    {'path': '분석/소비.equion'}, {'path': '분석/소비.equion', 'text': 'show\ndelete Y'}, {'path': '분석/소비.equion', 'text': 'show', 'dry': False},
    {'path': '분석/소비.equion', 'text': 'show', 'revision': 3}, {'text': 'show'}, [], None, 'show'])
def test_bad_requests_never_reach_equion(root, args):
    w = Fake({'changes': False})
    with pytest.raises(engine.EquionError):
        engine.look(w, root, args)
    assert not w.calls
