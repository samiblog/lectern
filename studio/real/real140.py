"""0.140 — Lectern Studio 의 빌드본·설치본에서 분석 화면의 새 다섯 (studio/DECISIONS.md S6~S9 · S11): 변수의 이름판 · 값 격자 · 차트 고치기 · 되돌리기 · 진행과 멈춤.

실제 창(WebView2)과 함께 든 equion 으로만 보이는 것:
- 이름판의 열이 창의 글꼴로 잰 폭에 맞는다 — 잘리거나 겹친 이름이 없다. 터미널에 초점이 있어도 F9 가 듣는다.
- 창의 키가 격자까지 온다 — 치기 · F2 · Ctrl+S · Ctrl+Z 를 WebView2 나 창이 먼저 먹지 않는다. 저장한 값을 터미널의 equion 이 읽는다.
- 차트 미리보기가 창 안의 그림 라이브러리로 그려진다.
- 긴 계산이 도는 동안 창을 여섯 열어도 (WebView2 의 연결 수) 그만두기가 듣고, 파일은 한 바이트도 그대로다.
- 다른 곳에서 한 일을 되돌릴 때 묻는 창이 뜬다.
- 계산이 도는 중에 창을 닫으면 작업 프로세스가 남지 않고 파일은 온전하다.
  python studio/real/real140.py [--exe "dist\\Lectern Studio\\Lectern.exe"]   (없으면 소스의 python -m studio — EQUION_EXE, 없으면 등록된 equion 을 쓴다)"""
import hashlib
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

BUNDLE = Path(R.EXE).parent / '_internal' / 'equion' if R.EXE else None
base = Path(tempfile.mkdtemp(prefix='lec-real140-'))
config, home, proj = base / 'config', base / 'home', base / '전망 연구'
for d in (config / 'addons', home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False}), encoding='utf-8')
R.mark_seen(config)
os.environ['LECTERN_HOME'] = str(home)                 # 이 PC 의 실제 ~/.claude 를 읽지 않게
os.environ['EQUION_UNDO_DIR'] = str(base / 'undo')     # 되돌리기의 앞 상태를 사용자의 것과 섞지 않게
if BUNDLE:
    EXE = BUNDLE / 'bin' / 'equion.exe'
elif os.environ.get('EQUION_EXE'):
    EXE = Path(os.environ['EQUION_EXE'])
    ver = re.search(r'\d+\.\d+\.\d+', subprocess.run([str(EXE), '--version'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout)
    (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': str(EXE), 'version': ver.group(0), 'protocol': 3}), encoding='utf-8')
else:
    real = Path(os.environ['APPDATA']) / 'Lectern' / 'addons' / 'equion.json'
    if not real.is_file():
        print('등록된 equion 이 없습니다 — --exe 로 빌드본을 주세요\n0개 중 실패 1개')
        sys.exit(1)
    shutil.copyfile(real, config / 'addons' / 'equion.json')
    EXE = Path(json.loads(real.read_text(encoding='utf-8'))['exe'])


def eq(*args: str, who: str = '') -> str:
    """터미널에서 하듯 — 사람이 친 것으로 (Claude Code 의 환경을 뺀다). who 를 주면 그 이름으로"""
    env = {k: v for k, v in os.environ.items() if not k.startswith('CLAUDE') and k not in ('PYTHONPATH', 'VIRTUAL_ENV', 'EQUION_WHO')} | ({'EQUION_WHO': who} if who else {})
    r = subprocess.run([str(EXE), *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    assert r.returncode == 0, (args, r.stdout[-300:], r.stderr[-300:])
    return r.stdout


def ps(script: str) -> str:
    return subprocess.run(['powershell', '-NoProfile', '-Command', script], capture_output=True, text=True, timeout=60).stdout.strip()


def workers() -> list[str]:
    """이 시험의 프로젝트를 연 작업 프로세스 (명령 줄에 그 폴더가 있다)"""
    return [x for x in ps(f"Get-CimInstance Win32_Process | Where-Object {{ $_.CommandLine -like '*serve*--stdio*{base.name}*' -and $_.Name -notlike 'powershell*' }} | ForEach-Object {{ $_.ProcessId }}").split() if x]


FILE = proj / '소비.equion'
eq('new', FILE.name, '--example', 'macro_q')
eq(FILE.name, 'est', 'cons', 'dlog(CP) c dlog(Y)')
eq(FILE.name, 'model', 'nara', '--add', 'cons', '--identity', 'Y = CP + I + G + X - M + SD')
eq(FILE.name, 'graph', 'g1', 'CP', 'Y')
(proj / '보고서.md').write_text('# 보고서\n\n글\n', encoding='utf-8')
WIN = "document.querySelector('.st-win:not([hidden])')"
ROWS = "() => [...document.querySelectorAll('.st-work:not([hidden]) .st-work-row')].map((r) => { const b = r.querySelector('progress'); return [r.querySelector('.st-work-label').textContent, b.hidden ? null : b.value]; })"
CHART = f"() => !!{WIN}?.querySelector('.eq-form svg, .eq-form canvas')"
NOTICE = f"() => {{ const n = {WIN}?.querySelector('.eq-notice'); return n && !n.hidden ? n.textContent : ''; }}"
LINE = '.st-dock:not([hidden]) .eq-input'
digest = lambda: hashlib.sha256(FILE.read_bytes()).hexdigest()   # noqa: E731
errors: list[str] = []
asked: list[str] = []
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
        page.set_default_timeout(12000)
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('dialog', lambda d: (asked.append(d.message), d.accept()))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
        obj = lambda n: page.locator(f'.st-list .row[data-obj="{n}"]')   # noqa: E731
        shown = lambda sec=60: R.wait(lambda: page.evaluate(f"() => !!{WIN}?.querySelector('.eq-verbs button')"), sec)   # noqa: E731

        def go(text: str) -> None:
            page.locator(LINE).fill(text)
            page.locator(LINE).press('Enter')

        print('[값 격자]')
        page.locator('#lec-tree').click()
        page.keyboard.press('F9')
        page.locator('.st-list .row.st-file').first.dblclick()
        R.wait(lambda: obj('CP').count() == 1, 90)
        cells = page.evaluate("() => [...document.querySelectorAll('.st-names .row')].map((r) => { const b = r.getBoundingClientRect(); const l = r.querySelector('.label'); return [r.dataset.obj, Math.round(b.top), l.scrollWidth > l.clientWidth]; })")
        R.check('변수는 이름만 여러 열로, 잘린 이름 없이', len(cells) >= 15 and len({y for _, y, _ in cells}) <= len(cells) / 2 and not [n for n, _, cut in cells if cut], cells)
        order = page.evaluate("() => [...document.querySelectorAll('.st-sec')].map((r) => r.dataset.sec)")
        R.check('— 만든 것 아래에', len(order) > 1 and order[-1] == 'series', order)
        obj('CP').click()
        page.keyboard.press('ArrowRight')
        page.keyboard.press('ArrowLeft')
        R.check('← · → 로 옆 칸, 뜻은 창 아래에', R.wait(lambda: '민간소비' in page.evaluate("() => document.querySelector('.st-about').textContent"), 10), page.evaluate("() => document.querySelector('.st-about').textContent"))
        page.screenshot(path=str(R.HERE / 'real140-names.png'))
        page.keyboard.press('Control+Backquote')
        R.wait(lambda: page.evaluate("() => !!document.activeElement?.closest('.xterm')"), 30)
        over = "() => document.documentElement.classList.contains('space-over')"
        page.keyboard.press('F9')
        gone = R.wait(lambda: not page.evaluate(over), 10)
        page.keyboard.press('F9')
        R.check('터미널에서도 F9 로 오간다', gone and R.wait(lambda: page.evaluate(over), 10))
        page.keyboard.press('Control+Backquote')
        first = digest()
        obj('CP').dblclick()
        shown()
        page.locator('.st-win:not([hidden]) .eq-verbs button', has_text='값 고치기').first.click()
        R.wait(lambda: page.evaluate(f"() => !!{WIN}?.querySelector('.st-grid')") and page.evaluate("() => document.activeElement?.className || ''"), 60)
        page.keyboard.press('Control+g')
        page.keyboard.type('2015Q1')
        page.keyboard.press('Enter')
        page.keyboard.type('700')
        page.keyboard.press('Enter')
        page.keyboard.press('F2')
        page.keyboard.press('Control+a')
        page.keyboard.type('705')
        page.keyboard.press('Enter')
        R.check('친 값은 저장할 때까지 화면에만', digest() == first)
        page.keyboard.press('Control+s')
        R.check('Ctrl+S 로 저장 — 터미널의 equion 이 읽는다', R.wait(lambda: digest() != first, 20) and '700' in eq(FILE.name, 'series', 'CP', '--start', '2015Q1', '--end', '2015Q2') and '705' in eq(FILE.name, 'series', 'CP', '--start', '2015Q1', '--end', '2015Q2'))
        R.check('— 식이 낡았다고 알린다', R.wait(lambda: 'cons' in page.evaluate(NOTICE), 20), page.evaluate(NOTICE))
        page.screenshot(path=str(R.HERE / 'real140-grid.png'))

        print('[되돌리기]')
        page.keyboard.press('Control+z')
        page.wait_for_timeout(900)
        page.keyboard.press('Control+z')
        R.check('Ctrl+Z — 저장한 것을 되돌린다', R.wait(lambda: '700' not in eq(FILE.name, 'series', 'CP', '--start', '2015Q1', '--end', '2015Q2'), 20) and asked == [], asked)
        eq(FILE.name, 'genr', 'k1 = dlog(Y)', who='claude')
        R.wait(lambda: obj('k1').count() == 1, 40)
        page.locator('.st-top [data-act=undo]').click()
        R.check('Claude 가 한 일이면 묻고 되돌린다', R.wait(lambda: obj('k1').count() == 0, 30) and len(asked) == 1 and 'Claude' in asked[0], asked)

        print('[차트 고치기]')
        obj('g1').dblclick()
        shown()
        page.locator('.st-win:not([hidden]) .eq-verbs button', has_text='차트 고치기').first.click()
        R.check('폼 옆에 차트가 그려진다', R.wait(lambda: page.evaluate(CHART), 60))
        page.screenshot(path=str(R.HERE / 'real140-chart.png'))

        print('[진행과 멈춤]')
        was = digest()
        go('an stochastic nara --reps 1500 --keep 띠')
        R.check('막대가 나온다', R.wait(lambda: any(r[1] is not None for r in page.evaluate(ROWS)), 40), page.evaluate(ROWS))
        for n in ('Y', 'I', 'G', 'X', 'M', 'SD'):
            obj(n).dblclick()
            page.wait_for_timeout(150)
        R.check('새 창은 까닭을 말한다', R.wait(lambda: '끝나면 보입니다' in page.evaluate(NOTICE), 8), page.evaluate(NOTICE))
        page.screenshot(path=str(R.HERE / 'real140-work.png'))
        t0 = time.monotonic()
        page.locator('.st-work button').first.click()
        R.check('창 여섯이 기다려도 그만두기가 듣는다', R.wait(lambda: page.evaluate(ROWS) == [], 10) and time.monotonic() - t0 < 6, f'{time.monotonic() - t0:.1f}초')
        R.check('— 기다리던 창이 보인다', shown(20) and page.evaluate(NOTICE) == '', page.evaluate(NOTICE))
        R.check('— 파일은 한 바이트도 그대로', digest() == was)

        print('[도는 중에 창 닫기]')
        go('an stochastic nara --reps 1500 --keep 띠')
        R.wait(lambda: any(r[1] is not None for r in page.evaluate(ROWS)), 40)
        R.check('작업 프로세스가 돈다', len(workers()) >= 1, workers())
        R.check('화면 오류 없음', not errors, errors[:5])
        ps(f"$ids = @({win.pid}) + @(Get-CimInstance Win32_Process -Filter 'ParentProcessId={win.pid}' | ForEach-Object {{ $_.ProcessId }}); "
           "Get-Process -Id $ids -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | ForEach-Object { [void]$_.CloseMainWindow() }")
        R.check('닫으면 앱이 끝난다', R.wait(lambda: win.poll() is not None, 25), win.poll())
        R.check('— 작업 프로세스도 남지 않는다', R.wait(lambda: not workers(), 15), workers())
        R.check('— 파일은 온전하다', digest() == was and 'nara' in eq(FILE.name, 'show') and not list(proj.glob('*.tmp*')), [x.name for x in proj.iterdir()])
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
