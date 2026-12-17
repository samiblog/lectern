"""큰 슬라이드 (D243): 60장·120장(차트·도해·표·칸이 섞인)이 정한 시간 안에 열리고, 한 장만 고친 뒤 다시 그릴 때 바뀌지 않은 차트·도해는
다시 그리지 않고 쓴다 (doc.js 의 drawnMermaid·drawnCharts). 다시 그린 뒤에도 그림은 모두 있고 자리(줄 범위)는 새 것, 누르면 크게 보기·차트의 도구가 산다.
발표·장 모아 보기도 큰 슬라이드에서 바로 열린다. 시간은 넉넉하게 — 느린 PC 에서도 흔들리지 않게, 느려지면(다시 그리기가 전부 다시 그리면) 걸리게."""
import json
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop

base = Path(tempfile.mkdtemp(prefix='lec-bigdeck-'))
CHART = {"$schema": "https://vega.github.io/schema/vega-lite/v5.json",
         "data": {"values": [{"월": m, "값": v} for m, v in zip("1234567", [3, 5, 4, 6, 7, 5, 8])]},
         "mark": "bar", "encoding": {"x": {"field": "월", "type": "ordinal"}, "y": {"field": "값", "type": "quantitative"}}}
SHOW = """() => Promise.all([import('/static/js/store.js'), import('/static/js/doc.js')]).then(async ([s, d]) => {
  const t = performance.now(); await d.showDoc(s.S.pane, '발표.md', { scrollTop: 0 }); return performance.now() - t; })"""
COUNTS = """() => ({ slides: document.querySelectorAll('#lec-view > .lec-slide-wrap').length,
  mermaid: document.querySelectorAll('#lec-view pre.mermaid.mermaid-ok > svg').length, charts: document.querySelectorAll('#lec-view pre.lec-chart.chart-ok svg').length,
  failed: document.querySelectorAll('#lec-view pre.mermaid:not(.mermaid-ok), #lec-view pre.lec-chart:not(.chart-ok)').length })"""
MARK = "() => { for (const el of document.querySelectorAll('#lec-view pre.mermaid > svg, #lec-view pre.lec-chart > svg')) el.dataset.old = '1'; }"
OLD = "() => [...document.querySelectorAll('#lec-view pre.mermaid > svg, #lec-view pre.lec-chart > svg')].filter((el) => el.dataset.old).length"


def deck(n):
    out = ['---', 'marp: true', 'title: 큰 발표', '---', '', '# 큰 발표', '', '표지']
    for i in range(1, n):
        out += ['', '---', '']
        kind = i % 6
        if kind in (1, 4):
            out += [f'## {i}장 — 차트와 요점', '<!-- layout: two -->', '', '::: a', '```vega-lite', json.dumps(CHART, ensure_ascii=False), '```', ':::',
                    '', '::: b', f'- 요점 하나 {i}', '- 요점 둘', '- 요점 셋', ':::']
        elif kind == 2:
            out += [f'## {i}장 — 흐름', '', '```mermaid', 'flowchart LR', f'  A[시작 {i}] --> B[검토] --> C[결정]', '  B --> D[보류]', '```']
        elif kind == 3:
            out += [f'## {i}장 — 표', '', '| 구분 | 1분기 | 2분기 | 3분기 |', '|---|---:|---:|---:|'] + [f'| 항목 {r} | {r * 3} | {r * 4} | {r * 5} |' for r in range(1, 7)]
        else:
            out += [f'## {i}장 — 글', '<!-- layout: quad -->', ''] + [f'::: {c}\n**{c} 칸**\n\n{i}장의 {c} 칸 글입니다. 숫자 {i * 7}.\n:::\n' for c in 'abcd']
    return '\n'.join(out) + '\n'


# 장 수 → (처음 열기 초, 다시 그리기 ms) 의 넉넉한 한도
LIMITS = {60: (30, 2500), 120: (45, 4000)}

try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'ko'}), encoding='utf-8')
        for n, (open_s, redraw_ms) in LIMITS.items():
            proj = base / f'큰 발표 {n}'
            proj.mkdir()
            doc = proj / '발표.md'
            text = deck(n)
            doc.write_text(text, encoding='utf-8')
            charts = sum(1 for i in range(1, n) if i % 6 in (1, 4))
            diagrams = sum(1 for i in range(1, n) if i % 6 == 2)
            server, url, port = serve(proj, config)
            try:
                print(f'[{n}장 — 차트 {charts} · 도해 {diagrams}]')
                page = b.new_page(viewport={'width': 1500, 'height': 950})
                page.on('pageerror', lambda e: errors.append(str(e)[:300]))
                page.goto(url)
                page.wait_for_selector('#lec-tree .row.file', timeout=20000)
                t0 = time.monotonic()
                page.locator('#lec-tree .row.file[data-doc="발표.md"]').click()
                page.wait_for_function(f"() => document.querySelectorAll('#lec-view > .lec-slide-wrap').length === {n}", timeout=open_s * 1000)
                expect(page, '그림이 모두 그려진다', lambda: page.evaluate(COUNTS)['mermaid'] == diagrams and page.evaluate(COUNTS)['charts'] >= charts,
                       lambda: page.evaluate(COUNTS), ms=open_s * 1000)
                opened = time.monotonic() - t0
                check(f'— {open_s}초 안에 열리고 그려진다 ({opened:.1f}초)', opened < open_s, opened)
                page.wait_for_timeout(1500)

                page.evaluate(MARK)
                times = [page.evaluate(SHOW) for _ in range(2)]
                check(f'같은 글을 다시 그리기 — {redraw_ms}ms 안 ({[round(x) for x in times]})', max(times) < redraw_ms, times)
                old = page.evaluate(OLD)
                check('— 바뀌지 않은 그림은 다시 그리지 않고 쓴다', old == diagrams + charts, (old, diagrams + charts))
                c = page.evaluate(COUNTS)
                check('— 그림이 모두 있다', c['mermaid'] == diagrams and c['charts'] >= charts and not c['failed'], c)

                print('[한 장만 고치고 저장 → 그 장의 그림만 새로]')
                page.evaluate(MARK)
                doc.write_text(text.replace('A[시작 2]', 'A[바뀐 시작 2]').replace('## 3장 — 표', '## 3장 — 바뀐 표'), encoding='utf-8')
                expect(page, '바뀐 글이 화면에', lambda: '바뀐 시작 2' in page.inner_text('#lec-view') and '3장 — 바뀐 표' in page.inner_text('#lec-view'), lambda: '', ms=15000)
                page.wait_for_timeout(800)
                old = page.evaluate(OLD)
                check('— 바뀐 도해 하나만 새로 그렸다', old == diagrams + charts - 1, (old, diagrams + charts - 1))
                second = page.locator('#lec-view > .lec-slide-wrap').nth(2)
                check('— 다시 쓴 그림의 자리(줄 범위)는 새 원문의 것', second.locator('pre.mermaid').get_attribute('data-lines') is not None
                      and int(page.locator('#lec-view > .lec-slide-wrap').nth(8).locator('pre.mermaid').get_attribute('data-lines').split('-')[0]) > int(second.get_attribute('data-lines').split('-')[1]))
                fig = page.locator('#lec-view > .lec-slide-wrap').nth(8).locator('pre.mermaid')
                fig.scroll_into_view_if_needed()
                fig.click()
                check('— 다시 쓴 도해도 누르면 크게 본다', page.locator('#lec-lightbox:not([hidden])').count() == 1)
                page.keyboard.press('Escape')
                chart = page.locator('#lec-view > .lec-slide-wrap').nth(1).locator('pre.lec-chart')
                chart.scroll_into_view_if_needed()
                chart.hover()
                check('— 다시 쓴 차트에도 차트 도구가 하나', chart.locator(':scope > .lec-chart-tools').count() <= 1)

                print('[발표 · 장 모아 보기]')
                t0 = time.monotonic()
                page.keyboard.press('Shift+F5')
                page.wait_for_selector('#lec-present:not([hidden]) .pr-stage .lec-slide')
                page.keyboard.press('End')
                check(f'발표 — 바로 열리고 끝 장으로 ({time.monotonic() - t0:.1f}초)', time.monotonic() - t0 < 5 and f'{n} / {n}' in page.inner_text('#lec-present .pr-count'), page.inner_text('#lec-present .pr-count'))
                page.keyboard.press('g')
                page.wait_for_selector('#lec-present .pr-grid:not([hidden]) .pr-thumb')
                check(f'— 발표 중 G 모아 보기에 {n}장', page.locator('#lec-present .pr-thumb').count() == n)
                page.keyboard.press('Escape')
                page.keyboard.press('Escape')
                t0 = time.monotonic()
                page.keyboard.press('Control+Shift+g')
                page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb')
                took = time.monotonic() - t0
                check(f'장 모아 보기 — {n}장이 5초 안에 ({took:.1f}초)', took < 5 and page.locator('.so-thumb').count() == n, took)
                page.keyboard.press('Escape')
                page.close()
            finally:
                stop(server, base / f'gone-{n}')   # 폴더는 끝에 한 번에 지운다
        check('화면 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    import shutil
    shutil.rmtree(base, ignore_errors=True)
report()
