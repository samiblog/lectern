"""사람 시나리오 (S13) — 분기가 바뀐 날. 지난 분기의 작업 파일을 복사해 새 자료로 고친 연구원의 오전 (equion 0.14).

1. 지난 분기의 보고서 — 식 둘의 표가 분석과 이어져 있다.
2. 지난 분기와 무엇이 달라졌나 — 두 작업 파일을 견주고, 그 표를 보고서에 붙인다. 이어진 채로 '분석과 같음'.
3. 자료를 고치고 변수를 하나 더했더니 낡은 결과가 셋 — 맨 위 줄에서 모두 다시 계산하고, 보고서의 두 표를 한 번에 다시 보낸다. 견준 표도 함께 낡고, 견준 결과에 표가 하나 더 생겼어도 제 표로 바뀐다.
4. 잘못 고친 자료 — 다시 계산하지 못한 까닭을 보이고 앞의 결과는 그대로다. 되돌리면 낡은 것도 없다.
5. 이름을 기관의 것으로 바꾼다 — 식과 창이 따라오고, 보고서의 식 표는 값이 그대로다. 옛 이름의 표는 찾을 수 없다고 하고, 문서는 바뀌지 않는다.
6. 영어 화면 — 맨 위 줄의 말도 영어."""
import json
import shutil
import traceback

from kit import ACTIVE, FORM, MENU, NOTICE, OUT, SPACE, TABS, WIN, claude, eq, example, load, make, open_file, open_obj, ready, row, submit, until, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop

base, proj, config = make('lec-scen141c-', '분기 전망')
LAST = example(proj, '3분기 전망.equion', (['est', 'eq_c', 'dlog(CP) c dlog(Y)'], ['est', 'eq_i', 'dlog(I) c dlog(Y)'], ['model', 'nara', '--add', 'eq_c', '--add', 'eq_i', '--identity', 'Y = CP + I + G + X - M + SD'],
                                           ['solve', 'nara', '--start', '2020Q1', '--end', '2024Q4']))
A = '4분기 전망.equion'
shutil.copyfile(proj / LAST, proj / A)
eq(proj, A, 'genr', 'G = G * 1.02')
REPORT = proj / '전망.md'
REPORT.write_text('# 4분기 전망\n\n지난 분기와 견주어 무엇이 달라졌는지 쓴다.\n\n## 소비\n\n소비 식의 추정 결과다.\n\n## 투자\n\n투자 식의 추정 결과다.\n\n## 자료의 변화\n\n지난 분기의 자료와 견준다.\n', encoding='utf-8')
VIEW = '.st-win:not([hidden])'
STATE = "() => document.querySelector('.st-state')?.innerText || ''"
OLD = "() => { const b = document.querySelector('.st-old'); return b && !b.hidden ? b.textContent.trim() : ''; }"
STATUS = "() => { const b = document.querySelector('#lec-st-sent'); return b && !b.hidden ? b.textContent.trim() : ''; }"
SRC = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
errors = []
server = None
text = lambda: REPORT.read_text(encoding='utf-8')   # noqa: E731


def space(page, name: str) -> None:
    page.locator('#lec-spaces button', has_text=name).first.click()


LINKS = lambda: text().count('<!-- equion path=')   # noqa: E731


def send_below(page, line: str) -> None:
    """보고서의 그 글 줄을 고르고, 지금 분석 창의 결과를 그 아래로 보낸다 (보내면 보고서 공간으로 간다)"""
    n = LINKS()
    space(page, '보고서')
    page.locator('#lec-view p', has_text=line).click()
    space(page, '분석')
    page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
    until(page, MENU, 5000)
    menu_click(page, '현재 줄 아래에')
    expect(page, f'보고서에 붙는다 — {line}', lambda: LINKS() > n and not page.evaluate(SPACE)[0], lambda: text()[-500:], ms=20000)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
        page = load(ctx, url, errors, analysis=False)
        page.on('dialog', lambda d: d.accept())

        print('[1. 보고서에 식 둘]')
        page.locator('#lec-tree .row.file', has_text='전망.md').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('투자 식의')", 10000)
        page.locator('#lec-content').focus()
        page.keyboard.press('F9')
        until(page, "() => !!document.querySelector('.st-list .row.st-file')", 30000)
        open_file(page, A)
        for name, line in (('eq_c', '소비 식의'), ('eq_i', '투자 식의')):
            open_obj(page, name)
            ready(page, name)
            send_below(page, line)
            space(page, '분석')

        print('[2. 지난 분기와 견주기]')
        page.locator('.st-tab', has_text='4분기 전망').first.click()
        ready(page)
        verb(page, '다른 파일과 견주기')
        other = page.locator(f'{VIEW} .eq-form select[name="a:other"]')
        until(page, lambda: other.is_visible(), 20000)
        other.select_option(LAST)
        submit(page)
        expect(page, '정부지출만 다르다고', lambda: '값이 다른 시리즈' in page.evaluate(OUT) and 'G' in page.evaluate(OUT), lambda: page.evaluate(OUT)[:300], ms=30000)
        send_below(page, '지난 분기의 자료와')
        n = LINKS()
        check('이어진 표 — 식마다 둘, 견준 표 하나', n == 5, n)
        expect(page, '모두 분석과 같다', lambda: page.evaluate(SRC) == ['ok'] * n, lambda: [page.evaluate(SRC), text()[-700:]], ms=40000)
        space(page, '분석')

        print('[3. 자료를 고치고 모두 다시 계산]')
        claude(proj, A, 'genr', 'CP = CP + 0.02 * Y')
        claude(proj, A, 'genr', 'I = I * 1.01 + 0.01 * Y')
        claude(proj, A, 'genr', 'GAP = Y - CP')   # 지난 분기의 파일에는 없는 변수 — 견준 결과에 표가 하나 더 생긴다
        expect(page, '낡은 결과 셋 — 새 변수도 목록에', lambda: page.evaluate(OLD) == '낡은 결과 3' and row(page, 'GAP').count() == 1, lambda: page.evaluate(OLD), ms=30000)
        page.locator('.st-old').click()
        until(page, MENU, 5000)
        items = menu_items(page, sub=False)
        check('— 식 둘과 모형의 시나리오', any(x.startswith('nara · baseline') for x in items), items)
        menu_click(page, '모두 다시 계산')
        expect(page, '다시 계산했다 — 낡은 것이 없다', lambda: page.evaluate(OLD) == '' and '다시 추정한 식' in page.evaluate(OUT), lambda: [page.evaluate(OLD), page.evaluate(NOTICE), page.evaluate(OUT)[:200]], ms=60000)
        space(page, '보고서')
        expect(page, '보고서의 표가 낡았다 — 견준 표도', lambda: page.evaluate(SRC) == ['changed'] * n, lambda: [page.evaluate(SRC), page.evaluate(STATUS)], ms=40000)
        before = text()
        page.locator('#lec-st-sent').click()
        until(page, MENU, 5000)
        menu_click(page, '모두')
        expect(page, '한 번에 다시 보낸다', lambda: page.evaluate(SRC) == ['ok'] * n and text() != before, lambda: [page.evaluate(SRC), page.evaluate(STATUS)], ms=60000)
        part = text().split('## 자료의 변화')[1]
        check('— 견준 표에 새로 달라진 둘이, 새로 생긴 표와 바뀌지 않고', all(f'| {x} |' in part for x in ('CP', 'I', 'G')) and '한쪽에만' not in part, part[:600])
        space(page, '분석')

        print('[4. 잘못 고친 자료]')
        kept = eq(proj, A, 'show', 'eq_i')
        claude(proj, A, 'genr', 'I = I - 100000')
        expect(page, '투자 식과 모형이 낡았다', lambda: page.evaluate(OLD) == '낡은 결과 2', lambda: page.evaluate(OLD), ms=30000)
        page.locator('.st-old').click()
        until(page, MENU, 5000)
        menu_click(page, '모두 다시 계산')
        expect(page, '하지 못한 까닭을 보인다', lambda: '하지 못한 것' in page.evaluate(OUT) and 'dlog(I)' in page.evaluate(OUT), lambda: [page.evaluate(OUT)[:300], page.evaluate(NOTICE)], ms=40000)
        check('— 앞의 결과는 그대로 (낡음 표시만 붙는다)', kept.split('|---')[1][:300] == eq(proj, A, 'show', 'eq_i').split('|---')[1][:300])
        check('— 낡은 것의 수도 그대로', page.evaluate(OLD) == '낡은 결과 2', page.evaluate(OLD))
        page.locator('.st-top [data-act=undo]').click()
        expect(page, '되돌리면 (Claude 가 한 일이라 묻고) 낡은 것이 없다', lambda: page.evaluate(OLD) == '', lambda: [page.evaluate(OLD), page.evaluate(NOTICE)], ms=30000)

        print('[5. 이름을 바꾼다]')
        open_obj(page, 'G')
        ready(page, 'G')
        send_below(page, '지난 분기와 견주어')
        space(page, '분석')
        doc = text()
        for old, new in (('CP', 'CONS'), ('G', 'GOV')):
            open_obj(page, old)
            ready(page, old)
            verb(page, '이름 바꾸기')
            until(page, lambda: page.locator(f'{VIEW} .eq-form [name="a:new"]').is_visible(), 20000)
            page.fill(f'{VIEW} [name="a:new"]', new)
            submit(page)
            expect(page, f'{old} → {new} — 창의 이름도', lambda: new in page.evaluate(TABS) and old not in page.evaluate(TABS), lambda: [page.evaluate(TABS), page.evaluate(NOTICE), page.evaluate(FORM)[:200]], ms=30000)
        open_obj(page, 'eq_c')
        expect(page, '소비 식도 새 이름으로', lambda: page.evaluate(ACTIVE) == 'eq_c' and 'dlog(CONS)' in page.evaluate(f"() => {WIN}?.innerText || ''"), ms=20000)
        check('이름만 바꾸었으니 낡은 결과는 없다', page.evaluate(OLD) == '', page.evaluate(OLD))
        space(page, '보고서')
        expect(page, '옛 이름(G)을 가리키는 표만 찾을 수 없다고 한다', lambda: page.evaluate(SRC)[0] == 'gone' and 'gone' not in page.evaluate(SRC)[-n:-1], lambda: page.evaluate(SRC), ms=40000)
        print('   ', page.evaluate(SRC), page.evaluate(STATUS))
        check('— 문서는 바뀌지 않았다', text() == doc)
        check('화면 스크립트 오류 없음', not errors, errors[:3])

        print('[6. 영어 화면]')
        page.close()
        stop(server, base / 'none')
        server = None
        conf = config / 'config.json'
        conf.write_text(json.dumps(json.loads(conf.read_text(encoding='utf-8')) | {'language': 'en'}, ensure_ascii=False), encoding='utf-8')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors)
        claude(proj, A, 'genr', 'CONS = CONS * 1.01')
        expect(page, '낡은 결과의 수가 영어로', lambda: page.evaluate(OLD) != '' and not any('가' <= c <= '힣' for c in page.evaluate(OLD)), lambda: page.evaluate(OLD), ms=40000)
        print('   ', page.evaluate(OLD), '|', page.evaluate(STATE))
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
