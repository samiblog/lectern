"""0.142 — 분석 화면의 모양을 실제 창에서 (studio/DECISIONS.md S15).

화면 점검 look 은 크로미움에서 본다. 여기서는 WebView2 의 창과 클립보드로 —
- 시리즈 하나를 열면 조각 셋이 내리지 않고 보이고, 문서 스타일을 바꿔도 분석 화면은 그대로다.
- 결과를 내려도 보기 · 할 일은 제자리다.
- 조각의 '복사' 가 Windows 클립보드에 표로 들어간다 (엑셀이 읽는 꼴 — 칸은 탭).
- 조각의 '보고서로' 가 그 조각만 보고서에 넣는다.
- 창을 줄이면 넘치는 단추가 '더 보기' 로 가고 거기서 고를 수 있다.
  python studio/real/real142.py --exe "dist\\Lectern Studio\\Lectern.exe\""""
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
sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright  # noqa: E402

import flow  # noqa: E402
import realwin as R  # noqa: E402

BUNDLE = Path(R.EXE).parent / '_internal' / 'equion' / 'bin' / 'equion.exe' if R.EXE else None
EXE = BUNDLE if BUNDLE and BUNDLE.is_file() else Path(os.environ.get('EQUION_EXE', ''))
if not EXE.is_file():
    print('빌드본(--exe)이나 EQUION_EXE 가 있어야 합니다 — 건너뜁니다\n0개 중 실패 0개')
    sys.exit(0)
base = Path(tempfile.mkdtemp(prefix='lec-real142-'))
config, home, proj = base / 'config', base / 'home', base / '전망 연구'
for d in (config / 'addons', home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'theme': 'default'}), encoding='utf-8')
R.mark_seen(config)
os.environ['LECTERN_HOME'] = str(home)
os.environ['EQUION_UNDO_DIR'] = str(base / 'undo')
if EXE != BUNDLE:
    (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': str(EXE), 'version': '0.14.1', 'protocol': 3}), encoding='utf-8')


def eq(*args: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith('CLAUDE') and k not in ('PYTHONPATH', 'VIRTUAL_ENV', 'EQUION_WHO')}
    r = subprocess.run([str(EXE), *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    assert r.returncode == 0, (args, r.stdout[-300:], r.stderr[-300:])


eq('new', '소비.equion', '--example', 'macro_q')
eq('소비.equion', 'est', 'cons', 'dlog(CP) c dlog(Y)')
REPORT = proj / '보고서.md'
REPORT.write_text('# 보고서\n\n그림을 넣을 자리다.\n\n끝.\n', encoding='utf-8')
WIN = '.st-win:not([hidden])'
PIECES = f"() => {{ const w = document.querySelector('{WIN}').getBoundingClientRect(); return [...document.querySelectorAll('{WIN} .eq-panel')].map((x) => [x.querySelector('.eq-panel-title').textContent, x.getBoundingClientRect().top < w.bottom]); }}"
SKIN = f"() => ['.st-files', '{WIN} .eq-top', '{WIN}', '{WIN} .eq-out td', '{WIN} .eq-panel-head'].map((s) => {{ const c = getComputedStyle(document.querySelector(s)); return [c.backgroundColor, c.color, c.fontFamily, c.fontSize].join(' '); }})"
errors: list[str] = []
win = None


def clipboard(put: str | None = None) -> str:
    """Windows 클립보드의 글 — 브라우저를 거치지 않고. put 을 주면 그 글을 놓는다"""
    if put is not None:
        subprocess.run(['powershell', '-NoProfile', '-Command', '[Console]::InputEncoding = [Text.Encoding]::UTF8; Set-Clipboard -Value ([Console]::In.ReadToEnd())'], input=put.encode('utf-8'), timeout=60)
        return put
    out = subprocess.run(['powershell', '-NoProfile', '-Command', '[Console]::OutputEncoding = [Text.Encoding]::UTF8; Get-Clipboard -Raw'], capture_output=True, timeout=60).stdout
    return out.decode('utf-8', 'replace').replace('\r\n', '\n').strip('\n')


before = clipboard()   # 사용자가 복사해 둔 글 — 끝나면 돌려놓는다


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
        page.set_default_timeout(15000)
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
        obj = lambda n: page.locator(f'.st-list .row.st-obj[data-obj="{n}"]')   # noqa: E731
        chart = lambda: R.wait(lambda: page.locator(f'{WIN} .eq-out pre.lec-chart svg').count() > 0, 40)   # noqa: E731

        print('[조각]')
        page.locator('#lec-tree .row.file', has_text='보고서').first.click()
        R.wait(lambda: '넣을 자리' in page.inner_text('#lec-view'), 20)
        page.locator('#lec-view p', has_text='넣을 자리').click()
        page.locator('#lec-spaces button', has_text='분석').first.click()
        page.locator('.st-list .row.st-file').first.dblclick()
        R.wait(lambda: obj('CP').count() == 1, 90)
        obj('CP').dblclick()
        R.wait(lambda: page.locator(f'{WIN} .eq-panel').count() == 3, 40)
        chart()
        got = page.evaluate(PIECES)
        R.check('시리즈 하나가 조각 셋으로, 내리지 않고', [x[0] for x in got] == ['요약', '마지막 값', '흐름'] and all(x[1] for x in got), got)
        page.screenshot(path=str(R.HERE / 'real142-series.png'))
        was = page.evaluate(SKIN)
        page.select_option('#lec-theme', 'paper')
        page.wait_for_timeout(700)
        R.check('문서 스타일을 바꿔도 분석 화면은 그대로', page.evaluate(SKIN) == was, [was, page.evaluate(SKIN)])
        page.select_option('#lec-theme', 'dark')
        R.check('— 어두운 것을 고르면 어둡게', R.wait(lambda: page.evaluate(SKIN) != was, 10))
        chart()
        page.screenshot(path=str(R.HERE / 'real142-dark.png'))
        page.select_option('#lec-theme', 'default')
        R.wait(lambda: page.evaluate(SKIN) == was, 10)

        print('[붙어 있는 머리 · 더 보기]')
        page.set_viewport_size({'width': 860, 'height': 640})
        page.wait_for_timeout(600)
        page.evaluate(f"() => {{ document.querySelector('{WIN}').scrollTop = 200; }}")
        page.wait_for_timeout(200)
        at = page.evaluate(f"() => {{ const w = document.querySelector('{WIN}'); return [w.scrollTop, Math.round(w.querySelector('.eq-top').getBoundingClientRect().top - w.getBoundingClientRect().top)]; }}")
        R.check('결과를 내려도 보기와 할 일은 제자리', at[0] > 50 and at[1] == 0, at)
        more = page.locator(f'{WIN} .eq-verbs.tasks .eq-over-btn')
        R.check("좁으면 넘치는 할 일이 '더 보기' 로", more.is_visible() and re.match(r'더 보기 \d+ ▾', more.inner_text()) is not None, page.inner_text(f'{WIN} .eq-bar'))
        flow.press(page, '이름 바꾸기')
        R.check('— 거기서 고르면 폼이 열린다', R.wait(lambda: page.locator(f'{WIN} .eq-form').is_visible() and '이름' in page.inner_text(f'{WIN} .eq-form'), 30))
        page.keyboard.press('Escape')
        page.set_viewport_size({'width': 1500, 'height': 900})
        page.wait_for_timeout(600)
        chart()

        print('[복사 · 보고서로]')
        page.bring_to_front()
        page.locator(f'{WIN} .eq-panel', has_text='마지막 값').locator('[data-act=panel-copy]').click()
        R.check('조각의 복사가 Windows 클립보드에 표로', R.wait(lambda: re.match(r'기간\t', clipboard()) and clipboard().count('\n') == 8, 15), clipboard()[:200])
        page.locator(f'{WIN} .eq-panel', has_text='흐름').locator('.st-grip').click()
        R.menu_click(page, '현재 줄 아래에')
        text = lambda: REPORT.read_text(encoding='utf-8')   # noqa: E731
        R.check('그 조각만 보고서에', R.wait(lambda: text().count('<!-- equion ') == 1 and '```vega-lite' in text() and '|---' not in text(), 30), text()[:600])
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
    if before:
        clipboard(before)
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
