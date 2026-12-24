"""문서의 부제 (D266) — 맨 앞 설정의 '부제:' 줄을 제목 바로 아래에, 마인드맵에서는 가운데 제목의 둘째 줄로.

- 보이기: 한국어·영어 키, 제목의 밑줄은 부제 아래로, 제목이 가운데인 스타일이면 부제도. 슬라이드와 '# 제목' 이 없는 문서에는 보이지 않는다.
- 글에서: 넣기 창의 '부제', Enter·F2 로 고치기, 비우면 없어진다, Delete, 우클릭. ↑·↓ 는 제목 → 부제 → 본문. 옮기기·종류·서식은 까닭을 알린다.
- 부제에서 넣는 것은 제목 아래로 간다 — 맨 앞 설정 안으로 들어가지 않는다. 여러 줄을 고르면 설정의 줄은 들지 않는다.
- 마인드맵: 우클릭 '부제 넣기'·'부제 고치기', 고치면 문서의 그 줄만. Ctrl+Z 는 한 걸음.
- 내보내기: html·지면 틀·인쇄 모양.
"""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, menu_items, menu_pick, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-subt-'))
proj = base / '비축 과제'
config = base / 'config'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


BODY = '# 구리 비축 전략\n\n첫 문단입니다.\n\n## 1. 배경\n\n- 재고가 줄었음\n- 값이 올랐음\n'
FRONT = '---\n제목: 구리 비축 전략\n작성 기관: 자원팀\n---\n\n'
KO = FRONT.replace('작성 기관', '부제: 분기 구매를 나눈다\n작성 기관') + BODY
plain = write(proj / '맨글.md', BODY)
ko = write(proj / '한글.md', KO)
write(proj / '영어.md', '---\ntitle: Copper\nsubtitle: "Buy in thirds: 2026"\n---\n\n# Copper\n\nText.\n')
write(proj / '장표.md', '---\nmarp: true\n부제: 표지에 쓴 것\n---\n\n# 발표\n\n글\n')
write(proj / '절부터.md', '---\n부제: 보이지 않음\n---\n\n## 1. 절\n\n글\n')
broken = write(proj / '깨진.md', '---\n이 줄은 설정이 아니다\n---\n\n# 제목\n\n글\n')
write(proj / '여러줄.md', '---\n부제: |\n  첫 줄\n  둘째 줄\n기관: 가\n---\n\n# 제목\n\n글\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
SUB = """() => { const v = document.querySelector('#lec-view'); const s = v.querySelector(':scope > .lec-subtitle'); if (!s) return null; const h = v.querySelector(':scope > h1'); const c = getComputedStyle(s);
  return { text: s.textContent, lines: s.dataset.lines, under: s.previousElementSibling === h, align: c.textAlign, rule: parseFloat(c.borderBottomWidth), h1rule: parseFloat(getComputedStyle(h).borderBottomWidth),
    gap: Math.round(s.getBoundingClientRect().top - h.getBoundingClientRect().bottom), small: parseFloat(c.fontSize) < parseFloat(getComputedStyle(h).fontSize) * 0.75 }; }"""
CELL = "() => { const c = document.querySelector('#lec-view .lec-line-edit'); return c && document.activeElement === c ? { text: c.textContent, sub: !!c.closest('.lec-subtitle'), after: c.closest('p,h1,h2,li')?.previousElementSibling?.className || c.closest('p,h1,h2,li')?.previousElementSibling?.tagName || '' } : null; }"
HERE = "() => window.__S.pane.here?.line ?? 0"
TOAST = "() => { const x = document.querySelector('#lec-toast'); return x && !x.hidden ? x.textContent : ''; }"
MAP = """() => { const m = window.__S?.pane?.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling') || m.querySelector('.dm-gone')) return null; const r = m.querySelector('.dm-root'); if (!r) return null;
  const s = r.querySelector('.dm-sub'); const title = r.querySelector('span'); const b = r.getBoundingClientRect(), x = s?.getBoundingClientRect();
  return { title: title?.textContent, sub: s?.textContent ?? '', inside: !s || (x.left >= b.left - 1 && x.right <= b.right + 1 && x.bottom <= b.bottom + 1), below: !s || x.top >= title.getBoundingClientRect().bottom - 3, edit: m.querySelector('.dm-edit textarea')?.value ?? null,
    hint: m.querySelector('.dm-edit-hint')?.textContent ?? '', t: m.querySelector('svg.dm-svg > g')?.getAttribute('transform') }; }"""


def go(page, path, ready=True):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{path}', ms=10000)
    page.wait_for_timeout(250)


def at(page, line):
    """현재 줄을 그 줄로 (칸은 열지 않는다)"""
    page.evaluate(f"() => import('/static/js/spotlight.js').then((m) => {{ m.stopSpotlight(); m.followLine({line}); }})")
    page.evaluate("() => document.querySelector('#lec-content').focus()")
    page.wait_for_timeout(80)


def became(page, name, path, want, ms=5000):
    ok = until(page, lambda: path.read_text(encoding='utf-8') == want, ms=ms)
    check(name, ok, repr(path.read_text(encoding='utf-8')[:260]))
    page.wait_for_timeout(250)


def reset(page, path, text):
    path.write_text(text, encoding='utf-8', newline='\n')
    first = text.split('\n')
    until(page, lambda: page.evaluate('() => window.__S.pane.source?.lines') == first, ms=8000)
    page.wait_for_timeout(200)


def put(page, word):
    """넣기 창에서 이름으로 고른다"""
    page.keyboard.press('/')
    page.wait_for_selector('#lec-put:not([hidden])')
    page.keyboard.type(word)
    page.wait_for_timeout(120)
    page.keyboard.press('Enter')
    page.wait_for_timeout(200)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1300, 'height': 860})
        page = ctx.new_page()
        page.set_default_timeout(8000)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[보이기]')
        go(page, '한글.md')
        s = page.evaluate(SUB)
        check('부제가 제목 바로 아래에 작은 글로', s and s['text'] == '분기 구매를 나눈다' and s['under'] and s['small'] and s['lines'] == '3-3' and 0 <= s['gap'] < 14, s)
        check('제목의 밑줄은 부제 아래로', s and s['h1rule'] == 0 and s['rule'] > 0, s)
        table = page.evaluate("() => [...document.querySelectorAll('#lec-view .front-matter tr')].map((r) => [...r.cells].map((c) => c.textContent))")
        check('한국어 키의 맨 앞 설정도 표로', table == [['제목', '구리 비축 전략'], ['부제', '분기 구매를 나눈다'], ['작성 기관', '자원팀']], table)
        for style, align in (('academic', 'center'), ('book', 'center'), ('newsprint', 'center'), ('consulting', 'left'), ('magazine', 'left'), ('report', 'left')):
            page.evaluate(f"() => import('/static/js/theme.js').then((m) => m.useStyle('{style}'))")
            got = until(page, f"() => {{ const h = document.querySelector('#lec-view > h1'), s = document.querySelector('#lec-view > .lec-subtitle'); const f = (e) => getComputedStyle(e).textAlign.replace('start', 'left').replace('justify', 'left'); return f(h) === '{align}' && f(s) === '{align}' && f(s); }}", ms=4000)
            check(f'{style} — 부제가 제목을 따라 {align}', got == align, got)
        page.evaluate("() => import('/static/js/theme.js').then((m) => m.useStyle('consulting'))")
        go(page, '영어.md')
        check('subtitle 키와 따옴표', (page.evaluate(SUB) or {}).get('text') == 'Buy in thirds: 2026', page.evaluate(SUB))
        go(page, '여러줄.md')
        check('여러 줄로 쓴 값은 한 줄로', (page.evaluate(SUB) or {}).get('text') == '첫 줄 둘째 줄', page.evaluate(SUB))
        for name in ('장표.md', '절부터.md', '맨글.md'):
            go(page, name)
            check(f'{name} — 부제가 보이지 않는다', page.evaluate(SUB) is None, page.evaluate(SUB))

        print('[글에서 넣기]')
        at(page, 3)
        put(page, '부제')
        c = page.evaluate(CELL)
        check("넣기 창의 '부제' — 제목 아래에 칸이 열린다", c == {'text': '', 'sub': True, 'after': 'H1'}, c)
        check('쓰기 전에는 문서가 그대로', plain.read_text(encoding='utf-8') == BODY)
        page.keyboard.press('Escape')
        expect(page, 'Esc — 자리가 걷힌다', f'() => ({SUB})() === null')
        at(page, 7)
        put(page, '부제')
        page.keyboard.type('결론: 나눠 산다')
        page.keyboard.press('Enter')
        became(page, '맨 앞 설정을 만들어 넣는다 (쌍점이 든 글은 따옴표로)', plain, '---\n부제: "결론: 나눠 산다"\n---\n\n' + BODY)
        expect(page, '화면에는 글만', f"() => ({SUB})()?.text === '결론: 나눠 산다'", lambda: page.evaluate(SUB))
        expect(page, 'Enter 뒤의 현재 줄은 부제의 다음 줄', f'() => ({HERE})() === 7', lambda: page.evaluate(HERE))
        page.keyboard.press('Control+z')
        became(page, 'Ctrl+Z 한 걸음으로 돌아온다', plain, BODY)
        page.keyboard.press('Control+y')
        became(page, 'Ctrl+Y', plain, '---\n부제: "결론: 나눠 산다"\n---\n\n' + BODY)
        at(page, 9)
        put(page, '부제')
        c = page.evaluate(CELL)
        check('이미 있으면 그 부제의 칸을 연다', c and c['sub'] and c['text'] == '결론: 나눠 산다', c)
        page.keyboard.press('Escape')
        go(page, '깨진.md')
        at(page, 7)
        put(page, '부제')
        expect(page, '맨 앞 설정을 읽을 수 없으면 알린다', f"() => ({TOAST})().includes('읽을 수 없어')", lambda: page.evaluate(TOAST))
        go(page, '절부터.md')
        at(page, 7)
        put(page, '부제')
        expect(page, "'# 제목' 이 없으면 알린다", f"() => ({TOAST})().includes('제목(# 제목)')", lambda: page.evaluate(TOAST))

        print('[글에서 고치기]')
        go(page, '한글.md')
        at(page, 7)
        page.keyboard.press('ArrowDown')
        expect(page, '↓ — 제목 다음은 부제', f'() => ({HERE})() === 3', lambda: page.evaluate(HERE))
        page.keyboard.press('ArrowDown')
        expect(page, '↓ — 부제 다음은 첫 문단', f'() => ({HERE})() === 9', lambda: page.evaluate(HERE))
        page.keyboard.press('ArrowUp')
        page.keyboard.press('Enter')
        c = until(page, CELL)
        check('Enter — 값만 든 칸', c and c['sub'] and c['text'] == '분기 구매를 나눈다', c)
        page.keyboard.press('End')
        page.keyboard.type(' (수정)')
        page.keyboard.press('Enter')
        became(page, '그 줄만 바뀐다', ko, KO.replace('나눈다\n', '나눈다 (수정)\n'))
        page.keyboard.press('Control+z')
        became(page, 'Ctrl+Z', ko, KO)
        at(page, 3)
        page.keyboard.press('F2')
        until(page, CELL)
        for keys, name in (('Alt+ArrowDown', 'Alt+↓'), ('Control+Alt+Digit2', 'Ctrl+Alt+2'), ('Control+Shift+KeyD', 'Ctrl+Shift+D'), ('Alt+Shift+ArrowRight', 'Alt+Shift+→')):
            page.evaluate("() => { const x = document.querySelector('#lec-toast'); x.hidden = true; x.textContent = ''; }")
            page.keyboard.press(keys)
            expect(page, f'{name} — 까닭을 알리고 칸은 그대로', f"() => ({TOAST})().includes('제목에 딸린 줄') && !!({CELL})()", lambda: page.evaluate(TOAST), ms=2500)
        page.keyboard.press('Tab')
        page.keyboard.press('Home')
        page.keyboard.press('Backspace')
        c = page.evaluate(CELL)
        check('Tab·맨 앞의 Backspace 는 가만히', c and c['text'] == '분기 구매를 나눈다' and ko.read_text(encoding='utf-8') == KO, c)
        page.keyboard.press('ArrowDown')
        c = until(page, f"() => {{ const c = ({CELL})(); return c && !c.sub && c; }}")
        check('칸에서 ↓ — 첫 문단의 칸으로', c and c['text'] == '첫 문단입니다.', c)
        page.keyboard.press('ArrowUp')
        c = until(page, f"() => {{ const c = ({CELL})(); return c && c.sub && c; }}")
        page.keyboard.press('ArrowUp')
        c = until(page, f"() => {{ const c = ({CELL})(); return c && !c.sub && c; }}")
        check('칸에서 ↑ ↑ — 부제를 지나 제목으로', c and c['text'] == '구리 비축 전략', c)
        page.keyboard.press('Escape')
        at(page, 3)
        page.keyboard.press('Enter')
        until(page, CELL)
        page.keyboard.press('Control+a')
        page.evaluate("() => navigator.clipboard?.writeText('').catch(() => {})")
        page.keyboard.insert_text('새 부제')
        page.keyboard.press('Shift+Enter')
        c = until(page, f"() => {{ const c = ({CELL})(); return c && !c.sub && c; }}")
        check('Shift+Enter — 부제를 저장하고 그 아래에 새 줄', c and c['text'] == '' and 'lec-subtitle' in c['after'], c)
        page.keyboard.type('머리글')
        page.keyboard.press('Enter')
        want = KO.replace('분기 구매를 나눈다', '새 부제').replace('첫 문단입니다.', '머리글\n\n첫 문단입니다.')
        became(page, '새 줄은 제목 아래에 — 맨 앞 설정에 들어가지 않는다', ko, want)
        reset(page, ko, KO)
        at(page, 7)
        page.keyboard.press('Shift+Enter')
        c = until(page, CELL)
        check('제목에서 Shift+Enter — 새 줄은 부제 아래에 보인다', c and 'lec-subtitle' in c['after'], c)
        page.keyboard.press('Escape')
        at(page, 3)
        page.keyboard.press('/')
        page.wait_for_selector('#lec-put:not([hidden])')
        page.keyboard.type('구분선')
        page.wait_for_timeout(120)
        page.keyboard.press('Enter')
        page.wait_for_timeout(400)
        page.keyboard.press('Escape')
        became(page, '부제에서 연 넣기도 제목 아래로', ko, KO.replace('첫 문단입니다.', '---\n\n첫 문단입니다.'))
        reset(page, ko, KO)

        print('[지우기와 여러 줄]')
        at(page, 3)
        page.keyboard.press('Enter')
        until(page, CELL)
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')
        page.keyboard.press('Enter')
        gone = FRONT + BODY
        became(page, '글을 비우면 그 줄이 없어진다', ko, gone)
        check('부제가 화면에서 사라지고 제목의 밑줄이 돌아온다', page.evaluate("() => !document.querySelector('.lec-subtitle') && parseFloat(getComputedStyle(document.querySelector('#lec-view > h1')).borderBottomWidth) > 0"))
        reset(page, ko, KO)
        at(page, 3)
        page.keyboard.press('Delete')
        page.wait_for_timeout(150)
        check('Delete 한 번은 잡기만', ko.read_text(encoding='utf-8') == KO)
        page.keyboard.press('Delete')
        became(page, 'Delete 두 번 — 부제를 지운다', ko, gone)
        page.keyboard.press('Control+z')
        became(page, 'Ctrl+Z 로 돌아온다', ko, KO)
        at(page, 7)
        for _ in range(2):
            page.keyboard.press('Shift+ArrowDown')
        page.wait_for_timeout(120)
        span = page.evaluate("() => import('/static/js/spotlight.js').then((m) => m.litSpan())")
        check('제목부터 첫 문단까지 고르면 본문의 줄만', span == [7, 9], span)
        page.keyboard.press('Escape')
        at(page, 3)
        page.keyboard.press('Shift+ArrowDown')
        page.keyboard.press('Delete')
        became(page, '부제와 첫 문단을 골라 지우면 둘 다', ko, gone.replace('첫 문단입니다.\n\n', ''))
        page.keyboard.press('Control+z')
        became(page, 'Ctrl+Z 한 걸음', ko, KO)
        at(page, 3)
        page.evaluate("() => { const x = document.querySelector('#lec-toast'); x.hidden = true; x.textContent = ''; }")
        page.keyboard.press('Alt+ArrowDown')
        page.keyboard.press('Alt+ArrowDown')
        expect(page, '읽는 화면의 Alt+↓ 도 알리기만', f"() => ({TOAST})().includes('제목에 딸린 줄')", lambda: page.evaluate(TOAST))
        check('문서는 그대로', ko.read_text(encoding='utf-8') == KO)
        page.keyboard.press('Escape')

        print('[우클릭]')
        page.click('#lec-view > .lec-subtitle', button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        head = page.evaluate("() => document.querySelector('#lec-menu').textContent")
        items = menu_items(page, sub=False)
        check("머리말이 '부제', 편집·넣기·지우기가 있고 '이 줄 바꾸기…' 는 없다", '부제' in head and '여기서 편집' in items and '여기에 넣기…' in items and '부제 지우기' in items and '이 줄 바꾸기…' not in items, items)
        menu_pick(page, '부제 지우기')
        became(page, '부제 지우기', ko, gone)
        page.keyboard.press('Control+z')
        became(page, 'Ctrl+Z', ko, KO)
        page.click('#lec-view .front-matter summary')
        page.click('#lec-view .front-matter table', button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        menu_pick(page, '문서 정보 고치기')
        until(page, "() => !!document.querySelector('.lec-unfold-front .lec-line-edit')")
        page.keyboard.press('ArrowDown')
        page.wait_for_timeout(500)
        cell = page.evaluate("() => { const c = document.querySelector('.lec-line-edit'); return c && { text: c.textContent, front: !!c.closest('.lec-unfold-front') }; }")
        check("'문서 정보 고치기' 로 펼친 동안은 설정의 그 줄에서 — 한국어 키를 잠그고", cell == {'text': '분기 구매를 나눈다', 'front': True}, cell)
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)

        print('[마인드맵]')
        go(page, '맨글.md')
        plain_sub = plain.read_text(encoding='utf-8')
        page.click('#lec-docmap-mode [data-mode="map"]')
        m = until(page, f"() => {{ const m = ({MAP})(); return m?.sub && m; }}", ms=10000)
        check('가운데 제목의 둘째 줄로', m and m['title'] == '구리 비축 전략' and m['sub'] == '결론: 나눠 산다' and m['inside'] and m['below'], m)
        page.wait_for_timeout(400)
        page.click('.lec-docmap .dm-root', button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        check("우클릭에 '부제 고치기'", '부제 고치기' in menu_items(page, sub=False), menu_items(page, sub=False))
        menu_pick(page, '부제 고치기')
        m = until(page, f"() => {{ const m = ({MAP})(); return m?.edit != null && m; }}")
        check('지금 부제가 든 칸', m and m['edit'] == '결론: 나눠 산다' and '비우면' in m['hint'], m)
        page.keyboard.press('Control+a')
        page.keyboard.type('석 달에 나눠 산다')
        page.keyboard.press('Enter')
        became(page, '문서의 그 줄만 바뀐다', plain, plain_sub.replace('"결론: 나눠 산다"', '석 달에 나눠 산다'))
        expect(page, '마인드맵도 따라온다', f"() => ({MAP})()?.sub === '석 달에 나눠 산다'", lambda: page.evaluate(MAP))
        page.keyboard.press('Control+z')
        became(page, 'Ctrl+Z', plain, plain_sub)
        page.click('.lec-docmap .dm-root', button='right')
        menu_pick(page, '부제 고치기')
        until(page, f"() => ({MAP})()?.edit != null")
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')
        page.keyboard.press('Enter')
        became(page, '비우면 부제가 없어진다', plain, BODY)
        expect(page, '둘째 줄이 걷힌다', f"() => ({MAP})()?.sub === ''", lambda: page.evaluate(MAP))
        page.wait_for_timeout(300)
        page.click('.lec-docmap .dm-root', button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        menu_pick(page, '부제 넣기')
        until(page, f"() => ({MAP})()?.edit === ''")
        page.keyboard.type('다시 쓴 부제')
        page.keyboard.press('Enter')
        became(page, "'부제 넣기' — 맨 앞 설정에", plain, '---\n부제: 다시 쓴 부제\n---\n\n' + BODY)
        looks = page.evaluate("() => import('/static/js/mapstyles.js').then((m) => m.mapStyles().map((x) => [x.n, x.name]))")
        check('스타일이 열여섯', len(looks) == 16, looks)
        for n, look in looks:
            page.evaluate(f"() => Promise.all([import('/static/js/store.js')]).then(([m]) => {{ m.S.config.docmap_style = {n}; m.emit('config-follow', new Set(['docmap_style'])); }})")
            until(page, f"() => import('/static/js/mapstyles.js').then((m) => document.querySelector('.dm-svg').dataset.look === m.mapStyles()[{n - 1}].key)", ms=3000)
            page.wait_for_timeout(300)
            m = page.evaluate(MAP)
            check(f'마인드맵 스타일 {look} — 부제가 제목 상자 안에', m and m['sub'] == '다시 쓴 부제' and m['inside'] and m['below'], m)
        page.click('#lec-docmap-mode [data-mode="text"]')

        print('[내보내기]')
        go(page, '한글.md')
        text = page.evaluate("() => import('/static/js/mdhtml.js').then(async (m) => (await m.buildMdHtml(window.__S.pane, '한글.md', { printCss: '' })).text ?? '')")
        check('html — 제목 아래에 부제', '<p class="lec-subtitle">분기 구매를 나눈다</p>' in text, text[text.find('</h1>'):][:200])
        for layout, own in (('consulting', True), ('minutes', False)):
            got = page.evaluate(f"""() => import('/static/js/layout.js').then(async (m) => {{ const list = await m.listLayouts(true); const info = list.find((x) => x.id === '{layout}' || x.id.endsWith('/{layout}'));
              const doc = new DOMParser().parseFromString((await m.buildLayoutHtml(window.__S.pane, '한글.md', info)).text, 'text/html');
              return {{ times: doc.body.textContent.split('분기 구매를 나눈다').length - 1, body: doc.querySelectorAll('.md-body > .lec-subtitle').length }}; }})""")
            check(f'지면 틀 {layout} — 부제가 한 번만', got == {'times': 1, 'body': 0 if own else 1}, got)
        page.emulate_media(media='print')
        pr = page.evaluate("() => { const h = getComputedStyle(document.querySelector('#lec-view > h1')), s = getComputedStyle(document.querySelector('#lec-view > .lec-subtitle')); return [h.textAlign, s.textAlign, parseFloat(h.borderBottomWidth), s.borderBottomStyle]; }")
        check('인쇄 — 제목을 따라 가운데, 두 줄은 부제 아래로', pr == ['center', 'center', 0, 'double'], pr)
        page.emulate_media(media='screen')
        check('화면 오류가 없다', not errors, errors)
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False, traceback.format_exc()[-300:])
finally:
    stop(server, base)
report()
