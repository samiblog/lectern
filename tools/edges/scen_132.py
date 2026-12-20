"""0.132.0 사람 시나리오 — 출장 간 분석가가 다른 기기의 브라우저에서 집 PC 의 원격 Lectern 으로 Equion 파일을 이어 본다 (원격 모드의 Equion D250).

1. 원격 터미널을 켜기 전 — 원격 화면에 Equion 탭이 없고, 요청을 보내도 remote_terminal 을 알리며 막는다.
2. 집 PC 의 원격 설정에서 remote_terminal 을 켜고 원격 모드를 다시 띄운다 — 사이드바에 Equion 탭, 집 PC 의 Claude 가 만들어 둔 파일이 목록에.
3. 파일을 열어 개요를 보고, 폼으로 식을 추정한다 — 결과 표와 같은 일을 할 명령 한 줄 (계산은 집 PC 의 equion).
4. 'Claude 에게 맡기기' — 원격 터미널로 요청 글이 들어간다 (Enter 없이).
5. 집 PC 터미널의 Claude 가 같은 파일에 메모를 더한다 — 원격 화면의 사이드바에 메모가 나오고 고친 차례가 올라간다.
6. 프로젝트 밖 경로는 원격에서도 막는다.
7. 태블릿 창(1024×700) — 가로 스크롤 없이 폼과 실행 단추가 창 안에.

실제 equion 을 띄운다 (tools/edges/equion.py 와 같이 찾고, 없으면 건너뛴다)."""
import json
import os
import shutil
import subprocess
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, access_jwt, check, expect, fails, menu_click, report, serve_remote, stop


def find_equion() -> str | None:
    for c in (os.environ.get('EQUION_EXE'), shutil.which('equion'), str(ROOT.parent / 'equion' / '.venv' / 'Scripts' / 'equion.exe')):
        if c and Path(c).is_file():
            return str(Path(c).resolve())
    return None


EXE = find_equion()
if EXE is None:
    print('equion 이 없어 건너뜁니다 (EQUION_EXE 로 실행 파일을 알려 주면 돈다)')
    report()
    raise SystemExit(0)

base = Path(tempfile.mkdtemp(prefix='lec-scen132-'))
roots = base / 'works'
proj = roots / '나라 분석'
(proj / '모형').mkdir(parents=True)
(proj / '메모.md').write_text('# 메모\n\n출장 중 볼 것\n', encoding='utf-8')
config = base / 'config'
(config / 'addons').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
(config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': EXE, 'version': 'test', 'protocol': 1}), encoding='utf-8')
FILE = '모형/나라.equion'
USER = 'me@example.com'
SETTINGS = {'remote_users': [USER], 'remote_roots': [str(roots)], 'restore_last': False}

CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
OUT = f"() => {CUR}?.querySelector('.eq-out')?.innerText || ''"
INFO = f"() => {CUR}?.querySelector('.eq-run-info')?.textContent || ''"
SIDE = "() => [...document.querySelectorAll('#lec-equion-list .row')].map((r) => r.innerText.replace(/\\s+/g, ' ').trim())"
CALL = """([op, args]) => Promise.all([import('/static/js/store.js'), import('/static/js/api.js')]).then(([m, a]) => fetch('/api/equion/call', { method: 'POST',
  headers: { 'Content-Type': 'application/json', 'X-Token': a.apiToken() }, body: JSON.stringify({ p: m.S.tab.id, op, args }) }).then(async (r) => [r.status, await r.json()]))"""   # 화면이 보내는 것처럼 페이지 토큰과 함께


def claude(*args):
    """집 PC 터미널의 Claude 가 치는 명령"""
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'VIRTUAL_ENV')} | {'EQUION_WHO': 'claude', 'PYTHONIOENCODING': 'utf-8'}
    r = subprocess.run([EXE, *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=180)
    check(f'Claude: equion {" ".join(args)[:60]}', r.returncode == 0, (r.stdout + r.stderr)[-300:])


def open_remote(p):
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1400, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
    page = ctx.new_page()
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")
    return b, page


print('[0. 집 PC 의 Claude 가 파일을 만들어 둔다]')
claude('new', FILE, '--example', 'macro_q', '--title', '가상 나라 거시 모형')

server, url, port = serve_remote(proj, config, SETTINGS)
try:
    with sync_playwright() as p:
        print('[1. 원격 터미널을 켜기 전]')
        b, page = open_remote(p)
        page.wait_for_timeout(800)
        check('Equion 탭이 없다', not page.locator('.side-tabs [data-tab="equion"]').is_visible())
        code, body = page.evaluate(CALL, ['list', {}])
        check('요청은 403 — remote_terminal 을 알림', code == 403 and 'remote_terminal' in body.get('error', ''), [code, body])
        b.close()
    stop(server, base / 'none')

    print('[2. remote_terminal 을 켜고 원격 모드를 다시 띄움]')
    server, url, port = serve_remote(proj, config, SETTINGS | {'remote_terminal': True})
    with sync_playwright() as p:
        b, page = open_remote(p)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        tabbtn = page.locator('.side-tabs [data-tab="equion"]')
        expect(page, '사이드바에 Equion 탭', lambda: tabbtn.is_visible(), ms=20000)
        tabbtn.click()
        expect(page, '집 PC 에서 만든 파일이 목록에', lambda: any(FILE in r for r in page.evaluate(SIDE)), lambda: page.evaluate(SIDE), ms=60000)

        print('[3. 파일을 열고 폼으로 추정]')
        page.locator('#lec-equion-list .row.eq-file').click()
        expect(page, '개요에 시리즈 표', lambda: 'CP' in page.evaluate(OUT), lambda: page.evaluate(OUT)[:200], ms=60000)
        page.locator('.eq-view:visible .eq-group[data-group="추정"]').click()
        menu_click(page, '식 추정')
        expect(page, '추정 폼', f"() => !!{CUR}?.querySelector('.eq-form [name=\"a:spec\"]')")
        page.fill('.eq-view:visible [name="a:name"]', 'cons')
        page.fill('.eq-view:visible [name="a:spec"]', 'dlog(CP) c dlog(Y) dlog(CP(-1))')
        page.locator('.eq-view:visible .eq-form [type=submit]').click()
        expect(page, '고쳤다고', lambda: '고쳤습니다' in page.evaluate(INFO), lambda: page.evaluate(INFO), ms=90000)
        expect(page, '추정 결과 표', lambda: 'dlog(Y)' in page.evaluate(OUT) and page.evaluate(f"() => !!{CUR}?.querySelector('.eq-out table')"), ms=20000)
        cmd = page.evaluate(f"() => {CUR}?.querySelector('.eq-cmd')?.innerText || ''")
        check('같은 일을 할 명령 한 줄', f'equion {FILE} est cons' in cmd, cmd)
        doc = json.loads((proj / FILE).read_text(encoding='utf-8'))
        check('집 PC 의 파일에 식이 들어감', 'cons' in json.dumps(doc.get('objects', {}), ensure_ascii=False).lower())

        print('[4. Claude 에게 맡기기 — 원격 터미널로]')
        page.locator('.eq-view:visible .eq-bar [data-act=ai]').click()
        pasted = page.evaluate('() => window.__pasted')
        check('요청 글이 터미널로 (Enter 없이)', bool(pasted) and f'@{FILE}' in pasted[-1] and not pasted[-1].endswith('\n'), pasted)

        print('[5. 집 PC 의 Claude 가 같은 파일을 고침]')
        rev0 = page.evaluate("() => window.__S?.pane?.eqv?.revision ?? 0")
        claude(FILE, 'memo', 'trip', '출장 중 원격으로 확인함')
        expect(page, '사이드바에 메모 trip', lambda: any('trip' in r for r in page.evaluate(SIDE)), lambda: page.evaluate(SIDE), ms=20000)
        expect(page, '화면이 바뀐 것을 알아챔', lambda: (page.evaluate("() => window.__S?.pane?.eqv?.revision ?? 0") > rev0)
               or '바뀌었습니다' in page.evaluate(f"() => {CUR}?.querySelector('.eq-notice')?.innerText || ''"), ms=20000)

        print('[6. 프로젝트 밖 경로]')
        code, body = page.evaluate(CALL, ['outline', {'path': '../밖.equion'}])
        check('밖 경로는 403', code == 403 and body.get('code') == 'equion_denied', [code, body])

        print('[7. 태블릿 창]')
        page.set_viewport_size({'width': 1024, 'height': 700})
        page.wait_for_timeout(400)
        wide = page.evaluate(f"() => {{ const v = {CUR}; const s = v.closest('.scroller') || v.parentElement; return [s.scrollWidth, s.clientWidth]; }}")
        check('가로 스크롤 없음', wide[0] <= wide[1] + 1, wide)
        btn = page.locator('.eq-view:visible .eq-form [type=submit]').bounding_box()
        check('실행 단추가 창 가로 안에', btn is not None and btn['x'] + btn['width'] <= 1024, btn)
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
