"""0.146 — 빌드본·설치본에서 원격 모드의 보기 전용 화면 (D269): /view 가 뜨고, 읽고 옮겨 다니고, 브라우저의 뒤로로 돌아오고,
그 페이지의 토큰으로는 저장·새 파일·터미널이 막힌다. 창으로 띄운 Lectern 에는 보기 전용이 없다.
  python tools/real/real146.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import base64
import json
import os
import re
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


def ask(url, headers=None, body=None):
    req = urllib.request.Request(url, headers=headers or {}, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')
    except OSError:
        return 0, ''


base = Path(tempfile.mkdtemp(prefix='lec-real146-'))
config, roots = base / 'config', base / 'Works'
proj = roots / '보고서'
proj.mkdir(parents=True)
(config / 'remote').mkdir(parents=True)
LONG = '\n\n'.join(f'문단 {i}. 읽는 글이 이어진다.' for i in range(60))
(proj / '보고서.md').write_text(f'# 수요 보고서\n\n[부록](부록.md) 을 본다.\n\n## 첫 절\n\n{LONG}\n', encoding='utf-8', newline='\n')
(proj / '부록.md').write_text(f'# 부록\n\n{LONG}\n', encoding='utf-8', newline='\n')
before = {p.name: p.read_bytes() for p in proj.iterdir()}
settings = {'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)], 'remote_terminal': True, 'language': 'ko', 'startup_tips': False}
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'startup_tips': False}), encoding='utf-8')
(config / 'remote' / 'config.json').write_text(json.dumps(settings), encoding='utf-8')
R.mark_seen(config)
H = {'Cf-Access-Jwt-Assertion': jwt(USER)}
TITLE = "() => document.querySelector('#lec-viewbar .vb-title')?.textContent"

win = remote = None
try:
    with sync_playwright() as p:
        print('[창 — WebView2]')
        win, cdp = R.launch(proj, config)
        b = None
        for _ in range(120):
            try:
                b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.5)
        page = R.wait(lambda: R.app_page(b), 60)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        R.check('창에는 툴바가 있고 보기 전용 막대가 없다', page.evaluate("() => !!document.querySelector('#lec-toolbar').getClientRects().length && !document.querySelector('#lec-viewbar')"))
        R.check('창에서는 /view 가 없다 (404)', page.evaluate("async () => (await fetch('/view')).status") == 404)

        print('[--remote]')
        port = R.free_port()
        cmd = ([R.EXE] if R.EXE else [sys.executable, str(R.REPO / 'app.py')]) + ['--remote', '--port', str(port), str(proj)]
        log = open(config / 'remote.log', 'w', encoding='utf-8', errors='replace')   # noqa: SIM115
        remote = subprocess.Popen(cmd, cwd=R.REPO, env=os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}, stdout=log, stderr=subprocess.STDOUT)
        url = f'http://127.0.0.1:{port}/'
        R.check('원격 모드 서버가 뜬다', R.wait(lambda: ask(url, H)[0] == 200, 60) and remote.poll() is None)
        R.check('Access 머리가 없으면 /view 도 403', ask(url + 'view')[0] == 403)
        body = ask(url + 'view', H)[1]
        token = re.search(r'name="lec-token" content="([^"]+)"', body).group(1)
        T = H | {'X-Token': token, 'Origin': f'https://{HOST}', 'Content-Type': 'application/json'}
        st, text = ask(url + 'api/state', T)
        pid = json.loads(text)['projects'][0]['id'] if st == 200 else ''
        R.check('보기 전용 토큰으로 읽힌다', st == 200 and bool(pid), st)
        for path, data in (('api/save', {'p': pid, 'path': '보고서.md', 'text': '# 바뀜'}), ('api/new-doc', {'p': pid, 'path': '새.md'}), ('api/config', {'theme': 'x'}),
                           ('api/term/open', {'p': pid, 'n': 1, 'cols': 80, 'rows': 24}), ('api/open', {'path': str(roots)})):
            st, text = ask(url + path, T, data)
            R.check(f'— {path} 는 막힌다', st == 403 and '보기 전용' in text, (st, text[:80]))

        br = p.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 780}, is_mobile=True, has_touch=True, extra_http_headers=H)
        rp = ctx.new_page()
        errors = []
        rp.on('pageerror', lambda e: errors.append(str(e)[:300]))
        rp.on('response', lambda r: errors.append(f'{r.status} {r.url}') if r.status in (403, 404, 500) else None)
        rp.goto(url + 'view')
        rp.wait_for_selector('#lec-viewbar', timeout=40000)
        rp.tap('[data-act="list"]')
        rp.tap('#lec-tree [data-doc="보고서.md"]')
        R.check('휴대폰에서 문서를 고른다', R.wait(lambda: rp.evaluate(TITLE) == '수요 보고서', 8), rp.evaluate(TITLE))
        rp.wait_for_selector('#lec-view h1')
        rp.tap('#lec-view a:has-text("부록")')
        R.check('링크로 옮긴다', R.wait(lambda: rp.evaluate(TITLE) == '부록', 8), rp.evaluate(TITLE))
        rp.go_back()
        R.check('브라우저의 뒤로로 돌아온다', R.wait(lambda: rp.evaluate(TITLE) == '수요 보고서', 8), rp.evaluate(TITLE))
        share = rp.evaluate("() => { const c = document.querySelector('#lec-content').getBoundingClientRect(); return c.width * c.height / innerWidth / innerHeight; }")
        R.check('문서가 화면의 9할', share > 0.88, share)
        R.check('막힌 요청·화면 오류 없음', not errors, errors[:4])
        br.close()
        b.close()
    R.check('파일은 바뀌지 않았다', before == {p.name: p.read_bytes() for p in proj.iterdir() if p.is_file()}, [p.name for p in proj.iterdir()])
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
sys.exit(1 if R.fails else 0)
