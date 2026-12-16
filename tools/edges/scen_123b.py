"""0.123.0 사람 시나리오 — 보고서 다듬기: Claude 가 쓴 보고서의 주장과 숫자를 사람이 따진다 (근거 층 D237 · 숫자 대조 D238 · 확인 D236).

1. 보고서를 연다 (Ctrl+P) — 주장 칸 끝의 점(근거 있음 둘·근거 없음·링크 없는 근거), 상태줄 '근거 2/4' 와 '점검 1곳'.
2. 근거를 따라간다 — 점을 눌러 근거 메모로, 읽고 확인함으로, Alt+← 로 돌아오면 그 주장에 ✓.
3. 다시 볼 주장을 Claude 에 — 상태줄 목록에서 터미널에. Claude 가 근거 메모를 써서 링크를 달면 '근거 3/4'.
4. 숫자 대조 — 점검 목록의 '숫자 대조' 묶음, 고르면 그 줄로, 목록을 터미널에. Claude 가 고치면 점검이 사라진다.
   자료(CP949 CSV)를 새로 받으면 본문 숫자가 낡았다고 다시 알린다. 엑셀 자료의 표는 맞으면 조용하다.
5. 근거가 나중에 바뀌면 — Claude 가 수요 메모를 고치면 그 주장의 점이 노랑.
6. 근거함 — 조각마다 사실·해석·가정과 확인, 파일에 남고 다시 열어도 그대로.
7. 내보낸다 — html 과 인쇄에는 점이 없다. 보고서·자료는 Lectern 이 고치지 않았다.
8. 예제 — 보기만 하는 프로젝트: ? 를 눌러도 파일은 그대로, 확인 단추는 없다, 상태줄 물음 메뉴에서 ✓ 물음의 풀이로 간다.
9. 영어 화면 — 'Evidence 3/4', 'Number check', 'Not checked', 근거함 조각의 'Type'·'Fact'·'✓ Checked' (빈 구분이 차트의 'Series' 가 아니게)."""
import json
import os
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen123b-'))
proj = base / '원자재'
config = base / 'config'
REPORT = """# 구리 전망 보고서

## 1. 요약

| 주장 | 구분 | 근거 |
|---|---|---|
| LME 재고가 석 달째 줄었다 | 사실 | [재고 메모](../조사/재고-메모.md), [재고 자료](../data/재고.xlsx) |
| 중국 수요가 이어진다 | 해석 | [수요 메모](../조사/수요-메모.md) |
| 가격은 2분기에 정점을 찍는다 | 가정 | (출처 필요) |
| 칠레 공급이 준다 | 사실 | 업계 보고서 |

## 2. 가격

| 분기 | 가격 (USD/t) | 전기 대비 |
|---|---:|---:|
| 1분기 | 10,593 | +3.9% |
| 2분기 | 11,070 | 5.7% |

자료: [분기 가격](../data/분기-가격.csv)

## 3. 재고

| 월 | LME 재고 (천 t) |
|---|---:|
| 1월 | 268 |
| 2월 | 241 |
| 3월 | 222 |

자료: `../data/재고.xlsx`
"""
CSV = '분기,가격,전기 대비\r\n1분기,10593.4,0.039\r\n2분기,11007,0.057\r\n'
BOX = """<!-- lectern-clips: read and written by Lectern, safe to edit by hand. Relative paths in a piece are relative to its source document (path=) -->
# 구리 근거

<!-- lectern-clip id=c1 path=%EC%A1%B0%EC%82%AC%2F%EC%9E%AC%EA%B3%A0-%EB%A9%94%EB%AA%A8.md line=3 kind=block at=2026-12-15 -->
## 재고 감소
<!-- lectern-clip-text -->
LME 재고가 석 달째 줄었다.
<!-- /lectern-clip -->

<!-- lectern-clip id=c2 path=%EC%A1%B0%EC%82%AC%2F%EC%88%98%EC%9A%94-%EB%A9%94%EB%AA%A8.md line=3 kind=block at=2026-12-15 -->
## 수요 전망
<!-- lectern-clip-text -->
중국의 전력망 투자가 수요를 받칠 것이다.
<!-- /lectern-clip -->
"""


def write(path: Path, text: str, newline='\n') -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline=newline)
    return path


def xlsx(path: Path, rows: list[list[str]]) -> None:
    """엑셀이 저장한 것 같은 가장 작은 xlsx — 글은 inlineStr, 숫자는 값"""
    def cell(r, c, v):
        ref = f'{chr(65 + c)}{r + 1}'
        try:
            float(v)
            return f'<c r="{ref}"><v>{v}</v></c>'
        except ValueError:
            return f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>'
    data = ''.join(f'<row r="{r + 1}">' + ''.join(cell(r, c, v) for c, v in enumerate(row)) + '</row>' for r, row in enumerate(rows))
    ns = 'http://schemas.openxmlformats.org'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', f'<?xml version="1.0"?><Types xmlns="{ns}/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr('_rels/.rels', f'<?xml version="1.0"?><Relationships xmlns="{ns}/package/2006/relationships">'
                   f'<Relationship Id="rId1" Type="{ns}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr('xl/workbook.xml', f'<?xml version="1.0"?><workbook xmlns="{ns}/spreadsheetml/2006/main" xmlns:r="{ns}/officeDocument/2006/relationships">'
                   '<sheets><sheet name="재고" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', f'<?xml version="1.0"?><Relationships xmlns="{ns}/package/2006/relationships">'
                   f'<Relationship Id="rId1" Type="{ns}/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr('xl/worksheets/sheet1.xml', f'<?xml version="1.0"?><worksheet xmlns="{ns}/spreadsheetml/2006/main"><sheetData>{data}</sheetData></worksheet>')


rep = write(proj / '보고서' / '구리-보고서.md', REPORT)
stock = write(proj / '조사' / '재고-메모.md', '# 재고 메모\n\nLME 재고가 석 달째 줄었다.\n')
demand = write(proj / '조사' / '수요-메모.md', '# 수요 메모\n\n중국의 전력망 투자가 수요를 받칠 것이다.\n')
csvf = proj / 'data' / '분기-가격.csv'
csvf.parent.mkdir(parents=True)
csvf.write_bytes(CSV.encode('cp949'))   # 엑셀이 'CSV' 로 저장한 것
xlsx(proj / 'data' / '재고.xlsx', [['월', '재고'], ['1월', '268.2'], ['2월', '241'], ['3월', '222.4']])
box = write(proj / '.lectern' / 'clips' / '구리-근거.md', BOX)
old = time.time() - 7200
for f in (stock, demand, csvf, proj / 'data' / '재고.xlsx'):
    os.utime(f, (old, old))   # 근거·자료는 보고서보다 먼저 쓴 것
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
LINE = REPORT.split('\n').index('| 2분기 | 11,070 | 5.7% |') + 1
SAMPLE = ROOT / 'samples' / 'research' / '구리-시장-동향.md'
SAMPLE_BYTES = SAMPLE.read_bytes()

MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim().replace(/\\s+/g, ' ')) : null; }"
ST = "(id) => { const b = document.querySelector(id); return b && !b.hidden ? b.textContent.trim() : null; }"
DOTS = "() => [...document.querySelectorAll('#lec-view .lec-claim')].map((m) => m.className.replace('lec-claim ', ''))"
DOC = "() => import('/static/js/store.js').then(({ S }) => S.pane?.view?.dataset.docPath || null)"
HERE = "() => import('/static/js/store.js').then(({ S }) => S.pane?.here && `${S.pane.here.path}#${S.pane.here.line}`)"
WORD_AT = """([sel, word]) => { const el = [...document.querySelectorAll(sel)].find((x) => x.textContent.includes(word));
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const at = n.data.indexOf(word); if (at < 0) continue; const r = document.createRange(); r.setStart(n, at); r.setEnd(n, at + word.length);
    const b = r.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; } return null; }"""
R = '보고서/구리-보고서.md'

server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        hook = "() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })"
        page.evaluate(hook)

        def st(sel):
            return page.evaluate(ST, sel)

        def at_doc(path, ms=10000):
            return until(page, lambda: page.evaluate(DOC) == path, ms)

        def menu(selector, button='left'):
            page.locator(selector).first.click(button=button)
            page.wait_for_selector('#lec-menu:not([hidden])')
            return page.evaluate(MENU)

        def pick(text):
            page.locator('#lec-menu button[data-i]', has_text=text).first.click()
            page.wait_for_timeout(200)

        def quick(name, path):
            page.keyboard.press('Escape')
            page.keyboard.press('Control+p')
            page.wait_for_selector('#lec-palette:not([hidden])', timeout=5000)
            page.keyboard.type(name)
            page.wait_for_timeout(400)
            page.keyboard.press('Enter')
            return at_doc(path)

        def pasted():
            return until(page, lambda: page.evaluate('window.__pasted.at(-1)'))

        print('[1. 보고서를 연다]')
        check('Ctrl+P 로 보고서', quick('구리-보고서', R))
        expect(page, '주장 칸 끝의 점 — 근거 있음 둘·근거 없음·링크 없는 근거', lambda: page.evaluate(DOTS) == ['cl-ok', 'cl-ok', 'cl-none', 'cl-text'], lambda: page.evaluate(DOTS), ms=10000)
        check("상태줄 '근거 2/4'", st('#lec-st-claims') == '근거 2/4', st('#lec-st-claims'))
        expect(page, "상태줄 '점검 1곳' — 숫자 하나가 자료와 다르다", lambda: st('#lec-st-lint') == '점검 1곳', lambda: st('#lec-st-lint'), ms=10000)

        print('[2. 근거를 따라간다]')
        items = menu('#lec-view .lec-claim >> nth=0')
        check('점을 누르면 근거 둘 — 메모와 엑셀', items and items[0].startswith('사실 · 근거 있음') and any('재고 메모 — 조사/재고-메모.md' in x for x in items) and any('재고 자료 — data/재고.xlsx' in x for x in items), items)
        pick('재고 메모')
        check('근거 메모로', at_doc('조사/재고-메모.md'))
        menu('#lec-st-checked')
        pick('확인함으로')
        expect(page, '읽고 확인함으로', lambda: st('#lec-st-checked') == '✓ 확인함', lambda: st('#lec-st-checked'))
        page.keyboard.press('Alt+ArrowLeft')
        at_doc(R)
        expect(page, '돌아오면 그 주장에 ✓ (확인한 근거)', lambda: page.evaluate(DOTS)[:1] == ['cl-ok cl-checked'], lambda: page.evaluate(DOTS), ms=10000)

        print('[3. 다시 볼 주장을 Claude 에]')
        items = menu('#lec-st-claims')
        check('상태줄 목록 — 나쁜 것부터', items and items[0] == '근거 없음 1' and '링크 없는 근거 1' in items and '근거 있음 2' in items, items)
        pick('다시 볼 주장을 터미널에')
        sent = pasted()
        check('터미널 글 — 다시 볼 주장 둘', bool(sent) and sent.count(f'@{R}') == 2 and '「가격은 2분기에 정점을 찍는다」 — 근거 없음' in sent and '「칠레 공급이 준다」 — 링크 없는 근거' in sent, sent)
        write(proj / '조사' / '칠레-공급.md', '# 칠레 공급\n\n칠레 광산의 품위가 떨어져 생산이 줄었다.\n')
        write(rep, rep.read_text(encoding='utf-8').replace('| 칠레 공급이 준다 | 사실 | 업계 보고서 |', '| 칠레 공급이 준다 | 사실 | [칠레 공급 메모](../조사/칠레-공급.md) |'))
        expect(page, "Claude 가 근거를 달면 '근거 3/4'", lambda: st('#lec-st-claims') == '근거 3/4', lambda: st('#lec-st-claims'), ms=10000)
        expect(page, '점도 바뀐다', lambda: page.evaluate(DOTS) == ['cl-ok cl-checked', 'cl-ok', 'cl-none', 'cl-ok'], lambda: page.evaluate(DOTS))

        print('[4. 숫자 대조]')
        items = menu('#lec-st-lint')
        want = f"{LINE}행 — '가격 (USD/t)' 열의 11,070 가 자료(data/분기-가격.csv)에 없습니다 — 옮겨 적다 틀렸을 수 있습니다"
        check("점검 목록의 '숫자 대조' 묶음", items and items[0] == '숫자 대조' and want in items, items)
        check("주장-근거 표는 '자료:' 줄을 바라지 않는다 (근거가 칸 안에)", items and not any('자료:' in x and '없습니다' in x for x in items), items)
        pick(f'{LINE}행')
        expect(page, '고르면 그 줄로', lambda: page.evaluate(HERE) == f'{R}#{LINE}', lambda: page.evaluate(HERE))
        page.evaluate('window.__pasted.length = 0')
        menu('#lec-st-lint')
        pick('목록을 터미널에')
        sent = pasted()
        check('목록을 터미널에 — 그 값과 자료', bool(sent) and '11,070' in sent and 'data/분기-가격.csv' in sent, sent)
        write(rep, rep.read_text(encoding='utf-8').replace('| 2분기 | 11,070 |', '| 2분기 | 11,007 |'))
        expect(page, 'Claude 가 고치면 점검이 사라진다', lambda: st('#lec-st-lint') is None, lambda: st('#lec-st-lint'), ms=10000)
        csvf.write_bytes(CSV.replace('11007', '11120').encode('cp949'))
        expect(page, '자료를 새로 받으면 본문 숫자가 낡았다고 다시', lambda: st('#lec-st-lint') == '점검 1곳', lambda: st('#lec-st-lint'), ms=10000)
        items = menu('#lec-st-lint')
        check('엑셀 자료의 표는 맞아 조용하다 — 알리는 것은 csv 의 그 값뿐', items and sum('자료(' in x for x in items) == 1 and any('11,007' in x for x in items), items)
        page.keyboard.press('Escape')

        print('[5. 근거가 나중에 바뀌면]')
        page.wait_for_timeout(1500)   # 근거를 고치는 것은 보고서를 고치고 얼마쯤 지나서 — '나중에 바뀜' 은 1초 넘게 나중일 때 (claims.py)
        write(demand, '# 수요 메모\n\n중국의 전력망 투자가 수요를 받칠 것이다.\n\n다만 부동산 경기가 꺾여 건설 수요는 줄었다.\n')
        expect(page, '수요 메모를 고치면 그 주장의 점이 노랑 (근거가 나중에 바뀜)', lambda: page.evaluate(DOTS)[1:2] == ['cl-newer'],
               lambda: (page.evaluate(DOTS), round(demand.stat().st_mtime - rep.stat().st_mtime, 2)), ms=10000)
        items = menu('#lec-st-claims')
        check("목록에 '근거가 나중에 바뀜'", items and '근거가 나중에 바뀜 1' in items, items)
        page.keyboard.press('Escape')

        print('[6. 근거함 — 사실·해석·가정과 확인]')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'clips', path: '구리-근거.md' }))")
        page.wait_for_selector('#lec-view.clips-view .cb-card', timeout=15000)
        cards = page.locator('#lec-view .cb-card')
        cards.nth(0).locator('.cb-type').select_option('fact')
        cards.nth(0).locator('.cb-ok').click()
        cards.nth(1).locator('.cb-type').select_option('interp')
        today = page.evaluate("() => new Date().toLocaleDateString('sv-SE')")
        expect(page, '파일에 남는다 — 재고는 사실·확인, 수요는 해석', lambda: f'type=fact ok={today} -->' in box.read_text(encoding='utf-8') and 'at=2026-12-15 type=interp -->' in box.read_text(encoding='utf-8'),
               lambda: box.read_text(encoding='utf-8'), ms=10000)
        check('조각의 글과 제목은 그대로', '## 재고 감소\n<!-- lectern-clip-text -->\nLME 재고가 석 달째 줄었다.' in box.read_text(encoding='utf-8'))
        page.keyboard.press('Control+w')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'clips', path: '구리-근거.md' }))")
        page.wait_for_selector('#lec-view.clips-view .cb-card', timeout=15000)
        cards = page.locator('#lec-view .cb-card')
        check('다시 열어도 그대로', cards.nth(0).locator('.cb-type').input_value() == 'fact' and cards.nth(0).locator('.cb-ok').inner_text().strip() == '✓ 확인함'
              and cards.nth(1).locator('.cb-type').input_value() == 'interp' and cards.nth(1).locator('.cb-ok').inner_text().strip() == '확인')

        print('[7. 내보낸다]')
        quick('구리-보고서', R)
        until(page, lambda: len(page.evaluate(DOTS)) == 4, 10000)
        html = page.evaluate(f"() => import('/static/js/mdhtml.js').then((m) => import('/static/js/store.js').then(({{ S }}) => m.buildMdHtml(S.pane, {json.dumps(R)}, {{ printCss: '' }}))).then((r) => r.text)")
        check('html 에는 점이 없다', 'class="lec-claim' not in html and 'LME 재고가 석 달째 줄었다' in html)
        page.emulate_media(media='print')
        check('인쇄에도 없다', page.evaluate("() => [...document.querySelectorAll('#lec-view .lec-claim')].every((m) => getComputedStyle(m).display === 'none')"))
        page.emulate_media(media='screen')
        check('보고서는 Claude 가 쓴 그대로 (Lectern 은 고치지 않는다)', rep.read_text(encoding='utf-8') == REPORT.replace('업계 보고서', '[칠레 공급 메모](../조사/칠레-공급.md)').replace('| 2분기 | 11,070 |', '| 2분기 | 11,007 |'))
        check('자료도 그대로', csvf.read_bytes() == CSV.replace('11007', '11120').encode('cp949'))
        real = [e for e in errors if 'addressunreachable' not in e]
        check('화면 스크립트 오류 없음 (1~7)', not real, real[:3])

        print('[8. 예제 — 보기만 하는 프로젝트]')
        page.evaluate("() => import('/static/js/tabs.js').then((m) => m.openSamples())")
        until(page, lambda: page.evaluate("() => import('/static/js/store.js').then((m) => !!m.S.tab?.readonly)"), 20000)
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: 'research/구리-시장-동향.md' }))")
        at_doc('research/구리-시장-동향.md', 20000)
        expect(page, "상태줄 '물음 2 · 풀이 1'", lambda: st('#lec-st-ask') == '물음 2 · 풀이 1', lambda: st('#lec-st-ask'), ms=10000)
        check('확인 단추는 없다 (고칠 수 없는 프로젝트)', st('#lec-st-checked') is None)
        page.keyboard.press('Escape')
        page.mouse.dblclick(*page.evaluate(WORD_AT, ['#lec-view p', '중국 수입']))
        page.keyboard.press('Shift+Slash')
        page.wait_for_timeout(800)
        check('? 를 눌러도 예제 파일은 그대로', SAMPLE.read_bytes() == SAMPLE_BYTES)
        items = menu('#lec-st-ask')
        check('물음 메뉴 — ✓ 와 ? 물음', items and any(x.startswith('✓ 거래소 재고') for x in items) and any(x.startswith('? 상단을 다시 본다') for x in items), items)
        side = page.locator('#lec-menu .menu-side')
        check('✓ 물음 옆에 풀이 단추', side.count() == 1 and side.first.inner_text().strip() == '풀이', side.count())
        if side.count():
            side.first.click()
            expect(page, '누르면 풀이 문서의 그 절', lambda: page.evaluate(HERE) == '풀이.md#5', lambda: page.evaluate(HERE))
        check('예제에 .lectern 을 만들지 않는다', not (ROOT / 'samples' / '.lectern').exists())

        print('[9. 영어 화면]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en' }))")
        page.reload()
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.evaluate(hook)
        tabs = page.locator('#lec-tablist .lec-tab')
        tabs.filter(has_text='원자재').first.click()
        page.wait_for_timeout(500)
        page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(R)} }}))")
        at_doc(R, 15000)
        expect(page, "'Evidence 3/4'", lambda: st('#lec-st-claims') == 'Evidence 3/4', lambda: st('#lec-st-claims'), ms=10000)
        expect(page, "'Not checked'", lambda: st('#lec-st-checked') == 'Not checked', lambda: st('#lec-st-checked'))
        items = menu('#lec-st-lint')
        check("'Number check' 묶음", items and items[0] == 'Number check' and any("in column 'Price (USD/t)'" in x or "column '가격 (USD/t)'" in x for x in items), items)
        page.keyboard.press('Escape')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'clips', path: '구리-근거.md' }))")
        page.wait_for_selector('#lec-view.clips-view .cb-card', timeout=15000)
        tags = page.evaluate("() => [...document.querySelectorAll('#lec-view .cb-card')].map((c) => [c.querySelector('.cb-type option:checked').textContent, c.querySelector('.cb-ok').textContent.trim(), c.querySelector('.cb-type option').textContent])")
        check("근거함 조각 — 'Fact'·'✓ Checked', 'Interpretation'·'Check', 빈 구분은 'Type'", tags == [['Fact', '✓ Checked', 'Type'], ['Interpretation', 'Check', 'Type']], tags)
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'ko' }))")
        real = [e for e in errors if 'addressunreachable' not in e]
        check('스크립트 오류 없음', not real, real[:3])
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
