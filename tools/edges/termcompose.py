"""터미널 입력창 (D239): 글을 다 쓰고 고친 뒤 Enter 로 받는 터미널에 한 번에.
창 모드는 기본 끔(머리줄 버튼·설정 창으로 켬), 원격 모드는 기본 켬(원격에서 터미널을 끄면 없음).
칸 안의 키(Shift+화살표·Shift+Enter), 보내기(붙여 넣기와 같은 길 + 따로 가는 Enter), Ctrl+Enter(Enter 없이), 한글 조합 중 Enter,
빈 칸의 Enter·Esc·↑·Tab·Shift+Tab 과 Ctrl+C 의 두 뜻, 보낸 글 다시(Ctrl+↑), 보내기 실패에 글이 남음, 직접 친 키를 버리면 알림,
Shift+→·Ctrl+Shift+→ 가 입력창으로, 쌓은 칸의 받을 곳과 F6, 쓰다 만 글이 다시 불러와도 남음.
받은 바이트는 실제 도구 대신 붙여넣기 모드를 켜고 받은 글을 그대로 찍는 작은 프로그램으로 본다"""
import json
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, check, expect, fails, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-termcompose-'))
proj = base / 'proj'
config = base / 'config'
(proj / 'docs').mkdir(parents=True)
(proj / 'docs' / '글.md').write_text('# 글\n\n첫째 문단입니다.\n\n둘째 문단입니다.\n', encoding='utf-8')
# 붙여넣기 모드를 켜고 받은 글을 그대로 찍는 프로그램 (Claude Code·Codex 자리) — 읽을 때마다 한 줄, QUIT 을 받으면 끝
ECHO = base / 'echo_tui.py'
ECHO.write_text(r'''
import ctypes, os, sys
k = ctypes.windll.kernel32
h = k.GetStdHandle(-10)
old = ctypes.c_uint32()
k.GetConsoleMode(h, ctypes.byref(old))
k.SetConsoleMode(h, 0x0200)   # ENABLE_VIRTUAL_TERMINAL_INPUT 만 — 줄 입력·에코·Ctrl+C 처리 없이 받은 그대로
k.SetConsoleCP(65001)         # UTF-8 로 읽는다 (한국어 Windows 의 기본 CP949 면 한글이 깨진다)
sys.stdout.reconfigure(encoding='utf-8')
sys.stdout.write('\x1b[?2004hREADY\r\n')
sys.stdout.flush()
try:
    while True:
        s = os.read(0, 65536).decode('utf-8', 'replace')
        sys.stdout.write('GOT ' + repr(s) + '\r\n')
        sys.stdout.flush()
        if 'QUIT' in s:
            break
finally:
    sys.stdout.write('\x1b[?2004lBYE\r\n')
    sys.stdout.flush()
    k.SetConsoleMode(h, old.value)
'''.lstrip(), encoding='utf-8')

SCREEN = "() => [...document.querySelectorAll('#lec-term .term-box:not([hidden]) .xterm-rows > div')].map((r) => r.textContent).join('')"
VALUE = "() => document.querySelector('#lec-term-input').value"
SHOWN = "() => !document.querySelector('#lec-term-compose').hidden && !!document.querySelector('#lec-term-compose').offsetHeight"
FOCUSED = "() => document.activeElement?.id === 'lec-term-input'"
TO = "() => document.querySelector('#lec-term-compose-to').textContent"
PRESSED = "() => document.querySelector('#lec-term-compose-btn').getAttribute('aria-pressed')"
TOAST = "() => document.querySelector('#lec-toast')?.textContent || ''"
BRACKET = "() => import('/static/js/store.js').then((m) => m.S.tab.term.xterm.modes.bracketedPasteMode)"


def screen(page):
    return ''.join(page.evaluate(SCREEN).split())


def pane_text(page, n):
    return ''.join(page.evaluate("""(n) => [...document.querySelectorAll(`#lec-term-body > .term-pane[data-n="${n}"] .xterm-rows > div`)]
      .map((r) => r.textContent).join('')""", n).split())


def got(page):
    """프로그램이 받은 것들 (READY 뒤) — 읽을 때마다 하나 (콘솔이 한 번 보낸 것을 둘로 나눠 주기도 한다 — stream 으로 이어 본다)"""
    s = screen(page).split('READY')[-1]
    return [x.split("'")[0] for x in s.split("GOT'")[1:]]


def stream(page, since=0):
    return ''.join(got(page)[since:])


def saved(key, path=None):
    try:
        return json.loads((path or config / 'config.json').read_text(encoding='utf-8')).get(key)
    except (OSError, ValueError):
        return None


def halt(server):
    """서버만 끝낸다 (임시 폴더는 다음 서버가 쓴다 — 마지막에 stop 이 지운다)"""
    server.terminate()
    try:
        server.wait(10)
    except Exception:
        server.kill()


def compose(page, *keys):
    """입력창에 차례로 — 글자는 type, 'Shift+Enter' 같은 것은 press"""
    page.focus('#lec-term-input')
    for k in keys:
        if k.startswith('@'):
            page.keyboard.press(k[1:])
        else:
            page.keyboard.type(k)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        dialogs = []
        page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: 'docs/글.md' }))")
        page.wait_for_selector('#lec-view h1')

        print('[창 모드 — 기본 끔, 머리줄 버튼으로 켬]')
        page.keyboard.press('Control+`')
        until(page, lambda: 'PS' in screen(page), ms=20000)
        check('기본은 끔 (창 모드 — 자동)', not page.evaluate(SHOWN) and page.evaluate(PRESSED) == 'false')
        page.click('#lec-term-compose-btn')
        expect(page, '켜면 입력창이 보이고 초점이 간다', lambda: page.evaluate(SHOWN) and page.evaluate(FOCUSED))
        check('머리줄 버튼이 눌린 모양', page.evaluate(PRESSED) == 'true')
        expect(page, '설정에 켬으로 남는다', lambda: saved('terminal_composer') == 'on')
        check('받을 터미널 → 1', page.evaluate(TO) == '→ 1', page.evaluate(TO))
        BELOW = """() => { const s = document.querySelector('#lec-term .term-box:not([hidden]) .xterm-screen').getBoundingClientRect();
          const b = document.querySelector('#lec-term-compose').getBoundingClientRect(); return [s.bottom <= b.top + 1, Math.round(s.bottom), Math.round(b.top)]; }"""
        expect(page, '터미널 화면은 입력창 위에서 끝난다 (칸 수를 다시 맞춤)', lambda: page.evaluate(BELOW)[0], lambda: page.evaluate(BELOW))

        print('[셸 프롬프트에 — 칸 안에서 고친 한글이 한 번에]')
        compose(page, 'Write-Output 가나다라', '@Shift+ArrowLeft', '@Shift+ArrowLeft', '마')
        check('Shift+화살표는 칸 안 (고른 글을 바꿈)', page.evaluate(VALUE) == 'Write-Output 가나마', page.evaluate(VALUE))
        check('보내기 전에는 셸에 아무것도 가지 않는다', '가나' not in screen(page), screen(page)[-120:])
        page.keyboard.press('Enter')
        expect(page, '셸이 고친 글을 실행한다', lambda: screen(page).count('가나마') >= 2, lambda: screen(page)[-200:])
        check('보낸 뒤 칸은 빈다', page.evaluate(VALUE) == '')
        compose(page, 'a', '@Shift+Enter', 'b')
        check('Shift+Enter 는 새 줄', page.evaluate(VALUE) == 'a\nb', repr(page.evaluate(VALUE)))
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')

        print('[붙여넣기 모드 프로그램 — 글과 Enter 가 따로]')
        compose(page, f'& "{sys.executable}" "{ECHO}"', '@Enter')
        expect(page, '프로그램이 붙여넣기 모드를 켠다', lambda: 'READY' in screen(page) and page.evaluate(BRACKET), ms=15000)
        compose(page, 'first 줄', '@Shift+Enter', '둘째')
        page.keyboard.press('Enter')
        expect(page, '글은 붙여넣기 표시 사이에 LF 로', lambda: stream(page).startswith('\\x1b[200~first줄\\n둘째\\x1b[201~'), lambda: got(page))
        expect(page, 'Enter(CR)는 그 뒤에 따로 (읽기 하나)', lambda: got(page)[-1:] == ['\\r'] and stream(page).endswith('\\x1b[201~\\r'), lambda: got(page))
        check('묻지 않는다 (붙여넣기 모드)', not dialogs, dialogs)
        compose(page, 'abc')
        mark = len(got(page))
        page.keyboard.press('Control+Enter')
        expect(page, 'Ctrl+Enter 는 글만', lambda: stream(page, mark) == '\\x1b[200~abc\\x1b[201~', lambda: got(page)[mark:])
        page.wait_for_timeout(400)
        check('Ctrl+Enter 뒤에 Enter 가 가지 않는다', stream(page, mark) == '\\x1b[200~abc\\x1b[201~', got(page)[mark:])
        check('Ctrl+Enter 도 칸을 비운다', page.evaluate(VALUE) == '')

        print('[빈 칸의 키는 터미널로]')
        n0 = len(got(page))
        for key, want in (('Escape', '\\x1b'), ('ArrowUp', '\\x1b[A'), ('ArrowDown', '\\x1b[B'), ('Tab', '\\t'), ('Shift+Tab', '\\x1b[Z'), ('Enter', '\\r'), ('Control+c', '\\x03')):
            page.keyboard.press(key)
            expect(page, f'빈 칸의 {key} → {want}', lambda w=want: got(page)[-1:] == [w], lambda: got(page)[-3:])
        check('초점은 입력창에 그대로', page.evaluate(FOCUSED))
        n1 = len(got(page))
        check('키마다 한 번씩', n1 - n0 == 7, got(page)[n0:])
        page.locator('#lec-term .term-box:not([hidden]) .xterm').click()
        page.keyboard.press('Escape')
        expect(page, '여러 줄을 넣은 뒤에도 터미널에 직접 누른 Esc 가 닿는다 (전에는 콘솔이 삼켰다)', lambda: got(page)[-1:] == ['\\x1b'], lambda: got(page)[-3:])
        n1 = len(got(page))
        compose(page, 'one', '@Shift+Enter', 'two', '@ArrowUp', '@Tab')
        page.wait_for_timeout(300)
        check('글이 있으면 ↑·Tab 은 칸 안 (보내지 않음)', len(got(page)) == n1, got(page)[n1:])
        page.keyboard.press('Escape')
        expect(page, 'Esc 는 글이 있어도 터미널로 (Claude Code 의 중단)', lambda: got(page)[-1:] == ['\\x1b'], lambda: got(page)[-2:])
        check('Esc 뒤에도 칸의 글은 그대로', page.evaluate(VALUE) == 'one\ntwo', repr(page.evaluate(VALUE)))
        n2 = len(got(page))
        page.keyboard.press('Control+a')
        page.keyboard.press('Control+c')
        page.wait_for_timeout(300)
        check('고른 글이 있으면 Ctrl+C 는 복사 (셸로 가지 않음)', len(got(page)) == n2, got(page)[n2:])
        page.keyboard.press('Delete')

        print('[한글 조합 중 Enter 는 보내지 않는다]')
        compose(page, '조합')
        page.evaluate("""() => document.querySelector('#lec-term-input').dispatchEvent(new KeyboardEvent('keydown',
          { key: 'Enter', code: 'Enter', isComposing: true, keyCode: 229, bubbles: true, cancelable: true }))""")
        page.wait_for_timeout(300)
        check('조합 중 Enter — 칸의 글 그대로, 보낸 것 없음', page.evaluate(VALUE) == '조합' and len(got(page)) == n2, got(page)[n2:])

        print('[보낸 글 다시 — Ctrl+↑·↓]')
        page.keyboard.press('Control+ArrowUp')
        check('Ctrl+↑ 는 마지막에 보낸 글', page.evaluate(VALUE) == 'abc', repr(page.evaluate(VALUE)))
        page.keyboard.press('Control+ArrowUp')
        check('한 번 더 — 그 앞', page.evaluate(VALUE) == 'first 줄\n둘째', repr(page.evaluate(VALUE)))
        page.keyboard.press('Control+ArrowDown')
        page.keyboard.press('Control+ArrowDown')
        check('맨 아래로 오면 쓰던 글', page.evaluate(VALUE) == '조합', repr(page.evaluate(VALUE)))
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')

        print('[보내기 실패 — 글이 남는다]')
        page.route('**/api/term/input', lambda route: route.abort())
        compose(page, '잃으면 안 되는 글')
        page.keyboard.press('Enter')
        expect(page, '보내지 못하면 글을 되돌린다', lambda: page.evaluate(VALUE) == '잃으면 안 되는 글', lambda: repr(page.evaluate(VALUE)))
        check('칸에 실패 표시', page.evaluate("() => document.querySelector('#lec-term-compose').classList.contains('failed')"))
        check('알림: 입력창에 남겨 두었다', '입력창에 남겨' in page.evaluate(TOAST), page.evaluate(TOAST))
        page.unroute('**/api/term/input')
        page.keyboard.press('Enter')
        expect(page, '다시 보내면 간다', lambda: stream(page).endswith('\\x1b[200~잃으면안되는글\\x1b[201~\\r'), lambda: got(page)[-3:])
        check('실패 표시가 걷힌다', not page.evaluate("() => document.querySelector('#lec-term-compose').classList.contains('failed')"))

        print('[직접 친 키를 버리면 알린다]')
        page.locator('#lec-term .term-box:not([hidden]) .xterm').click()
        page.route('**/api/term/input', lambda route: route.abort())
        page.keyboard.type('x')
        expect(page, "버린 글자를 알린다 (전에는 말없이)", lambda: '보내지 못했습니다' in page.evaluate(TOAST) and '다시 쳐' in page.evaluate(TOAST), lambda: page.evaluate(TOAST))
        page.unroute('**/api/term/input')
        compose(page, 'QUIT', '@Enter')
        expect(page, '프로그램이 끝나고 프롬프트로', lambda: 'BYE' in screen(page), ms=8000)
        until(page, lambda: not page.evaluate(BRACKET), ms=5000)

        print('[셸 프롬프트의 여러 줄 — 묻는다]')
        dialogs.clear()
        compose(page, 'Write-Output aaa', '@Shift+Enter', 'Write-Output bbb', '@Enter')
        expect(page, '여러 줄이면 묻는다 (붙여넣기 모드가 아님)', lambda: any('2줄' in d for d in dialogs), lambda: dialogs)
        expect(page, '받으면 줄마다 실행', lambda: 'bbb' in screen(page).split('BYE')[-1].split('Write-Outputbbb')[-1], lambda: screen(page)[-160:])

        print('[넣기는 입력창으로 — Shift+→·Ctrl+Shift+→]')
        page.locator('#lec-view p').nth(0).click()
        page.keyboard.press('Shift+ArrowRight')
        expect(page, 'Shift+→ 는 입력창의 커서 자리에', lambda: page.evaluate(VALUE).startswith('@docs/글.md'), lambda: repr(page.evaluate(VALUE)))
        check('초점은 입력창', page.evaluate(FOCUSED))
        check('알림: 입력창에 넣었다', '입력창에 넣었습니다' in page.evaluate(TOAST), page.evaluate(TOAST))
        clear = page.evaluate("""() => { const a = document.querySelector('#lec-toast').getBoundingClientRect();
          const b = document.querySelector('#lec-term-compose').getBoundingClientRect(); return [a.bottom <= b.top + 1, Math.round(a.bottom), Math.round(b.top)]; }""")
        check('— 알림이 입력창을 가리지 않는다 (입력창 위에)', clear[0], clear)
        check('셸에는 아직 가지 않았다', '@docs' not in screen(page).split('bbb')[-1], screen(page)[-120:])
        page.keyboard.type('이 문단을 고쳐 줘')
        first = page.evaluate(VALUE)
        page.locator('#lec-view p').nth(1).click()
        page.keyboard.press('Control+Shift+ArrowRight')
        expect(page, 'Ctrl+Shift+→ 도 입력창에 — 앞 글과 띄어', lambda: page.evaluate(VALUE).startswith(first + ' @docs/글.md'), lambda: repr(page.evaluate(VALUE)))
        check('Ctrl+Shift+→ 는 초점을 문서에', not page.evaluate("() => !!document.activeElement?.closest?.('#lec-term')"))

        print('[쓰다 만 글은 다시 불러와도 남는다]')
        draft = page.evaluate(VALUE)
        page.wait_for_timeout(600)
        page.reload()
        page.wait_for_selector('#lec-view h1', timeout=20000)
        page.keyboard.press('Control+`')
        expect(page, '다시 열면 입력창에 쓰던 글', lambda: page.evaluate(SHOWN) and page.evaluate(VALUE) == draft, lambda: repr(page.evaluate(VALUE)), ms=20000)
        page.focus('#lec-term-input')
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')

        print('[쌓은 칸 — 받을 터미널과 F6]')
        until(page, lambda: 'PS' in pane_text(page, 0), ms=20000)
        page.click('#lec-term-new')
        expect(page, '새 터미널이 받을 곳 (→ 2), 초점은 입력창', lambda: page.evaluate(TO) == '→ 2' and page.evaluate(FOCUSED))
        until(page, lambda: 'PS' in pane_text(page, 1), ms=20000)
        page.click('#lec-term-body > .term-pane[data-n="0"] .term-pane-head .name')
        expect(page, '1번 칸 머리줄을 누르면 → 1, 초점은 입력창', lambda: page.evaluate(TO) == '→ 1' and page.evaluate(FOCUSED))
        compose(page, 'Write-Output one1', '@Enter')
        expect(page, '1번 터미널로 간다', lambda: pane_text(page, 0).count('one1') >= 2, lambda: pane_text(page, 0)[-120:])
        check('2번에는 가지 않았다', 'one1' not in pane_text(page, 1))
        page.locator('#lec-view p').nth(0).click()
        page.keyboard.press('F6')
        expect(page, 'F6: 문서 → 입력창(→ 1)', lambda: page.evaluate(FOCUSED) and page.evaluate(TO) == '→ 1')
        page.keyboard.press('F6')
        expect(page, 'F6: 입력창(→ 1) → 입력창(→ 2)', lambda: page.evaluate(FOCUSED) and page.evaluate(TO) == '→ 2')
        compose(page, 'Write-Output two2', '@Enter')
        expect(page, '2번 터미널로 간다', lambda: pane_text(page, 1).count('two2') >= 2, lambda: pane_text(page, 1)[-120:])
        page.keyboard.press('F6')
        expect(page, 'F6: 다음은 사이드바', lambda: page.evaluate("() => !!document.activeElement?.closest?.('#lec-sidebar')"))
        page.locator('#lec-term-body > .term-pane[data-n="0"] .xterm').click()
        expect(page, '터미널 화면을 누르면 그 터미널에 직접 (받을 곳도 → 1)', lambda: page.evaluate(TO) == '→ 1' and not page.evaluate(FOCUSED))
        page.keyboard.type('Write-Output direct3')
        page.keyboard.press('Enter')
        expect(page, '직접 친 것도 된다', lambda: pane_text(page, 0).count('direct3') >= 2)

        print('[설정 창 — 자동으로 되돌리면 창 모드는 끔]')
        page.locator('#lec-view p').nth(0).click()   # 터미널 안의 키는 셸 것이다
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        page.click('#lec-settings .set-nav button[data-set="term"]')
        check('설정 창: 켬이 골라져 있다', page.is_checked('#lec-settings input[name="terminal_composer"][value="on"]'))
        page.check('#lec-settings input[name="terminal_composer"][value="auto"]')
        expect(page, '자동 — 창 모드에서는 입력창이 사라진다', lambda: not page.evaluate(SHOWN) and page.evaluate(PRESSED) == 'false')
        expect(page, '설정에 자동으로', lambda: saved('terminal_composer') == 'auto')
        page.keyboard.press('Escape')

        print('[끄면 넣기는 지금처럼 터미널로]')
        page.locator('#lec-view p').nth(0).click()
        page.keyboard.press('Shift+ArrowRight')
        expect(page, '입력창이 꺼져 있으면 터미널에 바로', lambda: '@docs/글.md' in pane_text(page, 0).split('direct3')[-1], lambda: pane_text(page, 0)[-120:])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    halt(server)

# ---- 원격 모드: 기본 켬 ----------------------------------------------------------------
USER = 'me@example.com'
rconfig = base / 'rconfig'
SETTINGS = {'remote_users': [USER], 'remote_roots': [str(base)], 'remote_terminal': True, 'restore_last': False}
server, url, port = serve_remote(proj, rconfig, SETTINGS)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        print('[원격 모드 — 기본 켬]')
        page.keyboard.press('Control+`')
        until(page, lambda: 'PS' in screen(page), ms=20000)
        expect(page, '원격은 처음부터 입력창 (자동)', lambda: page.evaluate(SHOWN) and page.evaluate(PRESSED) == 'true')
        expect(page, '터미널을 열면 초점은 입력창', lambda: page.evaluate(FOCUSED))
        compose(page, 'Write-Output 원격에서', '@Enter')
        expect(page, '원격에서 보낸 글이 실행된다', lambda: screen(page).count('원격에서') >= 2, lambda: screen(page)[-160:])
        page.click('#lec-term-compose-btn')
        expect(page, '머리줄 버튼으로 끄면 사라진다', lambda: not page.evaluate(SHOWN))
        rfile = rconfig / 'remote' / 'config.json'
        expect(page, '원격 설정 파일에 끔', lambda: saved('terminal_composer', rfile) == 'off')
        check('창 모드의 설정 파일과 섞이지 않는다', saved('terminal_composer', rconfig / 'config.json') in (None, 'auto'))
        page.click('#lec-term-compose-btn')
        expect(page, '다시 켜면 보인다', lambda: page.evaluate(SHOWN) and saved('terminal_composer', rfile) == 'on')
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    halt(server)

# ---- 원격에서 터미널을 끈 경우: 입력창도 머리줄 버튼도 없다 ------------------------------------
SETTINGS_OFF = dict(SETTINGS, remote_terminal=False, terminal_composer='on')
server, url, port = serve_remote(proj, base / 'rconfig2', SETTINGS_OFF)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        print('[원격 — 터미널을 끈 경우]')
        page.keyboard.press('Control+`')
        expect(page, '터미널이 꺼져 있다는 안내', lambda: 'remote_terminal' in page.evaluate("() => document.querySelector('#lec-term')?.innerText || ''"), ms=10000)
        check('입력창이 없다 (설정이 켬이어도)', not page.evaluate(SHOWN))
        check('머리줄 버튼도 없다', page.evaluate("() => document.querySelector('#lec-term-compose-btn').hidden"))
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
