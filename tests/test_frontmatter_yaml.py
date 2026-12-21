"""AI 도구가 읽는 머리말 — 스킬(SKILL.md)과 글쓰기 스타일(출력 스타일)의 `---` 사이는 엄격한 YAML 해석기로도 읽혀야 한다.

Claude Code 는 너그럽게 읽어도 다른 도구(Codex 등)의 해석기는 따옴표 없는 값 안의 'marp: true' 같은 ': ' 에서
'mapping values are not allowed here' 로 멈춘다 (0.128.0 의 lectern-to-pptx·lectern-to-docx — 사용자 보고).
PyYAML 을 들이지 않고, 이 파일들이 쓰는 한 줄짜리 `열쇠: 값` 에 YAML 의 따옴표 없는 값 규칙을 건다.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

INDICATORS = set('-?:,[]{}#&*!|>\'"%@`')   # 따옴표 없는 값의 첫 글자로 쓸 수 없는 것


def head_problems(text: str) -> list[str]:
    """머리말에서 엄격한 YAML 로 읽히지 않을 줄을 돌려준다."""
    lines = text.replace('\r\n', '\n').split('\n')
    if not lines or lines[0] != '---' or '---' not in lines[1:]:
        return ['머리말이 --- 로 열리고 닫히지 않습니다']
    end = lines.index('---', 1)
    bad = []
    for ln in lines[1:end]:
        if not ln.strip() or ln.lstrip().startswith('#') or ln.startswith((' ', '\t')):
            continue
        m = re.fullmatch(r'([A-Za-z0-9_-]+):(?: (.*))?', ln)
        if not m:
            bad.append(ln)
            continue
        v = (m.group(2) or '').strip()
        if not v or v in ('|', '>', '|-', '>-'):
            continue
        if v[0] == '"':
            body = v[1:-1] if len(v) > 1 and v.endswith('"') else None
            if body is None or re.search(r'(?<!\\)"', body):
                bad.append(ln)
        elif v[0] == "'":
            body = v[1:-1] if len(v) > 1 and v.endswith("'") else None
            if body is None or "'" in body.replace("''", ''):
                bad.append(ln)
        elif v[0] in INDICATORS or re.search(r': |:$| #', v):
            bad.append(ln)
    return bad


def heads() -> list[Path]:
    files = sorted((ROOT / 'skills').glob('*/SKILL.md'))
    files += [p for p in sorted((ROOT / 'web' / 'help').glob('*.md'))
              if p.read_text(encoding='utf-8-sig').replace('\r\n', '\n').startswith('---\n')]
    return files


def test_there_are_heads_to_check():
    names = {p.parent.name if p.name == 'SKILL.md' else p.name for p in heads()}
    assert {'lectern-to-pptx', 'lectern-to-docx', 'pptx-to-lectern', 'lectern-guide', 'lectern-report', 'research-writing.md'} <= names


@pytest.mark.parametrize('path', heads(), ids=lambda p: str(p.relative_to(ROOT)))
def test_head_reads_as_strict_yaml(path):
    bad = head_problems(path.read_text(encoding='utf-8-sig'))
    assert not bad, f"{path.name}: 따옴표 없는 값에 ': ' · ' #' 이 있거나 첫 글자가 YAML 표시입니다 — 값을 \"…\" 로 묶습니다: {bad}"


@pytest.mark.parametrize('line, ok', [
    ('description: Lectern 슬라이드(marp: true 인 Markdown 슬라이드)를 만든다.', False),   # 0.128.0 의 오류
    ('description: "Lectern 슬라이드(marp: true 인 Markdown 슬라이드)를 만든다."', True),
    ("description: 'Lectern 사용법' 이 있으면 쓴다", False),
    ("description: 요청 글에 'Lectern 사용법' 이 있으면 쓴다", True),
    ('description: "lectern 으로"라고 하면', False),
    ('description: "안의 \\"따옴표\\" 는 거른다"', True),
    ('description: C#과 F# 도', True),
    ('description: 끝에 #해시', False),   # ' #' 뒤는 주석 — 값이 '끝에' 로 잘린다
    ('name: lectern-to-pptx', True),
])
def test_rule_catches_what_strict_yaml_refuses(line, ok):
    assert (not head_problems(f'---\n{line}\n---\n')) is ok
