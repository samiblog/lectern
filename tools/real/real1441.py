"""0.144.1 — 마인드맵의 단계별 확대 (D265) 를 실제 창(WebView2)에서: Ctrl+휠 한 칸에 한 단계, 가리킨 자리는 그대로, 앱 화면은 함께 커지지 않는다.
    python tools/real/real1441.py [--exe <Lectern.exe>]"""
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

base = Path(tempfile.mkdtemp(prefix='lec-real1441-'))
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
        page.locator('#lec-view h1').click()
        page.keyboard.press('Alt+g')
        R.check('마인드맵으로', R.wait(lambda: page.evaluate(MODE) == 'map' and any('환율을' in x for x in page.evaluate(NODES)), 20), page.evaluate(NODES))

        OUT = "() => [devicePixelRatio, innerWidth]"
        K = "() => Number(/scale\\(([\\d.]+)\\)/.exec(document.querySelector('.lec-docmap svg.dm-svg > g').getAttribute('transform'))[1])"
        SHOWN = "() => document.querySelector('.lec-docmap .dm-scale').textContent"
        settle(page)
        page.click('.lec-docmap [data-dm-act="real"]')
        settle(page)
        app = page.evaluate(OUT)
        a = page.evaluate(AT, '환율을')
        x, y = a[0] + a[2] / 2, a[1] + a[3] / 2
        page.mouse.move(x, y)
        seen = []
        page.keyboard.down('Control')
        for _ in range(3):
            page.mouse.wheel(0, -100)
            page.wait_for_timeout(300)
            seen.append(round(page.evaluate(K), 2))
        page.keyboard.up('Control')
        R.check('Ctrl+휠 한 칸에 한 단계', seen == [1.1, 1.2, 1.3] and page.evaluate(SHOWN) == '130%', (seen, page.evaluate(SHOWN)))
        a = page.evaluate(AT, '환율을')
        R.check('가리킨 가지는 그 자리에', abs(a[0] + a[2] / 2 - x) < 3 and abs(a[1] + a[3] / 2 - y) < 3, (x, y, a))
        page.screenshot(path=str(R.HERE / 'real1441.png'))
        r = page.locator('.lec-docmap .dm-tools').bounding_box()
        page.mouse.move(r['x'] + r['width'] / 2, r['y'] + 10)
        page.keyboard.down('Control')
        page.mouse.wheel(0, 100)
        page.keyboard.up('Control')
        page.wait_for_timeout(500)
        R.check('막대 위에서도 마인드맵만 — 앱 화면은 그대로', round(page.evaluate(K), 2) == 1.2 and page.evaluate(OUT) == app, (page.evaluate(K), app, page.evaluate(OUT)))
        page.click('.lec-docmap [data-dm-act="fit"]')
        settle(page)
        page.click('.lec-docmap [data-dm-act="in"]')
        settle(page)
        R.check('단추도 한 단계', page.evaluate(SHOWN).endswith('%') and round(page.evaluate(K), 2) in (1.1, 1.2, 1.3), (page.evaluate(K), page.evaluate(SHOWN)))
        R.check('화면 오류 없음', not errors, errors[:5])
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    quit_window()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
