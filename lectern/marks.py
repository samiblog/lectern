"""문서 속 형광펜·물음·할 일 (D143·D235) — 사이드바 '작업'의 하위 묶음 '형광펜'·'물음'·'할 일'이 쓴다 (GET /api/marks).

문서 본문을 읽어 줄마다 찾는다. 읽기만 한다 — 지우는 것은 화면(lineedit.js)이 사용자가 고를 때 저장 길로 한다.
- 형광펜: `<mark>글</mark>`·`<mark class="green|pink|blue">글</mark>` (D141 — 이름 있는 색만). 한 줄에 여럿.
- 물음: `<mark class="ask">글</mark>` (D235 — 읽다가 모르는 곳. 풀이는 Claude 가 풀이 문서에 쓴다).
- 할 일: 끝내지 않은 `- [ ] 글` (인용·들여쓰기 안도). 끝낸 것은 세지 않는다.
- 코드 블록(``` ~~~) 안과 문장 속 코드(`…`) 안은 보지 않는다.

풀이 문서 (D235 — 프로젝트 맨 위 `풀이.md`, 영어 화면이면 `explanations.md`)는 `> 물음: 「글」 — [위치](경로)` 줄만 읽는다.
그 경로·글과 맞는 물음에 풀이가 있다고 표시한다 (solutions_of). 나머지 글은 자유다.
"""
from __future__ import annotations

import posixpath
import re
from typing import Any
from urllib.parse import unquote

MAX_PER_DOC = 300   # 문서 하나에서 싣는 수 — 넘으면 거기서 멈추고 more 를 단다
MARKS_READ = 2_000_000   # 문서마다 읽는 글자 수 (아주 큰 문서의 뒤는 보지 않는다)
TEXT_LEN = 80       # 싣는 글의 길이

_FENCE = re.compile(r'^\s{0,3}(?:>\s?)*\s{0,3}(`{3,}|~{3,})')
_MARK = re.compile(r'<mark(?: class="(green|pink|blue|ask)")?>(.*?)</mark>')
_TASK = re.compile(r'^\s*(?:>\s?)*\s*[-*+]\s+\[ \]\s+(.*)$')
_CODE = re.compile(r'`[^`\n]*`')
_TAGS = re.compile(r'<[^>]+>')
_EMPH = re.compile(r'(\*\*|__|~~|\*|`)')


def _bare(text: str) -> str:
    """보이는 글에 가깝게 — 태그와 서식 표시를 걷고 빈칸을 하나로"""
    return ' '.join(_EMPH.sub('', _TAGS.sub('', text)).split())


def _plain(text: str) -> str:
    """보이는 글에 가깝게 — 태그와 서식 표시를 걷고 줄인다"""
    s = _bare(text)
    return s if len(s) <= TEXT_LEN else s[:TEXT_LEN - 1] + '…'


def marks_of(text: str) -> dict[str, Any]:
    """문서 글 → {marks: [{line, color, text}], asks: [{line, text, key}], tasks: [{line, text}], more: bool}.
    줄 번호는 1부터, color 는 '' 가 노랑. 물음의 key 는 줄이지 않은 글 — 풀이 문서의 「글」과 맞춘다 (화면에는 보내지 않는다)"""
    marks: list[dict[str, Any]] = []
    asks: list[dict[str, Any]] = []
    tasks: list[dict[str, Any]] = []
    fence = ''
    more = False
    for n, line in enumerate(text.replace('\r\n', '\n').split('\n'), 1):
        m = _FENCE.match(line)
        if m:
            mark = m.group(1)
            if not fence:
                fence = mark[0] * len(mark)
                continue
            if mark[0] == fence[0] and len(mark) >= len(fence):
                fence = ''
                continue
        if fence:
            continue
        if len(marks) + len(asks) + len(tasks) >= MAX_PER_DOC:
            more = True
            break
        bare = _CODE.sub(lambda c: ' ' * len(c.group(0)), line)   # 문장 속 코드는 같은 길이의 빈칸으로 — 자리는 그대로
        for mk in _MARK.finditer(bare):
            inner = line[mk.start(2):mk.end(2)]
            if mk.group(1) == 'ask':
                asks.append({'line': n, 'text': _plain(inner), 'key': _bare(inner)})
            else:
                marks.append({'line': n, 'color': mk.group(1) or '', 'text': _plain(inner)})
        t = _TASK.match(line)
        if t:
            tasks.append({'line': n, 'text': _plain(t.group(1))})
    return {'marks': marks, 'asks': asks, 'tasks': tasks, 'more': more}


# ---- 풀이 문서 (D235) ----------------------------------------------------------------

EXPLAIN_NAMES = ('풀이.md', 'explanations.md')   # i18n-ok (파일 이름) — 프로젝트 맨 위 — 앞의 것이 있으면 그것 (화면 언어가 고르는 새 이름은 explain_name)
_ASKED = re.compile(r'^\s{0,3}(?:>\s?)+\s*(?:\*\*)?(?:물음|Question)(?:\*\*)?\s*[:：]\s*(?:\*\*)?\s*'   # i18n-ok (문서 내용을 읽는 정규식)
                    r'(?:「(?P<a>.+?)」|“(?P<b>.+?)”|"(?P<c>.+?)")(?P<rest>.*)$')
_LINK = re.compile(r'\]\(\s*(?:<([^>]+)>|([^)\s]+))(?:\s+"[^"]*")?\s*\)')
_HEAD = re.compile(r'^\s{0,3}#{1,6}\s')


def explain_name(english: bool) -> str:
    """풀이 문서가 아직 없을 때 Claude 에게 쓰라고 할 이름 — 화면 언어를 따른다"""
    return EXPLAIN_NAMES[1] if english else EXPLAIN_NAMES[0]


def _target(href: str) -> str | None:
    """풀이 문서(프로젝트 맨 위)의 링크 → 프로젝트 안의 경로 (posix). 인터넷·밖·앵커만이면 None"""
    href = unquote(href.split('#', 1)[0]).replace('\\', '/')
    if not href or re.match(r'^[a-z][a-z0-9+.-]*:', href, re.I):
        return None
    path = posixpath.normpath(href.lstrip('/'))
    if path in ('.', '') or path.startswith('../') or path == '..':
        return None
    return path


def solutions_of(text: str) -> list[dict[str, Any]]:
    """풀이 문서 글 → [{path, key, line}] — `> 물음: 「글」 — [위치](경로)` 줄마다. line 은 그 줄 위의 가장 가까운 제목(없으면 그 줄).
    글이 '…' 로 끝나면 앞부분만 맞춘다. 코드 블록 안은 보지 않는다"""
    out: list[dict[str, Any]] = []
    head = 0
    fence = ''
    for n, line in enumerate(text.replace('\r\n', '\n').split('\n'), 1):
        m = _FENCE.match(line)
        if m:
            mark = m.group(1)
            if not fence:
                fence = mark[0] * len(mark)
            elif mark[0] == fence[0] and len(mark) >= len(fence):
                fence = ''
            continue
        if fence:
            continue
        if _HEAD.match(line):
            head = n
            continue
        q = _ASKED.match(line)
        if not q:
            continue
        link = _LINK.search(q.group('rest'))
        path = _target(link.group(1) or link.group(2)) if link else None
        if path:
            out.append({'path': path, 'key': _bare(q.group('a') or q.group('b') or q.group('c')), 'line': head or n})
    return out


def _same(key: str, said: str) -> bool:
    """물음의 글과 풀이 문서의 「글」 — 같거나, 풀이 쪽이 '…' 로 줄였으면 앞부분이 같은지"""
    if said.endswith('…'):
        return len(said) > 1 and key.startswith(said[:-1].rstrip())
    return key == said


def mark_solved(docs: list[dict[str, Any]], solutions: list[dict[str, Any]]) -> None:
    """docs 의 물음마다 풀이가 있으면 solved = 풀이 문서의 줄. 화면에 보내지 않을 key 는 뗀다"""
    by_path: dict[str, list[dict[str, Any]]] = {}
    for s in solutions:
        by_path.setdefault(s['path'], []).append(s)
    for d in docs:
        here = by_path.get(d['path'], [])
        for a in d.get('asks', []):
            hit = next((s for s in here if _same(a['key'], s['key'])), None)
            a['solved'] = hit['line'] if hit else 0
            a.pop('key', None)
