"""0.121 — 빌드본·설치본에서 폴더 개요의 종류 (D233): 창(WebView2)의 개요 머리의 단추로 자료·코드·작업·모두를 보고, 사이드바 코드 목록의
폴더를 누르면 코드 개요, csv 를 누르면 읽기 화면, 작업의 줄을 누르면 그 줄로. 원격 모드(모바일 크롬 — 덱스)에서도 종류를 바꾼다.
(오피스 파일은 누르지 않는다 — 실제 창에서는 Word 가 뜬다)
  python tools/real/real121.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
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


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


base = Path(tempfile.mkdtemp(prefix='lec-real121-'))
config = base / 'config'
roots = base / 'Works'
proj = roots / '구리 과제'
write(proj / '개요.md', '# 프로젝트 개요\n\n- [ ] 자료 모으기\n')
write(proj / '분석' / '재고.md', '# 재고 분석\n\n<mark>재고가 줄었다</mark>\n\n- [ ] 표 다시 그리기\n')
write(proj / '분석' / '가격.csv', 'a,b\n1,2\n')
write(proj / '분석' / 'run.py', 'print(1)\n')
write(proj / '코드' / 'main.js', 'console.log(1)\n')
write(proj / '코드' / 'lib' / 'util.js', 'export {}\n')
write(proj / '자료' / '통계.csv', 'x\n1\n')
(config / 'remote').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
(config / 'remote' / 'config.json').write_text(json.dumps({'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)],
                                                           'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
H = {'Cf-Access-Jwt-Assertion': jwt(USER)}
VIEW = "() => import('/static/js/store.js').then((m) => [m.S.view?.type || '', m.S.view?.path ?? '', m.S.view?.kind || ''].join('|'))"
OV = """() => { const v = document.querySelector('#lec-view.overview'); if (!v) return null; const q = (s) => [...v.querySelectorAll(s)];
  return { kind: q('.ov-kinds button[aria-pressed="true"]').map((b) => b.dataset.kind).join(','), sub: v.querySelector('.ov-sub')?.textContent,
    files: q('.ov-files button').map((b) => b.dataset.file ?? b.dataset.doc), dirs: q('.ov-dirs button').map((b) => b.dataset.dir),
    work: q('.ov-witems button').map((b) => b.textContent.trim()), mm: v.querySelectorAll('.ov-mm g.markmap-node').length,
    mmFiles: q('.ov-mm .mm-file').map((x) => x.dataset.file) }; }"""


def pick(page, kind):
    page.click(f'#lec-view .ov-kinds button[data-kind="{kind}"]')
    return R.wait(lambda: (o := page.evaluate(OV)) and o['kind'] == kind and o, 10)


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
        ov = R.wait(lambda: page.evaluate(OV), 30)
        R.check('개요 머리에 종류 단추 다섯 — 처음은 문서', ov and ov['kind'] == 'docs'
                and page.evaluate("() => [...document.querySelectorAll('#lec-view .ov-kinds button')].map((b) => b.textContent)") == ['문서', '자료', '코드', '작업', '모두'], ov)
        ov = pick(page, 'files')
        R.check("자료 — '자료 2개, 폴더 2개', 하위 폴더의 자료 수", ov and ov['sub'] == '자료 2개, 폴더 2개' and ov['dirs'] == ['분석', '자료'], ov)
        mm = R.wait(lambda: (o := page.evaluate(OV)) and o['mm'] > 2 and o, 15)
        R.check('— 마인드맵: 자료 파일이 잎 (빌드의 Markmap)', mm and sorted(mm['mmFiles']) == ['분석/가격.csv', '자료/통계.csv'], mm)
        ov = pick(page, 'code')
        R.check("코드 — '코드 3개, 폴더 2개'", ov and ov['sub'] == '코드 3개, 폴더 2개', ov)
        ov = pick(page, 'work')
        R.check('작업 — 문서마다 형광펜·할 일 줄', ov and sorted(ov['work']) == sorted(['표 다시 그리기', '재고가 줄었다', '자료 모으기']), ov)
        page.locator('#lec-view .ov-witems button', has_text='표 다시 그리기').click()
        R.check('— 줄을 누르면 그 문서의 그 줄', R.wait(lambda: page.evaluate(VIEW) == 'doc|분석/재고.md|'
                and page.evaluate("() => import('/static/js/store.js').then((m) => m.S.pane.here?.line)") == 5, 10), page.evaluate(VIEW))
        page.keyboard.press('Alt+ArrowLeft')
        R.check('— 뒤로 가면 작업 개요', R.wait(lambda: page.evaluate(VIEW) == 'overview||work', 10), page.evaluate(VIEW))
        page.click('#lec-code-head')
        page.wait_for_selector('#lec-code-list .row[data-path="코드"]', timeout=10000)
        page.click('#lec-code-list .row[data-path="코드"]')
        R.check("사이드바 '코드' 의 폴더를 누르면 그 폴더의 코드 개요", R.wait(lambda: page.evaluate(VIEW) == 'overview|코드|code', 10), page.evaluate(VIEW))
        go = "() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'overview', path: '분석', kind: 'files' }))"
        page.evaluate(go)
        R.wait(lambda: page.evaluate(VIEW) == 'overview|분석|files', 10)
        page.click('#lec-view .ov-files button[data-file="분석/가격.csv"]')
        R.check('csv 를 누르면 읽기 화면', R.wait(lambda: page.evaluate(VIEW) == 'code|분석/가격.csv|', 10), page.evaluate(VIEW))
        R.check('창 — 화면 스크립트 오류 없음', not errors, errors[:3])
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
        rerrors = []
        outside = []
        rp.on('pageerror', lambda e: rerrors.append(str(e)[:300]))
        rp.on('request', lambda r: outside.append(r.url) if not r.url.startswith(url) and not r.url.startswith('data:') else None)
        rp.goto(url)
        rp.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        R.wait(lambda: rp.evaluate(OV), 30)
        ro = pick(rp, 'code')
        R.check("원격 — 코드 개요 ('코드 3개, 폴더 2개')", ro and ro['sub'] == '코드 3개, 폴더 2개', ro)
        ro = pick(rp, 'work')
        R.check('원격 — 작업 개요', ro and len(ro['work']) == 3, ro)
        R.check('— 바깥 요청 없음 · 스크립트 오류 없음', not outside and not rerrors, (outside[:3], rerrors[:3]))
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
