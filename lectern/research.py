"""리서치 지도 (D219): 머리 설정이 `lectern: research` 인 md 문서 — 질문·연결·빈 곳 (GET /api/research). 읽기만 한다.

리서치는 문서를 소유하지 않는다 (사용자). 지도는 링크로 가리킬 뿐이고, 한 문서를 여러 지도가 가리키며, 한 프로젝트에 지도가 여럿이다.
Lectern 은 지도를 보여 주고 연결된 것을 Claude 에게 건넬 요청 글을 만든다 — 종합은 Claude 가 한다 (마름모 연구 방법의 연장 — VISION).
  - 지도는 트리의 문서 가운데 `research` 표시가 있는 것 (docinfo 가 머리 설정에서 읽어 제목 기억 D140 에 함께 둔다). 지도마다 그 파일 하나를 읽는다.
  - 연결: 본문의 `[글](경로)`·`![글](경로)`·`<경로>`. 코드 블록·머리 설정 안은 보지 않는다. 인터넷 주소·#앵커만인 것·mailto 는 연결이 아니다.
    경로는 지도의 폴더 기준이고 `%20` 은 푼다. 프로젝트 밖·숨김은 `resolve_inside` 가 막는다 — 'outside' 로만 알리고 그 파일을 보지 않는다
    (`\\서버` 는 글자만 본다 — D29). 예외는 근거함 `.lectern/clips/*.md` (D197 — 숨긴 폴더지만 Lectern 의 것).
  - 빈 곳: 질문 없음, 평가 기준 절이 없거나 빔, 하위 질문 절이 있는데 항목 없음 (D224 — 빈 지도로 시작한 틀), 연결 없음, 없는 연결, '하위 질문' 절의 연결 없는 항목, '답' 절이 없거나 빈 것, 지도보다 나중에 바뀐 연결.
    절은 제목의 낱말로 찾는다 — 그 절이 없으면 그 안의 빈 곳(하위 질문의 연결)은 말하지 않는다. 틀을 강제하지 않는다.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from .docinfo import split_front_matter
from .scanner import iter_files, resolve_inside

MAX_BYTES = 2 * 1024 * 1024   # 지도 하나의 크기 — 넘으면 읽지 않는다
MAX_MAPS = 200
MAX_LINKS = 2000

_FENCE = re.compile(r'^\s{0,3}(`{3,}|~{3,})')
_HEAD = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
_LINK = re.compile(r'!?\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+(?:"[^"]*"|\'[^\']*\'|\([^)]*\)))?\s*\)')
_AUTO = re.compile(r'<([^<>\s]+\.[A-Za-z0-9]{1,8})>')
_SCHEME = re.compile(r'^[A-Za-z][A-Za-z0-9+.-]+:')
_DRIVE = re.compile(r'^[A-Za-z]:[\\/]')
_ITEM = re.compile(r'^(\s*)(?:[-*+]|\d+[.)])\s+')
CLIPS = '.lectern/clips/'

# 절을 찾는 낱말 (소문자로 견준다)
CRITERIA = ('평가 기준', '평가기준', 'criteria')   # i18n-ok — 절을 찾는 낱말
SUBQ = ('하위 질문', '하위질문', 'sub-question', 'subquestion', 'sub question')   # i18n-ok
ANSWER = ('답', 'answer')   # i18n-ok


def _has(text: str, words: tuple[str, ...]) -> bool:
    low = text.lower()
    return any(w in low for w in words)


def _target(root: Path, base: str, href: str) -> dict[str, Any] | None:
    """링크 한 개의 대상 — {path, exists, dir, mtime, clips} 또는 {outside: True}. 연결이 아니면 None"""
    href = href.strip()
    if href.startswith('<') and href.endswith('>'):
        href = href[1:-1].strip()
    href = href.split('#', 1)[0].split('?', 1)[0]
    if not href or href.lower().startswith('mailto:'):
        return None
    href = unquote(href).replace('\\', '/')
    if href.startswith('//') or href.startswith('\\\\'):   # \\서버\공유 — 글자만 보고 밖으로 (resolve 하지 않는다, D29)
        return {'outside': True, 'href': href}
    if _DRIVE.match(href):   # 드라이브부터 쓴 경로 — 글자로 프로젝트 안인지
        root_n = os.path.normcase(os.path.normpath(str(root)))
        full = os.path.normcase(os.path.normpath(href))
        if not full.startswith(root_n.rstrip(os.sep) + os.sep):
            return {'outside': True, 'href': href}
        rel = os.path.relpath(os.path.normpath(href), str(root)).replace(os.sep, '/')
    elif _SCHEME.match(href):   # 인터넷 주소 등
        return None
    elif href.startswith('/'):   # 프로젝트 맨 위부터
        rel = os.path.normpath(href.lstrip('/')).replace(os.sep, '/')
    else:
        rel = os.path.normpath(os.path.join(base, href)).replace(os.sep, '/')
    if rel in ('.', ''):
        rel = ''
    clips = rel.startswith(CLIPS) and rel.count('/') == 2 and rel.endswith('.md')
    path = resolve_inside(root, rel, hidden_ok=clips) if rel else root
    if path is None:
        return {'outside': True, 'href': href}
    try:
        st = path.stat()
        exists, is_dir, mtime = True, path.is_dir(), st.st_mtime
    except OSError:
        exists, is_dir, mtime = False, False, None
    return {'path': rel, 'exists': exists, 'dir': is_dir, 'mtime': mtime, 'clips': clips}


def read_map(root: Path, rel: str) -> dict[str, Any]:
    """지도 하나 — {path, title, question, mtime, heads: [{line, level, text}], links: [{line, text, path?, exists, dir, mtime, clips, outside}], gaps}.
    줄 번호는 1부터 (원문 그대로 — 머리 설정을 넣어서). 읽지 못하면 {path, error}"""
    full = resolve_inside(root, rel)
    try:
        if full is None:
            raise OSError
        st = full.stat()
        if st.st_size > MAX_BYTES:
            return {'path': rel, 'error': 'too-big'}
        text = full.read_text(encoding='utf-8-sig', errors='replace')
    except OSError:
        return {'path': rel, 'error': 'unreadable'}
    meta, _ = split_front_matter(text)
    lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    start = 0
    if lines and lines[0].strip() == '---':   # 머리 설정은 연결·절로 보지 않는다
        for i in range(1, min(len(lines), 300)):
            if lines[i].strip() in ('---', '...'):
                start = i + 1
                break
    base = rel.rsplit('/', 1)[0] if '/' in rel else ''
    heads: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    fence = None
    title = meta.get('title') or None
    for i in range(start, len(lines)):
        line = lines[i]
        m = _FENCE.match(line)
        if m:
            mark = m.group(1)[0]
            fence = None if fence == mark else (fence or mark)
            continue
        if fence:
            continue
        h = _HEAD.match(line)
        if h:
            text_ = h.group(2).strip()
            heads.append({'line': i + 1, 'level': len(h.group(1)), 'text': text_})
            if title is None and len(h.group(1)) == 1:
                title = text_
        if len(links) >= MAX_LINKS:
            continue
        for lm in _LINK.finditer(line):
            got = _target(root, base, lm.group(2))
            if got is not None:
                links.append({'line': i + 1, 'text': lm.group(1).strip()} | got)
        for am in _AUTO.finditer(line):
            got = _target(root, base, am.group(1))
            if got is not None:
                links.append({'line': i + 1, 'text': am.group(1)} | got)
    question = (meta.get('question') or '').strip()
    return {'path': rel, 'title': title, 'question': question, 'mtime': st.st_mtime, 'heads': heads, 'links': links,
            'gaps': _gaps(lines, start, heads, links, question, st.st_mtime)}


def _section(heads: list[dict[str, Any]], words: tuple[str, ...], end: int) -> tuple[int, int] | None:
    """그 낱말이 든 첫 절의 (제목 줄, 끝 줄 — 다음 같은·높은 수준 제목 앞). 없으면 None"""
    for k, h in enumerate(heads):
        if _has(h['text'], words):
            stop = end
            for nxt in heads[k + 1:]:
                if nxt['level'] <= h['level']:
                    stop = nxt['line'] - 1
                    break
            return h['line'], stop
    return None


def _gaps(lines: list[str], start: int, heads: list[dict[str, Any]], links: list[dict[str, Any]], question: str, mtime: float) -> dict[str, Any]:
    end = len(lines)
    found = [x for x in links if not x.get('outside')]
    crit = _section(heads, CRITERIA, end)
    gaps: dict[str, Any] = {
        'question': not question,
        'criteria': crit is None or not any(lines[n - 1].strip() for n in range(crit[0] + 1, crit[1] + 1)),   # 없거나 빈 절 (D224)
        'links': not found,
        'missing': sum(1 for x in found if not x['exists']),
        'outside': sum(1 for x in links if x.get('outside')),
        'newer': sum(1 for x in found if x['exists'] and not x['dir'] and x['mtime'] and x['mtime'] > mtime + 1),
        'unlinked': [],
        'subq': False,    # 하위 질문 절이 있는데 항목이 없다 (D224 — 빈 지도로 시작한 틀)
        'answer': None,   # None: 답 절이 없음, False: 있는데 비었음, True: 있음
    }
    sub = _section(heads, SUBQ, end)
    if sub:
        linked_lines = {x['line'] for x in links}
        items: list[list[int]] = []   # 맨 바깥 항목마다 [첫 줄, 그 아래 줄들…]
        top = None
        for n in range(sub[0] + 1, sub[1] + 1):
            line = lines[n - 1]
            m = _ITEM.match(line)
            if m and (top is None or len(m.group(1)) <= top):
                top = len(m.group(1)) if top is None else top
                items.append([n])
            elif items and line.strip():
                items[-1].append(n)
        gaps['unlinked'] = [it[0] for it in items if not any(n in linked_lines for n in it)]
        gaps['subq'] = not items
    ans = _section(heads, ANSWER, end)
    if ans:
        gaps['answer'] = any(lines[n - 1].strip() for n in range(ans[0] + 1, ans[1] + 1))
    return gaps


def maps_of(root: Path, nodes: list) -> list[dict[str, Any]]:
    """트리에서 리서치 지도를 찾아 읽는다 (트리 차례). 트리의 노드에 `research` 표시가 있는 것만"""
    out = []
    for node in iter_files(nodes):
        if node.get('research') and node.get('kind') == 'markdown':
            out.append(read_map(root, node['path']))
            if len(out) >= MAX_MAPS:
                break
    return out
