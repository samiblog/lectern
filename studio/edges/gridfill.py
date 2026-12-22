"""값 격자의 채우기와 열의 설명·단위 (S14) — 손잡이 끌기(같은 값 · 간격 · 위로 · 파일 끝 다음의 기간 · Esc) · Ctrl+D · 우클릭의 간격과 증가율 · 못 고치는 열 · 되돌리기 ·
설명과 단위를 고치면 바로 파일에, 적던 칸은 그대로."""
import json
import traceback

from kit import MENU, NOTICE, eq, example, load, make, open_file, row, until
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop

base, proj, config = make('lec-gridfill-')
A = example(proj, extra=(['est', 'eq_c', 'dlog(CP) c dlog(Y)'],))
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
errors = []
server = None
W = "document.querySelector('.st-win:not([hidden])')"
G = 'window.__st().active?.grid'
SEL = f"() => {{ const g = {G}; const p = (r) => [...g.periods, ...g.ahead][r]; return [g.cols[g.sel.c].name, p(g.sel.r), g.cols[g.sel.c2].name, p(g.sel.r2)]; }}"
DRAFT = f"() => [...{G}.draft.values()].map((c) => `${{c.name}} ${{c.period}} ${{c.text}}`)"
DOT = f"() => !{W}.querySelector('.st-fill').hidden"
FOOT = f"() => {W}?.querySelector('.st-grid-foot')?.innerText.replace(/\\s+/g, ' ').trim() || ''"


def drawn(page, ms: int = 20000) -> bool:
    return until(page, f"() => {{ const w = window.__st().active; return !!w?.grid && w.drawn && !w.drawing && !w.dirty && !w.running && !!{W}?.querySelector('.st-gr'); }}", ms)


def cell(page, name: str, period: str):
    at = page.evaluate(f"([n, p]) => {{ const g = {G}; return [[...g.periods, ...g.ahead].indexOf(p), g.cols.findIndex((c) => c.name === n), window.__st().active.id]; }}", [name, period])
    return page.locator(f'#st-g{at[2]}-{at[0]}-{at[1]}')


def value(page, name: str, period: str):
    return page.evaluate(f"([n, p]) => {{ const g = {G}; return g.cols.find((c) => c.name === n).values[g.periods.indexOf(p)]; }}", [name, period])


def goto(page, period: str) -> None:
    page.keyboard.press('Control+g')
    page.keyboard.type(period)
    page.keyboard.press('Enter')


def pick(page, name: str, a: str, z: str) -> None:
    cell(page, name, a).click()
    cell(page, name, z).click(modifiers=['Shift'])


def pull(page, to, steps: int = 6, drop: bool = True) -> None:
    """손잡이를 그 칸까지"""
    d = page.locator('.st-win:not([hidden]) .st-fill').bounding_box()
    t = to.bounding_box()
    page.mouse.move(d['x'] + 4, d['y'] + 4)
    page.mouse.down()
    page.mouse.move(t['x'] + 30, t['y'] + 12, steps=steps)
    if drop:
        page.mouse.up()


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = load(ctx, url, errors)
        until(page, "() => document.querySelector('.st-list .row.st-file')", 30000)
        open_file(page, A)
        row(page, 'CP').click()
        row(page, 'Y').click(modifiers=['Control'])
        row(page, 'Y').click(button='right')
        until(page, MENU, 10000)
        menu_click(page, '값 고치기')
        drawn(page)

        print('[1. 끌어서 채우기]')
        goto(page, '2024Q1')
        cell(page, 'CP', '2023Q1').click()
        check('고른 칸의 모서리에 손잡이', page.evaluate(DOT))
        v = page.evaluate(f"() => {{ const g = {G}; return g.cols[0].values[g.periods.indexOf('2023Q1')]; }}")
        pull(page, cell(page, 'CP', '2023Q4'))
        want = [f'CP 2023Q{i} {v:g}' for i in (2, 3, 4)]
        check('칸 하나 — 같은 값으로 이어진다', [x.split(' ')[:2] for x in page.evaluate(DRAFT)] == [['CP', '2023Q2'], ['CP', '2023Q3'], ['CP', '2023Q4']] and all(float(x.split(' ')[2]) == v for x in page.evaluate(DRAFT)), [want, page.evaluate(DRAFT)])
        check('— 채운 데까지 고른 채', page.evaluate(SEL) == ['CP', '2023Q1', 'CP', '2023Q4'], page.evaluate(SEL))
        page.keyboard.press('Control+z')
        check('— 되돌리기 한 걸음', page.evaluate(DRAFT) == [], page.evaluate(DRAFT))
        cell(page, 'Y', '2023Q1').click()
        page.keyboard.type('1000')
        page.keyboard.press('Enter')
        page.keyboard.type('1010')
        page.keyboard.press('Enter')
        pick(page, 'Y', '2023Q1', '2023Q2')
        pull(page, cell(page, 'Y', '2024Q1'))
        check('간격이 같은 두 칸 — 그 간격으로', page.evaluate(DRAFT)[2:] == ['Y 2023Q3 1020', 'Y 2023Q4 1030', 'Y 2024Q1 1040'], page.evaluate(DRAFT))
        pick(page, 'Y', '2023Q1', '2023Q2')
        pull(page, cell(page, 'Y', '2022Q3'))
        check('위로 끌면 거꾸로 이어진다', {'Y 2022Q4 990', 'Y 2022Q3 980'} <= set(page.evaluate(DRAFT)), page.evaluate(DRAFT))
        n = len(page.evaluate(DRAFT))
        pick(page, 'Y', '2023Q1', '2023Q2')
        pull(page, cell(page, 'Y', '2024Q4'), drop=False)
        check('끄는 동안 채울 데까지 테두리', page.locator('.st-win:not([hidden]) .st-fill-box').is_visible())
        page.keyboard.press('Escape')
        page.mouse.up()
        check('Esc — 그만둔다', len(page.evaluate(DRAFT)) == n and page.locator('.st-win:not([hidden]) .st-fill-box').is_hidden(), page.evaluate(DRAFT))
        page.locator('.st-win:not([hidden]) [data-act=grid-drop]').click()

        print('[2. 앞날의 기간]')
        goto(page, '2024Q4')
        pick(page, 'Y', '2024Q3', '2024Q4')
        a, z = value(page, 'Y', '2024Q3'), value(page, 'Y', '2024Q4')
        d = page.locator('.st-win:not([hidden]) .st-fill').bounding_box()
        g = page.locator('.st-win:not([hidden]) .st-grid').bounding_box()
        page.mouse.move(d['x'] + 4, d['y'] + 4)
        page.mouse.down()
        page.mouse.move(d['x'] + 4, g['y'] + g['height'] - 6, steps=4)   # 아래 가장자리에 대고 있으면 빈 기간이 이어서 나온다
        until(page, f'() => {G}.reach >= {G}.total + 9', 5000)
        page.mouse.up()
        got = page.evaluate(DRAFT)
        check('파일 끝 다음의 기간까지 한 번에 — 넷보다 많이', len(got) > 4 and got[0].startswith('Y 2025Q1') and abs(float(got[1].split(' ')[2]) - (z + 2 * (z - a))) < 1e-6, got[:6])
        page.locator('.st-win:not([hidden]) [data-act=grid-save]').click()
        expect(page, '— 저장하면 파일의 기간이 는다', lambda: page.evaluate(NOTICE).startswith('저장했습니다') and page.evaluate(f'() => {G}.total') == 180 + len(got), lambda: [page.evaluate(NOTICE), page.evaluate(f'() => {G}.total')], ms=20000)
        drawn(page)

        print('[3. 고른 범위 안에서]')
        goto(page, '2025Q1')
        pick(page, 'CP', '2024Q4', '2025Q4')
        last = value(page, 'CP', '2024Q4')
        page.keyboard.press('Control+d')
        check('Ctrl+D — 앞의 값으로 빈 칸을', [float(x.split(' ')[2]) for x in page.evaluate(DRAFT)] == [last] * 4, page.evaluate(DRAFT))
        page.keyboard.press('Control+z')
        pick(page, 'CP', '2025Q1', '2025Q4')
        cell(page, 'CP', '2025Q2').click(button='right')
        until(page, MENU, 5000)
        check('우클릭에 채우기 셋', any('아래로 채우기' in x for x in menu_items(page, sub=False)), menu_items(page, sub=False))
        page.locator('#lec-menu button', has_text='아래로 채우기').hover()
        until(page, "() => document.querySelector('#lec-submenu') && !document.querySelector('#lec-submenu').hidden", 5000)
        page.locator('#lec-submenu button', has_text='같은 증가율로').click()
        before = value(page, 'CP', '2024Q3')
        got = [float(x.split(' ')[2]) for x in page.evaluate(DRAFT)]
        check('빈 칸만 골라도 — 바로 위의 두 값에서 같은 증가율로', len(got) == 4 and all(abs(got[i] / (last * (last / before) ** (i + 1)) - 1) < 1e-9 for i in range(4)), [before, last, got])
        page.keyboard.press('Control+z')

        print('[4. 설명과 단위]')
        cell(page, 'CP', '2025Q1').click()
        page.keyboard.type('777')
        page.keyboard.press('Enter')
        cell(page, 'CP', '2025Q2').click(button='right')
        until(page, MENU, 5000)
        items = menu_items(page, sub=False)
        check('우클릭에 지금 설명과 단위', any('설명 고치기' in x for x in items) and any('단위 고치기' in x for x in items) and '실질 민간소비' in page.locator('#lec-menu').inner_text(), page.locator('#lec-menu').inner_text())
        menu_click(page, '설명 고치기')
        page.wait_for_timeout(250)
        page.keyboard.press('Control+a')
        page.keyboard.type('민간소비 (저자 추정)')
        page.keyboard.press('Enter')
        expect(page, '바로 파일에 — 터미널에서도 그 설명', lambda: '민간소비 (저자 추정)' in eq(proj, A, 'show', 'CP'), ms=15000)
        drawn(page)
        check('— 적던 칸은 그대로', page.evaluate(DRAFT) == ['CP 2025Q1 777'], page.evaluate(DRAFT))
        cell(page, 'CP', '2025Q2').click(button='right')
        until(page, MENU, 5000)
        menu_click(page, '단위 고치기')
        page.wait_for_timeout(250)
        page.keyboard.press('Control+a')
        page.keyboard.type('조 원')
        page.keyboard.press('Enter')
        expect(page, '단위도', lambda: '조 원' in eq(proj, A, 'show', 'CP'), ms=15000)
        drawn(page)
        page.keyboard.press('Control+z')
        check('Ctrl+Z 는 적던 칸부터', page.evaluate(DRAFT) == [], page.evaluate(DRAFT))

        print('[5. 못 고치는 열]')
        page.keyboard.press('Control+w')
        open_file(page, A)
        page.evaluate("(p) => import('/ext/js/windows.js').then((m) => m.openWin(window.__S.tab, p, [], { act: { grid: ['dlog(Y)', 'CP'] } }))", A)
        drawn(page)
        cell(page, 'dlog(Y)', '2024Q4').click()
        check('식의 열에는 손잡이가 없다', page.evaluate(DOT) is False)
        cell(page, 'dlog(Y)', '2024Q4').click(button='right')
        until(page, MENU, 5000)
        check('— 설명 고치기도 없다', not any('설명 고치기' in x for x in menu_items(page, sub=False)), menu_items(page, sub=False))
        page.keyboard.press('Escape')
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
