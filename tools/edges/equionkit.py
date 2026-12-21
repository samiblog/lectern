"""객체 중심의 Equion 점검(equionobj · equionline · scen_137)이 함께 쓰는 것 (D255) — 실제 equion(0.12 이상) 찾기 · 등록 · 예제 파일 · 화면 읽기."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from harness import ROOT, report

NEED = (0, 12, 0)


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
    print('객체 중심의 화면 자료를 내는 equion(0.12.0 이상)이 없어 건너뜁니다 (EQUION_EXE 로 알려 주면 돈다)')
    report()
    raise SystemExit(0)


EXE = find_equion()


def eq(proj: Path, *args: str) -> str:
    """터미널에서 하듯 — equion <파일> <명령>"""
    r = subprocess.run([EXE, *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', timeout=120)
    assert r.returncode == 0, (args, r.stdout[-400:], r.stderr[-400:])
    return r.stdout


def make(prefix: str, name: str = '경제 자료', settings: dict | None = None) -> tuple[Path, Path, Path]:
    """임시 자리에 프로젝트 하나와 설정 폴더(equion 을 등록해 둔). (자리, 프로젝트, 설정)"""
    base = Path(tempfile.mkdtemp(prefix=prefix))
    proj = base / name
    proj.mkdir()
    config = base / 'config'
    (config / 'addons').mkdir(parents=True)
    (config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'work_alerts': False} | (settings or {})), encoding='utf-8')
    (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': EXE, 'version': '.'.join(map(str, version_of(EXE))),
                                                               'protocol': 2}), encoding='utf-8')
    return base, proj, config


CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
ROWS = "() => [...document.querySelectorAll('#lec-equion-list .row')].filter((r) => r.dataset.obj).map((r) => r.dataset.obj)"
PICKED = "() => [...document.querySelectorAll('#lec-equion-list .row.picked')].map((r) => r.dataset.obj)"
ACTIVE = "() => [...document.querySelectorAll('#lec-equion-list .row.active')].map((r) => r.dataset.obj)"
SECS = "() => Object.fromEntries([...document.querySelectorAll('#lec-equion-list .row.eq-sec')].map((r) => [r.dataset.sec, r.getAttribute('aria-expanded') === 'true']))"
OUT = f"() => {CUR}?.querySelector('.eq-out')?.innerText || ''"
OUT_H1 = f"() => {CUR}?.querySelector('.eq-out h1')?.innerText || ''"
TITLE = f"() => {CUR}?.querySelector('.eq-title')?.innerText || ''"
NOTICE = f"() => {{ const n = {CUR}?.querySelector('.eq-notice'); return n && !n.hidden ? n.innerText : ''; }}"
CMD = f"() => {{ const n = {CUR}?.querySelector('.eq-cmd'); return n && !n.hidden ? n.innerText : ''; }}"
FORM = f"() => {{ const n = {CUR}?.querySelector('.eq-form'); return n && !n.hidden ? n.innerText : ''; }}"
PRESSED = f"() => [...({CUR}?.querySelectorAll('.eq-verbs .on') || [])].map((b) => b.innerText)"
VERBS = f"() => [...({CUR}?.querySelectorAll('.eq-verbs button') || [])].map((b) => b.innerText)"
REV = "() => window.__S?.pane?.eqv?.revision"
LINE = "() => window.__S?.pane?.eqline?.input?.value ?? null"
GHOST = "() => window.__S?.pane?.eqline?.el.querySelector('.eq-ghost b').textContent ?? null"
HINT = "() => window.__S?.pane?.eqline?.el.querySelector('.eq-hint').innerText ?? null"
PRE = "() => window.__S?.pane?.eqline?.el.querySelector('.eq-pre').innerText ?? null"
SUGS = "() => { const p = window.__S?.pane?.eqline?.pop; return p && !p.hidden && !p.classList.contains('hist') ? [...p.querySelectorAll('.eq-sug-label')].map((x) => x.textContent) : null; }"
HIST = "() => { const p = window.__S?.pane?.eqline?.pop; return p && !p.hidden && p.classList.contains('hist') ? [...p.querySelectorAll('.eq-hist-row')].map((x) => x.dataset.cmd) : null; }"
DOCK = "() => { const d = window.__S?.pane?.eqline?.el; return !!d && d.isConnected && d.offsetHeight > 0; }"


def hook(page):
    page.evaluate("() => Promise.all([import('/static/js/store.js'), import('/static/js/equion.js')]).then(([m, e]) => { window.__S = m.S; window.__emit = m.emit; window.__pasted = []; m.on('term-paste', (x) => window.__pasted.push(x)); window.__open = e.openEquion; })")


def load(ctx, url, errors, language='ko'):
    page = ctx.new_page()
    page.set_default_timeout(10000)
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
    hook(page)
    page.locator('#lec-side-tabs button, [role=tab]', has_text='Equion').first.click()
    page.wait_for_selector('#lec-equion-list .row.eq-file', timeout=30000)
    return page


def row(page, name, path=None):
    """목록의 그 이름의 행 (path 를 주면 그 파일의)"""
    at = f'[data-eq="{path}"]' if path else ''
    return page.locator(f'#lec-equion-list .row.eq-obj{at}[data-obj="{name}"]')


def ready(page, until, name=None):
    """그 화면의 결과가 다 그려질 때까지"""
    return until(page, lambda: page.evaluate("() => window.__S?.pane?.eqv?.shown?.startsWith('view:')") and page.evaluate(OUT_H1)
                 and (name is None or page.evaluate(TITLE) == name), 30000)
