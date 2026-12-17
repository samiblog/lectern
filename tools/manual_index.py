"""사용설명서의 AI 용 색인 (D241) — 길잡이 스킬(skills/lectern-guide)이 물음에 맞는 쪽을 고르는 표.

web/help/manual 의 차례(index.json·index.en.json)와 쪽마다의 '# 제목'·'> 한 줄 요약'·'## 절' 에서 만든다.
설명서를 고치면 다시 만든다 — tests/test_manual_index.py 가 낡았는지 본다.
  python tools/manual_index.py            색인을 다시 쓴다
  python tools/manual_index.py --check    낡았으면 1 로 끝난다 (쓰지 않음)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / 'web' / 'help' / 'manual'
OUT = ROOT / 'skills' / 'lectern-guide' / 'references' / 'manual-index.md'
NUM = re.compile(r'^(\d+(?:\.\d+)*)-')

HEAD = """# Lectern 사용설명서 색인

> 자동으로 만든 파일이다 — 고치지 않는다. Lectern 소스의 `tools/manual_index.py` 가 설명서에서 만든다.

물음에 맞는 쪽을 이 표에서 고르고, 그 쪽 파일을 설명서 폴더에서 읽는다 (폴더 찾기는 SKILL.md). 화면이 영어면 영어 파일을 읽는다.
쪽을 띄울 때는 쪽 번호와 절 이름을 쓴다 — `--manual 7.6#세-갈래` · 링크 `lectern:7.6#세-갈래`. 절 이름은 아래 '절' 의 글 그대로 써도 되고, 빈칸을 `-` 로 바꿔도 된다.

| 쪽 | 제목 | 한 줄 요약 | 절 | 파일 |
|---|---|---|---|---|
"""


def _plain(text: str) -> str:
    """머리글의 Markdown 꾸밈을 걷는다 — 화면의 글과 같게"""
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    return re.sub(r'[*`_]', '', text).strip()


def _sections(text: str) -> list[str]:
    out, fenced = [], False
    for line in text.splitlines():
        if line.startswith('```'):
            fenced = not fenced
        elif not fenced and line.startswith('## '):
            out.append(_plain(line[3:]))
    return out


def _summary(text: str) -> str:
    m = re.search(r'^>\s*(.+)$', text, re.M)
    return _plain(m.group(1)) if m else ''


def _cell(text: str) -> str:
    return text.replace('|', '\\|').replace('\n', ' ')


def build() -> str:
    ko = json.loads((MANUAL / 'index.json').read_text(encoding='utf-8'))['docs']
    en = json.loads((MANUAL / 'index.en.json').read_text(encoding='utf-8'))['docs']
    en_by_num = {m.group(1): d for d in en if (m := NUM.match(d['file']))}
    rows = []
    for d in ko:
        m = NUM.match(d['file'])
        if not m:
            continue
        num = m.group(1)
        path = MANUAL / d['file']
        text = path.read_text(encoding='utf-8') if path.is_file() else ''
        e = en_by_num.get(num)
        title = d['title'] + (f" ({e['title']})" if e else '')
        files = f"`{d['file']}`" + (f" · `{e['file']}`" if e else '')
        rows.append(f"| {num} | {_cell(title)} | {_cell(_summary(text))} | {_cell(' · '.join(_sections(text)))} | {files} |")
    return HEAD + '\n'.join(rows) + '\n'


def main(argv: list[str]) -> int:
    text = build()
    if '--check' in argv:
        now = OUT.read_text(encoding='utf-8') if OUT.is_file() else ''
        if now != text:
            print(f'낡았습니다: {OUT} — python tools/manual_index.py 로 다시 만드세요')
            return 1
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(text.encode('utf-8'))
    print(f'{OUT} ({len(text):,}자, {text.count(chr(10)) - HEAD.count(chr(10))}쪽)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
