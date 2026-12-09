"""원격 모드 (D229 — app.py --remote): Cloudflare Access 머리가 있는 브라우저로 본다.
페이지가 토큰을 받아 /api 를 쓰고, 집 PC 에 닿는 메뉴·단추는 감추고, 바깥 앱으로 열기는 브라우저 새 탭으로,
터미널은 꺼져 있다는 안내, 폴더 열기는 remote_roots 안만 (둘러보는 창 — D234), AI 상태는 묻지 않고, 서버가 멈추면 끊긴 안내"""
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, until

HOST = 'lectern.example.com'
USER = 'me@example.com'


def jwt(email):
    def enc(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b'=').decode()
    return f"{enc({'alg': 'RS256'})}.{enc({'email': email})}.sig"


base = Path(tempfile.mkdtemp(prefix='lec-remote-'))
roots = base / 'roots'
proj = roots / 'proj'
config = base / 'config'
(proj / 'docs').mkdir(parents=True)
(proj / 'README.md').write_text('# 원격 시험\n\n첫 문단\n', encoding='utf-8')
(proj / 'docs' / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
(proj / 'data.csv').write_text('a,b\n1,2\n', encoding='utf-8')
(base / 'outside').mkdir()
(config / 'remote').mkdir(parents=True)
(config / 'remote' / 'config.json').write_text(json.dumps({
    'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)], 'restore_last': False}), encoding='utf-8')

with socket.socket() as s:
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
log = (config / 'server.log').open('w', encoding='utf-8', errors='replace')
server = subprocess.Popen([sys.executable, str(ROOT / 'tools' / 'quiet_app.py'), '--remote', '--port', str(port), str(proj)], cwd=ROOT,
                          env=os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8', 'LECTERN_HOME': str(config / 'home')},
                          stdout=log, stderr=subprocess.STDOUT)
log.close()
url = f'http://127.0.0.1:{port}/'


def status(path, headers):
    try:
        return urllib.request.urlopen(urllib.request.Request(url + path, headers=headers), timeout=3).status
    except urllib.error.HTTPError as e:
        return e.code


end = time.monotonic() + 30
while time.monotonic() < end and server.poll() is None:
    try:
        if status('', {'Cf-Access-Jwt-Assertion': jwt(USER)}) == 200:
            break
    except OSError:
        time.sleep(0.3)
else:
    print('원격 모드 서버가 뜨지 않았습니다', (config / 'server.log').read_text(encoding='utf-8', errors='replace')[-2000:])
    server.kill()
    sys.exit(1)

MENU = "() => [...document.querySelectorAll('#lec-menu button')].map((b) => b.textContent.trim())"
API = "import('/static/js/api.js')"

try:
    check('Access 머리가 없으면 403', status('', {}) == 403)
    check('허락하지 않은 이메일은 403', status('', {'Cf-Access-Jwt-Assertion': jwt('other@example.com')}) == 403)
    check('머리와 이메일이 맞아도 /api 는 토큰이 있어야', status('api/state', {'Cf-Access-Jwt-Assertion': jwt(USER)}) == 403)

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': jwt(USER)})
        page = ctx.new_page()
        asked = []
        page.on('request', lambda r: asked.append(r.url))
        dialogs = []

        def on_dialog(d):
            dialogs.append((d.message, d.default_value))
            d.dismiss()
        page.on('dialog', on_dialog)
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', timeout=20000)

        check('원격 모드로 뜬다', page.evaluate("() => document.documentElement.dataset.mode") == 'remote')
        expect(page, '브라우저 탭 제목에 (원격)', lambda: '(원격)' in page.title(), lambda: page.title())
        check('트리가 보인다 (토큰을 붙인 /api)', page.locator('#lec-tree .row', has_text='메모').count() >= 1)
        check('툴바에 원격 표시', page.is_visible('#lec-btn-remote'))
        page.click('#lec-btn-remote')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        items = page.evaluate(MENU)
        check('원격 표시를 누르면 로그아웃', any('로그아웃' in i for i in items), items)
        page.keyboard.press('Escape')

        # 툴바 (D230 — 삼성 덱스에서 '원격' 표시만큼 툴바 끝 '터미널 모음' 이 잘렸다): 어느 폭에서도 넘치지 않고 겹치지 않는다
        bad = {}
        for w in range(1920, 700, -20):
            page.set_viewport_size({'width': w, 'height': 900})
            page.wait_for_timeout(80)
            got = page.evaluate("""() => { const bar = document.querySelector('#lec-toolbar');
              const items = [...bar.querySelectorAll(':scope > *, :scope > * > button, :scope > * > select')].filter((e) => e.offsetParent && e.getBoundingClientRect().width > 0);
              let hit = '';
              for (let i = 0; i < items.length && !hit; i++) for (let j = i + 1; j < items.length; j++) {
                if (items[i].contains(items[j]) || items[j].contains(items[i])) continue;
                const a = items[i].getBoundingClientRect(), b = items[j].getBoundingClientRect();
                if (a.right - 1 > b.left && b.right - 1 > a.left && a.bottom - 1 > b.top && b.bottom - 1 > a.top) { hit = (items[i].id || items[i].className) + ' × ' + (items[j].id || items[j].className); break; }
              }
              return { over: bar.scrollWidth - bar.clientWidth, hit, page: document.documentElement.scrollWidth - innerWidth }; }""")
            if got['over'] > 0 or got['hit'] or got['page'] > 0:
                bad[w] = got
        check('원격 모드의 툴바가 720~1920px 의 어느 폭에서도 넘치지 않고 겹치지 않는다', not bad, dict(list(bad.items())[:4]))
        page.set_viewport_size({'width': 1400, 'height': 900})
        check('앱 설치 (D230): 매니페스트를 Access 의 로그인 쿠키와 함께 받는다',
              page.evaluate("() => document.querySelector('link[rel=manifest]')?.crossOrigin") == 'use-credentials')

        # 설정 창: 집 PC 의 파일·폴더를 여는 단추는 감춘다
        page.click('#lec-btn-settings')
        page.wait_for_selector('#lec-settings:not([hidden])', timeout=5000)
        shown = page.evaluate("""() => ['#lec-settings-file', '#lec-settings-raw', '#lec-mystyles-folder', '#lec-layouts-folder', '#lec-aiguide-raw']
          .map((s) => [s, !!document.querySelector(s) && getComputedStyle(document.querySelector(s)).display !== 'none'])""")
        check('설정 창의 설정 파일 열기·원문 보기·폴더 열기 단추가 감춰진다', not any(v for _, v in shown), shown)
        page.wait_for_timeout(500)
        check('AI 설정의 지금 상태를 묻지 않는다 (개인 폴더)', not any('/api/ai-status' in u for u in asked), [u for u in asked if 'ai-status' in u])
        page.keyboard.press('Escape')
        page.wait_for_selector('#lec-settings', state='hidden', timeout=5000)

        # 트리의 우클릭 메뉴: 탐색기·외부 편집기는 없다
        row = page.locator('#lec-tree .row.file', has_text='메모').first
        if not row.count():
            page.locator('#lec-tree .row', has_text='docs').first.click()
            row = page.locator('#lec-tree .row.file', has_text='메모').first
        row.click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        items = page.evaluate(MENU)
        check('문서 메뉴에 탐색기에서 보기·외부 편집기가 없다', not any('탐색기' in i or '외부 편집기' in i for i in items), items)
        check('문서 메뉴의 다른 항목은 그대로', any('전체 경로 복사' in i for i in items), items)
        check('터미널이 꺼져 있으면 항목 옆의 터미널 단추도 없다', '터미널' not in items, items)
        check('메뉴가 구분선으로 끝나지 않는다', page.evaluate("() => !document.querySelector('#lec-menu').lastElementChild?.matches('hr, .sep, [role=separator]')"))
        page.keyboard.press('Escape')

        page.locator('.lec-tab').first.click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        items = page.evaluate(MENU)
        check('프로젝트 탭 메뉴에 탐색기에서 보기가 없다', not any('탐색기' in i for i in items) and any('전체 경로 복사' in i for i in items), items)
        page.keyboard.press('Escape')

        # 바깥 앱으로 열기 → 이 브라우저의 새 탭 (/doc/…)
        sent = []
        ctx.on('request', lambda r: sent.append(r.url))
        with ctx.expect_page(timeout=8000) as got:
            page.evaluate(f"() => {API}.then((m) => m.openExternal('data.csv'))")
        newp = got.value
        end_at = time.monotonic() + 8
        while time.monotonic() < end_at and not any('/doc/' in u and u.endswith('/data.csv') for u in sent):
            page.wait_for_timeout(100)
        check('바깥 앱으로 열기는 브라우저의 새 탭으로 (/doc/ — 보이거나 내려받는다)', any('/doc/' in u and u.endswith('/data.csv') for u in sent), sent[-5:])
        newp.close()
        r = page.evaluate(f"() => {API}.then((m) => m.postJSON('/api/reveal', {{ p: (window.__s = null), path: 'README.md' }})).then(() => 'ok', (e) => e.message)")
        check('탐색기에서 보기 API 는 403 과 그 까닭', '원격 모드' in r, r)

        # 설정 저장은 된다 (POST 의 Origin·토큰)
        r = page.evaluate(f"() => {API}.then((m) => m.postJSON('/api/config', {{ font_scale: 1.1 }})).then(() => 'ok', (e) => e.message)")
        check('설정 저장 (POST) 이 된다', r == 'ok', r)

        # 폴더 열기 (D234): 브라우저의 입력 창이 아니라 열 수 있는 곳을 둘러보는 창 — 지금 프로젝트의 위 폴더에서. 밖은 막는다
        page.click('#lec-btn-open')
        got = until(page, "() => { const b = document.querySelector('#lec-fpick'); return b && !b.hidden && document.querySelector('#lec-fpick-input').value && [document.querySelector('#lec-fpick-input').value, [...b.querySelectorAll('#lec-fpick-list button[data-path]')].map((x) => x.dataset.path)]; }", 5000)
        check('폴더 열기 창이 지금 프로젝트의 위 폴더(열 수 있는 곳)를 보인다 — 입력 창 없이', bool(got) and got[0] == str(roots) and str(proj) in got[1] and not dialogs, (got, dialogs))
        page.keyboard.press('Escape')
        r = page.evaluate(f"(p) => {API}.then((m) => m.postJSON('/api/open', {{ path: p }})).then(() => 'ok', (e) => e.message)", str(base / 'outside'))
        check('remote_roots 밖은 열지 않는다', 'remote_roots' in r, r)

        # 터미널: 꺼져 있다는 안내
        page.click('#lec-btn-term')
        expect(page, '터미널이 꺼져 있다는 안내 (remote_terminal)', lambda: 'remote_terminal' in page.evaluate("() => document.querySelector('#lec-term')?.innerText || ''"),
               lambda: page.evaluate("() => document.querySelector('#lec-term')?.innerText || ''")[:200], ms=8000)

        # 모바일 크롬 (D230 — 삼성 덱스, 1600×772·배율 1.2): 페이지가 창보다 넓어지면 크롬이 화면 전체를 같은 비율로 크게 잡아
        # 오른쪽·아래가 잘렸다. 무엇이 넘쳐도 화면 틀(#lec-app)이 잘라 창 크기 그대로인지 — 탭 막대를 일부러 넓혀 본다
        mctx = b.new_context(viewport={'width': 1600, 'height': 772}, device_scale_factor=1.2, is_mobile=True, has_touch=True,
                             user_agent='Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36',
                             extra_http_headers={'Cf-Access-Jwt-Assertion': jwt(USER)})
        mp = mctx.new_page()
        mp.goto(url)
        mp.wait_for_selector('#lec-tree .row', timeout=20000)
        size = "() => ({ w: innerWidth, h: innerHeight, app: Math.round(document.querySelector('#lec-app').getBoundingClientRect().right), bar: document.querySelector('#lec-status, #lec-app > :last-child').getBoundingClientRect().bottom <= innerHeight })"
        got = mp.evaluate(size)
        check('모바일 크롬: 원격 화면이 창 크기 그대로 (1600×772)', got['w'] == 1600 and got['h'] == 772 and got['app'] == 1600 and got['bar'], got)
        mp.add_style_tag(content='#lec-tabbar { min-width: 2200px; }')
        mp.wait_for_timeout(300)
        got = mp.evaluate(size)
        check('모바일 크롬: 무엇이 창보다 넓어져도 화면 전체가 커지지 않는다 (틀에서 자른다)', got['w'] == 1600 and got['h'] == 772 and got['app'] == 1600 and got['bar'], got)
        mctx.close()

        # 서버가 멈추면: 끊긴 안내
        server.terminate()
        server.wait(10)
        expect(page, '집 PC 에 닿지 못하면 안내가 뜬다', lambda: '닿지 못했습니다' in (page.text_content('#lec-toast') or ''),
               lambda: page.text_content('#lec-toast'), ms=10000)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(10)
        except subprocess.TimeoutExpired:
            server.kill()

report()
