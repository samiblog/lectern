"""0.126 — 빌드본·설치본에서 설명서를 쪽 번호로 띄우기 (D241): 꺼져 있을 때 `Lectern.exe --manual 7.6#세-갈래` 는 켜면서 사용설명서 창을
그 절에서 열고, 떠 있을 때 다시 부르면 그 창이 다른 쪽으로 옮겨 간다 (두 번째 실행은 바로 끝난다). 쪽 번호가 아닌 값은 받지 않는다.
Lectern 의 터미널 셸에는 LECTERN_DIR · LECTERN_MODE · LECTERN_EXE(빌드본) — 셸에서 `& $env:LECTERN_EXE --manual 7.3` 이 길잡이 스킬의 길.
터미널의 lectern:7.8 링크를 누르면 설명서 창이 그 쪽으로. 설명서 창을 닫은 뒤 부르면 새로 뜬다.
  python tools/real/real126.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real126-'))
config = base / 'config'
proj = base / '안내 과제'
for d in (config, proj):
    d.mkdir(parents=True)
(proj / '보고서.md').write_text('# 보고서\n\n첫 문단.\n', encoding='utf-8')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'terminal_position': 'side'}), encoding='utf-8')
R.mark_seen(config)
ECHO = base / 'echo_ai.py'   # AI 도구 흉내 — 붙여넣기 모드를 켜고 받은 글을 찍는다 (셸 프롬프트였다면 여러 줄 글에 묻는 창이 뜬다)
ECHO.write_text(r'''
import ctypes, os, sys
k = ctypes.windll.kernel32
k.SetConsoleMode(k.GetStdHandle(-10), 0x0200)
k.SetConsoleCP(65001)
sys.stdout.reconfigure(encoding='utf-8')
sys.stdout.write('\x1b[?2004h<<ECHO>>\r\n')
sys.stdout.flush()
while True:
    b = os.read(0, 65536)
    s = b.decode('utf-8', 'replace')
    if not b or '\x03' in s:
        break
    sys.stdout.write(s.replace('\x1b[200~', '').replace('\x1b[201~', '').replace('\n', '\r\n'))
    sys.stdout.flush()
sys.stdout.write('\x1b[?2004l')
''', encoding='utf-8')

CUR = "() => document.querySelector('#lec-help-toc li.doc.current a')?.textContent.trim() || ''"
HEAD_TOP = """(name) => { const h = [...document.querySelectorAll('#lec-help-view h2')].find((x) => x.textContent.trim() === name);
  if (!h) return null; return Math.round(h.getBoundingClientRect().top - document.querySelector('#lec-help-scroll').getBoundingClientRect().top); }"""
PANE = """() => import('/static/js/store.js').then((m) => { const x = m.S.tab?.term?.xterm; if (!x) return ''; const b = x.buffer.active; let out = '';
  for (let i = 0; i < b.length; i++) out += b.getLine(i).translateToString(true) + (b.getLine(i + 1)?.isWrapped ? '' : '\\n'); return out; })"""


def env():
    return os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}


def lectern(*args, extra=None):
    """Lectern 을 한 번 더 부른다 — 떠 있는 창에 넘기고 끝나야 한다. (끝난 코드, 걸린 초)"""
    cmd = [R.EXE, *args] if R.EXE else [sys.executable, str(R.REPO / 'app.py'), *args]
    t0 = time.monotonic()
    done = subprocess.run(cmd, cwd=R.REPO, env=env() | (extra or {}), capture_output=True, timeout=60)
    return done.returncode, round(time.monotonic() - t0, 1)


def help_window(b, want=''):
    """사용설명서 창 (주소에 help=1) — want 로 시작하는 쪽을 보일 때까지. 새 창은 붙어 있던 연결에 보이지 않아 다시 붙어 찾는다"""
    def find():
        try:
            b2 = R.CONN['pw'].chromium.connect_over_cdp(f"http://127.0.0.1:{R.CONN['cdp']}")
        except Exception:   # noqa: BLE001
            return None
        for ctx in b2.contexts:
            for pg in ctx.pages:
                try:
                    if 'help=1' in R.href(pg) and pg.evaluate(CUR).startswith(want):
                        return pg
                except Exception:   # noqa: BLE001
                    pass
        return None
    return R.wait(find, 40, 1)


def help_window_now(want):
    try:
        b2 = R.CONN['pw'].chromium.connect_over_cdp(f"http://127.0.0.1:{R.CONN['cdp']}")
        return any('help=1' in R.href(pg) and pg.evaluate(CUR).startswith(want) for c in b2.contexts for pg in c.pages)
    except Exception:   # noqa: BLE001
        return False


try:
    with sync_playwright() as p:
        print('[꺼져 있을 때 --manual 7.6#세-갈래 — 켜면서 설명서 창을 그 절에서]')
        cdp = R.free_port()
        e = env() | {'WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS': f'--remote-debugging-port={cdp}'}
        cmd = [R.EXE, str(proj), '--manual', '7.6#세-갈래'] if R.EXE else [sys.executable, str(R.REPO / 'app.py'), str(proj), '--manual', '7.6#세-갈래']
        log = open(config / 'app.log', 'w', encoding='utf-8', errors='replace')   # noqa: SIM115
        win = subprocess.Popen(cmd, cwd=R.REPO, env=e, stdout=log, stderr=subprocess.STDOUT)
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
        page.on('pageerror', lambda x: errors.append(str(x)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        hw = help_window(b, '7.6')
        R.check('사용설명서 창이 7.6 쪽에서', bool(hw), hw and hw.evaluate(CUR))
        if hw:
            R.check("— '세 갈래' 절이 맨 위", R.wait(lambda: (hw.evaluate(HEAD_TOP, '세 갈래') or 999) < 60, 10), hw.evaluate(HEAD_TOP, '세 갈래'))
            hw.screenshot(path=str(R.HERE / 'real126-1.png'))
        R.check('메인 창은 설명서를 덮지 않는다', page.evaluate("() => document.querySelector('#lec-help').hidden"))

        print('[떠 있을 때 다시 — 설명서 창이 옮겨 간다]')
        code, sec = lectern('--manual', '4.9#숫자-대조')
        R.check('두 번째 실행은 넘기고 바로 끝난다', code == 0 and sec < 20, (code, sec))
        hw = help_window(b, '4.9')
        R.check('같은 설명서 창이 4.9 로', bool(hw), hw and hw.evaluate(CUR))
        if hw:
            R.check("— '숫자 대조' 절", R.wait(lambda: (hw.evaluate(HEAD_TOP, '숫자 대조') or 999) < 60, 10), hw.evaluate(HEAD_TOP, '숫자 대조'))
        n_help = sum(1 for c in p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}').contexts for pg in c.pages if 'help=1' in R.href(pg))
        R.check('설명서 창은 하나', n_help == 1, n_help)
        if hw:
            R.check("설명서 창에도 'AI 에게 묻기'", hw.is_visible('#lec-help-ask'))
            page.bring_to_front()
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+`')
            page.wait_for_selector('#lec-term .term-box:not([hidden]) .xterm', timeout=20000)
            R.wait(lambda: 'PS' in page.evaluate(PANE), 30)
            page.locator('#lec-term .term-box:not([hidden])').first.click()
            page.keyboard.type(f'& "{sys.executable}" "{ECHO}"')
            page.keyboard.press('Enter')
            R.wait(lambda: '<<ECHO>>' in page.evaluate(PANE), 20)
            hw.bring_to_front()
            hw.click('#lec-help-ask')
            R.check('— 메인 창의 터미널이 요청 글을 받는다 (지금 상황은 읽는 쪽)', R.wait(lambda: '사용설명서의4.9쪽을읽는중' in ''.join(page.evaluate(PANE).split()), 30),
                    page.evaluate(PANE)[-300:])
            page.locator('#lec-term .term-box:not([hidden])').first.click()
            page.keyboard.press('Control+c')   # 흉내를 끝낸다
            page.wait_for_timeout(800)
        code, sec = lectern('--manual', r'..\..\Windows\win.ini')
        time.sleep(2)
        hw2 = help_window(b, '4.9')
        R.check('쪽 번호가 아닌 값 — 받지 않고 설명서는 그대로', code == 0 and bool(hw2), (code, hw2 and hw2.evaluate(CUR)))

        print('[터미널 셸의 값 — 길잡이 스킬이 쓰는 것]')
        page.bring_to_front()
        if not page.is_visible('#lec-term .term-box:not([hidden])'):
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+`')
        page.wait_for_selector('#lec-term .term-box:not([hidden]) .xterm', timeout=20000)
        R.wait(lambda: 'PS' in page.evaluate(PANE), 30)
        page.locator('#lec-term .term-box:not([hidden])').first.click()
        page.keyboard.press('Escape')
        page.keyboard.type('Write-Output "<<ENV|$env:LECTERN_DIR|$env:LECTERN_MODE|$env:LECTERN_EXE>>"')
        page.keyboard.press('Enter')
        got = R.wait(lambda: next((ln for ln in page.evaluate(PANE).splitlines() if ln.startswith('<<ENV|') and ln.endswith('>>')), ''), 15)
        parts = got.strip('<>').split('|')[1:] if got else ['', '', '']
        want_dir = str(Path(R.EXE).parent / '_internal') if R.EXE else str(R.REPO)
        R.check('LECTERN_DIR — 설명서 · 예제 · 스킬이 있는 폴더', parts[0] == want_dir and (Path(parts[0]) / 'web' / 'help' / 'manual' / 'index.json').is_file(), (parts, want_dir))
        R.check('LECTERN_MODE — app', parts[1] == 'app', parts)
        R.check('LECTERN_EXE — 빌드본이면 그 실행 파일, 소스면 없다', parts[2] == (R.EXE or ''), parts)
        if R.EXE:
            page.keyboard.type("& $env:LECTERN_EXE --manual '7.3'")
            page.keyboard.press('Enter')
            hw = help_window(b, '7.3')
            R.check("셸에서 & $env:LECTERN_EXE --manual '7.3' — 설명서 창이 7.3 으로", bool(hw), hw and hw.evaluate(CUR))

        print('[터미널의 lectern:7.8 링크]')
        page.bring_to_front()
        page.locator('#lec-term .term-box:not([hidden])').first.click()
        page.keyboard.type("Write-Output ('보세요 lect' + 'ern:7.8')")
        page.keyboard.press('Enter')
        AT = """() => import('/static/js/store.js').then((m) => { const x = m.S.tab.term.xterm; const b = x.buffer.active;
          for (let i = b.length - 1; i >= 0; i--) if (b.getLine(i).translateToString(true).startsWith('보세요 lectern:7.8')) {
            const s = x.element.querySelector('.xterm-screen').getBoundingClientRect(); const cw = s.width / x.cols;
            const row = x.element.querySelector('.xterm-rows')?.children[i - b.viewportY]?.getBoundingClientRect();   // 그 줄의 실제 자리
            return row ? { x: s.left + 10.5 * cw, y: row.top + row.height / 2 } : null; } return null; })"""
        at = R.wait(lambda: page.evaluate(AT), 15)
        hw = None
        for _ in range(3):   # 링크는 마우스가 올라간 뒤에 잡힌다 — 창이 막 앞으로 온 때는 한 번 더
            if not at:
                break
            page.mouse.move(at['x'] - 30, at['y'])   # 마우스가 이미 이 줄에 있었어도 (터미널을 눌러 초점을 줄 때) 링크가 잡힌다 — onWriteParsed
            page.mouse.move(at['x'], at['y'], steps=6)
            page.wait_for_timeout(700)
            page.mouse.click(at['x'], at['y'])
            hw = help_window(b, '7.8') if R.wait(lambda: help_window_now('7.8'), 8, 1) else None
            if hw:
                break
        def where():
            b2 = R.CONN['pw'].chromium.connect_over_cdp(f"http://127.0.0.1:{R.CONN['cdp']}")
            return [(R.href(pg)[-60:], pg.evaluate(CUR)) for c in b2.contexts for pg in c.pages]
        R.check('링크를 누르면 설명서 창이 7.8 로', bool(at) and bool(hw), (at, hw and hw.evaluate(CUR), where()))

        print('[원격 모드의 터미널에서 부른 --manual — 집 PC 에 띄우지 않는다]')
        code, sec = lectern('--manual', '2.6', extra={'LECTERN_MODE': 'remote'})
        time.sleep(3)
        R.check('바로 끝나고 설명서 창은 그대로 7.8', code == 0 and sec < 15 and help_window_now('7.8') and not help_window_now('2.6'), (code, sec))

        print('[설명서 창을 닫은 뒤 — 새로 뜬다]')
        if hw:
            hw.evaluate("() => import('/static/js/api.js').then((m) => m.native.closeWindow())")   # F1 · 창 닫기와 같은 길 — 앱이 창을 잊는다
            time.sleep(2)
        code, sec = lectern('--manual', '2.6')
        hw = help_window(b, '2.6')
        R.check('닫은 뒤 --manual 2.6 — 새 설명서 창', code == 0 and bool(hw), (code, hw and hw.evaluate(CUR)))
        R.check('스크립트 오류 없음', not errors, errors[:3])
        win.terminate()
except Exception:
    traceback.print_exc()
    R.fails.append('예외')
finally:
    try:
        win.terminate()
    except Exception:   # noqa: BLE001
        pass
print(f'\n{R.count}개 중 실패 {len(R.fails)}개', R.fails)
