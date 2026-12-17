"""장 모아 보기 (D243): Lectern 슬라이드의 장들을 작은 그림으로 — 고르기(누르기·Ctrl·Shift·방향키), 끌어서 차례 바꾸기,
Ctrl+←·→ 옮기기, 여러 장 복제·숨기기·지우기(한 번에 저장 — Ctrl+Z 한 번), 간지 묶음 접기, 두 번 누르면 그 장으로.
장 우클릭의 AI 요청 넷 (이 장 다듬기·두 장으로 나누기·요점을 표·차트로·제목을 결론으로) — 그 장의 줄 자리를 터미널에 (Enter 없이)."""
import json
import re
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-sorter-'))
NOW = "() => import('/static/js/sorter.js').then((m) => m.sorterNow())"
CAPTURE = "() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })"
LAST = "() => (window.__pasted || []).slice(-1)[0] || ''"

DECK = """---
marp: true
---

<!-- _class: lead -->

# 표지

---

## 가

가의 글.

---

## 나

---

<!-- _class: lead -->

# 둘째 마당

---

## 다

---

## 라
"""


def titles(path):
    return re.findall(r'^#{1,2} (.+)$', path.read_text(encoding='utf-8'), re.M)


def now(page):
    return page.evaluate(NOW) or {}


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        proj = base / '모아 보기 과제'
        proj.mkdir()
        doc = proj / '발표.md'
        doc.write_text(DECK, encoding='utf-8')
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'ko'}), encoding='utf-8')
        server, url, port = serve(proj, config)
        try:
            page = b.new_page(viewport={'width': 1400, 'height': 900})
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            page.evaluate(CAPTURE)
            page.locator('#lec-tree .row.file', has_text='발표').first.click()
            page.wait_for_selector('#lec-view.lec-deck .lec-slide-wrap')

            print('[열기]')
            check('상태줄에 장 모아 보기 (슬라이드로 볼 때)', page.is_visible('#lec-st-sorter'))
            page.locator('#lec-view').click(position={'x': 5, 'y': 5})
            page.keyboard.press('Control+Shift+g')
            page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb')
            check('Ctrl+Shift+G — 여섯 장의 작은 그림', page.locator('.so-thumb').count() == 6, page.locator('.so-thumb').count())
            check('— 작은 그림은 장의 복제 (제목이 보인다)', '표지' in page.inner_text('.so-thumb[data-i="0"] .so-frame'))
            check('— 첫 장이 골라져 있다', now(page).get('selected') == [0], now(page))
            check('— 장 수', '6장' in page.inner_text('#lec-sorter .so-count'))
            thumb = page.locator('.so-thumb[data-i="1"] .so-frame').bounding_box()
            check('— 작은 그림이 틀 안에 (16:9)', thumb and 150 < thumb['width'] < 400 and abs(thumb['width'] / thumb['height'] - 16 / 9) < 0.1, thumb)

            print('[고르기]')
            page.click('.so-thumb[data-i="1"]')
            page.click('.so-thumb[data-i="3"]', modifiers=['Shift'])
            check('Shift+누르기 — 이어서 (2~4장)', now(page).get('selected') == [1, 2, 3], now(page))
            check('— 고른 수가 머리에', '3장 고름' in page.inner_text('#lec-sorter .so-picked'))
            page.screenshot(path=str(Path(__file__).resolve().parents[2] / 'ui-shots' / 'sorter.png'))
            page.click('.so-thumb[data-i="2"]', modifiers=['Control'])
            check('Ctrl+누르기 — 빼기', now(page).get('selected') == [1, 3], now(page))
            page.keyboard.press('ArrowLeft')
            check('방향키 — 마지막에 누른 장(3)의 왼쪽 하나로', now(page).get('selected') == [1], now(page))
            page.keyboard.press('Shift+ArrowRight')
            check('Shift+→ — 이어서', now(page).get('selected') == [1, 2], now(page))

            print('[옮기기 — 키]')
            page.keyboard.press('Control+ArrowLeft')
            expect(page, 'Ctrl+← — 고른 두 장(가·나)이 앞으로', lambda: titles(doc) == ['가', '나', '표지', '둘째 마당', '다', '라'], lambda: titles(doc))
            expect(page, '— 다시 그려진 작은 그림에서 같은 장이 골라져 있다', lambda: now(page).get('selected') == [0, 1], lambda: now(page))
            page.keyboard.press('Control+z')
            check('Ctrl+Z 는 장 모아 보기에서 쓰지 않는다 (삼킨다)', titles(doc) == ['가', '나', '표지', '둘째 마당', '다', '라'])

            print('[끌어서 차례 바꾸기]')
            page.click('.so-thumb[data-i="5"]')
            src = page.locator('.so-thumb[data-i="5"]')
            dst = page.locator('.so-thumb[data-i="0"]')
            box = dst.bounding_box()
            src.drag_to(dst, target_position={'x': box['width'] - 8, 'y': box['height'] / 2})
            expect(page, '마지막 장(라)을 첫 장의 오른쪽에 놓기 — 2장으로', lambda: titles(doc) == ['가', '라', '나', '표지', '둘째 마당', '다'], lambda: titles(doc))
            expect(page, '— 옮긴 장이 골라져 있다', lambda: now(page).get('selected') == [1], lambda: now(page))
            text = doc.read_text(encoding='utf-8')
            check('— 구분 줄과 맨 앞 설정은 그대로', text.startswith('---\nmarp: true\n---\n') and text.count('\n---\n') == 6, text[:80])
            check('— 간지 지시어는 장과 함께 움직인다', '<!-- _class: lead -->\n\n# 둘째 마당' in text)

            print('[복제 · 숨기기 · 지우기]')
            page.click('.so-thumb[data-i="1"]')
            page.click('.so-thumb[data-i="2"]', modifiers=['Control'])
            page.keyboard.press('Control+d')
            expect(page, 'Ctrl+D — 고른 두 장을 각각 뒤에 복제', lambda: titles(doc) == ['가', '라', '라', '나', '나', '표지', '둘째 마당', '다'], lambda: titles(doc))
            expect(page, '— 복제한 장이 골라져 있다', lambda: now(page).get('selected') == [2, 4], lambda: now(page))
            asked = []
            page.once('dialog', lambda d: (asked.append(d.message), d.accept()))
            page.keyboard.press('Delete')
            expect(page, 'Delete — 묻고 지운다 (둘)', lambda: titles(doc) == ['가', '라', '나', '표지', '둘째 마당', '다'], lambda: titles(doc))
            check('— 몇 장인지 묻는다', asked and '2개 장' in asked[0], asked)
            page.click('.so-thumb[data-i="5"]')
            page.click('#lec-sorter [data-act="hide"]')
            expect(page, '숨기기 — 장 첫 줄에 hidden', lambda: '<!-- hidden: true -->\n\n## 다' in doc.read_text(encoding='utf-8'), lambda: doc.read_text(encoding='utf-8')[-200:])
            expect(page, '— 작은 그림이 흐려지고 숨김 표시', lambda: page.locator('.so-thumb.hidden-slide[data-i="5"] .so-tag').count() == 1, lambda: page.inner_text('.so-thumb[data-i="5"]'))
            check("— 단추가 '다시 보이기' 로", page.inner_text('#lec-sorter [data-act="hide"]') == '다시 보이기')
            page.keyboard.press('h')
            expect(page, 'H — 다시 보이기', lambda: 'hidden' not in doc.read_text(encoding='utf-8'), lambda: doc.read_text(encoding='utf-8')[-200:])

            print('[간지 묶음 접기]')
            fold = page.locator('.so-thumb[data-i="4"] .so-fold')
            check('간지(둘째 마당)에 접기 단추 — 뒤따르는 장 하나, 뒤에 장이 없는 간지(표지)에는 없다', fold.count() == 1 and '1' in fold.inner_text() and page.locator('.so-thumb[data-i="3"] .so-fold').count() == 0, page.locator('.so-fold').all_inner_texts())
            fold.click()
            check('누르면 그 묶음의 장들을 접는다 (화면에서만)', now(page).get('shown') == 5 and page.locator('.so-thumb[data-i="5"]').is_hidden(), now(page))
            check('— 파일은 그대로', titles(doc) == ['가', '라', '나', '표지', '둘째 마당', '다'])
            fold.click()
            check('다시 누르면 편다', now(page).get('shown') == 6)

            print('[그 장으로]')
            page.dblclick('.so-thumb[data-i="2"]')
            check('두 번 누르기 — 닫고 그 장으로', page.is_hidden('#lec-sorter'))
            top = page.evaluate("() => import('/static/js/slides.js').then((m) => import('/static/js/store.js').then((s) => m.slideAtTop(s.S.pane)))")
            check('— 칸이 그 장(3)을 보인다', top == 2, top)
            page.click('#lec-st-sorter')
            page.wait_for_selector('#lec-sorter:not([hidden])')
            check('상태줄 단추로 다시 열면 보던 장이 골라져 있다', now(page).get('selected') == [2], now(page))
            page.keyboard.press('Escape')
            check('Esc — 닫는다', page.is_hidden('#lec-sorter'))
            page.keyboard.press('Control+z')
            expect(page, '닫은 뒤 Ctrl+Z — 마지막 고치기를 되돌린다', lambda: 'hidden: true' in doc.read_text(encoding='utf-8'), lambda: doc.read_text(encoding='utf-8')[-160:])

            print('[장 우클릭 — AI 에게 이 장을]')
            wrap = page.locator('#lec-view .lec-slide-wrap').nth(2)
            wrap.scroll_into_view_if_needed()
            wrap.locator('.lec-slide').click(button='right')
            page.wait_for_selector('#lec-menu:not([hidden])')
            labels = [x.strip() for x in page.locator('#lec-menu:not([hidden]) button[data-i]').all_inner_texts()]
            for name in ('이 장 다듬기', '두 장으로 나누기', '요점을 표·차트로', '제목을 결론으로'):
                check(f'메뉴에 {name}', name in labels, labels[-6:])
            lines = page.evaluate("(el) => el.dataset.lines", wrap.element_handle())
            a, b2 = lines.split('-')
            page.locator('#lec-menu:not([hidden]) button[data-i]', has_text='제목을 결론으로').click()
            text = until(page, lambda: page.evaluate(LAST))
            check('— 그 장의 줄 자리를 담은 요청 글', f'@발표.md {a}~{b2}행' in text and '제목만 고쳐' in text, text[:200])
            check('— 슬라이드 안내를 따르고 그 장 밖은 고치지 말라고', '그 장 밖은 고치지 마' in text, text[-120:])
            wrap.locator('.lec-slide').click(button='right')
            page.locator('#lec-menu:not([hidden]) button[data-i]', has_text='두 장으로 나누기').click()
            text = until(page, lambda: page.evaluate(LAST) if '두 장' in page.evaluate(LAST) else '')
            check('두 장으로 나누기 — 구분 줄과 둘째 장의 제목', '--- 줄' in text and '둘째 장에도 제목' in text, text[:200])
            check('파일은 그대로 (요청만)', 'hidden: true' in doc.read_text(encoding='utf-8'))
        finally:
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
