"""0.119 — 빌드본·설치본에서 원격 모드를 다른 기기에서 앱처럼 (D230): 넘치는 툴바는 넘치는 만큼 줄이고(창 WebView2 에서도),
화면 틀은 넘친 것을 잘라 모바일 크롬(삼성 덱스)에서 화면 전체가 커지지 않고, 원격 모드만 앱 설치용 매니페스트·아이콘을 건넨다
(빌드에 web/manifest.json·web/icons 가 들었는지).
  python tools/real/real119.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

HOST = 'lectern.example.com'
USER = 'me@example.com'


def jwt(email):
    def enc(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b'=').decode()
    return f"{enc({'alg': 'RS256'})}.{enc({'email': email})}.sig"


def get(url, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=3) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b''
    except OSError:
        return 0, b''


base = Path(tempfile.mkdtemp(prefix='lec-real119-'))
config = base / 'config'
roots = base / 'Works'
proj = roots / '원격'
proj.mkdir(parents=True)
(config / 'remote').mkdir(parents=True)
(proj / '문서.md').write_text('# 원격 문서\n\n첫째 줄.\n', encoding='utf-8', newline='\n')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
(config / 'remote' / 'config.json').write_text(json.dumps({'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)],
                                                           'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
H = {'Cf-Access-Jwt-Assertion': jwt(USER)}
BAR = "() => { const b = document.querySelector('#lec-toolbar'); return { over: b.scrollWidth - b.clientWidth, fit: [...b.classList].filter((c) => c.startsWith('fit-')).join(' ') }; }"

win = remote = None
try:
    with sync_playwright() as p:
        print('[창 — WebView2]')
        win, cdp = R.launch(proj, config)
        R.CONN.update(pw=p, cdp=cdp)
        b = None
        for _ in range(120):
            try:
                b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.5)
        page = R.wait(lambda: R.app_page(b), 60)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        R.check('창 모드 — 매니페스트를 건네지 않는다 (앱 설치는 원격 모드만)', page.evaluate("() => !document.querySelector('link[rel=manifest]')"))
        R.check('창 모드 — 화면 틀이 넘친 것을 자른다 (overflow: clip)', page.evaluate("() => getComputedStyle(document.querySelector('#lec-app')).overflowX") == 'clip')
        got = page.evaluate(BAR)
        R.check('창 모드 — 툴바가 넘치지 않는다', got['over'] <= 0, got)
        page.add_style_tag(content='#lec-toolbar, #lec-toolbar button, #lec-toolbar select { letter-spacing: .5em; }')
        R.check('창 모드 — 글꼴이 넓어 넘치면 툴바 맞추기가 줄인다 (ResizeObserver)',
                R.wait(lambda: page.evaluate(BAR)['fit'] != '' and (page.evaluate(BAR)['over'] <= 0 or 'fit-3' in page.evaluate(BAR)['fit']), 5), page.evaluate(BAR))

        print('[--remote]')
        port = R.free_port()
        env = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
        cmd = ([R.EXE] if R.EXE else [sys.executable, str(R.REPO / 'app.py')]) + ['--remote', '--port', str(port), str(proj)]
        log = open(config / 'remote.log', 'w', encoding='utf-8', errors='replace')   # noqa: SIM115
        remote = subprocess.Popen(cmd, cwd=R.REPO, env=env, stdout=log, stderr=subprocess.STDOUT)
        url = f'http://127.0.0.1:{port}/'
        R.check('원격 모드 서버가 뜬다', R.wait(lambda: get(url, H)[0] == 200, 60) and remote.poll() is None)
        st, body = get(url + 'static/manifest.json', H)
        man = json.loads(body) if st == 200 else {}
        R.check('빌드에 매니페스트가 들었다 (/static/manifest.json)', man.get('display') == 'standalone' and man.get('start_url') == '/', (st, man))
        for icon in man.get('icons', []):
            ist, data = get(url + icon['src'].lstrip('/'), H)
            R.check(f"— 아이콘 {icon['src'].rsplit('/', 1)[-1]}", ist == 200 and data[:4] == b'\x89PNG', ist)
        R.check('— Access 머리가 없으면 매니페스트도 403', get(url + 'static/manifest.json')[0] == 403)

        br = p.chromium.launch()
        ctx = br.new_context(viewport={'width': 1600, 'height': 772}, device_scale_factor=1.2, is_mobile=True, has_touch=True,
                             user_agent='Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36',
                             extra_http_headers=H)
        rp = ctx.new_page()
        errors = []
        rp.on('pageerror', lambda e: errors.append(str(e)[:300]))
        rp.goto(url)
        rp.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        R.check('모바일 크롬(덱스 1600×772) — 매니페스트를 로그인 쿠키와 함께 받는다',
                rp.evaluate("() => document.querySelector('link[rel=manifest]')?.crossOrigin") == 'use-credentials')
        size = "() => ({ w: innerWidth, h: innerHeight, over: document.querySelector('#lec-toolbar').scrollWidth - document.querySelector('#lec-toolbar').clientWidth })"
        got = rp.evaluate(size)
        R.check('— 화면이 창 크기 그대로, 툴바가 넘치지 않는다', got == {'w': 1600, 'h': 772, 'over': 0} or (got['w'] == 1600 and got['h'] == 772 and got['over'] <= 0), got)
        rp.add_style_tag(content='#lec-tabbar { min-width: 2400px; }')
        rp.wait_for_timeout(300)
        got = rp.evaluate(size)
        R.check('— 무엇이 넘쳐도 화면 전체가 커지지 않는다', got['w'] == 1600 and got['h'] == 772, got)
        R.check('화면 스크립트 오류 없음', not errors, errors[:3])
        br.close()
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.fails.append('예외')
finally:
    for pr in (remote, win):
        if pr:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(pr.pid)], capture_output=True)
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개', R.fails)
