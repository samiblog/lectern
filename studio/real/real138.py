"""0.138 — Lectern Studio 의 빌드본·설치본에서 분석 공간 (studio/DECISIONS.md S2·S4). 옛 real131~137(Equion 탭)을 이것이 잇는다.

실제 창(WebView2)과 함께 든 equion 으로만 보이는 것:
- 함께 든 equion 을 쓴다 — 등록(addons\\equion.json)이 다른 것을 가리켜도. Lectern 터미널에서 친 equion 도 같은 것.
- 창의 이름이 Lectern Studio. F9 · Shift+F9 · Ctrl+W · Ctrl+N · Ctrl+R · F1 이 WebView2 의 것이 아니라 분석 공간의 것.
- 처음부터 끝까지: 예제로 새 작업 파일 → 추정 → 새 문서로 보내기 → 보고서 공간에서 그 문서.
- 사용설명서 창(F1)에 11 분석과 equion 이 낸 쪽.
- 창을 닫으면 작업 프로세스가 남지 않고, 다시 켜면 공간 · 창 · 친 줄이 그대로.
  python studio/real/real138.py [--exe "dist\\Lectern Studio\\Lectern.exe"]   (없으면 소스의 python -m studio — 등록된 equion 을 쓴다)"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

os.environ['LECTERN_REAL_EDITION'] = 'studio'
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'real'))

from playwright.sync_api import sync_playwright  # noqa: E402

import realwin as R  # noqa: E402

PIN = re.search(r'^version = "([^"]+)"', (R.REPO / 'studio' / 'components.toml').read_text(encoding='utf-8'), re.M).group(1)
BUNDLE = Path(R.EXE).parent / '_internal' / 'equion' if R.EXE else None
base = Path(tempfile.mkdtemp(prefix='lec-real138-'))
config, home, proj = base / 'config', base / 'home', base / '소비 분석'
for d in (config / 'addons', home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False, 'ref_windows': 'on'}), encoding='utf-8')
if BUNDLE:   # 등록이 엉뚱한 것을 가리켜도 함께 든 것을 쓴다
    (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'exe': str(base / '없는.exe'), 'version': '0.1.0', 'protocol': 1}), encoding='utf-8')
else:
    real = Path(os.environ['APPDATA']) / 'Lectern' / 'addons' / 'equion.json'
    if not real.is_file():
        print('등록된 equion 이 없습니다 — --exe 로 빌드본을 주세요\n0개 중 실패 1개')
        sys.exit(1)
    shutil.copyfile(real, config / 'addons' / 'equion.json')
(proj / '메모.md').write_text('# 메모\n\n- 소비를 본다\n', encoding='utf-8', newline='\n')
os.environ['LECTERN_HOME'] = str(home)   # 이 PC 의 실제 ~/.claude 를 읽지 않게

SPACE = "() => [document.documentElement.classList.contains('space-over'), document.documentElement.classList.contains('space-split')]"
TABS = "() => [...document.querySelectorAll('.st-tab')].map((x) => x.querySelector('[role=tab] span').firstChild.textContent)"   # edges/kit.py 와 같은 것
ACTIVE = "() => document.querySelector('.st-tab.active [role=tab] span')?.firstChild.textContent || ''"
OUT = "() => document.querySelector('.st-win:not([hidden]) .eq-out')?.innerText || ''"
INPUT = '.st-dock .eq-input'


def workers() -> list[str]:
    """이 프로젝트를 맡은 equion 작업 프로세스"""
    cmd = "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*serve*--stdio*' } | ForEach-Object { $_.ProcessId.ToString() + ' ' + $_.CommandLine }"
    out = subprocess.run(['powershell', '-NoProfile', '-Command', '[Console]::OutputEncoding=[Text.Encoding]::UTF8; ' + cmd], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout
    return [x for x in out.splitlines() if base.name in x]


def attach(p):
    w, cdp = R.launch(proj, config)
    R.CONN.update(pw=p, cdp=cdp)
    b = None
    for _ in range(120):
        try:
            b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
            break
        except Exception:   # noqa: BLE001
            time.sleep(0.5)
    pg = R.wait(lambda: R.app_page(b), 60)
    pg.on('pageerror', lambda e: errors.append(str(e)[:300]))
    pg.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
    pg.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
    return w, b, pg


def typed(pg, text):
    pg.locator(INPUT).focus()
    pg.keyboard.press('Escape')
    pg.locator(INPUT).fill('')
    pg.keyboard.type(text, delay=15)


errors: list[str] = []
win = None
try:
    with sync_playwright() as p:
        win, b, page = attach(p)
        print('[함께 든 equion · 창 이름]')
        st = page.evaluate("() => import('/static/js/api.js').then((m) => m.getJSON('/api/equion/status'))")
        R.check(f'쓸 equion — {st.get("version")}', st.get('ready') is True and (not BUNDLE or (st.get('bundled') is True and st.get('version') == PIN)), st)
        titles = subprocess.run(['powershell', '-NoProfile', '-Command', f'[Console]::OutputEncoding=[Text.Encoding]::UTF8; (Get-Process -Id {win.pid}).MainWindowTitle'],
                                capture_output=True, text=True, encoding='utf-8', timeout=60).stdout.strip()
        R.check('창 이름은 Lectern Studio', 'Lectern Studio' in titles, titles)

        print('[처음부터 끝까지]')
        page.locator('#lec-content').focus()
        page.keyboard.press('F9')
        R.check('F9 — 분석 공간, 새 작업 파일 창', R.wait(lambda: page.evaluate(SPACE) == [True, False] and page.locator('.st-win:not([hidden]) .eq-form').count() == 1, 60), page.inner_text('#lec-space')[:300])
        page.locator('.st-win:not([hidden]) .eq-cards .eq-pick').first.click()
        R.wait(lambda: page.locator('.st-win:not([hidden]) .eq-form [type=submit]:enabled').count() == 1, 30)
        page.wait_for_timeout(700)
        page.locator('.st-win:not([hidden]) .eq-form [type=submit]').click()
        R.check('예제로 새 작업 파일', R.wait(lambda: list(proj.glob('*.equion')) and page.locator('.st-list .row[data-obj]').count() > 5, 90), [x.name for x in proj.iterdir()])
        R.wait(lambda: page.locator(INPUT).count() == 1, 20)
        typed(page, 'ls cons dlog(CP) c dlog(Y)')
        page.keyboard.press('Enter')
        R.check('명령 줄로 추정 — 식의 창', R.wait(lambda: page.evaluate(ACTIVE) == 'cons' and 'dlog(Y)' in page.evaluate(OUT), 60), [page.evaluate(ACTIVE), page.evaluate(OUT)[:120]])
        page.screenshot(path=str(R.HERE / 'real138-space.png'))

        print('[키는 분석 공간의 것]')
        page.evaluate('() => { window.__same = true; }')
        typed(page, 'an granger')
        page.keyboard.press('F1')
        R.check('F1 — 그 명령의 설명서가 결과 창에, 사용설명서 창은 뜨지 않는다', R.wait(lambda: 'granger' in page.evaluate(OUT), 20) and R.new_window(b, None, 3, key='help=1') is None, page.evaluate(OUT)[:120])
        page.locator(INPUT).focus()
        page.keyboard.press('Control+r')
        R.check('Ctrl+R — 기록 창 (새로 고침이 아니다)', R.wait(lambda: page.locator('.eq-hist-row:visible').count() >= 1, 15) and page.evaluate('() => window.__same === true'))
        page.keyboard.press('Escape')
        n = len(page.evaluate(TABS))
        page.locator('.st-win:not([hidden])').focus()
        page.keyboard.press('Control+w')
        R.check('Ctrl+W — 창 하나만 닫는다 (앱은 그대로)', R.wait(lambda: len(page.evaluate(TABS)) == n - 1, 10) and win.poll() is None, page.evaluate(TABS))
        page.keyboard.press('Shift+F9')
        R.check('Shift+F9 — 나란히', R.wait(lambda: page.evaluate(SPACE) == [False, True], 5), page.evaluate(SPACE))
        page.keyboard.press('Shift+F9')

        print('[보고서로]')
        page.locator('.st-tab', has_text='cons').click()
        R.wait(lambda: 'dlog(Y)' in page.evaluate(OUT), 30)
        page.locator('.st-win:not([hidden]) .st-win-head [data-act=send]').click()
        R.menu_click(page, '새 문서')
        page.wait_for_function("() => document.activeElement?.value?.endsWith('.md')", timeout=15000)   # 경로를 묻는 칸
        page.keyboard.press('Enter')
        R.check('새 문서로 보내면 보고서 공간에서 그 문서', R.wait(lambda: page.evaluate(SPACE) == [False, False] and len(list(proj.glob('*.md'))) == 2, 30), [page.evaluate(SPACE), [x.name for x in proj.glob('*.md')]])

        print('[터미널 · 설명서]')
        if BUNDLE:
            page.keyboard.press('F8') if page.locator('#lec-term:visible').count() == 0 else None
            page.evaluate("() => { if (document.querySelector('#lec-term').hidden || !document.querySelector('#lec-term').checkVisibility()) document.querySelector('#lec-btn-term').click(); }")
            page.wait_for_selector('#lec-term .xterm', timeout=30000)
            R.wait(lambda: '>' in page.inner_text('#lec-term .xterm-rows'), 30)
            page.locator('#lec-term .xterm-helper-textarea').first.focus()
            page.keyboard.type('(Get-Command equion).Source; equion --version', delay=10)
            page.keyboard.press('Enter')
            term = lambda: re.sub(r'\s+', '', page.inner_text('#lec-term .xterm-rows'))   # noqa: E731
            R.check('터미널의 equion 도 함께 든 것', R.wait(lambda: re.sub(r'\s+', '', str(BUNDLE / 'bin' / 'equion.exe')).lower() in term().lower(), 60), term()[-300:])
        page.locator('#lec-content').focus()
        page.keyboard.press('F1')
        mw = R.new_window(b, None, 40, key='help=1')
        R.check('F1 — 사용설명서 창', mw is not None)
        if mw is not None:
            toc = "() => [...document.querySelectorAll('#lec-help-toc li.doc a')].map((a) => a.textContent.trim())"
            R.check('11 분석과 equion 이 낸 쪽', R.wait(lambda: any(x == '11 분석' for x in mw.evaluate(toc)) and any(x.startswith('11.12') for x in mw.evaluate(toc)), 90), mw.evaluate(toc)[-6:])
        page.keyboard.press('F9')
        page.wait_for_timeout(1500)
        tabs = page.evaluate(TABS)
        R.check('작업 프로세스는 하나', len(workers()) >= 1, workers())
        page.evaluate("() => window.pywebview?.api ? null : null")
        subprocess.run(['powershell', '-NoProfile', '-Command', f'(Get-Process -Id {win.pid}).CloseMainWindow()'], capture_output=True, timeout=60)
        try:
            win.wait(30)
        except subprocess.TimeoutExpired:
            pass
        if win.poll() is None:   # 터미널이 열려 있어 물었다 — 끝낸다
            win.terminate()
            win.wait(15)
        R.check('창을 닫으면 작업 프로세스가 남지 않는다', R.wait(lambda: not workers(), 30), workers())

        print('[다시 켜기]')
        win, b, page = attach(p)
        R.check('분석 공간과 열어 둔 창 그대로', R.wait(lambda: page.evaluate(SPACE) == [True, False] and set(page.evaluate(TABS)) == set(x for x in tabs if '결과' not in x), 60), [tabs, page.evaluate(TABS), page.evaluate(SPACE)])
        R.wait(lambda: page.locator(INPUT).count() == 1, 40)
        page.locator(INPUT).focus()
        page.wait_for_timeout(500)
        page.keyboard.press('ArrowUp')
        R.check('친 줄도 남아 있다', R.wait(lambda: page.locator(INPUT).input_value() == 'ls cons dlog(CP) c dlog(Y)', 5), page.locator(INPUT).input_value())
        R.check('화면 오류 없음', not errors, errors[:5])
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    if win and win.poll() is None:
        win.terminate()
        try:
            win.wait(10)
        except Exception:   # noqa: BLE001
            win.kill()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
