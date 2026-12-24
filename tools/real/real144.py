"""0.144 — 마인드맵에서 고치기 (D264) 를 실제 창(WebView2)에서: 글 칸, 이어 쓰기, 끌어 옮기기, 절을 통째로, 표와 캡션, 메뉴, 되돌리기, 파일 감시(AI 가 고친 것), 껐다 켜기.
    python tools/real/real144.py [--exe <Lectern.exe>]"""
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

base = Path(tempfile.mkdtemp(prefix='lec-real144-'))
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

        pick(page, '환율을')
        page.keyboard.press('Enter')
        R.check('Enter — 가지 자리에 글 칸', R.wait(lambda: page.evaluate(EDIT) == '환율을 본다', 8), page.evaluate(EDIT))
        page.keyboard.press('End')
        page.keyboard.insert_text(' — 원화 기준')
        page.screenshot(path=str(R.HERE / 'real144-edit.png'))
        lines = page.evaluate("() => { const a = document.querySelector('.dm-edit textarea'); return a.clientHeight / parseFloat(getComputedStyle(a).lineHeight); }")
        R.check('한 줄 글이면 칸도 한 줄 높이', lines < 1.7, lines)
        page.keyboard.press('Shift+Enter')
        one = TEXT.replace('환율을 본다', '환율을 본다 — 원화 기준')
        R.check('Shift+Enter — 저장하고 새 칸', saved(one) and R.wait(lambda: page.evaluate(EDIT) == '', 8), text()[-80:])
        page.keyboard.insert_text('재고를 달마다 본다')
        page.keyboard.press('Enter')
        two = one.replace('원화 기준\n', '원화 기준\n- 재고를 달마다 본다\n')
        R.check('새 항목이 그 아래에', saved(two), text()[-120:])
        settle(page)
        page.keyboard.press('Control+z')
        R.check('Ctrl+Z 로 되돌린다', saved(one), text()[-120:])

        drag(page, '제조업은', '전력망이', 0.1)
        page.screenshot(path=str(R.HERE / 'real144-drag.png'))
        R.check('끄는 동안 자리를 보인다', page.locator('.dm-ghost').count() == 1 and page.locator('.dm-drop:not([hidden])').count() == 1, page.locator('.dm-drop').count())
        page.mouse.up()
        three = one.replace('- 전력망이 이끎\n  - 신흥국이 절반임\n- 제조업은 보합임\n', '- 제조업은 보합임\n- 전력망이 이끎\n  - 신흥국이 절반임\n')
        R.check('끌어서 앞으로', saved(three), text()[:200])

        settle(page)
        name = next(x for x in page.evaluate(NODES) if '가격' in x and '표' not in x)
        pick(page, name)
        page.keyboard.press('Alt+ArrowUp')
        R.check('절을 통째로 — 표와 자료 줄이 함께, 번호는 다시', R.wait(lambda: '## 1. 가격\n\n표 1. 평균 가격\n\n| 분기' in text() and '자료: 월별 가격 (2026)\n\n## 2. 수요' in text(), 10), text()[:400])
        settle(page)
        page.keyboard.press('Control+z')
        R.check('한 번에 되돌린다', saved(three), text()[:300])

        settle(page)
        a = page.evaluate(AT, '나눠서')
        page.mouse.click(a[0] + 20, a[1] + a[3] / 2, button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.inner_text('#lec-menu')
        R.check('우클릭 메뉴 — 고치기·새 항목·옮기기·지우기', all(x in items for x in ['글 고치기', '아래에 새 항목', '하위에 새 항목', '옮기기', '지우기']), items[:300])
        page.keyboard.press('Escape')

        pick(page, '나눠서')
        page.keyboard.press('Enter')
        R.wait(lambda: page.evaluate(EDIT) is not None, 8)
        page.keyboard.press('End')
        page.keyboard.insert_text(' (세 번)')
        ai = text().replace('구매를 나눠서 하기를 건의함.', '구매를 세 번에 나눠서 하기를 건의함.')
        DOC.write_bytes(ai.encode('utf-8'))   # 그사이 AI 가 다른 줄을 고친다
        page.wait_for_timeout(1800)
        R.check('쓰던 칸은 그대로', page.evaluate(EDIT) == '나눠서 산다 (세 번)', page.evaluate(EDIT))
        page.keyboard.press('Enter')
        R.check('둘 다 남는다', saved(ai.replace('- 나눠서 산다', '- 나눠서 산다 (세 번)')), text()[:120])

        pick(page, '표 1.')
        page.keyboard.press('Enter')
        R.check('표에서 Enter — 글로 데려간다', R.wait(lambda: page.evaluate(MODE) == 'split', 10), page.evaluate(MODE))
        page.keyboard.press('Escape')
        page.wait_for_timeout(400)
        last = text()
        page.click('#lec-docmap-mode [data-mode="map"]')
        settle(page)
        quit_window()
        page = start(p)
        open_doc(page)
        R.check('다시 켜도 고친 그대로', '나눠서 산다 (세 번)' in page.inner_text('#lec-view') and text() == last)
        R.check('화면 오류 없음', not errors, errors[:5])
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    quit_window()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
