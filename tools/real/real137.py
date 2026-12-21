"""0.137 — 빌드본·설치본에서 Equion 의 객체 목록 · 여럿 고르기 · 객체 화면 · 맨 아래의 명령 줄 (D255).

실제 창(WebView2)과 설치한 equion(0.12.0 이상)으로만 보이는 것:
- 창에 든 화면 파일이 새것인지 — 묶음 행, 오른쪽 메뉴, 객체 화면의 단추, 명령 줄이 창의 맨 아래에.
- 명령 줄의 키가 창에서도 줄의 것 — F1 은 사용설명서 창을 띄우지 않고 그 명령의 설명서, Ctrl+R 은 새로 고침이 아니라 기록 창, Tab 은 초점을 옮기지 않고 받기.
- 창을 닫았다 다시 켜도 친 줄이 남는다 (창마다 포트가 달라 화면의 저장소로는 남지 않는 것 — config.json).
  python tools/real/real137.py [--exe <Lectern.exe>] [--equion <equion.exe>]
  (--equion 이 없으면 EQUION_EXE → PATH 의 equion → 옆 저장소 equion 의 .venv 차례로 찾는다)"""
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

from playwright.sync_api import sync_playwright

import realwin as R

args = R.args
EQ = None
if '--equion' in args:
    i = args.index('--equion')
    EQ = str(Path(args[i + 1]).resolve())
    del args[i:i + 2]
if not EQ:
    dev = R.REPO.parent / 'equion' / '.venv' / 'Scripts' / 'equion.exe'
    EQ = os.environ.get('EQUION_EXE') or shutil.which('equion') or (str(dev) if dev.is_file() else None)
if not EQ:
    print('equion 을 찾지 못했습니다 — --equion 으로 주세요\n0개 중 실패 1개')
    sys.exit(1)
out = subprocess.run([EQ, '--version'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout
VER = re.search(r'\d+\.\d+\.\d+', out).group(0)
if tuple(map(int, VER.split('.'))) < (0, 12, 0):
    print(f'equion {VER} — 0.12.0 이상이어야 합니다 (객체 목록 · 명령 줄)\n0개 중 실패 1개')
    sys.exit(1)

base = Path(tempfile.mkdtemp(prefix='lec-real137-'))
config = base / 'config'
home = base / 'home'
proj = base / '소비 분석'
for d in (config, home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False}), encoding='utf-8')
(proj / '메모.md').write_text('# 메모\n\n- 소비를 본다\n', encoding='utf-8', newline='\n')
os.environ['LECTERN_HOME'] = str(home)   # 이 PC 의 실제 ~/.claude 를 읽지 않게 (launch 가 os.environ 을 넘긴다)
ENV = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
TITLE = f"() => {CUR}?.querySelector('.eq-title')?.innerText || ''"
OUT_H1 = f"() => {CUR}?.querySelector('.eq-out h1')?.innerText || ''"
LINE = "() => window.__S?.pane?.eqline?.input.value ?? null"
GHOST = "() => window.__S?.pane?.eqline?.el.querySelector('.eq-ghost b').textContent || ''"
INPUT = '.eq-dock:visible .eq-input'


def equion(*a):
    r = subprocess.run([EQ, *a], cwd=proj, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
    R.check(f'equion {" ".join(a)[:50]}', r.returncode == 0, (r.stdout + r.stderr)[-300:])


def attach(p):
    """창을 띄우고 붙는다 → (창, 브라우저, 화면)"""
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
    pg.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
    pg.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
    pg.locator('.side-tabs [data-tab="equion"]').click()
    pg.wait_for_selector('#lec-equion-list .row.eq-file', timeout=60000)
    pg.locator('#lec-equion-list .row.eq-file').first.click()
    R.wait(lambda: pg.locator(INPUT).count() == 1 and pg.evaluate(OUT_H1), 60)
    return w, b, pg


errors = []
win = None
try:
    print(f'[equion {VER} 등록 · 예제 파일]')
    equion('lectern', 'install')
    equion('new', '나라.equion', '--example', 'macro_q')

    with sync_playwright() as p:
        win, b, page = attach(p)
        print('[목록 · 여럿 고르기 · 메뉴 · 객체 화면]')
        R.check('묶음 행 — 시리즈', page.locator('#lec-equion-list .row.eq-sec[data-sec=series]').count() == 1)
        page.locator('#lec-equion-list .row.eq-obj[data-obj=Y]').click()
        page.locator('#lec-equion-list .row.eq-obj[data-obj=CP]').click(modifiers=['Control'])
        page.locator('#lec-equion-list .row.eq-obj[data-obj=CP]').click(button='right')
        R.check('둘을 고른 오른쪽 메뉴', R.wait(lambda: page.locator('#lec-menu button', has_text='상관').count() >= 1, 15), page.locator('#lec-menu').inner_text())
        page.locator('#lec-menu button', has_text='상관').first.click()
        R.check('두 시리즈의 화면 — 상관', R.wait(lambda: page.evaluate(TITLE) == '2개' and '상관' in page.evaluate(f"() => {CUR}.querySelector('.eq-out').innerText"), 30), page.evaluate(TITLE))
        page.screenshot(path=str(R.HERE / 'real137-objects.png'))

        print('[명령 줄의 키]')
        page.locator('#lec-content').focus()
        page.keyboard.press('/')
        page.keyboard.type('an gran', delay=30)
        R.check('흐린 글자', R.wait(lambda: page.evaluate(GHOST) == 'ger', 10), page.evaluate(GHOST))
        page.keyboard.press('Tab')
        R.check('Tab — 받고 초점은 줄에', page.evaluate(LINE).startswith('an granger') and page.evaluate("() => document.activeElement.classList.contains('eq-input')"), page.evaluate(LINE))
        page.keyboard.press('F1')
        R.check('F1 — 그 분석의 설명서가 결과 자리에', R.wait(lambda: 'granger' in page.evaluate(OUT_H1), 15), page.evaluate(OUT_H1))
        R.check('— 사용설명서 창은 뜨지 않는다', R.new_window(b, None, 3, key='help=1') is None)
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')
        page.keyboard.type('ls CP c Y', delay=20)
        page.keyboard.press('Enter')
        R.check('Enter — 추정', R.wait(lambda: page.evaluate(OUT_H1).startswith('eq_cp'), 40), page.evaluate(OUT_H1))
        page.evaluate('() => { window.__same = true; }')
        page.keyboard.press('Control+r')
        R.check('Ctrl+R — 기록 창 (화면을 새로 부르지 않는다)', R.wait(lambda: page.locator('.eq-hist-row:visible').count() >= 2, 15) and page.evaluate('() => window.__same === true'))
        page.screenshot(path=str(R.HERE / 'real137-line.png'))
        page.keyboard.press('Escape')
        box = page.evaluate("() => { const d = document.querySelector('.eq-dock').getBoundingClientRect(), s = document.querySelector('#lec-status').getBoundingClientRect(); return [d.bottom, s.top]; }")
        R.check('줄은 상태줄 바로 위', abs(box[0] - box[1]) <= 2, box)
        win.terminate()
        win.wait(15)
        time.sleep(1)

        print('[다시 켜기]')
        win, b, page = attach(p)
        page.locator(INPUT).focus()
        R.wait(lambda: page.evaluate("() => (window.__S.tab.eqLines || []).length") >= 1, 10)
        page.keyboard.press('ArrowUp')
        R.check('친 줄이 남아 있다', page.evaluate(LINE) == 'ls CP c Y', page.evaluate(LINE))
        R.check('화면 오류 없음', not errors, errors[:5])
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    if win:
        win.terminate()
        try:
            win.wait(10)
        except Exception:   # noqa: BLE001
            win.kill()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
