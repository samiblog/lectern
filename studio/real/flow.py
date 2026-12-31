"""한 바퀴 — 자료 들여오기부터 보고서까지, 명령을 하나도 치지 않고 마우스와 폼만으로 (제안서의 완성 기준).

화면 점검 `scen_141` 과 실제 창 시험 `real141`(깨끗한 PC 처럼 꾸민 환경의 빌드본)이 함께 쓴다. 이 파일은 equion 을 직접 부르지 않는다 —
부를 equion 이 따로 없는 PC 에서도 되는지 보는 것이라, 파일에 든 것과 화면만 본다."""
import json
import math
import re
import time
from pathlib import Path

WIN = '.st-win:not([hidden])'
FORM = f'{WIN} .eq-form'
NAME = '거시 자료'
REPORT = '전망 보고서.md'
ACTIVE = "() => document.querySelector('.st-tab.active [role=tab] span')?.firstChild.textContent || ''"
OUT = f"() => document.querySelector('{WIN} .eq-out')?.innerText || ''"
NOTICE = f"() => {{ const n = document.querySelector('{WIN} .eq-notice'); return n && !n.hidden ? n.textContent : ''; }}"

DONE = f"() => {{ const f = document.querySelector('{FORM}'); return !f || f.hidden || /^(고쳤습니다|끝났습니다)/.test(f.querySelector('.eq-run-info')?.textContent || ''); }}"


def material(proj: Path) -> None:
    """받은 자료(CSV)와 쓰던 보고서 — 이것뿐인 폴더"""
    rows = ['date,Y,CP,I,G']
    y = 1000.0
    for i in range(60):
        g = 150 + 1.2 * i + 4 * math.sin(i / 2.3)
        inv = 0.22 * y + 14 * math.cos(i / 3.1)
        cp = 0.55 * y + 60 + 9 * math.sin(i / 4.7)
        y = cp + inv + g
        rows.append(f'{2010 + i // 4}Q{i % 4 + 1},{y:.3f},{cp:.3f},{inv:.3f},{g:.3f}')
    (proj / f'{NAME}.csv').write_text('\n'.join(rows) + '\n', encoding='utf-8')
    (proj / REPORT).write_text('# 전망 보고서\n\n정부지출을 늘리면 생산이 얼마나 느는지 본다.\n\n## 추정\n\n소비 함수를 추정한 결과다.\n\n## 전망\n\n두 경로를 견준다.\n', encoding='utf-8')


def wait(fn, sec: float = 20) -> bool:
    end = time.monotonic() + sec
    while time.monotonic() < end:
        try:
            if fn():
                return True
        except Exception:   # noqa: BLE001 — 아직 그려지지 않았다
            pass
        time.sleep(0.12)
    return False


def drag(page, grip, to) -> None:
    """손잡이를 그 문단 바로 아래에 놓는다"""
    for _ in range(5):   # 결과가 새로 그려지는 사이면 손잡이도 바뀐다
        try:
            grip.scroll_into_view_if_needed(timeout=2000)
            grip.hover(timeout=2000)
            break
        except Exception:   # noqa: BLE001
            page.wait_for_timeout(300)
    g, t = grip.bounding_box(), to.bounding_box()
    page.mouse.down()
    page.mouse.move(g['x'] - 40, g['y'] + 30, steps=4)
    page.mouse.move(t['x'] + min(80, t['width'] / 2), t['y'] + t['height'] * 0.9, steps=8)
    page.mouse.move(t['x'] + min(80, t['width'] / 2) + 2, t['y'] + t['height'] * 0.9, steps=2)
    page.wait_for_timeout(200)
    page.mouse.up()


def press(page, label: str) -> None:
    """창의 보기 · 할 일 — 창이 좁아 줄에 들지 않으면 '더 보기' 의 메뉴에서"""
    b = page.locator(f'{WIN} .eq-verbs button:not(.eq-over-btn)', has_text=label).first
    b.wait_for(state='attached')
    if b.is_visible():
        b.click()
        return
    b.locator('xpath=../button[contains(@class, "eq-over-btn")]').click()
    page.locator('#lec-menu button', has_text=label).first.click()


def round_trip(page, check, menu_click, proj: Path) -> None:
    active = lambda: page.evaluate(ACTIVE)   # noqa: E731
    out = lambda: page.evaluate(OUT)   # noqa: E731
    row = lambda n: page.locator(f'.st-list .row.st-obj[data-obj="{n}"]')   # noqa: E731
    field = lambda n: page.locator(f'{FORM} [name="{n}"]')   # noqa: E731
    verb = lambda x: press(page, x)   # noqa: E731
    objects = lambda: json.dumps(json.loads((proj / f'{NAME}.equion').read_text(encoding='utf-8')), ensure_ascii=False)   # noqa: E731
    report = lambda: (proj / REPORT).read_text(encoding='utf-8')   # noqa: E731

    def submit() -> None:
        """실행하고 화면이 다 따라올 때까지 (폼이 닫히거나, 남는 폼이면 끝났다고 적힌다) — 파일은 화면보다 먼저 바뀐다"""
        page.locator(f'{FORM} [type=submit]').click()
        wait(lambda: page.evaluate(DONE), 60)

    print('[한 바퀴 1. 자료 들여오기]')
    page.locator('#lec-spaces button', has_text='분석').first.click()
    check('작업 파일이 없으면 새 작업 파일 창', wait(lambda: page.locator(f'{FORM} [data-field=source]').count() == 1, 90))
    page.locator(f'{FORM} [data-pick="source"][data-value="data"]').click()
    wait(lambda: page.locator(f'{FORM} .eq-files .eq-pick').count() == 1)
    page.locator(f'{FORM} .eq-files .eq-pick').first.click()
    check('받은 CSV 를 고르면 기간과 시리즈 수를 미리 보인다', wait(lambda: '시리즈 4개' in page.locator(f'{FORM} .eq-preview').inner_text(), 30), page.locator(FORM).inner_text()[:300])
    wait(lambda: page.locator(f'{FORM} [type=submit]').is_enabled())
    submit()
    check('작업 파일이 생기고 변수가 보인다', wait(lambda: (proj / f'{NAME}.equion').is_file() and active() == NAME and row('CP').count() == 1, 60), active())

    print('[한 바퀴 2. 추정]')
    row('CP').click()
    row('Y').click(modifiers=['Control'])
    row('Y').click(button='right')
    wait(lambda: page.evaluate("() => !document.querySelector('#lec-menu').hidden"))
    menu_click(page, '식 추정')
    check('고른 둘로 추정 폼이 채워져 있다', wait(lambda: field('a:spec').input_value() == 'CP c Y', 30))
    field('a:name').fill('cons')
    field('a:spec').fill('dlog(CP) c dlog(Y)')
    submit()
    check('계수 표가 나온다', wait(lambda: active() == 'cons' and 'dlog(Y)' in out(), 60), page.evaluate(NOTICE))

    print('[한 바퀴 3. 모형과 시나리오]')
    verb('모형 만들기')
    wait(lambda: field('a:name').is_visible(), 30)
    field('a:name').fill('nara')
    field('o:identity').fill('Y = CP + I + G')
    submit()
    check('식의 창에서 바로 모형으로', wait(lambda: active() == 'nara' and '항등식' in out(), 60), page.evaluate(NOTICE))
    verb('시나리오 만들기')
    wait(lambda: field('o:shock').is_visible(), 30)
    field('a:name').fill('gup')
    field('o:shock').fill('G=+5%@2023Q1:2024Q4')
    submit()
    check('정부지출을 늘린 시나리오', wait(lambda: 'gup' in out() and 'gup' in objects(), 60), page.evaluate(NOTICE))
    page.locator('.st-tab', has_text='nara').first.click()
    wait(lambda: active() == 'nara' and page.locator(f'{WIN} .eq-verbs button', has_text='풀기').count() > 0)
    for name in ('', 'gup'):   # 기준과 시나리오
        verb('풀기')
        wait(lambda: field('o:scenario').is_visible(), 30)
        field('o:scenario').fill(name)
        field('o:start').fill('2023Q1')
        field('o:end').fill('2024Q4')
        submit()
        want = 'Y_1' if name else 'Y_0'
        check(f'풀이 — {name or "기준"}', wait(lambda w=want: w in objects(), 60), page.evaluate(NOTICE))
        page.locator('.st-tab', has_text='nara').first.click()
        wait(lambda: active() == 'nara' and page.locator(f'{WIN} .eq-verbs button', has_text='풀기').count() > 0)

    print('[한 바퀴 4. 차트]')
    solved = page.locator('.st-list .row.st-sec[data-sec=result]')
    if solved.count() and solved.first.get_attribute('aria-expanded') == 'false':
        solved.first.click()
    a, z = [n for n in page.evaluate("() => [...document.querySelectorAll('.st-list .row.st-obj')].map((r) => r.dataset.obj)") if re.fullmatch(r'Y_\w+', n)][:2]
    row(a).click()
    row(z).click(modifiers=['Control'])
    row(z).click(button='right')
    wait(lambda: page.evaluate("() => !document.querySelector('#lec-menu').hidden"))
    menu_click(page, '그래프로 저장')
    check('두 경로를 한 그림에 — 폼 옆에 미리보기', wait(lambda: page.locator(f'{FORM} svg, {FORM} canvas').count() > 0, 60), page.evaluate(NOTICE))
    field('a:name').fill('견줌')
    check('쓸 수 없는 이름이면 그 칸에 까닭', wait(lambda: '영문자' in page.locator(f'{FORM} [data-field="a:name"]').inner_text() and page.locator(f'{FORM} [type=submit]').is_disabled()))
    field('a:name').fill('g_y')
    field('o:title').fill('정부지출을 늘린 경로')
    wait(lambda: page.locator(f'{FORM} [type=submit]').is_enabled())
    submit()
    check('그래프가 저장되고 그 창이 열린다', wait(lambda: active() == 'g_y' and page.locator(f'{WIN} .eq-out svg, {WIN} .eq-out canvas').count() > 0, 60), [active(), page.evaluate(NOTICE)])

    print('[한 바퀴 5. 보고서로]')
    page.locator('#lec-spaces button', has_text='보고서').first.click()
    page.locator('#lec-tree .row.file', has_text='전망 보고서').first.click()
    wait(lambda: '두 경로를 견준다' in page.locator('#lec-view').inner_text())
    page.locator('#lec-spaces button').last.click()   # 나란히
    para = lambda x: page.locator('#lec-view p', has_text=x).first   # noqa: E731
    check('나란히 — 왼쪽 보고서, 오른쪽 분석', wait(lambda: para('두 경로를').is_visible() and page.locator(WIN).is_visible()))
    grip = page.locator(f'{WIN} .eq-out .st-grip')
    check("차트의 조각에 '보고서로'", wait(lambda: grip.count() >= 1), grip.count())
    drag(page, grip.first, para('두 경로를 견준다'))
    check('차트를 끌어다 놓으면 그 절에 들어가 저장된다', wait(lambda: '<!-- equion ' in report() and report().index('## 전망') < report().index('```'), 20), re.sub(r'\{"기간.*?\}(, )?', '', report()))
    page.locator('.st-tab', has_text='cons').first.click()
    wait(lambda: active() == 'cons' and 'dlog(Y)' in out() and grip.count() >= 1)
    drag(page, grip.first, para('소비 함수를 추정한'))
    check('추정 결과 한 장(계수 · 통계)은 추정 절에', wait(lambda: report().count('<!-- equion ') == 3 and report().index('| dlog(Y) |') < report().index('## 전망'), 20), report()[:900])
    check('— 모두 분석과 같다는 표시', wait(lambda: page.evaluate("() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => m.classList.contains('src-ok'))") == [True] * 3, 40),
          page.evaluate("() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => m.className)"))
    check('— 차트가 보고서 안에서 그려진다', wait(lambda: page.locator('#lec-view .lec-chart svg, #lec-view .lec-chart canvas').count() > 0, 30))
