"""새 작업 파일과 기능 폼 — 카드 · 이름 · 둘 곳 · 자료 미리보기 · 읽지 못하는 표 · 묶음 메뉴의 폼 · 빈 칸 · 그사이 바뀐 파일 (S2). 폼의 칸과 글은 equion 이 보낸다."""
import json
import traceback

from kit import ACTIVE, CMD, FILES, FORM, INFO, NOTICE, OUT, ROWS, TABS, WIN, claude, eq, load, make, open_file, open_obj, ready, row, submit
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, report, serve, stop, until

base, proj, config = make('lec-stform-', '첫 분석', {'ref_windows': 'on'})
(proj / '자료').mkdir()
(proj / '분석').mkdir()
(proj / '할 일.md').write_text('# 할 일\n\n글\n', encoding='utf-8')
rows = ['date,GDP,CONS'] + [f'{2010 + i // 4}Q{i % 4 + 1},{100 + i * 1.5:.1f},{60 + i:.1f}' for i in range(40)]
(proj / '자료' / '분기 자료.csv').write_text('\n'.join(rows) + '\n', encoding='utf-8')
(proj / '자료' / '통계표.csv').write_text('국민계정 주요 지표\n단위: 십억원\n,GDP,CONS\n2010Q1,100,60\n2010Q2,101,61\n', encoding='utf-8')
VIEW = '.st-win:not([hidden])'
SUBMIT = f'{VIEW} .eq-form [type=submit]'
BEFORE = f"() => {{ const n = {WIN}?.querySelector('.eq-before'); return n && !n.hidden ? n.innerText : ''; }}"
AFTER = f"() => {{ const n = {WIN}?.querySelector('.eq-after'); return n && !n.hidden ? n.innerText : ''; }}"
FIELDS = f"() => [...({WIN}?.querySelectorAll('.eq-form [data-field]') || [])].map((f) => f.dataset.field)"
VALUE = f"(n) => {WIN}?.querySelector(`.eq-form [name=\"${{n}}\"]`)?.value ?? null"
PREVIEW = f"() => {WIN}?.querySelector('.eq-form .eq-preview')?.innerText || ''"


def pick(page, field, value):
    page.locator(f'{VIEW} .eq-form [data-pick="{field}"][data-value="{value}"]').click()


def value(page, name):
    return page.evaluate(VALUE, name)


def start(page):
    page.locator(f'{VIEW}, .st-files .row').first.focus() if page.locator(VIEW).count() else None
    page.click('.st-top [data-act=new]')
    expect(page, '— 새 작업 파일 창', f"() => !!{WIN}?.querySelector('.eq-form [data-field=source]')", ms=60000)


errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        page = load(ctx, url, errors)

        print('[1. 파일이 없는 프로젝트 — 처음부터 새 작업 파일 창]')
        expect(page, "'처음이라면' — 예제로 바로 시작", lambda: '예제로 바로 시작' in page.evaluate(BEFORE), lambda: page.evaluate(BEFORE), ms=60000)
        check('왼쪽에 아직 없다고 — 만드는 법과', '새 작업 파일' in page.inner_text('.st-files-info') and page.evaluate(TABS) == ['새 작업 파일'], page.inner_text('.st-files-info'))
        check('첫 걸음 하나 — 무엇으로 시작할까요 (카드 셋)', page.evaluate(FIELDS) == ['source'] and page.locator(f'{VIEW} .eq-cards .eq-pick').count() == 3, page.evaluate(FIELDS))
        check('— 고르기 전엔 만들 수 없고 까닭', page.locator(SUBMIT).is_disabled() and '고르세요' in page.evaluate(INFO), page.evaluate(INFO))
        check('아래 목록 — 아직 파일이 없다고', '없습니다' in page.evaluate(AFTER), page.evaluate(AFTER))
        page.locator(f'{VIEW} .eq-before button', has_text='예제로 바로 시작').click()
        expect(page, '나라.equion 이 생기고 그 창이 열린다', lambda: (proj / '나라.equion').is_file() and page.evaluate(TABS) == ['나라'] and page.locator(FILES).count() == 1, lambda: page.evaluate(TABS), ms=60000)
        expect(page, '— 맨 위에 파일 · 분기 · 기간 · 표본 · 고친 차례', lambda: page.inner_text('.st-state').startswith('나라.equion · 분기') and '고친 차례' in page.inner_text('.st-state'), lambda: page.inner_text('.st-state'), ms=30000)
        expect(page, '— 알림: 따라하기 1 열기', lambda: '따라하기 1' in page.evaluate(NOTICE), lambda: page.evaluate(NOTICE), ms=20000)
        with ctx.expect_page(timeout=20000) as info:
            page.locator(f'{VIEW} .eq-notice button', has_text='따라하기 1 열기').click()
        win = info.value
        win.on('pageerror', lambda e: errors.append('설명서 창: ' + str(e)[:300]))
        win.wait_for_selector('#lec-help-toc a', timeout=60000)
        expect(win, '— 설명서 창이 따라하기 1 로', lambda: win.inner_text('#lec-help-view h1').startswith('따라하기 1.'), lambda: win.inner_text('#lec-help-view h1'), ms=30000)
        win.close()

        print('[2. 예제로 연습 — 이름은 저절로 · 같은 이름]')
        page.locator(VIEW).focus()
        page.keyboard.press('Control+n')
        expect(page, 'Ctrl+N — 새 작업 파일 창', f"() => !!{WIN}?.querySelector('.eq-form [data-field=source]')", ms=60000)
        check('목록에 나라.equion (누르면 연다)', '나라.equion' in page.evaluate(AFTER), page.evaluate(AFTER))
        pick(page, 'source', 'example')
        expect(page, '예제 카드 · 이름 · 둘 곳 · 제목', lambda: page.evaluate(FIELDS) == ['source', 'example', 'name', 'folder', 'title'], lambda: page.evaluate(FIELDS), ms=20000)
        expect(page, '— 미리보기 (기간 · 시리즈)', lambda: '시리즈 15개' in page.evaluate(PREVIEW), lambda: page.evaluate(PREVIEW))
        check("— 이름은 '나라-2' (나라.equion 이 있어서) · 단추 '나라-2.equion 만들기'", value(page, 'name') == '나라-2' and page.inner_text(SUBMIT) == '나라-2.equion 만들기', [value(page, 'name'), page.inner_text(SUBMIT)])
        name = page.locator(f'{VIEW} .eq-form [name=name]')
        name.fill('나라')
        expect(page, "'나라'로 고치면 — 그 칸에 '이미 있습니다' · 단추가 꺼진다", lambda: '이미 있습니다' in page.inner_text(f'{VIEW} [data-field=name]') and page.locator(SUBMIT).is_disabled(),
               lambda: page.inner_text(f'{VIEW} [data-field=name]'), ms=20000)
        check('— 적던 칸에 커서가 그대로', page.evaluate("() => document.activeElement?.name") == 'name')
        name.fill('../밖')
        expect(page, '프로젝트 밖은 만들지 못한다', lambda: page.locator(SUBMIT).is_disabled(), lambda: page.inner_text(f'{VIEW} [data-field=name]'), ms=20000)
        name.fill('월 연습')
        expect(page, '— 다른 이름이면 다시 만들 수 있다', lambda: not page.locator(SUBMIT).is_disabled(), ms=20000)
        claude(proj, 'new', '--example', 'macro_a')
        expect(page, '그사이 터미널이 만든 연.equion 이 목록에 — 적던 폼은 그대로', lambda: '연.equion' in page.evaluate(AFTER) and value(page, 'name') == '월 연습', lambda: [page.evaluate(AFTER), value(page, 'name')], ms=30000)

        print('[3. 내 자료 파일로]')
        pick(page, 'source', 'data')
        expect(page, '프로젝트의 엑셀·CSV 만 목록에', lambda: sorted(page.locator(f'{VIEW} .eq-files .eq-pick').all_inner_texts()) == ['자료/분기 자료.csv', '자료/통계표.csv'],
               lambda: page.locator(f'{VIEW} .eq-files .eq-pick').all_inner_texts(), ms=20000)
        pick(page, 'data', '자료/통계표.csv')
        expect(page, '통계 사이트의 표 — 미리보기에 까닭 · Claude 에게 맡기기', lambda: page.locator(f'{VIEW} .eq-preview.bad button', has_text='맡기기').count() == 1 and page.locator(SUBMIT).is_disabled(), lambda: page.evaluate(PREVIEW), ms=30000)
        page.locator(f'{VIEW} .eq-preview button', has_text='맡기기').click()
        pasted = page.evaluate('() => window.__pasted')
        check('— 누르면 그 파일의 요청 글이 터미널에 (Enter 없이)', pasted and '@자료/통계표.csv' in pasted[-1] and not pasted[-1].endswith('\n'), pasted)
        pick(page, 'data', '자료/분기 자료.csv')
        expect(page, '읽히는 표 — 분기 2010Q1~2019Q4 · 시리즈 2개, 이름은 그 파일 이름', lambda: '분기 2010Q1~2019Q4' in page.evaluate(PREVIEW) and '시리즈 2개' in page.evaluate(PREVIEW) and value(page, 'name') == '분기 자료',
               lambda: [page.evaluate(PREVIEW), value(page, 'name')], ms=30000)
        folder = page.locator(f'{VIEW} .eq-form select[name=folder]')
        check('— 둘 곳은 프로젝트의 폴더에서 고른다', folder.locator('option').all_inner_texts()[1:] == ['분석', '자료'], folder.locator('option').all_inner_texts())
        folder.select_option('분석')
        expect(page, "— 단추 '분기 자료.equion 만들기'", lambda: page.inner_text(SUBMIT) == '분기 자료.equion 만들기' and not page.locator(SUBMIT).is_disabled(), ms=20000)
        page.locator(SUBMIT).click()
        expect(page, '분석/분기 자료.equion 이 생기고 열린다 — 새 작업 파일 창은 비킨다', lambda: (proj / '분석' / '분기 자료.equion').is_file() and page.evaluate(ACTIVE) == '분기 자료' and '새 작업 파일' not in page.evaluate(TABS), lambda: page.evaluate(TABS), ms=60000)

        print('[4. 빈 파일로 — 주기]')
        start(page)
        pick(page, 'source', 'empty')
        expect(page, '분기가 처음 값', lambda: value(page, 'start') == '2000Q1' and value(page, 'end') == '2030Q4', lambda: [value(page, 'start'), value(page, 'end')], ms=20000)
        pick(page, 'freq', 'M')
        expect(page, "'월'을 누르면 2000M1~2030M12 · 미리보기 372개월", lambda: value(page, 'start') == '2000M1' and value(page, 'end') == '2030M12' and '372개월' in page.evaluate(PREVIEW), lambda: page.evaluate(PREVIEW), ms=20000)

        print('[5. 할 일 메뉴 — 폼으로 추정]')
        open_file(page, '나라.equion')
        groups = page.locator('.st-groups .eq-group').all_inner_texts()
        check('맨 위의 묶음 메뉴 (equion 이 준 그대로)', groups[:4] == ['보기', '자료', '추정', '모형'], groups)
        page.click('.eq-group[data-group="추정"]')
        menu_click(page, '식 추정')
        expect(page, '추정 폼 — 칸은 equion 이 (이름 · 식 · 방법 …)', lambda: page.evaluate(FIELDS)[:2] == ['a:name', 'a:spec'], lambda: page.evaluate(FIELDS), ms=30000)
        check('— 파일을 고치는 실행이라고', '파일을 고칩니다' in page.inner_text(SUBMIT), page.inner_text(SUBMIT))
        submit(page)
        expect(page, '빈 칸을 알린다', lambda: '꼭 적을 칸' in page.evaluate(INFO), lambda: page.evaluate(INFO))
        page.fill(f'{VIEW} [name="a:name"]', 'eq_cp')
        page.fill(f'{VIEW} [name="a:spec"]', 'dlog(CP) c dlog(Y) dlog(CP(-1))')
        submit(page)
        expect(page, '추정하면 그 식의 창이 열린다', lambda: page.evaluate(ACTIVE) == 'eq_cp' and 'dlog(Y)' in page.evaluate(OUT), lambda: [page.evaluate(ACTIVE), page.evaluate(NOTICE)], ms=90000)
        check('— 파일에 식이 들어가고, 폼은 닫혔다', 'eq_cp' in json.dumps(json.loads((proj / '나라.equion').read_text(encoding='utf-8')).get('objects', {}), ensure_ascii=False).lower() and page.evaluate(FORM) == '')
        ready(page)
        page.locator('.st-tab', has_text='나라').first.click()
        page.click('.eq-group[data-group="자료"]')
        menu_click(page, '시리즈 만들기')
        expect(page, '시리즈 만들기 폼', f"() => !!{WIN}?.querySelector('.eq-form [name=\"a:expr\"]')", ms=20000)
        page.fill(f'{VIEW} [name="a:expr"]', 'SR = CP / Y')
        page.evaluate("() => { window.__st().outlines.get('나라.equion').revision -= 1; }")   # 폼을 채운 뒤 터미널이 고친 것처럼
        old = (proj / '나라.equion').read_bytes()
        submit(page)
        expect(page, '그사이 바뀐 파일이면 하지 않고 알린다 — 다시 읽기', lambda: page.locator(f'{VIEW} .eq-notice [data-act=reload]').count() == 1, lambda: page.evaluate(NOTICE), ms=20000)
        check('— 파일은 그대로, 적던 폼도 그대로', (proj / '나라.equion').read_bytes() == old and value(page, 'a:expr') == 'SR = CP / Y')
        page.locator(f'{VIEW} .eq-notice [data-act=reload]').click()
        until(page, lambda: page.evaluate(NOTICE) == '' or '다시 읽었' in page.evaluate(NOTICE), 10000)
        page.wait_for_timeout(500)
        submit(page)
        expect(page, '— 다시 읽고 실행하면 된다', lambda: row(page, 'SR', '나라.equion').count() == 1, lambda: page.evaluate(NOTICE) + page.evaluate(INFO), ms=30000)
        page.locator(f'{VIEW} [name="a:expr"]').press('Escape')
        check('폼에서 Esc — 닫고 창으로', page.evaluate(FORM) == '' and page.evaluate("() => document.activeElement.classList.contains('st-win')"))
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
