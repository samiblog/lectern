"""분석 공간 점검의 공통 부분 — 실제 equion(0.14.1 이상) 찾기 · 등록 · 예제 파일 · Studio 를 띄우고 화면을 읽는 법.

studio/edges/ 의 묶음은 이 파일을 맨 먼저 불러온다. tools/edges/harness.py 를 함께 쓰고, 서버는 Studio 판으로 뜬다 (harness 의 EDITION).
"""
import atexit
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'edges'))

from harness import ROOT, check, report, until  # noqa: E402

NEED = (0, 14, 1)
os.environ['EQUION_UNDO_DIR'] = str(Path(tempfile.gettempdir()) / f'lec-equion-undo-{os.getpid()}')   # 되돌리기의 앞 상태(S8)를 사용자의 것과 섞지 않는다 — 앱이 띄우는 equion 도 물려받는다
atexit.register(shutil.rmtree, os.environ['EQUION_UNDO_DIR'], ignore_errors=True)


def version_of(exe: str) -> tuple[int, ...]:
    try:
        out = subprocess.run([exe, '--version'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout
        return tuple(int(x) for x in re.search(r'(\d+)\.(\d+)\.(\d+)', out).groups())
    except Exception:  # noqa: BLE001 — 판을 모르면 쓰지 않는다
        return ()


def find_equion() -> str:
    """EQUION_EXE → 옆 저장소의 .venv → PATH 차례로. 없으면 건너뛴다 (까닭을 찍고 끝낸다)"""
    for c in (os.environ.get('EQUION_EXE'), str(ROOT.parent / 'equion' / '.venv' / 'Scripts' / 'equion.exe'), shutil.which('equion')):
        if c and Path(c).is_file() and version_of(c) >= NEED:
            return str(Path(c).resolve())
    print('equion(0.14.1 이상)이 없어 건너뜁니다 (EQUION_EXE 로 알려 주면 돈다)')
    report()
    raise SystemExit(0)


EXE = find_equion()


def eq(proj: Path, *args: str) -> str:
    """터미널에서 하듯 — equion <파일> <명령>"""
    env = {k: v for k, v in os.environ.items() if not k.startswith('CLAUDE') and k not in ('PYTHONPATH', 'VIRTUAL_ENV', 'EQUION_WHO')}   # 점검을 Claude 가 돌려도 사람이 친 것으로
    r = subprocess.run([EXE, *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    assert r.returncode == 0, (args, r.stdout[-400:], r.stderr[-400:])
    return r.stdout


def example(proj: Path, name: str = '소비.equion', extra: tuple = ()) -> str:
    """예제 자료로 만든 작업 파일 하나 (터미널에서 만든 것처럼). extra: 이어서 할 명령들 [('ls', '이름', …), …]"""
    eq(proj, 'new', name, '--example', 'macro_q')
    for cmd in extra:
        eq(proj, name, *cmd)
    return name


def wide(proj: Path, base: Path, name: str = '세계.equion') -> list[str]:
    """변수가 124개인 작업 파일 — 나라 여덟의 지표 열다섯과 긴 이름 넷 (분기 60개). 변수 이름들을 준다"""
    names = [c + x for c in ('KOR', 'USA', 'CHN', 'JPN', 'DEU', 'FRA', 'GBR', 'IND')
             for x in ('Y', 'CP', 'I', 'G', 'X', 'M', 'PI', 'R', 'ER', 'U', 'WAGE', 'POP', 'M2', 'GDPR', 'OILDEM')] + ['WTI', 'BRENT', 'STEELDEMAND', 'WORLD_TRADE_IDX']
    rows = ['date,' + ','.join(names)]
    for i in range(60):
        rows.append(f'{2010 + i // 4}Q{i % 4 + 1},' + ','.join(f'{100 + k + i * (1 + k % 5) / 10 + 3 * math.sin(i * (k + 1) / 7):.3f}' for k in range(len(names))))
    (base / '자료.csv').write_text('\n'.join(rows), encoding='utf-8')
    eq(proj, 'new', name, '--data', str(base / '자료.csv'))
    return names


def make(prefix: str, name: str = '경제 자료', settings: dict | None = None, register: bool = True) -> tuple[Path, Path, Path]:
    """임시 자리에 프로젝트 하나와 설정 폴더(equion 을 등록해 둔). (자리, 프로젝트, 설정)"""
    base = Path(tempfile.mkdtemp(prefix=prefix))
    proj = base / name
    proj.mkdir()
    config = base / 'config'
    (config / 'addons').mkdir(parents=True)
    (config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False} | (settings or {})), encoding='utf-8')
    if register:
        (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': EXE, 'version': '.'.join(map(str, version_of(EXE))),
                                                                   'protocol': 3}), encoding='utf-8')
    return base, proj, config


def claude(proj: Path, *args: str) -> str:
    """터미널의 Claude 가 치는 것처럼 — 기록에 claude 로 남는다"""
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'VIRTUAL_ENV')} | {'EQUION_WHO': 'claude', 'PYTHONIOENCODING': 'utf-8'}
    r = subprocess.run([EXE, *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    check(f'Claude: equion {" ".join(args)[:70]}', r.returncode == 0, (r.stdout + r.stderr)[-300:])
    return r.stdout


# 화면 읽기 — page.evaluate 에 그대로
WIN = "document.querySelector('.st-win:not([hidden])')"
TITLE = f"() => {WIN}?.querySelector('.eq-title')?.textContent || ''"
OUT = f"() => {WIN}?.querySelector('.eq-out')?.innerText || ''"
CMD = f"() => {{ const c = {WIN}?.querySelector('.eq-cmd'); return c && !c.hidden ? c.innerText : ''; }}"
INFO = f"() => {WIN}?.querySelector('.eq-run-info')?.textContent || ''"
NOTICE = f"() => {{ const n = {WIN}?.querySelector('.eq-notice'); return n && !n.hidden ? n.textContent : ''; }}"
FORM = f"() => {{ const f = {WIN}?.querySelector('.eq-form'); return f && !f.hidden ? f.innerText : ''; }}"
VERBS = f"() => [...({WIN}?.querySelectorAll('.eq-verbs button:not(.eq-over-btn)') || [])].map((b) => b.lastChild.textContent)"
PRESSED = f"() => [...({WIN}?.querySelectorAll('.eq-verbs button[aria-pressed=true]') || [])].map((b) => b.lastChild.textContent)"
TABS = "() => [...document.querySelectorAll('.st-tab')].map((x) => x.querySelector('[role=tab] span').firstChild.textContent)"
ACTIVE = "() => document.querySelector('.st-tab.active [role=tab] span')?.firstChild.textContent || ''"
ROWS = "() => [...document.querySelectorAll('.st-list .row')].filter((r) => r.dataset.obj).map((r) => r.dataset.obj)"
PICKED = "() => [...document.querySelectorAll('.st-list .row.picked')].map((r) => r.dataset.obj || r.dataset.eq)"
SECS = "() => Object.fromEntries([...document.querySelectorAll('.st-list .row.st-sec')].map((r) => [r.dataset.sec, r.getAttribute('aria-expanded') === 'true']))"
LOG = "() => [...document.querySelectorAll('.st-log-row')].map((r) => r.querySelector('code').textContent)"
WHO = "() => [...document.querySelectorAll('.st-log-row')].map((r) => [r.querySelector('.st-log-who').textContent, r.querySelector('code').textContent])"
FOCUS = "() => { const a = document.activeElement; return a?.dataset?.obj || a?.dataset?.sec || a?.dataset?.eq || a?.className || a?.id || a?.tagName || ''; }"
INPUT = '.st-dock:not([hidden]) .eq-input'
LINE = f"() => document.querySelector('{INPUT}')?.value ?? null"
GHOST = "() => document.querySelector('.st-dock .eq-ghost b')?.textContent ?? null"
HINT = "() => document.querySelector('.st-dock .eq-hint')?.innerText ?? null"
PRE = "() => document.querySelector('.st-dock .eq-pre')?.innerText ?? null"
POP = "document.querySelector('.st-dock .eq-pop:not([hidden])')"
SUGS = f"() => {{ const p = {POP}; return p && !p.classList.contains('hist') ? [...p.querySelectorAll('.eq-sug-label')].map((x) => x.textContent) : null; }}"
HIST = f"() => {{ const p = {POP}; return p?.classList.contains('hist') ? [...p.querySelectorAll('.eq-hist-row')].map((x) => x.dataset.cmd) : null; }}"
STOP = '.st-dock [data-line-act=stop]'
SPACE = "() => [document.documentElement.classList.contains('space-over'), document.documentElement.classList.contains('space-split')]"
STATE = "() => document.querySelector('.st-state')?.textContent || ''"
MENU = "() => !document.querySelector('#lec-menu').hidden"
FILES = '.st-list .row.st-file'


def hook(page) -> None:
    """__S 앱의 상태, __st 분석 공간의 그 탭 상태(engine.js 의 stateOf), __pasted 터미널로 간 요청 글, __emit 이벤트"""
    page.evaluate("""() => Promise.all([import('/static/js/store.js'), import('/ext/js/engine.js')]).then(([m, e]) => { window.__S = m.S; window.__emit = m.emit; window.__st = () => e.stateOf(m.S.tab);
      window.__pasted = []; m.on('term-paste', (x) => window.__pasted.push(typeof x === 'string' ? x : x.text)); })""")


def load(ctx, url: str, errors: list, analysis: bool = True):
    """화면을 열고, analysis 면 F9 로 분석 공간까지"""
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.goto(url)
    page.wait_for_selector('#lec-spaces', timeout=30000)
    page.wait_for_function("() => document.querySelectorAll('#lec-tree .row').length > 0", timeout=30000)
    hook(page)
    if analysis:
        page.wait_for_function("() => import('/ext/js/engine.js').then((e) => e.engineInfo().ready)", timeout=60000)
        if not page.evaluate(SPACE)[0]:
            page.locator('#lec-content').focus()
            page.keyboard.press('F9')
        page.wait_for_selector('.st-files', timeout=15000)
    return page


def row(page, name: str, path: str = ''):
    """작업 파일 창의 그 이름의 행 (path 를 주면 그 파일의)"""
    at = f'[data-eq="{path}"]' if path else ''
    return page.locator(f'.st-list .row.st-obj{at}[data-obj="{name}"]')


def ready(page, name: str | None = None, ms: int = 30000) -> bool:
    """지금 창이 다 그려질 때까지 — name 은 창 탭의 이름"""
    return until(page, lambda: page.evaluate("() => { const w = window.__st().active; return !!w && w.drawn && !w.drawing && !w.dirty && !w.running && !!w.md; }")
                 and page.evaluate(OUT) and (name is None or page.evaluate(ACTIVE) == name), ms)


def open_file(page, name: str) -> bool:
    page.locator(FILES, has_text=name).dblclick()
    return ready(page, name.removesuffix('.equion').split('/')[-1])


def open_obj(page, *names: str, path: str = '') -> bool:
    """누르기 · Ctrl+누르기로 고르고 Enter"""
    row(page, names[0], path).click()
    for n in names[1:]:
        row(page, n, path).click(modifiers=['Control'])
    row(page, names[-1], path).press('Enter')
    return ready(page, ' · '.join(names) if len(names) <= 3 else None)


def verb(page, label: str) -> None:
    """지금 창의 보기 · 할 일 단추 — 줄에 들지 않으면 '더 보기' 의 메뉴에서"""
    b = page.locator('.st-win:not([hidden]) .eq-verbs button:not(.eq-over-btn)', has_text=label).first
    b.wait_for(state='attached')
    if 'over' in (b.get_attribute('class') or '').split():
        b.locator('xpath=../button[contains(@class, "eq-over-btn")]').click()
        page.locator('#lec-menu button', has_text=label).first.click()
    else:
        b.click()


def submit(page) -> None:
    page.locator('.st-win:not([hidden]) .eq-form [type=submit]').click()


def menu_on(page, name: str, path: str = '') -> bool:
    row(page, name, path).click(button='right')
    return until(page, MENU, 10000)


def typed(page, text: str, clear: bool = True) -> None:
    """명령 줄에 친다"""
    page.locator(INPUT).focus()
    if clear:
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')
    page.keyboard.type(text, delay=12)
