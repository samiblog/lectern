"""0.117.0 사람 시나리오 — 연구원이 Claude 가 예전 작성 안내로 쓴 보고서(표에 주·자료를 붙여 썼다)를 읽고 고쳐서 낸다 (D227·D228).

예전 요약(4판)을 넣은 폴더에서 Claude 가 쓴 금리·물가 보고서 — 표 아래에 빈 줄 없이 '주:'·'자료:' 를 붙여 쓰고,
한 표는 주·자료를 첫 칸에 넣은 행으로 썼다. 캡션이 긴 좁은 표와 캡션 없는 표도 있다. 사람이 하는 차례대로:
1. 보고서를 연다 — 주·자료는 표 아래의 작은 글(배경 없음), 첫 열은 좁다. '주요국 평균' 행은 표에 남는다. 캡션은 절 제목보다 작고, 좁은 표의 긴 캡션도 한 줄.
2. 모아 보기 — 표마다 캡션과 주·자료가 함께, 표의 행은 본문 행만. 슬라이드 칸의 표도 캡션과 함께 (칸 표시가 섞이지 않는다).
3. 자료 줄을 눌러 F2 로 고친다 — 그 줄만. 표의 마지막 행에서 ↓ 는 주 줄로 이어 편집한다 (칸이 아니라 글 줄).
4. 표 1 에 행을 더한다 (Shift+Enter) — 주 줄 앞에. 열을 더했다가 Ctrl+Z. 주·자료의 차례를 Alt+↑ 로 바꿨다가 Ctrl+Z (표를 끌고 가지 않는다). 행 하나를 지웠다가 Ctrl+Z.
5. 캡션 없는 표의 자료 줄에서 Shift+Enter — 새 문단은 빈 줄을 두고 아래에 (표의 행도, 자료 줄도 아니다).
6. 인쇄 모양·html 미리보기·Word 파일 — 주·자료는 어디서나 표 밖, 캡션은 인쇄 10pt.
7. 문서 점검 — 붙여 쓴 곳 셋 (과 캡션 없는 표 하나). 첫 칸에 넣은 표를 고쳤다가 Ctrl+Z·Ctrl+Y, 나머지도 고친다 — 모양은 그대로, 다른 Markdown 보기에서도 표 밖.
8. 창을 좁히면 긴 캡션은 두 줄로 고르게, 옆으로 넘치지 않는다.
9. Lectern 슬라이드의 칸에 붙여 쓴 자료 줄도 표 밖 — 슬라이드 캡션은 전과 같은 크기.
10. 설정 창 'AI 도구' — 이 폴더의 CLAUDE.md 는 예전 판의 요약이라고(표의 주·자료를 말한다). 새 요약으로 바꾸면 알림이 없다.
11. 화면 스크립트 오류 없음."""
import json
import re
import tempfile
import time
import traceback
import zipfile
from io import BytesIO
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

NOW = int(next(line.split('=')[1].split('#')[0] for line in (ROOT / 'lectern' / 'aistatus.py').read_text(encoding='utf-8').splitlines() if line.startswith('SUMMARY_NOW')))

CAP3 = '표 3. 주요 통화의 달러 대비 변동률 (2025년 말 대비, %)'
REPORT = f"""# 2026 하반기 주요국 통화정책 점검

## 1. 요약

주요국 중앙은행은 2024년 하반기부터 정책금리를 내렸다. 2026년에는 인하 속도가 느려지고, 나라마다 물가 경로에 따라 갈린다.

## 2. 정책금리

표 1. 주요국 정책금리 (연말 기준, %)

| 구분 | 2024 | 2025 | 2026 전망 |
|---|---:|---:|---:|
| 미국 | 4.50 | 3.75 | 3.25 |
| 유로 지역 | 3.00 | 2.00 | 2.00 |
| 한국 | 3.00 | 2.50 | 2.25 |
주: 2026년은 각 기관 전망의 중간값이며, 미국은 연방기금금리 목표 범위의 상단이다
자료: 각국 중앙은행, [한국은행](https://www.bok.or.kr) 해외경제 포커스 (2025.11)

미국은 2026년에 두 번 더 내릴 것으로 본다. 유로 지역은 이미 중립 수준에 가깝다.

### 2.1 물가

표 2. 소비자물가 상승률 (전년 대비, %)

| 구분 | 2024 | 2025 |
|---|---:|---:|
| 미국 | 2.9 | 2.7 |
| 주요국 평균 | 2.6 | 2.3 |
| 주: 근원물가 기준 | | |
| 자료: OECD Economic Outlook (2025.12) | | |

### 2.2 환율

{CAP3}

| 통화 | 변동률 |
|---|---:|
| 엔 | -3.1 |
| 원 | -1.8 |

자료: 국제금융센터 (2025.12)

## 3. 시장 반응

장기 금리는 정책금리보다 덜 내렸다.

| 지표 | 값 |
|---|---:|
| 국채 10년 | 2.85 |
자료: 금융투자협회 (2025.12)
"""
DECK = """---
marp: true
---

# 통화정책 점검

---

## 정책금리

::: a
**주요국 정책금리 (%)**

| 구분 | 2025 |
|---|---:|
| 미국 | 3.75 |
| 한국 | 2.50 |
자료: 각국 중앙은행 (2025.11)
:::
"""
OLD_SUMMARY = """# 통화정책 점검 — 문서 규칙

국제금융팀의 보고서 폴더다. 읽는 사람은 팀장이다.

## 문서 (Lectern 으로 읽음)
<!-- lectern-summary: 4 -->
- 캡션은 표·그림·차트 바로 위에 `표 1. 제목`·`그림 1. 제목`, 출처는 바로 아래에 `자료: 기관 (연도)`.
"""
OLD_ROW = '예전 판의 요약 — 그 뒤에 더한 규칙(표의 주·자료, 그림·차트의 색 등)이 없습니다. 요청 글로 새 요약으로 바꿉니다'

EXHIBITS = """() => [...document.querySelectorAll('#lec-view .lec-exhibit.lec-ex-table')].map((box) => {
  const t = box.querySelector('table'); const cap = box.querySelector(':scope > .lec-caption');
  const srcs = [...box.querySelectorAll(':scope > p.lec-source')];
  const cs = getComputedStyle(cap); const g = document.createRange(); g.selectNodeContents(cap);
  return { cap: cap.textContent.trim(), rows: [...t.tBodies[0].rows].map((r) => r.cells[0].textContent.trim()), heads: [...t.tHead.rows[0].cells].map((c) => c.textContent.trim()),
    col0: Math.round(t.tHead.rows[0].cells[0].getBoundingClientRect().width), tableW: Math.round(t.getBoundingClientRect().width), lines: t.dataset.lines,
    srcs: srcs.map((p) => { const r = p.getBoundingClientRect(); return { text: p.textContent.trim(), lines: p.dataset.lines, bg: getComputedStyle(p).backgroundColor,
      mid: Math.round(r.left + r.width / 2), align: getComputedStyle(p).textAlign }; }), tableMid: Math.round(t.getBoundingClientRect().left + t.getBoundingClientRect().width / 2),
    link: !!box.querySelector(':scope > p.lec-source a[href^="https://"]'),
    capSize: parseFloat(cs.fontSize), capWeight: +cs.fontWeight, capColor: cs.color, capLines: Math.round(cap.getBoundingClientRect().height / parseFloat(cs.lineHeight)),
    capTextW: Math.round(g.getBoundingClientRect().width) }; })"""
LOOSE = """() => { const w = [...document.querySelectorAll('#lec-view > .table-wrap')]; return w.map((x) => { const p = x.nextElementSibling;
  return { rows: [...x.querySelector('table').tBodies[0].rows].map((r) => r.cells[0].textContent.trim()), next: p?.textContent.trim() || '', source: !!p?.classList.contains('lec-source'),
    bg: p ? getComputedStyle(p).backgroundColor : '', after: p?.nextElementSibling?.textContent.trim() || '', afterSource: !!p?.nextElementSibling?.classList.contains('lec-source') }; }); }"""
STYLE = """() => { const c = (s) => getComputedStyle(document.querySelector(s)); return { body: parseFloat(c('#lec-view > p').fontSize), bodyColor: c('#lec-view > p').color,
  h3: parseFloat(c('#lec-view h3').fontSize), h2Color: c('#lec-view h2').color, overflow: document.querySelector('#lec-view').scrollWidth > document.querySelector('#lec-view').clientWidth + 1 }; }"""
EMIT = "(d) => import('/static/js/store.js').then((m) => m.emit('parts', d))"
OPEN = "(p) => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: p }))"
TABS = "() => [...document.querySelectorAll('#lec-doctab-list .doc-tab')].map((e) => e.querySelector('.name').textContent + (e.classList.contains('active') ? '*' : ''))"
CHUNKS = """() => [...document.querySelectorAll('#lec-view .parts-list .pv-chunk')].map((e) => ({ doc: e.dataset.doc, name: e.querySelector('.pv-name').textContent, lines: e.querySelector('.pv-lines')?.textContent || '',
  cap: e.querySelector('.pv-body .lec-caption')?.textContent.trim() || '', src: [...e.querySelectorAll('.pv-body .lec-source')].map((p) => p.textContent.trim()).join(' / '),
  rows: [...(e.querySelector('.pv-body table')?.tBodies[0]?.rows || [])].map((r) => r.cells[0].textContent.trim()) }))"""
READ = "() => { const t = document.querySelector('#lec-view .parts-info')?.textContent || ''; return !!t && !t.includes('읽는 중'); }"
DONE = "() => { const g = [...document.querySelectorAll('#lec-view .pv-spread')]; return g.length > 0 && g.every((x) => x.classList.contains('pv-done')); }"
EDITING = "() => [...document.querySelectorAll('#lec-view .lec-line-edit')].map((e) => e.textContent)"
ROWS = "(id) => [...document.querySelectorAll(id + ' li')].map((li) => [li.querySelector('.ai-act').textContent, li.querySelector('.ai-path').textContent, li.querySelector('small')?.textContent || ''])"
TRANSPARENT = 'rgba(0, 0, 0, 0)'

base = Path(tempfile.mkdtemp(prefix='lec-scen117-'))
proj = base / '통화정책'
proj.mkdir()
rep = proj / '보고서.md'
rep.write_text(REPORT, encoding='utf-8', newline='\n')
(proj / '발표.md').write_text(DECK, encoding='utf-8', newline='\n')
rules = proj / 'CLAUDE.md'
rules.write_text(OLD_SUMMARY, encoding='utf-8', newline='\n')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'work_alerts': False, 'toc_visible': False, 'language': 'ko'}), encoding='utf-8')


def src():
    for _ in range(50):
        try:
            return rep.read_text(encoding='utf-8').replace('\r\n', '\n')
        except OSError:   # 앱이 파일을 바꿔 끼우는 순간 (ReplaceFileW)
            time.sleep(0.02)
    return rep.read_text(encoding='utf-8').replace('\r\n', '\n')


def tables_xml(xml):
    return re.findall(r'<w:tbl>.*?</w:tbl>', xml, re.S)


def texts(xml):
    return ''.join(re.findall(r'<w:t(?: [^>]*)?>([^<]*)</w:t>', xml))


want = REPORT
server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1300, 'height': 920}, locale='ko-KR', accept_downloads=True)
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)

        label = lambda: page.evaluate("(() => { const b = document.querySelector('#lec-st-lint'); return !b || b.hidden ? null : b.textContent.trim(); })()")   # noqa: E731
        here = lambda: page.evaluate("import('/static/js/store.js').then((m) => m.S.pane?.here?.line ?? null)")   # noqa: E731
        ex = lambda: page.evaluate(EXHIBITS)   # noqa: E731

        def saved(name, text):
            expect(page, name, lambda: src() == text, lambda: '\n'.join(l for l in src().split('\n') if l not in text.split('\n'))[:400] or src()[-300:], ms=8000)

        def settle():
            page.wait_for_timeout(250)
            until(page, lambda: page.evaluate("document.querySelectorAll('#lec-view .lec-line-edit').length") == 0, ms=3000)

        def undo(name, text):
            page.locator('#lec-view h2', has_text='2. 정책금리').click()
            page.keyboard.press('Control+z')
            saved(name, text)
            settle()

        def line_of(text):
            return want.split('\n').index(text) + 1

        print('[1. 보고서를 연다]')
        page.click('#lec-tree .row[data-doc="보고서.md"]')
        until(page, lambda: page.locator('#lec-view h1', has_text='통화정책 점검').count() > 0, ms=20000)
        page.wait_for_timeout(400)
        t1, t2, t3 = ex()
        st = page.evaluate(STYLE)
        check('표 1 — 본문 행은 셋, 붙여 쓴 주·자료는 표 아래의 글 둘 (줄마다 그 줄의 번호)',
              t1['rows'] == ['미국', '유로 지역', '한국'] and [(s['text'][:3], s['lines']) for s in t1['srcs']] == [('주: ', '16-16'), ('자료:', '17-17')] and t1['lines'] == '11-15', t1)
        check('— 첫 열이 긴 주 때문에 넓어지지 않는다', t1['col0'] < 140 and t1['tableW'] < 520, (t1['col0'], t1['tableW']))
        check('— 주·자료 줄에는 배경색이 없다', all(s['bg'] == TRANSPARENT for s in t1['srcs']), [s['bg'] for s in t1['srcs']])
        check('— 표와 같은 가운데 열에서 왼쪽 정렬, 자료 줄의 링크는 링크', all(abs(s['mid'] - t1['tableMid']) <= 2 and s['align'] == 'left' for s in t1['srcs']) and t1['link'], t1)
        check("표 2 — 첫 칸에 넣은 '주:'·'자료:' 행도 표 아래로, '주요국 평균' 행은 표에 남는다",
              t2['rows'] == ['미국', '주요국 평균'] and [s['text'] for s in t2['srcs']] == ['주: 근원물가 기준', '자료: OECD Economic Outlook (2025.12)']
              and all(s['bg'] == TRANSPARENT for s in t2['srcs']), t2)
        check('표 3 — 빈 줄로 띄워 쓴 자료 줄은 전과 같다', t3['rows'] == ['엔', '원'] and [s['text'] for s in t3['srcs']] == ['자료: 국제금융센터 (2025.12)'], t3)
        loose = page.evaluate(LOOSE)
        check('캡션 없는 표 — 붙여 쓴 자료 줄도 표 아래의 작은 글, 표는 왼쪽 그대로', loose == [{'rows': ['국채 10년'], 'next': '자료: 금융투자협회 (2025.12)', 'source': True, 'bg': TRANSPARENT,
              'after': '', 'afterSource': False}], loose)
        check('캡션은 본문보다 조금 작고 굵게, 본문 색 — 절 제목(2.1 물가)보다 작고 제목 색이 아니다',
              all(st['body'] * 0.9 < x['capSize'] < st['body'] < st['h3'] and x['capWeight'] >= 600 and x['capColor'] == st['bodyColor'] != st['h2Color'] for x in (t1, t2, t3)),
              (st, [(x['capSize'], x['capWeight'], x['capColor']) for x in (t1, t2, t3)]))
        check('좁은 표의 긴 캡션도 한 줄 — 표보다 넓게', t3['capLines'] == 1 and t3['capTextW'] > t3['tableW'] + 60, (t3['capLines'], t3['capTextW'], t3['tableW']))
        check('옆으로 넘치지 않는다', not st['overflow'])
        check('파일은 그대로 (앱이 고치지 않는다)', src() == REPORT)

        print('[2. 모아 보기 — 표마다 캡션과 주·자료가 함께]')
        page.evaluate(EMIT, {'path': '', 'kind': 'table'})
        page.wait_for_selector('#lec-view.parts-view .parts-list', timeout=15000)
        until(page, READ, 15000)
        until(page, DONE, 15000)
        every = page.evaluate(CHUNKS)
        got = [c for c in every if c['doc'] == '보고서.md']
        deck = [c for c in every if c['doc'] == '발표.md']
        check('보고서의 표 넷', len(got) == 4, [c['name'] for c in got])
        check('슬라이드 칸의 표 — 굵은 한 줄 캡션, 자료 줄은 표 아래, 칸 표시(:::)가 섞이지 않는다',
              len(deck) == 1 and deck[0]['cap'] == '주요국 정책금리 (%)' and deck[0]['rows'] == ['미국', '한국'] and deck[0]['src'] == '자료: 각국 중앙은행 (2025.11)', deck)
        check('표 1 — 행은 본문 셋, 주·자료 두 줄이 표 아래에 함께, 원문 줄은 캡션과 표 (주·자료를 띄워 쓴 표와 같게)',
              got[0]['rows'] == ['미국', '유로 지역', '한국'] and got[0]['src'].startswith('주: 2026년') and '자료: 각국 중앙은행' in got[0]['src'] and got[0]['lines'] == '9~15행', got[0])
        check('표 2 — 첫 칸에 넣은 주·자료 행도 표 아래에', got[1]['rows'] == ['미국', '주요국 평균'] and got[1]['src'] == '주: 근원물가 기준 / 자료: OECD Economic Outlook (2025.12)', got[1])
        check('캡션 없는 표 — 붙여 쓴 자료 줄이 함께', got[3]['rows'] == ['국채 10년'] and got[3]['src'] == '자료: 금융투자협회 (2025.12)', got[3])
        page.locator('#lec-doctab-list .doc-tab', has_text='보고서.md').click()
        until(page, lambda: page.locator('#lec-view h1', has_text='통화정책 점검').count() > 0, ms=10000)
        page.wait_for_timeout(300)

        print('[3. 자료 줄을 F2 로 고친다]')
        page.locator('#lec-view p.lec-source', has_text='각국 중앙은행, 한국은행').click()
        page.keyboard.press('F2')
        expect(page, '자료 줄을 누르고 F2 — 글 줄 하나로 열린다 (표의 칸이 아니다)', lambda: page.evaluate(EDITING) == ['자료: 각국 중앙은행, [한국은행](https://www.bok.or.kr) 해외경제 포커스 (2025.11)'],
               lambda: page.evaluate(EDITING))
        page.keyboard.press('End')
        page.keyboard.type(', 12쪽')
        page.keyboard.press('Enter')
        want = want.replace('해외경제 포커스 (2025.11)', '해외경제 포커스 (2025.11), 12쪽')
        saved('— Enter: 그 줄만 바뀐다', want)
        settle()
        check('— 다시 그려도 표 아래의 자료 줄', ex()[0]['srcs'][1]['text'].endswith('12쪽') and ex()[0]['rows'] == ['미국', '유로 지역', '한국'], ex()[0])
        page.locator('#lec-view td', has_text='한국').first.click()
        page.keyboard.press('F2')
        expect(page, "표의 마지막 행 '한국' 을 F2 — 칸으로 열린다", lambda: len(page.evaluate(EDITING)) == 4 and page.evaluate(EDITING)[0] == '한국', lambda: page.evaluate(EDITING))
        page.keyboard.press('ArrowDown')
        expect(page, '— ↓ 는 그 아래 주 줄을 이어 편집한다 (칸이 아니라 글 줄 하나)', lambda: page.evaluate(EDITING) == ['주: 2026년은 각 기관 전망의 중간값이며, 미국은 연방기금금리 목표 범위의 상단이다'],
               lambda: page.evaluate(EDITING))
        page.keyboard.press('Control+Home')
        page.keyboard.press('ArrowUp')
        expect(page, '— 글 맨 앞에서 ↑ 로 다시 표의 마지막 행 (칸)', lambda: len(page.evaluate(EDITING)) == 4 and page.evaluate(EDITING)[0] == '한국', lambda: page.evaluate(EDITING))
        page.keyboard.press('Escape')
        settle()
        check('— 고친 것이 없으면 파일은 그대로', src() == want)

        print('[4. 표 1 을 고친다 — 행·열·차례·지우기]')
        page.locator('#lec-view td', has_text='한국').first.click()
        page.keyboard.press('Shift+Enter')
        expect(page, "'한국' 행에서 Shift+Enter — 새 행의 칸으로 열린다", lambda: len(page.evaluate(EDITING)) == 4, lambda: page.evaluate(EDITING))
        page.keyboard.type('일본')
        for v in ('0.25', '0.75', '1.00'):
            page.keyboard.press('Tab')
            page.keyboard.type(v)
        page.keyboard.press('Enter')
        want = want.replace('| 한국 | 3.00 | 2.50 | 2.25 |\n', '| 한국 | 3.00 | 2.50 | 2.25 |\n| 일본 | 0.25 | 0.75 | 1.00 |\n')
        saved('— 새 행은 주 줄 앞에, 주·자료는 그대로', want)
        settle()
        expect(page, '— 화면: 본문 행 넷, 주·자료는 표 아래 그대로', lambda: ex()[0]['rows'] == ['미국', '유로 지역', '한국', '일본'] and len(ex()[0]['srcs']) == 2, lambda: ex()[0])

        page.locator('#lec-view th', has_text='2025').first.click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        page.locator('#lec-menu button', has_text='오른쪽에 열 더하기').click()
        cols = want.replace('| 구분 | 2024 | 2025 | 2026 전망 |\n|---|---:|---:|---:|\n', '| 구분 | 2024 | 2025 |  | 2026 전망 |\n|---|---:|---:| --- |---:|\n')
        for r in ('미국 | 4.50 | 3.75 |', '유로 지역 | 3.00 | 2.00 |', '한국 | 3.00 | 2.50 |', '일본 | 0.25 | 0.75 |'):
            cols = cols.replace(f'| {r} ', f'| {r}  | ')
        expect(page, '열 더하기 — 표의 행마다 칸 하나, 주·자료 줄에는 칸을 넣지 않는다',
               lambda: (lambda s: s.count('\n') == want.count('\n') and all(l in s for l in want.split('\n') if l.startswith(('주:', '자료:')))
                        and s.split('\n')[line_of('| 미국 | 4.50 | 3.75 | 3.25 |') - 1].count('|') == 6)(src()), lambda: src()[200:900], ms=8000)
        settle()
        undo('— Ctrl+Z 로 되돌린다', want)

        page.locator('#lec-view p.lec-source', has_text='자료: 각국 중앙은행').click()
        page.keyboard.press('Alt+ArrowUp')
        page.keyboard.press('Alt+ArrowUp')
        note1 = next(l for l in want.split('\n') if l.startswith('주: 2026년'))
        note2 = next(l for l in want.split('\n') if l.startswith('자료: 각국 중앙은행'))
        swapped = want.replace(f'{note1}\n{note2}\n', f'{note2}\n{note1}\n')
        saved('자료 줄에서 Alt+↑ 두 번 — 주 줄과 차례만 바뀐다 (표의 행으로 들어가지 않는다)', swapped)
        settle()
        expect(page, '— 화면도 자료 줄이 먼저, 표의 행은 그대로', lambda: ex()[0]['srcs'][0]['text'].startswith('자료:') and ex()[0]['rows'] == ['미국', '유로 지역', '한국', '일본'], lambda: ex()[0])
        undo('— Ctrl+Z 로 되돌린다', want)

        page.locator('#lec-view td', has_text='유로 지역').first.click()
        page.keyboard.press('Delete')
        page.keyboard.press('Delete')
        cut = want.replace('| 유로 지역 | 3.00 | 2.00 | 2.00 |\n', '')
        saved("'유로 지역' 행에서 Delete 두 번 — 그 행만 지운다", cut)
        settle()
        expect(page, '— 주·자료는 표 아래 그대로', lambda: ex()[0]['rows'] == ['미국', '한국', '일본'] and len(ex()[0]['srcs']) == 2, lambda: ex()[0])
        undo('— Ctrl+Z 로 되돌린다', want)

        print('[5. 캡션 없는 표의 자료 줄 아래에 새 문단]')
        page.locator('#lec-view p.lec-source', has_text='금융투자협회').click()
        page.keyboard.press('Shift+Enter')
        expect(page, '자료 줄에서 Shift+Enter — 빈 칸 하나가 열린다', lambda: page.evaluate(EDITING) == [''], lambda: page.evaluate(EDITING))
        page.keyboard.type('10년물은 연말 종가 기준이다.')
        page.keyboard.press('Enter')
        want = want + '\n10년물은 연말 종가 기준이다.\n'
        saved('— 새 문단은 빈 줄을 두고 자료 줄 아래에', want)
        settle()
        expect(page, '— 화면: 표의 행도 자료 줄도 아닌 보통 문단', lambda: page.evaluate(LOOSE) == [{'rows': ['국채 10년'], 'next': '자료: 금융투자협회 (2025.12)', 'source': True, 'bg': TRANSPARENT,
               'after': '10년물은 연말 종가 기준이다.', 'afterSource': False}], lambda: page.evaluate(LOOSE))

        print('[6. 인쇄·html·Word]')
        page.emulate_media(media='print')
        page.wait_for_timeout(300)
        pr = ex()
        check('인쇄 — 캡션 10pt, 주·자료는 표 아래 (표의 행이 아니다)', all(abs(x['capSize'] - 10 * 4 / 3) < 0.6 for x in pr) and pr[0]['rows'] == ['미국', '유로 지역', '한국', '일본'] and len(pr[0]['srcs']) == 2,
              [(x['capSize'], x['rows'], len(x['srcs'])) for x in pr])
        page.emulate_media(media='screen')
        page.wait_for_timeout(200)

        page.keyboard.press('Escape')
        page.locator('#lec-view').click(button='right', position={'x': 6, 'y': 6})
        page.wait_for_selector('#lec-menu:not([hidden])')
        page.locator('#lec-menu button', has_text='html로 저장…').click()
        page.wait_for_selector('#lec-print:not([hidden])')
        frame = page.frame_locator('#lec-print-frame')
        expect(page, 'html 미리보기가 뜬다', lambda: frame.locator('article.md-body h1').count() == 1, ms=20000)
        hx = frame.locator('article.md-body').evaluate("""(a) => ({ rows: [...a.querySelectorAll('table')].map((t) => t.tBodies[0].rows.length),
          inTable: [...a.querySelectorAll('td')].some((c) => /^(주|자료):/.test(c.textContent.trim())), srcs: [...a.querySelectorAll('p.lec-source')].length })""")
        check('html — 표의 행에 주·자료가 없다, 주·자료 줄은 표 아래', hx['rows'] == [4, 2, 2, 1] and not hx['inTable'] and hx['srcs'] >= 6, hx)
        page.click('#lec-print-close')
        until(page, lambda: page.is_hidden('#lec-print'))

        page.locator('#lec-view').click(button='right', position={'x': 6, 'y': 6})
        page.wait_for_selector('#lec-menu:not([hidden])')
        page.locator('#lec-menu button', has_text='Word로 저장…').click()
        page.wait_for_selector('#lec-print:not([hidden])')
        made = until(page, lambda: page.is_enabled('#lec-print-docx') and page.is_hidden('#lec-print-wait'), 90000)
        check('Word 파일을 만든다', made, page.inner_text('#lec-print-docx-info'))
        with page.expect_download() as dl:
            page.click('#lec-print-docx')
        data = Path(dl.value.path()).read_bytes()
        xml = zipfile.ZipFile(BytesIO(data)).read('word/document.xml').decode('utf-8')
        tbls = tables_xml(xml)
        trs = [len(re.findall(r'<w:tr[ >]', t)) for t in tbls]
        check('Word — 표 넷, 행은 머리행과 본문 행만', trs == [5, 3, 3, 2], trs)
        check('— 주·자료는 표 밖의 문단', not any(re.search(r'(주|자료): ', texts(t)) for t in tbls) and '자료: OECD Economic Outlook' in texts(xml) and '주: 2026년은' in texts(xml))
        check('— 주·자료는 표마다 Source 양식 문단 하나 (주와 자료는 줄바꿈)', len(re.findall(r'<w:pStyle w:val="Source"/>', xml)) == 4, len(re.findall(r'<w:pStyle w:val="Source"/>', xml)))
        check('— 프로젝트에는 아무것도 쓰지 않는다', not list(proj.rglob('*.docx')))
        page.keyboard.press('Escape')
        until(page, lambda: page.is_hidden('#lec-print'))
        check('여기까지 파일은 사람이 고친 것만', src() == want)

        print('[7. 문서 점검 — 붙여 쓴 주·자료]')
        expect(page, "상태줄에 '점검 4곳' — 붙여 쓴 표 셋과 캡션 없는 표 (다른 표는 캡션을 쓴다)", lambda: label() == '점검 4곳', label)
        page.locator('#lec-st-lint').click()
        page.wait_for_selector('#lec-menu:not([hidden]) .menu-head', timeout=3000)
        rows = page.evaluate("[...document.querySelectorAll('#lec-menu button[data-i]')].map((e) => e.textContent.trim())")
        glued = [r for r in rows if '표에 붙어 있습니다' in r]
        check("목록 — 세 곳 모두 '주·자료 줄이 표에 붙어 있습니다', 줄 번호는 첫 주·자료 줄", len(glued) == 3 and [r.split('행')[0] for r in glued] == [str(line_of(note1)), str(line_of('| 주: 근원물가 기준 | | |')), str(line_of('자료: 금융투자협회 (2025.12)'))], rows)
        check('— 캡션 없는 표도 (고치기는 빈 캡션 줄)', any('캡션' in r for r in rows if r not in glued), rows)
        check('— 고치기 단추가 넷', page.locator('#lec-menu .menu-side').count() == 4, page.locator('#lec-menu .menu-side').count())
        page.locator('#lec-menu .menu-row', has_text=f"{line_of('| 주: 근원물가 기준 | | |')}행").locator('.menu-side').click()
        before = want
        want = want.replace('| 주요국 평균 | 2.6 | 2.3 |\n| 주: 근원물가 기준 | | |\n| 자료: OECD Economic Outlook (2025.12) | | |\n',
                            '| 주요국 평균 | 2.6 | 2.3 |\n\n주: 근원물가 기준\n자료: OECD Economic Outlook (2025.12)\n')
        saved('표 2 를 고친다 — 빈 줄을 넣고 칸에 넣은 행은 글 줄로', want)
        expect(page, "— '점검 3곳'", lambda: label() == '점검 3곳', label)
        expect(page, '— 화면은 그대로 (본문 행 둘, 주·자료는 표 아래)', lambda: ex()[1]['rows'] == ['미국', '주요국 평균'] and '주: 근원물가 기준' in ex()[1]['srcs'][0]['text'] and 'OECD' in ' '.join(s['text'] for s in ex()[1]['srcs']),
               lambda: ex()[1])
        undo('— Ctrl+Z 로 되돌린다', before)
        expect(page, "— 다시 '점검 4곳'", lambda: label() == '점검 4곳', label)
        page.keyboard.press('Control+y')
        saved('— Ctrl+Y 로 다시', want)
        settle()
        for _ in range(2):
            page.locator('#lec-st-lint').click()
            page.wait_for_selector('#lec-menu:not([hidden]) .menu-head', timeout=3000)
            page.locator('#lec-menu .menu-row', has_text='표에 붙어 있습니다').first.locator('.menu-side').click()
            page.wait_for_timeout(400)
            settle()
        want = want.replace(f'| 일본 | 0.25 | 0.75 | 1.00 |\n{note1}', f'| 일본 | 0.25 | 0.75 | 1.00 |\n\n{note1}')
        want = want.replace('| 국채 10년 | 2.85 |\n자료: 금융투자협회', '| 국채 10년 | 2.85 |\n\n자료: 금융투자협회')
        saved('나머지 둘도 고친다 — 표와 주·자료 사이에 빈 줄', want)
        expect(page, "— 남은 것은 캡션 없는 표 하나 ('점검 1곳')", lambda: label() == '점검 1곳', label)
        got = ex()
        check('— 고친 뒤에도 화면은 같다 (본문 행, 주·자료는 표 아래·배경 없음)', [x['rows'] for x in got] == [['미국', '유로 지역', '한국', '일본'], ['미국', '주요국 평균'], ['엔', '원']]
              and all(s['bg'] == TRANSPARENT for x in got for s in x['srcs']), got)

        print('[8. 창을 좁힌다]')
        page.set_viewport_size({'width': 540, 'height': 920})
        page.wait_for_timeout(500)
        t3 = ex()[2]
        check('긴 캡션은 두 줄로 감긴다', t3['capLines'] == 2, t3['capLines'])
        check('— 옆으로 넘치지 않는다', not page.evaluate(STYLE)['overflow'])
        page.set_viewport_size({'width': 1300, 'height': 920})
        page.wait_for_timeout(300)

        print('[9. Lectern 슬라이드]')
        page.evaluate(OPEN, '발표.md')
        until(page, lambda: page.locator('#lec-view .lec-cell .lec-exhibit').count() == 1, ms=20000)
        page.wait_for_timeout(400)
        sl = page.evaluate("""() => { const box = document.querySelector('#lec-view .lec-cell .lec-exhibit'); const t = box.querySelector('table'); const cap = box.querySelector('.lec-caption');
          const s = box.querySelector('p.lec-source'); const raw = getComputedStyle(document.querySelector('#lec-view .lec-slide')).getPropertyValue('--t-body').trim();
          const body = parseFloat(raw) * (raw.endsWith('px') ? 0.75 : 1);   // pt
          return { rows: t.tBodies[0].rows.length, src: s?.textContent.trim(), cap: parseFloat(getComputedStyle(cap).fontSize), body, weight: +getComputedStyle(cap).fontWeight,
            warn: [...document.querySelectorAll('#lec-view .lec-slide')].map((x) => x.dataset.issues || '').join(' ') }; }""")
        check('칸 안의 붙여 쓴 자료 줄도 표 밖 — 표의 행은 둘', sl['rows'] == 2 and sl['src'] == '자료: 각국 중앙은행 (2025.11)', sl)
        check('— 슬라이드의 캡션은 전과 같다 (본문의 1.1배, 굵게)', sl['weight'] == 700 and sl['body'] > 0 and abs(sl['cap'] * 0.75 - sl['body'] * 1.1) < 0.3, sl)
        check("— '본문이 작습니다' 점검에 걸리지 않는다", '작습니다' not in sl['warn'], sl['warn'])

        print("[10. 설정 창 'AI 도구' — 이 폴더의 예전 요약]")
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        page.click('#lec-settings .set-nav button[data-set="ai"]')
        page.check('#lec-settings input[name="ai_scope_guide"][value="folder"]')
        until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiguide-files'), ms=8000)
        rows = page.evaluate(ROWS, '#lec-aiguide-files')
        check('이 폴더의 CLAUDE.md: 바꿈 — 예전 판의 요약 (표의 주·자료를 말한다)', bool(rows) and rows[0][0] == '바꿈' and rows[0][1].endswith('CLAUDE.md') and rows[0][2] == OLD_ROW, rows)
        page.keyboard.press('Escape')
        rules.write_text(OLD_SUMMARY.replace('<!-- lectern-summary: 4 -->', f'<!-- lectern-summary: {NOW} -->'), encoding='utf-8', newline='\n')
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiguide-files'), ms=8000)
        rows = page.evaluate(ROWS, '#lec-aiguide-files')
        check('새 요약(판 표시)으로 바꾸면 — 예전 판 알림이 없다', bool(rows) and rows[0][2] != OLD_ROW, rows)
        page.keyboard.press('Escape')

        print('[11. 끝]')
        check('보고서는 사람이 고른 고침만', src() == want)
        check('화면 스크립트 오류 없음', not errors, errors[:5])
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
