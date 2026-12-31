"""사람 시나리오 — 처음 받은 작업 파일을 훑어보는 오전 (S16 미리보기 창).

1. 시리즈를 하나씩 눌러 본다 — 창 하나에서 바뀌고 탭이 쌓이지 않는다. 화살표로도 훑는다.
2. 볼 만한 것을 남긴다 — 두 번 누르기 · Enter · 탭 두 번 누르기. 남긴 것을 다시 누르면 그 창으로.
3. 미리보기에서 바로 고치기 시작한다 — 폼을 연 창은 다음 것을 눌러도 남는다. 보기 탭만 바꾼 것은 남지 않는다.
4. 여럿 고르기는 그대로, 나란히 놓고 훑기 — 미리보기 칸만 바뀐다.
5. 보던 객체를 터미널에서 지운다. 껐다 켜도 미리보기는 미리보기다.
"""
import traceback

from kit import ACTIVE, FILES, FOCUS, FORM, PICKED, TABS, eq, example, load, make, open_obj, ready, row, verb
from playwright.sync_api import sync_playwright

from harness import check, fails, menu_pick, report, serve, stop, until

base, proj, config = make('lec-st147-')
(proj / '메모.md').write_text('# 메모\n\n- 받은 자료\n', encoding='utf-8')
A = '나라.equion'
example(proj, A, (['est', 'eq_cp', 'CP c Y', '--method', 'ls'], ['graph', 'g1', 'Y', 'CP']))
PEEK = "() => [...document.querySelectorAll('.st-tab.peek [role=tab] span')].map((x) => x.firstChild.textContent)"
errors = []
server = None


def tabs(page, *want) -> bool:
    return until(page, lambda: page.evaluate(TABS) == list(want), 8000)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = load(ctx, url, errors)
        page.locator(FILES).first.click()
        until(page, lambda: row(page, 'Y').count() == 1, 15000)

        print('[1. 하나씩 눌러 훑는다]')
        for n in ('Y', 'CP', 'eq_cp', 'g1'):
            row(page, n).click()
            check(f'{n} — 한 번 누르면 보이고 창은 하나', ready(page, n) and page.evaluate(TABS) == [n] and page.evaluate(PEEK) == [n], page.evaluate(TABS))
        row(page, 'Y').click()
        ready(page, 'Y')
        page.keyboard.press('ArrowRight')
        check('화살표로 옮겨 멈추면 보이고 초점은 목록에', ready(page, 'CP') and page.evaluate(FOCUS) == 'CP' and page.evaluate(TABS) == ['CP'], [page.evaluate(TABS), page.evaluate(FOCUS)])
        for n in ('I', 'G', 'X', 'M', 'R'):
            row(page, n).click(no_wait_after=True)
        check('빠르게 이어 누르면 마지막 것만', ready(page, 'R') and page.evaluate(TABS) == ['R'] and page.locator('.st-win').count() == 1, page.evaluate(TABS))

        print('[2. 남긴다]')
        row(page, 'Y').dblclick()
        check('두 번 누르면 남는다', ready(page, 'Y') and page.evaluate(PEEK) == [], page.evaluate(PEEK))
        row(page, 'CP').click()
        check('다음 것은 새 미리보기로', ready(page, 'CP') and tabs(page, 'Y', 'CP') and page.evaluate(PEEK) == ['CP'], page.evaluate(TABS))
        page.locator('.st-tab.peek [role=tab]').dblclick()
        check('탭을 두 번 눌러도 남는다', until(page, lambda: page.evaluate(PEEK) == [], 3000), page.evaluate(PEEK))
        row(page, 'I').click()
        ready(page, 'I')
        row(page, 'I').press('Enter')
        check('Enter 도', until(page, lambda: page.evaluate(PEEK) == [], 3000) and tabs(page, 'Y', 'CP', 'I'), page.evaluate(TABS))
        row(page, 'Y').click()
        check('이미 창으로 열린 것이면 그 창으로 — 늘지 않는다', ready(page, 'Y') and tabs(page, 'Y', 'CP', 'I') and page.evaluate(PEEK) == [], page.evaluate(TABS))

        print('[3. 미리보기에서 고치기 시작]')
        row(page, 'G').click()
        ready(page, 'G')
        page.keyboard.press('2')
        page.locator('.st-win:not([hidden]) [data-into]').nth(1).click()
        page.wait_for_timeout(500)
        check('보기만 바꾼 것은 그대로 미리보기', page.evaluate(PEEK) == ['G'], page.evaluate(PEEK))
        verb(page, '설명·단위')
        check('폼을 열면 남는다', until(page, lambda: bool(page.evaluate(FORM)) and page.evaluate(PEEK) == [], 10000), page.evaluate(PEEK))
        box = page.locator('.st-win:not([hidden]) .eq-form input[type=text]').first
        box.fill('적던 설명')
        row(page, 'X').click()
        check('다른 것을 눌러도 적던 창이 남는다', ready(page, 'X') and 'G' in page.evaluate(TABS) and page.evaluate(PEEK) == ['X'], page.evaluate(TABS))
        row(page, 'G').click()
        check('— 돌아오면 적던 글 그대로', until(page, lambda: page.evaluate(ACTIVE) == 'G' and box.input_value() == '적던 설명', 8000))

        print('[4. 여럿 고르기 · 나란히]')
        n = len(page.evaluate(TABS))
        row(page, 'X').click()
        ready(page, 'X')
        row(page, 'M').click(modifiers=['Control'])
        page.wait_for_timeout(500)
        check('Ctrl+누르기는 고르기만', page.evaluate(PICKED) == ['X', 'M'] and len(page.evaluate(TABS)) == n and page.evaluate(ACTIVE) == 'X', page.evaluate(TABS))
        row(page, 'M').click()
        check('고른 것 가운데 하나를 누르면 그것이 보인다', ready(page, 'M') and page.evaluate(PEEK) == ['M'], page.evaluate(PEEK))
        page.locator('.st-tab', has_text='CP').first.click()
        ready(page, 'CP')
        row(page, 'M').press('Control+Enter')
        check('Ctrl+Enter — 옆에 열고 남긴다', until(page, lambda: page.locator('.st-win:not([hidden])').count() == 2, 8000) and page.evaluate(PEEK) == [], page.evaluate(PEEK))
        row(page, 'R').click()
        ready(page, 'R')
        seen = "() => [...document.querySelectorAll('.st-win:not([hidden]) .eq-title')].map((x) => x.textContent)"
        until(page, lambda: len(page.evaluate(seen)) == 2, 5000)
        other = [x for x in page.evaluate(seen) if x != 'R']
        row(page, 'X').click()
        check('나란히 — 미리보기 칸만 바뀐다', ready(page, 'X') and until(page, lambda: sorted(page.evaluate(seen)) == sorted([*other, 'X']), 5000), [other, page.evaluate(seen)])

        print('[5. 지워진 것 · 껐다 켜기]')
        row(page, 'g1').click()
        ready(page, 'g1')
        eq(proj, A, 'delete', 'g1')
        check('보던 것이 밖에서 지워져도 화면이 산다', until(page, lambda: row(page, 'g1').count() == 0 and 'g1' not in page.evaluate(TABS), 20000), page.evaluate(TABS))
        row(page, 'I').click()
        ready(page, 'I')
        row(page, 'eq_cp').click()
        check('그 뒤에도 누르면 보인다', ready(page, 'eq_cp'), page.evaluate(TABS))
        was = [page.evaluate(TABS), page.evaluate(PEEK)]
        page.wait_for_timeout(1500)
        page.close()
        page = load(ctx, url, errors, analysis=False)
        check('껐다 켜도 미리보기는 미리보기', until(page, lambda: [page.evaluate(TABS), page.evaluate(PEEK)] == was, 30000) and len(was[1]) == 1, [was, page.evaluate(TABS), page.evaluate(PEEK)])
        check('오류 없음', not errors, errors)
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
report()
