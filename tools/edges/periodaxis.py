"""시계열 차트의 가로축 (D261 — 사용자 요청: 2006Q1 을 모두 적으면 글자가 세로로 선다).
- 가로축이 연·분기·월이면 해만 눕혀서, 겹치지 않는 만큼. 짧은 자료는 원래 이름을.
- 자료가 차트 안이든 옆의 CSV 든, 층을 겹치거나 칸을 나눈 차트든 같다. 폭이 바뀌면 다시 고른다. 슬라이드의 좁은 칸에서도.
- 쓴 사람이 축을 정했으면(기울기·값·글자의 식) 그대로. 이름 축과 시간 축(temporal)은 건드리지 않는다.
- [표] 에는 모든 기간이 그대로. 문서는 고치지 않는다."""
import json
import math
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until


def quarters(year, n):
    return [f'{year + i // 4}Q{i % 4 + 1}' for i in range(n)]


def rows(labels):
    return [{'기간': lab, '값': round(100 + i * .7 + 6 * math.sin(i / 3), 2)} for i, lab in enumerate(labels)]


def spec(labels, mark='line', axis=None, kind='ordinal', data=None, **more):
    x = {'field': '기간', 'type': kind, 'sort': None, 'title': None, **({'axis': axis} if axis is not None else {})}
    return {'width': 'container', 'height': 160, 'data': data or {'values': rows(labels)}, 'mark': mark,
            'encoding': {'x': x, 'y': {'field': '값', 'type': 'quantitative', 'scale': {'zero': False}, 'title': None}}, **more}


Q80 = quarters(2006, 80)
MONTHS = [f'{2004 + i // 12}M{i % 12 + 1}' for i in range(240)]
layered = spec(Q80)
MARK, ENC = layered.pop('mark'), layered.pop('encoding')
layered['layer'] = [{'mark': MARK, 'encoding': ENC}, {'mark': {'type': 'rule', 'strokeDash': [4, 3]}, 'transform': [{'filter': {'field': '기간', 'equal': '2020Q1'}}], 'encoding': {'x': ENC['x']}}]
panels = spec([], data={'values': [r | {'나라': c} for c in ('한국', '미국') for r in rows(Q80)]}, mark='line')
panels['encoding']['column'] = {'field': '나라', 'type': 'nominal', 'title': None}
panels['width'] = 260
stacked = {'data': {'values': rows(Q80)}, 'vconcat': [{'width': 600, 'height': 80, 'mark': k, 'encoding': ENC} for k in ('line', 'bar')]}
CHARTS = {
    '분기': spec(Q80), '월 막대': spec(MONTHS, 'bar'), '연': spec([str(1965 + i) for i in range(60)]), '짧은 분기': spec(quarters(2024, 6)),
    'CSV': spec([], data={'url': 'data/분기.csv'}), '층': layered, '나눈 칸': panels, '위아래': stacked, '눕힌 축': spec(Q80, axis={'labelAngle': 0}),
    '기울인 축': spec(quarters(2020, 12), axis={'labelAngle': -45}), '고른 값': spec(Q80, axis={'values': ['2010Q3', '2020Q2'], 'labelAngle': 0}),
    '글자의 식': spec(quarters(2020, 12), axis={'labelExpr': "'기 ' + slice(datum.value, 2, 4)"}), '이름': spec(['서울', '부산', '대구']),
    '시간': spec([f'{2006 + i // 12}-{i % 12 + 1:02d}-01' for i in range(60)], kind='temporal'),
}
NAMES = list(CHARTS)
FENCE = '```'
block = lambda s: f'{FENCE}vega-lite\n{json.dumps(s, ensure_ascii=False)}\n{FENCE}\n'   # noqa: E731
base = Path(tempfile.mkdtemp(prefix='lec-periodaxis-'))
proj = base / '과제'
(proj / 'data').mkdir(parents=True)
(proj / 'data' / '분기.csv').write_text('기간,값\n' + '\n'.join(f"{r['기간']},{r['값']}" for r in rows(Q80)) + '\n', encoding='utf-8')
doc = proj / '차트.md'
doc.write_text('# 시계열\n\n' + '\n'.join(f'그림 {i + 1}. {k}\n\n{block(s)}' for i, (k, s) in enumerate(CHARTS.items())), encoding='utf-8', newline='\n')
(proj / '발표.md').write_text(f'---\nmarp: true\n---\n\n# 두 단\n\n<div class="columns">\n<div>\n\n- 글\n- 글\n\n</div>\n<div>\n\n{block(spec(Q80))}\n</div>\n</div>\n', encoding='utf-8', newline='\n')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'theme': 'report', 'toc_visible': False}), encoding='utf-8')

# 차트마다 가로축의 보이는 이름: 글자 · 세로로 섰거나 기울었는지 · 자리
AXES = """(sel) => [...document.querySelectorAll(sel)].map((pre) => {
  const seen = [...pre.querySelectorAll('.role-axis-label text')].filter((x) => x.textContent && x.getAttribute('opacity') !== '0' && getComputedStyle(x).opacity !== '0');
  const low = seen.filter((x) => /^(1[89]|20)\\d\\d|^기 |^[서부대]/.test(x.textContent));
  const boxes = low.map((x) => { const r = x.getBoundingClientRect(); return [r.left, r.right, Math.round(r.top)]; });
  const hit = boxes.some((a, i) => boxes.some((b, j) => j > i && Math.abs(a[2] - b[2]) < 3 && a[0] < b[1] && b[0] < a[1]));
  return { names: low.map((x) => x.textContent), turned: low.some((x) => /rotate\\((?!0\\))/.test(x.getAttribute('transform') || '')), hit };
})"""
PRE = '#lec-view pre.lec-chart'
errors = []
server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 900})
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        before = doc.read_bytes()
        page.click('#lec-tree .row[data-doc="차트.md"]')
        until(page, f"() => document.querySelectorAll('{PRE} svg').length === {len(CHARTS)}", 40000)
        got = lambda: dict(zip(NAMES, page.evaluate(AXES, PRE)))   # noqa: E731
        now = got()

        print('[해만, 눕혀서]')
        for k in ('분기', '월 막대', '연', 'CSV', '층', '나눈 칸', '위아래', '눕힌 축'):
            a = now[k]
            check(f'{k}: 해만 눕혀서 겹치지 않게', len(a['names']) >= 3 and all(x.isdigit() and len(x) == 4 for x in a['names']) and not a['turned'] and not a['hit'], a)
        check('CSV 의 자료도 차트 안의 것과 같은 눈금', now['CSV']['names'] == now['분기']['names'] == now['층']['names'], [now['CSV'], now['층']])
        check('나눈 칸 · 위아래는 칸마다', len(now['나눈 칸']['names']) == 2 * len(set(now['나눈 칸']['names'])) and len(now['위아래']['names']) == 2 * len(set(now['위아래']['names'])), [now['나눈 칸'], now['위아래']])
        check('짧은 자료는 분기까지', now['짧은 분기']['names'] == quarters(2024, 6) and not now['짧은 분기']['turned'], now['짧은 분기'])

        print('[쓴 사람이 정한 축 · 기간이 아닌 축은 그대로]')
        check('기울인 축', now['기울인 축']['turned'] and '2020Q2' in now['기울인 축']['names'], now['기울인 축'])
        check('고른 값', now['고른 값']['names'] == ['2010Q3', '2020Q2'], now['고른 값'])
        check('글자의 식', now['글자의 식']['names'][:1] == ['기 20'], now['글자의 식'])
        check('이름 축', now['이름']['names'] == ['서울', '부산', '대구'], now['이름'])
        check('시간 축은 라이브러리가 고른 대로', len(now['시간']['names']) >= 3, now['시간'])

        print('[폭이 바뀌면 다시]')
        wide = len(now['분기']['names'])
        page.set_viewport_size({'width': 620, 'height': 900})
        expect(page, '좁으면 더 드문드문', lambda: len(got()['분기']['names']) < wide, lambda: got()['분기'], ms=15000)
        page.wait_for_timeout(600)
        now = got()
        check('— 좁아도 겹치지 않고 눕혀서', all(not now[k]['hit'] and not now[k]['turned'] and now[k]['names'] for k in ('분기', '월 막대', '연', 'CSV', '층', '짧은 분기')), now)
        page.set_viewport_size({'width': 1300, 'height': 900})
        expect(page, '넓히면 처음처럼', lambda: len(got()['분기']['names']) == wide, lambda: got()['분기'], ms=15000)

        print('[자세한 값은 표에서]')
        page.locator(PRE).first.hover()
        page.locator(PRE).first.locator('button', has_text='표').first.click()
        page.locator('.lec-chart-data button', has_text='모두 보기').first.click()
        expect(page, '[표] 에는 분기가 모두', lambda: all(q in page.locator('.lec-chart-data').first.inner_text() for q in ('2006Q1', '2006Q2', '2006Q3')), lambda: page.locator('.lec-chart-data').first.inner_text()[:200])

        print('[슬라이드의 좁은 칸]')
        page.click('#lec-tree .row[data-doc="발표.md"]')
        until(page, "() => document.querySelector('#lec-view .lec-slide pre.lec-chart svg, #lec-view section pre.lec-chart svg')", 20000)
        page.wait_for_timeout(300)
        a = page.evaluate(AXES, PRE)[0]
        check('해만 눕혀서', len(a['names']) >= 2 and all(len(x) == 4 for x in a['names']) and not a['turned'] and not a['hit'], a)
        check('문서는 고치지 않는다', doc.read_bytes() == before)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
