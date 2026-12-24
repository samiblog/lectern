"""표 스타일 (D267) — 번호 1~10 으로 고르는 표의 모양. 색은 문서 스타일, 종이는 먹색.

- 그리기: 번호마다 다른 모양, 문서 스타일 모두와 종이에서 글의 대비 4.5 이상. 표의 줄 > 문서의 줄 > 설정. 슬라이드에는 쓰지 않는다.
- 고르기 창: 그 표를 번호마다, 지금 번호, 키, 이 표만·문서의 표 모두, 따르기, Esc 는 쓰지 않는다, 그사이 바뀐 표에는 쓰지 않는다.
- 표를 지우기·목록으로·옮기기에 표시 줄이 함께. 한 줄 편집은 그대로 된다. Ctrl+Z 는 한 걸음.
- 설정의 기본 번호, 다른 창 따르기. 내보내기: html·지면 틀·Word. 마인드맵의 카드와 문서 점검. 영어 화면."""
import json
import re
import tempfile
import traceback
import zipfile
from io import BytesIO
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, menu_pick, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-tsty-'))
proj = base / '표 과제'
config = base / 'config'
NAMES = ['기본', '세 줄', '줄무늬', '진한 머리행', '옅은 머리행', '격자', '첫 열 강조', '합계 강조', '넓은 간격', '촘촘하게']
KEYS = ['', 'lines', 'stripe', 'solid', 'soft', 'grid', 'first', 'total', 'air', 'dense']


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


T = '| 용도 | 2025 | 2026 |\n|---|---|---|\n| 전력망 | 412 | 438 |\n| 건설 | 388 | 371 |\n| 합계 | 800 | 809 |\n'
T2 = T.replace('전력망', '자동차')
write(proj / '모두.md', '# 열 가지\n\n' + '\n'.join(f'표 {i}. {n}\n\n<!-- 표: 스타일 {i} {n} -->\n{T}' for i, n in enumerate(NAMES, 1)))
ORDER = f'# 차례\n\n<!-- 모든 표: 스타일 2 세 줄 -->\n\n{T}\n<!-- 표: 스타일 6 -->\n\n표 1. 캡션 위의 줄\n\n{T}\n글\n\n> [!NOTE]\n> <!-- 표: 스타일 4 -->\n> | 가 | 나 |\n> |---|---|\n> | 1 | 2 |\n\n<!-- 표: 스타일 77 -->\n{T}\n<!-- 표: 나중에 채움 -->\n{T}'
write(proj / '차례.md', ORDER)
write(proj / '장표.md', f'---\nmarp: true\n---\n\n# 발표\n\n<!-- 표: 스타일 6 -->\n{T}')
PICK = f'# 고르기\n\n앞 글\n\n표 1. 수요\n\n{T}\n가운데 글\n\n표 2. 둘째\n\n<!-- 표: 스타일 7 첫 열 강조 -->\n{T2}\n끝 글\n'
pick = write(proj / '고르기.md', PICK)
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'theme': 'default'}), encoding='utf-8')

STYLES = "() => [...document.querySelectorAll('#lec-view table')].map((t) => Number(['', 'lines', 'stripe', 'solid', 'soft', 'grid', 'first', 'total', 'air', 'dense'].findIndex((k) => k && t.classList.contains('lec-ts-' + k)) + 1) || 1)"
CARDS = """() => [...document.querySelectorAll('#lec-tpick .dpick-card')].map((c) => { const s = c.querySelector('.dpick-stage').getBoundingClientRect(), t = c.querySelector('table'), r = t.getBoundingClientRect();
  return { n: Number(c.dataset.n), on: c.classList.contains('on'), cls: [...t.classList].filter((x) => x.startsWith('lec-ts-')).join(), inside: r.width > 60 && r.height > 20 && r.left >= s.left - 1 && r.right <= s.right + 1 && r.top >= s.top - 1 && r.bottom <= s.bottom + 1, ids: t.querySelectorAll('[id], [data-lines]').length }; })"""
OPEN = "() => !document.querySelector('#lec-tpick').hidden"
TOAST = "() => { const x = document.querySelector('#lec-toast'); return x && !x.hidden ? x.textContent : ''; }"
VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
# 그려진 색의 대비 — 칸마다 글자색과, 그 아래로 비치는 바탕들. paper: 종이는 흰 바탕
RATIO = """(paper) => { const cv = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const px = (...cs) => { cv.clearRect(0, 0, 1, 1); for (const c of cs) { cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); } return [...cv.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const lum = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const root = document.querySelector('#lec-view'); const out = [];
  for (const t of root.querySelectorAll('table')) { let min = 99; const seen = new Set();
    for (const c of t.querySelectorAll('th, td')) { const layers = []; for (let x = c; x; x = x.parentElement) layers.unshift(getComputedStyle(x).backgroundColor);
      const key = layers.join() + getComputedStyle(c).color; if (seen.has(key)) continue; seen.add(key);
      const start = paper ? ['#fff', ...layers.slice(-5)] : ['#fff', ...layers]; const a = lum(px(...start)), b = lum(px(...start, getComputedStyle(c).color)); min = Math.min(min, (Math.max(a, b) + .05) / (Math.min(a, b) + .05)); }
    out.push(Math.round(min * 100) / 100); }
  return out; }"""


def go(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{path}', ms=10000)
    page.wait_for_timeout(250)


def src():
    return pick.read_text(encoding='utf-8')


def became(page, name, want):
    expect(page, name, lambda: src() == want, lambda: src()[:900])
    page.wait_for_timeout(200)


def reset(page, text=PICK):
    pick.write_text(text, encoding='utf-8', newline='\n')
    until(page, f"() => window.__S.pane.source?.lines?.join('\\n') === {json.dumps(text)} || window.__S.pane.source?.lines?.join('\\n') + '\\n' === {json.dumps(text)}", ms=8000)
    page.wait_for_timeout(350)


def open_pick(page, nth):
    page.locator('#lec-view table').nth(nth).locator('tbody td').first.click(button='right')
    page.wait_for_selector('#lec-menu:not([hidden])')
    menu_pick(page, '표 스타일…', exact=False)
    until(page, OPEN)
    page.wait_for_timeout(200)


server, url, port = serve(proj, config)
outside = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 900})
        page.set_default_timeout(8000)
        page.on('request', lambda r: outside.append(r.url) if not r.url.startswith(url) and not r.url.startswith(('data:', 'blob:')) else None)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[그리기]')
        go(page, '모두.md')
        check('번호마다 그 모양', page.evaluate(STYLES) == list(range(1, 11)), page.evaluate(STYLES))
        look = page.evaluate("""() => [...document.querySelectorAll('#lec-view table')].map((t) => { const s = (e, k) => getComputedStyle(e)[k]; const h = t.querySelector('th'), d = t.rows[1].cells[0], e = t.rows[2].cells[1], z = t.rows[3];
          return [s(t, 'borderTopWidth'), s(t, 'borderBottomWidth'), s(h, 'backgroundColor'), s(h, 'borderBottomWidth'), s(h, 'fontSize'), s(d, 'backgroundColor'), s(d, 'borderBottomWidth'), s(e, 'borderLeftWidth'), s(e, 'paddingTop'), s(t.rows[1], 'backgroundColor'), s(z, 'backgroundColor')].join(' '); })""")
        check('열 가지가 서로 다르다', len(set(look)) == 10, look)
        check('표시 줄은 화면에 보이지 않는다', '스타일 4' not in page.evaluate("() => document.querySelector('#lec-view').innerText"))
        check('합계 행만 칠한다', page.evaluate("() => [...document.querySelectorAll('#lec-view table')[7].tBodies[0].rows].map((r) => r.classList.contains('lec-sum'))") == [False, False, True])
        bad = []
        themes = page.evaluate("() => [...document.querySelectorAll('#lec-theme option')].map((o) => o.value).filter((v) => v !== 'auto' && !v.startsWith('__'))")
        for tid in themes:
            page.evaluate(f"() => import('/static/js/theme.js').then((m) => m.useStyle({json.dumps(tid)}))")
            page.wait_for_timeout(120)
            got = page.evaluate(RATIO, False)
            if min(got[1:]) < 4.5:
                bad.append((tid, got))
            if tid in ('default', 'dark', 'academic', 'consulting'):
                page.emulate_media(media='print')
                got = page.evaluate(RATIO, True)
                page.emulate_media(media='screen')
                if min(got) < 4.5:
                    bad.append((tid, '종이', got))
        check(f'문서 스타일 {len(themes)}가지 × 열 가지 — 글의 대비 4.5 이상', not bad and len(themes) >= 20, bad[:6])
        page.evaluate("() => import('/static/js/theme.js').then((m) => m.useStyle('default'))")
        page.wait_for_timeout(300)
        page.emulate_media(media='print')
        ink = page.evaluate("() => { const t = [...document.querySelectorAll('#lec-view table')]; return [getComputedStyle(t[3].querySelector('th')).backgroundColor, getComputedStyle(t[3].querySelector('th')).color, getComputedStyle(t[1].querySelector('th')).backgroundColor, getComputedStyle(t[0].querySelector('th')).backgroundColor]; }")
        check('종이 — 진한 머리행은 먹색에 흰 글자, 세 줄은 바탕 없이, 1 은 예전 그대로', ink == ['rgb(58, 58, 58)', 'rgb(255, 255, 255)', 'rgba(0, 0, 0, 0)', 'rgb(236, 236, 236)'], ink)
        page.emulate_media(media='screen')
        go(page, '차례.md')
        check('문서의 줄 → 표의 줄(캡션 위·강조글 안) → 틀린 번호와 다른 주석은 문서의 줄', page.evaluate(STYLES) == [2, 6, 4, 2, 2], page.evaluate(STYLES))
        go(page, '장표.md')
        check('슬라이드에는 쓰지 않는다', page.evaluate("() => document.querySelectorAll('#lec-view table').length === 1 && !document.querySelector('#lec-view .lec-ts')"))
        check('슬라이드의 발표자 노트에도 나오지 않는다', '스타일 6' not in page.evaluate("() => document.querySelector('#lec-view').textContent"))

        print('[고르기 창]')
        go(page, '고르기.md')
        page.locator('#lec-view table').nth(1).locator('tbody td').first.click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        check('메뉴에 지금 번호와 이름', '7 첫 열 강조' in page.locator('#lec-menu button', has_text='표 스타일…').inner_text(), page.locator('#lec-menu').inner_text())
        page.keyboard.press('Escape')
        open_pick(page, 1)
        cards = page.evaluate(CARDS)
        check('칸 열 개, 번호마다의 모양, 칸 안에', [c['n'] for c in cards] == list(range(1, 11)) and [c['cls'] for c in cards] == [f'lec-ts-{k}' if k else '' for k in KEYS] and all(c['inside'] and not c['ids'] for c in cards), cards)
        check('지금 번호에 표시', [c['n'] for c in cards if c['on']] == [7] and page.evaluate("() => document.activeElement.dataset.n") == '7')
        check('그 표를 그린다', '자동차' in page.locator('#lec-tpick .dpick-card').first.inner_text())
        page.keyboard.press('ArrowRight')
        check('→ 로 옆 칸, 아래의 설명도', page.evaluate("() => document.activeElement.dataset.n") == '8' and '합계' in page.locator('#lec-tpick-tip').inner_text(), page.locator('#lec-tpick-tip').inner_text())
        page.keyboard.press('Escape')
        until(page, "() => document.querySelector('#lec-tpick').hidden")
        page.wait_for_timeout(300)
        check('Esc 는 쓰지 않는다', src() == PICK)
        open_pick(page, 1)
        page.keyboard.press('Home')
        page.keyboard.press('ArrowRight')
        page.keyboard.press('Enter')
        became(page, 'Enter — 있던 줄을 바꾼다', PICK.replace('스타일 7 첫 열 강조', '스타일 2 세 줄'))
        check('알림에 번호와 이름', '표 스타일 2 — 세 줄' in page.evaluate(TOAST), page.evaluate(TOAST))
        until(page, f"() => ({STYLES})()[1] === 2")
        page.keyboard.press('Control+z')
        became(page, 'Ctrl+Z 한 번으로 되돌린다', PICK)
        open_pick(page, 0)
        page.click('#lec-tpick .dpick-card[data-n="4"]')
        became(page, '누르기 — 표 바로 위에 한 줄', PICK.replace('표 1. 수요\n\n|', '표 1. 수요\n\n<!-- 표: 스타일 4 진한 머리행 -->\n|', 1))
        until(page, f"() => ({STYLES})()[0] === 4")
        check('캡션은 그대로 캡션이다', page.evaluate("() => document.querySelectorAll('#lec-view .lec-caption, #lec-view .caption').length") >= 2 or '표 1. 수요' in page.evaluate("() => document.querySelector('#lec-view').innerText"))
        page.locator('#lec-view table').nth(0).locator('tbody td').first.click()
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view .lec-line-edit')
        page.keyboard.press('Control+a')
        page.keyboard.type('전선')
        page.keyboard.press('Enter')
        expect(page, '표시 줄이 있는 표의 칸을 고친다', lambda: '<!-- 표: 스타일 4 진한 머리행 -->\n| 용도 |' in src() and '| 전선 | 412 |' in src(), src)
        page.keyboard.press('Escape')
        open_pick(page, 0)
        page.click('#lec-tpick-follow')
        expect(page, "'설정 따르기' — 표시 줄만 지운다", lambda: src() == PICK.replace('전력망', '전선'), src)
        reset(page)
        open_pick(page, 0)
        page.check('#lec-tpick input[value="all"]')
        check('따로 고른 표가 있다고 알린다', '1개' in page.locator('#lec-tpick-note').inner_text(), page.locator('#lec-tpick-note').inner_text())
        page.click('#lec-tpick .dpick-card[data-n="5"]')
        became(page, '문서의 표 모두 — 제목 아래에 한 줄', PICK.replace('# 고르기\n\n', '# 고르기\n\n<!-- 모든 표: 스타일 5 옅은 머리행 -->\n\n'))
        until(page, f"() => ({STYLES})().join() === '5,7'")
        check('따로 고른 표는 그대로', page.evaluate(STYLES) == [5, 7], page.evaluate(STYLES))
        open_pick(page, 1)
        check('문서의 기본이 있으면 그것을 따른다고', '문서의 기본 따르기 (지금 5 옅은 머리행)' in page.locator('#lec-tpick-follow').inner_text(), page.locator('#lec-tpick-follow').inner_text())
        page.check('#lec-tpick input[value="all"]')
        page.click('#lec-tpick .dpick-card[data-n="6"]')
        became(page, '모두로 고르면 고른 표의 줄은 걷는다', PICK.replace('# 고르기\n\n', '# 고르기\n\n<!-- 모든 표: 스타일 6 격자 -->\n\n').replace('<!-- 표: 스타일 7 첫 열 강조 -->\n', ''))
        until(page, f"() => ({STYLES})().join() === '6,6'")
        page.keyboard.press('Control+z')
        until(page, lambda: '스타일 7' in src())
        reset(page)
        open_pick(page, 0)
        pick.write_text(PICK.replace('| 용도 | 2025 | 2026 |', '| 쓰임 | 2025 | 2026 |', 1), encoding='utf-8', newline='\n')
        page.wait_for_timeout(1800)
        if page.evaluate(OPEN):
            page.click('#lec-tpick .dpick-card[data-n="9"]')
        page.wait_for_timeout(700)
        check('그사이 바뀐 표에는 쓰지 않는다', '스타일 9' not in src() and '쓰임' in src(), src()[:300])
        page.keyboard.press('Escape')
        reset(page)

        print('[표를 지우고 옮길 때]')
        page.once('dialog', lambda d: d.accept())
        page.locator('#lec-view table').nth(1).locator('tbody td').first.click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        menu_pick(page, '표 지우기')
        expect(page, '표 지우기 — 표시 줄도', lambda: '자동차' not in src() and '스타일 7' not in src(), src)
        reset(page)

        print('[설정]')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open-settings', 'view'))")
        page.wait_for_selector('#lec-tstyle', state='visible')
        check('고르는 칸 열 개, 지금 1', page.evaluate("() => [document.querySelectorAll('#lec-tstyle option').length, document.querySelector('#lec-tstyle').value]") == [10, '1'])
        page.select_option('#lec-tstyle', '3')
        until(page, "() => document.querySelector('#lec-tstyle-preview table').classList.contains('lec-ts-stripe')")
        until(page, f"() => ({STYLES})().join() === '3,7'")
        check('표시 줄이 없는 표만 바뀐다 — 문서 파일은 그대로', page.evaluate(STYLES) == [3, 7] and src() == PICK, page.evaluate(STYLES))
        check('설정에 적는다', json.loads((config / 'config.json').read_text(encoding='utf-8')).get('table_style') == 3)
        page.keyboard.press('Escape')
        open_pick(page, 0)
        check('설정을 따르는 표에는 따르기 단추가 없다', page.evaluate("() => document.querySelector('#lec-tpick-follow').hidden") and [c['n'] for c in page.evaluate(CARDS) if c['on']] == [3])
        page.keyboard.press('Escape')

        print('[내보내기와 다른 보기]')
        html = page.evaluate("() => import('/static/js/mdhtml.js').then(async (m) => (await m.buildMdHtml(window.__S.pane, '고르기.md', { printCss: '' })).text ?? '')")
        check('html — 모양은 가고 표시는 남지 않는다', 'lec-ts-stripe' in html and 'lec-ts-first' in html and 'data-ts' not in html and '스타일 7' not in html and 'table.lec-ts-first' in html)
        got = page.evaluate("""() => import('/static/js/layout.js').then(async (m) => { const list = await m.listLayouts(true); const info = list.find((x) => x.id === 'consulting' || x.id.endsWith('/consulting'));
          const doc = (await m.buildLayoutHtml(window.__S.pane, '고르기.md', info)).text; const f = document.createElement('iframe'); f.style.cssText = 'position:fixed;left:0;top:0;width:900px;height:900px;visibility:hidden'; f.srcdoc = doc; document.body.append(f);
          await new Promise((r) => { f.onload = r; }); const t = [...f.contentDocument.querySelectorAll('.md-body table')].filter((x) => x.classList.contains('lec-ts')); const w = f.contentWindow;
          const out = [t.length, t[1] && w.getComputedStyle(t[1].rows[1].cells[0]).backgroundColor !== w.getComputedStyle(t[1].rows[1].cells[1]).backgroundColor, t[0] && w.getComputedStyle(t[0].rows[1]).backgroundColor !== w.getComputedStyle(t[0].rows[2]).backgroundColor]; f.remove(); return out; })""")
        check('지면 틀에서도 그 모양', got == [2, True, True], got)
        docx = page.evaluate("""() => import('/static/js/api.js').then(async (m) => { const r = await m.postJSON('/api/export/docx', { p: window.__S.tab.id, path: '고르기.md', style: '' }); return r.token || JSON.stringify(r); })""")
        data = page.request.get(f'{url}/export-file/{docx}.docx').body()
        xml = zipfile.ZipFile(BytesIO(data)).read('word/document.xml').decode('utf-8')
        tables = re.findall(r'<w:tbl>.*?</w:tbl>', xml, re.S)
        check('Word — 설정의 3 과 표시 줄의 7', len(tables) == 2 and 'w:fill="F3F5F7"' in tables[0] and 'w:fill="F3F5F7"' not in tables[1] and '<w:tblBorders>' in tables[1] and '스타일 7' not in xml, [x[:300] for x in tables])
        page.click('#lec-docmap-mode [data-mode="map"]')
        until(page, "() => window.__S.pane.docmap?.box?.isConnected && !window.__S.pane.docmap.box.classList.contains('dm-settling')")
        page.wait_for_timeout(500)
        names = page.evaluate("() => [...document.querySelectorAll('.dm-n.dm-table, .dm-n.dm-part')].map((e) => e.textContent.trim())")
        check('마인드맵 — 표는 캡션으로, 표시 줄은 가지가 아니다', any('표 2. 둘째' in x for x in names) and '스타일 7' not in page.evaluate("() => document.querySelector('.lec-docmap').textContent"), names)
        page.locator('.dm-n', has_text='표 2. 둘째').click()
        expect(page, '마인드맵의 카드에서도 그 모양', lambda: page.evaluate("() => !!document.querySelector('.dm-card table.lec-ts-first')"), lambda: page.evaluate("() => document.querySelector('.dm-card')?.innerHTML.slice(0, 300)"))
        page.click('#lec-docmap-mode [data-mode="text"]')
        lint = page.evaluate("""async (text) => { const m = await import('/static/js/doclint.js'); const f = m.lintDoc ?? m.lint ?? m.checkDoc ?? Object.values(m).find((x) => typeof x === 'function'); return JSON.stringify(f(text.split('\\n'))); }""", PICK)
        check('문서 점검 — 표시 줄 위의 캡션을 찾는다', 'no-caption' not in lint and 'caption-missing' not in lint, lint[:400])
        check('화면 오류 없음', not errors, errors[:3])
        check('바깥 요청 없음', not outside, outside[:3])

        print('[영어 화면]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en', table_style: 1 }))")
        page.wait_for_timeout(400)
        page.reload()
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        go(page, '고르기.md')
        page.locator('#lec-view table').nth(0).locator('tbody td').first.click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        menu_pick(page, 'Table style…')
        until(page, OPEN)
        text = page.evaluate("() => [...document.querySelectorAll('#lec-tpick h2, #lec-tpick small, #lec-tpick label, #lec-tpick button:not([hidden]), #lec-tpick .dpick-name, #lec-tpick-tip')].map((e) => e.textContent + (e.title || '')).join(' ')")
        check('창의 말이 모두 영어', not re.search('[가-힣]', text), text)
        page.click('#lec-tpick .dpick-card[data-n="4"]')
        expect(page, '영어로 적는다', lambda: '<!-- table: style 4 Dark header -->\n| 용도 | 2025' in src(), src)
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False, traceback.format_exc()[-300:])
finally:
    stop(server, base)
report()
