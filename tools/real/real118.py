"""0.118 — 빌드본·설치본에서 원격 모드 (D229 — Lectern.exe --remote): 창 없이 서버만 뜨고, 창으로 떠 있는 Lectern 과 함께 돈다
(이름 있는 파이프로 떠 있는 창에 넘기지 않는다), 설정은 설정 폴더 안 remote\\config.json 을 따로, Access 머리가 있는 브라우저에서
한 줄 편집이 실제 파일에 쓰이고 집 PC 에 닿는 API 는 막힌다. 창 모드는 그대로 (원격 표시 없음).
  python tools/real/real118.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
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


base = Path(tempfile.mkdtemp(prefix='lec-real118-'))
config = base / 'config'
roots = base / 'Works'
proj = roots / '원격'
proj.mkdir(parents=True)
(config / 'remote').mkdir(parents=True)
DOC = '# 원격 문서\n\n첫째 줄.\n\n둘째 줄.\n'
(proj / '문서.md').write_text(DOC, encoding='utf-8', newline='\n')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
(config / 'remote' / 'config.json').write_text(json.dumps({'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)],
                                                           'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)


def status(url, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=3) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError:
        return 0


def read(path: Path) -> str:
    for _ in range(50):
        try:
            return path.read_text(encoding='utf-8')
        except OSError:
            time.sleep(0.05)
    return path.read_text(encoding='utf-8')


win = remote = None
try:
    with sync_playwright() as p:
        print('[창으로 떠 있는 Lectern]')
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
        R.check('창 모드 — 원격 표시가 없다', page.evaluate("document.documentElement.dataset.mode") == 'app' and page.is_hidden('#lec-btn-remote'))
        R.open_doc(page, '문서.md')

        print('[--remote — 창이 떠 있어도 따로 뜬다]')
        port = R.free_port()
        env = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
        cmd = ([R.EXE] if R.EXE else [sys.executable, str(R.REPO / 'app.py')]) + ['--remote', '--port', str(port), str(proj)]
        log = open(config / 'remote.log', 'w', encoding='utf-8', errors='replace')   # noqa: SIM115
        remote = subprocess.Popen(cmd, cwd=R.REPO, env=env, stdout=log, stderr=subprocess.STDOUT)
        url = f'http://127.0.0.1:{port}/'
        ok = R.wait(lambda: status(url, {'Cf-Access-Jwt-Assertion': jwt(USER)}) == 200, 60)
        R.check('원격 모드 서버가 뜬다 (떠 있는 창에 넘기고 끝나지 않는다)', ok and remote.poll() is None, (remote.poll(), read(config / 'remote.log')[-400:]))
        R.check('— Access 머리가 없으면 403', status(url) == 403)
        R.check('— 원격 설정은 remote\\config.json 에 따로 (창의 config.json 에 remote_ 열쇠가 생기지 않는다)',
                'remote_users' not in read(config / 'config.json') and 'remote_users' in read(config / 'remote' / 'config.json'))
        R.check('— 창은 그대로 떠 있다', win.poll() is None and page.evaluate("document.documentElement.dataset.mode") == 'app')

        br = p.chromium.launch()
        ctx = br.new_context(viewport={'width': 1300, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': jwt(USER)})
        rp = ctx.new_page()
        errors = []
        rp.on('pageerror', lambda e: errors.append(str(e)[:300]))
        rp.goto(url)
        rp.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        R.check('브라우저 — 원격 모드 화면 (원격 표시, 제목에 (원격))', rp.evaluate("document.documentElement.dataset.mode") == 'remote'
                and rp.is_visible('#lec-btn-remote') and '(원격)' in rp.title(), rp.title())
        rp.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: '문서.md' }))")
        R.wait(lambda: rp.evaluate("() => document.querySelector('#lec-view h1')?.textContent") == '원격 문서', 20)
        rp.locator('#lec-view p', has_text='둘째 줄').click()
        rp.keyboard.press('F2')
        rp.wait_for_selector('#lec-view .lec-line-edit', timeout=8000)
        rp.keyboard.press('End')
        rp.keyboard.type(' 원격에서')
        rp.keyboard.press('Enter')
        R.check('한 줄 편집 — 실제 파일의 그 줄만', R.wait(lambda: read(proj / '문서.md') == DOC.replace('둘째 줄.', '둘째 줄. 원격에서'), 10), read(proj / '문서.md'))
        R.check('— 창으로 떠 있는 Lectern 에도 보인다 (파일 감시)', R.wait(lambda: page.locator('#lec-view p', has_text='원격에서').count() == 1, 15))
        r = rp.evaluate("() => import('/static/js/api.js').then((m) => m.postJSON('/api/reveal', { p: null, path: '문서.md' })).then(() => 'ok', (e) => e.message)")
        R.check('탐색기에서 보기는 403 과 까닭 (집 PC 의 화면)', '원격 모드' in r, r)
        rp.click('#lec-btn-term')
        R.check('터미널 — 꺼져 있다는 안내', R.wait(lambda: 'remote_terminal' in rp.evaluate("() => document.querySelector('#lec-term')?.innerText || ''"), 10))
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
