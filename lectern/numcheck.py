"""숫자 대조 (D238): 표 아래 '자료:' 줄이 가리키는 csv·tsv·엑셀의 값과 본문 표의 숫자를 맞춘다 — VISION 5 분석 '수치가 계산 결과인가'.

VISION 의 규칙 '수치는 AI 의 문장이 아니라 코드 실행 결과여야 한다' 를 지키게 돕는다. 결과는 문서 점검(D190)의 '숫자 대조' 묶음에 뜬다.

- 표: 코드 블록·인용 밖의 Markdown 표. 바로 아래(빈 줄을 건너) 이어지는 출처 줄 — '자료:'·'출처:'·'Source:'·'주:' 로 시작 (lineops.SOURCE 와 같은 낱말) —
  에서 자료 파일(.csv·.tsv·.xlsx·.xlsm)을 찾는다: `[글](경로)`·`<경로>`·`` `경로` ``·확장자가 붙은 낱말. 경로는 문서 폴더 기준 (`/` 는 프로젝트 맨 위).
- 값: 칸 전체가 숫자 하나인 칸만 (천 단위 쉼표, 소수, 앞의 +·−·$, 뒤의 %·%p 를 읽는다). 첫 열(이름·연도 같은 열쇠)은 보지 않는다.
  자료의 어느 칸이든 표에 보인 자릿수로 반올림해 같으면 맞다. % 는 자료가 비율(0.039)이어도 맞다.
- 알리는 것: 열의 값 가운데 일부만 자료에 있으면 없는 칸마다 (num-miss — 옮겨 적다 틀렸을 수 있다), 열의 값이 하나도 없으면 그 열을 한 번
  (num-col — 계산한 값이거나 다른 자료), 자료 파일이 없거나 읽지 못하면 (num-nofile).
Lectern 은 읽기만 한다.
"""
from __future__ import annotations

import bisect
import csv
import io
import re
from pathlib import Path
from typing import Any

from . import research, sheet
from .claims import _cells, _plain

MAX_BYTES = 2 * 1024 * 1024
MAX_DATA_BYTES = 8 * 1024 * 1024
MAX_VALUES = 200_000
DATA_EXT = ('.csv', '.tsv', '.xlsx', '.xlsm')
_FENCE = re.compile(r'^\s{0,3}(`{3,}|~{3,})')
_SEP_CELL = re.compile(r'^\s*:?-{1,}:?\s*$')
SOURCE = re.compile(r'^[\s※*·•\-]*[(\[]?\s*(?:자료|출처|원자료|원문|주|source|sources|data source|note)\s*[)\]]?\s*[:：]', re.IGNORECASE)   # i18n-ok — lineops.SOURCE 와 같게
_CODE_REF = re.compile(r'`([^`]+)`')
_BARE_REF = re.compile(r'(?<![\w/.(<\[-])((?:[\w가-힣.\-]+/)*[\w가-힣.\-]+\.(?:csv|tsv|xlsx|xlsm))\b', re.IGNORECASE)   # i18n-ok
NUM = re.compile(r'^\(?([+\-−]?)\s*[$₩€£]?\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*(%p|%)?\)?$')


def number_of(text: str) -> tuple[float, int, bool] | None:
    """칸의 글 → (값, 소수 자릿수, %인가). 숫자 하나가 아니면 None"""
    s = _plain(text).replace(' ', ' ').strip()
    m = NUM.match(s)
    if not m:
        return None
    sign, whole, frac, unit = m.groups()
    value = float(whole.replace(',', '') + ('.' + frac if frac else ''))
    if sign in ('-', '−') or (s.startswith('(') and s.endswith(')')):
        value = -value
    return value, len(frac or ''), unit == '%'


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        return data.decode('utf-16')
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('cp949', errors='replace')


def data_values(path: Path) -> list[float]:
    """자료 파일의 숫자 칸 값 (차례로 늘어놓은 것). 읽지 못하면 OSError·sheet.SheetError"""
    if path.stat().st_size > MAX_DATA_BYTES:
        raise OSError('big')
    cells: list[str] = []
    if path.suffix.lower() in ('.xlsx', '.xlsm'):
        book = sheet.Workbook(path)
        for i in range(len(book.sheets)):
            for _, row in book.read_sheet(i).get('rows', []):
                cells.extend(c for c in row if c)
                if len(cells) > MAX_VALUES:
                    break
    else:
        text = _read_text(path)
        delim = '\t' if path.suffix.lower() == '.tsv' else ','
        for row in csv.reader(io.StringIO(text), delimiter=delim):
            cells.extend(row)
            if len(cells) > MAX_VALUES:
                break
    values = []
    for c in cells[:MAX_VALUES]:
        n = number_of(c)
        if n:
            values.append(n[0] / 100 if n[2] else n[0])   # 자료의 % 는 비율로 — 표의 % 와 같은 길로 맞춘다
    values.sort()
    return values


def _near(values: list[float], x: float, tol: float) -> bool:
    i = bisect.bisect_left(values, x - tol)
    return i < len(values) and values[i] <= x + tol


def found_in(values: list[float], value: float, digits: int, percent: bool) -> bool:
    """표의 값(보인 자릿수)이 자료에 있는가 — 자료를 그 자릿수로 반올림해 같으면"""
    tol = 0.5 * 10 ** -digits + 1e-9
    if _near(values, value, tol):
        return True
    return percent and _near(values, value / 100, tol / 100)


def md_tables(lines: list[str]) -> list[dict[str, Any]]:
    """코드 블록·인용 밖의 Markdown 표 — [{line, end, heads, rows:[{line, cells}]}] (줄은 1부터, end 는 마지막 줄)"""
    out = []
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
        j = i + 2
        rows = []
        while j < n and '|' in lines[j] and lines[j].strip():
            rows.append({'line': j + 1, 'cells': _cells(lines[j])})
            j += 1
        out.append({'line': i + 1, 'end': j, 'heads': heads, 'rows': rows})
        i = j
    return out


def sources_after(lines: list[str], end: int) -> list[tuple[int, str]]:
    """표 끝(end — 1부터의 마지막 줄) 뒤의 출처 줄들 — 빈 줄을 건너 이어진 것 (주: 다음의 자료: 처럼)"""
    out = []
    k = end
    while k < len(lines) and not lines[k].strip():
        k += 1
    while k < len(lines) and lines[k].strip() and SOURCE.match(lines[k]):
        out.append((k + 1, lines[k]))
        k += 1
    return out


def refs_in(line: str) -> list[str]:
    """출처 줄의 자료 파일 경로들 (확장자가 자료인 것만, 쓴 차례)"""
    found = [m.group(2) for m in research._LINK.finditer(line)]
    rest = research._LINK.sub(' ', line)
    found += [m.group(1) for m in research._AUTO.finditer(rest)]
    rest = research._AUTO.sub(' ', rest)
    found += [m.group(1).strip() for m in _CODE_REF.finditer(rest)]
    rest = _CODE_REF.sub(' ', rest)
    found += [m.group(1) for m in _BARE_REF.finditer(rest)]
    out = []
    for f in found:
        bare = f.strip().strip('<>').split('#', 1)[0]
        if bare.lower().endswith(DATA_EXT) and bare not in out:
            out.append(bare)
    return out


def check_doc(root: Path, rel: str) -> dict[str, Any]:
    """GET /api/numcheck: {path, tables: n(대조한 표), issues:[{line, code, args}]} — code: num-miss · num-col · num-nofile"""
    target = research.resolve_inside(root, rel)
    if target is None or not target.is_file() or target.stat().st_size > MAX_BYTES:
        return {'path': rel, 'tables': 0, 'issues': []}
    lines = target.read_bytes().decode('utf-8', errors='replace').replace('\r\n', '\n').split('\n')
    base = rel.rsplit('/', 1)[0] if '/' in rel else ''
    issues: list[dict[str, Any]] = []
    cache: dict[str, list[float] | None] = {}
    checked = 0
    for tb in md_tables(lines):
        files = []
        for at, src in sources_after(lines, tb['end']):
            for href in refs_in(src):
                to = research._target(root, base, href)
                if to is None:
                    continue
                if to.get('outside') or not to.get('exists') or to.get('dir'):
                    issues.append({'line': at, 'code': 'num-nofile', 'args': {'file': to.get('path') or href}})
                    continue
                if to['path'] not in cache:
                    try:
                        cache[to['path']] = data_values(research.resolve_inside(root, to['path']))
                    except (OSError, sheet.SheetError, csv.Error, UnicodeError):
                        cache[to['path']] = None
                if cache[to['path']] is None:
                    issues.append({'line': at, 'code': 'num-nofile', 'args': {'file': to['path']}})
                else:
                    files.append(to['path'])
        if not files:
            continue
        values = sorted(v for f in files for v in cache[f] or [])
        if not values:
            continue
        checked += 1
        name = ', '.join(files)
        for col in range(1, len(tb['heads'])):
            cells = []
            for r in tb['rows']:
                if col < len(r['cells']):
                    n = number_of(r['cells'][col])
                    if n:
                        cells.append((r['line'], r['cells'][col], n))
            if not cells:
                continue
            missing = [(line, text) for line, text, n in cells if not found_in(values, *n)]
            head = _plain(tb['heads'][col]) or str(col + 1)
            if len(missing) == len(cells):
                issues.append({'line': tb['line'], 'code': 'num-col', 'args': {'col': head, 'file': name}})
            else:
                issues.extend({'line': line, 'code': 'num-miss', 'args': {'value': _plain(text), 'col': head, 'file': name}} for line, text in missing)
    issues.sort(key=lambda x: x['line'])
    return {'path': rel, 'tables': checked, 'issues': issues}
