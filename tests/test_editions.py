"""두 판의 경계 (D256) — 코어는 Lectern Studio 를 모르고, Lectern 판에는 분석의 흔적이 없다.

이 시험이 떨어지면: 보고서에 쓰는 기능이면 분석의 낱말 없이 코어에, 분석의 기능이면 studio/ 에 둔다. 허용 목록을 늘리기 전에 그 자리가 맞는지 먼저 본다."""
import ast
import json
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Lectern 을 쓰는 사람이 보는 글에 없어야 할 말. '분석'은 보고서의 말이기도 하다 (분석 결과·분석 메모) — 분석 공간만 막는다
WORDS = re.compile(r'equion|에퀴온|lectern studio|분석 공간|작업 파일 창|방정식 추정|객체 창|명령 줄에서 추정|analysis space|workfile', re.I)
CORE_PY = [ROOT / 'app.py', ROOT / 'skillrun.py', *sorted((ROOT / 'lectern').glob('*.py'))]
CORE_WEB = [ROOT / 'web' / 'index.html', *sorted((ROOT / 'web' / 'js').rglob('*.js')), *sorted((ROOT / 'web' / 'css').glob('*.css')),
            *sorted((ROOT / 'web' / 'themes').glob('*.css'))]


def test_core_never_imports_studio():
    bad = []
    for p in CORE_PY:
        for node in ast.walk(ast.parse(p.read_text(encoding='utf-8'))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ''] if isinstance(node, ast.ImportFrom) else []
            bad += [f'{p.name}: {n}' for n in names if n.split('.')[0] == 'studio']
    assert not bad, bad
    for p in CORE_WEB:
        assert not re.search(r'''['"(]/ext/|studio/''', p.read_text(encoding='utf-8')) or p.name == 'ext.js', p.name


def test_core_does_not_know_the_words():
    """코드·주석까지 — 코어가 Studio 를 이름으로 알면 다음 사람이 거기에 기대게 된다"""
    bad = [f'{p.relative_to(ROOT)}:{i}: {line.strip()[:100]}' for p in CORE_PY + CORE_WEB
           for i, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1) if WORDS.search(line)]
    assert not bad, '\n'.join(bad)


def test_what_people_and_ai_read_has_no_analysis():
    """설명서 · 작성 안내 · 예제 · 스킬 · 팁"""
    files = [p for folder in ('web/help', 'web/templates', 'web/layouts', 'web/data', 'samples', 'skills')
             for p in (ROOT / folder).rglob('*') if p.suffix in {'.md', '.json', '.html', '.txt', '.csv'} and '__pycache__' not in p.parts]
    assert len(files) > 100
    bad = [f'{p.relative_to(ROOT)}: {m.group(0)}' for p in files if (m := WORDS.search(p.name + '\n' + p.read_text(encoding='utf-8')))]
    assert not bad, '\n'.join(bad)


def test_core_page_has_no_slot_filled(tmp_path, monkeypatch):
    """코어로 띄운 화면: 꽂힌 스크립트도, 공간도, 분석의 경로도 없다. equion 이 이 PC 에 등록되어 있어도"""
    monkeypatch.setenv('LECTERN_CONFIG_DIR', str(tmp_path / 'config'))
    (tmp_path / 'config' / 'addons').mkdir(parents=True)
    (tmp_path / 'config' / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'exe': 'C:\\없는\\equion.exe', 'version': '0.12.0', 'protocol': 2}), encoding='utf-8')
    from lectern import extension
    from lectern.config import Config
    from lectern.server import create_app
    from lectern.state import AppState
    monkeypatch.setattr(extension, 'current', extension.Extension())
    state = AppState(Config(tmp_path / 'config' / 'config.json'))
    try:
        app = create_app(state)
        rules = {r.rule for r in app.url_map.iter_rules()}
        assert not [r for r in rules if 'equion' in r or 'studio' in r], rules
        c = app.test_client()
        page = c.get('/', headers={'Host': '127.0.0.1'}).get_data(as_text=True)
        assert 'lec-ext' not in page and '/ext/' not in page and 'id="lec-spaces"' not in page
        assert c.get('/ext/js/main.js').status_code in (403, 404)
        assert 'Lectern Studio' not in page
    finally:
        state.close()


def test_lectern_build_leaves_studio_out(monkeypatch):
    """짓는 표를 PyInstaller 없이 읽어 본다 — Lectern 에 studio 의 파일이 들어가지 않고, Studio 에는 들어간다"""
    class Fake:
        def __init__(self, *a, **k):
            seen.append((type(self).__name__, a, k))
            self.pure = self.scripts = self.binaries = self.datas = self.zipfiles = self.zipped_data = []
    info = types.ModuleType('PyInstaller.utils.win32.versioninfo')
    for n in ('FixedFileInfo', 'StringFileInfo', 'StringStruct', 'StringTable', 'VarFileInfo', 'VarStruct', 'VSVersionInfo'):
        setattr(info, n, type(n, (Fake,), {}))
    for name in ('PIL', 'win32com', 'win32com.client', 'PyInstaller', 'PyInstaller.utils', 'PyInstaller.utils.win32'):
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    monkeypatch.setitem(sys.modules, 'PyInstaller.utils.win32.versioninfo', info)

    def built(spec):
        seen.clear()
        env = {n: type(n, (Fake,), {}) for n in ('Analysis', 'PYZ', 'EXE', 'COLLECT')} | {'SPECPATH': str(spec.parent)}
        exec(compile(spec.read_text(encoding='utf-8'), str(spec), 'exec'), env)   # noqa: S102 — 저장소 안의 짓는 표
        return '\n'.join(repr(x) for x in seen).replace(repr(str(ROOT))[1:-1], '')
    seen: list = []
    lectern, studio = built(ROOT / 'lectern.spec'), built(ROOT / 'studio' / 'studio.spec')
    assert 'app.py' in lectern and 'studio' not in lectern.lower(), re.findall(r'.{60}studio.{40}', lectern)[:3]
    assert '__main__.py' in studio and 'studio/web' in studio and 'Lectern Studio' in studio


def test_both_editions_share_one_version():
    assert '__version__' not in (ROOT / 'studio' / '__init__.py').read_text(encoding='utf-8')   # 같은 커밋·같은 번호
