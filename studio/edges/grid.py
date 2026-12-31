"""값 격자의 화면 점검 (S6): 열기 · 옮기기 · 치기 · 되돌리기 · 복사와 붙여 넣기 · 저장 · 틀린 칸 · 늘리기와 새 시리즈 · 식의 열 · 밖에서 바뀜 · 닫기 전에 묻기 · 되살리기 · 보기만 하는 프로젝트.

실제 equion(0.13 — 요청 values)을 띄운다 — 없으면 건너뛴다. 터미널의 Claude 가 하는 일은 equion 명령으로 흉내 낸다."""
import json
import shutil
import traceback

from kit import ACTIVE, FILES, LOG, MENU, NOTICE, TABS, claude, example, load, make, open_obj, ready, row, typed, until, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop

base, proj, config = make('lec-grid-')
A = example(proj, extra=(['est', 'eq_c', 'dlog(CP) c dlog(Y)'],))
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
errors = []
server = None

W = "document.querySelector('.st-win:not([hidden])')"
G = "window.__st().active?.grid"
GRID = '.st-win:not([hidden]) .st-grid'
SEL = f"() => {{ const g = {G}; const p = (r) => [...g.periods, ...g.ahead][r]; return [g.cols[g.sel.c].name, p(g.sel.r), g.cols[g.sel.c2].name, p(g.sel.r2)]; }}"
DRAFT = f"() => [...{G}.draft.values()].map((c) => `${{c.name}} ${{c.period}} ${{c.text}}`)"
FOOT = f"() => {W}?.querySelector('.st-grid-foot')?.innerText.replace(/\\s+/g, ' ').trim() || ''"
SAVE = f"() => {{ const b = {W}?.querySelector('[data-act=grid-save]'); return b.hidden ? null : [b.textContent, b.disabled]; }}"
DOT = "() => !!document.querySelector('.st-tab.active .st-unsaved')"
EDITING = f"() => {{ const i = {W}?.querySelector('.st-gi'); return i && !i.hidden ? i.value : null; }}"
HEADS = f"() => [...{W}.querySelectorAll('.st-gh .st-gc b')].map((x) => x.textContent)"
VALUES = "([path, names]) => import('/ext/js/engine.js').then((e) => e.call(window.__S.tab, 'values', { path, names })).then((r) => Object.fromEntries(r.columns.map((c) => [c.name, Object.fromEntries(r.periods.map((p, i) => [p, c.values[i]]))])))"


def drawn(page, name: str = '', ms: int = 20000) -> bool:
    return until(page, lambda: page.evaluate(f"() => {{ const w = window.__st().active; return !!w?.grid && w.drawn && !w.drawing && !w.dirty && !w.running && !!{W}?.querySelector('.st-gr'); }}")
                 and (not name or page.evaluate(ACTIVE) == name), ms)


def cell(page, name: str, period: str):
    """그 칸 (보이는 곳에 있어야)"""
    at = page.evaluate(f"([n, p]) => {{ const g = {G}; return [[...g.periods, ...g.ahead].indexOf(p), g.cols.findIndex((c) => c.name === n), window.__st().active.id]; }}", [name, period])
    return page.locator(f'#st-g{at[2]}-{at[0]}-{at[1]}')


def goto(page, period: str) -> None:
    page.keyboard.press('Control+g')
    page.keyboard.type(period)
    page.keyboard.press('Enter')


def values(page, *names: str) -> dict:
    return page.evaluate(VALUES, [A, list(names)])


def saved(page, ms: int = 20000) -> bool:
    return until(page, lambda: page.evaluate(NOTICE).startswith('저장했습니다') and not page.evaluate(DRAFT), ms) and drawn(page)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = load(ctx, url, errors)
        page.set_default_timeout(6000)
        asked = []
        answer = {'ok': True}
        page.on('dialog', lambda d: (asked.append(d.message), d.accept() if answer['ok'] else d.dismiss()))

        print('[1. 열기]')
        page.locator(FILES).first.dblclick()
        ready(page, '소비')
        row(page, 'CP').click()
        row(page, 'Y').click(modifiers=['Control'])
        row(page, 'Y').click(button='right')
        until(page, MENU, 10000)
        menu_click(page, '값 고치기')
        check('고른 시리즈의 격자가 열린다 — 처음 누른 것의 미리보기 말고 객체 창은 없다', drawn(page, 'CP · Y — 값') and page.evaluate(TABS) == ['소비', 'CP', 'CP · Y — 값'] and page.locator('.st-tab.peek').count() == 1, page.evaluate(TABS))
        check('— 초점은 칸에, 마지막 기간부터', page.evaluate("() => document.activeElement.classList.contains('st-grid')") and page.evaluate(SEL)[1] == '2024Q4', page.evaluate(SEL))
        check('— 열은 고른 차례', page.evaluate(HEADS) == ['CP', 'Y'], page.evaluate(HEADS))
        check('— 보이는 줄만 그린다', 5 < page.locator(f'{GRID} .st-gr').count() < 60, page.locator(f'{GRID} .st-gr').count())
        check('— 파일 끝 다음의 빈 기간', page.locator(f'{GRID} .st-gr.ahead').count() == 4)
        check('— 고친 것이 없으면 저장할 수 없다', page.evaluate(SAVE) == ['저장', True], page.evaluate(SAVE))
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page, '소비')
        row(page, 'I').click()   # 함께 고른 것을 풀고
        open_obj(page, 'CP')
        verb(page, '값 고치기')
        check('객체 창의 할 일 단추로도', drawn(page, 'CP — 값'), page.evaluate(ACTIVE))
        page.keyboard.press('Control+w')
        check('— 고친 것이 없으면 묻지 않고 닫는다', until(page, lambda: 'CP — 값' not in page.evaluate(TABS), 5000) and not asked, asked)
        page.locator('.st-tab', has_text='CP · Y — 값').click()
        drawn(page, 'CP · Y — 값')
        check('탭을 누르면 초점은 칸에', page.evaluate("() => document.activeElement.classList.contains('st-grid')"))

        print('[2. 옮기기와 치기]')
        page.keyboard.press('Control+ArrowUp')
        check('Ctrl+↑ 첫 기간으로', page.evaluate(SEL)[:2] == ['CP', '1980Q1'], page.evaluate(SEL))
        check('— 그 줄이 보인다', cell(page, 'CP', '1980Q1').is_visible())
        page.keyboard.press('PageDown')
        far = page.evaluate(SEL)[1]
        check('PgDn 한 화면', far > '1983', far)
        page.keyboard.press('End')
        check('End 줄의 끝', page.evaluate(SEL)[0] == 'Y')
        goto(page, '2019-4')
        check('기간으로 가기 (2019-4 → 2019Q4)', page.evaluate(SEL)[1] == '2019Q4' and page.evaluate("() => document.activeElement.classList.contains('st-grid')"), page.evaluate(SEL))
        page.keyboard.press('Home')
        tabs = page.evaluate(TABS)
        page.keyboard.type('700.25')
        check('숫자를 치면 그 칸에 적힌다 — 보기를 고르지 않는다', page.evaluate(EDITING) == '700.25' and page.evaluate(TABS) == tabs, page.evaluate(EDITING))
        page.keyboard.press('Enter')
        check('Enter 는 적고 아래로', page.evaluate(DRAFT) == ['CP 2019Q4 700.25'] and page.evaluate(SEL)[1] == '2020Q1', [page.evaluate(DRAFT), page.evaluate(SEL)])
        check('— 고친 칸이 표시되고 저장 단추에 수', 'new' in cell(page, 'CP', '2019Q4').get_attribute('class') and page.evaluate(SAVE) == ['저장 (1칸)', False] and page.evaluate(DOT), page.evaluate(SAVE))
        page.keyboard.type('-1,234.5')
        page.keyboard.press('Tab')
        check('Tab 은 오른쪽으로, 쉼표 든 수', page.evaluate(SEL)[:2] == ['Y', '2020Q1'] and cell(page, 'CP', '2020Q1').text_content() == '-1,234.500', cell(page, 'CP', '2020Q1').text_content())
        before = values(page, 'Y')['Y']['2020Q1']
        page.keyboard.press('F2')
        check('F2 는 있던 값에서 (반올림하지 않은 수)', abs(float(page.evaluate(EDITING)) - before) < 1e-9, [page.evaluate(EDITING), before])
        page.keyboard.press('ArrowLeft')
        check('— ← 는 글 안에서 옮긴다', page.evaluate(EDITING) is not None)
        page.keyboard.type('9')
        page.keyboard.press('Escape')
        check('Esc 는 버린다', len(page.evaluate(DRAFT)) == 2 and page.evaluate(EDITING) is None, page.evaluate(DRAFT))
        page.keyboard.press('Enter')
        page.keyboard.press('Enter')
        check('고치지 않고 나가면 고친 것이 아니다', len(page.evaluate(DRAFT)) == 2, page.evaluate(DRAFT))
        cell(page, 'CP', '2019Q4').dblclick()
        page.keyboard.press('Control+a')
        page.keyboard.type(str(values(page, 'CP')['CP']['2019Q4']))
        page.keyboard.press('Enter')
        check('파일의 값으로 되적으면 고친 것에서 빠진다', page.evaluate(DRAFT) == ['CP 2020Q1 -1,234.5'], page.evaluate(DRAFT))
        page.keyboard.press('Control+z')
        page.keyboard.press('Control+z')
        check('Ctrl+Z 되돌리기', page.evaluate(DRAFT) == ['CP 2019Q4 700.25'], page.evaluate(DRAFT))
        page.keyboard.press('Control+y')
        check('Ctrl+Y 다시 하기', len(page.evaluate(DRAFT)) == 2, page.evaluate(DRAFT))
        page.keyboard.press('/')
        check('/ 는 명령 줄로', page.evaluate("() => document.activeElement.classList.contains('eq-input')"))
        page.keyboard.press('Escape')
        page.keyboard.press('Shift+F6')
        page.keyboard.press('Shift+F6')
        check('Shift+F6 두 번(출력 기록을 지나)으로 돌아온다 — 칸에', page.evaluate("() => document.activeElement.classList.contains('st-grid')"))

        print('[3. 여러 칸 · 복사 · 붙여 넣기]')
        page.locator('.st-win:not([hidden]) [data-act=grid-drop]').click()
        check('고친 것 버리기', page.evaluate(DRAFT) == [] and not page.evaluate(DOT))
        page.keyboard.press('Control+z')
        check('— 버린 것도 Ctrl+Z 로 돌아온다', len(page.evaluate(DRAFT)) == 2)
        page.locator('.st-win:not([hidden]) [data-act=grid-drop]').click()
        goto(page, '2020Q1')
        page.keyboard.press('Home')
        page.keyboard.press('Shift+ArrowDown')
        page.keyboard.press('Shift+ArrowRight')
        v = values(page, 'CP', 'Y')
        four = [v['CP']['2020Q1'], v['Y']['2020Q1'], v['CP']['2020Q2'], v['Y']['2020Q2']]
        check('Shift+화살표로 네 칸 — 아래에 평균과 합계', page.evaluate(SEL) == ['CP', '2020Q1', 'Y', '2020Q2'] and '4칸' in page.evaluate(FOOT) and f'{sum(four):,.4f}'[:7] in page.evaluate(FOOT), page.evaluate(FOOT))
        page.keyboard.press('Control+c')
        clip = page.evaluate('() => navigator.clipboard.readText()').replace('\r\n', '\n')
        check('Ctrl+C 는 엑셀이 읽는 꼴 — 반올림하지 않은 수', [float(x) for x in clip.replace('\n', '\t').split('\t') if x] == four and clip.count('\t') == 2, repr(clip))
        goto(page, '2021Q1')
        page.keyboard.press('Home')
        page.keyboard.press('Control+v')
        check('Ctrl+V 로 그대로', len(page.evaluate(DRAFT)) == 4 and page.evaluate(SEL) == ['CP', '2021Q1', 'Y', '2021Q2'], [page.evaluate(DRAFT), page.evaluate(SEL)])
        page.evaluate("() => navigator.clipboard.writeText('1\\t2\\t3\\r\\n4\\t\\t6\\r\\n')")
        goto(page, '2022Q1')
        page.keyboard.press('Home')
        page.keyboard.press('Control+v')
        toast = page.evaluate("() => document.querySelector('#lec-toast').textContent")
        check('엑셀 범위 — 빈 칸은 결측으로, 격자 밖은 알린다', '2칸은 넣지 않았습니다' in toast and 'Y 2022Q2 ' in page.evaluate(DRAFT) and 'CP 2022Q2 4' in page.evaluate(DRAFT), [toast, page.evaluate(DRAFT)])
        page.evaluate("() => navigator.clipboard.writeText('5')")
        page.keyboard.press('Control+v')
        check('값 하나는 고른 칸 모두에', [x for x in page.evaluate(DRAFT) if x.endswith(' 5')] == ['CP 2022Q1 5', 'Y 2022Q1 5', 'CP 2022Q2 5', 'Y 2022Q2 5'], page.evaluate(DRAFT))
        page.keyboard.press('Delete')
        check('Delete 는 결측으로', cell(page, 'CP', '2022Q1').text_content() == 'NA' and 'CP 2022Q1 ' in page.evaluate(DRAFT), page.evaluate(DRAFT))
        cell(page, 'CP', '2022Q1').click(button='right')
        until(page, MENU, 5000)
        items = menu_items(page)
        check('오른쪽 메뉴', any(x.startswith('고친 값 되돌리기 (4칸)') for x in items) and 'CP 열기' in items, items)
        menu_click(page, '고친 값 되돌리기')
        check('— 고른 칸만 되돌린다', len(page.evaluate(DRAFT)) == 4, page.evaluate(DRAFT))
        cell(page, 'CP', '2023Q1').hover()
        page.mouse.down()
        cell(page, 'Y', '2023Q3').hover()
        page.mouse.up()
        check('끌어서 고르기', page.evaluate(SEL) == ['CP', '2023Q1', 'Y', '2023Q3'], page.evaluate(SEL))
        page.locator(f'{GRID} .st-gh .st-gc').nth(1).click()
        check('머리행을 누르면 열 전체', page.evaluate(SEL) == ['Y', '1980Q1', 'Y', '2024Q4'], page.evaluate(SEL))
        page.evaluate("() => { window.__st().active.grid.limit = 100; }")
        page.evaluate("() => navigator.clipboard.writeText('1')")
        page.keyboard.press('Control+a')
        page.keyboard.press('Control+v')
        toast = page.evaluate("() => document.querySelector('#lec-toast').textContent")
        check('한도를 넘으면 넣지 않고 말한다', '100칸까지' in toast and len(page.evaluate(DRAFT)) == 4, toast)

        print('[4. 저장]')
        page.locator('.st-win:not([hidden]) [data-act=grid-drop]').click()
        first = values(page, 'CP', 'Y')
        goto(page, '2024Q3')
        page.keyboard.press('Home')
        page.keyboard.type('860')
        page.keyboard.press('Enter')
        page.keyboard.type('twelve')
        page.keyboard.press('Enter')
        check('수가 아닌 칸은 붉게 — 아래에 까닭', 'bad' in cell(page, 'CP', '2024Q4').get_attribute('class'))
        rows = len(page.evaluate(LOG))
        page.keyboard.press('Control+s')
        check('틀린 칸이 있으면 저장하지 않는다', until(page, lambda: '저장하지 않았습니다 — 수가 아닌 칸 1개: CP 2024Q4' in page.evaluate(NOTICE), 5000) and values(page, 'CP')['CP'] == first['CP'], page.evaluate(NOTICE))
        check('— 그 칸으로 간다', page.evaluate(SEL)[:2] == ['CP', '2024Q4'] and '수가 아닙니다' in page.evaluate(FOOT), page.evaluate(FOOT))
        page.keyboard.type('870.5')
        page.keyboard.press('Control+s')
        check('치던 칸까지 한 번에 저장', saved(page), page.evaluate(NOTICE))
        now = values(page, 'CP', 'Y')
        check('— 그 칸들만 바뀐다', now['CP'] == first['CP'] | {'2024Q3': 860, '2024Q4': 870.5} and now['Y'] == first['Y'])
        check('— 한 일에 한 줄', len(page.evaluate(LOG)) == rows + 1 and page.evaluate(LOG)[-1].startswith('edit '), page.evaluate(LOG)[-2:])
        check('— 낡은 결과를 알리고 저절로 다시 하지 않는다', '낡았습니다' in page.evaluate(NOTICE) and page.locator('.st-win:not([hidden]) .eq-notice button').all_text_contents() == ['eq_c'], page.evaluate(NOTICE))
        check('— 탭의 점이 사라진다', not page.evaluate(DOT) and page.evaluate(SAVE) == ['저장', True])
        page.locator('.st-win:not([hidden]) .eq-notice button').click()
        check('— 단추로 그 식의 창', ready(page, 'eq_c'), page.evaluate(ACTIVE))
        page.locator('.st-tab', has_text='CP · Y — 값').click()
        drawn(page, 'CP · Y — 값')

        print('[5. 늘리기 · 새 시리즈 · 식의 열]')
        goto(page, '2025Q1')
        page.keyboard.press('Home')
        page.keyboard.type('880')
        page.keyboard.press('Enter')
        check('빈 기간에 적으면 그 아래로 더 이어진다', page.locator(f'{GRID} .st-gr.ahead').count() == 5, page.locator(f'{GRID} .st-gr.ahead').count())
        page.keyboard.press('Control+s')
        check('저장하면 파일의 기간이 늘어난다', saved(page) and values(page, 'CP')['CP'].get('2025Q1') == 880 and values(page, 'Y')['Y'].get('2025Q1', 0) is None, page.evaluate(NOTICE))
        page.locator('.st-win:not([hidden]) [data-act=grid-add]').click()
        until(page, "() => /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)", 5000)
        page.keyboard.type('dlog(CP)')
        page.keyboard.press('Enter')
        check('식을 열로', until(page, lambda: page.evaluate(HEADS) == ['CP', 'Y', 'dlog(CP)'], 10000), page.evaluate(HEADS))
        page.keyboard.type('1')
        toast = page.evaluate("() => document.querySelector('#lec-toast').textContent")
        check('— 식의 열은 고칠 수 없다 (까닭을 말한다)', page.evaluate(EDITING) is None and not page.evaluate(DRAFT) and '식' in toast, toast)
        page.locator('.st-win:not([hidden]) [data-act=grid-add]').click()
        until(page, "() => /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)", 5000)
        page.keyboard.type('DUM')
        page.keyboard.press('Enter')
        check('없는 이름은 새 시리즈의 빈 열', until(page, lambda: page.evaluate(HEADS)[-1:] == ['DUM'], 10000), page.evaluate(HEADS))
        goto(page, '2020Q1')
        for x in ('0', '1', '1', '0'):
            page.keyboard.type(x)
            page.keyboard.press('Enter')
        page.keyboard.press('Control+s')
        check('— 저장하면 만들어진다', saved(page) and values(page, 'DUM')['DUM'].get('2020Q2') == 1 and row(page, 'DUM').count() == 1, page.evaluate(NOTICE))
        cell(page, 'dlog(CP)', '2020Q2').click(button='right')
        until(page, MENU, 5000)
        menu_click(page, '이 열 빼기')
        check('이 열 빼기 — 파일은 그대로', until(page, lambda: page.evaluate(HEADS) == ['CP', 'Y', 'DUM'], 8000) and len(page.evaluate(LOG)) == 5, [page.evaluate(HEADS), page.evaluate(LOG)])

        print('[6. 밖에서 바뀜]')
        goto(page, '2010Q1')
        page.keyboard.press('Home')
        page.keyboard.type('555')
        page.keyboard.press('Enter')
        claude(proj, A, 'edit', 'Y=999@2010Q1')
        check('터미널이 다른 칸을 고치면 — 고치던 것을 둔 채 새 값', until(page, lambda: cell(page, 'Y', '2010Q1').text_content() == '999.000', 15000) and page.evaluate(DRAFT) == ['CP 2010Q1 555'], [page.evaluate(DRAFT), page.evaluate(NOTICE)])
        page.keyboard.type('55')
        claude(proj, A, 'edit', 'Y=998@2010Q2')
        until(page, lambda: cell(page, 'Y', '2010Q2').text_content() == '998.000', 15000)
        check('— 치는 중이던 글도 그대로', page.evaluate(EDITING) == '55', page.evaluate(EDITING))
        page.keyboard.press('Escape')
        claude(proj, A, 'edit', 'CP=444@2010Q1')
        check('같은 칸을 고쳤으면 표시한다', until(page, lambda: 'clash' in (cell(page, 'CP', '2010Q1').get_attribute('class') or ''), 15000) and 'CP 2010Q1' in page.evaluate(NOTICE), page.evaluate(NOTICE))
        page.keyboard.press('Control+s')
        check('— 보고 다시 저장하면 이 값으로', saved(page) and values(page, 'CP')['CP']['2010Q1'] == 555, page.evaluate(NOTICE))
        # 화면이 알기 전에 저장을 누른 때 — 옛 차례로 보내면 equion 이 거절하고, 격자가 다시 읽어 맞춘다
        page.keyboard.type('601')
        page.keyboard.press('Enter')
        page.evaluate("() => { window.__st().active.grid.revision -= 1; }")
        page.keyboard.press('Control+s')
        check('차례가 어긋나도 앞 값이 그대로면 저절로 맞춰 저장', saved(page), page.evaluate(NOTICE))
        at = page.evaluate(SEL)
        page.keyboard.type('602')
        page.keyboard.press('Enter')
        page.evaluate(f"([n, p]) => {{ const g = {G}; g.revision -= 1; const c = g.draft.values().next().value; c.old = 1; }}", at[:2])
        page.keyboard.press('Control+s')
        check('앞 값이 달라졌으면 저장하지 않고 묻는다', until(page, lambda: '저장하지 않았습니다 — 그사이' in page.evaluate(NOTICE), 10000) and len(page.evaluate(DRAFT)) == 1, page.evaluate(NOTICE))
        page.keyboard.press('Control+s')
        check('— 다시 누르면 저장', saved(page), page.evaluate(NOTICE))
        goto(page, '2011Q1')
        page.keyboard.press('Home')
        page.keyboard.type('1')
        page.keyboard.press('Enter')
        typed(page, 'Y2 = Y * 2')
        page.keyboard.press('Enter')
        ready(page, 'Y2')
        page.locator('.st-tab', has_text='— 값').click()
        check('명령 줄로 다른 일을 해도 고치던 것은 남는다', drawn(page) and page.evaluate(DRAFT) == ['CP 2011Q1 1'], page.evaluate(DRAFT))
        claude(proj, A, 'delete', 'DUM')
        check('보던 시리즈를 지우면 알리고 나머지는 그대로', until(page, lambda: 'DUM' in page.evaluate(NOTICE), 15000) and page.evaluate(HEADS) == ['CP', 'Y'] and page.evaluate(DRAFT) == ['CP 2011Q1 1'], [page.evaluate(NOTICE), page.evaluate(HEADS)])

        print('[7. 닫기 전에]')
        answer['ok'] = False
        asked.clear()
        page.keyboard.press('Control+w')
        check('저장하지 않은 칸이 있으면 묻는다', until(page, lambda: len(asked) == 1, 5000) and '저장하지 않은 칸이 1개' in asked[0] and any('— 값' in x for x in page.evaluate(TABS)), asked)
        until(page, lambda: 'dirty' in json.dumps(page.evaluate("() => 'dirty'")), 100)
        page.locator('.lec-tab .tab-close, #lec-tabs [data-close]').first.click()
        check('프로젝트를 닫을 때도', until(page, lambda: len(asked) == 2, 5000) and '소비.equion' in asked[1] and page.evaluate('() => window.__S.tabs.length') == 1, asked)
        lines = page.evaluate("() => import('/static/js/editor.js').then((m) => m.hasUnsavedEdits())")
        check('다시 불러오기·앱 끄기 앞에서도 (코어의 저장하지 않은 편집에 든다)', lines is True)
        answer['ok'] = True
        page.keyboard.press('Control+s')
        page.locator(GRID).focus()
        page.keyboard.press('Control+s')
        check('저장하면 묻지 않는다', saved(page) and page.evaluate("() => import('/static/js/editor.js').then((m) => m.hasUnsavedEdits())") is False, page.evaluate(NOTICE))

        print('[8. 되살리기]')
        page.wait_for_timeout(900)
        page.close()
        page = load(ctx, url, errors)
        check('다시 열면 그 격자가 되살아난다', until(page, lambda: any('— 값' in x for x in page.evaluate(TABS)), 15000), page.evaluate(TABS))
        page.locator('.st-tab', has_text='— 값').click()
        check('— 값도', drawn(page) and page.evaluate(HEADS)[:2] == ['CP', 'Y'], page.evaluate(HEADS))
        page.close()

        print('[9. 보기만 하는 프로젝트 · 영어]')
        page = load(ctx, url, errors)
        page.evaluate('() => { window.__S.tab.readonly = true; }')
        page.evaluate(f"() => import('/ext/js/windows.js').then((m) => m.openGrid(window.__S.tab, '{A}', ['CP', 'eq_c', '없는이름']))")
        check('보기만 하는 프로젝트 — 보이지만 단추가 없다', drawn(page) and page.evaluate(SAVE) is None and page.locator(f'{GRID} .st-gr.ahead').count() == 0, page.evaluate(SAVE))
        check('— 없는 이름을 알린다', '없는이름' in page.evaluate(NOTICE), page.evaluate(NOTICE))
        page.keyboard.type('3')
        check('— 쳐도 적히지 않는다', page.evaluate(EDITING) is None and not page.evaluate(DRAFT))
        page.close()
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
    shutil.rmtree(base, ignore_errors=True)
report()
