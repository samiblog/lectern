"""맨 위 줄과 파일의 일 (S13 · equion 0.14) — 표본 단추 · 낡은 결과의 수와 목록 · 모두 다시 계산(되돌리기 한 걸음) · 이름 바꾸기(열어 둔 창 · 고른 것 · 적던 칸이 따라간다) ·
다른 작업 파일과 견주기. 폼과 답은 equion 이 보낸다."""
import re
import traceback

from kit import ACTIVE, FORM, LOG, MENU, NOTICE, OUT, PICKED, TABS, WIN, claude, eq, example, load, make, open_file, open_obj, ready, row, submit, until, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop

base, proj, config = make('lec-topbar-')
A = example(proj, '소비.equion', (['est', 'eq_c', 'dlog(CP) c dlog(Y)'], ['est', 'eq_i', 'dlog(I) c dlog(Y)'], ['model', 'nara', '--add', 'eq_c', '--add', 'eq_i', '--identity', 'Y = CP + I + G + X - M + SD'],
                                  ['solve', 'nara', '--start', '2020Q1', '--end', '2024Q4']))
B = example(proj, '지난 분기.equion')
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
VIEW = '.st-win:not([hidden])'
STATE = "() => document.querySelector('.st-state')?.innerText || ''"
OLD = "() => { const b = document.querySelector('.st-old'); return b && !b.hidden ? b.textContent.trim() : ''; }"
G = 'window.__st().active?.grid'
errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = load(ctx, url, errors)
        asked = []
        page.on('dialog', lambda d: (asked.append(d.message), d.accept()))
        open_file(page, '소비')

        print('[1. 표본]')
        part = page.locator('.st-state .st-part', has_text='표본')
        check('맨 위 줄 — 파일 · 분기 · 기간 · 표본 · 고친 차례, 표본만 단추', part.count() == 1 and page.locator('.st-state .st-part').count() == 1 and '소비.equion · 분기' in page.evaluate(STATE), page.evaluate(STATE))
        check('— 낡은 것이 없으면 수도 없다', page.evaluate(OLD) == '', page.evaluate(OLD))
        part.click()
        expect(page, '누르면 표본을 정하는 폼', lambda: '표본' in page.evaluate(FORM), lambda: page.evaluate(FORM)[:200], ms=20000)
        page.fill(f'{VIEW} .eq-form [name="a:start"]', '1990Q1')
        page.fill(f'{VIEW} .eq-form [name="a:end"]', '2024Q4')
        submit(page)
        expect(page, '— 적용하면 맨 위 줄이 새 표본으로', lambda: '표본 1990Q1~2024Q4' in page.evaluate(STATE), lambda: [page.evaluate(STATE), page.evaluate(NOTICE)], ms=30000)

        print('[2. 낡은 결과]')
        claude(proj, A, 'genr', 'CP = CP + 0.05 * Y')
        expect(page, '자료가 바뀌면 낡은 결과의 수', lambda: page.evaluate(OLD) == '낡은 결과 2', lambda: page.evaluate(OLD), ms=30000)
        page.locator('.st-old').click()
        until(page, MENU, 5000)
        items = menu_items(page, sub=False)
        check('누르면 무엇이 — 식과 풀이, 모두 다시 계산', any('모두 다시 계산 (2)' in x for x in items) and any(x.startswith('eq_c') for x in items) and any(x.startswith('nara') for x in items), items)
        menu_click(page, 'eq_c')
        check('— 고르면 그 객체를 연다', ready(page, 'eq_c'), page.evaluate(ACTIVE))
        n = int(re.search(r'고친 차례 (\d+)', page.evaluate(STATE)).group(1))
        page.locator('.st-old').click()
        until(page, MENU, 5000)
        menu_click(page, '모두 다시 계산')
        expect(page, '모두 다시 계산 — 낡은 것이 없어진다', lambda: page.evaluate(OLD) == '' and '낡음' not in eq(proj, A, 'show', 'eq_c'), lambda: [page.evaluate(OLD), page.evaluate(NOTICE)], ms=60000)
        check('— 무엇이 얼마나 달라졌는지 표로', 'eq_c' in page.evaluate(OUT) and 'nara' in page.evaluate(OUT), page.evaluate(OUT)[:300])
        check('— 표본은 처음 추정한 때의 것 그대로', '1980Q2~2024Q4' in eq(proj, A, 'show', 'eq_c'), eq(proj, A, 'show', 'eq_c')[:200])
        expect(page, '— 고친 차례는 하나만 는다', lambda: f'고친 차례 {n + 1}' in page.evaluate(STATE), lambda: page.evaluate(STATE), ms=10000)
        page.locator('.st-top [data-act=undo]').click()
        expect(page, '— 되돌리기 한 걸음이면 다시 낡은 결과 2', lambda: page.evaluate(OLD) == '낡은 결과 2', lambda: page.evaluate(OLD), ms=30000)
        page.locator('.st-top [data-act=redo]').click()
        until(page, lambda: page.evaluate(OLD) == '', 30000)

        claude(proj, A, 'genr', 'NEWS = Y * 2')
        page.evaluate("(p) => import('/ext/js/engine.js').then((e) => e.loadOutline(window.__S.tab, p))", A)   # 창이 감시보다 먼저 새것을 읽어 갔다 (켜는 순간에 바뀐 파일)
        m = int(re.search(r'고친 차례 (\d+)', eq(proj, A, 'show')).group(1))
        expect(page, '밖에서 바뀐 것을 창이 먼저 읽었어도 — 맨 위 줄과 출력 기록이 따라온다', lambda: f'고친 차례 {m}' in page.evaluate(STATE) and "genr 'NEWS = Y * 2'" in page.evaluate(LOG), lambda: [m, page.evaluate(STATE), page.evaluate(LOG)[-3:]], ms=15000)

        print('[3. 이름 바꾸기]')
        open_obj(page, 'eq_c')
        row(page, 'CP').click(button='right')
        until(page, MENU, 10000)
        menu_click(page, '값 고치기')
        until(page, f"() => {{ const w = window.__st().active; return !!w?.grid && w.drawn && !w.drawing && !w.running; }}", 20000)
        page.keyboard.press('Control+g')
        page.keyboard.type('2024Q4')
        page.keyboard.press('Enter')
        page.keyboard.type('1234')
        page.keyboard.press('Enter')
        open_obj(page, 'CP')
        verb(page, '이름 바꾸기')
        until(page, lambda: page.locator(f'{VIEW} .eq-form [name="a:new"]').is_visible(), 20000)
        check('폼에 지금 이름이', page.locator(f'{VIEW} [name="a:old"]').input_value() == 'CP')
        page.fill(f'{VIEW} [name="a:new"]', 'CONS')
        submit(page)
        expect(page, '바꾸면 열어 둔 창의 이름도', lambda: 'CONS' in page.evaluate(TABS) and 'CONS — 값' in page.evaluate(TABS) and 'CP' not in page.evaluate(TABS), lambda: [page.evaluate(TABS), page.evaluate(NOTICE)], ms=30000)
        check('— 고른 것도 새 이름', page.evaluate(PICKED) == ['CONS'], page.evaluate(PICKED))
        check('— 할 일을 마친 폼은 닫힌다', page.evaluate(FORM) == '', page.evaluate(FORM)[:200])
        names = f"() => (window.__st().outlines.get('{A}')?.sections || []).flatMap((s) => (s.items || []).map((x) => x.name))"
        expect(page, '— 풀이 결과의 이름도 함께', lambda: 'CONS_0' in page.evaluate(names) and 'CP_0' not in page.evaluate(names), lambda: page.evaluate(names), ms=15000)
        check('— 식 안의 이름도', 'dlog(CONS)' in eq(proj, A, 'show', 'eq_c'), eq(proj, A, 'show', 'eq_c')[:200])
        page.locator('.st-tab', has_text='CONS — 값').click()
        until(page, f"() => {G}?.cols?.[0]?.name === 'CONS'", 15000)
        check('— 격자에 적던 칸은 그대로', page.evaluate(f"() => [...{G}.draft.values()].map((c) => `${{c.name}} ${{c.period}} ${{c.text}}`)") == ['CONS 2024Q4 1234'],
              page.evaluate(f"() => [...{G}.draft.values()].map((c) => `${{c.name}} ${{c.period}} ${{c.text}}`)"))
        page.wait_for_timeout(900)
        kept = page.evaluate("() => { const st = window.__st(); return st.wins.map((w) => w.names.join(' ')); }")
        page.locator('.st-tab', has_text='eq_c').first.click()
        ready(page, 'eq_c')
        page.locator('.st-top [data-act=undo]').click()
        expect(page, '이름 바꾸기를 되돌리면 창도 앞의 이름으로', lambda: 'CP — 값' in page.evaluate(TABS) and 'CONS' not in page.evaluate(TABS) and row(page, 'CP').count() == 1, lambda: page.evaluate(TABS), ms=30000)
        page.locator('.st-top [data-act=redo]').click()
        expect(page, '— 다시 하면 다시 새 이름', lambda: page.evaluate("() => window.__st().wins.map((w) => w.names.join(' '))") == kept, lambda: [kept, page.evaluate(TABS)], ms=30000)
        page.locator('.st-tab', has_text='CONS — 값').click()
        until(page, f"() => {G}?.cols?.[0]?.name === 'CONS'", 15000)
        check('— 적던 칸은 내내 그대로', page.evaluate(f"() => [...{G}.draft.values()].map((c) => `${{c.name}} ${{c.period}} ${{c.text}}`)") == ['CONS 2024Q4 1234'])
        page.keyboard.press('Control+s')
        expect(page, '— 저장하면 새 이름의 시리즈에', lambda: '1234' in eq(proj, A, 'series', 'CONS', '--start', '2024Q4', '--end', '2024Q4').replace(',', ''), lambda: page.evaluate(NOTICE), ms=20000)
        row(page, 'CONS').click()
        verbs = [x for x in page.evaluate(TABS)]
        open_obj(page, 'CONS')
        verb(page, '이름 바꾸기')
        until(page, lambda: page.locator(f'{VIEW} .eq-form [name="a:new"]').is_visible(), 20000)
        check('다시 열면 새 이름이 채워져 있다', page.locator(f'{VIEW} [name="a:old"]').input_value() == 'CONS', page.locator(f'{VIEW} [name="a:old"]').input_value())
        page.fill(f'{VIEW} [name="a:new"]', 'Y')
        submit(page)
        expect(page, '있는 이름이면 하지 않고 까닭', lambda: 'Y' in (page.evaluate(NOTICE) + page.evaluate(FORM)) and '이미' in (page.evaluate(NOTICE) + page.evaluate(FORM)), lambda: [page.evaluate(NOTICE), page.evaluate(FORM)[:300]], ms=15000)
        check('— 창은 그대로', page.evaluate(TABS) == verbs, [verbs, page.evaluate(TABS)])

        print('[4. 다른 작업 파일과 견주기]')
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page, '소비')
        digest = (proj / A).read_bytes()
        verb(page, '다른 파일과 견주기')
        other = page.locator(f'{VIEW} .eq-form select[name="a:other"]')
        until(page, lambda: other.is_visible(), 20000)
        check('이 프로젝트의 다른 작업 파일에서 고른다 — 자기는 없다', other.locator('option').all_inner_texts()[1:] == ['지난 분기.equion'], other.locator('option').all_inner_texts())
        other.select_option('지난 분기.equion')
        submit(page)
        expect(page, '무엇이 다른지 — 시리즈와 식', lambda: 'CONS' in page.evaluate(OUT) and 'eq_c' in page.evaluate(OUT), lambda: page.evaluate(OUT)[:400], ms=30000)
        check('— 파일은 둘 다 그대로', (proj / A).read_bytes() == digest and '고친 차례 1' in eq(proj, B, 'show'))
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
