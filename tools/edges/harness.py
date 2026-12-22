"""가장자리 점검의 공통 부분: 결과 세기, 브라우저 모드 서버 띄우고 끝내기, 기다리기, 실패했을 때 남기는 것.

묶음(tools/edges/*.py)은 이 파일을 맨 먼저 불러온다. 불러오면 playwright 의 페이지를 지켜본다 —
- 실패한 점검과 묶음을 멈춘 예외마다 그때의 화면을 ui-shots/edges/ 에 남긴다 (묶음마다 처음 몇 개만).
- 화면의 스크립트 오류와 콘솔 오류를 모아 두었다가 실패하면 끝에 보인다. 점검 서버가 남긴 오류도 그렇다.
- LECTERN_TEST_SLOW(기본 1)를 고정 시간 대기와 기다리는 한도에 곱한다 — 느린 PC·CI 러너에서 2 로 준다.

새 점검은 고정 시간(wait_for_timeout) 뒤에 한 번 읽지 말고 until 로 조건을 기다린다. PC 가 바쁘면 그 시간이 모자란다
(2026-11-11 되풀이 시험: 전체를 돌린 4번 중 2번, 다른 일을 함께 돌릴 때만 실패했다).
"""
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITE = Path(sys.argv[0]).stem
EDITION = 'studio' if Path(sys.argv[0]).resolve().parent == ROOT / 'studio' / 'edges' else 'lectern'   # studio/edges 의 묶음은 Studio 판으로 (D256)
SHOTS = ROOT / 'ui-shots' / 'edges'
SLOW = max(1.0, float(os.environ.get('LECTERN_TEST_SLOW') or 1))
MAX_SHOTS = 4
fails: list[str] = []
_count = 0
_pages: list = []          # 묶음이 연 페이지 (가장 나중 것이 지금 보는 화면)
_page_errors: list[str] = []
_shots = 0
_server_log: Path | None = None


def _snap(label: str) -> None:
    """지금 화면을 남긴다 — 실패의 까닭을 다시 돌리지 않고 보려고"""
    global _shots
    if _shots >= MAX_SHOTS:
        return
    for page in reversed(_pages):
        try:
            if page.is_closed():
                continue
            SHOTS.mkdir(parents=True, exist_ok=True)
            _shots += 1
            path = SHOTS / f'{SUITE}-{_shots}.png'
            page.screenshot(path=str(path), timeout=5000)
            print(f'       화면: {path}  ({label[:60]})', flush=True)
        except Exception as e:   # 화면을 못 남겨도 점검은 이어 간다
            print(f'       화면을 남기지 못함: {str(e)[:80]}', flush=True)
        return


# ---- 터미널 시나리오의 AI 도구 흉내 (D239) ----------------------------------------------------
# Claude Code 처럼 붙여넣기 모드를 켜고 키를 읽는다 (Ink 처럼 읽을 때마다 따로 — 홀로 온 ESC 는 Esc 키). 한 일은 <<표시|값>> 한 줄로 찍는다:
# READY, ASK#n|요청(repr — 길면 길이·sha1·앞뒤), DONE|n, MENU, AT|번호, PICK|고른 것, CANCEL, WORK|n, INTERRUPTED|n, QUEUED|n,
# MODE|default·plan·auto (Shift+Tab), ESC|idle, HIST|up·down (빈 칸의 ↑·↓), TAB, CLEAR·CTRLC (Ctrl+C), BYE.
# 요청에 '고를' 이 있으면 고르는 창(↑·↓·Enter·Esc), '오래' 가 있으면 4초 일한다 (그사이 Esc·Ctrl+C 로 멈춤, 친 글은 칸에 쌓이고 Enter 는 줄을 선다).
# 'QUIT' 을 보내면 끝난다.
MINI_AI = r'''
import ctypes, hashlib, os, queue, sys, threading, time
k = ctypes.windll.kernel32
h = k.GetStdHandle(-10)
old = ctypes.c_uint32()
k.GetConsoleMode(h, ctypes.byref(old))
k.SetConsoleMode(h, 0x0200)   # ENABLE_VIRTUAL_TERMINAL_INPUT 만 — 받은 그대로
k.SetConsoleCP(65001)
sys.stdout.reconfigure(encoding='utf-8')


def say(tag, value=''):
    sys.stdout.write(f'<<{tag}|{value}>>\r\n')
    sys.stdout.flush()


reads = queue.Queue()


def reader():
    while True:
        b = os.read(0, 65536)
        reads.put(b.decode('utf-8', 'replace') if b else None)
        if not b:
            return


threading.Thread(target=reader, daemon=True).start()
MODES = ['default', 'plan', 'auto']
CHOICES = ['예', '아니오', '나중에']
st = {'mode': 0, 'line': '', 'n': 0, 'state': 'idle', 'pick': 0, 'until': 0.0, 'queued': [], 'paste': None, 'carry': ''}


def shown(text):
    if len(text) <= 400:
        return repr(text)[1:-1]
    return f"len={len(text)} sha={hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]} head={repr(text[:20])[1:-1]} tail={repr(text[-20:])[1:-1]}"


def submit(text):
    st['n'] += 1
    say(f"ASK#{st['n']}", shown(text))
    if text.strip() == 'QUIT':
        raise SystemExit
    if '고를' in text:
        st['state'], st['pick'] = 'choose', 0
        say('MENU', ' '.join(f'{i + 1}.{c}' for i, c in enumerate(CHOICES)))
    elif '오래' in text:
        st['state'], st['until'] = 'work', time.time() + 4
        say('WORK', st['n'])
    else:
        say('DONE', st['n'])


def key(tok):
    s = st['state']
    if s == 'choose':
        if tok in ('\x1b[A', '\x1bOA', '\x1b[B', '\x1bOB'):
            st['pick'] = (st['pick'] + (-1 if tok[-1] == 'A' else 1)) % len(CHOICES)
            say('AT', st['pick'] + 1)
        elif tok == '\r':
            st['state'] = 'idle'
            say('PICK', CHOICES[st['pick']])
        elif tok == 'ESC':
            st['state'] = 'idle'
            say('CANCEL')
        return
    if s == 'work' and tok in ('ESC', '\x03'):
        st['state'] = 'idle'
        st['queued'].clear()
        say('INTERRUPTED', st['n'])
        return
    if tok == '\r':
        text, st['line'] = st['line'], ''
        if not text.strip():
            say('EMPTY')
        elif s == 'work':
            st['queued'].append(text)
            say('QUEUED', len(st['queued']))
        else:
            submit(text)
    elif tok == 'ESC':
        say('ESC', s)
    elif tok == '\x1b[Z':
        st['mode'] = (st['mode'] + 1) % len(MODES)
        say('MODE', MODES[st['mode']])
    elif tok in ('\x1b[A', '\x1bOA', '\x1b[B', '\x1bOB'):
        say('HIST', 'up' if tok[-1] == 'A' else 'down')
    elif tok == '\t':
        say('TAB')
    elif tok == '\x03':
        if st['line']:
            st['line'] = ''
            say('CLEAR')
        else:
            say('CTRLC')
    elif tok in ('\x7f', '\x08'):
        st['line'] = st['line'][:-1]
    elif tok == '\n':
        st['line'] += '\n'   # Ctrl+J — 새 줄
    elif len(tok) == 1 and tok >= ' ':
        st['line'] += tok


def feed(chunk):
    """읽은 것 하나를 키로 — 붙여넣기 표시 사이는 글로 (읽기를 넘어 이어진다), 홀로 온 ESC 는 Esc 키"""
    s = st['carry'] + chunk
    st['carry'] = ''
    i = 0
    while i < len(s):
        if st['paste'] is not None:
            end = s.find('\x1b[201~', i)
            if end < 0:
                tail = s[i:]
                for cut in range(5, 1, -1):   # 끝 표시의 앞부분(ESC[ …)이 이 읽기의 끝이면 다음 읽기와 잇는다
                    if tail.endswith('\x1b[201~'[:cut]):
                        st['paste'] += tail[:-cut]
                        st['carry'] = tail[-cut:]
                        return
                if tail.endswith('\x1b'):   # 홀로 온 ESC 는 붙여넣기 중에도 Esc 키 (Ink 처럼 읽기마다)
                    st['paste'] += tail[:-1]
                    key('ESC')
                    return
                st['paste'] += tail
                return
            st['line'] += st['paste'] + s[i:end]
            st['paste'] = None
            i = end + 6
            continue
        if s.startswith('\x1b[200~', i):
            st['paste'] = ''
            i += 6
            continue
        ch = s[i]
        if ch == '\x1b':
            if i + 1 >= len(s) or s[i + 1] == '\x1b':
                key('ESC')
                i += 1
                continue
            if s[i + 1] in '[O':
                j = i + 2
                while j < len(s) and not ('@' <= s[j] <= '~' and (s[i + 1] == 'O' or s[j] not in '0123456789;')):
                    j += 1
                if j >= len(s):
                    st['carry'] = s[i:]   # 아직 덜 온 순서
                    return
                key(s[i:j + 1])
                i = j + 1
                continue
            key('ESC')   # Alt+글자 — 여기서는 Esc 와 글자
            i += 1
            continue
        key(ch)
        i += 1


sys.stdout.write('\x1b[?2004h')
say('READY')
try:
    while True:
        try:
            chunk = reads.get(timeout=0.05)
        except queue.Empty:
            if st['state'] == 'work' and time.time() >= st['until']:
                st['state'] = 'idle'
                say('DONE', st['n'])
                while st['queued'] and st['state'] == 'idle':
                    submit(st['queued'].pop(0))
            continue
        if chunk is None:
            break
        feed(chunk)
except SystemExit:
    pass
finally:
    sys.stdout.write('\x1b[?2004l')
    say('BYE')
    k.SetConsoleMode(h, old.value)
'''.lstrip()

TERM_TEXT = """(n) => import('/static/js/store.js').then((m) => { const term = (m.S.tab?.terms || []).find((x) => x.n === n); if (!term) return '';
  const b = term.xterm.buffer.active; let out = ''; for (let i = 0; i < b.length; i++) out += b.getLine(i).translateToString(true) + (b.getLine(i + 1)?.isWrapped ? '' : '\\n'); return out; })"""


def mini_ai(folder) -> Path:
    """AI 도구 흉내(MINI_AI)를 folder 에 쓰고 그 경로 — 터미널 시나리오가 `& "python" "경로"` 로 띄운다"""
    path = Path(folder) / 'mini_ai.py'
    path.write_text(MINI_AI, encoding='utf-8')
    return path


def ai_events(page, n=0):
    """n 번 터미널(0 이 1번)의 화면 기록에서 AI 도구 흉내가 찍은 것 [(표시, 값)] — 줄이 꺾여도 빈칸을 빼고 잇는다 (값의 빈칸은 빠진다)"""
    import re
    text = ''.join(page.evaluate(TERM_TEXT, n).split())
    return [(m.group(1), m.group(2)) for m in re.finditer(r'<<([A-Z#0-9]+)\|(.*?)>>', text)]


_clipboard_lock = None


def hold_clipboard() -> None:
    """이 묶음이 끝날 때까지 Windows 클립보드를 혼자 쓴다 (D203 — 파일 목록을 주고받는 묶음). ui_edges -j 로 동시에 도는 묶음끼리
    클립보드가 섞이지 않게, 임시 폴더의 잠금 파일을 잡는다 — 프로세스가 끝나면 Windows 가 풀어 준다"""
    global _clipboard_lock
    if sys.platform != 'win32' or _clipboard_lock:
        return
    import msvcrt
    import tempfile
    f = open(Path(tempfile.gettempdir()) / 'lectern-edges-clipboard.lock', 'a+')   # noqa: SIM115 — 묶음이 끝날 때까지 연다
    while True:
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            break
        except OSError:
            time.sleep(0.5)
    _clipboard_lock = f


def check(name, cond, detail=''):
    global _count
    _count += 1
    print(f"  {'ok  ' if cond else 'FAIL'} {name}{'' if cond else f' — {detail}'}", flush=True)
    if not cond:
        fails.append(name)
        _snap(name)


def until(page, fn, ms=6000, step=50):
    """fn() 이 참이 될 때까지 기다려 그 값을 돌려준다 (끝내 거짓이면 마지막 값). 고정 시간 대기 대신 쓴다.
    fn 이 글자면 페이지 안에서 돌리는 식이다"""
    raw = (lambda: page.evaluate(fn)) if isinstance(fn, str) else fn

    def get():
        try:
            return raw()
        except (PermissionError, FileNotFoundError):   # 앱이 파일을 바꿔 끼우는 그 순간에 읽음 (Windows — ReplaceFileW 는 이름이 잠깐 없다) — 아직으로 치고 다시 본다
            return None
    end = time.monotonic() + ms * SLOW / 1000
    got = get()
    while not got and time.monotonic() < end:
        page.wait_for_timeout(step / SLOW)   # wait_for_timeout 에 SLOW 가 곱해지므로 여기서는 나눈다
        got = get()
    return got


def expect(page, name, fn, detail=None, ms=6000):
    """조건을 기다렸다가 판정하는 check — fn 은 until 과 같다. detail 은 실패했을 때 보일 값(함수면 그때 부른다)"""
    got = until(page, fn, ms)
    check(name, bool(got), '' if got else detail() if callable(detail) else detail if detail is not None else got)
    return got


# 우클릭 메뉴 (D248): 드문 항목은 옆으로 펼치는 하위 메뉴(더 보기 ▸ · 표 고치기 ▸ · 이 장 ▸ …)에 있다
# 메뉴 항목의 이름 — 보통 항목은 <span>, 한 줄에 칸 여럿(서식·형광펜·글자색 — D248)의 칸은 aria-label ('형광펜 — 분홍')
_NAME = "(b) => (b.querySelector('span')?.textContent ?? b.getAttribute('aria-label') ?? b.textContent).trim()"
_KEY = "(b) => `[data-i='${b.dataset.i}']` + (b.dataset.c != null ? `[data-c='${b.dataset.c}']` : '')"
_MENU_FIND = f"""([label, exact]) => {{
  const name = {_NAME}, key = {_KEY};
  const hit = (box) => [...box.querySelectorAll('button[data-i]')].find((b) => exact ? name(b) === label : name(b).includes(label));
  const menu = document.querySelector('#lec-menu');
  if (!menu || menu.hidden) return 'no-menu';
  const top = hit(menu);
  if (top) return 'top:' + key(top);
  return 'subs:' + [...menu.querySelectorAll('button.has-sub')].map((b) => b.dataset.i).join(',');
}}"""
_SUB_FIND = f"""([label, exact]) => {{ const name = {_NAME}, key = {_KEY};
  const b = [...document.querySelectorAll('#lec-submenu button[data-i]')].find((b) => exact ? name(b) === label : name(b).includes(label));
  return b ? key(b) : null; }}"""
_NAMES = f"(sel) => [...document.querySelectorAll(sel + ' button[data-i]')].map({_NAME})"


def _sub_of(page, i):
    """하위 메뉴가 i 번 항목의 것으로 열릴 때까지 — 다른 ▸ 의 하위 메뉴가 떠 있으면 140ms 뒤에 바뀐다"""
    return until(page, f"() => !document.querySelector('#lec-submenu').hidden && document.querySelector(\"#lec-menu button[data-i='{i}']\")?.getAttribute('aria-expanded') === 'true'", 2000)


def menu_items(page, sub=True):
    """떠 있는 우클릭 메뉴의 항목 이름들 — sub 면 하위 메뉴(▸)의 것까지 (펼쳐 읽고 닫는다)"""
    names = page.evaluate(_NAMES, '#lec-menu')
    if not sub:
        return names
    for i in page.evaluate("() => [...document.querySelectorAll('#lec-menu button.has-sub')].map((b) => b.dataset.i)"):
        page.locator(f"#lec-menu button[data-i='{i}']").hover()
        _sub_of(page, i)
        names += page.evaluate(_NAMES, '#lec-submenu')
    return names


def menu_pick(page, label, exact=False, click=True):
    """떠 있는 우클릭 메뉴에서 이름으로 항목을 찾아 누른다 — 맨 위에 없으면 하위 메뉴(▸)를 차례로 펼쳐 찾는다.
    찾으면 그 버튼의 locator (click=False 면 누르지 않고 펼친 채), 없으면 None"""
    got = until(page, lambda: page.evaluate(_MENU_FIND, [label, exact]) != 'no-menu' and page.evaluate(_MENU_FIND, [label, exact]), 3000)
    if not got or got == 'no-menu':
        return None
    if got.startswith('top:'):
        btn = page.locator(f"#lec-menu button{got[4:]}")
        if click:
            btn.click()
        return btn
    for i in [x for x in got[5:].split(',') if x]:
        page.locator(f"#lec-menu button[data-i='{i}']").hover()
        if not _sub_of(page, i):
            continue
        idx = page.evaluate(_SUB_FIND, [label, exact])
        if idx is not None:
            btn = page.locator(f"#lec-submenu button{idx}")
            if click:
                btn.click()
            return btn
    return None


def menu_click(page, label, exact=False):
    """menu_pick 처럼 누르되, 없으면 예외 — 예전의 page.locator('#lec-menu button', has_text=…).click() 자리 (D248 — 하위 메뉴까지 찾는다)"""
    btn = menu_pick(page, label, exact=exact)
    if btn is None:
        shown = page.evaluate(_NAMES, '#lec-menu') if page.locator('#lec-menu').is_visible() else 'no-menu'
        raise AssertionError(f'메뉴에 {label!r} 이 없습니다 — {shown}')
    return btn


def _watch_pages() -> None:
    """playwright 의 페이지를 지켜본다: 연 페이지를 적어 두고, 대기 시간에 SLOW 를 곱하고, 예외로 끝나면 화면을 남긴다"""
    try:
        from playwright.sync_api import Browser, BrowserContext, Page
        from playwright.sync_api._context_manager import PlaywrightContextManager
    except ImportError:
        return

    def note(page):
        _pages.append(page)
        page.on('pageerror', lambda e: _page_errors.append(f'스크립트 오류: {str(e)[:300]}'))
        page.on('console', lambda m: _page_errors.append(f'콘솔: {m.text[:300]}') if m.type == 'error' else None)
        if SLOW > 1:
            page.set_default_timeout(30000 * SLOW)
        return page

    for cls in (Browser, BrowserContext):
        def new_page(self, *args, _orig=cls.new_page, **kwargs):
            return note(_orig(self, *args, **kwargs))
        cls.new_page = new_page

    if SLOW > 1:
        sleep = Page.wait_for_timeout
        Page.wait_for_timeout = lambda self, timeout, _orig=sleep: _orig(self, timeout * SLOW)
        for name in ('wait_for_function', 'wait_for_selector'):
            def waiter(self, *args, _orig=getattr(Page, name), **kwargs):
                if kwargs.get('timeout'):
                    kwargs['timeout'] = kwargs['timeout'] * SLOW
                return _orig(self, *args, **kwargs)
            setattr(Page, name, waiter)

    leave = PlaywrightContextManager.__exit__

    def exit_(self, exc_type, exc, tb, _orig=leave):
        if exc_type is not None:   # 묶음이 예외로 멈춤 — 브라우저가 닫히기 전에
            _snap(f'{exc_type.__name__}: {exc}')
        return _orig(self, exc_type, exc, tb)
    PlaywrightContextManager.__exit__ = exit_


_watch_pages()


def serve(proj, config, env=None):
    """proj 를 여는 서버를 띄운다. 설정은 config 폴더에 (설치된 Lectern 과 섞이지 않게). (서버, 주소, 포트).
    AI 설정의 지금 상태(D159)가 읽는 개인 폴더도 config 폴더 안의 home 으로 — 이 PC 의 실제 ~/.claude 를 읽지 않게. env 로 바꾼다
    서버가 뜨지 않으면 그 자리에서 멈춘다 — 뜨지 않은 서버로 점검을 이어 가면 까닭 모를 시간 초과만 남는다"""
    global _server_log
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    Path(config).mkdir(parents=True, exist_ok=True)
    mark_seen(config)
    _server_log = Path(config) / 'server.log'
    log = _server_log.open('w', encoding='utf-8', errors='replace')
    server = subprocess.Popen([sys.executable, str(ROOT / 'tools' / 'quiet_app.py'), '--browser', '--port', str(port), str(proj)], cwd=ROOT,
                              env=os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8', 'LECTERN_HOME': str(Path(config) / 'home'), 'LECTERN_TEST_EDITION': EDITION} | (env or {}),
                              stdout=log, stderr=subprocess.STDOUT)
    log.close()
    url = f'http://127.0.0.1:{port}/'
    end = time.monotonic() + 30 * SLOW
    while time.monotonic() < end:
        try:
            urllib.request.urlopen(url + 'api/state', timeout=1)
            return server, url, port
        except Exception:
            if server.poll() is not None:
                break
            time.sleep(0.3)
    server.kill()
    print(f'점검 서버가 뜨지 않았습니다 (포트 {port}, 종료 코드 {server.poll()})', flush=True)
    _show_server_log()
    sys.exit(1)


def access_jwt(email):
    """원격 모드(D229) 점검의 Cloudflare Access 토큰 머리 — Lectern 은 서명을 보지 않고(cloudflared 가 본다) email 만 읽는다"""
    import base64
    import json

    def enc(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b'=').decode()
    return f"{enc({'alg': 'RS256'})}.{enc({'email': email})}.sig"


def serve_remote(proj, config, settings=None, port=None, env=None):
    """원격 모드(D229 — --remote)로 proj 를 여는 서버. settings 를 주면 설정 폴더의 remote\\config.json 에 쓴다 (remote_users 의
    첫 이메일로 뜬 것을 확인한다). port 를 주면 그 포트로 — 서버를 다시 띄우는 시험. (서버, 주소, 포트)"""
    import json
    global _server_log
    remote_conf = Path(config) / 'remote' / 'config.json'
    if settings is not None:
        remote_conf.parent.mkdir(parents=True, exist_ok=True)
        remote_conf.write_text(json.dumps(settings, ensure_ascii=False), encoding='utf-8')
    user = json.loads(remote_conf.read_text(encoding='utf-8'))['remote_users'][0]
    if port is None:
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
    _server_log = Path(config) / 'server.log'
    log = _server_log.open('a', encoding='utf-8', errors='replace')
    server = subprocess.Popen([sys.executable, str(ROOT / 'tools' / 'quiet_app.py'), '--remote', '--port', str(port), str(proj)], cwd=ROOT,
                              env=os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8', 'LECTERN_HOME': str(Path(config) / 'home'), 'LECTERN_TEST_EDITION': EDITION} | (env or {}),
                              stdout=log, stderr=subprocess.STDOUT)
    log.close()
    url = f'http://127.0.0.1:{port}/'
    end = time.monotonic() + 30 * SLOW
    while time.monotonic() < end and server.poll() is None:
        try:
            urllib.request.urlopen(urllib.request.Request(url, headers={'Cf-Access-Jwt-Assertion': access_jwt(user)}), timeout=1)
            return server, url, port
        except Exception:
            time.sleep(0.3)
    server.kill()
    print(f'원격 모드 점검 서버가 뜨지 않았습니다 (포트 {port}, 종료 코드 {server.poll()})', flush=True)
    _show_server_log()
    sys.exit(1)


def _show_server_log() -> None:
    """점검 서버가 남긴 글의 끝 — 서버 쪽 예외(500)의 까닭이 여기 있다"""
    try:
        text = _server_log.read_text(encoding='utf-8', errors='replace').strip() if _server_log else ''
    except OSError:
        text = ''
    lines = [s for s in text.splitlines() if 'Lectern (' not in s]
    if lines:
        print('--- 점검 서버가 남긴 글 (끝 30줄)', flush=True)
        print('\n'.join(lines[-30:]), flush=True)


def stop(server, base):
    server.terminate()
    try:
        server.wait(10)
    except subprocess.TimeoutExpired:
        server.kill()
    if fails:
        _show_server_log()   # 임시 폴더를 지우기 전에
    for _ in range(6):       # 서버가 놓지 않은 파일이 잠깐 남는다 — 못 지우면 임시 폴더에 쌓인다
        time.sleep(0.5)
        shutil.rmtree(base, ignore_errors=True)
        if not Path(base).exists():
            break


def report():
    print(f'\n{_count}개 중 실패 {len(fails)}개', fails)
    if fails and _page_errors:
        print('--- 화면의 오류 (끝 10개)')
        print('\n'.join(_page_errors[-10:]))
    sys.exit(1 if fails else 0)


def mark_seen(config):
    """새 판의 알림(D221 — 새 Lectern 을 처음 켤 때 한 번, AI 에 넣어 둔 것 가운데 맞출 것)을 이미 본 것으로 — 점검이 우연히 그 알림을 맞지 않게.
    설정 파일에 ai_seen 이 없을 때만 이 판을 적는다 (알림을 보는 점검은 ai_seen 을 스스로 적는다). 시작할 때 팁(D245)도 없으면 끈다.
    JSON 객체가 아닌 설정 파일은 그대로 둔다"""
    import json as _json
    import re as _re
    ver = _re.search(r"__version__\s*=\s*'([^']+)'", (Path(__file__).resolve().parents[2] / 'lectern' / '__init__.py').read_text(encoding='utf-8')).group(1)
    cfg = Path(config) / 'config.json'
    try:
        data = _json.loads(cfg.read_text(encoding='utf-8-sig')) if cfg.is_file() else {}
    except ValueError:
        return
    if not isinstance(data, dict):
        return
    changed = False
    if 'ai_seen' not in data:
        data['ai_seen'] = ver
        changed = True
    if 'startup_tips' not in data:   # 시작할 때 팁(D245)도 — 카드가 문서 칸 오른쪽 아래를 가리지 않게. 팁을 보는 점검은 스스로 켠다
        data['startup_tips'] = False
        changed = True
    if changed:
        cfg.write_text(_json.dumps(data, ensure_ascii=False), encoding='utf-8')
