"""사람 시나리오 — 금리와 소득의 관계를 VAR 로 보는 오후 (equion 0.15.0 의 새 객체를 미리보기 창과 함께, S16).

1. 시리즈의 '속성' 에서 출처와 단위를 적는다 — 미리보기에서 바로.
2. 시리즈 둘을 골라 VAR 을 추정해 객체로 남기고, 훑어보다 다시 연다.
3. 다른 사람이 자료를 고친다 — VAR 이 낡음으로 바뀌고, 맨 위에서 모두 다시 계산한다.
4. 껐다 켜도 VAR 의 창이 그대로 열린다.
"""
import traceback

from kit import ACTIVE, FILES, FORM, NOTICE, OUT, TABS, eq, example, load, make, menu_on, ready, row, submit, verb
from playwright.sync_api import sync_playwright

from harness import check, fails, menu_pick, report, serve, stop, until

base, proj, config = make('lec-st147b-')
(proj / '메모.md').write_text('# 메모\n\n- 받은 자료\n', encoding='utf-8')
A = '나라.equion'
example(proj, A)
F = '.st-win:not([hidden]) .eq-form'
errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = load(ctx, url, errors)
        page.locator(FILES).first.click()
        until(page, lambda: row(page, 'R').count() == 1, 15000)

        print('[1. 속성]')
        row(page, 'R').click()
        ready(page, 'R')
        verb(page, '속성')
        check('속성 폼이 열리고 창이 남는다', until(page, lambda: page.locator(f'{F} [name="o:source"]').count() == 1, 10000) and page.locator('.st-tab.peek').count() == 0, page.evaluate(FORM))
        page.locator(f'{F} [name="o:source"]').fill('중앙은행')
        submit(page)
        check('출처가 파일에', until(page, lambda: '중앙은행' in eq(proj, A, 'show', 'R'), 15000), page.evaluate(NOTICE))

        print('[2. VAR 을 객체로]')
        row(page, 'Y').click()
        row(page, 'R').click(modifiers=['Control'])
        menu_on(page, 'R')
        menu_pick(page, 'VAR 추정')
        check('고른 둘이 채워진 폼', until(page, lambda: 'Y' in page.evaluate(f"() => [...document.querySelectorAll('{F} input, {F} textarea')].map((x) => x.value).join(' ')"), 15000), page.evaluate(FORM))
        page.locator(f'{F} [name="a:name"]').fill('v1')
        submit(page)
        check('VAR 객체가 생기고 그 창이 열린다', until(page, lambda: page.evaluate(ACTIVE) == 'v1' and row(page, 'v1').count() == 1, 30000) and ready(page, 'v1'), [page.evaluate(ACTIVE), page.evaluate(NOTICE)])
        head = page.locator('.st-win:not([hidden]) .eq-kindof').inner_text()
        check('창 머리에 종류 — VAR', head.strip() == 'VAR', head)
        sec = page.locator('.st-list .row.st-sec[data-sec=var]')
        check('목록의 묶음을 가리키면 우리말 뜻', '벡터자기회귀' in (sec.get_attribute('title') or ''), sec.get_attribute('title'))
        n = len(page.evaluate(TABS))
        for x in ('CP', 'I', 'v1'):
            row(page, x).click()
            ready(page, x)
        check('훑어보다 돌아오면 그 창 — 탭은 하나만 는다', page.evaluate(ACTIVE) == 'v1' and len(page.evaluate(TABS)) <= n + 1, page.evaluate(TABS))
        before = page.evaluate(OUT)

        print('[3. 자료가 바뀐다]')
        eq(proj, A, 'edit', 'Y=1400@2024Q4')
        check('VAR 에 낡음', until(page, lambda: row(page, 'v1').locator('.eq-stale').count() == 1, 20000))
        page.locator('.st-old').click()
        menu_pick(page, '모두 다시 계산')
        check('모두 다시 계산하면 낡음이 걷힌다', until(page, lambda: row(page, 'v1').locator('.eq-stale').count() == 0, 40000))
        row(page, 'v1').dblclick()
        check('— 계수가 새 자료의 것으로', ready(page, 'v1') and until(page, lambda: page.evaluate(OUT) != before, 10000))

        print('[4. 껐다 켠다]')
        page.wait_for_timeout(1500)
        page.close()
        page = load(ctx, url, errors, analysis=False)
        check('VAR 의 창이 그대로', until(page, lambda: page.evaluate(ACTIVE) == 'v1', 30000) and ready(page, 'v1'), page.evaluate(TABS))
        check('오류 없음', not errors, errors)
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
report()
