"""0.131.0 사람 시나리오 — 분석가가 Lectern 의 Equion 탭과 터미널의 Claude 로 같은 .equion 파일에서 하루 일한다 (Equion 추가 기능 D249).

1. Lectern 을 켜 둔 채 터미널의 Claude 가 새 파일을 만든다 (가상 나라 분기 자료) — 사이드바 Equion 목록에 저절로 나온다.
2. Claude 가 소비식을 추정하고 모형(소비식 + 국민소득 항등식)을 만든다 — 펼친 파일 아래에 식·모형이 차례로 붙는다.
3. 사람이 모형 nara 를 눌러 본다. '모형' 묶음의 '시나리오' 폼 — 모형 칸은 보던 모형으로 채워져 있다. 정부지출 5% 충격.
4. '전망' 폼에서 그 시나리오로 2025Q1~2026Q4 — 결과에 표와 차트(본문과 같은 렌더러), 터미널에서 같은 일을 할 명령.
5. 결과를 '문서로 보내기… → 새 문서로' — 보고서 폴더의 새 문서에 들어가고 편집기가 열린다 (저장은 사람이).
6. Claude 가 터미널에서 소득 자료를 고친다 — 사이드바의 소비식에 '낡음'. 사람이 폼으로 다시 추정하면 '낡음' 이 걷힌다.
7. 노트북 창(1366×700) — 폼이 창 안에 들어가고 가로 스크롤이 생기지 않는다.
8. 영어 화면 — 'Overview' · 'Ask Claude' · 'Run — changes the file'.
9. 원격 모드 — remote_terminal 이 꺼져 있으면 Equion 탭이 없고 API 도 403 (켜면 쓴다 — D250, scen_132).

실제 equion 을 띄운다 (tools/edges/equion.py 와 같이 찾고, 없으면 건너뛴다)."""
import json
import os
import shutil
import subprocess
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, access_jwt, check, expect, fails, menu_click, report, serve, serve_remote, stop, until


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

base = Path(tempfile.mkdtemp(prefix='lec-scen131-'))
proj = base / '나라 분석'
(proj / '모형').mkdir(parents=True)
(proj / '보고서').mkdir()
(proj / '보고서' / '메모.md').write_text('# 메모\n\n오늘 할 일\n', encoding='utf-8')
config = base / 'config'
(config / 'addons').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
(config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': EXE, 'version': 'test', 'protocol': 1}), encoding='utf-8')
FILE = '모형/나라.equion'


def claude(*args):
    """터미널의 Claude 가 치는 명령"""
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'VIRTUAL_ENV')} | {'EQUION_WHO': 'claude', 'PYTHONIOENCODING': 'utf-8'}
    r = subprocess.run([EXE, *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=180)
    check(f'Claude: equion {" ".join(args)[:60]}', r.returncode == 0, (r.stdout + r.stderr)[-300:])


CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
OUT = f"() => {CUR}?.querySelector('.eq-out')?.innerText || ''"
INFO = f"() => {CUR}?.querySelector('.eq-run-info')?.textContent || ''"
SIDE = "() => [...document.querySelectorAll('#lec-equion-list .row')].map((r) => r.innerText.replace(/\\s+/g, ' ').trim())"


def pick(page, group, label):
    page.locator(f'.eq-view:visible .eq-group[data-group="{group}"]').click()
    menu_click(page, label)
    expect(page, f'폼: {label}', f"() => !!{CUR}?.querySelector('.eq-form [type=submit]')")


def run_form(page, what, ms=90000):
    page.locator('.eq-view:visible .eq-form [type=submit]').click()
    return expect(page, f'{what} — 끝남', lambda: any(w in page.evaluate(INFO) for w in ('고쳤습니다', '끝났습니다')),
                  lambda: page.evaluate(INFO) + ' / ' + page.evaluate(f"() => {CUR}?.querySelector('.eq-notice')?.innerText || ''"), ms=ms)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 950})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        page.click('.side-tabs [data-tab="equion"]')
        expect(page, '처음에는 파일이 없다', lambda: '없습니다' in page.inner_text('#lec-equion-info'), ms=60000)

        print('[1. 터미널의 Claude 가 새 파일을 만든다]')
        claude('new', FILE, '--example', 'macro_q', '--title', '가상 나라 거시 모형')
        expect(page, '목록에 저절로 나옴', lambda: any(FILE in r for r in page.evaluate(SIDE)), lambda: page.evaluate(SIDE), ms=15000)
        page.locator('#lec-equion-list .row.eq-file').click()
        expect(page, '파일을 누르면 개요와 펼친 목록', lambda: 'CP' in page.evaluate(OUT) and any('개요' in r for r in page.evaluate(SIDE)), ms=60000)

        print('[2. Claude 가 식과 모형을 만든다]')
        claude(FILE, 'est', 'cons', 'dlog(CP) c dlog(Y) dlog(CP(-1))')
        claude(FILE, 'model', 'nara', '--add', 'cons', '--identity', 'Y = CP + I + G + X - M + SD')
        expect(page, '펼친 목록에 식 cons 와 모형 nara', lambda: any('cons' in r for r in page.evaluate(SIDE)) and any('nara' in r for r in page.evaluate(SIDE)),
               lambda: page.evaluate(SIDE), ms=15000)

        print('[3. 모형을 보고 시나리오를 만든다]')
        page.locator('#lec-equion-list .row.eq-obj', has_text='nara').click()
        expect(page, '모형 nara 를 보여 줌', lambda: page.evaluate("() => window.__S?.pane?.eqv?.shown") == 'view:nara' and 'cons' in page.evaluate(OUT), ms=30000)
        pick(page, '모형', '시나리오')
        check('모형 칸은 보던 모형으로', page.locator('.eq-view:visible [name="a:model"]').input_value() == 'nara')
        page.fill('.eq-view:visible [name="a:name"]', 'gup')
        page.fill('.eq-view:visible [name="o:shock"]', 'G=+5%@2025Q1:2026Q4')
        run_form(page, '시나리오')
        check('결과에 시나리오 표', 'gup' in page.evaluate(OUT), page.evaluate(OUT)[:300])

        print('[4. 전망]')
        pick(page, '모형', '전망')
        check('모형 칸은 그대로 nara', page.locator('.eq-view:visible [name="a:model"]').input_value() == 'nara')
        page.fill('.eq-view:visible [name="a:start"]', '2025Q1')
        page.fill('.eq-view:visible [name="a:end"]', '2026Q4')
        page.fill('.eq-view:visible [name="o:scenario"]', 'gup')
        page.select_option('.eq-view:visible [name="o:exog_fill"]', 'growth')
        run_form(page, '전망')
        check('결과 표에 전망 시리즈', 'Y_1' in page.evaluate(OUT), page.evaluate(OUT)[:300])
        expect(page, '차트가 그려짐 (본문과 같은 렌더러)', f"() => !!{CUR}?.querySelector('.eq-out svg, .eq-out canvas')", ms=20000)
        cmd = page.evaluate(f"() => {CUR}?.querySelector('.eq-cmd')?.innerText || ''")
        check('같은 일을 할 명령 — 시나리오·채우기까지', 'forecast nara 2025Q1 2026Q4' in cmd and '--scenario gup' in cmd and '--exog-fill growth' in cmd, cmd)

        print('[5. 결과를 새 문서로]')
        page.click('.eq-view:visible .eq-bar [data-act=send]')
        menu_click(page, '새 문서로')
        expect(page, '경로를 묻는 창', lambda: page.locator('#lec-put-find').is_visible())
        box = page.locator('#lec-put-find')
        box.fill('보고서/정부지출 전망.md')
        box.press('Enter')
        expect(page, '새 문서가 생김', lambda: (proj / '보고서' / '정부지출 전망.md').exists(), ms=15000)
        expect(page, '편집기에 결과가 들어감', "() => { const cm = document.querySelector('.CodeMirror')?.CodeMirror; return !!cm && cm.getValue().includes('Y_1'); }", ms=15000)
        check('저장은 사람이 — 파일에는 아직 결과가 없다', 'Y_1' not in (proj / '보고서' / '정부지출 전망.md').read_text(encoding='utf-8'))
        page.keyboard.press('Control+s')
        expect(page, 'Ctrl+S 로 저장', lambda: 'Y_1' in (proj / '보고서' / '정부지출 전망.md').read_text(encoding='utf-8'), ms=10000)

        print('[6. 자료가 바뀌면 낡음 → 다시 추정]')
        claude(FILE, 'genr', 'Y = Y * 1.01')
        expect(page, '사이드바의 cons 에 낡음', lambda: any('cons' in r and '낡음' in r for r in page.evaluate(SIDE)), lambda: page.evaluate(SIDE), ms=20000)
        page.locator('#lec-equion-list .row.eq-obj', has_text='cons').click()
        expect(page, '식 cons 화면', lambda: page.evaluate("() => window.__S?.pane?.eqv?.shown") == 'view:cons', ms=30000)
        pick(page, '추정', '식 추정')
        page.fill('.eq-view:visible [name="a:name"]', 'cons')
        page.fill('.eq-view:visible [name="a:spec"]', 'dlog(CP) c dlog(Y) dlog(CP(-1))')
        run_form(page, '다시 추정')
        expect(page, '낡음이 걷힘', lambda: not any('cons' in r and '낡음' in r for r in page.evaluate(SIDE)), lambda: page.evaluate(SIDE), ms=10000)

        print('[7. 노트북 창]')
        page.set_viewport_size({'width': 1366, 'height': 700})
        page.wait_for_timeout(300)
        wide = page.evaluate(f"() => {{ const v = {CUR}; const s = v.closest('.scroller') || v.parentElement; return [s.scrollWidth, s.clientWidth]; }}")
        check('가로 스크롤 없음', wide[0] <= wide[1] + 1, wide)
        btn = page.locator('.eq-view:visible .eq-form [type=submit]').bounding_box()
        check('실행 단추가 창 가로 안에', btn is not None and btn['x'] + btn['width'] <= 1366, btn)
        check('화면 오류 없음', not errors, errors)
        b.close()

    print('[8. 영어 화면]')
    stop(server, base / 'none')
    cfg = json.loads((config / 'config.json').read_text(encoding='utf-8'))
    (config / 'config.json').write_text(json.dumps(cfg | {'language': 'en'}), encoding='utf-8')
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 900})
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.click('.side-tabs [data-tab="equion"]')
        page.wait_for_selector('#lec-equion-list .row.eq-file', timeout=60000)
        page.locator('#lec-equion-list .row.eq-file').click()
        page.wait_for_selector('.eq-view .eq-out table', timeout=60000)
        bar = page.inner_text('.eq-view:visible .eq-bar')
        check('영어 단추 — Overview · Ask Claude', 'Overview' in bar and 'Ask Claude' in bar, bar)
        page.locator('.eq-view:visible .eq-group').nth(2).click()
        page.locator('#lec-menu button[data-i="0"]').click()
        expect(page, '고치는 실행은 Run — changes the file', lambda: 'Run — changes the file' in page.inner_text('.eq-view:visible .eq-form [type=submit]'))
        check('사이드바 거르기 칸 영어', page.get_attribute('#lec-equion-filter', 'placeholder') == 'Filter Equion files')
        b.close()
    stop(server, base / 'none')
    (config / 'config.json').write_text(json.dumps(cfg), encoding='utf-8')

    print('[9. 원격 모드]')
    server, url, port = serve_remote(proj, config, {'remote_users': ['me@example.com'], 'remote_roots': [str(base)], 'restore_last': False})
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt('me@example.com')})
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.wait_for_timeout(500)
        check('Equion 탭이 없다', not page.locator('.side-tabs [data-tab="equion"]').is_visible())
        st = page.evaluate("() => fetch('/api/equion/status').then(async (r) => r.status === 200 ? (await r.json()).registered : r.status)")
        check('status 는 등록 없음이거나 막힘', st in (False, 403), st)
        code = page.evaluate("() => import('/static/js/store.js').then((m) => fetch('/api/equion/call', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ p: m.S.tab.id, op: 'list', args: {} }) }).then((r) => r.status))")
        check('API 는 403', code == 403, code)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
