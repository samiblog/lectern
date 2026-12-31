"""0.140 사람 시나리오 여섯째 — 변수가 백 개가 넘는 파일로 하루 (S11). 나라 여덟의 자료를 받아 한국의 소비를 본다.

1. 아침 — 파일을 연다. 만든 식과 그래프가 바로 보이고, 변수는 '시리즈 124' 한 줄이다. 펼쳐서 이름을 훑고, 뜻은 창 아래에서 읽는다.
2. 변수 둘을 골라 연다 — 멀리 떨어진 둘을 내려가며 고른다. 창을 열어도 보던 자리가 그대로다.
3. 식을 하나 더 — 명령 줄로 추정한다. 변수 이름을 보고 있던 자리는 그대로이고, 새 식은 위의 '식' 에 있다.
4. 변수를 더한다 — 비율을 하나 만든다. 이름 차례로 보면 제 이름의 자리에 있다.
5. Claude 가 터미널에서 — 변수 셋을 더 만든다. 목록이 따라오고, 고른 것과 보던 자리는 그대로다.
6. 미국 것만 — 거르고 모두 골라 함께 연다.
7. 모형을 푼다 — 풀이 결과도 이름만 촘촘히, 접은 것은 접힌 채. 되돌리면 빠진다.
8. 보고서를 옆에 두고 — 나란히 볼 때 창을 펼쳐 이름을 찾는다.
9. 다음 날 — 껐다 켜도 펼친 것 · 접은 것 · 차례가 그대로다.

실제 equion(0.13)을 띄운다 — 없으면 건너뛴다. Claude 가 하는 일은 equion 명령으로 흉내 낸다."""
import traceback

from kit import ACTIVE, FILES, LINE, PICKED, ROWS, SECS, SPACE, claude, eq, load, make, open_file, ready, row, typed, wide
from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base, proj, config = make('lec-scen140f-', '세계 경제')
W = '세계.equion'
NAMES = wide(proj, base, W)
eq(proj, W, 'est', 'eq_cp', 'KORCP c KORY', '--method', 'ls')
eq(proj, W, 'graph', 'g1', 'KORY', 'KORCP')
eq(proj, W, 'model', 'm1', '--add', 'eq_cp')
(proj / '보고서.md').write_text('# 세계 경제와 한국의 소비\n\n한국의 소비는 소득과 함께 움직인다.\n', encoding='utf-8')
errors = []
server = None

ABOUT = "() => { const a = document.querySelector('.st-about'); return a.hidden ? null : a.textContent; }"
TOP = "() => Math.round(document.querySelector('.st-list').scrollTop)"
SER = '.st-list .row.st-sec[data-sec=series]'
OF = "(kind) => { const g = document.querySelector(`.st-sec[data-sec=${kind}]`)?.nextElementSibling; return g?.getAttribute('role') === 'group' ? [...g.children].map((r) => r.dataset.obj) : []; }"
SEEN = "(name) => { const r = document.querySelector(`.st-obj[data-obj='${name}']`)?.getBoundingClientRect(); const l = document.querySelector('.st-list').getBoundingClientRect(); return !!r && r.top >= l.top - 1 && r.bottom <= l.bottom + 1; }"


def does(page, text: str, want, ms: int = 30000) -> bool:
    """명령 줄에서 한 줄 — want 가 될 때까지"""
    typed(page, text)
    page.keyboard.press('Enter')
    return until(page, lambda: not page.evaluate(LINE), 20000) and until(page, want, ms)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 860})
        page = load(ctx, url, errors)
        until(page, lambda: page.locator(FILES).count() == 1, 30000)

        print('[1. 아침 — 파일을 연다]')
        open_file(page, W)
        check('만든 것이 훑지 않아도 보인다', all(page.evaluate(SEEN, x) for x in ('eq_cp', 'g1', 'm1')), page.evaluate(ROWS))
        check('변수 124개는 한 줄로', page.inner_text(SER).split() == ['Series', '124'] and page.evaluate(SEEN, 'KORY') is False)
        page.click(SER)
        shown = page.evaluate("() => { const l = document.querySelector('.st-list').getBoundingClientRect(); return [...document.querySelectorAll('.st-names .row')].filter((r) => r.getBoundingClientRect().bottom <= l.bottom).length; }")
        check('펼치면 한 화면에 서른 개 넘게 보인다', shown > 30, shown)
        row(page, 'KORWAGE').hover()
        check('이름만 보고 모르면 아래에서 읽는다', until(page, lambda: (page.evaluate(ABOUT) or '').startswith('KORWAGE 2010Q1~2024Q4'), 3000), page.evaluate(ABOUT))

        print('[2. 멀리 떨어진 둘]')
        row(page, 'KORY').click()
        row(page, 'WTI').scroll_into_view_if_needed()
        row(page, 'WTI').click(modifiers=['Control'])
        at = page.evaluate(TOP)
        page.mouse.move(900, 300)
        check('내려가서 골라도 앞의 것이 아래에 적혀 있다', until(page, lambda: page.evaluate(ABOUT) == '2개 고름 KORY · WTI', 3000), page.evaluate(ABOUT))
        row(page, 'WTI').press('Enter')
        check('함께 연다 — 보던 자리는 그대로', ready(page, 'KORY · WTI') and abs(page.evaluate(TOP) - at) <= 2 and at > 300, [at, page.evaluate(TOP)])

        print('[3. 식을 하나 더]')
        check('명령 줄로 추정', does(page, 'ls KORI c KORY WTI', lambda: len(page.evaluate(OF, 'equation')) == 2), page.evaluate(OF, 'equation'))
        check('— 이름판의 보던 자리는 그대로', page.evaluate(SEEN, 'WTI'), page.evaluate(TOP))
        new = page.evaluate(OF, 'equation')[-1]
        page.evaluate("() => { document.querySelector('.st-list').scrollTop = 0; }")
        check('— 맨 위로 가면 새 식이 있다', page.evaluate(SEEN, new), new)

        print('[4. 변수를 더한다]')
        check('비율 하나', does(page, 'KORSAVE = 1 - KORCP/KORY', lambda: 'KORSAVE' in page.evaluate(OF, 'series')) and page.evaluate(OF, 'series')[-1] == 'KORSAVE', page.evaluate(OF, 'series')[-3:])
        page.click(f'{SER} [data-view]')
        page.locator('#lec-menu').get_by_text('이름 차례로').click()
        names = page.evaluate(OF, 'series')
        k = names.index('KORSAVE')
        check('이름 차례로 보면 제자리에', names[k - 1:k + 2] == ['KORR', 'KORSAVE', 'KORU'], names[k - 2:k + 3])

        print('[5. Claude 가 터미널에서]')
        row(page, 'KORSAVE').scroll_into_view_if_needed()
        row(page, 'KORSAVE').click()
        at = page.evaluate(TOP)
        for x in ('USASAVE = 1 - USACP/USAY', 'ZSPREAD = USAR - KORR', 'KORDY = dlog(KORY)'):
            claude(proj, W, 'genr', x)
        check('목록이 따라온다', until(page, lambda: {'USASAVE', 'ZSPREAD', 'KORDY'} <= set(page.evaluate(OF, 'series')), 20000), len(page.evaluate(OF, 'series')))
        check('— 개수도', page.inner_text(SER).split()[-1] == '128', page.inner_text(SER))
        check('— 고른 것은 그대로, 보이는 자리에', page.evaluate(PICKED) == ['KORSAVE'] and page.evaluate(SEEN, 'KORSAVE'), [page.evaluate(PICKED), at, page.evaluate(TOP)])

        print('[6. 미국 것만]')
        page.locator('.st-filter input').fill('usa')
        until(page, lambda: 'KORY' not in page.evaluate(ROWS), 3000)
        page.click(f'{SER} [data-view]')
        page.locator('#lec-menu').get_by_text('모두 고르기').click()
        usa = page.evaluate(PICKED)
        check('거른 것 모두 — 열여섯', len(usa) == 16 and all(x.startswith('USA') for x in usa), usa)
        row(page, usa[0]).press('Enter')
        check('함께 연다', until(page, lambda: page.evaluate(ACTIVE).endswith('외 14'), 20000) and ready(page), page.evaluate(ACTIVE))
        page.locator('.st-filter input').fill('')
        until(page, lambda: 'KORY' in page.evaluate(ROWS), 3000)

        print('[7. 모형을 푼다]')
        check('풀이', does(page, 'solve m1 --start 2023Q1 --end 2024Q4', lambda: 'result' in page.evaluate(SECS)), page.evaluate(SECS))
        check('풀이 결과는 접힌 채 맨 아래', list(page.evaluate(SECS))[-2:] == ['series', 'result'] and page.evaluate(SECS)['result'] is False, page.evaluate(SECS))
        res = '.st-list .row.st-sec[data-sec=result]'
        page.locator(res).scroll_into_view_if_needed()
        page.click(res)
        check('— 펼치면 같은 이름판', page.evaluate(OF, 'result') == ['KORCP_0'] and page.locator('.st-names .row[data-obj=KORCP_0]').count() == 1, page.evaluate(OF, 'result'))
        row(page, 'KORCP_0').dblclick()
        check('— 두 번 누르면 연다', ready(page, 'KORCP_0'), page.evaluate(ACTIVE))
        page.keyboard.press('Control+z')
        check('되돌리면 그 묶음이 빠진다', until(page, lambda: 'result' not in page.evaluate(SECS), 20000), page.evaluate(SECS))
        check('— 만든 변수들은 남는다', {'KORSAVE', 'ZSPREAD'} <= set(page.evaluate(OF, 'series')))

        print('[8. 보고서를 옆에 두고]')
        page.keyboard.press('Shift+F9')
        check('나란히', until(page, lambda: page.evaluate(SPACE)[1], 8000), page.evaluate(SPACE))
        if page.locator('.st-strip').is_visible():
            page.click('.st-strip')
        check('좁은 자리에서도 이름판 — 잘린 이름이 없다', until(page, lambda: page.locator('.st-names .row').count() > 100, 8000)
              and not page.evaluate("() => [...document.querySelectorAll('.st-names .label')].filter((x) => x.scrollWidth > x.clientWidth).length"))
        wide_ok = until(page, "() => { const b = document.querySelector('.st-names'); return Number(b.style.getPropertyValue('--cols')) >= 2 && b.scrollWidth <= b.clientWidth; }", 5000)
        check('— 여러 열 그대로', wide_ok)
        page.keyboard.press('Shift+F9')
        until(page, lambda: not page.evaluate(SPACE)[1], 8000)
        page.click('.st-sec[data-sec=equation]')
        page.wait_for_timeout(900)   # 되살릴 상태는 0.5초 모았다가 적는다

        print('[9. 다음 날]')
        page.close()
        server.terminate()
        server.wait(10)
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors)
        check('펼친 변수 · 접은 식 · 이름 차례', until(page, lambda: page.evaluate(OF, 'series')[:2] == ['BRENT', 'CHNCP'], 40000) and page.evaluate(SECS)['equation'] is False and page.evaluate(SECS)['graph'], page.evaluate(SECS))
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
