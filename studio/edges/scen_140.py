"""0.140 사람 시나리오 — 새 분기 자료를 받아 넣는 연구원의 하루 (S6). 값 격자에 손으로 적고, 터미널의 Claude 와 같은 파일을 함께 쓴다.

1. 아침 — 발표 자료(엑셀)에서 새 분기의 값을 복사해 파일 끝 다음 기간에 붙여 넣는다. 파일의 기간이 늘어난다.
2. 수정치 — 지난 두 분기를 고치다 오타를 내고, 되돌리고, 저장한다. 낡은 식이 뜨고 그 자리에서 다시 추정한다.
3. 보고서 — 아침에 보내 둔 계수 표가 낡음으로 바뀐다. 다시 보낸다.
4. 더미 변수 — 새 열을 만들어 0 과 1 을 적고, 명령 줄에서 그 더미를 넣어 추정한다. 모형을 풀어 그 결과도 보고서로 보낸다.
5. 함께 일하기 — 적는 사이 Claude 가 다른 값을 고치고 이어서 같은 칸을 고친다. 다른 프로젝트에 다녀오고 보고서 공간에 다녀와도 적던 것은 남는다.
6. 나란히 — 보고서를 왼쪽에 두고 좁은 폭에서 고친다. 영어 화면에서도.
7. 큰 파일 — 월 자료 150 시리즈 × 600 달을 통째로 열어 훑고 고친다.
8. 하루를 닫는다 — 저장하지 않은 칸이 있으면 창을 닫을 때 묻는다(서버가 아는 목록).

실제 equion(0.13)을 띄운다 — 없으면 건너뛴다. Claude 가 하는 일은 equion 명령으로 흉내 낸다."""
import json
import random
import shutil
import time
import traceback

from kit import ACTIVE, FILES, LOG, MENU, NOTICE, SPACE, TABS, claude, eq, example, load, make, open_obj, ready, row, submit, typed, until, verb
from playwright.sync_api import sync_playwright

from harness import check, fails, menu_click, report, serve, stop

base, proj, config = make('lec-scen140-', '소비 연구')
A = example(proj, extra=(['est', 'eq_c', 'dlog(CP) c dlog(Y)'],))
(proj / '소비 보고서.md').write_text('# 소비가 소득을 따라가는가\n\n소비는 소득과 함께 움직인다.\n\n## 추정\n\n소득이 늘 때 소비가 얼마나 느는지 본다.\n\n## 맺음\n\n끝.\n', encoding='utf-8')
other = base / '다른 일'
other.mkdir()
(other / '할 일.md').write_text('# 할 일\n\n글\n', encoding='utf-8')
random.seed(7)
months = [f'{y}-{m:02d}' for y in range(1975, 2025) for m in range(1, 13)]
(proj / '큰 자료.csv').write_text('date,' + ','.join(f'S{i:03d}' for i in range(150)) + '\n'
                               + '\n'.join(f'{d},' + ','.join(f'{random.uniform(50, 150):.3f}' for _ in range(150)) for d in months) + '\n', encoding='utf-8')
eq(proj, 'new', '큰.equion', '--data', '큰 자료.csv')
errors = []
server = None

W = "document.querySelector('.st-win:not([hidden])')"
G = "window.__st().active?.grid"
GRID = '.st-win:not([hidden]) .st-grid'
DRAFT = f"() => [...{G}.draft.values()].map((c) => `${{c.name}} ${{c.period}} ${{c.text}}`)"
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
VALUES = "([path, names]) => import('/ext/js/engine.js').then((e) => e.call(window.__S.tab, 'values', { path, names })).then((r) => Object.fromEntries(r.columns.map((c) => [c.name, Object.fromEntries(r.periods.map((p, i) => [p, c.values[i]]))])))"
SAVE = '.st-win:not([hidden]) [data-act=grid-save]'


def drawn(page, name: str = '', ms: int = 20000) -> bool:
    return until(page, lambda: page.evaluate(f"() => {{ const w = window.__st().active; return !!w?.grid && w.drawn && !w.drawing && !w.dirty && !w.running && !!{W}?.querySelector('.st-gr'); }}")
                 and (not name or page.evaluate(ACTIVE) == name), ms)


def grid_of(page, *names: str) -> bool:
    row(page, names[0], A).click()
    for n in names[1:]:
        row(page, n, A).click(modifiers=['Control'])
    row(page, names[-1], A).click(button='right')
    until(page, MENU, 10000)
    menu_click(page, '값 고치기')
    return drawn(page, ' · '.join(names) + ' — 값')


def goto(page, period: str) -> None:
    page.keyboard.press('Control+g')
    page.keyboard.type(period)
    page.keyboard.press('Enter')
    page.keyboard.press('Home')


def values(page, *names: str) -> dict:
    return page.evaluate(VALUES, [A, list(names)])


def saved(page) -> bool:
    return until(page, lambda: page.evaluate(NOTICE).startswith(('저장했습니다', 'Saved')) and not page.evaluate(DRAFT), 20000) and drawn(page)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1600, 'height': 950})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = load(ctx, url, errors, analysis=False)
        page.set_default_timeout(8000)
        asked = []
        page.on('dialog', lambda d: (asked.append(d.message), d.dismiss()))

        print('[1. 아침 — 새 분기를 붙여 넣는다]')
        page.locator('#lec-tree .row', has_text='소비 보고서').first.click()
        page.locator('#lec-view p', has_text='소득이 늘 때').click()
        page.keyboard.press('F9')
        until(page, "() => import('/ext/js/engine.js').then((e) => e.engineInfo().ready)", 20000)
        page.locator(FILES, has_text='소비').dblclick()
        ready(page, '소비')
        open_obj(page, 'eq_c', path=A)
        page.locator('.st-win:not([hidden]) .st-win-head [data-act=send]').click()
        until(page, MENU, 5000)
        page.locator('#lec-menu button', has_text='표 1.').first.hover()
        page.locator('#lec-submenu button', has_text='현재 줄 아래에').first.click()
        check('아침에 계수 표를 보고서로 보내 두었다', until(page, lambda: page.evaluate(MARKS) == ['ok'], 15000), page.evaluate(MARKS))
        page.keyboard.press('F9')
        until(page, lambda: page.evaluate(SPACE)[0], 5000)
        check('소비 · 소득 · 투자의 격자', grid_of(page, 'CP', 'Y', 'I'), page.evaluate(TABS))
        page.evaluate("() => navigator.clipboard.writeText('870.1\\t1,262.0\\t310.5\\r\\n874.9\\t1,270.4\\t312.0\\r\\n')")   # 엑셀의 두 줄 세 칸 (쉼표 든 수)
        goto(page, '2025Q1')
        page.keyboard.press('Control+v')
        check('끝 다음 두 분기에 여섯 칸', len(page.evaluate(DRAFT)) == 6 and 'Y 2025Q2 1,270.4' in page.evaluate(DRAFT), page.evaluate(DRAFT))
        page.keyboard.press('Control+s')
        v = {}
        check('저장하면 기간이 늘어난다', saved(page) and (v := values(page, 'CP', 'Y', 'P')) and v['Y'].get('2025Q2') == 1270.4 and v['P']['2025Q1'] is None, [page.evaluate(NOTICE), v.get('Y', {}).get('2025Q2')])
        check('— 맨 위 줄의 기간도', '2025Q2' in page.evaluate("() => document.querySelector('.st-state').textContent"), page.evaluate("() => document.querySelector('.st-state').textContent"))

        print('[2. 수정치 — 오타와 되돌리기]')
        goto(page, '2024Q3')
        page.keyboard.type('85.99')
        page.keyboard.press('Enter')
        page.keyboard.type('868.2')
        page.keyboard.press('Enter')
        page.keyboard.press('Control+z')
        page.keyboard.press('Control+z')
        check('두 번 되돌리면 처음', page.evaluate(DRAFT) == [], page.evaluate(DRAFT))
        goto(page, '2024Q3')
        page.keyboard.type('859.9')
        page.keyboard.press('Enter')
        page.keyboard.type('868.2')
        page.locator(SAVE).click()   # 치던 채로 단추를 누른다
        check('치던 칸까지 저장된다', saved(page) and values(page, 'CP')['CP']['2024Q4'] == 868.2 and values(page, 'CP')['CP']['2024Q3'] == 859.9, page.evaluate(NOTICE))
        check('— 초점이 칸으로 돌아온다', until(page, "() => document.activeElement.classList.contains('st-grid')", 3000))
        stale = page.locator('.st-win:not([hidden]) .eq-notice button', has_text='eq_c')
        check('— 낡은 식을 알린다', stale.count() == 1, page.evaluate(NOTICE))
        stale.click()
        ready(page, 'eq_c')
        check('그 식의 창에 낡음 표시', page.locator('.st-tab.active.stale').count() == 1)
        until(page, lambda: page.locator('.st-win:not([hidden]) .eq-verbs button', has_text='다시').count() > 0, 5000)
        page.locator('.st-win:not([hidden]) .eq-verbs button', has_text='다시').first.click()
        page.wait_for_timeout(600)
        if page.locator('.st-win:not([hidden]) .eq-form [type=submit]').is_visible():
            submit(page)
        check('다시 추정하면 낡음이 걷힌다', until(page, lambda: page.locator('.st-tab.stale').count() == 0, 15000), page.evaluate(NOTICE))

        print('[3. 보고서]')
        page.keyboard.press('F9')
        check('보낸 표가 낡음으로', until(page, lambda: page.evaluate(MARKS) == ['changed'], 20000), page.evaluate(MARKS))
        page.locator('#lec-view .st-src').click()
        menu_click(page, '다시 보내기 — 지금 값으로')
        check('— 다시 보낸다', until(page, lambda: page.evaluate(MARKS) == ['ok'], 15000), page.evaluate(MARKS))
        page.keyboard.press('F9')
        until(page, lambda: page.evaluate(SPACE)[0], 5000)

        print('[4. 더미 변수]')
        page.locator('.st-tab', has_text='— 값').click()
        drawn(page)
        page.locator('.st-win:not([hidden]) [data-act=grid-add]').click()
        until(page, "() => /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)", 5000)
        page.keyboard.type('D_COVID')
        page.keyboard.press('Enter')
        until(page, f"() => {W}.querySelectorAll('.st-gh .st-gc').length === 4", 8000)
        page.keyboard.press('Control+ArrowUp')
        page.keyboard.press('Control+Shift+ArrowDown')
        page.evaluate("() => navigator.clipboard.writeText('0')")
        page.keyboard.press('Control+v')
        n = len(page.evaluate(DRAFT))
        check('열 전체를 0 으로 (파일의 기간과 보이는 빈 기간까지)', n >= 182, n)
        page.keyboard.press('Control+z')
        page.keyboard.press('Control+ArrowUp')
        for _ in range(181):   # 파일의 기간까지만
            page.keyboard.press('Shift+ArrowDown')
        page.keyboard.press('Control+v')
        check('— 파일의 기간까지만', len(page.evaluate(DRAFT)) == 182, len(page.evaluate(DRAFT)))
        page.keyboard.press('Control+g')
        page.keyboard.type('2020Q2')
        page.keyboard.press('Enter')
        page.keyboard.type('1')
        page.keyboard.press('Control+s')
        check('저장하면 새 시리즈가 생긴다', saved(page) and values(page, 'D_COVID')['D_COVID']['2020Q2'] == 1 and row(page, 'D_COVID').count() == 1, page.evaluate(NOTICE))
        typed(page, 'ls eq_d dlog(CP) c dlog(Y) D_COVID')
        page.keyboard.press('Enter')
        check('명령 줄에서 더미를 넣어 추정', ready(page, 'eq_d') and 'D_COVID' in page.evaluate(f"() => {W}.querySelector('.eq-out').innerText"), page.evaluate(ACTIVE))
        typed(page, 'model nara --add eq_c')
        page.keyboard.press('Enter')
        until(page, lambda: row(page, 'nara').count() == 1, 15000)
        typed(page, 'solve nara --start 2022Q1 --end 2024Q4')
        page.keyboard.press('Enter')
        until(page, lambda: 'CP_0' in page.evaluate(f"() => {W}?.querySelector('.eq-out')?.innerText || ''"), 20000)
        page.keyboard.press('F9')
        page.locator('#lec-view p', has_text='끝.').first.click()
        page.keyboard.press('F9')
        page.locator('.st-win:not([hidden]) .st-win-head [data-act=send]').click()
        until(page, MENU, 5000)
        menu_click(page, '현재 줄 아래에')
        check('모형을 푼 결과도 보고서와 이어진다', until(page, lambda: 'view="solution nara"' in (proj / '소비 보고서.md').read_text(encoding='utf-8'), 15000)
              and until(page, lambda: len(page.evaluate(MARKS)) > 1 and set(page.evaluate(MARKS)) == {'ok'}, 15000), page.evaluate(MARKS))
        page.keyboard.press('F9')
        until(page, lambda: page.evaluate(SPACE)[0], 5000)

        print('[5. Claude 와 함께]')
        page.locator('.st-tab', has_text='— 값').click()
        drawn(page)
        goto(page, '2023Q1')
        page.keyboard.type('825')
        page.keyboard.press('Enter')
        claude(proj, A, 'edit', 'I=333.3@2023Q1')
        check('Claude 가 투자를 고쳐도 적던 소비는 남는다', until(page, lambda: '그사이 파일이 바뀌어' in page.evaluate(NOTICE), 15000) and page.evaluate(DRAFT) == ['CP 2023Q1 825'], page.evaluate(DRAFT))
        page.evaluate("(path) => import('/static/js/tabs.js').then((m) => m.openFolder(path))", str(other))
        until(page, lambda: page.evaluate("() => window.__S.tab.name") == '다른 일', 10000)
        page.locator('.lec-tab', has_text='소비 연구').click()
        until(page, lambda: page.evaluate("() => window.__S.tab.name") == '소비 연구', 10000)
        check('다른 프로젝트에 다녀와도', drawn(page) and page.evaluate(DRAFT) == ['CP 2023Q1 825'], page.evaluate(TABS))
        page.keyboard.press('F9')
        page.keyboard.press('F9')
        check('보고서 공간에 다녀와도 — 초점은 칸에', drawn(page) and page.evaluate(DRAFT) == ['CP 2023Q1 825'] and until(page, "() => document.activeElement.classList.contains('st-grid')", 4000), page.evaluate("() => document.activeElement.className"))
        claude(proj, A, 'edit', 'CP=826@2023Q1')
        page.keyboard.press('Control+s')   # 알림이 오기 전에 바로 누른다 — 어느 쪽이 먼저든 묻지 않고 덮지 않는다
        check('Claude 가 같은 칸을 고친 뒤 저장을 누르면 — 덮지 않고 알린다', until(page, lambda: 'CP 2023Q1' in page.evaluate(NOTICE), 15000) and values(page, 'CP')['CP']['2023Q1'] == 826, page.evaluate(NOTICE))
        page.locator('.st-win:not([hidden]) [data-act=grid-drop]').click()
        check('— 버리면 Claude 의 값', page.evaluate(DRAFT) == [] and until(page, lambda: page.evaluate(f"() => {{ const g = {G}; return g.cols[0].values[g.periods.indexOf('2023Q1')]; }}") == 826, 5000))
        who = page.evaluate("() => [...document.querySelectorAll('.st-log-row')].slice(-3).map((r) => r.querySelector('.st-log-who').textContent)")
        check('— 기록에 누가 했는지', 'Claude' in who, who)

        print('[6. 나란히 · 영어]')
        page.keyboard.press('Shift+F9')
        until(page, lambda: page.evaluate(SPACE) == [False, True], 5000)
        page.locator(GRID).click(position={'x': 120, 'y': 80})
        page.keyboard.type('900')
        page.keyboard.press('Enter')
        head = page.evaluate(f"() => {{ const h = {W}.querySelector('.st-win-head').getBoundingClientRect(); const b = {W}.querySelector('[data-act=grid-save]').getBoundingClientRect(); return b.right <= h.right + 1 && b.width > 40; }}")
        check('좁은 폭에서도 저장 단추가 보인다', head)
        check('— 문서는 왼쪽에 그대로', page.locator('#lec-view h1').is_visible())
        page.locator('.st-win:not([hidden]) [data-act=grid-drop]').click()
        page.keyboard.press('Shift+F9')

        print('[7. 큰 파일]')
        page.evaluate("() => import('/ext/js/windows.js').then((m) => m.openGrid(window.__S.tab, '큰.equion'))")
        t0 = time.time()
        check('150 시리즈 × 600 달을 통째로', drawn(page, '큰 — 값', 30000) and page.evaluate(f"() => [{G}.cols.length, {G}.total]") == [150, 600], page.evaluate(ACTIVE))
        took = time.time() - t0
        check('— 다섯 배쯤 넉넉히 잡아 10초 안에', took < 10, f'{took:.1f}초')
        check('— 보이는 칸만 그린다', page.locator(f'{GRID} .st-gr .st-gc').count() < 1500, page.locator(f'{GRID} .st-gr .st-gc').count())
        page.keyboard.press('Control+End')
        check('끝 열까지 — 그 칸이 보인다', page.locator(f'{GRID} .st-gc.on').is_visible() and page.evaluate(f"() => {G}.cols[{G}.sel.c].name") == 'S149')
        ms = page.evaluate(f"""() => new Promise((done) => {{ const el = document.querySelector('{GRID}'); let i = 0; const t = performance.now();
          const go = () => {{ el.scrollTop = (i * 700) % 13000; el.scrollLeft = (i * 311) % 9000; i += 1; if (i < 40) requestAnimationFrame(go); else done((performance.now() - t) / 40); }}; go(); }})""")
        check('훑어도 한 장에 60ms 안', ms < 60, f'{ms:.0f}ms')
        page.keyboard.press('Control+g')
        page.keyboard.type('1999-7')
        page.keyboard.press('Enter')
        page.keyboard.type('77')
        page.keyboard.press('Control+s')
        check('한 칸 고쳐 저장', saved(page) and page.evaluate("() => window.__st().active.grid.cols[149].values[window.__st().active.grid.periods.indexOf('1999M7')]") == 77, page.evaluate(NOTICE))

        print('[8. 하루를 닫는다]')
        page.keyboard.type('1')
        page.keyboard.press('Enter')
        page.wait_for_timeout(600)
        dirty = page.evaluate("() => import('/static/js/editor.js').then((m) => m.hasUnsavedEdits())")
        check('앱을 끄기 전에 물을 목록에 든다', dirty is True)
        page.keyboard.press('Control+w')
        check('창을 닫으면 묻고, 아니라고 하면 그대로', until(page, lambda: len(asked) == 1, 4000) and len(page.evaluate(DRAFT)) == 1, asked)
        page.keyboard.press('Control+z')
        page.wait_for_timeout(700)
        page.close()
        c = json.loads((config / 'config.json').read_text(encoding='utf-8'))
        c['language'] = 'en'
        stop(server, base / 'none')
        server = None
        (config / 'config.json').write_text(json.dumps(c), encoding='utf-8')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors)
        until(page, lambda: len(page.evaluate(TABS)) > 1, 15000)
        page.locator('.st-tab', has_text='— values').first.click()
        check('영어 화면', drawn(page) and page.locator(SAVE).text_content() == 'Save' and '값' not in page.evaluate(f"() => {W}.querySelector('.st-win-head').innerText"), page.evaluate(TABS))
        page.close()
        check('화면의 오류 없음', not errors, errors)
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
    shutil.rmtree(base, ignore_errors=True)
report()
