"""시나리오 — 한 주 동안 여러 프로젝트를 오가는 연구원 (D223), 그리고 서툰 손으로 시작하는 리서치 (D224).
월: 구리 과제로 켠다. 탐색기 우클릭으로 해운을 열어 오후 내내 쓰고, + 로 보고서 모음을 열었다 닫는다.
화: Lectern 을 다시 켠다 — 어제 마지막에 쓰던 해운이 고른 탭으로 되살아나고 최근의 맨 앞. 닫아 둔 보고서 모음은 ∨ 에.
수: 탭을 모두 닫는다 — 시작 화면에 최근에 쓴 차례, 거기서 다시 연다. 보고서 모음 폴더는 누가 지웠다 — 목록에 없다.
     네트워크 공유 폴더(\\\\서버)를 쓰던 기록이 남아 있다 — 묻지 않고 그대로 보인다 (누르지 않는다).
목: 프로젝트를 스물 넘게 열어 본다 — 기록은 스물, 메뉴는 열.
금: 서툰 질문들로 리서치를 시작한다 — 따옴표·#·콜론이 든 질문, 아주 긴 질문, 빈 질문, 창에서 그만두기, 자리를 다른 폴더로."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scenrsb-'))
config = base / 'config'
proj = {n: base / n for n in ('구리 과제', '해운', '보고서 모음')}
UNC = r'\\사내-서버\공유\옛 과제'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


for name, d in proj.items():
    write(d / '메모.md', f'# {name} 메모\n\n내용.\n')
(proj['구리 과제'] / 'notes').mkdir()
write(proj['구리 과제'] / 'notes' / '읽을거리.md', '# 읽을거리\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.querySelector('.label, span')?.textContent.trim() || b.textContent.trim()) : null; }"
BAR = "() => { const b = window.__S?.pane?.scroller?.querySelector(':scope > .rs-bar'); return b ? { q: b.querySelector('.rs-q').textContent, gaps: [...b.querySelectorAll('.rs-gap')].map((g) => g.textContent) } : null; }"
TABS = "() => [...document.querySelectorAll('#lec-tablist .lec-tab')].map((t) => t.querySelector('.tab-name')?.textContent || t.textContent.replace('×', '').trim())"
ACTIVE = "() => document.querySelector('#lec-tablist .lec-tab.active')?.textContent.replace('×', '').trim()"


def boot(page, url):
    page.goto(url)
    page.wait_for_function("() => document.querySelector('#lec-tree .row.file') || document.querySelector('#lec-view.welcome h1')", timeout=30000)
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")


def menu(page):
    page.click('#lec-btn-recent')
    page.wait_for_selector('#lec-menu:not([hidden])')
    page.wait_for_timeout(150)
    items = page.evaluate(MENU)
    page.keyboard.press('Escape')
    return items


def close_tab(page, name):
    page.locator('#lec-tablist .lec-tab', has_text=name).first.click(button='middle')
    until(page, lambda: page.locator('#lec-tablist .lec-tab', has_text=name).count() == 0, ms=8000)
    page.wait_for_timeout(200)


def open_folder(page, d):
    page.evaluate("(p) => import('/static/js/tabs.js').then((m) => m.openFolder(p))", str(d))
    until(page, lambda: page.evaluate(ACTIVE) == d.name, ms=10000)


def saved():
    return json.loads((config / 'config.json').read_text(encoding='utf-8'))


def blank_map(page, question, *, folder=None, title=None, cancel=False):
    """리서치 탭의 질문 칸 → 빈 지도로 시작… (창의 값을 돌려준다)"""
    page.click('#lec-sidebar [data-tab="basket"]')
    page.fill('#lec-rs-q', question)
    page.click('#lec-rs-blank')
    page.wait_for_selector('#lec-newdoc:not([hidden])')
    got = {'title': page.input_value('#lec-newdoc-title'), 'folder': page.input_value('#lec-newdoc-folder')}
    if cancel:
        page.keyboard.press('Escape')
        return got
    if folder is not None:
        page.select_option('#lec-newdoc-folder', folder)
    if title is not None:
        page.fill('#lec-newdoc-title', title)
    page.click('#lec-newdoc-go')
    return got


try:
    # ---- 월 ----
    server, url, port = serve(proj['구리 과제'], config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1360, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        boot(page, url)
        print('[월 — 탐색기로 연 해운을 오후 내내, 보고서 모음은 잠깐]')
        page.evaluate("(p) => fetch('/api/open', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: p }) })", str(proj['해운']))
        expect(page, '탐색기로 연 해운이 탭으로 생기고 고른 탭', lambda: page.evaluate(ACTIVE) == '해운', ms=10000)
        page.locator('#lec-tablist .lec-tab', has_text='구리 과제').click()
        page.wait_for_timeout(300)
        page.locator('#lec-tablist .lec-tab', has_text='해운').click()
        page.wait_for_timeout(300)
        open_folder(page, proj['보고서 모음'])
        close_tab(page, '보고서 모음')
        page.locator('#lec-tablist .lec-tab', has_text='해운').click()   # 다시 해운으로 — 퇴근 전 마지막
        page.wait_for_timeout(400)
        rec = [Path(x).name for x in saved()['recent']]
        check('기록 — 해운(마지막에 씀) · 보고서 모음 · 구리 과제', rec[:3] == ['해운', '보고서 모음', '구리 과제'], rec)
        b.close()
    stop(server, base / '_')

    # ---- 화 ---- 다시 켠다 (지난 탭을 되살린다 — 처음 폴더 인자 없이 켜는 것과 같게 프로젝트 하나로 띄우되 탭 기록이 이긴다)
    server, url, port = serve(proj['구리 과제'], config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1360, 'height': 900})
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        boot(page, url)
        print('[화 — 다시 켜면]')
        tabs = page.evaluate(TABS)
        check('어제의 탭 둘이 되살아난다', sorted(tabs) == ['구리 과제', '해운'], tabs)
        items = menu(page)
        check('∨ — 열린 둘은 빼고 닫아 둔 보고서 모음', items and items[:2] == ['최근에 쓴 프로젝트', '보고서 모음'] and '해운' not in items and '구리 과제' not in items, items)

        # ---- 수 ----
        print('[수 — 탭을 모두 닫으면 시작 화면]')
        for name in list(page.evaluate(TABS)):
            close_tab(page, name)
        welcome = until(page, lambda: page.evaluate("() => [...document.querySelectorAll('#lec-view.welcome button[data-path] .t')].map((x) => x.textContent)") or None, ms=10000)
        check("시작 화면 — '최근에 쓴 프로젝트', 마지막에 고른 차례", welcome and welcome[:3][0] in ('해운', '구리 과제') and set(welcome[:3]) == {'해운', '구리 과제', '보고서 모음'}
              and page.evaluate("() => document.querySelector('#lec-view.welcome h2')?.textContent") == '최근에 쓴 프로젝트', welcome)
        page.locator('#lec-view.welcome button[data-path]', has_text='해운').click()
        expect(page, '시작 화면에서 고르면 그 프로젝트', lambda: page.evaluate(ACTIVE) == '해운', ms=10000)
        for f in proj['보고서 모음'].glob('*'):
            f.unlink()
        proj['보고서 모음'].rmdir()
        data = saved()
        data['recent'] = data['recent'][:1] + [UNC] + data['recent'][1:]
        (config / 'config.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')   # 예전 판이 남긴 공유 폴더 기록 (밖에서 고친 설정)
        page.wait_for_timeout(1500)
        items = menu(page)
        check('지워진 보고서 모음은 없고, 공유 폴더는 묻지 않고 그대로 (이름만)', items and '보고서 모음' not in items and '옛 과제' in items and '구리 과제' in items, items)
        check('설정에는 지워진 폴더도 남는다 — 다시 생기면 보인다', any(Path(x).name == '보고서 모음' for x in saved()['recent']))

        # ---- 목 ----
        print('[목 — 스물 넘게 열어 본다]')
        many = []
        for i in range(23):
            d = base / '많이' / f'과제 {i:02d}'
            write(d / 'a.md', f'# 과제 {i}\n')
            many.append(d)
        for d in many:
            page.evaluate("(p) => fetch('/api/open', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: p }) }).then(() => fetch('/api/state')).then((r) => r.json()).then((s) => { const t = s.projects.find((x) => x.root === p); return t && fetch('/api/close', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ p: t.id }) }); })", str(d))
        rec = saved()['recent']
        check('기록은 스물 — 닫을 때마다 돌아온 해운이 맨 앞, 그다음 가장 나중에 연 과제', len(rec) == 20 and [Path(x).name for x in rec[:2]] == ['해운', '과제 22'], [Path(x).name for x in rec[:3]])
        items = menu(page)
        check('메뉴는 열 — 머리말과 다른 폴더 열기·예제 열기', items and len([x for x in items if x.startswith('과제 ')]) == 10 and items[1] == '과제 22', items)

        # ---- 금 ----
        print('[금 — 서툰 질문들로 리서치]')
        page.locator('#lec-tablist .lec-tab', has_text='해운').click()
        page.wait_for_timeout(300)
        q1 = '"운임" 이 #1 걱정: 정말 오르나?  '
        got = blank_map(page, q1)
        check('따옴표·#·콜론은 제목에서 빈칸으로, 끝 빈칸은 뗀다', got['title'] == '운임 이 #1 걱정 정말 오르나', got)
        f1 = proj['해운'] / '운임 이 #1 걱정 정말 오르나.md'
        until(page, lambda: f1.exists(), ms=8000)
        head = f1.read_text(encoding='utf-8').split('\n')[2] if f1.exists() else ''
        check("머리 설정의 질문은 작은따옴표로 — 따옴표는 그대로", head == "question: '\"운임\" 이 #1 걱정: 정말 오르나?'", head)
        bar = until(page, lambda: (page.evaluate(BAR) or {}).get('q', '').startswith('"운임"') and page.evaluate(BAR), ms=10000)
        check('막대의 질문이 적은 그대로', bar and bar['q'] == '"운임" 이 #1 걱정: 정말 오르나?', bar)
        long_q = '하반기 컨테이너 운임이 ' + '선복 과잉과 수요 둔화, 항만 적체, 유가가 겹치는 가운데 ' * 6 + '오를까?'
        got = blank_map(page, long_q, cancel=True)
        check('아주 긴 질문 — 제목은 예순 자까지', len(got['title']) <= 60 and got['title'].startswith('하반기 컨테이너 운임이'), (len(got['title']), got['title']))
        check('창에서 Esc — 만들지 않는다', page.is_hidden('#lec-newdoc') and len(list(proj['해운'].rglob('*.md'))) == 2)
        got = blank_map(page, '', folder='', title='빈 질문 지도')
        check('빈 질문 — 제목의 처음 값은 새 리서치', got['title'] == '새 리서치', got)
        bar = until(page, lambda: (b_ := page.evaluate(BAR)) and b_['q'] == '(질문이 없습니다)' and b_, ms=10000)
        check('질문 없이 만든 지도 — 막대가 질문 없음을 먼저 알린다', bar and bar['gaps'][0] == '질문이 없습니다 — 머리 설정의 question', bar)
        (proj['해운'] / 'maps').mkdir()
        page.wait_for_timeout(300)
        got = blank_map(page, '선복은 언제 줄어드나?', folder='maps')
        f3 = proj['해운'] / 'maps' / '선복은 언제 줄어드나.md'
        until(page, lambda: f3.exists(), ms=8000)
        check('창에서 자리를 바꾸면 그 폴더에', f3.exists(), got)
        page.wait_for_timeout(1500)
        got = blank_map(page, '다음 질문', cancel=True)
        check('다음 지도의 자리는 가장 최근에 고친 지도의 폴더', got['folder'] == 'maps', got)
        files = sorted(str(x.relative_to(proj['해운'])).replace('\\', '/') for x in proj['해운'].rglob('*.md'))
        check('만든 것은 지도 셋뿐', files == ['maps/선복은 언제 줄어드나.md', '메모.md', '빈 질문 지도.md', '운임 이 #1 걱정 정말 오르나.md'], files)
        check('화면 오류 없음', not errors, errors)
        b.close()
    stop(server, base / '_')
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
