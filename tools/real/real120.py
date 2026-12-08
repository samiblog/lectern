"""0.120 — 빌드본·설치본에서 폴더 개요의 마인드맵 (D231): 창(WebView2)의 개요 맨 아래에 하위 폴더와 문서를 Markmap 으로 그리고
(빌드에 web/vendor/markmap 이 들었는지), 문서·폴더를 누르면 그리로, 동그라미로 펼치면 길어지고, 선은 회색 한 가지·폴더 이름은 둥근 테두리,
✕ 로 끄면 설정에. 원격 모드(모바일 크롬 — 덱스)에서도 Access 를 거친 라이브러리로 그린다.
  python tools/real/real120.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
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


base = Path(tempfile.mkdtemp(prefix='lec-real120-'))
config = base / 'config'
roots = base / 'Works'
proj = roots / '구리 과제'
write(proj / '개요.md', '# 프로젝트 개요\n')
write(proj / '분석' / '재고.md', '# 재고 분석\n')
write(proj / '분석' / '세부' / '칠레.md', '# 칠레\n')
for i in range(6):
    for j in range(8):
        write(proj / '자료 정리' / f'장{i + 1}' / f'문서{j + 1}.md', f'# 장{i + 1} 문서 {j + 1}\n')
(config / 'remote').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
(config / 'remote' / 'config.json').write_text(json.dumps({'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)],
                                                           'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
H = {'Cf-Access-Jwt-Assertion': jwt(USER)}
VIEW = "() => import('/static/js/store.js').then((m) => [m.S.view?.type || '', m.S.view?.path ?? ''].join('|'))"
MM = """() => { const m = document.querySelector('#lec-view .ov-mm'); if (!m) return null; const svg = m.querySelector('svg.ov-mm-svg');
  return { nodes: m.querySelectorAll('g.markmap-node').length, root: m.querySelector('.mm-root')?.textContent, dirs: [...m.querySelectorAll('.mm-dir')].map((x) => x.dataset.dir),
    docs: [...m.querySelectorAll('.mm-doc')].map((x) => x.dataset.doc), folded: m.querySelectorAll('g.markmap-fold').length, h: Math.round(svg.getBoundingClientRect().height),
    stroke: [...new Set([...m.querySelectorAll('path.markmap-link')].map((e) => getComputedStyle(e).stroke))], radius: ((d) => d && getComputedStyle(d).borderTopLeftRadius)(m.querySelector('.mm-dir')) }; }"""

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
        mm = R.wait(lambda: (m := page.evaluate(MM)) and m['nodes'] > 3 and m, 30)
        R.check('개요 맨 아래에 마인드맵 — 빌드의 Markmap 으로 그린다', mm and mm['root'] == '구리 과제', mm)
        R.check('— 가지는 폴더, 잎은 문서 · 문서가 많은 폴더는 접어 둔다', mm and {'분석', '분석/세부', '자료 정리'} <= set(mm['dirs']) and '분석/세부/칠레.md' in mm['docs']
                and not any(d.startswith('자료 정리/') and d.endswith('.md') for d in mm['docs']) and mm['folded'] >= 1, mm)
        R.check('— 선은 회색 한 가지, 폴더 이름은 둥근 테두리', mm and mm['stroke'] == ['rgb(154, 154, 154)'] and mm['radius'] == '4px', mm and (mm['stroke'], mm['radius']))
        page.locator('#lec-view .ov-mm g.markmap-node.markmap-fold circle').first.click()
        page.wait_for_timeout(900)
        grown = page.evaluate(MM)
        R.check('— 동그라미로 펼치면 길어진다', grown and mm and grown['h'] > mm['h'] and grown['nodes'] > mm['nodes'], (mm and mm['h'], grown and grown['h']))
        page.locator('#lec-view .ov-mm .mm-doc[data-doc="분석/재고.md"]').click()
        R.check('— 문서를 누르면 그 문서', R.wait(lambda: page.evaluate(VIEW) == 'doc|분석/재고.md', 10), page.evaluate(VIEW))
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'overview', path: '' }))")
        R.wait(lambda: page.evaluate(MM), 10)
        page.wait_for_timeout(600)
        page.locator('#lec-view .ov-mm .mm-dir[data-dir="분석"]').click()
        R.check('— 폴더를 누르면 그 폴더의 개요와 그 마인드맵', R.wait(lambda: page.evaluate(VIEW) == 'overview|분석' and (page.evaluate(MM) or {}).get('root') == '분석', 10), page.evaluate(VIEW))
        page.locator('#lec-view .ov-mm [data-mm="off"]').click()
        R.check('✕ — 걷고 설정 파일에 끔', R.wait(lambda: page.evaluate(MM) is None and json.loads((config / 'config.json').read_text(encoding='utf-8')).get('overview_mindmap') is False, 10))
        page.locator('#lec-view .ov-mm-off [data-mm="on"]').click()
        R.check("'마인드맵으로 보기' — 다시 켠다", R.wait(lambda: (page.evaluate(MM) or {}).get('root') == '분석', 10))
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
        R.check('— 마인드맵 라이브러리도 Access 머리가 없으면 403', get(url + 'static/vendor/markmap/markmap-view.js')[0] == 403 and get(url + 'static/vendor/markmap/markmap-view.js', H)[0] == 200)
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
        rm = R.wait(lambda: (m := rp.evaluate(MM)) and m['nodes'] > 3 and m, 30)
        R.check('원격 — 개요의 마인드맵', rm and rm['root'] == '구리 과제', rm)
        size = rp.evaluate("() => ({ w: innerWidth, h: innerHeight })")
        R.check('— 덱스 창(1600×772) 그대로 — 마인드맵이 화면을 넓히지 않는다', size == {'w': 1600, 'h': 772}, size)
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
