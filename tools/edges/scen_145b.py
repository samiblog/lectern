"""0.145.0 사람 시나리오 둘 — 결산 보고서의 표를 다듬어 내고, 그 보고서를 마인드맵으로 회의에 띄우는 연구원의 하루 (표 스타일 D267, 마인드맵 스타일 D268).

1. AI 가 쓴 보고서 — 표가 여섯(캡션·자료 줄·강조글·박스글·좁은 표·넓은 표). 문서의 표 모두를 5 로, 결산 표만 8 로.
2. AI 도 고친다 — 번호로, 이름으로, 영어로, 틀린 번호로. 화면이 따라오고 틀린 것은 문서의 것을 따른다.
3. 표를 다듬는다 — 행과 열을 더하고 지우고, 칸을 고치고, 표 위아래에 글을 넣어도 표시 줄은 표에 붙어 있다.
4. 되돌리기 — 스타일·행·칸을 고친 뒤 Ctrl+Z 를 거듭 눌러 처음 글까지.
5. 윈도우 줄바꿈과 BOM 이 있는 문서, 맨 앞 설정이 있는 문서, 표로 시작하는 문서.
6. 끊김 — 저장하지 못하면 알리고 파일은 그대로, 이어지면 된다. 보기만 하는 문서(예제)에는 쓰지 않는다.
7. 내기 — html·지면 틀 모두·Word·인쇄 모양에 고른 모양이 남고, 표시 글은 어디에도 나오지 않는다.
8. 회의 — 마인드맵 스타일을 9~16 으로 바꿔 가며, 표를 옮기고 지우면 표시 줄이 함께 간다. 나란히·어두운 스타일.
9. 다른 창과 다시 열기 — 설정의 표 스타일이 이어진다."""
import json
import re
import tempfile
import traceback
import zipfile
from io import BytesIO
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, menu_pick, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen145b-'))
proj = base / '결산 과제'
config = base / 'config'
proj.mkdir()
config.mkdir()
WIDE = '| 부서 | ' + ' | '.join(f'{m}월' for m in range(1, 13)) + ' | 합계 |\n|' + '---|' * 14 + '\n' + ''.join(f'| {d}팀 | ' + ' | '.join(str(100 + i * k) for i in range(12)) + f' | {1200 + 66 * k} |\n' for k, d in enumerate(('자원', '금융', '물류', '에너지'), 1))
SUM = '| 항목 | 예산 | 집행 |\n|---|---:|---:|\n| 인건비 | 120 | 118 |\n| 연구비 | 80 | 66 |\n| 합계 | 200 | 184 |\n'
DRAFT = f"""# 2026년 결산 보고

예산의 92%를 썼다.

## 1. 집행

- 집행률이 올랐음

표 1. 항목별 집행

{SUM}
자료: 재무팀 (2026)

표 2. 달마다의 집행

{WIDE}
주: 잠정치

## 2. 살펴볼 것

> [!NOTE]
> 작은 표다.
>
> | 구분 | 값 |
> |---|---|
> | 가 | 1 |

<!-- box -->
**박스 1. 지난해와 견줌**

| 해 | 집행률 |
|---|---|
| 2025 | 88 |
| 2026 | 92 |
<!-- /box -->

끝 글이다.
"""
doc = proj / '결산.md'
win = proj / '윈도우.md'
first = proj / '표부터.md'
front = proj / '설정.md'


def write(path, s):
    path.write_bytes(s.encode('utf-8'))


def text(path=doc):
    return path.read_bytes().decode('utf-8')


write(doc, DRAFT)
WIN = '\ufeff# 점검\r\n\r\n' + SUM.replace('\n', '\r\n') + '\r\n끝\r\n'
write(win, WIN)
write(first, SUM + '\n글\n')
write(front, '---\n기관: 자원팀\n---\n\n# 제목\n\n' + SUM)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

KEYS = ['', 'lines', 'stripe', 'solid', 'soft', 'grid', 'first', 'total', 'air', 'dense']
STYLES = f"() => [...document.querySelectorAll('#lec-view .table-wrap table')].map((t) => {json.dumps(KEYS)}.findIndex((k) => k && t.classList.contains('lec-ts-' + k)) + 1 || 1)"
VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
TOAST = "() => { const x = document.querySelector('#lec-toast'); return x && !x.hidden ? x.textContent : ''; }"
MAP = "() => { const m = window.__S?.pane?.docmap?.box; return !!m?.isConnected && !m.classList.contains('dm-settling') && !m.querySelector('.dm-gone'); }"
extra = []


def boot(page, url):
    page.set_default_timeout(8000)
    page.on('pageerror', lambda e: extra.append(str(e)[:300]))
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")


def go(page, name):
    page.evaluate(f"() => window.__emit('open', {{ type: 'doc', path: {json.dumps(name)} }})")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{name}', ms=10000)
    until(page, f"() => window.__S.pane.source?.path === {json.dumps(name)}", ms=8000)
    page.wait_for_timeout(250)


def menu(page, nth, label, row=0):
    page.locator('#lec-view .table-wrap table').nth(nth).locator('tbody tr').nth(row).locator('td').first.click(button='right')
    page.wait_for_selector('#lec-menu:not([hidden])')
    return menu_pick(page, label)


def style(page, nth, n, every=False):
    menu(page, nth, '표 스타일…')
    until(page, "() => !document.querySelector('#lec-tpick').hidden")
    if every:
        page.check('#lec-tpick input[value="all"]')
    page.click(f'#lec-tpick .dpick-card[data-n="{n}"]')


def styles(page, name, want):
    expect(page, name, lambda: page.evaluate(STYLES) == want, lambda: page.evaluate(STYLES))


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1360, 'height': 900})
        boot(page, url)
        page.on('dialog', lambda d: d.accept())

        print('[1. 받은 보고서]')
        go(page, '결산.md')
        check('표 넷이 기본', page.evaluate(STYLES) == [1, 1, 1, 1], page.evaluate(STYLES))
        style(page, 0, 5, every=True)
        styles(page, '문서의 표 모두 — 강조글·박스글 안의 표까지', [5, 5, 5, 5])
        style(page, 0, 8)
        styles(page, '결산 표만 합계 강조', [8, 5, 5, 5])
        style(page, 2, 2)
        styles(page, '강조글 안의 표', [8, 5, 2, 5])
        style(page, 3, 10)
        styles(page, '박스글 안의 표', [8, 5, 2, 10])
        s = text()
        check('줄은 저마다의 자리에', '# 2026년 결산 보고\n\n<!-- 모든 표: 스타일 5 옅은 머리행 -->\n\n예산' in s and '항목별 집행\n\n<!-- 표: 스타일 8 합계 강조 -->\n| 항목' in s and '>\n> <!-- 표: 스타일 2 세 줄 -->\n> | 구분' in s and '견줌**\n\n<!-- 표: 스타일 10 촘촘하게 -->\n| 해' in s, s)
        check('강조글과 박스글은 그대로 상자', page.evaluate("() => [document.querySelectorAll('#lec-view .table-wrap table')[2].closest('blockquote, .markdown-alert, [class*=\"alert\"]') !== null, document.querySelectorAll('#lec-view .table-wrap table')[3].closest('.lec-textbox, .textbox, [class*=\"textbox\"]') !== null]") == [True, True])
        wide = page.evaluate("() => { const t = document.querySelectorAll('#lec-view .table-wrap table')[1], w = t.parentElement; return [w.scrollWidth - w.clientWidth, Math.round(t.getBoundingClientRect().width), Math.round(w.getBoundingClientRect().width)]; }")
        check('넓은 표도 칸 안에 (넘치면 표 상자만 옆으로)', wide[2] <= 1360 and page.evaluate("() => document.querySelector('#lec-view').scrollWidth <= document.querySelector('#lec-view').clientWidth + 1"), wide)
        check('캡션과 자료·주는 제 모양', page.evaluate("() => { const v = document.querySelector('#lec-view').innerText; return v.includes('표 1. 항목별 집행') && v.includes('자료: 재무팀') && v.includes('주: 잠정치') && !v.includes('스타일'); }"))
        styled = text()

        print('[2. AI 도 고친다]')
        write(doc, styled.replace('<!-- 표: 스타일 8 합계 강조 -->', '<!-- 표: 스타일 격자 -->').replace('<!-- 모든 표: 스타일 5 옅은 머리행 -->', '<!-- all tables: style 3 -->').replace('> <!-- 표: 스타일 2 세 줄 -->', '> <!-- 표: 스타일 12 -->').replace('스타일 10 촘촘하게', '스타일 4 진한 머리행 (제안용)'))
        styles(page, '이름·영어·틀린 번호·덧붙인 말', [6, 3, 3, 4])
        style(page, 0, 7)
        expect(page, 'AI 가 이름으로 쓴 줄도 번호와 이름으로 바꾼다', lambda: '<!-- 표: 스타일 7 첫 열 강조 -->\n| 항목' in text() and '격자' not in text(), text)
        style(page, 2, 9, every=True)
        expect(page, '영어로 쓴 문서의 줄은 그 자리에서 바뀐다 — 둘이 되지 않는다', lambda: len(re.findall('모든 표:|all tables:', text())) == 1 and '스타일 9 넓은 간격' in text(), text)
        styles(page, '문서의 것을 9 로 — 고른 표의 틀린 줄은 걷고 따로 고른 표는 그대로', [7, 9, 9, 4])
        write(doc, styled)
        styles(page, '처음 고른 것으로', [8, 5, 2, 10])

        print('[3. 표를 다듬는다]')
        until(page, f"() => window.__S.pane.source?.lines?.some((x) => x.includes('스타일 8 합계'))")
        menu(page, 0, '아래에 행 더하기', row=1)
        expect(page, '행 더하기 — 줄은 표 위에 그대로', lambda: '<!-- 표: 스타일 8 합계 강조 -->\n| 항목 | 예산 | 집행 |\n|---|---:|---:|\n| 인건비' in text() and '| 연구비 | 80 | 66 |\n|  |  |  |\n| 합계' in text(), text)
        until(page, "() => document.querySelectorAll('#lec-view .table-wrap table')[0].tBodies[0].rows.length === 4")
        page.wait_for_timeout(300)
        page.locator('#lec-view .table-wrap table').nth(0).locator('tbody tr').nth(2).locator('td').first.click()
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view .lec-line-edit')
        page.keyboard.type('여비')
        page.keyboard.press('Enter')
        expect(page, '새 행의 칸을 채운다', lambda: '| 여비 |' in text(), text)
        page.keyboard.press('Escape')
        styles(page, '모양도 그대로', [8, 5, 2, 10])
        check('합계 행은 여전히 마지막 행만', page.evaluate("() => [...document.querySelectorAll('#lec-view .table-wrap table')[0].tBodies[0].rows].map((r) => r.classList.contains('lec-sum'))") == [False, False, False, True])
        menu(page, 0, '오른쪽에 열 더하기')
        expect(page, '열 더하기', lambda: re.search(r'<!-- 표: 스타일 8 합계 강조 -->\n\| 항목 \|\s*\| 예산', text()) is not None, text)
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        styles(page, '열을 더해도', [8, 5, 2, 10])
        page.locator('#lec-view h2').first.click()
        page.keyboard.press('Shift+Enter')
        page.wait_for_selector('#lec-view .lec-line-edit')
        page.keyboard.type('새 문단이다.')
        page.keyboard.press('Enter')
        page.wait_for_timeout(500)
        page.keyboard.press('Escape')
        expect(page, '위에 글을 더해도 표시 줄은 표와 함께', lambda: '새 문단이다.' in text() and '항목별 집행\n\n<!-- 표: 스타일 8 합계 강조 -->\n| 항목' in text(), text)

        print('[4. 되돌리기]')
        page.wait_for_timeout(400)
        for _ in range(12):
            if text() == styled:
                break
            page.keyboard.press('Control+z')
            page.wait_for_timeout(500)
        check('Ctrl+Z 를 거듭 — 다듬기 전으로', text() == styled, text()[:700])

        print('[5. 여러 꼴의 문서]')
        go(page, '윈도우.md')
        style(page, 0, 4)
        expect(page, '윈도우 줄바꿈과 BOM 그대로', lambda: text(win) == WIN.replace('| 항목', '<!-- 표: 스타일 4 진한 머리행 -->\r\n| 항목', 1), lambda: repr(text(win))[:300])
        go(page, '표부터.md')
        style(page, 0, 6, every=True)
        expect(page, '표로 시작하는 문서 — 맨 위에', lambda: text(first).startswith('<!-- 모든 표: 스타일 6 격자 -->\n\n| 항목'), lambda: text(first)[:200])
        styles(page, '표로 시작하는 문서의 모양', [6])
        style(page, 0, 2)
        expect(page, '그 위에 표의 줄도', lambda: text(first).startswith('<!-- 모든 표: 스타일 6 격자 -->\n\n<!-- 표: 스타일 2 세 줄 -->\n| 항목'), lambda: text(first)[:200])
        styles(page, '표의 줄이 이긴다', [2])
        go(page, '설정.md')
        style(page, 0, 3, every=True)
        expect(page, '맨 앞 설정은 건드리지 않는다', lambda: text(front).startswith('---\n기관: 자원팀\n---\n\n# 제목\n\n<!-- 모든 표: 스타일 3 줄무늬 -->\n\n| 항목'), lambda: text(front)[:200])

        print('[6. 끊김]')
        go(page, '결산.md')
        page.route('**/api/save', lambda r: r.abort())
        style(page, 1, 6)
        page.wait_for_timeout(700)
        check('저장하지 못하면 알리고 파일은 그대로', text() == styled and page.evaluate(TOAST) != '' and '표 스타일 6' not in page.evaluate(TOAST), page.evaluate(TOAST))
        page.unroute('**/api/save')
        page.keyboard.press('Escape')
        style(page, 1, 6)
        styles(page, '이어지면 된다', [8, 6, 2, 10])
        page.keyboard.press('Control+z')
        styles(page, '되돌리고', [8, 5, 2, 10])

        print('[7. 내기]')
        html = page.evaluate("() => import('/static/js/mdhtml.js').then(async (m) => (await m.buildMdHtml(window.__S.pane, '결산.md', { printCss: '' })).text ?? '')")
        check('html', all(f'lec-ts-{k}' in html for k in ('total', 'soft', 'lines', 'dense')) and '스타일 8' not in html and 'data-ts' not in html)
        rows = page.evaluate("""() => import('/static/js/layout.js').then(async (m) => { const out = []; for (const info of await m.listLayouts(true)) { const r = await m.buildLayoutHtml(window.__S.pane, '결산.md', info);
          const d = new DOMParser().parseFromString(r.text, 'text/html'); const t = [...d.querySelectorAll('.md-body table')]; out.push([info.id, t.filter((x) => x.classList.contains('lec-ts')).length, d.body.textContent.includes('스타일 8')]); } return out; })""")
        check('지면 틀 모두에 네 표의 모양', len(rows) >= 18 and all(r[1] == 4 and not r[2] for r in rows), [r for r in rows if r[1] != 4 or r[2]])
        token = page.evaluate("() => import('/static/js/api.js').then(async (m) => { const r = await m.postJSON('/api/export/docx', { p: window.__S.tab.id, path: '결산.md', style: '' }); return r.token || JSON.stringify(r); })")
        xml = zipfile.ZipFile(BytesIO(page.request.get(f'{url}/export-file/{token}.docx').body())).read('word/document.xml').decode('utf-8')
        check('Word — 표마다, 표시 글은 없다', len(re.findall('<w:tbl>', xml)) >= 4 and '스타일 8' not in xml and '모든 표' not in xml, len(xml))
        page.emulate_media(media='print')
        ink = page.evaluate("() => [...document.querySelectorAll('#lec-view .table-wrap table')].map((t) => getComputedStyle(t.querySelector('th')).color)")
        page.emulate_media(media='screen')
        check('인쇄 — 머리행의 글은 먹색', all(max(int(x) for x in re.findall(r'\d+', c)[:3]) < 90 for c in ink), ink)

        print('[8. 회의]')
        page.click('#lec-docmap-mode [data-mode="map"]')
        until(page, MAP)
        page.wait_for_timeout(500)
        whole = page.evaluate("() => document.querySelector('.lec-docmap').textContent")
        check('가지에 표시 글이 없고 표는 캡션으로', '스타일' not in re.sub('스타일 견본', '', page.evaluate("() => [...document.querySelectorAll('.dm-n')].map((x) => x.textContent).join(' ')")) and '표 1. 항목별 집행' in whole)
        page.click('[data-dm-act="looks"]')
        seen = {}
        for n in range(9, 17):
            page.click(f'[data-dm-look="{n}"]')
            until(page, f"() => document.querySelector('.dm-look.on')?.dataset.dmLook === '{n}'")
            page.wait_for_timeout(250)
            seen[n] = page.evaluate("() => { const s = document.querySelector('.dm-svg'); const cut = [...document.querySelectorAll('.dm-n')].filter((e) => e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflow === 'hidden').length; return [s.dataset.look, document.querySelectorAll('.dm-n').length, cut]; }")
        check('9~16 — 저마다 다른 모양, 가지 수는 같고 잘린 글이 없다', len({v[0] for v in seen.values()}) == 8 and len({v[1] for v in seen.values()}) == 1 and not any(v[2] for v in seen.values()), seen)
        page.keyboard.press('Escape')
        if not page.evaluate("() => document.querySelector('.dm-looks').hidden"):
            page.click('[data-dm-act="looks"]')
        page.locator('.dm-n', has_text='표 1. 항목별 집행').first.click()
        page.keyboard.press('Alt+ArrowDown')
        expect(page, '마인드맵에서 표를 아래로 — 표시 줄·캡션·자료가 함께', lambda: re.search(r'잠정치\n\n표 \d\. 항목별 집행\n\n<!-- 표: 스타일 8 합계 강조 -->\n\| 항목', text()) is not None, text)
        page.wait_for_timeout(500)
        page.locator('.dm-n', has_text='항목별 집행').first.click()
        page.keyboard.press('Delete')
        expect(page, '지우면 표시 줄도', lambda: '항목별 집행' not in text() and '스타일 8' not in text() and '모든 표: 스타일 5' in text(), text)
        page.keyboard.press('Control+z')
        expect(page, '되돌리면 함께 돌아온다', lambda: '<!-- 표: 스타일 8 합계 강조 -->\n| 항목' in text(), text)
        page.click('#lec-docmap-mode [data-mode="split"]')
        page.evaluate("() => import('/static/js/theme.js').then((m) => m.useStyle('dark'))")
        until(page, MAP)
        page.wait_for_timeout(500)
        both = page.evaluate("() => [document.querySelector('.dm-svg')?.dataset.look, document.querySelectorAll('#lec-view table.lec-ts').length]")
        check('나란히·어두운 스타일 — 마인드맵과 표가 모두 제 모양', both == ['paper', 4], both)
        page.click('#lec-docmap-mode [data-mode="text"]')

        print('[9. 다른 창과 다시 열기]')
        other = b.new_page(viewport={'width': 1200, 'height': 800})
        boot(other, url)
        go(other, '윈도우.md')
        write(win, WIN)
        styles(other, '표시 줄이 없는 문서', [1])
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ table_style: 7 }))")
        styles(other, '다른 창도 설정을 따른다', [7])
        other.reload()
        other.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        other.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
        go(other, '윈도우.md')
        styles(other, '다시 열어도', [7])
        check('마인드맵 스타일도 남는다', json.loads((config / 'config.json').read_text(encoding='utf-8')).get('docmap_style') == 16)
        check('설정만 바꾼 문서의 글은 그대로', text(win) == WIN)
        check('화면 오류가 없다', not extra, extra)
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False, traceback.format_exc()[-300:])
finally:
    stop(server, base)
report()
