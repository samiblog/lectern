"""0.142 — 별표 (D260) 를 실제 창(WebView2)에서: 우클릭해 달기, 맨 위 '별표' 묶음, 거기서 열기, 창을 껐다 켜도 그대로, 떼면 묶음이 사라진다.
  python tools/real/real142.py [--exe <Lectern.exe>]"""
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real142-'))
config, home, proj = base / 'config', base / 'home', base / '별표 폴더'
for d in (config, home, proj / '조사'):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'show_titles': False}), encoding='utf-8')
R.mark_seen(config)
os.environ['LECTERN_HOME'] = str(home)
(proj / '계획.md').write_text('# 계획\n\n본문.\n', encoding='utf-8', newline='\n')
(proj / '보고서.md').write_text('# 보고서\n\n본문.\n', encoding='utf-8', newline='\n')
(proj / '조사' / '구리.md').write_text('# 구리\n\n본문.\n', encoding='utf-8', newline='\n')
STARS = proj / '.lectern' / 'stars.md'
ROWS = "() => [...document.querySelectorAll('#lec-star-list .row')].map((r) => r.dataset.path)"
OPEN = "() => [...document.querySelectorAll('#lec-files > .side-sec.grow')].map((s) => s.id).join()"
errors: list[str] = []
win = None


def start(p):
    global win
    win, cdp = R.launch(proj, config)
    R.CONN.update(pw=p, cdp=cdp)
    for _ in range(120):
        try:
            b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
            break
        except Exception:   # noqa: BLE001
            time.sleep(0.5)
    page = R.wait(lambda: R.app_page(b), 60)
    page.set_default_timeout(12000)
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.wait_for_selector('#lec-docs-head', timeout=60000)
    return page


def quit_window():
    if win and win.poll() is None:
        win.terminate()
        try:
            win.wait(10)
        except Exception:   # noqa: BLE001
            win.kill()


def star(page, sel, label):
    page.locator(sel).first.click(button='right')
    R.wait(lambda: page.locator('#lec-menu:not([hidden])').count() == 1, 10)
    R.menu_click(page, label)


try:
    with sync_playwright() as p:
        page = start(p)
        page.wait_for_selector('#lec-tree .row.file', state='attached')
        R.check('별표가 없으면 묶음도 없다', page.locator('#lec-stars').is_hidden())
        star(page, '#lec-tree .row[data-doc="보고서.md"]', '별표 달기')
        star(page, '#lec-tree .row[data-dir="조사"]', '별표 달기')
        R.check('stars.md 에 두 줄', R.wait(lambda: STARS.exists() and STARS.read_text(encoding='utf-8').count('\n- ') == 2, 10))
        R.check('이름 옆에 ★', page.locator('#lec-tree .star-mark').count() == 2)
        page.click('#lec-stars-head')
        R.check('별표 묶음에 폴더와 문서', R.wait(lambda: page.evaluate(ROWS) == ['조사', '보고서.md'], 10), page.evaluate(ROWS))
        page.locator('#lec-star-list .row[data-path="조사"] [data-toggle]').click()
        page.locator('#lec-star-list .row[data-path="조사/구리.md"]').click()
        R.check('폴더를 펼쳐 안의 문서를 연다', R.wait(lambda: '구리' in page.inner_text('#lec-view'), 10))
        page.wait_for_timeout(800)
        quit_window()
        page = start(p)
        R.check('창을 껐다 켜도 별표 묶음이 펼쳐져 있다', R.wait(lambda: page.evaluate(OPEN) == 'lec-stars' and len(page.evaluate(ROWS)) == 2, 30), (page.evaluate(OPEN), page.evaluate(ROWS)))
        star(page, '#lec-star-list .row[data-path="보고서.md"]', '별표 떼기')
        R.wait(lambda: page.evaluate(ROWS) == ['조사'], 10)
        star(page, '#lec-star-list .row[data-path="조사"]', '별표 떼기')
        R.check('모두 떼면 묶음이 사라지고 문서가 펼쳐진다', R.wait(lambda: page.locator('#lec-stars').is_hidden() and page.evaluate(OPEN) == 'lec-docs', 10), page.evaluate(OPEN))
        R.check('문서는 그대로', (proj / '보고서.md').read_text(encoding='utf-8') == '# 보고서\n\n본문.\n')
        R.check('화면 오류 없음', not errors, errors[:5])
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    quit_window()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
