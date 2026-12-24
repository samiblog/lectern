"""0.143 — 문서의 마인드맵 (D262) 과 스타일 (D263) 을 실제 창(WebView2)에서: Alt+G 로 나란히, 가지와 글이 서로 따라가고, 스타일을 고르고, 표의 실제 모습, 글은 그대로, 껐다 켜도 스타일이 남는다.
  python tools/real/real143.py [--exe <Lectern.exe>]"""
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

base = Path(tempfile.mkdtemp(prefix='lec-real143-'))
config, home, proj = base / 'config', base / 'home', base / '마인드맵 폴더'
for d in (config, home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
os.environ['LECTERN_HOME'] = str(home)
TEXT = '''# 구리 점검

구매를 나눠서 하기를 건의함. 재고가 얇음.

## 수요

- 전력망이 이끎
  - 신흥국이 절반임
- 제조업은 보합임

## 가격

표 1. 평균 가격

| 분기 | 달러 |
|---|---:|
| 1분기 | 9,754 |

자료: 월별 가격 (2026)
'''
DOC = proj / '보고서.md'
DOC.write_bytes(TEXT.encode('utf-8'))
NODES = "() => [...document.querySelectorAll('.lec-docmap .dm-n')].sort((a, b) => a.dataset.i - b.dataset.i).map((e) => e.textContent.trim())"
LOOK = "() => document.querySelector('.lec-docmap svg.dm-svg')?.dataset.look ?? ''"
MODE = "() => document.querySelector('#lec-docmap-mode [aria-pressed=\"true\"]')?.dataset.mode ?? ''"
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


def open_doc(page):
    page.locator('#lec-tree .row[data-doc="보고서.md"]').click()
    R.wait(lambda: '구리 점검' in page.inner_text('#lec-view'), 15)


def quit_window():
    if win and win.poll() is None:
        win.terminate()
        try:
            win.wait(10)
        except Exception:   # noqa: BLE001
            win.kill()


try:
    with sync_playwright() as p:
        page = start(p)
        open_doc(page)
        page.locator('#lec-view h1').click()
        page.keyboard.press('Alt+g')
        R.check('Alt+G — 나란히, 짧은 문서는 모두 펼친다', R.wait(lambda: page.evaluate(MODE) == 'split' and '신흥국이 절반임' in page.evaluate(NODES), 20), (page.evaluate(MODE), page.evaluate(NODES)))
        page.wait_for_timeout(600)
        page.locator('.dm-n', has_text='제조업은 보합임').click()
        R.check('가지를 누르면 글의 현재 줄이 그 줄로', R.wait(lambda: '현재 줄 9행' in page.inner_text('#lec-status'), 10), page.inner_text('#lec-status')[:120])
        page.locator('#lec-view li', has_text='전력망이 이끎').first.click(position={'x': 30, 'y': 8})
        R.check('글을 누르면 그 가지가 표시된다', R.wait(lambda: (page.evaluate("() => document.querySelector('.dm-n.sel')?.textContent") or '').startswith('전력망이 이끎'), 10), (page.evaluate("() => document.querySelector('.dm-n.sel')?.textContent"), page.inner_text('#lec-status')[-40:]))
        page.locator('.dm-n', has_text='표 1. 평균 가격').click()
        page.keyboard.press('s')
        R.check('S — 스타일 열여섯 가지 (D268)', R.wait(lambda: page.locator('.dm-looks:not([hidden]) [data-dm-look]').count() == 16, 10))
        page.locator('[data-dm-look="5"]').click()
        R.check("'가지별 바탕' 이 바로 입혀진다", R.wait(lambda: page.evaluate(LOOK) == 'zone', 10), page.evaluate(LOOK))
        page.screenshot(path=str(Path(tempfile.gettempdir()) / 'real143-split.png'))
        page.keyboard.press('Escape')
        page.click('#lec-docmap-mode [data-mode="map"]')
        page.wait_for_timeout(600)
        page.locator('.dm-n', has_text='표 1. 평균 가격').click()
        R.check('마인드맵만 — 표를 고르면 실제 표', R.wait(lambda: '9,754' in page.locator('.dm-card').inner_text(), 10))
        page.screenshot(path=str(Path(tempfile.gettempdir()) / 'real143-map.png'))
        page.click('#lec-docmap-mode [data-mode="text"]')
        R.check('글로 돌아온다', R.wait(lambda: page.evaluate(MODE) == 'text' and not page.locator('.lec-docmap').count(), 10))
        R.check('파일은 그대로', DOC.read_bytes().decode('utf-8') == TEXT)
        page.wait_for_timeout(800)
        quit_window()
        page = start(p)
        open_doc(page)
        R.check('다시 켜면 글로 열린다', R.wait(lambda: page.evaluate(MODE) == 'text', 15), page.evaluate(MODE))
        page.locator('#lec-view h1').click()
        page.keyboard.press('Alt+g')
        R.check('Alt+G 는 마지막에 고른 마인드맵만, 스타일도 그대로', R.wait(lambda: page.evaluate(MODE) == 'map' and page.evaluate(LOOK) == 'zone', 20), (page.evaluate(MODE), page.evaluate(LOOK)))
        R.check('화면 오류 없음', not errors, errors[:5])
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    quit_window()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
