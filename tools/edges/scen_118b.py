"""0.118.0 사람 시나리오 b — 원격 모드(D229) 서버의 문: 바깥에서 오는 요청, 두 기기, 끊김과 다시 시작.

1. 바깥에서 오는 요청 (HTTP 로 바로) — Access 머리·이메일(대소문자)·형식 틀린 토큰·다른 Host·페이지 토큰·다른 사이트의 POST,
   프로젝트 밖·숨김 경로, remote_roots 밖·설정 폴더·\\\\서버·정션, 집 PC 에 닿는 API·터미널, 원격 설정 열쇠는 화면에서 못 바꾼다,
   최근 목록·한 일에 집 PC 의 다른 것이 섞이지 않는다.
2. 두 기기 — 노트북과 태블릿이 같은 문서를 연다. 한쪽에서 고친 줄이 다른 쪽에 보이고, 둘 다 편집 모드면 나중에 저장하는 쪽이 묻는다.
3. 로그인 시간이 지났다 — Cloudflare 가 로그인 쪽으로 돌려 요청이 실패하면 F5 로 다시 로그인하라고 알린다.
4. 집 PC 의 Lectern 이 다시 시작됐다 — 열려 있던 화면은 F5 를 알리고, F5 를 누르면 보던 탭으로 돌아와 다시 고칠 수 있다."""
import json
import socket
import subprocess
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, check, expect, fails, report, serve_remote, stop, until

HOST = 'lectern.example.com'
USER = 'me@example.com'

base = Path(tempfile.mkdtemp(prefix='lec-scen118b-'))
roots = base / 'Works'
proj = roots / '시장-조사'
config = roots / '설정'   # 설정 폴더가 remote_roots 안에 있는 PC — 원격에서 설정 폴더(와 그것을 품은 폴더)는 열지 않는다
(proj / '문서').mkdir(parents=True)
(base / 'outside').mkdir()
(base / 'outside' / '비밀.md').write_text('# 밖의 비밀\n', encoding='utf-8')
MEMO = proj / '문서' / '회의.md'
MEMO.write_text('# 회의\n\n첫째 안건.\n\n둘째 안건.\n\n셋째 안건.\n', encoding='utf-8')
(proj / 'README.md').write_text('# 시장 조사\n\n[회의](문서/회의.md)\n', encoding='utf-8')
(proj / '.env').write_text('TOKEN=비밀\n', encoding='utf-8')
(roots / '다른' / '하위').mkdir(parents=True)
(roots / '다른' / '하위' / 'a.md').write_text('# 가\n', encoding='utf-8')
junction = roots / '바로가기'
subprocess.run(['cmd', '/c', 'mklink', '/J', str(junction), str(base / 'outside')], capture_output=True)

# 집 PC 의 Claude Code 기록 — 원격의 한 일에는 나오지 않아야 한다 (개인 폴더)
home = config / 'home'
(home / '.claude').mkdir(parents=True)
(home / '.claude' / 'history.jsonl').write_text(json.dumps({'display': '집에서 시킨 일', 'pastedContents': {}, 'timestamp': int(time.time() * 1000),
                                                             'project': str(proj), 'sessionId': 's-1'}, ensure_ascii=False) + '\n', encoding='utf-8')

SETTINGS = {'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)], 'language': 'ko', 'toc_visible': False,
            'recent': [str(base / 'outside'), str(roots / '다른')]}
CONF_FILE = config / 'remote' / 'config.json'
TOAST = "() => document.querySelector('#lec-toast')?.textContent || ''"
H1 = "() => document.querySelector('#lec-view h1')?.textContent.trim() || ''"

server, url, port = serve_remote(proj, config, SETTINGS)


def call(method, path, headers=None, body=None):
    """(상태, JSON 이나 글)"""
    data = json.dumps(body).encode() if body is not None else None
    h = {'Content-Type': 'application/json'} if data else {}
    req = urllib.request.Request(url + path.lstrip('/'), data=data, method=method, headers=h | (headers or {}))
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
            code = r.status
    except urllib.error.HTTPError as e:
        raw, code = e.read(), e.code
    try:
        return code, json.loads(raw)
    except ValueError:
        return code, raw.decode('utf-8', 'replace')


def access(email=USER):
    return {'Cf-Access-Jwt-Assertion': access_jwt(email)}


def page_token():
    _, page = call('GET', '/', access())
    import re
    return re.search(r'<meta name="lec-token" content="([^"]+)"', page)[1]


def memo():
    for _ in range(50):
        try:
            return MEMO.read_text(encoding='utf-8')
        except OSError:
            time.sleep(0.02)
    return MEMO.read_text(encoding='utf-8')


try:
    print('[1. 바깥에서 오는 요청]')
    code, got = call('GET', '/')
    check('Access 머리가 없으면 403 — 한국어 까닭', code == 403 and 'Access' in str(got), (code, str(got)[:80]))
    check('허락하지 않은 이메일은 403', call('GET', '/', access('other@example.com'))[0] == 403)
    check('이메일 대소문자는 가리지 않는다 (Access 가 주는 모양 그대로)', call('GET', '/', access('Me@Example.COM'))[0] == 200)
    check('형식이 틀린 토큰은 403', call('GET', '/', {'Cf-Access-Jwt-Assertion': 'abc.def'})[0] == 403
          and call('GET', '/', {'Cf-Access-Jwt-Assertion': 'a.!!!.c'})[0] == 403)
    check('다른 Host(DNS 리바인딩)는 403', call('GET', '/', access() | {'Host': 'evil.example.net'})[0] == 403)
    check('터널이 넘기는 공개 Host 는 받는다', call('GET', '/', access() | {'Host': HOST})[0] == 200)
    tok = page_token()
    H = access() | {'X-Token': tok}
    code, got = call('GET', '/api/state', H)
    check('페이지의 토큰으로 /api', code == 200 and got.get('remote', {}).get('host') == HOST, (code, str(got)[:120]))
    pid = got['active'] if code == 200 else ''
    code, got = call('GET', '/api/state', access())
    check('토큰이 없으면 403 (다시 시작 안내가 아니다)', code == 403 and got.get('code') != 'restarted', got)
    code, got = call('GET', '/api/state', access() | {'X-Token': 'old-token'})
    check('지난 토큰이면 403 과 다시 시작 안내 (code restarted)', code == 403 and got.get('code') == 'restarted' and 'F5' in got.get('error', ''), got)
    check('다른 사이트에서 보낸 POST 는 403', call('POST', '/api/config', H | {'Origin': 'https://evil.example.net'}, {'font_scale': 1.2})[0] == 403)
    check('Origin 이 없는 POST 도 403', call('POST', '/api/config', H, {'font_scale': 1.2})[0] == 403)
    OK = H | {'Origin': f'https://{HOST}'}
    check('Lectern 페이지(https://공개 이름)의 POST 는 받는다', call('POST', '/api/config', OK, {'font_scale': 1.1})[0] == 200)
    before = json.loads(CONF_FILE.read_text(encoding='utf-8'))
    call('POST', '/api/config', OK, {'remote_terminal': True, 'remote_roots': ['C:\\'], 'remote_users': ['x@evil.net'], 'remote_host': 'evil.net'})
    after = json.loads(CONF_FILE.read_text(encoding='utf-8'))
    check('원격 설정 열쇠는 화면에서 바꾸지 못한다 (파일에서만)', all(after.get(k) == before.get(k) for k in ('remote_terminal', 'remote_roots', 'remote_users', 'remote_host')),
          {k: after.get(k) for k in ('remote_terminal', 'remote_roots', 'remote_users', 'remote_host')})

    code, _ = call('GET', f'/api/source?p={pid}&path=..%2F..%2Foutside%2F%EB%B9%84%EB%B0%80.md', H)
    check('프로젝트 밖 경로(../)는 읽지 못한다', code in (400, 403, 404), code)
    code, _ = call('GET', f'/doc/{pid}/..%2F..%2Foutside%2F%EB%B9%84%EB%B0%80.md', access())
    check('/doc 으로도 밖은 404', code in (400, 403, 404), code)
    code, _ = call('GET', f'/doc/{pid}/.env', access())
    check('숨김 파일(.env)은 404', code == 404, code)
    code, got = call('GET', f'/doc/{pid}/README.md', access())
    check('프로젝트 안 파일은 /doc 으로 받는다', code == 200 and '시장 조사' in str(got), code)

    def open_folder(path):
        return call('POST', '/api/open', OK, {'path': str(path)})
    code, got = open_folder(base / 'outside')
    check('remote_roots 밖의 폴더는 열지 않는다 — 까닭에 remote_roots', code >= 400 and 'remote_roots' in str(got), (code, got))
    code, got = open_folder(config)
    check('설정 폴더는 열지 않는다 (원격 설정 파일을 지키려고)', code >= 400, (code, got))
    code, got = open_folder(roots)
    check('설정 폴더를 품은 폴더도 열지 않는다', code >= 400, (code, got))
    t0 = time.monotonic()
    code, got = open_folder('\\\\nohost.invalid\\share')
    check('\\\\서버 경로는 묻지도 않고 거절 (Windows 가 접속하지 않게)', code >= 400 and time.monotonic() - t0 < 3, (code, round(time.monotonic() - t0, 1)))
    if junction.exists():
        code, got = open_folder(junction)
        check('remote_roots 안의 정션이 밖을 가리키면 열지 않는다', code >= 400, (code, got))
    code, got = open_folder(roots / '다른' / '하위')
    check('remote_roots 안의 하위 폴더는 연다', code == 200, (code, got))

    pc = [('GET', f'/api/ai-status?p={pid}', None), ('GET', f'/api/raw/list?p={pid}', None), ('POST', '/api/open-config', {}),
          ('POST', '/api/reveal', {'p': pid, 'path': 'README.md'}), ('POST', '/api/open-external', {'p': pid, 'path': 'README.md'}),
          ('POST', '/api/files/copy', {'p': pid, 'paths': ['README.md']}), ('POST', '/api/files/paste', {'p': pid, 'dir': ''}),
          ('POST', '/api/html-export/open', {'p': pid, 'path': 'x.html'})]
    res = {path.split('?')[0]: call(m, path, OK, body) for m, path, body in pc}
    check('집 PC 의 화면·클립보드·개인 폴더에 닿는 API 는 모두 403 과 까닭', all(c == 403 and '원격 모드' in str(g) for c, g in res.values()),
          {k: (c, str(g)[:40]) for k, (c, g) in res.items()})
    code, got = call('POST', '/api/term/open', OK, {'p': pid, 'cols': 80, 'rows': 24})
    check('터미널은 꺼져 있다 — 까닭에 remote_terminal', code == 403 and 'remote_terminal' in str(got), (code, got))
    code, got = call('GET', '/api/recent', H)
    rec = got.get('recent', []) if isinstance(got, dict) else []
    check('최근 목록에는 remote_roots 안의 것만', str(base / 'outside') not in rec and str(roots / '다른') in rec, rec)
    today = time.strftime('%Y-%m-%d')
    code, got = call('GET', f'/api/activity?from={today}&to={today}&p={pid}', H)
    check('한 일 — Claude Code 기록(집 PC 의 개인 폴더)은 읽지 않는다', code == 200 and got.get('claude') is False and '집에서 시킨 일' not in json.dumps(got, ensure_ascii=False),
          (code, str(got)[:160]))

    with sync_playwright() as p:
        b = p.chromium.launch()
        hdr = access()
        laptop = b.new_context(viewport={'width': 1366, 'height': 900}, locale='ko-KR', extra_http_headers=hdr)
        tablet = b.new_context(viewport={'width': 1024, 'height': 1300}, locale='ko-KR', extra_http_headers=hdr, has_touch=True)
        errors = []
        dialogs = []

        def page_of(ctx, name):
            pg = ctx.new_page()
            pg.on('pageerror', lambda e: errors.append(f'{name}: {str(e)[:300]}'))

            def on_dialog(d):
                dialogs.append((name, d.message))
                d.dismiss() if '덮어쓸까요' in d.message else d.accept()
            pg.on('dialog', on_dialog)
            pg.goto(url)
            pg.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
            pg.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
            pg.locator('.lec-tab', has_text='시장-조사').click()   # 1 에서 연 '하위' 탭이 골라져 있다
            until(pg, lambda: pg.evaluate("() => window.__S.tab?.name") == '시장-조사', 8000)
            return pg

        def open_memo(pg):
            pg.evaluate("() => window.__emit('open', { type: 'doc', path: '문서/회의.md' })")
            return until(pg, lambda: pg.evaluate(H1) == '회의', 15000)

        def line_edit(pg, has, add):
            pg.locator('#lec-view p', has_text=has).click()
            pg.keyboard.press('F2')
            pg.wait_for_selector('#lec-view .lec-line-edit', timeout=5000)
            pg.keyboard.press('End')
            pg.keyboard.type(add)
            pg.keyboard.press('Enter')

        print('[2. 두 기기]')
        a = page_of(laptop, '노트북')
        t = page_of(tablet, '태블릿')
        check('노트북과 태블릿이 같은 문서를 연다', open_memo(a) and open_memo(t))
        line_edit(a, '첫째 안건', ' (노트북)')
        expect(a, '노트북에서 고친 줄 — 파일에', lambda: '첫째 안건. (노트북)' in memo(), memo)
        expect(t, '— 태블릿 화면에도 보인다', lambda: t.locator('#lec-view p', has_text='(노트북)').count() == 1, ms=10000)
        line_edit(t, '둘째 안건', ' (태블릿)')
        expect(t, '태블릿에서 고친 줄 — 파일에, 노트북의 것도 남는다', lambda: '둘째 안건. (태블릿)' in memo() and '(노트북)' in memo(), memo)
        expect(a, '— 노트북 화면에도 보인다', lambda: a.locator('#lec-view p', has_text='(태블릿)').count() == 1, ms=10000)

        for pg in (a, t):
            pg.locator('#lec-view p', has_text='셋째 안건').click()
            pg.keyboard.press('Control+e')
            pg.wait_for_selector('.CodeMirror', timeout=15000)
            pg.keyboard.press('Control+End')
        a.keyboard.type('노트북의 결론.')
        a.keyboard.press('Control+s')
        expect(a, '둘 다 편집 모드 — 먼저 저장한 노트북의 글', lambda: '노트북의 결론.' in memo(), memo)
        t.wait_for_timeout(600)
        t.keyboard.type('태블릿의 결론.')
        n = len(dialogs)
        t.keyboard.press('Control+s')
        expect(t, '— 나중에 저장하는 태블릿은 덮어쓸지 묻는다', lambda: any(w == '태블릿' and '바뀌었습니다' in m for w, m in dialogs[n:]), lambda: dialogs[n:], ms=8000)
        t.wait_for_timeout(500)
        check('— 덮어쓰지 않으면 노트북의 글이 남는다', '노트북의 결론.' in memo() and '태블릿의 결론.' not in memo(), memo())
        for pg in (a, t):
            if pg.locator('.CodeMirror').count():
                pg.keyboard.press('Escape')
                pg.wait_for_selector('.CodeMirror', state='detached', timeout=8000)

        print('[3. 로그인 시간이 지났다]')
        t.route('**/api/**', lambda r: r.abort())   # Cloudflare 가 로그인 쪽으로 돌린 요청 — fetch 가 실패한다
        t.evaluate("() => window.__emit('open', { type: 'doc', path: 'README.md' })")
        expect(t, '요청이 실패하면 F5 로 다시 로그인하라고 알린다', lambda: '로그인' in t.evaluate(TOAST) and 'F5' in t.evaluate(TOAST), lambda: t.evaluate(TOAST), ms=10000)
        t.unroute('**/api/**')
        t.reload()
        t.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        check('— F5 로 다시 쓴다', t.locator('#lec-tree .row', has_text='회의').count() + t.locator('#lec-tree .row', has_text='문서').count() >= 1)

        print('[4. 집 PC 의 Lectern 이 다시 시작됐다]')
        server.terminate()
        server.wait(10)
        for _ in range(40):   # 같은 포트를 다시 쓸 수 있을 때까지
            with socket.socket() as s:
                try:
                    s.bind(('127.0.0.1', port))
                    break
                except OSError:
                    time.sleep(0.25)
        server, _, _ = serve_remote(proj, config, port=port)
        a.evaluate("() => window.__emit('open', { type: 'doc', path: 'README.md' })")
        expect(a, '열려 있던 화면 — 다시 시작됐다고, F5 를 누르라고 알린다', lambda: '다시 시작됐습니다' in a.evaluate(TOAST), lambda: a.evaluate(TOAST), ms=10000)
        a.reload()
        a.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        a.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
        check('— F5 를 누르면 보던 프로젝트 탭으로', a.locator('.lec-tab', has_text='시장-조사').count() == 1)
        check('— 다시 고칠 수 있다 (새 토큰)', open_memo(a))
        line_edit(a, '셋째 안건', ' (다시 시작한 뒤)')
        expect(a, '— 그 줄만 저장', lambda: '셋째 안건. (다시 시작한 뒤)' in memo() and '(노트북)' in memo() and '(태블릿)' in memo(), memo)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    if junction.exists():
        subprocess.run(['cmd', '/c', 'rmdir', str(junction)], capture_output=True)
    stop(server, base)

report()
