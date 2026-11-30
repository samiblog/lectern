"""리서치 지도 (D219) — lectern/research.py 와 GET /api/research: 머리 설정으로 알아보기, 연결(소유하지 않음), 빈 곳, 밖·숨김, 읽기만."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from conftest import write

from lectern import research
from lectern.config import Config
from lectern.docinfo import extract_info
from lectern.server import create_app
from lectern.state import AppState

MAP = """---
lectern: research
question: AI 확산이 한국 수출에 주는 영향은?
---

# AI 확산과 한국 수출

## 질문
- 핵심 질문: AI 확산이 한국 수출에 주는 영향은?

## 평가 기준
- 수치는 코드로 재계산한 것만

## 하위 질문
- Q1 반도체 수요 — [자료](../data/반도체.csv), [근거함](../.lectern/clips/반도체.md)
- Q2 다른 업종
  - 아직 자료 없음
- Q3 환율 효과
  - [환율 메모](환율%20메모.md)

## 답

## 산출물
- [보고서](/reports/보고서.md) · [없는 발표](../reports/발표.md#표지) · ![차트](그림/차트.png)
- [인터넷](https://example.com) · [앵커](#답) · [메일](mailto:a@b.c) · <notes/자동.md>
- [밖](../../밖.md) · [숨김](../.hidden.md) · [서버](\\\\서버\\공유\\a.md)

```text
[코드 블록 안](무시.md)
```
"""


@pytest.fixture
def proj(tmp_path: Path) -> Path:
    root = tmp_path / '과제'
    write(root / '리서치' / '수출.md', MAP)
    write(root / 'data' / '반도체.csv', 'a,b\n1,2\n')
    write(root / '.lectern' / 'clips' / '반도체.md', '# 반도체\n')
    write(root / '리서치' / '환율 메모.md', '# 환율\n')
    write(root / 'reports' / '보고서.md', '# 보고서\n')
    write(root / '리서치' / '그림' / '차트.png', 'x')
    write(root / '리서치' / 'notes' / '자동.md', '# 자동\n')
    write(root / '.hidden.md', '# 숨김\n')
    write(root / '다른 지도.md', '---\nlectern: research\n---\n\n# 다른 리서치\n\n- [같은 자료](data/반도체.csv)\n')
    write(root / '보통.md', '---\nlectern: notes\n---\n\n# 보통 문서\n\n[자료](data/반도체.csv)\n')
    return root


def test_front_matter_marks_a_research_map():
    assert extract_info('---\nlectern: research\n---\n# 지도\n').get('research') is True
    assert extract_info('---\nLectern: "Research"\n---\n# 지도\n').get('research') is True
    assert 'research' not in extract_info('---\nlectern: notes\n---\n# 보통\n')
    assert 'research' not in extract_info('# 머리 설정 없음\n\nlectern: research\n')


def test_read_map_links_and_gaps(proj):
    m = research.read_map(proj.resolve(), '리서치/수출.md')
    assert m['title'] == 'AI 확산과 한국 수출' and m['question'] == 'AI 확산이 한국 수출에 주는 영향은?'
    got = [(x.get('path'), x.get('exists'), x.get('clips'), x.get('outside', False)) for x in m['links']]
    assert ('data/반도체.csv', True, False, False) in got
    assert ('.lectern/clips/반도체.md', True, True, False) in got   # 근거함은 숨긴 폴더지만 연결된다
    assert ('리서치/환율 메모.md', True, False, False) in got        # %20 은 푼다, 지도의 폴더 기준
    assert ('reports/보고서.md', True, False, False) in got          # / 는 프로젝트 맨 위
    assert ('reports/발표.md', False, False, False) in got           # 없는 연결 (#앵커는 뗀다)
    assert ('리서치/그림/차트.png', True, False, False) in got       # 그림도 연결
    assert ('리서치/notes/자동.md', True, False, False) in got       # <경로>
    assert sum(1 for x in m['links'] if x.get('outside')) == 3      # 밖·숨김·\\서버
    paths = [x.get('path') for x in m['links']]
    assert not any(p and ('무시' in p or 'example' in p or 'mailto' in p) for p in paths)   # 코드 블록·인터넷·메일·앵커만은 아니다
    assert all(x['line'] > 4 for x in m['links'])                   # 머리 설정 줄은 보지 않는다, 줄 번호는 원문 그대로
    g = m['gaps']
    assert g['question'] is False and g['criteria'] is False and g['links'] is False
    assert g['missing'] == 1 and g['outside'] == 3
    assert g['answer'] is False                                     # '답' 절이 있는데 비었다
    lines = MAP.split('\n')
    assert [lines[n - 1].strip() for n in g['unlinked']] == ['- Q2 다른 업종']   # Q3 는 아래 줄의 연결로 이어졌다


def test_gaps_without_suggested_sections(tmp_path):
    root = tmp_path / 'p'
    write(root / 'm.md', '---\nlectern: research\n---\n\n# 자유로운 지도\n\n생각을 적는다.\n')
    g = research.read_map(root.resolve(), 'm.md')['gaps']
    assert g == {'question': True, 'criteria': True, 'links': True, 'missing': 0, 'outside': 0, 'newer': 0, 'unlinked': [], 'subq': False, 'answer': None}


def test_gaps_of_an_empty_map(tmp_path):
    """D224: 빈 지도로 시작한 틀 — 절은 있는데 비었으면 평가 기준·하위 질문도 빈 곳 (절이 있으면 할 일이 보이게)"""
    root = tmp_path / 'p'
    text = ('---\nlectern: research\nquestion: 운임은 오르나?\n---\n\n# 운임은 오르나\n\n## 질문\n\n- 핵심 질문: 운임은 오르나?\n\n'
            '## 평가 기준\n\n## 하위 질문\n\n## 답\n\n## 산출물\n\n## 기록\n\n- 2026-11-30 리서치를 시작함\n')
    write(root / 'm.md', text)
    g = research.read_map(root.resolve(), 'm.md')['gaps']
    assert g['question'] is False and g['criteria'] is True and g['subq'] is True and g['links'] is True and g['answer'] is False
    write(root / 'm.md', text.replace('## 평가 기준\n', '## 평가 기준\n\n- 운임 지수로\n').replace('## 하위 질문\n', '## 하위 질문\n\n- Q1 수요\n'))
    g = research.read_map(root.resolve(), 'm.md')['gaps']
    assert g['criteria'] is False and g['subq'] is False and len(g['unlinked']) == 1


def test_newer_links_and_errors(tmp_path):
    root = tmp_path / 'p'
    write(root / 'm.md', '---\nlectern: research\nquestion: 질문\n---\n\n# 지도\n\n## 답\n\n- 답 [근거](a.md)\n')
    a = write(root / 'a.md', '# 근거\n')
    old = time.time() - 3600
    os.utime(root / 'm.md', (old, old))
    m = research.read_map(root.resolve(), 'm.md')
    assert m['gaps']['newer'] == 1 and m['gaps']['answer'] is True   # 지도보다 나중에 바뀐 근거
    os.utime(a, (old - 10, old - 10))
    assert research.read_map(root.resolve(), 'm.md')['gaps']['newer'] == 0
    assert research.read_map(root.resolve(), '없음.md') == {'path': '없음.md', 'error': 'unreadable'}
    assert research.read_map(root.resolve(), '../밖.md')['error'] == 'unreadable'


def test_api_research_lists_maps_only_and_writes_nothing(proj):
    st = AppState(Config(), mode='browser')
    st.open(proj)
    try:
        client = create_app(st).test_client()
        before = {str(p): p.stat().st_mtime_ns for p in proj.rglob('*') if p.is_file()}
        r = client.get(f'/api/research?p={st.active}')
        assert r.status_code == 200
        maps = r.get_json()['maps']
        assert sorted(m['path'] for m in maps) == ['다른 지도.md', '리서치/수출.md']   # 머리 설정이 다른 문서는 지도가 아니다
        both = [m['path'] for m in maps if any(x.get('path') == 'data/반도체.csv' for x in m['links'])]
        assert sorted(both) == ['다른 지도.md', '리서치/수출.md']   # 한 자료를 두 지도가 가리킨다 — 소유하지 않는다
        tree = client.get(f'/api/tree?p={st.active}').get_json()
        flat = []

        def walk(nodes):
            for n in nodes:
                if n['type'] == 'dir':
                    walk(n['children'])
                else:
                    flat.append(n)
        walk(tree['tree'] if isinstance(tree, dict) else tree)
        assert {n['path'] for n in flat if n.get('research')} == {'다른 지도.md', '리서치/수출.md'}
        assert client.get('/api/research?p=nope').status_code == 404
        assert {str(p): p.stat().st_mtime_ns for p in proj.rglob('*') if p.is_file()} == before
    finally:
        st.close()
