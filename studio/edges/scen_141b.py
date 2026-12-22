"""사람 시나리오 (S12·S13·S14) — 자료 하나를 받은 연구원의 다음 날 (첫날은 scen_141).

1. 어제 만든 작업 파일(이름에 빈칸이 있다)과 보고서 — 표를 하나 보내 두었다.
2. 그림을 보며 숫자를 확인한다 — 창 둘을 나란히 놓는다. 옆 칸에 열고, 지금 창에서 고친다.
3. 다음 해의 정부지출을 가정한다 — 격자에서 두 칸을 골라 끌어 잇고, 설명에 가정을 적는다.
4. 자료가 고쳐졌다 — 저장하고 식을 다시 추정하면 보고서의 표가 낡는다. 다시 보내고 글 속의 옛 값도 바꾼다.
5. 내보내려다 그림이 낡은 것을 안다 — 알림에서 목록으로, 다시 보낸 뒤 알림이 사라진다.
6. 껐다 켠다 — 나란히 놓은 두 창이 그대로."""
import re
import sys
import traceback
from pathlib import Path

from kit import ACTIVE, FORM, MENU, NOTICE, OUT, WIN, claude, eq, load, make, open_file, open_obj, ready, row, submit, until, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, report, serve, stop

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'real'))
import flow  # noqa: E402

base, proj, config = make('lec-scen141b-', '정부지출 연구')
flow.material(proj)
A = f'{flow.NAME}.equion'
for args in (['new', A, '--data', f'{flow.NAME}.csv'], [A, 'est', 'cons', 'dlog(CP) c dlog(Y)'], [A, 'graph', 'g_y', 'Y', 'CP']):
    eq(proj, *args)
REPORT = proj / flow.REPORT
VIEW = '.st-win:not([hidden])'
G = 'window.__st().active?.grid'
SHOWN = "() => [...document.querySelectorAll('.st-win:not([hidden])')].filter((w) => w.offsetWidth > 0).length"
DRAFT = f"() => [...{G}.draft.values()].map((c) => `${{c.name}} ${{c.period}}`)"
STATUS = "() => { const b = document.querySelector('#lec-st-sent'); return b && !b.hidden ? b.textContent.trim() : ''; }"
errors = []
server = None
text = lambda: REPORT.read_text(encoding='utf-8')   # noqa: E731
coef = lambda: re.search(r'^\| dlog\(Y\) \| ([-\d.]+)', text(), re.M).group(1)   # noqa: E731


def cell(page, name: str, period: str):
    at = page.evaluate(f"([n, p]) => {{ const g = {G}; return [[...g.periods, ...g.ahead].indexOf(p), g.cols.findIndex((c) => c.name === n), window.__st().active.id]; }}", [name, period])
    return page.locator(f'#st-g{at[2]}-{at[0]}-{at[1]}')


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1760, 'height': 1000})
        page = load(ctx, url, errors, analysis=False)
        page.on('dialog', lambda d: d.accept())

        print('[1. 어제의 보고서에 표 하나]')
        page.locator('#lec-tree .row.file', has_text='전망 보고서').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('두 경로를 견준다')", 10000)
        page.locator('#lec-view p', has_text='소비 함수를').click()
        page.keyboard.press('F9')
        until(page, "() => !!document.querySelector('.st-list .row.st-file')", 30000)
        open_file(page, A)
        open_obj(page, 'cons')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        menu_click(page, '현재 줄 아래에')
        expect(page, '표가 분석과 이어진다 — 이름에 빈칸이 있어도', lambda: f'<!-- equion path="{A}" view="show cons"' in text(), lambda: text()[:900], ms=20000)
        page.locator('#lec-spaces button', has_text='분석').first.click()

        print('[2. 창 둘을 나란히]')
        open_obj(page, 'g_y')
        row(page, 'cons').click(button='right')
        until(page, MENU, 10000)
        menu_click(page, '지금 창 옆에 열기')
        expect(page, '그래프 옆에 추정 결과 — 창 둘이 보인다', lambda: page.evaluate(SHOWN) == 2 and page.evaluate(ACTIVE) == 'cons', lambda: [page.evaluate(SHOWN), page.evaluate(ACTIVE)], ms=20000)

        print('[3. 내년의 정부지출을 가정한다]')
        row(page, 'G').click()
        row(page, 'G').click(button='right')
        until(page, MENU, 10000)
        menu_click(page, '값 고치기')
        until(page, f"() => {{ const w = window.__st().active; return !!w?.grid && w.drawn && !w.drawing && !w.running; }}", 20000)
        cell(page, 'G', '2024Q3').click()
        cell(page, 'G', '2024Q4').click(modifiers=['Shift'])
        cell(page, 'G', '2024Q4').click(button='right')
        until(page, MENU, 5000)
        page.keyboard.press('Escape')
        cell(page, 'G', '2024Q3').click()
        cell(page, 'G', '2025Q4').click(modifiers=['Shift'])
        cell(page, 'G', '2025Q4').click(button='right')
        until(page, MENU, 5000)
        menu_click(page, '같은 증가율로')
        check('빈 네 분기가 같은 증가율로 채워진다', page.evaluate(DRAFT) == [f'G 2025Q{i}' for i in range(1, 5)], page.evaluate(DRAFT))
        cell(page, 'G', '2025Q1').click(button='right')
        until(page, MENU, 5000)
        menu_click(page, '설명 고치기')
        page.wait_for_timeout(250)
        page.keyboard.press('Control+a')
        page.keyboard.type('정부지출 — 2025년은 같은 증가율로 가정')
        page.keyboard.press('Enter')
        expect(page, '가정을 설명에 적었다 — 채운 칸은 그대로', lambda: '같은 증가율로 가정' in eq(proj, A, 'show', 'G') and len(page.evaluate(DRAFT)) == 4, lambda: page.evaluate(NOTICE), ms=20000)
        page.locator(f'{VIEW} [data-act=grid-save]').first.click()
        expect(page, '저장 — 파일의 기간이 2025년까지', lambda: page.evaluate(DRAFT) == [] and '2025Q4' in eq(proj, A, 'show', 'G'), lambda: page.evaluate(NOTICE), ms=20000)

        print('[4. 자료가 고쳐졌다]')
        old = coef()
        REPORT.write_text(text().replace('소비 함수를 추정한 결과다.', f'소비 함수를 추정한 결과다. 탄력성은 {float(old):.2f} 이다.'), encoding='utf-8')
        page.locator('.st-tab', has_text='cons').first.click()
        ready(page, 'cons')
        was = page.evaluate(f"() => {WIN}.innerText")
        check('아직은 낡지 않았다 — 정부지출만 늘렸다', '낡' not in was, [x for x in was.split('\n') if '낡' in x])
        claude(proj, A, 'genr', 'CP = CP + 0.05 * Y')
        expect(page, '식이 낡았다고 — 보던 창에', lambda: '낡' in page.evaluate(f"() => {WIN}?.innerText || ''"), ms=30000)
        verb(page, '다시 추정')
        until(page, lambda: 'dlog(Y)' in (page.locator(f'{VIEW} [name="a:spec"]').first.input_value() or ''), 20000)
        submit(page)
        expect(page, '다시 추정하면 낡음이 걷힌다', lambda: '낡' not in page.evaluate(f"() => {WIN}?.innerText || ''") and '낡' not in eq(proj, A, 'show', 'cons'), lambda: [page.evaluate(NOTICE), page.evaluate(FORM)[:200]], ms=40000)
        page.locator('#lec-spaces button', has_text='보고서').first.click()
        expect(page, '보고서의 표가 낡았다', lambda: '낡은' in page.evaluate(STATUS) and 'src-changed' in (page.locator('#lec-view .st-src').first.get_attribute('class') or ''), lambda: [page.evaluate(STATUS), page.locator('#lec-view .st-src').first.get_attribute('class')], ms=40000)
        page.locator('#lec-btn-export').click()
        until(page, MENU, 5000)
        check('내보내려 하면 몇 개가 다른지 알린다', '분석과 다른 표·차트' in page.inner_text('#lec-menu'), page.inner_text('#lec-menu')[:200])
        page.keyboard.press('Escape')
        page.locator('#lec-view .st-src').first.click()
        until(page, MENU, 5000)
        menu_click(page, '다시 보내기')
        expect(page, '다시 보내면 표가 지금 값으로', lambda: coef() != old, lambda: [old, coef()], ms=30000)
        expect(page, '글에 남은 옛 값을 알린다', lambda: '옛 값' in page.evaluate(STATUS), lambda: page.evaluate(STATUS), ms=20000)
        page.locator('#lec-st-sent').click()
        until(page, MENU, 5000)
        menu_click(page, '바꾸기')
        expect(page, '— 글의 수도 같은 자릿수로', lambda: f'탄력성은 {float(coef()):.2f} 이다' in text(), lambda: text()[:300], ms=20000)

        print('[5. 껐다 켠다]')
        page.locator('#lec-spaces button', has_text='분석').first.click()
        shown = page.evaluate(SHOWN)
        page.wait_for_timeout(900)
        page.close()
        page = load(ctx, url, errors)
        expect(page, '나란히 놓은 창이 그대로', lambda: page.evaluate(SHOWN) == shown == 2, lambda: [shown, page.evaluate(SHOWN)], ms=30000)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
