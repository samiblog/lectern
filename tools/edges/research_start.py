"""최근에 쓴 프로젝트 (D223)·리서치 탭의 새 리서치 칸 (D224)·리서치 지도의 마인드맵 (D225).

- ∨ 메뉴: 탭을 고른 차례가 최근 — 열린 탭은 빼고, 다른 실행이 연 폴더도 메뉴를 열 때 새로 받고, 없어진 폴더는 뺀다.
- 리서치 탭: 리서치가 없으면 새 리서치 칸과 세 단계, 질문 → 시작 요청(요청 글에 질문, Enter 없이), 빈 지도로 시작(자리·제목·글·막대의 빈 곳),
  같은 이름이면 만들지 않음, 콜론이 든 질문, 최근 순·이름순, + 메뉴, 예제·설명서 단추, 보기만 하는 예제에서는 끔.
- 마인드맵: 켜고 끄기(모든 지도에·설정), 가운데 질문·가지, 연결을 누르면 그 문서·글을 누르면 그 줄, 휠은 문서를 스크롤하고 Ctrl+휠은 확대,
  맞추기, 인쇄에 없음, 바깥 요청 없음. 영어 화면의 절 이름·빈 곳."""
import json
import shutil
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import menu_click, check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-rstart-'))
proj = base / '구리 과제'
config = base / 'config'
others = {n: base / n for n in ('둘째', '셋째', '지울 폴더', '밖에서 연 폴더')}


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


write(proj / '메모.md', '# 메모\n\n구리 가격 메모.\n')
write(proj / 'analysis' / '재고.md', '# 재고 분석\n\n재고가 준다.\n')
(proj / 'research').mkdir()   # 비어 있는 폴더 — 트리에는 없지만 새 지도의 자리
for d in others.values():
    write(d / 'a.md', f'# {d.name}\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.querySelector('.label, span')?.textContent.trim() || b.textContent.trim()) : null; }"
BAR = "() => { const b = window.__S?.pane?.scroller?.querySelector(':scope > .rs-bar'); return b ? { q: b.querySelector('.rs-q').textContent, gaps: [...b.querySelectorAll('.rs-gap')].map((g) => g.textContent), mm: b.querySelector('.rs-mm-btn')?.getAttribute('aria-pressed') } : null; }"
GROUPS = "() => [...document.querySelectorAll('#lec-basket-list .bk-group[data-group]:not([data-group=\"\"])')].map((r) => r.dataset.group)"
MM = "() => { const m = window.__S?.pane?.scroller?.querySelector(':scope > .rs-mm'); return m ? { nodes: m.querySelectorAll('g.markmap-node').length, links: [...m.querySelectorAll('a.mm-link')].map((a) => a.dataset.path), root: m.querySelector('.mm-root')?.textContent, gap: [...m.querySelectorAll('.mm-gap')].map((x) => x.textContent), empty: m.querySelectorAll('.mm-empty').length, t: m.querySelector('svg.rs-mm-svg > g')?.getAttribute('transform') } : null; }"


def menu(page, sel='#lec-btn-recent'):
    page.click(sel)
    page.wait_for_selector('#lec-menu:not([hidden])')
    page.wait_for_timeout(150)
    items = page.evaluate(MENU)
    page.keyboard.press('Escape')
    return items


def open_doc(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{path}', ms=10000)
    page.wait_for_timeout(300)


def tab_names(page):
    return page.evaluate("() => [...document.querySelectorAll('#lec-tablist .lec-tab')].map((t) => t.querySelector('.tab-name, .name')?.textContent || t.textContent.trim())")


def steady(page):
    """마인드맵의 확대·자리가 움직임을 멈출 때까지 (Markmap 의 전환) — 그때의 transform"""
    last = None
    for _ in range(40):
        page.wait_for_timeout(150)
        now = (page.evaluate(MM) or {}).get('t')
        if now and now == last:
            return now
        last = now
    return last


def scale(t):
    return round(float(t.split('scale(')[1].rstrip(')')), 3) if t and 'scale(' in t else None


def close_tab(page, name):
    """탭을 닫는다 — 가운데 버튼 (× 는 고른 탭·마우스를 올린 탭에만 보인다)"""
    page.locator('#lec-tablist .lec-tab', has_text=name).click(button='middle')
    until(page, lambda: page.locator('#lec-tablist .lec-tab', has_text=name).count() == 0, ms=8000)
    page.wait_for_timeout(200)


def research_tab(page):
    page.click('#lec-sidebar [data-tab="basket"]')
    page.wait_for_timeout(300)


external = []
server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 950})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('request', lambda r: external.append(r.url) if not r.url.startswith(('http://127.0.0.1', 'data:', 'blob:')) else None)
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")
        open_folder = lambda d: page.evaluate("(p) => import('/static/js/tabs.js').then((m) => m.openFolder(p))", str(d))

        print('[최근에 쓴 프로젝트 — D223]')
        open_folder(others['둘째'])
        open_folder(others['셋째'])
        until(page, lambda: len(page.evaluate("() => window.__S.tabs.length === 3 ? [1] : []")) == 1)
        page.locator('#lec-tablist .lec-tab').nth(0).click()   # 처음 탭(구리 과제)을 골라 쓴다
        page.wait_for_timeout(400)
        page.locator('#lec-tablist .lec-tab').nth(1).click()   # 둘째를 골라 쓴다 — 셋째보다 먼저 열었지만 나중에 썼다
        page.wait_for_timeout(400)
        items = menu(page)
        check('열린 탭은 메뉴에 없다 — 셋이 모두 열려 있으면 비었다는 말', items and items[0] == '닫아 둔 최근 프로젝트가 없습니다', items)
        for name in ('셋째', '둘째'):
            close_tab(page, name)
        items = menu(page)
        check('닫은 둘 — 최근에 쓴 차례 (둘째를 나중에 골랐다), 머리말', items and items[:3] == ['최근에 쓴 프로젝트', '둘째', '셋째'], items)
        open_folder(others['지울 폴더'])
        close_tab(page, '지울 폴더')
        shutil.rmtree(others['지울 폴더'])
        page.evaluate("(p) => fetch('/api/open', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: p }) })", str(others['밖에서 연 폴더']))   # 다른 실행이 넘긴 폴더 (탐색기 우클릭)
        until(page, lambda: page.locator('#lec-tablist .lec-tab', has_text='밖에서 연 폴더').count() == 1, ms=8000)
        close_tab(page, '밖에서 연 폴더')
        items = menu(page)
        check('다른 실행이 연 폴더도 맨 위에 (메뉴를 열 때 새로 받는다), 지워진 폴더는 없다', items and items[1] == '밖에서 연 폴더' and '지울 폴더' not in items, items)
        page.locator('#lec-tablist .lec-tab').nth(0).click()
        page.wait_for_timeout(300)

        print('[리서치 탭 — 리서치가 없을 때 (D224)]')
        research_tab(page)
        st = page.evaluate("""() => ({ start: !document.querySelector('#lec-rs-start').hidden, steps: !document.querySelector('#lec-rs-steps').hidden,
          info: document.querySelector('#lec-basket-info').hidden, ask: document.querySelector('#lec-rs-ask').textContent, list: document.querySelectorAll('#lec-basket-list .row').length })""")
        check("새 리서치 칸과 세 단계가 보이고 '담은 것이 없습니다' 한 줄은 없다", st['start'] and st['steps'] and st['info'] and st['list'] == 0, st)
        check("단추 이름은 쓰는 AI 도구를 따른다 — 'Claude 에 시작 요청'", st['ask'] == 'Claude 에 시작 요청', st['ask'])
        items = menu(page, '#lec-basket-new')
        check('탭 위 + — 새 리서치…·새 근거함…', items == ['새 리서치…', '새 근거함…'], items)
        page.click('#lec-basket-new')
        menu_click(page, '새 리서치…')
        expect(page, '새 리서치… 는 질문 칸으로', lambda: page.evaluate("() => document.activeElement?.id") == 'lec-rs-q')

        print('[Claude 에 시작 요청]')
        page.fill('#lec-rs-q', '3분기 구리 구매를\n앞당겨야 하나?')
        page.click('#lec-rs-ask')
        got = until(page, lambda: page.evaluate('() => window.__pasted')[-1:] or None)
        got = got and got[0]
        check("요청 글 — 작성 안내의 '리서치 지도' 절, 머리 설정, 적은 질문(줄은 빈칸으로), Enter 없이",
              got and "'리서치 지도' 절" in got and 'lectern: research' in got and got.endswith('질문: 3분기 구리 구매를 앞당겨야 하나?') and not got.endswith('\n'), got)
        until(page, "() => !!document.querySelector('#lec-term')?.contains(document.activeElement)", 15000)   # 요청을 넣으면 초점이 터미널로 간다 — 셸이 늦게 뜨면 아래 키를 가로챈다
        page.focus('#lec-rs-q')
        page.keyboard.press('Shift+Enter')
        n = len(page.evaluate('() => window.__pasted'))
        check('Shift+Enter 는 줄 바꿈 — 보내지 않는다', n == 1 and '\n' in page.input_value('#lec-rs-q'), n)
        page.keyboard.press('Enter')
        check('칸의 Enter 는 시작 요청', len(until(page, lambda: page.evaluate('() => window.__pasted.length >= 2 ? window.__pasted : null') or None) or []) == 2)

        print('[빈 지도로 시작]')
        page.fill('#lec-rs-q', '3분기 구리 구매를 앞당겨야 하나?')
        page.click('#lec-rs-blank')
        page.wait_for_selector('#lec-newdoc:not([hidden])')
        dlg = page.evaluate("""() => ({ head: document.querySelector('#lec-newdoc-head').textContent, title: document.querySelector('#lec-newdoc-title').value,
          folder: document.querySelector('#lec-newdoc-folder').value, kinds: document.querySelector('#lec-newdoc .mdstyle-kinds').hidden,
          styles: document.querySelector('#lec-newdoc-styles').hidden, hint: document.querySelector('#lec-newdoc-hint').textContent })""")
        check("창 — '새 리서치 지도 만들기', 제목은 질문(물음표는 떼고), 자리는 비어 있는 research 폴더, 종류·스타일 없음",
              dlg['head'] == '새 리서치 지도 만들기' and dlg['title'] == '3분기 구리 구매를 앞당겨야 하나' and dlg['folder'] == 'research' and dlg['kinds'] and dlg['styles']
              and '질문: 3분기' in dlg['hint'], dlg)
        page.click('#lec-newdoc-go')
        made = proj / 'research' / '3분기 구리 구매를 앞당겨야 하나.md'
        expect(page, '만든 지도를 새 문서 탭에 연다', lambda: page.evaluate(VIEW) == 'doc|research/3분기 구리 구매를 앞당겨야 하나.md', ms=10000)
        text = made.read_text(encoding='utf-8') if made.exists() else ''
        today = time.strftime('%Y-%m-%d')
        check('지도의 글 — 머리 설정·질문 절의 핵심 질문·빈 절 넷·기록에 시작한 날',
              text.startswith('---\nlectern: research\nquestion: 3분기 구리 구매를 앞당겨야 하나?\n---\n\n# 3분기 구리 구매를 앞당겨야 하나\n\n## 질문\n\n- 핵심 질문: 3분기 구리 구매를 앞당겨야 하나?\n\n## 평가 기준\n\n## 하위 질문\n\n## 답\n\n## 산출물\n\n## 기록\n')
              and text.endswith(f'- {today} 리서치를 시작함\n'), text)
        bar = until(page, lambda: page.evaluate(BAR), ms=10000)
        check('막대의 빈 곳이 할 일을 알린다 — 평가 기준·하위 질문·연결·답', bar and bar['q'] == '3분기 구리 구매를 앞당겨야 하나?'
              and bar['gaps'] == ['평가 기준이 없습니다', '하위 질문이 없습니다', '연결이 없습니다', '답이 비었습니다'], bar)
        page.wait_for_timeout(1500)   # 문서 점검은 그린 뒤에 돈다
        lint = page.evaluate("() => { const b = document.querySelector('#lec-st-lint'); return b && !b.hidden ? b.textContent.trim() : ''; }")
        check('문서 점검은 빈 절을 말하지 않는다 — 막대가 알린다', lint == '', lint)
        groups = until(page, lambda: page.evaluate(GROUPS) or None, ms=10000)
        check('리서치 탭에 새 지도 — 세 단계는 접힌다', groups == ['research/3분기 구리 구매를 앞당겨야 하나.md'] and page.evaluate("() => document.querySelector('#lec-rs-steps').hidden"), groups)
        page.click('#lec-rs-blank')
        page.wait_for_selector('#lec-newdoc:not([hidden])')
        check('같은 질문이면 제목에 번호 — 덮어쓰지 않는다', page.input_value('#lec-newdoc-title') == '3분기 구리 구매를 앞당겨야 하나 2', page.input_value('#lec-newdoc-title'))
        page.fill('#lec-newdoc-title', '3분기 구리 구매를 앞당겨야 하나')
        page.click('#lec-newdoc-go')
        expect(page, '같은 이름은 만들지 않고 알린다', lambda: '같은 이름' in (page.text_content('#lec-newdoc-msg') or ''))
        page.keyboard.press('Escape')
        page.fill('#lec-rs-q', '비용: 줄일 수 있나')
        page.click('#lec-rs-blank')
        page.wait_for_selector('#lec-newdoc:not([hidden])')
        check('질문의 콜론은 제목에서 빈칸으로', page.input_value('#lec-newdoc-title') == '비용 줄일 수 있나', page.input_value('#lec-newdoc-title'))
        page.click('#lec-newdoc-go')
        cost = proj / 'research' / '비용 줄일 수 있나.md'
        until(page, lambda: cost.exists(), ms=8000)
        check("콜론이 든 질문은 작은따옴표로 — 머리 설정이 그대로 읽힌다", cost.exists() and "question: '비용: 줄일 수 있나'\n" in cost.read_text(encoding='utf-8'))
        bar = until(page, lambda: (page.evaluate(BAR) or {}).get('q') == '비용: 줄일 수 있나' and page.evaluate(BAR), ms=10000)
        check('막대의 질문에 따옴표가 없다', bar and bar['q'] == '비용: 줄일 수 있나', bar)

        print('[차례 — 최근에 고친 리서치부터]')
        time.sleep(1.1)
        write(made, made.read_text(encoding='utf-8').replace('## 평가 기준\n', '## 평가 기준\n\n- 재고와 가격 범위로\n'))
        expect(page, '최근 순 — 고친 지도가 맨 위', lambda: (page.evaluate(GROUPS) or [''])[0] == 'research/3분기 구리 구매를 앞당겨야 하나.md', ms=10000)
        page.click('#lec-basket-sort')
        expect(page, '이름순 — 이름 차례', lambda: page.evaluate(GROUPS) == ['research/3분기 구리 구매를 앞당겨야 하나.md', 'research/비용 줄일 수 있나.md'] and page.text_content('#lec-basket-sort') == '최근 순')
        page.click('#lec-basket-sort')

        print('[마인드맵 — D225]')
        write(made, made.read_text(encoding='utf-8').replace('## 하위 질문\n', '## 하위 질문\n\n- Q1 재고는 얼마나 주나 — [재고 분석](../analysis/재고.md)\n- Q2 가격은\n'))
        open_doc(page, 'research/3분기 구리 구매를 앞당겨야 하나.md')
        until(page, lambda: page.evaluate(BAR), ms=8000)
        page.locator('.rs-bar:visible .rs-mm-btn').click()
        mm = until(page, lambda: (page.evaluate(MM) or {}).get('links') == ['analysis/재고.md'] and page.evaluate(MM), ms=20000)   # 고친 지도를 다시 읽은 뒤
        t0 = steady(page)
        check('마인드맵 — 가운데 질문, 연결 하나, 연결 없는 하위 질문, 빈 절 둘(답·산출물)', mm and mm['root'] == '3분기 구리 구매를 앞당겨야 하나?' and mm['links'] == ['analysis/재고.md']
              and mm['gap'] == ['Q2 가격은'] and mm['empty'] == 2, mm)
        check('막대의 단추가 눌림 · 설정에 켬', page.evaluate(BAR)['mm'] == 'true' and page.evaluate("() => import('/static/js/api.js').then((m) => m.getJSON('/api/config')).then((c) => c.research_mindmap)") is True)
        check('마인드맵은 막대 아래·글 위, 문서 밖', page.evaluate("() => !document.querySelector('#lec-view .rs-mm') && !!window.__S.pane.scroller.querySelector(':scope > .rs-bar + .rs-mm + article')"))
        sc = page.evaluate("() => window.__S.pane.scroller.scrollTop")
        box = page.locator('.rs-mm:visible svg.rs-mm-svg').bounding_box()
        page.mouse.move(box['x'] + 40, box['y'] + 40)
        page.mouse.wheel(0, 300)
        page.wait_for_timeout(500)
        check('휠만 굴리면 문서가 스크롤된다 — 마인드맵은 그대로', page.evaluate("() => window.__S.pane.scroller.scrollTop") > sc and page.evaluate(MM)['t'] == t0,
              (sc, page.evaluate("() => window.__S.pane.scroller.scrollTop")))
        page.evaluate("() => { window.__S.pane.scroller.scrollTop = 0; }")
        page.wait_for_timeout(200)
        box = page.locator('.rs-mm:visible svg.rs-mm-svg').bounding_box()
        page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
        page.keyboard.down('Control')
        page.mouse.wheel(0, -200)
        page.keyboard.up('Control')
        page.wait_for_timeout(500)
        t1 = steady(page)
        check('Ctrl+휠은 마인드맵 확대', t1 != t0, (t0, t1))
        page.locator('.rs-mm:visible [data-mm="fit"]').click()
        t2 = steady(page)
        check('맞추기 — 처음 맞춘 크기로', t2 != t1 and scale(t2) == scale(t0), (t0, t1, t2))
        page.locator('.rs-mm:visible .mm-item', has_text='Q2 가격은').click()
        expect(page, '글을 누르면 지도의 그 줄로', lambda: page.evaluate("() => window.__S.pane?.here?.line") == text.count('\n', 0, 0) + made.read_text(encoding='utf-8').split('\n').index('- Q2 가격은') + 1)
        page.locator('.rs-mm:visible a.mm-link').first.click()
        expect(page, '연결을 누르면 그 문서', lambda: page.evaluate(VIEW) == 'doc|analysis/재고.md')
        open_doc(page, 'research/비용 줄일 수 있나.md')
        mm2 = until(page, lambda: (page.evaluate(MM) or {}).get('root') == '비용: 줄일 수 있나' and page.evaluate(MM), ms=15000)
        check('한 번 켜면 다른 지도에서도 펼친다', bool(mm2), mm2)
        page.emulate_media(media='print')
        hidden = page.evaluate("() => getComputedStyle(window.__S.pane.scroller.querySelector(':scope > .rs-mm')).display")
        page.emulate_media(media='screen')
        check('인쇄에는 없다', hidden == 'none', hidden)
        page.locator('.rs-mm:visible [data-mm="close"]').click()
        expect(page, '✕ 로 닫으면 모든 지도에서 걷고 설정도 끈다', lambda: page.evaluate(MM) is None and page.evaluate("() => import('/static/js/api.js').then((m) => m.getJSON('/api/config')).then((c) => c.research_mindmap)") is False)
        check('마인드맵 라이브러리를 불러와도 바깥 요청이 없다', not external, external[:5])

        print('[예제·설명서]')
        research_tab(page)
        page.click('#lec-rs-manual')
        expect(page, '사용설명서 — 리서치 지도 문서를 편다', lambda: page.evaluate("() => !document.querySelector('#lec-help').hidden && document.querySelector('#lec-help-view h1')?.textContent") == '리서치 지도', ms=10000)
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        if page.evaluate("() => !document.querySelector('#lec-help').hidden"):
            page.keyboard.press('F1')
        page.click('#lec-rs-example')
        expect(page, '예제 리서치 지도 — 예제 프로젝트의 그 지도', lambda: page.evaluate(VIEW) == 'doc|research/리서치-3분기-구리-구매.md' and page.evaluate("() => window.__S.tab.readonly") is True, ms=15000)
        research_tab(page)
        dis = page.evaluate("() => [document.querySelector('#lec-rs-ask').disabled, document.querySelector('#lec-rs-blank').disabled]")
        check('보기만 하는 예제에서는 시작 단추를 끈다', dis == [True, True], dis)

        print('[파일]')
        made_files = sorted(str(x.relative_to(proj)).replace('\\', '/') for x in proj.rglob('*.md'))
        check('만든 것은 지도 둘뿐 — 다른 파일은 그대로', made_files == ['analysis/재고.md', 'research/3분기 구리 구매를 앞당겨야 하나.md', 'research/비용 줄일 수 있나.md', '메모.md'], made_files)
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base / '_')

# 영어 화면 — 절 이름과 빈 곳
eng = base / 'en'
write(eng / 'notes.md', '# Notes\n')
(eng / 'research').mkdir()
cfg2 = base / 'config-en'
cfg2.mkdir()
(cfg2 / 'config.json').write_text(json.dumps({'language': 'en', 'toc_visible': False}), encoding='utf-8')
server, url, port = serve(eng, cfg2)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 900})
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        print('[영어]')
        research_tab(page)
        check("영어 — 'Ask Claude to start', 'Start with an empty map…'", page.text_content('#lec-rs-ask') == 'Ask Claude to start' and page.text_content('#lec-rs-blank') == 'Start with an empty map…',
              [page.text_content('#lec-rs-ask'), page.text_content('#lec-rs-blank')])
        page.fill('#lec-rs-q', 'Will freight rates rise?')
        page.click('#lec-rs-blank')
        page.wait_for_selector('#lec-newdoc:not([hidden])')
        page.click('#lec-newdoc-go')
        f = eng / 'research' / 'Will freight rates rise.md'
        until(page, lambda: f.exists(), ms=8000)
        body = f.read_text(encoding='utf-8') if f.exists() else ''
        check('영어 절 이름 — 빈 곳을 찾는 낱말이 든다', all(h in body for h in ('## Question', '- Core question: Will freight rates rise?', '## Evaluation criteria', '## Sub-questions', '## Answer', '## Outputs', '## Record', 'research started')), body)
        bar = until(page, lambda: page.evaluate(BAR), ms=10000)
        check('영어 막대의 빈 곳', bar and bar['gaps'][:2] == ['No evaluation criteria', 'No sub-questions'], bar)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외 (영어)')
finally:
    stop(server, base)
report()
