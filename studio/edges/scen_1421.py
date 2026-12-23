"""사람 시나리오 (0.142.1 · D261) — 분기 자료 45년과 월 자료 20년으로 흐름을 읽는 연구원의 하루. 차트의 가로축을 눈으로 따라간다.

1. 분기 시리즈를 연다 — 가로축은 해만 눕혀 있다. 정확한 분기는 옆의 값 표에서 읽는다.
2. 두 축의 그래프에 기준선과 전망 구간을 넣는다 — 층이 겹쳐도 축은 한 벌.
3. 창을 넷으로 나눠 견준다 — 좁은 창에서는 해가 더 드문드문. 하나로 돌아오면 처음처럼.
4. 최근 두 해만 본다 — 표본을 줄이면 분기까지 적힌다. 월 자료도 같다.
5. 차트를 보고서로 보낸다 — 보고서에서도 같은 축. 어두운 화면에서도.
6. Word 로 낼 그림도 같은 축 (Edge 가 있는 PC 에서)."""
import math
import re
import sys
import tempfile
import traceback
from pathlib import Path

from kit import MENU, OUT, eq, load, make, open_file, open_obj, ready, until
from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, menu_click, report, serve, stop

base, proj, config = make('lec-scen1421-', '경기 읽기', settings={'theme': 'default'})
A, B = '분기.equion', '월.equion'
eq(proj, 'new', A, '--example', 'macro_q')
eq(proj, A, 'graph', 'g_two', 'Y', 'R', '--title', '생산과 금리')
eq(proj, A, 'graph', 'g_near', 'Y', '--title', '최근')
eq(proj, A, 'graph', 'g_bar', 'Y', 'CP', '--kind', 'bar', '--start', '2019Q1', '--title', '최근 여섯 해')
rows = ['date,PMI,CPI'] + [f'{2004 + i // 12}-{i % 12 + 1:02d},{50 + 3 * math.sin(i / 5):.2f},{80 + i * .2:.2f}' for i in range(240)]
(base / 'm.csv').write_text('\n'.join(rows), encoding='utf-8')
eq(proj, 'new', B, '--data', str(base / 'm.csv'))
REPORT = proj / '보고서.md'
REPORT.write_text('# 경기 보고서\n\n생산의 흐름을 본다.\n\n## 흐름\n\n여기에 그림을 둔다.\n', encoding='utf-8')
VIEW = '.st-win:not([hidden])'
AXIS = """(sel) => [...document.querySelectorAll(sel)].filter((s) => s.getBoundingClientRect().width > 0).map((svg) => {
  const low = [...svg.querySelectorAll('.role-axis-label text')].filter((x) => /^(19|20)\\d\\d(\\D|$)/.test(x.textContent) && x.getAttribute('opacity') !== '0' && getComputedStyle(x).opacity !== '0');
  const r = low.map((x) => x.getBoundingClientRect());
  return { names: low.map((x) => x.textContent), turned: low.some((x) => /rotate\\((?!0\\))/.test(x.getAttribute('transform') || '')), hit: r.some((a, i) => i && a.left < r[i - 1].right) };
})"""
errors = []
server = None
axis = lambda page, sel=f'{VIEW} .eq-out pre.lec-chart svg': page.evaluate(AXIS, sel)   # noqa: E731
years = lambda a: bool(a['names']) and all(re.fullmatch(r'\d{4}', x) for x in a['names']) and not a['turned'] and not a['hit']   # noqa: E731


def shape(page, label):
    page.locator('.st-tile-btn').click()
    menu_click(page, label)


def drawn(page):
    return until(page, lambda: len(axis(page)) > 0 and all(a['names'] for a in axis(page)), 20000)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1680, 'height': 960})
        page = load(ctx, url, errors)
        page.on('dialog', lambda d: d.accept())

        print('[1. 분기 시리즈]')
        open_file(page, A)
        open_obj(page, 'Y')
        drawn(page)
        first = axis(page)[0]
        check('가로축은 해만, 눕혀서', years(first) and 5 <= len(first['names']) <= 16, first)
        check('— 분기는 값 표에', re.search(r'20\d\dQ[1-4]', page.evaluate(OUT)), page.evaluate(OUT)[:300])

        print('[2. 두 축 · 기준선 · 전망 구간]')
        eq(proj, A, 'graph', 'g_two', '--set', 'R=right', '--line', '2020Q1=충격', '--forecast', '2023Q1')
        open_obj(page, 'g_two')
        drawn(page)
        two = axis(page)
        check('층이 겹쳐도 해의 축은 한 벌', len(two) == 1 and years(two[0]) and len(set(two[0]['names'])) == len(two[0]['names']), two)
        check('— 기준선의 글은 그대로', '충격' in page.locator(f'{VIEW} .eq-out pre.lec-chart').first.inner_text(), '')

        open_obj(page, 'g_bar')
        drawn(page)
        check('묶은 막대도 해마다 하나', axis(page)[0]['names'] == [str(y) for y in range(2019, 2025)] and years(axis(page)[0]), axis(page))

        print('[3. 넷으로 나눈다]')
        shape(page, '넷')
        page.wait_for_timeout(400)
        open_obj(page, 'CP')
        page.set_viewport_size({'width': 1240, 'height': 900})
        expect(page, '좁은 창은 더 드문드문, 겹치지 않는다', lambda: len(axis(page)) >= 1 and all(years(a) for a in axis(page)) and min(len(a['names']) for a in axis(page)) < len(first['names']), lambda: axis(page), ms=20000)
        shape(page, '하나')
        page.set_viewport_size({'width': 1680, 'height': 960})
        open_obj(page, 'Y')
        expect(page, '하나로 돌아오면 처음처럼', lambda: axis(page)[0]['names'] == first['names'], lambda: [axis(page), first], ms=20000)

        print('[4. 짧게 본다 · 월 자료]')
        eq(proj, A, 'graph', 'g_near', '--start', '2023Q1')
        open_obj(page, 'g_near')
        drawn(page)
        near = axis(page)[0]
        check('두 해면 분기까지', near['names'][:2] == ['2023Q1', '2023Q2'] and not near['turned'] and not near['hit'], near)
        open_file(page, B)
        open_obj(page, 'PMI', path=B)
        drawn(page)
        check('월 자료도 해만', years(axis(page)[0]), axis(page))

        print('[5. 보고서로]')
        page.locator('#lec-spaces button', has_text='보고서').first.click()
        page.locator('#lec-tree .row.file', has_text='보고서').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('여기에 그림을')", 10000)
        page.locator('#lec-view p', has_text='여기에 그림을').click()
        page.locator('#lec-spaces button', has_text='분석').first.click()
        ready(page)
        page.locator(f'{VIEW} .eq-panel', has=page.locator('pre.lec-chart')).first.locator('.st-grip').click()
        until(page, MENU, 5000)
        menu_click(page, '현재 줄 아래에')
        expect(page, '보고서에 차트가', lambda: '```vega-lite' in REPORT.read_text(encoding='utf-8'), lambda: REPORT.read_text(encoding='utf-8')[-300:], ms=20000)
        DOC = '#lec-view pre.lec-chart svg'
        expect(page, '— 보고서에서도 해만', lambda: axis(page, DOC) and years(axis(page, DOC)[0]), lambda: axis(page, DOC), ms=20000)
        check('— 문서의 자료에는 달이 그대로', '"2004M2"' in REPORT.read_text(encoding='utf-8'), '')
        page.select_option('#lec-theme', 'dark')
        page.wait_for_timeout(800)
        check('— 어두운 화면에서도', axis(page, DOC) and years(axis(page, DOC)[0]), axis(page, DOC))

        print('[6. Word 로 낼 그림]')
        sys.path.insert(0, str(ROOT / 'skills' / 'lectern-to-docx' / 'scripts'))
        import figure_png  # noqa: E402
        if figure_png.edge() and figure_png.vendor_dir():
            src = re.search(r'```vega-lite\n(.*?)\n```', REPORT.read_text(encoding='utf-8'), re.S).group(1)
            seen = {}
            real = figure_png.shoot
            figure_png.shoot = lambda browser, html, *a: (seen.update(html=html), real(browser, html, *a))[1]
            out = Path(tempfile.mkdtemp(dir=base)) / 'f.png'
            check('그림이 그려진다', figure_png.draw('vega-lite', src, 1000, 420, out), '')
            pg = b.new_page()
            path = base / 'figure.html'
            path.write_text(seen['html'], encoding='utf-8')
            pg.goto(path.as_uri())
            until(pg, "() => document.title === 'done'", 15000)
            check('— 보고서와 같이 해만 눕혀서', len(axis(pg, '#box svg')) == 1 and years(axis(pg, '#box svg')[0]), axis(pg, '#box svg'))
            pg.close()
        else:
            print('  (Edge 가 없어 건너뜀)')
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
