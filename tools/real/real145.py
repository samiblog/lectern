"""0.145.0 — 부제 (D266), 표 스타일 (D267), 마인드맵 스타일 9~16 (D268) 을 실제 창(WebView2)에서. 부제: 넣기 창으로 넣고, 그 자리에서 고치고, 마인드맵에서 고치고, 비워 없앤다. 문서에는 맨 앞 설정의 그 줄만.
    python tools/real/real145.py [--exe <Lectern.exe>]"""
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

base = Path(tempfile.mkdtemp(prefix='lec-real145-'))
config, home, proj = base / 'config', base / 'home', base / '마인드맵 폴더'
for d in (config, home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'docmap': 'map', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
os.environ['LECTERN_HOME'] = str(home)
TEXT = '''# 구리 점검

구매를 나눠서 하기를 건의함.

## 1. 수요

- 전력망이 이끎
  - 신흥국이 절반임
- 제조업은 보합임

## 2. 가격

표 1. 평균 가격

| 분기 | 달러 |
|---|---:|
| 1분기 | 9,754 |

자료: 월별 가격 (2026)

## 3. 건의

- 나눠서 산다
- 환율을 본다
'''
DOC = proj / '보고서.md'
DOC.write_bytes(TEXT.encode('utf-8'))
AT = "(t) => { const e = [...document.querySelectorAll('.lec-docmap .dm-n:not(.dm-gone)')].find((x) => x.textContent.trim().startsWith(t)); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }"
EDIT = "() => document.querySelector('.dm-edit textarea')?.value ?? null"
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


def text():
    return DOC.read_bytes().decode('utf-8')


def saved(want, sec=10):
    return R.wait(lambda: text() == want, sec)


def settle(page):
    """마인드맵이 멎을 때까지"""
    last = None
    for _ in range(50):
        page.wait_for_timeout(100)
        now = page.evaluate("() => { const m = document.querySelector('.lec-docmap'); return m && !m.classList.contains('dm-settling') && !m.querySelector('.dm-gone') ? [...m.querySelectorAll('.dm-n')].map((e) => { const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]; }).join() : null; }")
        if now and now == last:
            return
        last = now


def pick(page, start):
    settle(page)
    a = page.evaluate(AT, start)
    page.mouse.click(a[0] + min(20, a[2] / 2), a[1] + a[3] / 2)
    settle(page)


def drag(page, start, to, where):
    settle(page)
    a, b = page.evaluate(AT, start), page.evaluate(AT, to)
    page.mouse.move(a[0] + 10, a[1] + a[3] / 2)
    page.mouse.down()
    page.mouse.move(a[0] + 40, a[1] + a[3] / 2 + 10, steps=4)
    page.mouse.move(b[0] + min(40, b[2] / 2), b[1] + b[3] * where, steps=8)
    page.wait_for_timeout(200)


try:
    with sync_playwright() as p:
        page = start(p)
        open_doc(page)
        SUB = "() => { const e = document.querySelector('#lec-view > h1 + .lec-subtitle'); return e && !e.querySelector('.lec-line-edit') ? e.textContent : null; }"
        CELL = "() => !!document.querySelector('.lec-subtitle .lec-line-edit')"
        ROOT = "() => document.querySelector('.lec-docmap .dm-root .dm-sub')?.textContent ?? ''"
        with_sub = lambda v: f'---\n부제: {v}\n---\n\n' + TEXT  # noqa: E731
        page.locator('#lec-view h1').click()
        page.keyboard.press('/')
        page.wait_for_selector('#lec-put:not([hidden])')
        page.keyboard.type('부제')
        page.wait_for_timeout(200)
        page.keyboard.press('Enter')
        R.check('넣기 창의 부제 — 제목 아래에 칸', R.wait(lambda: page.evaluate(CELL), 8), page.inner_text('#lec-view')[:80])
        page.keyboard.type('석 달에 나눠 산다')
        page.keyboard.press('Enter')
        R.check('맨 앞 설정에 한 줄', saved(with_sub('석 달에 나눠 산다')), text()[:120])
        R.check('제목 아래에 보인다', R.wait(lambda: page.evaluate(SUB) == '석 달에 나눠 산다', 8), page.evaluate(SUB))
        page.screenshot(path=str(R.HERE / 'real145.png'))
        page.locator('#lec-view > .lec-subtitle').click()
        page.keyboard.press('Enter')
        R.wait(lambda: page.evaluate(CELL), 8)
        page.keyboard.press('End')
        page.keyboard.type(': 2026년')
        page.keyboard.press('Enter')
        R.check('고치면 그 줄만 (쌍점이 들면 따옴표로)', saved(with_sub('"석 달에 나눠 산다: 2026년"')), text()[:120])
        page.wait_for_timeout(400)
        page.keyboard.press('Alt+g')
        R.check('마인드맵의 가운데 제목에도', R.wait(lambda: page.evaluate(MODE) == 'map' and page.evaluate(ROOT) == '석 달에 나눠 산다: 2026년', 20), page.evaluate(ROOT))
        settle(page)
        page.screenshot(path=str(R.HERE / 'real145-map.png'))
        page.locator('.lec-docmap .dm-root').click(button='right')
        page.locator('#lec-menu button', has_text='부제 고치기').click()
        R.wait(lambda: page.evaluate(EDIT) is not None, 8)
        page.keyboard.press('Control+a')
        page.keyboard.type('나눠서 산다')
        page.keyboard.press('Enter')
        R.check('마인드맵에서 고치기', saved(with_sub('나눠서 산다')) and R.wait(lambda: page.evaluate(ROOT) == '나눠서 산다', 8), (text()[:80], page.evaluate(ROOT)))
        settle(page)
        page.locator('.lec-docmap .dm-root').click(button='right')
        page.locator('#lec-menu button', has_text='부제 고치기').click()
        R.wait(lambda: page.evaluate(EDIT) is not None, 8)
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')
        page.keyboard.press('Enter')
        R.check('비우면 처음 글로 — 맨 앞 설정도 걷힌다', saved(TEXT), text()[:120])
        settle(page)
        page.keyboard.press('Control+z')
        R.check('Ctrl+Z', saved(with_sub('나눠서 산다')), text()[:120])
        settle(page)
        seen = []
        page.click('[data-dm-act="looks"]')
        for n in range(9, 17):
            page.click(f'[data-dm-look="{n}"]')
            page.wait_for_timeout(350)
            seen.append(page.evaluate(LOOK))
            page.screenshot(path=str(R.HERE / f'real145-look{n}.png'))
        R.check('마인드맵 스타일 9~16', seen == ['trunk', 'pill', 'bar', 'marker', 'note', 'ink', 'leaf', 'paper'], seen)
        page.click('[data-dm-act="looks"]')
        page.keyboard.press('Alt+g')
        R.wait(lambda: page.evaluate(MODE) != 'map', 15)
        if page.evaluate(MODE) != 'text':
            page.click('#lec-docmap-mode [data-mode="text"]')
        page.wait_for_timeout(500)
        before = text()
        page.locator('#lec-view .table-wrap td').first.click(button='right')
        page.locator('#lec-menu button', has_text='표 스타일…').click()
        page.wait_for_selector('#lec-tpick:not([hidden])')
        page.wait_for_timeout(400)
        page.screenshot(path=str(R.HERE / 'real145-table.png'))
        R.check('표 스타일 창 — 그 표를 열 가지로', page.locator('#lec-tpick .dpick-card table').count() == 10 and '9,754' in page.locator('#lec-tpick .dpick-card').nth(9).inner_text())
        page.locator('#lec-tpick .dpick-card[data-n="4"]').click()
        R.check('표 바로 위에 한 줄', saved(before.replace('| 분기 |', '<!-- 표: 스타일 4 진한 머리행 -->\n| 분기 |')), text()[-260:])
        R.check('그 모양으로 그린다', R.wait(lambda: page.locator('#lec-view table.lec-ts-solid').count() == 1, 8))
        page.wait_for_timeout(300)
        page.keyboard.press('Control+z')
        R.check('Ctrl+Z 로 되돌린다', saved(before), text()[-200:])
        R.check('화면 오류 없음', not errors, errors[:5])
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    quit_window()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
