"""0.125.0 사람 시나리오 — 분기 보고 슬라이드를 AI 와 다듬는 오후 (슬라이드 보기와 차트 자리 D240). AI 도구가 하는 일은 파일을 고쳐 흉내 낸다.

1. 노트북(1366×800)에서 터미널을 오른쪽에 열어 둔 채 AI 가 만든 분기 보고 슬라이드를 연다 — 상태줄의 '화면 N%' 가 강조되어 있다 (장이 작다).
2. 화면 N% 를 누른다 — 터미널 감추기·사이드바 숨기기·새 창·발표가 나오고 목차는 없다 (터미널이 그 자리). 터미널을 감추면 장이 커지고
   셸은 그대로 — 다시 열면 N% 가 돌아온다.
3. 점검이 '차트가 납작합니다'(네 칸에 소제목·글과 함께 둔 차트)와 '범례가 그림의 …%'(세 칸의 열두 항목 원 차트)를 알린다.
   목록에서 그 장으로 가고, 목록을 터미널에 붙여 넣는다 — 요청 글에 새 점검 글과 작성 안내의 경로.
4. AI 가 안내대로 고친다 — 네 칸의 차트를 two-left 의 큰 칸으로·글은 옆 칸으로, 원 차트는 막대로 (파일을 고쳐 흉내). 점검이 사라진다.
5. 사람이 차트와 글이 함께 있는 칸에 줄을 여섯 더한다 — 글은 88% 까지만 줄고 차트는 납작해지지 않는다 (둘이 나눠 진다. 예전에는 글은 그대로이고
   차트를 글 뒤에 남은 높이로 그렸다). Ctrl+Z 로 되돌린다.
6. Ctrl+M 으로 '차트 한 장' 템플릿(차트 분류의 4 — 0.129 부터)을 골라 결론 장을 더하고 제목과 결론을 쓴다 — 점검 없이 차트가 칸을 채운다.
7. 큰 모니터(1900px) — 터미널과 사이드바를 감추면 문서 폭이 장을 막는다: 메뉴의 '문서 폭 가득' 으로 장이 커진다.
8. md 보고서를 열어 보니 본문도 넓다 (같은 설정) — 툴바에서 100% 로 되돌리면 슬라이드도 처음 틀로.
9. 다시 '폭 가득' 으로 둔 채 다시 불러온다 (F5) — 설정이 남아 장의 크기가 그대로.
10. 메뉴의 '발표' 로 지금 장부터 발표하고 Esc 로 돌아온다.
11. 영어 화면 — 'Screen N%', 'Hide sidebar', 점검의 'The chart is flat'.
12. 원격 모드(밖의 브라우저) — 메뉴에 '새 창으로 옮기기' 가 없다 (집 PC 에 창을 띄우지 않게). 발표는 있다."""
import json
import re
import shutil
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, check, expect, fails, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen125-'))
proj = base / '분기 보고'
proj.mkdir(parents=True)
F = '```'
REGIONS = ['서울특별시', '부산광역시', '대구광역시', '인천광역시', '광주광역시', '대전광역시', '울산광역시', '세종특별자치시', '경기도', '강원특별자치도', '충청북도', '충청남도']
BARS = json.dumps({'width': 'container', 'data': {'values': [{'월': f'{m}월', '매출': v} for m, v in zip(range(7, 10), (120, 131, 142))]}, 'mark': 'bar',
                   'encoding': {'x': {'field': '월', 'type': 'ordinal', 'title': None, 'sort': None, 'axis': {'labelAngle': 0}}, 'y': {'field': '매출', 'type': 'quantitative', 'title': '억 원'}}},
                  ensure_ascii=False)
PIE = json.dumps({'width': 'container', 'data': {'values': [{'지역': n, '매출': i + 3} for i, n in enumerate(REGIONS)]}, 'mark': 'arc',
                  'encoding': {'theta': {'field': '매출', 'type': 'quantitative'}, 'color': {'field': '지역', 'type': 'nominal'}}}, ensure_ascii=False)
REGION_BARS = json.dumps({'width': 'container', 'data': {'values': [{'지역': n, '매출': i + 3} for i, n in enumerate(REGIONS)]}, 'mark': 'bar',
                          'encoding': {'x': {'field': '지역', 'type': 'nominal', 'title': None, 'sort': '-y', 'axis': {'labelAngle': 0}}, 'y': {'field': '매출', 'type': 'quantitative', 'title': None}}},
                         ensure_ascii=False)
short = lambda n, w='고객이 늘었다': '\n'.join(f'- {w} ({i + 1})' for i in range(n))
COVER = '---\nmarp: true\n---\n\n# 3분기 보고\n\n'
QUAD = (f'---\n\n<!-- layout: quad -->\n\n## 매출은 석 달 내리 늘었다\n\n::: a\n### 매출 추이\n- 3분기 매출은 12% 늘었다\n- 수출이 늘었다\n- 국내는 그대로다\n\n'
        f'{F}vega-lite\n{BARS}\n{F}\n:::\n\n::: b\n수출 비중 38%\n:::\n\n::: c\n신규 고객 1,200곳\n:::\n\n::: d\n재고 회전 41일\n:::\n\n')
THREE = f'---\n\n<!-- layout: three -->\n\n## 지역별로 고르게 늘었다\n\n::: a\n{F}vega-lite\n{PIE}\n{F}\n:::\n\n::: b\n수도권이 절반\n:::\n\n::: c\n지방은 회복 중\n:::\n\n'
TWO = f'---\n\n<!-- layout: two -->\n\n## 고객이 늘었다\n\n::: a\n{short(4)}\n\n{F}vega-lite\n{BARS}\n{F}\n:::\n\n::: b\n{short(3, "다음 분기 계획")}\n:::\n'
FIXED_QUAD = (f'---\n\n<!-- layout: two-left -->\n\n## 매출은 석 달 내리 늘었다\n\n::: a\n{F}vega-lite\n{BARS}\n{F}\n:::\n\n'
              '::: b card\n### 매출 추이\n- 3분기 매출은 12% 늘었다\n- 수출이 늘었다\n- 국내는 그대로다\n- 수출 비중 38%\n- 신규 고객 1,200곳\n:::\n\n')
FIXED_THREE = f'---\n\n<!-- layout: two-left -->\n\n## 지역별로 고르게 늘었다\n\n::: a\n{F}vega-lite\n{REGION_BARS}\n{F}\n:::\n\n::: b card\n- 수도권이 절반\n- 지방은 회복 중\n:::\n\n'
DECK = proj / '분기보고.md'
DECK.write_text(COVER + QUAD + THREE + TWO, encoding='utf-8', newline='\n')
(proj / '보고서.md').write_text('# 3분기 보고서\n\n매출이 늘었다. 수출이 늘었고 신규 고객이 이어졌다.\n', encoding='utf-8', newline='\n')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko'}), encoding='utf-8')
server, url, port = serve(proj, config)
extra = []
OPEN = "(path) => import('/static/js/store.js').then(({ emit }) => emit('open', { type: 'doc', path, force: true }))"
SCALE = "() => Math.round(parseFloat(document.querySelector('#lec-view').style.getPropertyValue('--slide-scale')) * 100)"
CHIP = "() => { const b = document.querySelector('#lec-st-zoom'); return { hidden: b.hidden, text: b.textContent, warn: b.classList.contains('warn') }; }"
ISSUES = "(i) => JSON.parse(document.querySelectorAll('#lec-view > .lec-slide-wrap')[i]?.dataset.issues || '[]').map((x) => x.text)"
FITTED = "(i) => JSON.parse(document.querySelectorAll('#lec-view > .lec-slide-wrap')[i]?.dataset.fitted || '[]').map((x) => x.text)"
CHART_H = """(i) => { const s = document.querySelectorAll('#lec-view .lec-slide')[i]; const k = s.getBoundingClientRect().width / s.offsetWidth || 1;
  return Math.round(s.querySelector('pre.lec-chart > svg').getBoundingClientRect().height / k); }"""
LI_PT = "(i) => { const li = document.querySelectorAll('#lec-view .lec-slide')[i].querySelector('.lec-cell[data-cell=a] li'); return Math.round(parseFloat(getComputedStyle(li).fontSize) * 0.75 * 10) / 10; }"
DRAWN = "() => document.querySelectorAll('#lec-view pre.lec-chart').length > 0 && [...document.querySelectorAll('#lec-view pre.lec-chart')].every((p) => p.querySelector(':scope > svg'))"
others = []   # 영어·원격 서버 (끝에 함께 멈춘다)


def open_deck(page, path='분기보고.md'):
    page.evaluate(OPEN, path)
    page.wait_for_function("(n) => document.querySelector('#lec-st-path')?.textContent.includes(n) && document.querySelector('#lec-view .lec-slide')", arg=path, timeout=20000)
    until(page, DRAWN, 20000)
    page.wait_for_timeout(1200)   # 넘침 맞춤이 차트를 다시 그려 달라고 했으면 그 뒤까지


def zoom_menu(page):
    page.locator('#lec-st-zoom').click()
    page.wait_for_timeout(150)
    return page.locator('#lec-menu').inner_text()


def pick(page, label):
    page.locator('#lec-menu button', has_text=label).first.click()
    page.wait_for_timeout(350)


def follows(page, name, before=None, smaller=False, word='화면'):
    until(page, f"() => document.querySelector('#lec-st-zoom').textContent === `{word} ${{({SCALE})()}}%`", 4000)
    n = page.evaluate(SCALE)
    ok = page.evaluate(CHIP)['text'] == f'{word} {n}%' and (before is None or (n < before if smaller else n > before))
    check(name, ok, (page.evaluate(CHIP), n, before))
    return n


def run():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1366, 'height': 800})
        page.on('pageerror', lambda e: extra.append(str(e)[:200]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row')
        root = lambda cls: page.evaluate(f"document.documentElement.classList.contains('{cls}')")
        src = lambda: DECK.read_text(encoding='utf-8')

        print('[1. 노트북 — 터미널을 오른쪽에 연 채 슬라이드를 연다]')
        page.locator('#lec-btn-term').click()
        until(page, "() => document.documentElement.classList.contains('term-on') && document.querySelectorAll('#lec-term-tabs .term-tab').length > 0", 10000)
        check('터미널이 오른쪽에 (노트북 가로 화면)', not root('term-bottom'))
        open_deck(page)
        n0 = follows(page, '상태줄에 화면 N% — 실제 배율과 같다')
        check('장이 작아 강조된다 (60% 아래)', n0 < 60 and page.evaluate(CHIP)['warn'], (n0, page.evaluate(CHIP)))

        print('[2. 화면 N% 를 누른다 — 터미널 감추기, 다시 열기]')
        m = zoom_menu(page)
        check('터미널 감추기·사이드바 숨기기·새 창·발표', all(x in m for x in ('터미널 감추기', '사이드바 숨기기', '새 창으로 옮기기', '발표')), m)
        check('목차는 터미널이 그 자리라 메뉴에 없다', '목차 숨기기' not in m, m)
        tabs = page.evaluate("document.querySelectorAll('#lec-term-tabs .term-tab').length")
        pick(page, '터미널 감추기')
        check('터미널 칸이 닫힌다', not root('term-on'))
        n1 = follows(page, '— 장이 커진다', n0)
        check('— 셸은 그대로 (터미널 탭이 남는다)', page.evaluate("document.querySelectorAll('#lec-term-tabs .term-tab').length") == tabs, tabs)
        page.locator('#lec-btn-term').click()
        until(page, "() => document.documentElement.classList.contains('term-on')", 6000)
        page.wait_for_timeout(400)
        follows(page, '터미널을 다시 열면 N% 가 돌아온다', n1, smaller=True)
        check('— 같은 셸 (탭 수 그대로, 새 셸 알림 없음)', page.evaluate("document.querySelectorAll('#lec-term-tabs .term-tab').length") == tabs)

        print('[3. 점검 — 납작한 차트와 그림을 먹는 범례]')
        check('네 칸에 소제목·글과 함께 둔 차트는 납작하다고', any('차트가 납작합니다' in x for x in page.evaluate(ISSUES, 1)), page.evaluate(ISSUES, 1))
        check('세 칸의 열두 항목 원 차트는 범례가 그림을 먹는다고', any('범례가 그림의' in x for x in page.evaluate(ISSUES, 2)), page.evaluate(ISSUES, 2))
        check('차트와 글이 알맞은 두 칸 장은 조용하다', not page.evaluate(ISSUES, 3), page.evaluate(ISSUES, 3))
        check('상태줄은 점검 2장', '점검 2장' in page.locator('#lec-st-check').inner_text(), page.locator('#lec-st-check').inner_text())
        page.evaluate("import('/static/js/store.js').then(({ on }) => on('term-paste', (t) => { window.__pasted = t; }))")
        page.locator('#lec-st-check').click()
        page.wait_for_timeout(200)
        page.locator('#lec-menu button', has_text='범례가 그림의').first.click()
        page.wait_for_timeout(600)
        seen = page.evaluate("""() => { const box = document.querySelector('#lec-content').getBoundingClientRect();
          const r = document.querySelectorAll('#lec-view > .lec-slide-wrap')[2].querySelector('.lec-slide-frame').getBoundingClientRect();
          return [Math.round(r.top - box.top), Math.round(box.bottom - r.bottom)]; }""")
        check('목록에서 고르면 그 장이 화면 안에 다 보인다', seen[0] >= -1 and seen[1] >= -1, seen)
        page.locator('#lec-st-check').click()
        page.wait_for_timeout(200)
        pick(page, '목록을 터미널에 붙여 넣기')
        pasted = page.evaluate('window.__pasted || ""')
        check('터미널로 가는 요청 글에 새 점검 글', '차트가 납작합니다' in pasted and '범례가 그림의' in pasted and '분기보고.md' in pasted, pasted[:300])
        check('— 작성 안내의 경로도 (AI 가 차트 자리 표를 읽게)', re.search(r'작성 안내: .*slides\.md', pasted) is not None, pasted[-200:])

        print('[4. AI 가 안내대로 고친다 (파일을 고쳐 흉내)]')
        DECK.write_text(COVER + FIXED_QUAD + FIXED_THREE + TWO, encoding='utf-8', newline='\n')
        expect(page, '바뀐 파일을 다시 그리고 점검이 사라진다', "() => document.querySelector('#lec-st-check').hidden || !document.querySelector('#lec-st-check').textContent.includes('점검')",
               lambda: page.locator('#lec-st-check').inner_text(), ms=15000)
        until(page, DRAWN, 15000)
        page.wait_for_timeout(1200)
        hs = [page.evaluate(CHART_H, i) for i in (1, 2)]
        check('큰 칸으로 옮긴 차트는 높다 (300px 넘게)', all(h > 300 for h in hs), hs)

        print('[5. 사람이 차트와 글이 함께 있는 칸에 줄을 더한다]')
        before_h = page.evaluate(CHART_H, 3)
        for k in range(6):
            page.locator('#lec-view .lec-slide-wrap').nth(3).locator('.lec-cell[data-cell=a] li').last.click()
            page.wait_for_timeout(250)
            page.keyboard.press('Shift+Enter')
            page.wait_for_timeout(400)
            page.keyboard.type(f'회의에서 더한 근거 {k + 1}')
            page.keyboard.press('Enter')
            page.wait_for_timeout(600)
            page.keyboard.press('Escape')
            page.wait_for_timeout(400)
        check('원문에 여섯 줄이 더해졌다', len(re.findall(r'^- 회의에서 더한 근거', src(), re.M)) == 6, src()[-500:])
        until(page, DRAWN, 15000)
        page.wait_for_timeout(1500)
        h = page.evaluate(CHART_H, 3)
        pt = page.evaluate(LI_PT, 3)
        check('차트가 납작해지지 않는다 — 165px 넘게 (150px 아래면 점검)', 165 <= h <= before_h, (h, before_h))
        check('— 글은 88% (16pt 남짓) 까지만 준다 — 바닥 14pt 로 떨어지지 않는다', 15.5 <= pt < 18, pt)
        check('— 넘침·점검이 없고 줄인 것은 알림으로만', not page.evaluate(ISSUES, 3) and any('줄였습니다' in x for x in page.evaluate(FITTED, 3)),
              (page.evaluate(ISSUES, 3), page.evaluate(FITTED, 3)))
        for _ in range(6):
            page.keyboard.press('Control+z')
            page.wait_for_timeout(500)
        until(page, DRAWN, 15000)
        page.wait_for_timeout(1500)
        check('Ctrl+Z 여섯 번 — 원문에서 여섯 줄이 빠졌다', '회의에서 더한 근거' not in src(), src()[-400:])
        check('— 차트는 다시 남은 높이를 다 쓰고 글은 18pt', page.evaluate(CHART_H, 3) >= before_h - 4 and page.evaluate(LI_PT, 3) == 18,
              (page.evaluate(CHART_H, 3), before_h, page.evaluate(LI_PT, 3)))

        print('[6. Ctrl+M — 차트 한 장 템플릿으로 결론 장]')
        page.locator('#lec-view .lec-slide-wrap').nth(3).locator('h2').click()
        page.wait_for_timeout(300)
        page.keyboard.press('Escape')
        page.keyboard.press('Control+m')
        page.wait_for_selector('#lec-gallery-list .lec-tpl', timeout=6000)
        page.locator('#lec-gallery-groups li', has_text='차트').first.click()   # 분류 (D247)
        page.wait_for_timeout(300)
        page.locator('#lec-gallery-find').focus()
        names = [x.strip() for x in page.locator('.lec-tpl-name').all_inner_texts()]
        check('차트 분류에 큰 차트와 요점 · 차트 한 장', '3 큰 차트와 요점' in names and '4 차트 한 장' in names, names)
        page.keyboard.press('4')
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=6000)
        page.keyboard.press('Control+a')
        page.keyboard.type('4분기에도 늘 것이다')
        page.keyboard.press('Enter')
        page.wait_for_timeout(900)
        page.keyboard.press('Escape')
        check('결론 장이 원문 끝에 — 제목을 썼다', '## 4분기에도 늘 것이다' in src() and '<!-- rows: auto 1fr auto -->' in src(), src()[-700:])
        page.locator('#lec-view .lec-slide-wrap').nth(4).locator('.lec-cell[data-cell=b] p').click()
        page.wait_for_timeout(250)
        page.keyboard.press('F2')
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=4000)
        page.keyboard.press('Control+a')
        page.keyboard.type('재고를 늘린다')
        page.keyboard.press('Enter')
        page.wait_for_timeout(900)
        page.keyboard.press('Escape')
        check('— 한 줄 결론을 썼다', '재고를 늘린다' in src() and '한 줄 결론을 씁니다' not in src(), src()[-300:])
        until(page, DRAWN, 15000)
        page.wait_for_timeout(1200)
        check('— 결론 장은 점검이 없고 차트가 칸을 채운다', not page.evaluate(ISSUES, 4) and page.evaluate(CHART_H, 4) > 300,
              (page.evaluate(ISSUES, 4), page.evaluate(CHART_H, 4)))

        print('[7. 큰 모니터 — 문서 폭 가득]')
        page.set_viewport_size({'width': 1900, 'height': 1000})
        page.wait_for_timeout(500)
        m = zoom_menu(page)
        pick(page, '터미널 감추기')
        zoom_menu(page)
        pick(page, '사이드바 숨기기')
        n2 = follows(page, '터미널·사이드바를 감추니 장이 커진다')
        m = zoom_menu(page)
        check('문서 폭이 장을 막아 문서 폭 가득이 나온다', '문서 폭 가득' in m, m)
        pick(page, '문서 폭 가득')
        n3 = follows(page, '— 장이 칸 폭만큼 커진다', n2)
        page.wait_for_timeout(500)   # 설정 저장

        print('[8. md 보고서도 넓다 — 툴바에서 100% 로]')
        page.evaluate(OPEN, '보고서.md')
        page.wait_for_function("() => document.querySelector('#lec-st-path')?.textContent.includes('보고서.md') && !document.querySelector('#lec-view .lec-slide')", timeout=10000)
        wide = page.evaluate("document.querySelector('#lec-view').offsetWidth")
        check('같은 설정이라 md 본문도 넓다', wide > 1300 and page.evaluate(CHIP)['hidden'], wide)
        page.locator('#lec-width-reset').click()
        page.wait_for_timeout(400)
        check('툴바의 폭 가득을 누르면 100%', '폭 100%' in page.locator('#lec-width-reset').inner_text() and page.evaluate("document.querySelector('#lec-view').offsetWidth") < wide)
        open_deck(page)
        follows(page, '슬라이드도 처음 틀로 돌아온다', n3, smaller=True)
        check('— 넓은 모니터의 100% 틀 (1060px × 글자 크기)', page.evaluate(SCALE) == n2, (page.evaluate(SCALE), n2))

        print('[9. 폭 가득으로 둔 채 다시 불러온다]')
        zoom_menu(page)
        pick(page, '문서 폭 가득')
        n4 = follows(page, '다시 폭 가득', n2)
        page.wait_for_timeout(600)
        page.reload()
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=20000)
        open_deck(page)
        check('다시 불러와도 장의 크기가 그대로 (설정이 남는다)', abs(page.evaluate(SCALE) - n4) <= 1 and '폭 가득' in page.locator('#lec-width-reset').inner_text(),
              (page.evaluate(SCALE), n4))

        print('[10. 메뉴의 발표]')
        page.locator('#lec-view .lec-slide-wrap').nth(2).scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        zoom_menu(page)
        pick(page, '발표')
        expect(page, '발표가 시작된다', "() => !document.querySelector('#lec-present').hidden")
        page.keyboard.press('Escape')
        expect(page, '— Esc 로 돌아온다', "() => document.querySelector('#lec-present').hidden")
        page.locator('#lec-width-reset').click()   # 다음 시험에 남지 않게
        page.wait_for_timeout(300)

        print('[11. 영어 화면]')
        cfg_en = base / 'config-en'
        cfg_en.mkdir()
        (cfg_en / 'config.json').write_text(json.dumps({'language': 'en'}), encoding='utf-8')
        DECK.write_text(COVER + QUAD + THREE + TWO, encoding='utf-8', newline='\n')
        s_en, url_en, _ = serve(proj, cfg_en)
        others.append(s_en)
        pe = b.new_page(viewport={'width': 1200, 'height': 800})
        pe.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pe.goto(url_en)
        pe.wait_for_selector('#lec-tree .row')
        open_deck(pe)
        follows(pe, "상태줄은 'Screen N%'", word='Screen')
        m = zoom_menu(pe)
        check("메뉴도 영어 — 'Hide sidebar', 'Present'", 'Hide sidebar' in m and 'Present' in m and 'Slides are shown at' in m, m)
        pe.keyboard.press('Escape')
        check("점검도 영어 — 'The chart is flat'", any('The chart is flat' in x for x in pe.evaluate(ISSUES, 1)), pe.evaluate(ISSUES, 1))
        pe.close()

        print('[12. 원격 모드 — 새 창은 없다]')
        cfg_r = base / 'config-remote'
        user = 'me@example.com'
        s_r, url_r, _ = serve_remote(proj, cfg_r, {'remote_users': [user], 'remote_roots': [str(base)], 'restore_last': False})
        others.append(s_r)
        ctx = b.new_context(viewport={'width': 1200, 'height': 800}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(user)})
        pr = ctx.new_page()
        pr.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pr.goto(url_r)
        pr.wait_for_selector('#lec-tree .row')
        open_deck(pr)
        m = zoom_menu(pr)
        check('원격에서는 새 창으로 옮기기가 없다 (집 PC 에 창을 띄우지 않게)', '새 창으로 옮기기' not in m and '발표' in m and '사이드바 숨기기' in m, m)
        pr.keyboard.press('Escape')
        ctx.close()

        check('화면 오류 없음', not extra, extra[:3])
        b.close()


try:
    run()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    for s in others:
        try:
            s.terminate()
            s.wait(10)
        except Exception:
            pass
    stop(server, base)
report()
