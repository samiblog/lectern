"""0.122 — 빌드본·설치본에서 원격 모드의 폴더 열기 창 (D234): 원격 모드(모바일 크롬 — 덱스)에서 '+' 를 누르면 열 수 있는 곳 안의 폴더를
둘러보는 창 — 처음은 지금 프로젝트의 위 폴더, 누르면 그 안으로, ▾ 로 최근 폴더, 새 폴더를 만들고 열기, 밖은 까닭을 알림.
창(WebView2)에서는 이 API 가 없고 창을 띄우지 않는다 (Windows 의 폴더 대화상자 — 자동으로 누르지 않는다).
  python tools/real/real122.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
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


base = Path(tempfile.mkdtemp(prefix='lec-real122-'))
config = base / 'config'
roots = base / 'Works'
proj = roots / '구리 과제'
other = roots / '반도체 과제'
for d in (proj / '분석', other, roots / '.git', roots / 'node_modules'):
    d.mkdir(parents=True)
(proj / '개요.md').write_text('# 프로젝트 개요\n\n본문\n', encoding='utf-8')
(other / '개요.md').write_text('# 반도체\n', encoding='utf-8')
(base / '밖').mkdir()
(config / 'remote').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
(config / 'remote' / 'config.json').write_text(json.dumps({'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)],
                                                           'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
H = {'Cf-Access-Jwt-Assertion': jwt(USER)}
ST = """() => { const b = document.querySelector('#lec-fpick'); if (!b || b.hidden) return null;
  return { path: b.querySelector('#lec-fpick-input').value, rows: [...b.querySelectorAll('#lec-fpick-list button[data-path]')].map((x) => x.querySelector('.fpick-name').textContent),
    focus: document.activeElement?.closest?.('button[data-path]')?.querySelector('.fpick-name')?.textContent || document.activeElement?.id || '',
    msg: b.querySelector('#lec-fpick-msg').hidden ? '' : b.querySelector('#lec-fpick-msg').textContent,
    drop: b.querySelector('#lec-fpick-drop').hidden ? null : [...b.querySelectorAll('#lec-fpick-drop button[data-path]')].map((x) => x.dataset.path) }; }"""


def row(path, where='#lec-fpick-list'):
    return f'{where} button[data-path="{str(path).replace(chr(92), chr(92) * 2)}"]'


def at(page, path, sec=10):
    return R.wait(lambda: (s := page.evaluate(ST)) and s['path'] == str(path) and s, sec)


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
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        r = page.evaluate(f"(p) => import('/static/js/api.js').then((m) => m.getJSON('/api/remote/folders?path=' + encodeURIComponent(p))).then(() => 'ok', (e) => e.status)", str(roots))
        R.check('창에는 폴더 열기 창의 API 가 없다 (404 — Windows 의 폴더 대화상자를 쓴다)', r == 404, r)
        R.check('— 창의 화면에는 폴더 열기 창이 감춰져 있고 스크립트 오류 없음', page.evaluate("() => document.querySelector('#lec-fpick')?.hidden") is True and not errors, errors[:3])
        b.close()

        print('[--remote — 모바일 크롬]')
        port = R.free_port()
        env = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
        cmd = ([R.EXE] if R.EXE else [sys.executable, str(R.REPO / 'app.py')]) + ['--remote', '--port', str(port), str(proj)]
        log = open(config / 'remote.log', 'w', encoding='utf-8', errors='replace')   # noqa: SIM115
        remote = subprocess.Popen(cmd, cwd=R.REPO, env=env, stdout=log, stderr=subprocess.STDOUT)
        url = f'http://127.0.0.1:{port}/'
        R.check('원격 모드 서버가 뜬다', R.wait(lambda: get(url, H)[0] == 200, 60) and remote.poll() is None)
        br = p.chromium.launch()
        ctx = br.new_context(viewport={'width': 1600, 'height': 772}, device_scale_factor=1.2, is_mobile=True, has_touch=True,
                             user_agent='Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36',
                             extra_http_headers=H)
        rp = ctx.new_page()
        rerrors, outside, dialogs = [], [], []
        rp.on('pageerror', lambda e: rerrors.append(str(e)[:300]))
        rp.on('request', lambda r: outside.append(r.url) if not r.url.startswith(url) and not r.url.startswith('data:') else None)
        rp.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))
        rp.goto(url)
        rp.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        rp.tap('#lec-btn-open')
        s = at(rp, roots)
        R.check("'+' — 입력 창이 아니라 폴더 열기 창, 지금 프로젝트의 위 폴더에서 그 프로젝트에 초점", s and s['focus'] == '구리 과제' and not dialogs, (s, dialogs))
        R.check('— 숨김·제외 폴더는 없다', s and s['rows'] == ['구리 과제', '반도체 과제'], s)
        rp.tap(row(other))
        R.check('— 누르면 그 안으로', bool(at(rp, other)), rp.evaluate(ST))
        rp.tap('#lec-fpick-open')
        R.check("— 열기 — '반도체 과제' 가 새 프로젝트 탭으로", R.wait(lambda: rp.locator('.lec-tab', has_text='반도체 과제').count() == 1 and rp.is_hidden('#lec-fpick'), 15),
                rp.evaluate(ST))
        rp.tap('#lec-btn-open')
        at(rp, roots)
        rp.tap('#lec-fpick-recent')
        s = R.wait(lambda: (x := rp.evaluate(ST)) and x['drop'] and x, 10)
        R.check('▾ — 최근에 연 폴더 (반도체 과제·구리 과제)', s and s['drop'][:2] == [str(other), str(proj)], s)
        rp.tap(row(proj, '#lec-fpick-drop'))
        R.check('— 고르면 그 폴더로', bool(at(rp, proj)), rp.evaluate(ST))
        rp.fill('#lec-fpick-input', str(base / '밖'))
        rp.press('#lec-fpick-input', 'Enter')
        s = R.wait(lambda: (x := rp.evaluate(ST)) and 'remote_roots' in x['msg'] and x, 10)
        R.check('열 수 있는 곳 밖은 까닭을 알리고 그 자리에', s and s['path'] == str(proj), s)
        rp.tap('#lec-fpick-newbtn')
        rp.fill('#lec-fpick-name', '새 분석')
        rp.tap('#lec-fpick-make')
        s = at(rp, proj / '새 분석')
        R.check("새 폴더 — '구리 과제' 안에 빈 폴더 하나를 만들고 그 폴더로", s and (proj / '새 분석').is_dir() and not list((proj / '새 분석').iterdir()), s)
        rp.tap('#lec-fpick-open')
        R.check('— 열기 — 새 폴더가 프로젝트 탭으로', R.wait(lambda: rp.locator('.lec-tab', has_text='새 분석').count() == 1, 15))
        R.check('바깥 요청 없음 · 스크립트 오류 없음 · 밖에는 아무것도 생기지 않음', not outside and not rerrors and not list((base / '밖').iterdir()), (outside[:3], rerrors[:3]))
        br.close()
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
