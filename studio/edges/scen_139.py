"""0.139.0 사람 시나리오 — 소비 보고서를 쓰는 연구원의 하루 (S5). 표와 차트를 분석에서 보고서로 보내고, 자료가 바뀐 뒤 낡은 것만 다시 보낸다.

1. 아침 — 보고서와 분석을 나란히 두고, 추정한 계수 표 하나만 '추정' 절에 보낸다. 이어서 그래프를 보낸다.
2. 글을 다듬는다 — 표의 캡션과 자료 줄의 글을 한 줄 편집으로 고쳐 쓰고, 본문에 계수의 값을 적는다. 이어짐은 남는다.
3. 오후 — 터미널의 Claude 가 새 자료를 넣고 다시 추정한다. 보고서는 그대로고 낡음만 뜬다. 무엇이 달라졌는지 보고 다시 보낸다.
4. Claude 가 보고서의 문장을 고치는 사이 — 표의 이어짐은 그대로, 고치던 줄이 있으면 다시 보내지 않는다.
5. 식을 지웠다 — 출처 없음. 추정을 되살리면 다시 이어진다.
6. 하루를 닫고 다시 켜도 낡음이 바로 보인다. 다른 사람이 폴더째 받아 다른 자리에서 열어도 이어진다.

실제 equion(0.12 이상)을 띄운다 — 없으면 건너뛴다. Claude 가 하는 일은 equion 명령과 파일 쓰기로 흉내 낸다."""
import re
import shutil
import traceback

from kit import ACTIVE, SPACE, claude, eq, example, load, make, open_obj, ready, typed
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop, until

base, proj, config = make('lec-scen139-', '소비 연구')
A = '소비.equion'
example(proj, A, (['graph', 'g1', 'Y', 'CP'],))
REPORT = proj / '소비 보고서.md'
REPORT.write_text('# 소비가 소득을 따라가는가\n\n소비는 소득과 함께 움직인다.\n\n## 추정\n\n소득이 1% 늘 때 소비가 얼마나 느는지 본다.\n\n## 흐름\n\n두 시리즈를 함께 그린다.\n\n## 맺음\n\n끝.\n',
                  encoding='utf-8')
VIEW = '.st-win:not([hidden])'
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
STATUS = "() => { const b = document.querySelector('#lec-st-sent'); return b && !b.hidden ? b.textContent.trim() : null; }"
TOAST = "() => document.querySelector('#lec-toast')?.textContent || ''"
HERE = '보고 있는 문서의 현재 줄 아래에'
errors = []
server = None


def read() -> str:
    return REPORT.read_text(encoding='utf-8')


def marks(page, want: list, ms: int = 20000) -> bool:
    return until(page, lambda: page.evaluate(MARKS) == want, ms)


def edit_line(page, old: str, new: str) -> None:
    """그 글이 든 줄을 한 줄 편집으로 — 줄의 원문에서 old 를 new 로 (사람이 고르고 치듯)"""
    page.locator('#lec-view p', has_text=old).first.click()
    page.keyboard.press('Enter')
    until(page, "() => document.activeElement?.isContentEditable || /^(TEXTAREA|INPUT)$/.test(document.activeElement?.tagName)", 5000)
    page.evaluate("""([old]) => { const el = document.activeElement; if (el.setSelectionRange) { const i = el.value.indexOf(old); el.setSelectionRange(i, i + old.length); return; }
      const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); for (let n = w.nextNode(); n; n = w.nextNode()) { const i = n.data.indexOf(old); if (i < 0) continue;
        const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + old.length); getSelection().removeAllRanges(); getSelection().addRange(r); return; } }""", [old])
    page.keyboard.insert_text(new)
    page.keyboard.press('Enter')


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1700, 'height': 1000})
        page = load(ctx, url, errors, analysis=False)

        print('[1. 아침 — 나란히 두고 보낸다]')
        page.locator('#lec-tree .row', has_text='소비 보고서').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('소득이 1% 늘 때')", 10000)
        page.locator('#lec-view p', has_text='소득이 1% 늘 때').click()
        page.keyboard.press('F9')
        page.locator('.st-list .row.st-file').first.dblclick()
        ready(page, '소비')
        open_obj(page, 'g1')
        page.keyboard.press('Shift+F9')
        until(page, lambda: page.evaluate(SPACE) == [False, True], 5000)
        typed(page, 'ls eq_c dlog(CP) c dlog(Y)')
        page.keyboard.press('Enter')
        ready(page, 'eq_c')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        page.locator('#lec-menu button', has_text='표 1. 계수 추정값').first.hover()
        page.locator('#lec-submenu button', has_text=HERE).first.click()
        check('막 추정한 결과의 계수 표 하나만 — 이어진다', marks(page, ['ok']) and 'view="show eq_c" item=1' in read(), [page.evaluate(MARKS), read()])
        t = read()
        check('— 현재 줄 아래, 제목 없이 캡션부터', re.search(r'얼마나 느는지 본다\.\n\n표 1\. 계수 추정값\n\n\|', t) and 'eq_c — ' not in t, t)
        check('— 나란히 그대로', page.evaluate(SPACE) == [False, True])
        page.locator('#lec-view p', has_text='두 시리즈를').click()
        page.locator('.st-tab', has_text='g1').click()
        ready(page, 'g1')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        items = menu_items(page, sub=False)
        check('차트 하나뿐인 결과에는 하나만 보내기가 없다', not any('하나만' in x for x in items), items)
        menu_click(page, HERE)
        check('그래프도', marks(page, ['ok', 'ok']) and read().index('## 흐름') < read().index('```vega-lite') < read().index('## 맺음'), page.evaluate(MARKS))

        print('[2. 글을 다듬는다]')
        coef = re.search(r'^\| dlog\(Y\) \| ([\d.]+)', read(), re.M).group(1)
        edit_line(page, '계수 추정값', '소비함수의 계수')
        until(page, lambda: '표 1. 소비함수의 계수' in read(), 8000)
        old = re.search(r'자료: (소비\.equion · eq_c · 고친 차례 \d+)', read()).group(1)
        edit_line(page, old, '한국은행 국민계정, 저자 추정')
        check('캡션과 자료 글을 고쳐 써도 이어져 있다', until(page, lambda: '자료: 한국은행 국민계정, 저자 추정 <!-- equion ' in read(), 8000) and marks(page, ['ok', 'ok']), [page.evaluate(MARKS), read()[:900]])
        edit_line(page, '소득이 1% 늘 때 소비가 얼마나 느는지 본다', f'소득이 1% 늘 때 소비는 {float(coef):.2f}% 는다')
        until(page, lambda: f'소비는 {float(coef):.2f}% 는다' in read(), 8000)

        print('[3. 오후 — 새 자료]')
        saved = REPORT.read_bytes()
        claude(proj, A, 'genr', 'CP = CP * 1.01 + 3')
        check('자료만 바꾸면 — 표는 다시 계산할 것, 그림은 낡음', marks(page, ['stale', 'changed']), page.evaluate(MARKS))
        page.locator('#lec-view .st-src').first.click()
        items = menu_items(page, sub=False)
        check('— 다시 계산할 것에는 분석에서 열기', any(x.startswith('분석에서 열기') for x in items) and not any('다시 보내기 —' in x for x in items), items)
        menu_click(page, '분석에서 열기')
        until(page, lambda: page.evaluate(ACTIVE) == 'eq_c', 10000)
        claude(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y)')
        check('다시 추정하면 둘 다 낡음', marks(page, ['changed', 'changed']) and page.evaluate(STATUS) == '낡은 표·차트 2/2', [page.evaluate(MARKS), page.evaluate(STATUS)])
        check('— 보고서는 그대로다', REPORT.read_bytes() == saved)
        tip = page.locator('#lec-view .st-src').first.get_attribute('title')
        check('— 무엇이 달라졌는지 보인다', 'const · 표준오차 ' in tip and ' → ' in tip, tip)
        page.locator('#lec-st-sent').click()
        menu_click(page, '낡은 것 모두 다시 보내기 (2)')
        check('모두 다시 보내기', marks(page, ['ok', 'ok']), page.evaluate(MARKS))
        t = read()
        check('— 고쳐 쓴 캡션과 자료 글은 남고 값만 새것', '표 1. 소비함수의 계수' in t and '자료: 한국은행 국민계정, 저자 추정 <!-- equion ' in t and f'| dlog(Y) | {coef} ' not in t, t[:900])
        check('— 본문의 숫자는 고치지 않고, 옛 값이 남았다고 말한다', f'소비는 {float(coef):.2f}% 는다' in t and '글에 옛 값이 1곳 남았습니다' in page.evaluate(TOAST) and page.evaluate(STATUS) == '분석 출처 2 · 글에 옛 값 1', [page.evaluate(TOAST), page.evaluate(STATUS)])
        page.locator('#lec-st-sent').click()
        items = menu_items(page, sub=False)
        new = re.search(r'^\| dlog\(Y\) \| ([\d.]+)', t, re.M).group(1)
        check('— 목록에 옛 값과 새 값', any(x.startswith(f'{float(coef):.2f} → {float(new):.2f}') for x in items), items)
        page.keyboard.press('Escape')
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+z')
        check('— 되돌리면 글이 다시 맞으니 옛 값이라 하지 않는다', marks(page, ['changed', 'changed']) and page.evaluate(STATUS) == '낡은 표·차트 2/2', page.evaluate(STATUS))
        page.keyboard.press('Control+y')
        check('— 다시 하면 다시 알린다', marks(page, ['ok', 'ok']) and page.evaluate(STATUS) == '분석 출처 2 · 글에 옛 값 1', page.evaluate(STATUS))
        edit_line(page, f'소비는 {float(coef):.2f}%', f'소비는 {float(new):.2f}%')
        check('— 고치면 사라진다', until(page, lambda: page.evaluate(STATUS) == '분석 출처 2', 10000), page.evaluate(STATUS))

        print('[4. 문서가 함께 바뀌는 때]')
        REPORT.write_text(read().replace('끝.', '소비는 소득보다 조금 덜 움직인다.').replace('소비는 소득과 함께 움직인다.', '소비는 소득을 따라간다.'), encoding='utf-8')
        check('Claude 가 문장을 고쳐도 이어짐은 그대로', until(page, lambda: '소득을 따라간다' in page.evaluate("() => document.querySelector('#lec-view').innerText"), 10000) and marks(page, ['ok', 'ok']), page.evaluate(MARKS))
        claude(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y) dlog(I)')
        marks(page, ['changed', 'ok'])
        t = read()
        page.locator('#lec-view .st-src.src-changed').click()
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        REPORT.write_text(t.replace('| const |', '| 상수 |'), encoding='utf-8')   # 메뉴를 열어 둔 사이 다른 곳에서 그 표를 고쳤다
        menu_click(page, '다시 보내기 — 지금 값으로')
        page.wait_for_timeout(2500)
        check('메뉴를 연 사이 그 표가 바뀌었으면 덮어쓰지 않는다', '| 상수 |' in read() and 'dlog(I)' not in read(), read()[:900])
        REPORT.write_text(t, encoding='utf-8')
        marks(page, ['changed', 'ok'])
        page.wait_for_timeout(1200)

        print('[5. 지웠다가 되살린다]')
        page.locator('#lec-view .st-src.src-changed').click()
        menu_click(page, '다시 보내기 — 지금 값으로')
        marks(page, ['ok', 'ok'])
        claude(proj, A, 'delete', 'eq_c')
        check('식을 지우면 출처 없음 — 표는 남는다', marks(page, ['gone', 'ok']) and '| dlog(I) |' in read(), page.evaluate(MARKS))
        eq(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y) dlog(I)')
        check('같은 이름으로 다시 추정하면 다시 이어진다', marks(page, ['ok', 'ok']), page.evaluate(MARKS))

        print('[6. 다음 날]')
        page.close()
        claude(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y)')
        page = load(ctx, url, errors, analysis=False)
        page.locator('#lec-tree .row', has_text='소비 보고서').first.click()
        check('켜자마자 낡음이 보인다', marks(page, ['changed', 'ok'], 40000), page.evaluate(MARKS))
        page.close()
        stop(server, base / 'none')
        server = None
        up = base / '받은 자료'
        up.mkdir()
        shutil.copytree(proj, up / '소비 연구')
        server, url, port = serve(up, config)
        page = load(ctx, url, errors, analysis=False)
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: '소비 연구/소비 보고서.md' }))")
        check('폴더째 받아 위 폴더에서 열어도 이어진다', marks(page, ['changed', 'ok'], 40000), page.evaluate(MARKS))
        check('화면의 오류 없음', not errors, errors)
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
report()
