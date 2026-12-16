"""근거 층 (D237): 문서 속 주장-근거 표를 읽어 줄마다 근거의 상태를 알린다 — VISION 6 합성의 '주장마다 근거가 있는가'.

표: 머리행에 주장 열(주장·Claim)과 근거 열(근거·출처·Evidence·Source)이 함께 있는 Markdown 표 (코드 블록 밖, 인용 밖).
구분 열(구분·유형·Type·Kind)이 있으면 사실·해석·가정 (VISION 의 규칙 '사실, 해석, 가정을 구분해 표기한다').
줄마다 근거 칸의 링크(`[글](경로)`·`<경로>`)를 리서치 지도와 같은 규칙으로 따라가고 (research._target — 밖·숨김은 outside),
상태를 하나 고른다 — 나쁜 것부터:
  none     근거 칸이 비었거나 '-'·'없음'·'(출처 필요)'
  missing  없는 파일이나 프로젝트 밖·숨김을 가리킨다
  text     글만 있고 따라갈 링크가 없다 (보고서 이름만 적은 것 등 — 사람이 찾아봐야 한다)
  newer    근거가 이 문서보다 나중에 바뀌었다 (1초 넘게 — 주장을 다시 볼 때)
  ok       근거가 있다. 그 가운데 확인(D236)한 md 문서는 checked
Lectern 은 읽기만 한다 — 문서도 근거도 고치지 않는다.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from . import research
from .checked import state_of as checked_state

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 500
_FENCE = re.compile(r'^\s{0,3}(`{3,}|~{3,})')
_SEP_CELL = re.compile(r'^\s*:?-{1,}:?\s*$')
_SPLIT = re.compile(r'(?<!\\)\|')
_EMPH = re.compile(r'\*\*|__|~~|`|<[^>]+>')
CLAIM_WORDS = ('주장', 'claim')   # i18n-ok — 머리행의 낱말
EVIDENCE_WORDS = ('근거', '출처', 'evidence', 'source')   # i18n-ok
KIND_WORDS = ('구분', '유형', 'type', 'kind')   # i18n-ok
KINDS = {'사실': 'fact', 'fact': 'fact', '해석': 'interp', 'interpretation': 'interp', '가정': 'assume', 'assumption': 'assume'}   # i18n-ok
EMPTY = {'', '-', '—', '–', '없음', '없다', 'none', 'n/a', '(출처 필요)', '출처 필요', '(source needed)', 'source needed', '?'}   # i18n-ok


def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|') and not s.endswith('\\|'):
        s = s[:-1]
    return [c.strip() for c in _SPLIT.split(s)]


def _plain(cell: str) -> str:
    text = research._LINK.sub(lambda m: m.group(1), cell)
    return ' '.join(_EMPH.sub('', text).replace('\\|', '|').split())


def _col(heads: list[str], words: tuple[str, ...]) -> int:
    for i, h in enumerate(heads):
        low = _plain(h).lower()
        if any(w in low for w in words):
            return i
    return -1


def _kind(cell: str) -> str:
    low = _plain(cell).lower()
    for word, code in KINDS.items():
        if low.startswith(word):
            return code
    return ''


def tables_of(lines: list[str]) -> list[dict[str, Any]]:
    """주장-근거 표 — [{line, end, claim, evidence, kind, rows:[{line, cells}]}] (줄은 1부터, kind 열이 없으면 -1)"""
    out: list[dict[str, Any]] = []
    fence = ''
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        m = _FENCE.match(line)
        if m:
            mark = m.group(1)
            if not fence:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence):
                fence = ''
            i += 1
            continue
        if fence or '|' not in line or i + 1 >= n or line.lstrip().startswith('>'):
            i += 1
            continue
        seps = _cells(lines[i + 1])
        heads = _cells(line)
        if not ('|' in lines[i + 1] and seps and all(_SEP_CELL.match(c) for c in seps) and len(heads) >= 2):
            i += 1
            continue
        claim, evidence = _col(heads, CLAIM_WORDS), _col(heads, EVIDENCE_WORDS)
        j = i + 2
        rows = []
        while j < n and '|' in lines[j] and lines[j].strip():
            if len(rows) < MAX_ROWS:
                rows.append({'line': j + 1, 'cells': _cells(lines[j])})
            j += 1
        if claim >= 0 and evidence >= 0 and claim != evidence:
            kind = _col(heads, KIND_WORDS)
            out.append({'line': i + 1, 'end': j, 'claim': claim, 'evidence': evidence, 'kind': kind if kind not in (claim, evidence) else -1, 'rows': rows})
        i = j
    return out


def _hrefs(cell: str) -> list[tuple[str, str]]:
    found = [(m.group(1), m.group(2)) for m in research._LINK.finditer(cell)]
    rest = research._LINK.sub('', cell)
    found += [(m.group(1), m.group(1)) for m in research._AUTO.finditer(rest)]
    return found


def claims_of(root: Path, rel: str) -> dict[str, Any]:
    """GET /api/claims: {path, mtime, tables:[{line, end, claim(주장 열의 차례), rows:[{line, claim, kind, state, links:[{text, path?, exists, dir, mtime, clips, checked, outside?}]}]}]}"""
    target = research.resolve_inside(root, rel)
    if target is None or not target.is_file():
        return {'path': rel, 'error': 'missing', 'tables': []}
    st = target.stat()
    if st.st_size > MAX_BYTES:
        return {'path': rel, 'error': 'big', 'tables': []}
    try:
        text = target.read_bytes().decode('utf-8', errors='replace')
    except OSError:
        return {'path': rel, 'error': 'read', 'tables': []}
    lines = text.replace('\r\n', '\n').split('\n')
    base = rel.rsplit('/', 1)[0] if '/' in rel else ''
    found = tables_of(lines)
    checked = {}
    if found:
        checked = {it['path']: it['state'] for it in checked_state(root)['items']}
    tables = []
    for tb in found:
        rows = []
        for r in tb['rows']:
            cells = r['cells']
            claim = _plain(cells[tb['claim']]) if tb['claim'] < len(cells) else ''
            ev = cells[tb['evidence']] if tb['evidence'] < len(cells) else ''
            kind = _kind(cells[tb['kind']]) if 0 <= tb['kind'] < len(cells) else ''
            links = []
            for label, href in _hrefs(ev):
                to = research._target(root, base, href)
                if to is None:   # 인터넷 주소 — 따라가지 않지만 근거는 있다
                    links.append({'text': _plain(label) or href, 'web': True})
                    continue
                to['text'] = _plain(label) or to.get('path', href)
                if to.get('path') is not None and not to.get('outside'):
                    to['checked'] = checked.get(to['path'], '')
                links.append(to)
            files = [x for x in links if not x.get('web')]
            if not links:
                state = 'none' if _plain(ev).lower() in EMPTY else 'text'
            elif any(x.get('outside') or not x.get('exists') for x in files):
                state = 'missing'
            elif any(x.get('mtime') and not x.get('dir') and x['mtime'] > st.st_mtime + 1 for x in files):
                state = 'newer'
            else:
                state = 'ok'
            if claim or ev:
                rows.append({'line': r['line'], 'claim': claim, 'kind': kind, 'state': state, 'links': links})
        tables.append({'line': tb['line'], 'end': tb['end'], 'claim': tb['claim'], 'rows': rows})
    return {'path': rel, 'mtime': st.st_mtime, 'tables': tables}
