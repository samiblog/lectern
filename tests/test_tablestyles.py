"""표 스타일 (D267) — 번호와 이름이 화면(web/js/tablemarks.js)·설정·Word 스킬·사용설명서·작성 안내에서 같은지, Word 의 표가 그 모양인지."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from lectern import config

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / 'skills' / 'lectern-to-docx' / 'scripts'
HELP = ROOT / 'web' / 'help'
T = '| 용도 | 2025 | 2026 |\n|---|---|---|\n| 전력망 | 412 | 438 |\n| 건설 | 388 | 371 |\n| 합계 | 800 | 809 |\n'


def names() -> list[tuple[str, str, str]]:
    js = (ROOT / 'web' / 'js' / 'tablemarks.js').read_text(encoding='utf-8')
    body = js[js.index('TABLE_NAMES = ['):js.index('];', js.index('TABLE_NAMES = ['))]
    return re.findall(r"\['([\w-]*)', '([^']+)', '([^']+)'\]", body)


def rows(path: Path) -> list[tuple[int, str]]:
    return [(int(n), label.strip()) for n, label in re.findall(r'^\| (\d+) \| ([^|]+) \|', path.read_text(encoding='utf-8'), re.M)]


def test_names_agree_everywhere():
    all_names = names()
    assert len(all_names) == config.TABLE_STYLES == 10
    ko, en = [x[1] for x in all_names], [x[2] for x in all_names]
    sys.path.insert(0, str(SKILL))
    try:
        sys.modules.pop('lectern_md', None)
        import lectern_md
        assert list(lectern_md.TABLE_NAMES) == list(zip(ko, en))
    finally:
        sys.path.remove(str(SKILL))
        sys.modules.pop('lectern_md', None)
    assert rows(HELP / 'manual' / '3.14-표-스타일.md') == list(enumerate(ko, 1))
    assert rows(HELP / 'manual' / '3.14-table-styles.en.md') == list(enumerate(en, 1))
    words = json.loads(re.search(r'^export .*?(\{$.*^\})', (ROOT / 'web' / 'js' / 'lang' / 'en.js').read_text(encoding='utf-8'), re.S | re.M)[1])
    assert [words[k] for k in ko] == en
    for name, labels in (('writing.md', ko), ('writing.en.md', en)):
        text = (HELP / name).read_text(encoding='utf-8')
        assert all(f'{i} {x}' in text for i, x in enumerate(labels, 1)), name


def test_every_style_has_a_look():
    css = (ROOT / 'web' / 'themes' / 'base.css').read_text(encoding='utf-8')
    ink = (ROOT / 'web' / 'themes' / 'print.css').read_text(encoding='utf-8')
    for key, name, _ in names()[1:]:
        assert f'lec-ts-{key}' in css, name
    assert 'lec-ts' in ink


def test_sample_document_draws_all():
    text = (ROOT / 'samples' / 'guide' / '도해-스타일-예제' / '표-스타일-견본.md').read_text(encoding='utf-8')
    assert [(int(n), x) for n, x in re.findall(r'^<!-- 표: 스타일 (\d+) (.+?) -->$', text, re.M)] == [(i, x[1]) for i, x in enumerate(names(), 1)]
    js = (ROOT / 'web' / 'js' / 'tablestyles.js').read_text(encoding='utf-8')
    assert '표-스타일-견본.md' in js   # 설정과 고르기 창의 '견본' 이 여는 문서


def tables(tmp_path, md: str, *args: str) -> list[str]:
    src, out = tmp_path / 'a.md', tmp_path / 'a.docx'
    src.write_text(md, encoding='utf-8')
    done = subprocess.run([sys.executable, str(SKILL / 'build_docx.py'), str(src), '--out', str(out), *args], capture_output=True, text=True, encoding='utf-8')
    assert done.returncode == 0, done.stderr
    xml = zipfile.ZipFile(out).read('word/document.xml').decode('utf-8')
    assert '```' in md or '스타일' not in re.sub('<[^>]+>', '', xml)   # 표시 글은 나오지 않는다 (코드 속의 예시는 글이다)
    return re.findall(r'<w:tbl>.*?</w:tbl>', xml, re.S)


def shape(tbl: str) -> tuple:
    trs = re.findall(r'<w:tr\b.*?</w:tr>', tbl, re.S)
    fill = [tuple(sorted(set(re.findall(r'w:fill="(\w+)"', x)))) for x in trs]
    return (tuple(fill), re.sub(r'\s+', '', (re.search(r'<w:tblBorders>.*?</w:tblBorders>', tbl, re.S) or [''])[0]), tuple('<w:b/>' in x for x in trs), tuple(sorted(set(re.findall(r'<w:sz w:val="(\d+)"', tbl)))), (re.search(r'<w:tblCellMar>.*?</w:tblCellMar>', tbl, re.S) or [''])[0])


def test_word_tables_differ_by_number(tmp_path):
    md = '# 가\n\n' + '\n'.join(f'<!-- 표: 스타일 {i} -->\n{T}' for i in range(1, 11))
    got = [shape(x) for x in tables(tmp_path, md)]
    assert len(got) == 10 and len(set(got)) == 10


@pytest.mark.parametrize('md, args, same_as', [
    (f'# 가\n\n<!-- 모든 표: 스타일 6 -->\n\n{T}', [], 6),                                   # 문서의 줄
    (f'# 가\n\n<!-- 모든 표: 스타일 6 -->\n\n<!-- 표: 스타일 3 -->\n\n표 1. 나\n\n{T}', [], 3),   # 표의 줄이 먼저, 캡션 위에서도
    (f'# 가\n\n<!-- table: style Dark header -->\n{T}', [], 4),                              # 영어 이름
    (f'# 가\n\n{T}', ['--table-style', '5'], 5),                                              # 설정
    (f'# 가\n\n<!-- 표: 스타일 77 -->\n{T}', ['--table-style', '5'], 5),                      # 틀린 번호
    (f'# 가\n\n```\n<!-- 모든 표: 스타일 6 -->\n```\n\n{T}', [], 1),                          # 코드 속의 예시
])
def test_word_reads_the_same_marks(tmp_path, md, args, same_as):
    want = shape(tables(tmp_path, f'# 가\n\n<!-- 표: 스타일 {same_as} -->\n{T}')[0])
    assert shape(tables(tmp_path, md, *args)[0]) == want
