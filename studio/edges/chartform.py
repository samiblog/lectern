"""차트 고치기 (S7) — 차트를 보면서 고치는 폼: 한 줄에 놓는 칸 · 바꿔 끼우는 미리보기 · 틀린 값 · 저장 · 밖에서 바뀐 그래프 · 새 이름 · 좁은 폭 · 스타일."""
import re
import traceback

from kit import ACTIVE, FILES, INFO, LOG, NOTICE, TABS, claude, eq, example, load, make, open_obj, ready, row, submit, verb
from playwright.sync_api import sync_playwright

from harness import check, fails, menu_click, report, serve, stop, until

base, proj, config = make('lec-stchart-')
A = example(proj, extra=(['graph', 'g_y', 'Y', 'CP', 'R'], ['graph', 'g_z', 'P', 'CPI']))
(proj / '보고서.md').write_text('# 보고서\n\n글.\n', encoding='utf-8')
errors = []
server = None

F = '.st-win:not([hidden]) .eq-form'
HOST = f"document.querySelector('{F} .eq-chart-host')"
# 지금 보이는 차트: [개수, 그려졌나, 흐린가, 캡션]
SEEN = f"""() => {{ const h = {HOST}; if (!h) return null; const now = [...h.children].filter((x) => !x.classList.contains('eq-chart-next'));
  return [now.length, !!now[0]?.querySelector('svg, canvas'), h.classList.contains('old'), now[0]?.textContent.match(/그림 1\\. \\S+/)?.[0] || '', h.children.length]; }}"""
AXES = f"() => {{ const s = {HOST}?.querySelector('.md-body:not(.eq-chart-next)'); return s ? [...s.querySelectorAll('svg text')].map((t) => t.textContent).filter((x) => /%|보통|지수|단위/.test(x)) : []; }}"
ROWS = f"() => [...document.querySelectorAll('{F} .eq-row')].map((r) => [r.querySelector('.eq-row-title').textContent, r.classList.contains('head')])"
BAD = f"() => document.querySelector('{F} .eq-chart .eq-err')?.textContent || ''"
READY = f"() => !document.querySelector('{F} [type=submit]').disabled"
SUBMIT = f"() => document.querySelector('{F} [type=submit]').textContent"


def at(name: str) -> str:
    return f'{F} [name="{name}"]'


def drawn(page, ms: int = 12000) -> bool:
    """미리보기가 다 그려졌다 — 그리는 중인 것이 없다"""
    return until(page, lambda: (page.evaluate(SEEN) or [0, False, False, '', 9])[:2] == [1, True] and page.evaluate(SEEN)[4] == 1, ms)


def graph(name: str) -> str:
    return eq(proj, A, 'show', name)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1600, 'height': 950})
        page = load(ctx, url, errors)
        page.set_default_timeout(8000)
        page.locator(FILES, has_text='소비').dblclick()
        ready(page, '소비')

        print('[1. 연다]')
        open_obj(page, 'g_y')
        kept = (proj / A).read_bytes()
        verb(page, '차트 고치기')
        check('지금 모양의 차트가 칸들 옆에', drawn(page) and page.evaluate(f"() => {HOST}.getBoundingClientRect().left > document.querySelector('{at('a:name')}'.replaceAll('\"', \"'\")).getBoundingClientRect().right") is True, page.evaluate(SEEN))
        check('시리즈마다 한 줄, 칸 이름은 첫 줄에만', page.evaluate(ROWS) == [['Y', True], ['CP', False], ['R', False], ['왼쪽 축', True]], page.evaluate(ROWS))
        check('— 읽어 주는 이름은 줄마다', page.locator(f'{F} [role=group][aria-label=CP]').get_by_label('축').count() == 1)
        head = page.evaluate(f"() => {{ const h = document.querySelector('.st-win:not([hidden]) .st-win-head').getBoundingClientRect(); return document.querySelector('{F}').getBoundingClientRect().top - h.bottom; }}")
        check('폼의 제목이 창 머리에 가리지 않는다', head >= -1, head)

        print('[2. 고치면 차트가 따라온다]')
        page.evaluate(f"""() => {{ window.__min = 9; const t = setInterval(() => {{ const h = {HOST}; if (!h) return; window.__min = Math.min(window.__min, [...h.children].filter((x) => !x.classList.contains('eq-chart-next') && x.querySelector('svg, canvas')).length); }}, 15); window.__stop = () => clearInterval(t); }}""")
        page.locator(at('o:transform')).select_option('yoy')
        until(page, lambda: any('%' in x for x in page.evaluate(AXES)), 8000)
        page.locator(at('s:R:axis')).focus()
        page.locator(at('s:R:axis')).select_option('right')
        check('오른쪽 축을 고르면 그 축의 칸이 나온다', until(page, lambda: ['오른쪽 축', False] in page.evaluate(ROWS), 6000), page.evaluate(ROWS))
        check('— 초점은 고르던 칸에', page.evaluate("() => document.activeElement.name") == 's:R:axis', page.evaluate("() => [document.activeElement.tagName, document.activeElement.name]"))
        page.locator(at('s:R:transform')).select_option('level')
        drawn(page)
        page.evaluate("() => window.__stop()")
        check('바뀌는 동안 차트가 사라진 때가 없다', page.evaluate('() => window.__min') == 1, page.evaluate('() => window.__min'))
        check('파일은 그대로', (proj / A).read_bytes() == kept)

        print('[3. 틀린 값 · 빠르게 여러 번]')
        page.locator(at('o:yrange')).fill('10:-5')
        check('까닭이 차트 위에, 마지막 차트는 흐리게', until(page, lambda: page.evaluate(BAD) != '', 6000) and page.evaluate(SEEN)[:3] == [1, True, True], [page.evaluate(BAD), page.evaluate(SEEN)])
        check('— 저장은 막힌다', page.evaluate(READY) is False)
        check('— 그 까닭이 창 머리에 가리지 않는다', page.evaluate(f"() => {{ const h = document.querySelector('.st-win:not([hidden]) .st-win-head').getBoundingClientRect(); return document.querySelector('{F} .eq-chart .eq-err').getBoundingClientRect().top >= h.bottom - 1; }}"))
        page.locator(at('o:yrange')).fill('')
        check('— 고치면 돌아온다', until(page, lambda: page.evaluate(BAD) == '' and page.evaluate(SEEN)[2] is False, 6000) and page.evaluate(READY))
        for v in ('bar', 'area', 'line', ''):
            page.locator(at('o:kind')).select_option(v)
        check('빠르게 바꿔도 마지막 것 하나만', drawn(page) and page.locator(at('o:kind')).input_value() == '', page.evaluate(SEEN))
        page.locator(at('o:title')).type('성장률과 금리', delay=25)
        check('제목을 적으면 캡션이', until(page, lambda: '성장률과' in page.evaluate(SEEN)[3], 6000) and page.locator(at('o:title')).input_value() == '성장률과 금리', page.evaluate(SEEN))

        print('[4. 저장]')
        submit(page)
        check('저장하면 파일에', until(page, lambda: '고쳤습니다' in page.evaluate(INFO), 10000) and '성장률과 금리' in graph('g_y'), page.evaluate(INFO))
        check('— 기록에 같은 일을 하는 한 줄', until(page, lambda: any('--set' in x and '--transform yoy' in x for x in page.evaluate(LOG)), 5000), page.evaluate(LOG))
        drawn(page)
        check('— 내가 고친 것을 그사이 바뀌었다고 하지 않는다', '폼을 연 뒤' not in page.locator(f'{F} .eq-chart').inner_text() and page.locator(f'{F} .eq-chart .eq-button-row').count() == 0, page.locator(f'{F} .eq-chart').inner_text()[:200])
        check('— 아래의 결과도 새 차트', until(page, lambda: '성장률과 금리' in page.locator('.st-win:not([hidden]) .eq-out').inner_text(), 6000))
        page.locator(at('o:legend')).select_option('top')
        drawn(page)
        submit(page)
        check('이어서 또 저장', until(page, lambda: any('--legend top' in x for x in page.evaluate(LOG)), 10000) and page.evaluate(NOTICE) == '', page.evaluate(NOTICE))

        print('[5. Claude 가 같은 그래프를 고쳤다]')
        page.locator(at('o:title')).fill('적던 제목')
        claude(proj, A, 'graph', 'g_y', '--title', '성장률')
        check('누가 무엇을 했는지, 적던 것은 그대로', until(page, lambda: '폼을 연 뒤' in page.locator(f'{F} .eq-chart').inner_text(), 15000) and 'Claude' in page.locator(f'{F} .eq-chart').inner_text() and page.locator(at('o:title')).input_value() == '적던 제목',
              page.locator(f'{F} .eq-chart').inner_text()[:200])
        page.locator(f'{F} .eq-chart button', has_text='지금 모양으로 다시 열기').click()
        check('— 다시 열면 Claude 의 모양', until(page, lambda: page.locator(at('o:title')).input_value() == '성장률', 8000) and drawn(page) and '폼을 연 뒤' not in page.locator(f'{F} .eq-chart').inner_text())
        page.locator(at('o:title')).fill('내 제목')
        claude(proj, A, 'graph', 'g_y', '--title', 'Claude 제목')
        submit(page)   # 알림이 오기 전에 바로 누른다
        page.wait_for_timeout(1500)
        now = graph('g_y')
        check('알리기 전에는 덮지 않는다', 'Claude 제목' in now or '폼을 연 뒤' in page.locator(f'{F} .eq-chart').inner_text(), now[:200])
        until(page, lambda: '폼을 연 뒤' in page.locator(f'{F} .eq-chart').inner_text(), 12000)
        if page.locator('.st-win:not([hidden]) .eq-notice button', has_text='다시 읽기').is_visible():
            page.locator('.st-win:not([hidden]) .eq-notice button', has_text='다시 읽기').click()
            page.wait_for_timeout(1200)
        drawn(page)
        submit(page)
        check('— 알린 뒤에 저장하면 내 것으로', until(page, lambda: '내 제목' in graph('g_y'), 10000), page.evaluate(NOTICE))

        print('[6. 이름]')
        page.locator(at('a:name')).fill('CP')
        check('시리즈의 이름은 안 된다', until(page, lambda: page.locator(f'{F} [data-field="a:name"].has-err').count() == 1, 6000) and page.evaluate(READY) is False)
        page.locator(at('a:name')).fill('g_z')
        check('있는 그래프의 이름이면 바꾼다고 말한다', until(page, lambda: '있는 그래프 g_z' in page.evaluate(SUBMIT), 6000), page.evaluate(SUBMIT))
        page.locator(at('a:name')).fill('g_new')
        until(page, lambda: '새 그래프 g_new' in page.evaluate(SUBMIT), 6000)
        submit(page)
        check('새 이름이면 새 그래프의 창으로', ready(page, 'g_new') and 'g_y' in page.evaluate(TABS) and '내 제목' in graph('g_y'), page.evaluate(TABS))

        print('[7. 시리즈에서 · 닫았다 다시]')
        open_obj(page, 'I', 'G')
        verb(page, '그래프로 저장')
        check('고른 시리즈로 새 그래프의 폼', drawn(page) and page.locator(at('a:series')).input_value() == 'I G', page.evaluate(SEEN))
        page.locator(f'{F} [data-act=close-form]').click()
        verb(page, '그래프로 저장')
        check('— 닫았다 열어도 차트가 그려진다', drawn(page), page.evaluate(SEEN))
        page.keyboard.press('Escape')

        print('[8. 좁은 폭 · 스타일]')
        page.locator('.st-tab', has_text='g_new').click()
        ready(page, 'g_new')
        verb(page, '차트 고치기')
        drawn(page)
        page.keyboard.press('Shift+F9')
        page.wait_for_timeout(600)
        check('나란히 볼 때는 차트가 칸들 위에', page.evaluate(f"() => {HOST}.getBoundingClientRect().bottom <= document.querySelector('{F} .eq-form-body').getBoundingClientRect().top + 1"))
        page.keyboard.press('Shift+F9')
        page.wait_for_timeout(400)
        page.evaluate(f"() => {{ {HOST}.querySelector('.md-body').dataset.old = '1'; }}")
        page.locator('#lec-theme').select_option('dark')
        check('스타일을 바꾸면 미리보기도 다시 그린다', until(page, lambda: page.evaluate(f"() => !{HOST}.querySelector('[data-old]')"), 8000) and drawn(page), page.evaluate(SEEN))
        check('화면의 오류 없음', not errors, errors)
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
report()
