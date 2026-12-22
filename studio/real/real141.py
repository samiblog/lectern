"""0.141 — 깨끗한 PC 에서 한 바퀴 (studio/DECISIONS.md S12~S14 · 제안서의 완성 기준).

빌드본만으로 되는지 본다: 사용자 폴더 · 설정 · 임시 폴더를 새로 만든 빈 것으로, PATH 는 Windows 의 것만으로 띄운다. Python 도 equion 도 Claude Code 도 없는 PC 처럼 —
등록(addons)도 없다. 그 위에서
- 받은 CSV 하나로 작업 파일 → 추정 → 모형 → 시나리오 → 풀이 → 차트 → 보고서 (studio/real/flow.py). 명령은 하나도 치지 않는다.
- 계산하는 프로세스가 빌드본 안의 것이다.
- 창의 키가 분석 화면까지 온다 — Ctrl+\\ (창 나란히), Ctrl+D (채우기 — 브라우저의 즐겨찾기가 아니라).
- 보고서를 PDF · 인쇄 창에 올리면 알림이 없고(모두 분석과 같다), 값을 고친 뒤에는 몇 개가 다른지 알린다.
- 맨 위 줄에서 낡은 결과를 모두 다시 계산하고, 변수의 이름을 바꾸면 열어 둔 창이 따라온다.
- 닫으면 작업 프로세스가 남지 않고, 다시 켜면 나란히 놓은 창이 그대로다.
  python studio/real/real141.py --exe "dist\\Lectern Studio\\Lectern.exe"   (빌드본이 없으면 건너뛴다 — 함께 든 것이 있어야 뜻이 있다)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

os.environ['LECTERN_REAL_EDITION'] = 'studio'
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'real'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright  # noqa: E402

import flow  # noqa: E402
import realwin as R  # noqa: E402

if not R.EXE:
    print('빌드본(--exe)이 있어야 하는 시험입니다 — 건너뜁니다\n0개 중 실패 0개')
    sys.exit(0)
INSIDE = Path(R.EXE).parent
base = Path(tempfile.mkdtemp(prefix='lec-real141-'))
user, proj = base / '사용자', base / '정부지출 연구'
local, roaming = user / 'AppData' / 'Local', user / 'AppData' / 'Roaming'
for d in (local / 'Temp', roaming, proj):
    d.mkdir(parents=True)
config = roaming / 'Lectern'
flow.material(proj)
WINDOWS = Path(os.environ['SystemRoot'])
KEEP = {'SYSTEMROOT', 'SYSTEMDRIVE', 'WINDIR', 'COMSPEC', 'PATHEXT', 'OS', 'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE', 'PROGRAMFILES', 'PROGRAMFILES(X86)', 'PROGRAMW6432', 'PROGRAMDATA',
        'COMMONPROGRAMFILES', 'COMMONPROGRAMFILES(X86)', 'PUBLIC', 'USERNAME', 'USERDOMAIN', 'COMPUTERNAME', 'SESSIONNAME', 'LOGONSERVER', 'LECTERN_REAL_EDITION'}
CLEAN = {k: v for k, v in os.environ.items() if k.upper() in KEEP} | {
    'USERPROFILE': str(user), 'HOMEDRIVE': user.drive, 'HOMEPATH': str(user)[len(user.drive):], 'APPDATA': str(roaming), 'LOCALAPPDATA': str(local),
    'TEMP': str(local / 'Temp'), 'TMP': str(local / 'Temp'), 'LECTERN_HOME': str(user),
    'PATH': os.pathsep.join(str(WINDOWS / x) for x in ('System32', '.', 'System32/Wbem', 'System32/WindowsPowerShell/v1.0'))}
BOX = "document.querySelector('.st-win:not([hidden])')"
SHOWN = "() => [...document.querySelectorAll('.st-win:not([hidden])')].filter((w) => w.offsetWidth > 0).length"
SRC = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
errors: list[str] = []
win = None


def ps(script: str) -> str:
    return subprocess.run([str(WINDOWS / 'System32/WindowsPowerShell/v1.0/powershell.exe'), '-NoProfile', '-Command', script], capture_output=True, text=True, timeout=60).stdout.strip()


def workers() -> list[str]:
    """이 시험의 프로젝트를 연 작업 프로세스의 실행 파일들"""
    return [x for x in ps(f"Get-CimInstance Win32_Process | Where-Object {{ $_.CommandLine -like '*serve*--stdio*{base.name}*' -and $_.Name -notlike 'powershell*' }} | ForEach-Object {{ $_.ExecutablePath }}").splitlines() if x]


def start(p):
    """깨끗한 환경으로 창을 띄우고 그 페이지를 준다"""
    was = dict(os.environ)
    os.environ.clear()
    os.environ.update(CLEAN)
    try:
        proc, cdp = R.launch(proj, config)
    finally:
        os.environ.clear()
        os.environ.update(was)
    R.CONN.update(pw=p, cdp=cdp)
    b = None
    for _ in range(120):
        try:
            b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
            break
        except Exception:   # noqa: BLE001
            time.sleep(0.5)
    page = R.wait(lambda: R.app_page(b), 60)
    page.set_default_timeout(15000)
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.on('dialog', lambda d: d.accept())
    page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
    return proc, page


def close(proc) -> bool:
    ps(f"$ids = @({proc.pid}) + @(Get-CimInstance Win32_Process -Filter 'ParentProcessId={proc.pid}' | ForEach-Object {{ $_.ProcessId }}); "
       "Get-Process -Id $ids -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | ForEach-Object { [void]$_.CloseMainWindow() }")
    return bool(R.wait(lambda: proc.poll() is not None, 25))


try:
    with sync_playwright() as p:
        config.mkdir()
        win, page = start(p)
        R.check('창의 크기로 나란히 볼 수 있다', page.evaluate('() => innerWidth') >= 1000, page.evaluate('() => [innerWidth, innerHeight]'))
        flow.round_trip(page, R.check, R.menu_click, proj)
        page.screenshot(path=str(R.HERE / 'real141-round.png'))
        used = workers()
        R.check('계산하는 것은 빌드본 안의 프로세스', bool(used) and all(Path(x).is_relative_to(INSIDE) for x in used), used)
        R.check('이 PC 의 등록을 만들지 않았다', not (config / 'addons').exists() or not list((config / 'addons').glob('*')), list(config.rglob('*'))[:20])

        print('[창의 키]')
        page.locator('#lec-spaces button').last.click()   # 나란히를 풀고
        page.locator('#lec-spaces button', has_text='분석').first.click()
        page.locator('.st-tab', has_text='cons').first.click()
        page.locator('.st-win:not([hidden])').first.focus()
        page.keyboard.press('Control+Backslash')
        page.locator('.st-tab', has_text='g_y').first.click()
        R.check('Ctrl+\\ — 창 둘이 나란히', R.wait(lambda: page.evaluate(SHOWN) == 2, 15), page.evaluate(SHOWN))
        page.screenshot(path=str(R.HERE / 'real141-tiles.png'))
        page.locator('.st-list .row.st-obj[data-obj="G"]').click(button='right')
        R.menu_click(page, '값 고치기')
        R.wait(lambda: page.evaluate("() => !!document.activeElement?.closest?.('.st-grid')"), 40)
        page.keyboard.press('Control+g')
        page.keyboard.type('2024Q4')
        page.keyboard.press('Enter')
        for _ in range(4):
            page.keyboard.press('Shift+ArrowDown')
        page.keyboard.press('Control+d')
        R.check('Ctrl+D — 앞의 값으로 내년 네 분기를 채운다', R.wait(lambda: '4' in page.locator('.st-win:not([hidden]) [data-act=grid-save]').first.inner_text(), 8),
                page.locator('.st-win:not([hidden]) [data-act=grid-save]').first.inner_text())
        page.keyboard.press('Control+s')
        R.check('— 저장하면 파일의 기간이 는다', R.wait(lambda: '2025Q4' in page.locator('.st-state').inner_text(), 30), page.locator('.st-state').inner_text())

        print('[보고서를 낼 때]')
        page.locator('#lec-spaces button', has_text='보고서').first.click()
        R.check('기간을 늘렸을 뿐 — 추정 표는 그대로 맞다', R.wait(lambda: page.evaluate(SRC)[:1] == ['ok'], 40), page.evaluate(SRC))
        page.locator('#lec-spaces button', has_text='분석').first.click()
        page.locator('.st-tab', has_text='G').last.click()
        R.wait(lambda: page.evaluate("() => !!document.querySelector('.st-win:not([hidden]) .st-grid')"), 20)
        page.locator('.st-list .row.st-obj[data-obj="CP"]').click(button='right')
        R.menu_click(page, '값 고치기')
        R.wait(lambda: page.evaluate("() => !!document.activeElement?.closest?.('.st-grid')"), 40)
        page.keyboard.press('Control+g')
        page.keyboard.type('2018Q1')
        page.keyboard.press('Enter')
        page.keyboard.type('900')
        page.keyboard.press('Enter')
        page.keyboard.press('Control+s')
        page.locator('#lec-spaces button', has_text='보고서').first.click()
        R.check('자료를 고치면 표가 낡는다', R.wait(lambda: page.evaluate(SRC)[:1] == ['stale'], 60), page.evaluate(SRC))
        page.locator('#lec-btn-export').click()
        R.wait(lambda: page.evaluate("() => !document.querySelector('#lec-menu').hidden"), 5)
        R.check('내보내기 메뉴가 몇 개가 다른지 알린다', '분석과 다른 표·차트' in page.locator('#lec-menu').inner_text(), page.locator('#lec-menu').inner_text()[:160])
        page.screenshot(path=str(R.HERE / 'real141-export.png'))
        page.keyboard.press('Escape')

        print('[맨 위 줄]')
        old = "() => { const b = document.querySelector('.st-old'); return b && !b.hidden ? b.textContent.trim() : ''; }"
        page.locator('#lec-spaces button', has_text='분석').first.click()
        R.check('낡은 결과의 수가 보인다', R.wait(lambda: page.evaluate(old).startswith('낡은 결과'), 30), page.evaluate(old))
        page.locator('.st-old').click()
        R.menu_click(page, '모두 다시 계산')
        R.check('모두 다시 계산하면 없어진다', R.wait(lambda: page.evaluate(old) == '', 60), page.evaluate(old))
        page.screenshot(path=str(R.HERE / 'real141-refresh.png'))
        page.locator('.st-list .row.st-obj[data-obj="G"]').click(button='right')
        R.menu_click(page, '이름 바꾸기')
        R.check('이름 바꾸기 폼', R.wait(lambda: page.locator('.st-win:not([hidden]) .eq-form [name="a:new"]').is_visible(), 30))
        page.locator('.st-win:not([hidden]) .eq-form [name="a:new"]').fill('GOV')
        page.keyboard.press('Enter')
        R.check('— 목록과 열어 둔 창이 새 이름으로', R.wait(lambda: page.locator('.st-list .row.st-obj[data-obj="GOV"]').count() == 1 and 'GOV — 값' in page.locator('.st-tabs').inner_text(), 40), page.locator('.st-tabs').inner_text())
        page.locator('#lec-spaces button', has_text='보고서').first.click()
        R.check('보고서의 표는 다시 보내기만 하면 된다', R.wait(lambda: page.evaluate(SRC)[:1] == ['changed'], 60), page.evaluate(SRC))
        page.locator('#lec-spaces button', has_text='분석').first.click()

        print('[껐다 켠다]')
        page.wait_for_timeout(900)
        R.check('닫으면 앱이 끝나고 작업 프로세스도 남지 않는다', close(win) and R.wait(lambda: not workers(), 15), workers())
        win, page = start(p)
        page.locator('#lec-spaces button', has_text='분석').first.click()
        R.check('다시 켜면 나란히 놓은 창이 그대로', R.wait(lambda: page.evaluate(SHOWN) == 2, 60), page.evaluate(SHOWN))
        R.check('화면 오류 없음', not errors, errors[:5])
        R.check('설정은 새 사용자 폴더에만', (config / 'config.json').is_file() and isinstance(json.loads((config / 'config.json').read_text(encoding='utf-8')), dict))
        close(win)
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
