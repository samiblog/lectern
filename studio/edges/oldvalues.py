"""보고서 쪽 마무리 (S13) — 내보내기 전에 분석과 다른 표를 알리기(메뉴 · PDF·인쇄 창) · 글에 남은 옛 값 바꾸기(하나 · 우클릭 · 모두) · 되돌리기."""
import re
import traceback

from kit import claude, example, load, make, open_file, open_obj, ready
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop, until

base, proj, config = make('lec-stold-')
A = '소비.equion'
example(proj, A, (['est', 'eq_c', 'dlog(CP) c dlog(Y)'],))
REPORT = proj / '보고서.md'
REPORT.write_text('# 소비 보고서\n\n앞글.\n\n## 추정\n\n여기에 표를 넣는다.\n\n## 맺음\n\n끝.\n', encoding='utf-8')
VIEW = '.st-win:not([hidden])'
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
STATUS = "() => { const b = document.querySelector('#lec-st-sent'); return b && !b.hidden ? b.textContent.trim() : null; }"
errors = []
server = None
read = lambda: REPORT.read_text(encoding='utf-8')  # noqa: E731
coefs = lambda: re.search(r'^\| dlog\(Y\) \| ([\d.]+) \| ([\d.]+)', read(), re.M).groups()  # noqa: E731


def export_menu(page):
    page.locator('#lec-btn-export').click()
    until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
    return page.evaluate("() => [...document.querySelectorAll('#lec-menu > *')].map((x) => x.innerText.split('\\n')[0].trim())")


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = load(ctx, url, errors, analysis=False)
        page.locator('#lec-tree .row', has_text='보고서').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('여기에 표를 넣는다')", 10000)
        page.locator('#lec-view p', has_text='여기에 표를').click()
        page.keyboard.press('F9')
        until(page, "() => document.querySelector('.st-list .row.st-file')", 30000)
        open_file(page, A)
        open_obj(page, 'eq_c')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        menu_click(page, '보고 있는 문서의 현재 줄 아래에')
        check('준비 — 표 둘', until(page, lambda: page.evaluate(MARKS) == ['ok', 'ok'], 20000), page.evaluate(MARKS))
        b0, se0 = coefs()
        REPORT.write_text(read().replace('앞글.', f'소득이 1% 늘면 소비는 {float(b0):.2f}% 는다. 표준오차는 {float(se0):.3f}이다.').replace('끝.', f'탄력성 {float(b0):.2f}을 전망에 쓴다.'), encoding='utf-8')
        until(page, lambda: '전망에 쓴다' in page.locator('#lec-view').inner_text(), 10000)
        until(page, lambda: page.evaluate(MARKS) == ['ok', 'ok'], 20000)

        print('[1. 내보내기 전에]')
        items = export_menu(page)
        check('모두 같으면 내보내기 메뉴는 그대로', not any('분석' in x for x in items), items)
        page.keyboard.press('Escape')
        claude(proj, A, 'genr', 'CP = CP + 0.3 * Y')
        claude(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y)')
        until(page, lambda: page.evaluate(MARKS) == ['changed', 'changed'], 20000)
        items = export_menu(page)
        check('분석과 다른 표가 있으면 맨 위에 알린다 — 내보내는 길은 그대로', '분석과 다른 표·차트 2개' in items[0] and items[1] == '무엇인지 보기' and any('html로 저장' in x for x in items), items)
        menu_click(page, 'html로 저장')
        until(page, "() => !document.querySelector('#lec-print').hidden", 8000)
        check('내보내기 창에도 한 줄', '분석과 다른 표·차트 2개' in page.locator('#lec-print-ext').inner_text(), page.locator('#lec-print-ext').inner_text())
        page.locator('#lec-print-ext button').click()
        expect(page, '— 누르면 창을 닫고 목록을', lambda: page.locator('#lec-print').is_hidden() and any('모두 다시 보내기 (2)' in x for x in menu_items(page, sub=False)), lambda: menu_items(page, sub=False))
        menu_click(page, '낡은 것 모두 다시 보내기 (2)')
        until(page, lambda: page.evaluate(MARKS) == ['ok', 'ok'], 20000)
        b1, se1 = coefs()
        old, new = f'{float(b0):.2f}', f'{float(b1):.2f}'
        check('새 값은 다르다 (준비)', old != new and f'{float(se0):.3f}' != f'{float(se1):.3f}', [b0, b1, se0, se1])
        items = export_menu(page)
        check('글에 옛 값이 남으면 그것도 알린다', '글에 옛 값이 3곳' in items[0], items[:2])
        page.keyboard.press('Escape')

        print('[2. 옛 값 바꾸기]')
        page.locator('#lec-st-sent').click()
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        page.locator('#lec-menu button', has_text=f'{old} → {new}').first.hover()
        until(page, "() => document.querySelector('#lec-submenu') && !document.querySelector('#lec-submenu').hidden", 5000)
        subs = page.locator('#lec-submenu button').all_inner_texts()
        check('목록의 하나마다 — 그 줄로 가기와 바꾸기', len(subs) == 2 and '그 줄로' in subs[0] and new in subs[1], subs)
        page.locator('#lec-submenu button', has_text='바꾸기').click()
        expect(page, '그 줄의 그 값만 바뀐다', lambda: f'소비는 {new}% 는다. 표준오차는 {float(se0):.3f}이다' in read() and f'탄력성 {old}을' in read(), lambda: read()[:200], ms=10000)
        expect(page, '— 남은 수가 준다', lambda: '옛 값 2' in (page.evaluate(STATUS) or ''), lambda: page.evaluate(STATUS), ms=15000)
        page.locator('#lec-view p', has_text='탄력성').click(button='right')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        items = menu_items(page)
        check('글의 우클릭에도', any(f'옛 값 {old} 을(를) {new} 로 바꾸기' in x for x in items), items)
        menu_click(page, f'옛 값 {old}')
        expect(page, '— 바뀐다', lambda: f'탄력성 {new}을' in read(), lambda: read()[-80:], ms=10000)
        page.locator('#lec-view p', has_text='탄력성').click()
        page.keyboard.press('Control+z')
        page.wait_for_timeout(300)
        page.keyboard.press('Control+z')
        expect(page, 'Ctrl+Z 로 하나씩 되돌린다', lambda: f'소비는 {old}% 는다' in read() and f'탄력성 {old}을' in read(), lambda: read()[:200], ms=10000)
        until(page, lambda: '옛 값 3' in (page.evaluate(STATUS) or ''), 15000)

        print('[3. 모두]')
        said = []
        page.once('dialog', lambda d: (said.append(d.message), d.dismiss()))
        page.locator('#lec-st-sent').click()
        menu_click(page, '옛 값 모두 바꾸기 (3)')
        page.wait_for_timeout(400)
        check('묻고 — 어느 줄의 무엇인지 보인다. 그만두면 그대로', said and f'{old} → {new}' in said[0] and '3행' in said[0] and f'탄력성 {old}을' in read(), said)
        page.once('dialog', lambda d: d.accept())
        page.locator('#lec-st-sent').click()
        menu_click(page, '옛 값 모두 바꾸기 (3)')
        expect(page, '세 곳을 한 번에', lambda: f'소비는 {new}% 는다. 표준오차는 {float(se1):.3f}이다' in read() and f'탄력성 {new}을' in read(), lambda: read()[:200], ms=10000)
        expect(page, '— 알릴 것이 없어진다', lambda: page.evaluate(STATUS) == '분석 출처 2', lambda: page.evaluate(STATUS), ms=15000)
        page.locator('#lec-view p', has_text='탄력성').click()
        page.keyboard.press('Control+z')
        expect(page, '— 되돌리기는 한 걸음', lambda: f'소비는 {old}% 는다' in read() and f'탄력성 {old}을' in read(), lambda: read()[:200], ms=10000)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
