"""0.140 사람 시나리오 둘째 — 보고서의 그림 하나를 다듬는 오후 (S7). 차트를 보면서 고치고, 심사 의견대로 다시 고치고, Claude 와 번갈아 만진다.

1. 그림을 만든다 — 시리즈 셋을 골라 그래프로 저장한다. 증가율로 바꾸고 금리는 오른쪽 축에 수준으로 둔다.
2. 보고서에 — 그림만 보낸다.
3. 심사 의견 — "2010년부터, 충격이 온 때를 표시하고 범례는 위로". 고쳐 저장하면 보고서의 그림이 낡음으로 바뀌고, 다시 보낸다.
4. 자료를 고친다 — 값 격자에서 한 분기를 고치면 폼을 연 채로도 미리보기가 따라온다.
5. Claude 와 번갈아 — 폼을 연 사이 Claude 가 제목을 바꾸고, 이어서 그래프를 지운다. 적던 것은 남고, 저장하면 다시 생긴다.
6. 월 자료 — 달이 1 · 2 · 3 차례로 선다. 보고서에서도.
7. 막히는 때 — 없는 시리즈, 한쪽만 적은 범위, 로그 눈금에 0 이하의 값. 까닭을 읽고 고친다.
8. 다음 날, 영어 화면 — 창을 되살리고 그림을 이어서 고친다.

실제 equion(0.13)을 띄운다 — 없으면 건너뛴다. Claude 가 하는 일은 equion 명령으로 흉내 낸다."""
import json
import re
import shutil
import traceback

from kit import ACTIVE, FILES, INFO, NOTICE, SPACE, TABS, claude, eq, example, load, make, open_obj, ready, row, submit, verb
from playwright.sync_api import sync_playwright

from harness import check, fails, menu_click, report, serve, stop, until

base, proj, config = make('lec-scen140b-', '소비 연구')
A = example(proj)
REPORT = proj / '보고서.md'
REPORT.write_text('# 소비와 금리\n\n두 흐름을 견준다.\n\n## 흐름\n\n그림을 넣을 자리.\n\n## 월별\n\n월 그림을 넣을 자리.\n', encoding='utf-8')
(proj / '월.csv').write_text('date,ORDER,SHIP\n' + '\n'.join(f'{y}-{m:02d},{100 + (y - 2019) * 12 + m},{90 + m * 2}' for y in range(2019, 2024) for m in range(1, 13)) + '\n', encoding='utf-8')
eq(proj, 'new', '월.equion', '--data', '월.csv')
errors = []
server = None

VIEW = '.st-win:not([hidden])'
F = f'{VIEW} .eq-form'
HOST = f"document.querySelector('{F} .eq-chart-host')"
SEEN = f"() => {{ const h = {HOST}; const x = h?.querySelector('.md-body:not(.eq-chart-next)'); return [h?.children.length || 0, !!x?.querySelector('svg, canvas'), x?.innerText.split('\\n').find((l) => l.startsWith('그림')) || '']; }}"
TEXTS = f"() => [...({HOST}?.querySelectorAll('.md-body:not(.eq-chart-next) svg text') || [])].map((t) => t.textContent)"
PREVIEW = f'{F} .eq-chart'
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"


def at(name: str) -> str:
    return f'{F} [name="{name}"]'


def drawn(page, ms: int = 12000) -> bool:
    page.wait_for_timeout(600)   # 치던 것을 묻기까지의 짬
    return until(page, lambda: page.evaluate(SEEN)[:2] == [1, True], ms)


def send_chart(page, para: str) -> None:
    """지금 창의 그림을 보고서의 그 문단 아래에"""
    page.keyboard.press('F9')
    page.locator('#lec-view p', has_text=para).first.click()
    page.keyboard.press('F9')
    page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
    until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
    one = page.locator('#lec-menu button', has_text='그림 1.')
    if one.count():
        one.first.hover()
        page.locator('#lec-submenu button', has_text='현재 줄 아래에').first.click()
    else:
        menu_click(page, '현재 줄 아래에')


def back(page) -> None:
    if not page.evaluate(SPACE)[0]:
        page.keyboard.press('F9')
        until(page, lambda: page.evaluate(SPACE)[0], 5000)


def read() -> str:
    return REPORT.read_text(encoding='utf-8')


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1600, 'height': 950})
        page = load(ctx, url, errors, analysis=False)
        page.set_default_timeout(8000)
        page.locator('#lec-tree .row', has_text='보고서').first.click()
        page.locator('#lec-view h1').wait_for()
        back(page)
        page.locator(FILES, has_text='소비').dblclick()
        ready(page, '소비')

        print('[1. 그림을 만든다]')
        open_obj(page, 'Y', 'CP', 'R')
        verb(page, '그래프로 저장')
        drawn(page)
        page.locator(at('a:name')).fill('g_main')
        page.locator(at('o:title')).fill('성장률과 금리')
        page.locator(at('o:transform')).select_option('yoy')
        page.locator(at('s:R:axis')).select_option('right')
        page.locator(at('s:R:transform')).select_option('level')
        check('적은 것이 모두 폼에 남아 있다', drawn(page) and [page.locator(at(n)).input_value() for n in ('a:name', 'o:title', 'o:transform', 's:R:axis', 's:R:transform')] == ['g_main', '성장률과 금리', 'yoy', 'right', 'level'],
              [page.locator(at(n)).input_value() for n in ('a:name', 'o:title', 'o:transform', 's:R:axis', 's:R:transform')])
        submit(page)
        check('저장하면 그 그래프의 창', ready(page, 'g_main') and '성장률과 금리' in page.locator(f'{VIEW} .eq-out').inner_text(), page.evaluate(TABS))

        print('[2. 보고서에]')
        send_chart(page, '그림을 넣을 자리')
        check('그림이 보고서에', until(page, lambda: page.evaluate(MARKS) == ['ok'], 15000) and 'view="show g_main"' in read(), page.evaluate(MARKS))

        print('[3. 심사 의견]')
        back(page)
        verb(page, '차트 고치기')
        drawn(page)
        page.locator(at('o:start')).fill('2010Q1')
        page.locator(at('o:legend')).select_option('top')
        page.locator(at('o:line')).fill('2020Q1=충격')
        drawn(page)
        check('미리보기에 충격의 표시와 줄인 기간', until(page, lambda: '충격' in page.evaluate(TEXTS) and not any(x.startswith('200') for x in page.evaluate(TEXTS)), 8000), page.evaluate(TEXTS)[:30])
        submit(page)
        until(page, lambda: '고쳤습니다' in page.evaluate(INFO), 10000)
        page.keyboard.press('F9')
        check('보고서의 그림이 낡음으로', until(page, lambda: page.evaluate(MARKS) == ['changed'], 20000), page.evaluate(MARKS))
        page.locator('#lec-view .st-src').click()
        menu_click(page, '다시 보내기 — 지금 값으로')
        check('— 다시 보내면 새 모양', until(page, lambda: page.evaluate(MARKS) == ['ok'], 15000) and '충격' in read() and '1995Q1' not in read(), page.evaluate(MARKS))
        check('— 색은 적지 않는다', not re.search(r'"(color|fill|stroke)": ?"#', read()))

        print('[4. 자료를 고친다]')
        back(page)
        was = page.evaluate(f"() => {HOST}.querySelector('.md-body').innerHTML.length + ':' + [...{HOST}.querySelectorAll('svg path')].map((x) => x.getAttribute('d')).join('').slice(-400)")
        eq(proj, A, 'edit', 'Y=1400@2024Q4')
        check('값이 바뀌면 폼을 연 채로도 미리보기가 따라온다', until(page, lambda: page.evaluate(f"() => {HOST}.querySelector('.md-body').innerHTML.length + ':' + [...{HOST}.querySelectorAll('svg path')].map((x) => x.getAttribute('d')).join('').slice(-400)") != was, 15000))
        check('— 그래프의 모양이 바뀐 것은 아니라 알리지 않는다', '폼을 연 뒤' not in page.locator(PREVIEW).inner_text())

        print('[5. Claude 와 번갈아]')
        page.locator(at('o:title')).fill('내가 적던 제목')
        claude(proj, A, 'graph', 'g_main', '--title', '성장률 · 금리')
        check('Claude 가 바꾼 것을 알리고 적던 것은 남는다', until(page, lambda: 'Claude' in page.locator(PREVIEW).inner_text(), 15000) and page.locator(at('o:title')).input_value() == '내가 적던 제목', page.locator(PREVIEW).inner_text()[:160])
        claude(proj, A, 'delete', 'g_main')
        page.wait_for_timeout(3500)
        there = page.locator(F).is_visible()
        check('Claude 가 그래프를 지워도 적던 폼은 남는다', there and page.locator(at('o:title')).input_value() == '내가 적던 제목', [page.evaluate(TABS), page.evaluate(NOTICE)])
        if there:
            check('— 지워졌다고 알린다', '지워졌' in page.locator(PREVIEW).inner_text() + page.evaluate(NOTICE), [page.locator(PREVIEW).inner_text()[:160], page.evaluate(NOTICE)])
            drawn(page)
            submit(page)
            check('— 저장하면 다시 생긴다', until(page, lambda: '내가 적던 제목' in eq(proj, A, 'show', 'g_main'), 12000) if until(page, lambda: row(page, 'g_main').count() == 1, 12000) else False, [page.evaluate(NOTICE), page.evaluate(INFO)])

        print('[6. 월 자료]')
        page.locator(FILES, has_text='월').dblclick()
        ready(page, '월')
        open_obj(page, 'ORDER', 'SHIP', path='월.equion')
        verb(page, '그래프로 저장')
        drawn(page)
        page.locator(at('a:name')).fill('g_m')
        page.locator(at('s:SHIP:kind')).select_option('bar')
        page.locator(at('o:start')).fill('2023M1')
        drawn(page)
        shown = lambda: [x for x in page.evaluate(TEXTS) if re.fullmatch(r'2023M\d+', x)]   # noqa: E731
        check('달이 차례로 선다', until(page, lambda: len(shown()) >= 6 and shown() == sorted(shown(), key=lambda x: int(x[5:])), 8000), shown())
        submit(page)
        ready(page, 'g_m')
        send_chart(page, '월 그림을 넣을 자리')
        until(page, lambda: len(page.evaluate(MARKS)) == 2, 15000)
        seq = page.evaluate("() => [...[...document.querySelectorAll('#lec-view pre.lec-chart, #lec-view .lec-chart, #lec-view figure, #lec-view svg')].filter((x) => x.textContent.includes('2023M')).at(-1).querySelectorAll('text')].map((t) => t.textContent).filter((x) => /^2023M\\d+$/.test(x))")
        check('— 보고서에서도', len(seq) >= 6 and seq == sorted(seq, key=lambda x: int(x[5:])), seq)

        print('[7. 막히는 때]')
        back(page)
        page.locator('.st-tab', has_text='g_m').last.click()   # g_main 도 'g_m' 이 든다
        ready(page, 'g_m')
        verb(page, '차트 고치기')
        drawn(page)
        page.locator(at('a:series')).fill('ORDER NOPE')
        check('없는 시리즈 — 까닭을 그 칸에', until(page, lambda: 'NOPE' in page.locator(f'{F} [data-field="a:series"]').inner_text(), 6000), page.locator(f'{F} [data-field="a:series"]').inner_text())
        page.locator(at('a:series')).fill('ORDER SHIP')
        until(page, lambda: page.locator(f'{F} .has-err').count() == 0, 6000)
        page.locator(at('o:yrange')).fill('0:')
        check('한쪽만 적은 범위도 된다', until(page, lambda: page.locator(f'{F} .has-err').count() == 0 and page.evaluate(f"() => !document.querySelector('{F} [type=submit]').disabled"), 6000))
        page.locator(at('o:yscale')).select_option('log')
        check('로그 눈금에 0 이면 까닭을 말한다', until(page, lambda: page.locator(f'{F} .eq-chart .eq-err').count() == 1, 6000), page.locator(PREVIEW).inner_text()[:120])
        page.locator(at('o:yscale')).select_option('')
        until(page, lambda: page.locator(f'{F} .eq-chart .eq-err').count() == 0, 6000)
        page.wait_for_timeout(700)
        page.close()

        print('[8. 다음 날, 영어 화면]')
        c = json.loads((config / 'config.json').read_text(encoding='utf-8'))
        c['language'] = 'en'
        stop(server, base / 'none')
        server = None
        (config / 'config.json').write_text(json.dumps(c), encoding='utf-8')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors)
        until(page, lambda: len(page.evaluate(TABS)) > 1, 15000)
        page.locator('.st-tab', has_text='g_main').first.click()
        ready(page, 'g_main')
        verb(page, '차트 고치기')
        check('창을 되살려 이어서 고친다', drawn(page) and page.locator(at('s:R:axis')).input_value() == 'right', page.evaluate(ACTIVE))
        check('— 미리보기의 이름도 영어로', page.locator(f'{F} .eq-preview-title').inner_text() == 'Preview', page.locator(f'{F} .eq-preview-title').inner_text())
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
