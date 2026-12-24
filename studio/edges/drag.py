"""결과를 보고서로 끌어다 놓기 (S13) — 조각마다의 '보고서로'(S15) · 놓을 자리의 줄 · 하나와 전부 · 제목 위와 표 사이는 뺀 자리 · 손잡이 누르기 · 편집 중인 문서 · Esc ·
보고서 밖에 놓기 · 보기만 하는 프로젝트."""
import re
import traceback

from kit import eq, example, load, make, open_file, open_obj, ready
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop, until

base, proj, config = make('lec-stdrag-')
A = '소비.equion'
example(proj, A, (['est', 'eq_c', 'dlog(CP) c dlog(Y)'], ['graph', 'g1', 'Y', 'CP']))
REPORT = proj / '보고서.md'
FIRST = '# 소비 보고서\n\n소비를 본다.\n\n표 1. 있던 표\n\n| 가 |\n|---|\n| 1 |\n\n자료: 한국은행 (2024)\n\n## 추정\n\n여기에 표를 넣는다.\n\n- 하나\n- 둘\n\n## 전망\n\n끝.\n'
REPORT.write_text(FIRST, encoding='utf-8')
WIN = '.st-win:not([hidden])'
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
LINE = "() => { const d = document.getElementById('lec-ext-drop'); return d && !d.hidden ? Math.round(d.getBoundingClientRect().top) : null; }"
errors = []
server = None
read = lambda: REPORT.read_text(encoding='utf-8')  # noqa: E731


def drag(page, grip, to, drop=True, dy=0.0):
    """손잡이를 끌어 to 요소의 dy(0 위 ~ 1 아래) 높이에. drop=False 면 놓기 전에 멈춘다 — 줄의 자리를 준다"""
    g = grip.bounding_box()
    page.mouse.move(g['x'] + g['width'] / 2, g['y'] + g['height'] / 2)
    page.mouse.down()
    t = to.bounding_box()
    x, y = t['x'] + min(80, t['width'] / 2), t['y'] + t['height'] * dy
    page.mouse.move(g['x'] - 40, g['y'] + 30, steps=3)
    page.mouse.move(x, y, steps=6)
    page.mouse.move(x + 2, y, steps=2)
    page.wait_for_timeout(120)
    line = page.evaluate(LINE)
    if drop:
        page.mouse.up()
    return line


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1700, 'height': 1000})
        page = load(ctx, url, errors, analysis=False)
        page.locator('#lec-tree .row', has_text='보고서').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('여기에 표를 넣는다')", 10000)
        page.keyboard.press('Shift+F9')
        until(page, "() => document.querySelector('.st-list .row.st-file, .st-strip')", 30000)
        if page.locator('.st-strip').is_visible():
            page.click('.st-strip')
        open_file(page, A)
        open_obj(page, 'eq_c')

        print('[1. 조각]')
        grips = page.locator(f'{WIN} .eq-out .st-grip')
        n = page.locator(f'{WIN} .eq-out table').count()
        check("계수표에 이어 붙은 통계까지 한 틀 — '보고서로' 도 하나", until(page, lambda: grips.count() == 1 and n == 2, 5000), [grips.count(), n])
        para = page.locator('#lec-view p', has_text='여기에 표를 넣는다')
        line = drag(page, grips.nth(0), para, drop=False, dy=0.9)
        box = para.bounding_box()
        check('끄는 동안 놓일 자리에 줄 — 문단 바로 아래', line is not None and abs(line - (box['y'] + box['height'])) < 30, [line, box])
        page.keyboard.press('Escape')
        page.mouse.up()
        page.wait_for_timeout(300)
        check('Esc 로 그만두면 아무것도 바뀌지 않는다', read() == FIRST and page.evaluate(LINE) is None, page.evaluate(LINE))

        print('[2. 놓기]')
        drag(page, grips.nth(0), para, dy=0.9)
        expect(page, '한 틀의 표가 그 문단 아래에, 저마다 출처와 함께 저장된다', lambda: re.search(r'여기에 표를 넣는다\.\n\n(표|\*\*표)[^\n]*\n\n\|.*?자료: 소비\.equion[^\n]*<!-- equion [^\n]*-->\n\n- 하나', read(), re.S), lambda: read()[:900], ms=15000)
        check('— 계수와 통계 둘', read().count('<!-- equion ') == 2, read().count('<!-- equion '))
        expect(page, '— 분석과 같다는 표시', lambda: page.evaluate(MARKS) == ['ok', 'ok'], lambda: page.evaluate(MARKS), ms=20000)
        one = read()
        page.locator('#lec-view p', has_text='소비를 본다').click()
        page.keyboard.press('Control+z')
        expect(page, 'Ctrl+Z 한 번에 되돌린다', lambda: read() == FIRST, lambda: read()[:300])

        print('[3. 놓을 수 있는 자리]')
        title = page.locator('#lec-view h1')
        line = drag(page, grips.nth(0), title, drop=False, dy=0.0)
        t = title.bounding_box()
        check('문서 제목 위에는 놓이지 않고 제목 아래', line is not None and line >= t['y'] + t['height'] - 4, [line, t])
        page.keyboard.press('Escape')
        page.mouse.up()
        old = page.locator('#lec-view table').first
        line = drag(page, grips.nth(0), old, drop=False, dy=0.02)
        o = old.bounding_box()
        check('있던 표와 그 캡션 사이는 건너뛴다', line is not None and (line < o['y'] - 20 or line > o['y'] + o['height']), [line, o])
        page.keyboard.press('Escape')
        page.mouse.up()
        open_file(page, A)   # 시리즈 · 객체 — 따로인 조각은 하나씩
        until(page, lambda: grips.count() >= 2, 15000)
        grips.nth(1).scroll_into_view_if_needed()
        drag(page, grips.nth(1), old, dy=0.98)
        expect(page, '표의 아래쪽에 놓으면 그 표의 자료 줄 다음에', lambda: re.search(r'자료: 한국은행 \(2024\)\n\n(표|\*\*표)[^\n]*\n\n\|', read()), lambda: read()[:700], ms=15000)
        check('— 고른 둘째 조각만 간다', read().count('<!-- equion ') == 1 and re.search(r'\| 이름 \| 종류 \|', read()) is not None, read()[:700])
        open_obj(page, 'eq_c')
        until(page, lambda: grips.count() == 1, 15000)

        print('[4. 전부 · 차트 · 누르기]')
        send = page.locator(f'{WIN} .st-win-head [data-act=send]')
        before = read().count('<!-- equion ')
        drag(page, send, page.locator('#lec-view p', has_text='끝.'), dy=0.9)
        expect(page, "창 머리의 '문서로 보내기' 를 끌면 결과 전부", lambda: read().count('<!-- equion ') == before + n and read().index('끝.') < read().rindex('<!-- equion '), lambda: read().count('<!-- equion '), ms=20000)
        open_obj(page, 'g1')
        until(page, lambda: page.locator(f'{WIN} .eq-out .st-grip').count() == 1, 15000)
        drag(page, page.locator(f'{WIN} .eq-out .st-grip'), page.locator('#lec-view h2', has_text='전망'), dy=0.0)
        expect(page, '차트도 — 제목 앞에', lambda: re.search(r'그림[^\n]*\n\n```vega-lite\n.*?```\n\n자료: 소비\.equion[^\n]*\n\n## 전망', read(), re.S), lambda: read()[-900:], ms=20000)
        page.locator(f'{WIN} .eq-out .st-grip').click()
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        items = menu_items(page, sub=False)
        check('누르면 보낼 곳 — 그 하나만이라 고르는 목록은 없다', len(items) == 2 and '현재 줄 아래에' in items[0] and '새 문서로' in items[1], items)
        page.keyboard.press('Escape')

        print('[부제가 있는 보고서 (D266) — 부제의 줄은 맨 앞 설정에 있다]')
        kept = REPORT.read_bytes()
        SUBBED = '---\n제목: 소비 보고서\n부제: 석 달의 소비\n기관: 자원팀\n---\n\n# 소비 보고서\n\n소비를 본다.\n\n끝.\n'
        head = SUBBED[:SUBBED.index('소비를 본다')]
        for name, how in (('부제 위에 놓아도', 'drag'), ('부제가 현재 줄일 때 보내도', 'send')):
            REPORT.write_text(SUBBED, encoding='utf-8')
            until(page, "() => document.querySelector('#lec-view > .lec-subtitle')?.textContent === '석 달의 소비' && !document.querySelector('#lec-view table:not(.front-matter table)')", 10000)
            page.wait_for_timeout(400)
            sub = page.locator('#lec-view > .lec-subtitle')
            if how == 'drag':
                line = drag(page, page.locator(f'{WIN} .eq-out .st-grip'), sub, dy=0.5)
                s = sub.bounding_box()
                check('놓을 자리의 줄은 부제 아래에', line is not None and line >= s['y'] + s['height'] - 4, [line, s])
            else:
                sub.click()
                page.locator(f'{WIN} .eq-out .st-grip').click()
                menu_click(page, '현재 줄 아래에')
            expect(page, f'{name} — 제목 아래로 가고 맨 앞 설정은 그대로', lambda: read().startswith(head) and 0 < read().find('<!-- equion ') < read().index('소비를 본다'), lambda: read()[:500], ms=15000)
        REPORT.write_bytes(kept)
        until(page, "() => !document.querySelector('#lec-view > .lec-subtitle')", 10000)
        page.wait_for_timeout(500)

        print('[5. 다른 곳에 놓기 · 편집 중]')
        now = read()
        drag(page, page.locator(f'{WIN} .eq-out .st-grip'), page.locator('.st-output, .st-dock').first, dy=0.5)
        page.wait_for_timeout(400)
        check('보고서 밖에 놓으면 아무 일도 없다', read() == now and page.evaluate(LINE) is None)
        page.locator('#lec-view p', has_text='소비를 본다').click()
        page.keyboard.press('Control+e')
        until(page, "() => document.querySelector('#lec-panes .CodeMirror')", 10000)
        ln = page.locator('#lec-panes .CodeMirror-line', has_text='소비를 본다')
        drag(page, page.locator(f'{WIN} .eq-out .st-grip'), ln, dy=1.6)
        expect(page, '편집 중인 문서에는 그 줄에 — 저장은 사람이', lambda: page.evaluate("() => { const v = document.querySelector('#lec-panes .CodeMirror').CodeMirror.getValue(); return v.indexOf('```vega-lite') < v.indexOf('표 1. 있던 표') && v.includes('```vega-lite'); }") and read() == now, ms=15000)
        page.keyboard.press('Escape')
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
