"""화면 N% 와 문서 폭 (D240): 1280×720 장을 칸 폭에 맞춰 줄인 비율을 상태줄에 보인다 — 60% 아래면 강조, 누르면 크게 보는 길
(그때 쓸모 있는 것만 — 넓힐 자리가 없으면 문서 폭은 빼고, 감춘 패널은 빼고). 툴바의 문서 폭(↔)은 슬라이드 틀에도 듣는다 — '폭 가득' 이면 칸 폭 전체"""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-slidezoom-'))
proj = base / 'proj'
proj.mkdir(parents=True)
DECK = ('---\nmarp: true\n---\n\n# 표지\n\n---\n\n<!-- layout: two -->\n\n## 두 칸\n\n::: a\n- 첫째\n- 둘째\n:::\n\n::: b\n| 항목 | 값 |\n|---|--:|\n| 가 | 1 |\n:::\n\n'
        '---\n\n## 셋째 장\n\n글\n')
(proj / '발표.md').write_text(DECK, encoding='utf-8', newline='\n')
(proj / '문서.md').write_text('# 문서\n\n본문\n', encoding='utf-8', newline='\n')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko'}), encoding='utf-8')
server, url, port = serve(proj, config)
extra = []
OPEN = "(path) => import('/static/js/store.js').then(({ emit }) => emit('open', { type: 'doc', path, force: true }))"
# 지금 배율(%) — 상태줄과 견줄 실제 값
SCALE = "() => Math.round(parseFloat(document.querySelector('#lec-view').style.getPropertyValue('--slide-scale')) * 100)"
CHIP = "() => { const b = document.querySelector('#lec-st-zoom'); return { hidden: b.hidden, text: b.textContent, warn: b.classList.contains('warn'), title: b.title }; }"


def run():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1200, 'height': 860})
        page.on('pageerror', lambda e: extra.append(str(e)[:200]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row')
        root = lambda cls: page.evaluate(f"document.documentElement.classList.contains('{cls}')")

        def show(path):
            page.evaluate(OPEN, path)
            page.wait_for_function("(n) => document.querySelector('#lec-st-path')?.textContent.includes(n)", arg=path, timeout=20000)
            page.wait_for_timeout(400)

        def menu():
            page.locator('#lec-st-zoom').click()
            page.wait_for_timeout(150)
            return page.locator('#lec-menu').inner_text()

        def pick(label):
            page.locator('#lec-menu button', has_text=label).first.click()
            page.wait_for_timeout(300)

        def follows(name, before=None):
            """상태줄의 N% 가 실제 배율을 따른다 (before 를 주면 그보다 커졌는지도)"""
            until(page, f"() => document.querySelector('#lec-st-zoom').textContent === `화면 ${{({SCALE})()}}%`", 4000)
            n = page.evaluate(SCALE)
            chip = page.evaluate(CHIP)
            check(name, chip['text'] == f'화면 {n}%' and (before is None or n > before), (chip, n, before))
            return n

        print('[1. 좁은 칸 — 화면 N% 가 강조되어 나온다]')
        show('발표.md')
        n0 = follows('상태줄에 화면 N% — 실제 배율과 같다')
        chip = page.evaluate(CHIP)
        check('60% 아래면 강조', (n0 < 60) == chip['warn'] and n0 < 60, (n0, chip))
        check('— 설명에 읽기 어렵다는 말', '읽기 어렵습니다' in chip['title'], chip['title'])

        print('[2. 메뉴 — 그때 쓸모 있는 것만]')
        m = menu()
        check('머리에 지금 배율', f'화면에 {n0}% 로' in m, m[:80])
        check('사이드바·목차 숨기기, 새 창, 발표가 있다', all(x in m for x in ('사이드바 숨기기', '목차 숨기기', '새 창으로 옮기기', '발표')), m)
        check('칸이 좁아 문서 폭이 장을 막지 않으면 문서 폭 가득은 없다', '문서 폭 가득' not in m, m)
        check('터미널을 열지 않았으면 터미널 감추기도 없다', '터미널 감추기' not in m, m)

        print('[3. 사이드바·목차를 감추면 장이 커지고 N% 가 따라온다]')
        pick('사이드바 숨기기')
        check('사이드바가 숨는다', root('sidebar-off'))
        n1 = follows('— N% 가 커진다', n0)
        menu()
        pick('목차 숨기기')
        check('목차가 숨는다', root('toc-off'))
        n2 = follows('— N% 가 또 커진다', n1)
        check('— 강조가 풀린다 (60% 이상)', n2 < 60 or not page.evaluate(CHIP)['warn'], (n2, page.evaluate(CHIP)))
        m = menu()
        check('감춘 사이드바·목차는 메뉴에서 빠진다', '사이드바 숨기기' not in m and '목차 숨기기' not in m, m)

        page.keyboard.press('Escape')

        print('[4. 문서 폭 — 칸에 남는 폭이 있으면 가득으로]')
        page.set_viewport_size({'width': 1600, 'height': 860})
        n2 = follows('넓은 창 — 1060px 틀에서 멈춘다', n2 - 1)
        m = menu()
        check('칸이 넓어 문서 폭(1060px)이 장을 막으면 문서 폭 가득이 나온다', '문서 폭 가득' in m, m)
        pick('문서 폭 가득')
        expect(page, '툴바의 문서 폭이 가득이 된다', "() => document.querySelector('#lec-width-reset').textContent === '폭 가득'",
               lambda: page.locator('#lec-width-reset').inner_text())
        n3 = follows('— 장이 칸 폭만큼 커진다', n2)
        gap = page.evaluate("() => { const v = document.querySelector('#lec-view'); return v.closest('.lec-scroll, #lec-content')?.clientWidth - v.offsetWidth; }")
        check('— 틀이 칸 폭을 거의 다 쓴다', gap is not None and gap < 120, gap)
        m = menu()
        check('가득이면 메뉴에서 빠진다', '문서 폭 가득' not in m, m)
        page.keyboard.press('Escape')
        page.locator('#lec-width-reset').click()
        page.wait_for_timeout(300)
        n5 = page.evaluate(SCALE)
        check('문서 폭 100% 로 되돌리면 처음 틀로', n5 == n2 and page.evaluate(CHIP)['text'] == f'화면 {n5}%', (n2, n5))
        page.locator('#lec-width-wider').click()
        page.wait_for_timeout(300)
        n6 = page.evaluate(SCALE)
        check('툴바의 문서 폭 넓히기도 장에 듣는다 (예전에는 슬라이드에 듣지 않았다)', n6 > n5 and page.evaluate(CHIP)['text'] == f'화면 {n6}%', (n5, n6))
        page.locator('#lec-width-narrower').click()
        page.locator('#lec-width-narrower').click()
        page.wait_for_timeout(300)
        n7 = page.evaluate(SCALE)
        check('— 줄이기도 (90%)', n7 < n5 and '90%' in page.locator('#lec-width-reset').inner_text(), (n5, n7))
        page.locator('#lec-width-reset').click()
        page.wait_for_timeout(300)

        print('[5. 발표·문서로 보기·md 문서]')
        menu()
        pick('발표')
        expect(page, '메뉴의 발표로 지금 장부터 발표', "() => !document.querySelector('#lec-present').hidden", lambda: page.evaluate("document.querySelector('#lec-present').hidden"))
        page.keyboard.press('Escape')
        expect(page, '— Esc 로 끝난다', "() => document.querySelector('#lec-present').hidden")
        page.locator('#lec-st-slides').click()
        expect(page, '문서로 보기에서는 N% 가 없다', "() => !document.querySelector('#lec-view').classList.contains('lec-deck') && document.querySelector('#lec-st-zoom').hidden")
        page.locator('#lec-st-slides').click()
        expect(page, '— 슬라이드로 돌아오면 다시 나온다', "() => document.querySelector('#lec-view').classList.contains('lec-deck') && !document.querySelector('#lec-st-zoom').hidden")
        show('문서.md')
        check('md 문서에서는 N% 가 없다', page.evaluate(CHIP)['hidden'])

        print('[6. 터미널을 열면 터미널 감추기 — 셸은 그대로]')
        show('발표.md')
        page.locator('#lec-btn-term').click()
        until(page, "() => document.documentElement.classList.contains('term-on')", 8000)
        page.wait_for_timeout(500)
        m = menu()
        if page.evaluate("document.documentElement.classList.contains('term-bottom')"):
            check('아래 터미널은 장의 폭을 먹지 않아 감추기가 없다', '터미널 감추기' not in m, m)
            page.keyboard.press('Escape')
        else:
            before = page.evaluate(SCALE)
            check('오른쪽 터미널이면 터미널 감추기가 있다', '터미널 감추기' in m, m)
            pick('터미널 감추기')
            check('— 터미널 칸이 닫힌다', not root('term-on'))
            follows('— 장이 커진다', before)
            check('— 셸은 끝내지 않는다 (터미널 탭이 남는다)', page.evaluate("document.querySelectorAll('#lec-term-tabs .term-tab').length") >= 1)

        print('[7. 좁은 창 — 목차는 이미 겹쳐 보이는 방식이라 메뉴에 없다]')
        page.set_viewport_size({'width': 1000, 'height': 800})
        page.wait_for_timeout(500)
        follows('창을 줄이면 N% 가 따라 작아진다')
        m = menu()
        check('1080px 아래 창에서는 목차 숨기기가 없다', '목차 숨기기' not in m, m)
        page.keyboard.press('Escape')

        check('화면 오류 없음', not extra, extra[:3])
        b.close()


try:
    run()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
