"""사람 시나리오 (S15) — EViews 를 쓰던 연구원이 회의 자료를 만드는 오전. 숫자를 눈으로 훑고, 고른 조각만 엑셀과 보고서로 보낸다.

1. 시리즈를 차례로 연다 — 요약의 숫자와 흐름을 한 화면에서 보고, 숫자 키로 보기를 바꾼다. 위의 단추 줄은 늘 같은 자리다.
2. 식을 추정한다 — 계수와 통계가 한 장. 계수표를 엑셀에 붙이려고 복사한다.
3. 보고서를 옆에 놓는다 — 창이 좁아져 단추 몇이 '더 보기' 로 들어간다. 거기서 검정을 골라 돌린다.
4. 흐름 그림 하나만 보고서로 — 조각의 '보고서로'. 추정 결과 한 장은 끌어다 놓는다.
5. 보고서의 스타일을 바꾼다 — 보고서의 표만 달라지고 분석 화면은 그대로. 발표장에서는 어두운 화면으로 바꾼다.
6. 자료가 고쳐졌다 — 낡았다는 띠가 머리 아래에 보이고, 다시 추정하면 한 장이 새 값으로.
7. 동료의 PC 는 영어 화면 — 새 단추들도 영어로. 껐다 켜도 보던 것이 그대로."""
import re
import sys
import traceback
from pathlib import Path

from kit import ACTIVE, FORM, MENU, NOTICE, OUT, PRESSED, claude, eq, load, make, open_file, open_obj, ready, row, submit, typed, until, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, report, serve, stop

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'real'))
import flow  # noqa: E402

base, proj, config = make('lec-scen142-', '정부지출 연구', settings={'theme': 'default'})
flow.material(proj)
A = f'{flow.NAME}.equion'
eq(proj, 'new', A, '--data', f'{flow.NAME}.csv')
REPORT = proj / flow.REPORT
VIEW = '.st-win:not([hidden])'
HEAD = f"() => {{ const r = document.querySelector('{VIEW} .eq-bar').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]; }}"
PIECES = f"() => [...document.querySelectorAll('{VIEW} .eq-panel-title')].map((x) => x.textContent)"
SKIN = f"() => ['.st-files', '{VIEW} .eq-top', '{VIEW} .eq-panel', '{VIEW} .eq-out th', '.st-dock:not([hidden]) .eq-input'].map((s) => {{ const c = getComputedStyle(document.querySelector(s)); return [c.backgroundColor, c.color, c.fontFamily, c.fontSize].join(' '); }})"
DOCSKIN = "() => { const c = getComputedStyle(document.querySelector('#lec-view table th')); const v = getComputedStyle(document.querySelector('#lec-view')); return [c.color, c.backgroundColor, c.fontFamily, c.borderBottomColor, v.backgroundColor].join(' '); }"
errors = []
server = None
text = lambda: REPORT.read_text(encoding='utf-8')   # noqa: E731
clip = lambda page: page.evaluate('() => navigator.clipboard.readText()').replace('\r\n', '\n')   # noqa: E731


def chart(page):
    return until(page, lambda: page.locator(f'{VIEW} .eq-out pre.lec-chart svg').count() > 0, 20000)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1680, 'height': 960})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = load(ctx, url, errors)
        page.on('dialog', lambda d: d.accept())

        print('[1. 시리즈를 차례로 훑는다]')
        open_file(page, A)
        spots, seen = set(), []
        for n in ('Y', 'CP', 'I', 'G'):
            open_obj(page, n)
            chart(page)
            spots.add(tuple(page.evaluate(HEAD)))
            box = page.evaluate(f"() => {{ const w = document.querySelector('{VIEW}').getBoundingClientRect(); return [...document.querySelectorAll('{VIEW} .eq-panel')].map((x) => x.getBoundingClientRect().top < w.bottom - 60); }}")
            seen.append(all(box) and len(box) == 3)
        check('단추 줄은 늘 같은 자리', len(spots) == 1, spots)
        check('내리지 않고 요약 · 마지막 값 · 흐름이 다 보인다', all(seen), seen)
        page.locator(VIEW).focus()
        page.keyboard.press('3')
        expect(page, '숫자 키로 기술 통계', lambda: page.evaluate(PRESSED) == ['기술 통계'], lambda: page.evaluate(PRESSED), ms=20000)
        ready(page)
        check('— 탭이 바뀌어도 머리는 제자리', tuple(page.evaluate(HEAD)) in spots, page.evaluate(HEAD))

        print('[2. 추정 — 결과 한 장]')
        typed(page, 'est cons dlog(CP) c dlog(Y)')
        page.keyboard.press('Enter')
        expect(page, '식이 생긴다', lambda: row(page, 'cons').count() == 1, ms=30000)
        open_obj(page, 'cons')
        check('계수와 통계가 한 장', page.evaluate(PIECES)[0] == '계수 · 통계', page.evaluate(PIECES))
        page.locator(f'{VIEW} .eq-panel.is-sheet [data-act=panel-copy]').click()
        expect(page, '복사 — 계수표와 통계가 칸으로 나뉘어', lambda: re.search(r'(?m)^dlog\(Y\)\t[-\d.]+\t', clip(page)) and 'R' in clip(page).split('\n\n')[-1].split('\n')[0], lambda: clip(page)[:400])

        print('[3. 보고서를 옆에]')
        page.locator('#lec-spaces button', has_text='보고서').first.click()
        page.locator('#lec-tree .row.file', has_text='전망 보고서').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('두 경로를 견준다')", 10000)
        page.keyboard.press('Shift+F9')
        until(page, "() => document.documentElement.classList.contains('space-split')", 10000)
        until(page, "() => document.querySelector('.st-list .row.st-file, .st-strip')", 20000)
        if page.locator('.st-strip').is_visible():
            page.click('.st-strip')
        open_obj(page, 'CP')
        chart(page)
        expect(page, "좁은 쪽에서는 넘치는 단추가 '더 보기' 로", lambda: page.locator(f'{VIEW} .eq-verbs.tasks .eq-over-btn').is_visible(), lambda: page.inner_text(f'{VIEW} .eq-bar'))
        verb(page, '단위근')
        expect(page, '— 거기서 고른 검정의 폼이 열린다', lambda: '단위근' in page.evaluate(FORM), lambda: page.evaluate(FORM)[:200], ms=20000)
        top = page.evaluate(f"() => {{ const f = document.querySelector('{VIEW} .eq-form').getBoundingClientRect(); return Math.round(f.top - document.querySelector('{VIEW} .eq-top').getBoundingClientRect().bottom); }}")
        check('— 폼은 머리 바로 아래에', 0 <= top < 60, top)
        submit(page)
        expect(page, '— 결과도 조각으로', lambda: 'p' in page.evaluate(OUT) and len(page.evaluate(PIECES)) > 0 and '단위근' in page.evaluate(OUT), lambda: [page.evaluate(NOTICE), page.evaluate(OUT)[:200]], ms=30000)

        print('[4. 고른 조각만 보고서로]')
        page.locator('#lec-view p', has_text='두 경로를').click()
        open_obj(page, 'CP')
        page.locator(VIEW).focus()
        page.keyboard.press('1')
        chart(page)
        page.locator(f'{VIEW} .eq-panel', has_text='흐름').locator('.st-grip').click()
        until(page, MENU, 5000)
        menu_click(page, '현재 줄 아래에')
        expect(page, '흐름 그림 하나만 — 표는 가지 않는다', lambda: text().count('<!-- equion ') == 1 and '```vega-lite' in text() and '요약 통계' not in text(), lambda: text()[-900:], ms=20000)
        open_obj(page, 'cons')
        para = page.locator('#lec-view p', has_text='소비 함수를 추정한')
        flow.drag(page, page.locator(f'{VIEW} .eq-panel.is-sheet .st-grip'), para)
        expect(page, '추정 결과 한 장은 끌어서 — 계수와 통계 둘 다', lambda: text().count('<!-- equion ') == 3 and re.search(r'추정한 결과다\.\n\n(표|\*\*표)', text()), lambda: text()[:900], ms=20000)
        expect(page, '— 보고서에서는 캡션이 붙은 보통의 표', lambda: page.locator('#lec-view table').count() >= 2 and page.locator('#lec-view .eq-panel').count() == 0, lambda: page.locator('#lec-view table').count(), ms=20000)

        print('[5. 보고서의 스타일을 바꾼다]')
        skin, doc = page.evaluate(SKIN), page.evaluate(DOCSKIN)
        page.select_option('#lec-theme', 'consulting')
        expect(page, '보고서의 표는 새 스타일로', lambda: page.evaluate(DOCSKIN) != doc, lambda: page.evaluate(DOCSKIN))
        page.wait_for_timeout(300)
        check('— 분석 화면은 그대로', page.evaluate(SKIN) == skin, [skin, page.evaluate(SKIN)])
        page.select_option('#lec-theme', 'dark')
        expect(page, '어두운 스타일이면 분석 화면도 어둡게', lambda: page.evaluate(SKIN) != skin, lambda: page.evaluate(SKIN))
        page.select_option('#lec-theme', 'default')
        expect(page, '— 밝은 것으로 돌아오면 처음 그대로', lambda: page.evaluate(SKIN) == skin and page.evaluate(DOCSKIN) == doc, lambda: page.evaluate(SKIN))

        print('[6. 자료가 고쳐졌다]')
        ready(page, 'cons')
        old = page.evaluate(OUT)
        claude(proj, A, 'genr', 'CP = CP + 0.05 * Y')
        expect(page, '낡았다고 — 이름 옆과 머리 아래에', lambda: '낡' in page.evaluate(f"() => document.querySelector('{VIEW}').innerText"), ms=30000)
        verb(page, '다시 추정')
        until(page, lambda: 'dlog(Y)' in (page.locator(f'{VIEW} [name="a:spec"]').first.input_value() or ''), 20000)
        submit(page)
        expect(page, '다시 추정하면 새 값의 한 장', lambda: page.evaluate(PIECES)[:1] == ['계수 · 통계'] and page.evaluate(OUT) != old and '낡' not in page.evaluate(f"() => document.querySelector('{VIEW}').innerText"), lambda: [page.evaluate(PIECES), page.evaluate(NOTICE)], ms=40000)

        print('[7. 영어 화면 · 껐다 켠다]')
        page.wait_for_timeout(900)
        page.evaluate("() => fetch('/api/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ language: 'en' }) })")
        page.close()
        page = load(ctx, url, errors, analysis=False)
        until(page, lambda: page.evaluate(ACTIVE) == 'cons' and page.locator(f'{VIEW} .eq-panel').count() > 0, 30000)
        words = page.evaluate("() => [document.querySelector('.st-dock:not([hidden]) .eq-cmdmark')?.textContent, document.querySelector('.st-win:not([hidden]) .st-grip')?.textContent, document.querySelector('.st-win:not([hidden]) [data-act=panel-copy]')?.textContent]")
        check('새 단추도 영어로', words == ['Command', 'To report', 'Copy'], words)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
