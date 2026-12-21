"""AI 에게 사용법 묻기 (D241) — 길잡이 스킬 lectern-guide · 설명서 색인 · --manual · 셸에 알리는 값 · 기능 권하기 설정"""
from __future__ import annotations

import json
import re
import sys
import uuid
from pathlib import Path

import pytest

import app
from lectern import aistatus, instance, terminal
from lectern.config import DEFAULTS, value_ok

ROOT = Path(__file__).resolve().parent.parent
GUIDE = ROOT / 'skills' / 'lectern-guide'
MANUAL = ROOT / 'web' / 'help' / 'manual'
sys.path.insert(0, str(ROOT / 'tools'))
import manual_index  # noqa: E402


def test_manual_index_is_fresh():
    """설명서를 고치면 색인도 다시 — python tools/manual_index.py"""
    assert manual_index.OUT.read_text(encoding='utf-8') == manual_index.build(), '낡은 색인: python tools/manual_index.py'


def test_manual_index_has_every_page():
    text = manual_index.OUT.read_text(encoding='utf-8')
    for d in json.loads((MANUAL / 'index.json').read_text(encoding='utf-8'))['docs']:
        assert f"`{d['file']}`" in text, d['file']


def test_guide_skill_is_complete():
    """스킬 머리(이름·설명)와 references 의 세 파일. 다른 스킬과 함께 설치된다 (설정 창 'Lectern 스킬')"""
    text = (GUIDE / 'SKILL.md').read_text(encoding='utf-8')
    assert text.startswith('---\nname: lectern-guide\ndescription: ')
    for ref in re.findall(r'references/([\w-]+\.md)', text):
        assert (GUIDE / 'references' / ref).is_file(), ref
    assert {'manual-index.md', 'concepts.md', 'situations.md'} <= {p.name for p in (GUIDE / 'references').iterdir()}
    assert 'lectern-guide' in aistatus.LECTERN_SKILLS
    assert 'lectern-guide' in (ROOT / 'web' / 'js' / 'aisetup.js').read_text(encoding='utf-8')
    assert '`lectern-guide`' in (ROOT / 'skills' / 'README.md').read_text(encoding='utf-8')


def _pages() -> dict[str, str]:
    """쪽 번호 → 그 쪽의 글 (한국어 판)"""
    out = {}
    for d in json.loads((MANUAL / 'index.json').read_text(encoding='utf-8'))['docs']:
        m = manual_index.NUM.match(d['file'])
        if m:
            out[m.group(1)] = (MANUAL / d['file']).read_text(encoding='utf-8')
    return out


def _slug(head: str) -> str:
    """markdown.js 의 slugify 와 같은 규칙 (GitHub — 글자·숫자·빈칸·- 만 남기고 빈칸을 -)"""
    head = re.sub(r'[*`_]', '', re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', head)).strip().lower()
    return re.sub(r'\s', '-', re.sub(r'[^\w\s-]', '', head))


def test_guide_links_point_to_real_pages_and_sections():
    """스킬과 문서 규칙 요약이 다는 lectern:쪽#절 링크 — 쪽이 있고 절이 그 쪽의 제목이다 (틀리면 쪽 맨 위가 열린다)"""
    pages = _pages()
    files = [*GUIDE.rglob('*.md'), ROOT / 'web' / 'help' / 'writing.md', ROOT / 'samples' / 'CLAUDE.md']
    seen = 0
    for f in files:
        if f.name == 'manual-index.md':
            continue
        for num, anchor in re.findall(r'(?:lectern:|--manual \')(\d+(?:\.\d+)*)(?:#([^\s)\'`]+))?', f.read_text(encoding='utf-8')):
            seen += 1
            assert num in pages, (f.name, num)
            if anchor:
                heads = [_slug(h) for h in re.findall(r'^#{2,3} (.+)$', pages[num], re.M)]
                assert anchor in heads, (f.name, num, anchor)
    assert seen >= 4


def test_guide_tables_name_real_pages():
    """개념 지도·상황표의 '쪽' 열 — 설명서에 있는 쪽 번호만"""
    pages = _pages()
    for name in ('concepts.md', 'situations.md'):
        for line in (GUIDE / 'references' / name).read_text(encoding='utf-8').splitlines():
            if not line.startswith('| ') or line.startswith('|---'):
                continue
            last = line.rstrip(' |').rsplit('|', 1)[-1]
            for num in re.findall(r'\b\d+(?:\.\d+)*\b', last):
                assert num in pages, (name, line)


def test_summary_carries_the_suggest_line():
    """문서 규칙 요약 6 부터 (D241): 기능 권하기 줄 — 설정 '기능 권하기' 를 끄면 요청 글이 이 줄을 빼게 한다 (7 — D254 — 에도 그대로)"""
    assert aistatus.SUMMARY_NOW >= 6
    for name, word in (('writing.md', '기능 권하기:'), ('writing.en.md', 'Suggesting features:')):
        summary = (ROOT / 'web' / 'help' / name).read_text(encoding='utf-8').rsplit('```markdown', 1)[1]
        assert word in summary and 'lectern-guide' in summary, name


def test_suggest_setting():
    assert DEFAULTS['ai_suggest'] is True
    assert value_ok('ai_suggest', False) and not value_ok('ai_suggest', 'off')


def test_manual_argument():
    assert app.parse_args(['--manual', '7.6#세-갈래']).manual == '7.6#세-갈래'
    assert app.parse_args([]).manual is None
    ok = instance.MANUAL_AT.fullmatch
    assert ok('7') and ok('7.6') and ok('11.3#증상마다-할-일') and ok('7.6#세 갈래')
    assert not ok('') and not ok('7.6#') and not ok(r'C:\x.md') and not ok('../7.6') and not ok('7.6#a\nb') and not ok('7.6#' + 'a' * 121)


def test_manual_from_a_remote_terminal_opens_nothing(monkeypatch, capsys):
    """원격 모드의 터미널(LECTERN_MODE=remote)에서 부른 --manual 은 집 PC 에 창을 띄우지도, 떠 있는 창에 넘기지도 않는다 —
    사람은 다른 기기에 있다. 길잡이 스킬은 환경 변수를 확인하지 않고 명령 하나만 실행하므로 앱이 막는다 (실제 Claude Code 시험에서)"""
    monkeypatch.setenv('LECTERN_MODE', 'remote')
    def no(*_a, **_k):
        raise AssertionError('창을 띄우거나 넘기면 안 된다')
    monkeypatch.setattr(instance, 'forward', no)
    monkeypatch.setattr(app, 'AppState', no)
    app.main(['--manual', '7.6#세-갈래'])
    assert 'lectern:7.6#세-갈래' in capsys.readouterr().err


def test_skill_runs_one_command_without_checking_env():
    """길잡이 스킬은 설명서를 띄울 때 환경 변수를 먼저 확인하지 않는다 — 확인하는 명령마다 사람이 허락을 누른다 (실제 Claude Code 시험에서 찾음)"""
    text = (GUIDE / 'SKILL.md').read_text(encoding='utf-8')
    section = text.split('## 설명서 띄우기', 1)[1].split('\n## ', 1)[0]
    assert "& $env:LECTERN_EXE --manual '" in section and '"$LECTERN_EXE" --manual \'' in section
    assert '환경 변수를 먼저 확인하지 않는다' in section and '되풀이하지 않는다' in section


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows 이름 있는 파이프')
def test_manual_goes_through_the_pipe():
    """--manual 은 떠 있는 Lectern 에 쪽만 넘긴다 — 폴더가 없으면 창을 앞으로 가져오지 않는다 (설명서 창이 앞으로)"""
    name = rf'\\.\pipe\Lectern-test-{uuid.uuid4().hex}'
    receiver = instance.listen(name)
    folders: list[str | None] = []
    pages: list[str] = []
    receiver.start(folders.append, pages.append)
    assert instance.forward(name, None, '7.6#세-갈래')     # 받는 쪽이 다 하고 답한다
    assert pages == ['7.6#세-갈래'] and folders == []
    assert instance.forward(name, r'C:\proj', '4.9')      # 폴더도 주면 폴더를 먼저
    assert pages[-1] == '4.9' and folders == [r'C:\proj']
    assert instance.forward(name, None, 'C:/evil.md')     # 쪽이 아니면 받지 않고 창만 앞으로
    assert folders[-1] is None and pages == ['7.6#세-갈래', '4.9']


def test_shell_gets_lectern_values(monkeypatch):
    """셸에 더해 주는 값 (D241) — PseudoConsole 에 넘기는 환경에 EXTRA_ENV 가 들어간다"""
    got = {}

    class Fake:
        def __init__(self, cmdline, cwd, env, cols, rows):
            got.update(env)
            raise RuntimeError('여기까지')

    monkeypatch.setattr(terminal, 'PseudoConsole', Fake)
    monkeypatch.setattr(terminal, 'EXTRA_ENV', {'LECTERN_DIR': r'C:\L', 'LECTERN_MODE': 'app'})
    with pytest.raises(RuntimeError):
        terminal.Session('p', str(ROOT), None, 80, 24)
    assert got['LECTERN_DIR'] == r'C:\L' and got['LECTERN_MODE'] == 'app' and 'PATH' in {k.upper() for k in got}
