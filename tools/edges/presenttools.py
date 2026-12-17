"""발표 도구와 발표자 화면 (D243): 숫자+Enter · 빈 화면 · 레이저 점 · 펜 · 장 모아 보기 · 발표자 화면(다음 장·시간·남은 시간) ·
창끼리 맞추기(같은 슬라이드를 발표하는 두 창) · 청중 화면 창. Esc 는 켠 도구부터 끈다."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-presenttools-'))
NOW = "() => import('/static/js/present.js').then((m) => m.presentNow())"

DECK = """---
marp: true
duration: 1
---

# 표지

---

## 둘째 장

글.

<!-- 둘째 장의 노트 -->

---

<!-- hidden: true -->

## 숨긴 장

---

## 넷째 장

---

## 다섯째 장

---

## 여섯째 장
"""


def now(page):
    return page.evaluate(NOW) or {}


def open_deck(page, url):
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', timeout=20000)
    page.locator('#lec-tree .row.file', has_text='발표').first.click()
    page.wait_for_selector('#lec-view.lec-deck .lec-slide-wrap')


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        proj = base / '발표 과제'
        proj.mkdir()
        (proj / '발표.md').write_text(DECK, encoding='utf-8')
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'ko'}), encoding='utf-8')
        server, url, port = serve(proj, config)
        try:
            ctx = b.new_context(viewport={'width': 1400, 'height': 860})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            open_deck(page, url)
            page.click('#lec-st-present')
            page.wait_for_selector('#lec-present:not([hidden])')
            check('발표 시작 — 1장', now(page).get('index') == 0, now(page))
            check('막대의 안내에 새 키', '숫자+Enter' in page.inner_text('#lec-present .pr-hint'), page.inner_text('#lec-present .pr-hint'))

            print('[숫자+Enter]')
            page.keyboard.press('5')
            check('— 친 숫자가 막대에', '5장으로' in page.inner_text('#lec-present .pr-typed'), page.inner_text('#lec-present .pr-bar'))
            page.keyboard.press('Enter')
            check('5 Enter → 5장', now(page).get('index') == 4 and not now(page).get('typed'), now(page))
            page.keyboard.press('1')
            page.keyboard.press('Escape')
            check('Esc — 친 숫자만 지운다 (발표는 그대로)', page.is_visible('#lec-present') and not now(page).get('typed'))
            page.keyboard.press('3')
            page.keyboard.press('Enter')
            check('숨긴 장(3)의 번호 — 그 장을 보인다 (번호로 고른 것)', now(page).get('index') == 2, now(page))
            page.keyboard.press('Home')

            print('[빈 화면]')
            page.keyboard.press('b')
            check('B — 검은 화면', now(page).get('blank') == 'black' and page.is_visible('#lec-present .pr-blank'))
            page.keyboard.press('b')
            check('B 다시 — 돌아온다', now(page).get('blank') == '')
            page.keyboard.press('w')
            check('W — 흰 화면', now(page).get('blank') == 'white' and 'white' in page.get_attribute('#lec-present .pr-blank', 'class'))
            page.keyboard.press('Escape')
            check('Esc — 빈 화면만 끈다', now(page).get('blank') == '' and page.is_visible('#lec-present'))
            page.keyboard.press('.')
            page.keyboard.press('ArrowRight')
            check('. 검은 화면 → 넘기면 걷힌다', now(page).get('blank') == '' and now(page).get('index') == 1, now(page))

            print('[레이저 점 · 펜]')
            page.keyboard.press('l')
            page.mouse.move(500, 400)
            page.mouse.move(520, 410)
            check('L — 레이저 점이 마우스를 따라간다', now(page).get('tool') == 'laser' and page.is_visible('#lec-present .pr-laser'))
            page.mouse.click(520, 410)
            check('— 레이저를 켠 동안 누르기는 넘기지 않는다', now(page).get('index') == 1, now(page))
            page.keyboard.press('Escape')
            check('Esc — 레이저만 끈다', now(page).get('tool') == '' and page.is_visible('#lec-present'))
            page.keyboard.press('Control+p')
            check('Ctrl+P — 펜', now(page).get('tool') == 'pen')
            page.mouse.move(500, 300)
            page.mouse.down()
            page.mouse.move(600, 350, steps=5)
            page.mouse.up()
            check('— 그은 선 하나', now(page).get('ink') == 1, now(page))
            check('— 펜이 그었어도 장은 그대로', now(page).get('index') == 1)
            page.keyboard.press('ArrowRight')
            check('다음 장에는 선이 없다 (장마다 따로)', now(page).get('ink') == 0)
            page.keyboard.press('ArrowLeft')
            check('돌아오면 그 장의 선', now(page).get('ink') == 1, now(page))
            page.keyboard.press('e')
            check('E — 지운다', now(page).get('ink') == 0)
            page.keyboard.press('Control+p')
            check('Ctrl+P 다시 — 펜을 끈다', now(page).get('tool') == '')
            check('파일은 그대로', (proj / '발표.md').read_text(encoding='utf-8') == DECK)

            print('[장 모아 보기]')
            page.keyboard.press('g')
            page.wait_for_selector('#lec-present .pr-grid:not([hidden]) .pr-thumb')
            thumbs = page.locator('#lec-present .pr-thumb')
            check('G — 장마다 작은 그림 (숨긴 장은 흐리게)', thumbs.count() == 6 and page.locator('#lec-present .pr-thumb.hidden-slide').count() == 1, thumbs.count())
            check('— 지금 장이 표시되고 초점', page.evaluate("() => document.activeElement?.classList.contains('current') && document.activeElement.dataset.i === '1'"))
            page.keyboard.press('ArrowRight')
            page.keyboard.press('ArrowRight')
            page.keyboard.press('Enter')
            check('→ → Enter — 그 장으로, 모아 보기는 닫힌다', now(page).get('index') == 3 and not now(page).get('grid'), now(page))
            page.keyboard.press('-')
            page.locator('#lec-present .pr-thumb[data-i="5"]').click()
            check('- 로 열고 누르기 — 6장', now(page).get('index') == 5 and not now(page).get('grid'), now(page))

            print('[발표자 화면]')
            page.keyboard.press('Home')
            page.keyboard.press('p')
            check('P — 발표자 화면', now(page).get('presenter') and page.is_visible('#lec-present .pr-side'))
            check('— 다음 장', '다음 장 — 2' in page.inner_text('#lec-present .pr-next-label') and page.locator('#lec-present .pr-next .lec-slide').count() == 1, page.inner_text('#lec-present .pr-side'))
            check('— 노트 칸이 늘 보인다', page.is_visible('#lec-present .pr-notes'))
            check('— 남은 시간 (맨 앞 설정 duration: 1)', '남은 시간 0:5' in page.inner_text('#lec-present .pr-left') or '남은 시간 1:00' in page.inner_text('#lec-present .pr-left'), page.inner_text('#lec-present .pr-left'))
            stage = page.locator('#lec-present .pr-stage .pr-deck').bounding_box()
            side = page.locator('#lec-present .pr-side').bounding_box()
            check('— 지금 장은 왼쪽에 크게, 곁은 오른쪽', stage and side and stage['x'] + stage['width'] <= side['x'] + 2 and stage['width'] > side['width'], (stage, side))
            page.keyboard.press('ArrowRight')
            check('넘기면 다음 장도 따라온다 (숨긴 장은 건너뛴다)', '다음 장 — 4' in page.inner_text('#lec-present .pr-next-label'), page.inner_text('#lec-present .pr-next-label'))
            expect(page, '— 이 장의 시간이 간다', lambda: page.inner_text('#lec-present .pr-slide-time') in ('이 장 0:01', '이 장 0:02'), lambda: page.inner_text('#lec-present .pr-slide-time'), ms=3500)
            page.screenshot(path=str(Path(__file__).resolve().parents[2] / 'ui-shots' / 'presenter.png'))

            print('[창끼리 맞추기 — 같은 슬라이드를 발표하는 다른 창]')
            other = ctx.new_page()
            other.on('pageerror', lambda e: errors.append('other: ' + str(e)[:300]))
            open_deck(other, url)
            other.click('#lec-st-present')
            other.wait_for_selector('#lec-present:not([hidden])')
            expect(other, '새로 발표하는 창은 지금 장(2)으로 맞춘다', lambda: now(other).get('index') == 1, lambda: now(other))
            page.keyboard.press('ArrowRight')
            expect(other, '발표자 화면에서 넘기면 다른 창도 (숨긴 장 건너뛰어 4장)', lambda: now(other).get('index') == 3, lambda: now(other))
            other.keyboard.press('ArrowRight')
            expect(page, '다른 창에서 넘겨도 발표자 화면이 따라온다', lambda: now(page).get('index') == 4, lambda: now(page))
            page.keyboard.press('b')
            expect(other, '검은 화면도 함께', lambda: now(other).get('blank') == 'black', lambda: now(other))
            page.keyboard.press('b')
            expect(other, '— 걷기도 함께', lambda: now(other).get('blank') == '', lambda: now(other))
            other.keyboard.press('Escape')
            other.close()

            print('[청중 화면 창]')
            with ctx.expect_page() as pop:
                page.click('#lec-present [data-act="audience"]')
            aud = pop.value
            aud.on('pageerror', lambda e: errors.append('audience: ' + str(e)[:300]))
            expect(aud, '청중 화면 창이 지금 장(5)부터 발표한다', lambda: now(aud).get('index') == 4, lambda: (aud.url, now(aud)), ms=20000)
            check('— 주소에 present', 'present=4' in aud.url and 'deck=1' in aud.url, aud.url)
            page.keyboard.press('ArrowRight')
            expect(aud, '발표자 화면에서 넘기면 청중 화면도', lambda: now(aud).get('index') == 5, lambda: now(aud))
            aud.close()

            page.keyboard.press('p')
            check('P 다시 — 발표자 화면을 끈다', not now(page).get('presenter') and not page.is_visible('#lec-present .pr-side'))
            page.keyboard.press('Escape')
            check('Esc — 끝낸다', not page.is_visible('#lec-present'))
        finally:
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
