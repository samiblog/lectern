"""0.124 — 빌드본·설치본에서 터미널 입력창 (D239): 창(WebView2)에서 머리줄 버튼으로 켜고, 칸 안에서 고친 한글을 Enter 로 PowerShell 에,
붙여넣기 모드를 켠 프로그램에 여러 줄(Shift+Enter)과 따로 가는 Enter, 입력창의 Esc 와 여러 줄을 넣은 뒤 터미널에 직접 누른 Esc,
문서의 Shift+→ 가 입력창으로, 쓰다 만 글이 화면을 다시 불러와도 남는 것, 끄면 버튼만.
  python tools/real/real124.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real124-'))
config = base / 'config'
proj = base / '입력창 과제'
for d in (config, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
(proj / '글.md').write_text('# 글\n\n첫째 문단입니다.\n\n둘째 문단입니다.\n', encoding='utf-8')
# 붙여넣기 모드를 켜고 받은 글을 그대로 찍는 프로그램 (Claude Code 자리 — tools/edges/termcompose.py 와 같다)
ECHO = base / 'echo_tui.py'
ECHO.write_text(r'''
import ctypes, os, sys
k = ctypes.windll.kernel32
h = k.GetStdHandle(-10)
old = ctypes.c_uint32()
k.GetConsoleMode(h, ctypes.byref(old))
k.SetConsoleMode(h, 0x0200)
k.SetConsoleCP(65001)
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

STORE = "import('/static/js/store.js')"
TEXT = """() => import('/static/js/store.js').then((m) => { const term = m.S.tab.terms.find((x) => x.n === 0); if (!term) return '';
  const b = term.xterm.buffer.active; const out = []; for (let i = 0; i < b.length; i++) out.push(b.getLine(i).translateToString(true)); return out.join('\\n'); })"""
VALUE = "() => document.querySelector('#lec-term-input').value"
SHOWN = "() => !document.querySelector('#lec-term-compose').hidden && !!document.querySelector('#lec-term-compose').offsetHeight"
FOCUSED = "() => document.activeElement?.id === 'lec-term-input'"
BTN = "() => { const b = document.querySelector('#lec-term-compose-btn'); return b.hidden ? 'hidden' : b.getAttribute('aria-pressed'); }"


def saved(key):
    try:
        return json.loads((config / 'config.json').read_text(encoding='utf-8')).get(key)
    except (OSError, ValueError):
        return None


win = None
try:
    with sync_playwright() as p:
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
        R.check('문서를 연다', R.open_doc(page, '글.md'))
        flat = lambda: ''.join(page.evaluate(TEXT).split())  # noqa: E731

        def reads():
            return flat().split('READY')[-1].split("GOT'")[1:]

        def got(since=0):
            return ''.join(x.split("'")[0] for x in reads()[since:])

        def compose(*keys):
            for k in keys:
                if k.startswith('@'):
                    page.keyboard.press(k[1:])
                else:
                    page.keyboard.type(k)

        print('[창 모드 — 기본 끔, 머리줄 버튼으로 켬]')
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+`')
        page.wait_for_selector('#lec-term .term-box:not([hidden]) .xterm', timeout=20000)
        R.wait(lambda: 'PS ' in page.evaluate(TEXT), 30)
        R.check('입력창은 보이지 않고 버튼은 눌리지 않음', not page.evaluate(SHOWN) and page.evaluate(BTN) == 'false', page.evaluate(BTN))
        page.click('#lec-term-compose-btn')
        R.check('버튼 — 입력창이 보이고 초점, 설정에 on',
                R.wait(lambda: page.evaluate(SHOWN) and page.evaluate(FOCUSED) and saved('terminal_composer') == 'on', 8),
                (page.evaluate(SHOWN), page.evaluate(FOCUSED), saved('terminal_composer')))

        print('[셸 — 칸 안에서 고친 한글을 한 번에]')
        compose('"입력" + "창-" + "가나다"')
        for _ in range(4):
            page.keyboard.press('Shift+ArrowLeft')
        compose('한글"')
        R.check('Shift+← 로 고른 글을 바꿔 씀 (셸에는 아직 없음)', page.evaluate(VALUE) == '"입력" + "창-" + "한글"' and '입력창-' not in page.evaluate(TEXT),
                page.evaluate(VALUE))
        page.keyboard.press('Enter')
        R.check('Enter — PowerShell 이 실행 (입력창-한글), 칸은 빔',
                R.wait(lambda: '입력창-한글' in page.evaluate(TEXT).replace('"', '') and page.evaluate(VALUE) == '', 10), page.evaluate(TEXT)[-200:])

        print('[붙여넣기 모드의 프로그램 — 여러 줄과 Esc]')
        compose(f'& "{sys.executable}" "{ECHO}"', '@Enter')
        R.check('프로그램이 뜸', R.wait(lambda: 'READY' in page.evaluate(TEXT), 20), page.evaluate(TEXT)[-200:])
        time.sleep(0.5)
        compose('첫 줄 · 가운뎃점', '@Shift+Enter', '둘째 줄', '@Enter')
        want = "\\x1b[200~첫줄·가운뎃점\\n둘째줄\\x1b[201~\\r"
        R.check('Shift+Enter 새 줄, Enter — 붙여넣기 표시 안의 LF 와 따로 가는 Enter', R.wait(lambda: got() == want, 10), got())
        n = len(reads())
        page.keyboard.press('Escape')
        R.check('입력창의 Esc — 프로그램에 (Claude Code 멈추기)', R.wait(lambda: got(n) == '\\x1b', 8), got(n))
        n = len(reads())
        page.locator('#lec-term .term-box:not([hidden])').first.click()
        time.sleep(0.3)
        page.keyboard.press('Escape')
        R.check('여러 줄을 넣은 뒤 터미널에 직접 누른 Esc 도 프로그램에', R.wait(lambda: got(n) == '\\x1b', 8), got(n))
        page.locator('#lec-term-input').click()
        compose('QUIT', '@Enter')
        R.check('프로그램 끝', R.wait(lambda: 'BYE' in page.evaluate(TEXT), 10), page.evaluate(TEXT)[-200:])

        print('[문서의 Shift+→ — 입력창으로]')
        page.locator('#lec-view p', has_text='둘째 문단').first.click()
        page.keyboard.press('Shift+ArrowRight')
        R.check('위치가 입력창의 커서 자리에, 초점은 입력창', R.wait(lambda: '@글.md' in page.evaluate(VALUE) and page.evaluate(FOCUSED), 8),
                (page.evaluate(VALUE), page.evaluate(FOCUSED)))
        page.screenshot(path=str(R.HERE / 'real124.png'))
        page.keyboard.press('Control+a')
        compose('쓰다 만 글 124')
        time.sleep(0.8)

        print('[다시 불러와도 남는 글]')
        page.evaluate('location.reload()')
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        R.check('쓰다 만 글이 입력창에 그대로', R.wait(lambda: page.evaluate(VALUE) == '쓰다 만 글 124', 15), page.evaluate(VALUE))
        if not page.evaluate(SHOWN):
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+`')
        R.check('Ctrl+` 로 터미널을 열면 초점은 입력창', R.wait(lambda: page.evaluate(SHOWN) and page.evaluate(FOCUSED), 15),
                (page.evaluate(SHOWN), page.evaluate(FOCUSED)))
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')

        print('[끄기]')
        page.click('#lec-term-compose-btn')
        R.check('버튼 — 입력창이 사라지고 설정에 off', R.wait(lambda: not page.evaluate(SHOWN) and saved('terminal_composer') == 'off', 8),
                (page.evaluate(SHOWN), saved('terminal_composer')))
        R.check('스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.fails.append('예외')
finally:
    if win:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(win.pid)], capture_output=True)
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개', R.fails)
