"""문서의 마인드맵 보기 (D262).

- 문서 탭 줄의 [글 · 나란히 · 마인드맵] 은 Lectern 문서에만 — 슬라이드·리서치 지도·html·코드·폴더 개요에는 없고 Alt+G 는 까닭을 알린다. 새로 연 문서는 늘 글.
- 나란히: 가지를 누르면 글의 현재 줄이 그 줄로, 글에서 줄을 옮기면 그 가지가 표시된다 (접힌 속이면 보이는 위 가지).
- 가지는 문서의 글 그대로 — 제목·목록·첫 문장·캡션. 문서는 고치지 않는다.
- 접고 펼치기: 동그라미·Space·수준 단추. 긴 문서는 읽히는 크기로 들어가는 데까지만. 문서가 바뀌어도, 다른 문서에 다녀와도 그대로.
- 마인드맵만: 글은 누르거나 초점을 받지 못한다. 표·차트·줄인 문단을 누르면 실제 모습의 카드. Enter·찾기는 나란히로 바꾸고 한다. Delete 는 아무것도 지우지 않는다.
- 좁은 칸은 위아래, 경계 끌기, 모두 펼치기 중에는 글만, 편집 모드는 덮는다, F6 한 바퀴, 터미널로 보내기, 영어 화면, 바깥 요청 없음."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_items, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-dmap-'))
proj = base / '구리 과제'
config = base / 'config'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


REPORT = """# 구매 시점 검토

석 달에 나눠 사기를 건의함. 6월 값이 전망 범위의 위쪽 끝에 있고, 둘째 달 값이 가장 낮았기 때문임.

## 7월 30%, 8월 40%로 나눠 삼

- 가격이 11,000달러 아래면 다음 달 몫을 앞당김
- 재고가 23만 t 아래면 **바로** 사들임
  - 거래소 재고는 매주 봄
  - 창고 재고는 매달 봄

## 둘째 달이 가장 쌌음

- 네 분기 내리 둘째 달 값이 낮았음

표 1. 분기 평균과 둘째 달 가격

| 분기 | 평균 | 둘째 달 |
|---|---:|---:|
| 1분기 | 9,754 | 9,460 |
| 2분기 | 11,220 | 10,980 |

자료: 월별 가격 (2026)

그림 1. 월별 가격

```vega-lite
{"data": {"values": [{"m": 1, "p": 9}, {"m": 2, "p": 8}]}, "mark": "line", "encoding": {"x": {"field": "m"}, "y": {"field": "p"}}}
```

## 맺음

끝.
"""
doc = write(proj / '검토.md', REPORT)
write(proj / '긴 보고서.md', '# 긴 보고서\n\n' + '\n'.join(f'## 절 {i}\n\n' + '\n'.join(f'- 절 {i}의 항목 {j}\n  - 세부 {j}-1\n  - 세부 {j}-2' for j in range(1, 6)) + '\n' for i in range(1, 9)))
write(proj / '네모.md', '# 네모 보고서\n\n□ 배경\n\n○ 값이 오름\n\n- 상반기 26%\n\n□ 결론\n\n○ 나눠 삼\n')
write(proj / '빈.md', '')
write(proj / '발표.md', '---\nmarp: true\n---\n\n# 발표\n\n---\n\n## 둘째 장\n')
write(proj / '지도.md', '---\nlectern: research\n---\n\n# 구리는 오르나\n\n## 가설\n\n- 하나\n')
write(proj / '쪽.html', '<!doctype html><title>쪽</title><h1>쪽</h1>')
write(proj / 'calc.py', 'print(1)\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
MM = """() => { const m = window.__S?.pane?.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling')) return null; const g = m.querySelector('svg.dm-svg > g');
  const of = (e) => { const c = e.cloneNode(true); c.querySelectorAll('.dm-count').forEach((x) => x.remove()); return c.textContent.trim(); };
  const all = [...m.querySelectorAll('.dm-n[data-i]')].sort((a, b) => a.dataset.i - b.dataset.i);
  return { nodes: all.map(of), kinds: all.map((e) => e.className.match(/dm-(root|head|item|para|table|chart|box|textbox|notes|math|code|figure|quote)/)[1]),
    sel: of(m.querySelector('.dm-n.sel') ?? document.createElement('i')), folded: [...m.querySelectorAll('g.markmap-fold .dm-n')].map(of), t: g?.getAttribute('transform'),
    levels: [...m.querySelectorAll('.dm-lv')].map((x) => x.textContent), now: m.querySelector('.dm-lv[aria-pressed="true"]')?.textContent ?? '', card: m.querySelector('.dm-card').hidden ? '' : m.querySelector('.dm-card-body').textContent }; }"""
MODE = "() => { const el = document.querySelector('#lec-docmap-mode'); return el.hidden ? '' : el.querySelector('[aria-pressed=\"true\"]').dataset.mode; }"
HERE = "() => window.__S.pane.here?.line ?? 0"
RECTS = """() => { const r = (s) => { const e = window.__S.pane.el.querySelector(s); if (!e || !e.offsetParent && getComputedStyle(e).position !== 'fixed') return null; const b = e.getBoundingClientRect(); return [b.left, b.top, b.width, b.height].map(Math.round); };
  return { text: r('.lec-scroll'), map: r('.lec-docmap'), pane: (() => { const b = window.__S.pane.el.getBoundingClientRect(); return [b.left, b.top, b.width, b.height].map(Math.round); })() }; }"""
CONFIG = "(k) => import('/static/js/api.js').then((m) => m.getJSON('/api/config')).then((c) => c[k])"
INSIDE = """(text) => { const m = window.__S.pane.docmap.box; const e = [...m.querySelectorAll('.dm-n')].find((x) => x.textContent.includes(text)); if (!e) return false; const a = e.getBoundingClientRect(), b = m.querySelector('.dm-svg').getBoundingClientRect();
  return a.left >= b.left - 1 && a.right <= b.right + 1 && a.top >= b.top - 1 && a.bottom <= b.bottom + 1; }"""
LINE_SEEN = """(n) => { const p = window.__S.pane; const e = [...p.view.querySelectorAll('[data-lines]')].filter((x) => { const [a, b] = x.dataset.lines.split('-').map(Number); return a <= n && n <= (b || a); }).pop();
  if (!e) return false; const r = e.getBoundingClientRect(), v = p.scroller.getBoundingClientRect(); return r.bottom > v.top && r.top < v.bottom; }"""


def go(page, path, kind='doc'):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: {json.dumps(kind)}, path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'{kind}|{path}', ms=10000)
    page.wait_for_timeout(250)


def steady(page):
    """마인드맵의 전환이 멈출 때까지 — 그때의 값"""
    last = None
    for _ in range(50):
        page.wait_for_timeout(120)
        now = page.evaluate(MM)
        if now and last and now == last:
            return now
        last = now
    return last


def mode(page, name):
    page.click(f'#lec-docmap-mode [data-mode="{name}"]')
    return steady(page) if name != 'text' else page.wait_for_timeout(150)


def node(page, text):
    """그 글의 가지 — 칸 밖에 있으면 먼저 '맞추기'"""
    if not page.evaluate(INSIDE, text):
        page.click('.lec-docmap:visible [data-dm-act="fit"]')
        steady(page)
    return page.locator('.lec-docmap:visible .dm-n', has_text=text).first


server, url, port = serve(proj, config)
outside = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url)
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.on('request', lambda r: outside.append(r.url) if not r.url.startswith(url) and not r.url.startswith(('data:', 'blob:')) else None)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[단추 — 볼 수 있는 문서에만]')
        go(page, '검토.md')
        check('처음 연 문서는 글', page.evaluate(MODE) == 'text' and page.evaluate(MM) is None, page.evaluate(MODE))
        for path in ['발표.md', '지도.md', '쪽.html', 'calc.py']:
            go(page, path)
            check(f'{path} 에는 단추가 없다', page.evaluate(MODE) == '', page.evaluate(MODE))
        page.keyboard.press('Alt+g')
        expect(page, '그런 화면의 Alt+G 는 까닭을 알린다', "() => document.querySelector('#lec-toast')?.textContent.includes('마인드맵 보기는 Lectern 문서에서') ?? false")
        go(page, '', 'overview')
        check('폴더 개요에도 없다', page.evaluate(MODE) == '', page.evaluate(MODE))

        print('[나란히]')
        go(page, '검토.md')
        before = doc.read_bytes()
        page.keyboard.press('Alt+g')
        mm = steady(page)
        check('Alt+G 는 처음에 나란히', page.evaluate(MODE) == 'split', page.evaluate(MODE))
        r = page.evaluate(RECTS)
        check('글은 왼쪽, 마인드맵은 오른쪽 — 반반', r['map'] and r['text'][0] < r['map'][0] and abs(r['map'][2] - r['pane'][2] / 2) < 4 and abs(r['text'][2] + r['map'][2] - r['pane'][2]) < 3, r)
        page.click('.lec-docmap [data-dm-level="all"]')
        mm = steady(page)
        want = ['구매 시점 검토', '석 달에 나눠 사기를 건의함.\u00a0…', '7월 30%, 8월 40%로 나눠 삼', '가격이 11,000달러 아래면 다음 달 몫을 앞당김', '재고가 23만 t 아래면 바로 사들임', '거래소 재고는 매주 봄', '창고 재고는 매달 봄',
                '둘째 달이 가장 쌌음', '네 분기 내리 둘째 달 값이 낮았음', '표 1. 분기 평균과 둘째 달 가격', '그림 1. 월별 가격', '맺음', '끝.']
        check('가지는 문서의 글 그대로 (문단은 첫 문장, 표·차트는 캡션)', mm and mm['nodes'] == want, mm and mm['nodes'])
        check('가지의 종류', mm and mm['kinds'] == ['root', 'para', 'head', 'item', 'item', 'item', 'item', 'head', 'item', 'table', 'chart', 'head', 'para'], mm and mm['kinds'])
        node(page, '창고 재고').click()
        expect(page, '가지를 누르면 글의 현재 줄이 그 줄로', lambda: page.evaluate(HERE) == 10, lambda: page.evaluate(HERE))
        node(page, '맺음').click()
        expect(page, '아래쪽 절도 — 글이 그리로 간다', lambda: page.evaluate(HERE) == 31 and page.evaluate(LINE_SEEN, 31), lambda: page.evaluate(HERE))
        node(page, '표 1.').click()
        expect(page, '표를 누르면 글의 그 표로', lambda: page.evaluate(LINE_SEEN, 20), lambda: page.evaluate(HERE))
        check('나란히 볼 때는 카드가 뜨지 않는다 (글이 옆에 있다)', page.evaluate(MM)['card'] == '', page.evaluate(MM)['card'])
        node(page, '가격이 11,000').click()
        page.wait_for_timeout(200)
        page.evaluate("() => window.__S.pane.scroller.focus()")
        page.keyboard.press('ArrowDown')
        expect(page, '글에서 줄을 옮기면 그 가지가 표시된다', lambda: page.evaluate(MM)['sel'] == '재고가 23만 t 아래면 바로 사들임', lambda: page.evaluate(MM)['sel'])
        page.keyboard.press('ArrowDown')
        expect(page, '하위 항목도', lambda: page.evaluate(MM)['sel'] == '거래소 재고는 매주 봄', lambda: page.evaluate(MM)['sel'])
        check('보기만으로 문서가 바뀌지 않는다', doc.read_bytes() == before)

        print('[접고 펼치기]')
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('ArrowLeft')
        expect(page, '← 는 위 가지', lambda: page.evaluate(MM)['sel'].startswith('재고가 23만'), lambda: page.evaluate(MM)['sel'])
        page.keyboard.press(' ')
        mm = steady(page)
        check('Space 로 접는다', mm['folded'] == ['재고가 23만 t 아래면 바로 사들임'] and '거래소 재고는 매주 봄' not in mm['nodes'], mm['folded'])
        page.evaluate("() => window.__S.pane.scroller.focus()")
        page.keyboard.press('ArrowDown')
        page.wait_for_timeout(250)
        mm = page.evaluate(MM)
        check('접힌 속의 줄로 가면 보이는 위 가지가 표시된다', page.evaluate(HERE) == 9 and mm['sel'].startswith('재고가 23만'), (page.evaluate(HERE), mm['sel']))
        page.locator('.lec-docmap:visible g.markmap-node', has_text='재고가 23만').locator('circle').first.click()
        mm = steady(page)
        check('동그라미로 펼친다', mm['folded'] == [] and '거래소 재고는 매주 봄' in mm['nodes'], mm['folded'])
        page.click('.lec-docmap [data-dm-level="1"]')
        mm = steady(page)
        check('수준 1 — 제목까지만', mm['nodes'] == [want[0], want[1], want[2], want[7], want[11]] and mm['now'] == '1', mm)
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Home')
        page.keyboard.press('ArrowRight')
        page.wait_for_timeout(200)
        page.keyboard.press('ArrowDown')
        steady(page)
        sel = page.evaluate(MM)['sel']
        check('↓ 는 같은 수준의 아래 가지', sel in want[1:12], sel)
        node(page, '7월 30%').click()
        page.wait_for_timeout(150)
        page.keyboard.press('ArrowRight')
        mm = steady(page)
        check('→ 는 접힌 가지를 펼친다', '가격이 11,000달러 아래면 다음 달 몫을 앞당김' in mm['nodes'] and '7월 30%, 8월 40%로 나눠 삼' not in mm['folded'] and '둘째 달이 가장 쌌음' in mm['folded'], mm['folded'])

        print('[문서가 바뀌면]')
        write(doc, REPORT.replace('창고 재고는 매달 봄', '창고 재고는 매달 봄\n  - 항만 재고도 봄').replace('## 맺음', '## 새 절\n\n- 새 항목\n\n## 맺음'))
        expect(page, '밖에서 고친 글이 가지에', lambda: '새 절' in (page.evaluate(MM) or {'nodes': []})['nodes'], lambda: page.evaluate(MM), ms=12000)
        mm = steady(page)
        check('접고 펼친 것은 그대로', '가격이 11,000달러 아래면 다음 달 몫을 앞당김' in mm['nodes'] and '둘째 달이 가장 쌌음' in mm['folded'] and '맺음' in mm['folded'], mm['folded'])
        check('고른 가지도 그대로', mm['sel'] == '7월 30%, 8월 40%로 나눠 삼', mm['sel'])
        go(page, '네모.md')
        check('다른 문서는 글로 연다', page.evaluate(MODE) == 'text', page.evaluate(MODE))
        mode(page, 'split')
        page.click('.lec-docmap [data-dm-level="all"]')
        mm = steady(page)
        check('□ ○ - 도 가지로', mm['nodes'] == ['네모 보고서', '배경', '값이 오름', '상반기 26%', '결론', '나눠 삼'], mm['nodes'])
        go(page, '검토.md')
        mm = steady(page)
        check('돌아오면 그 문서의 모양과 접고 펼친 것 그대로', page.evaluate(MODE) == 'split' and mm and '둘째 달이 가장 쌌음' in mm['folded'] and '가격이 11,000달러 아래면 다음 달 몫을 앞당김' in mm['nodes'], (page.evaluate(MODE), mm and mm['folded']))
        go(page, '빈.md')
        mode(page, 'split')
        mm = steady(page)
        check('빈 문서는 파일 이름 하나', mm and mm['nodes'] == ['빈'], mm)

        print('[긴 문서]')
        go(page, '긴 보고서.md')
        mm = mode(page, 'split')
        k = float(mm['t'].split('scale(')[1].rstrip(')')) if 'scale(' in mm['t'] else 1
        check('긴 문서는 제목까지만 — 글은 읽히는 크기', mm['now'] == '1' and len(mm['nodes']) == 9 and k >= 0.77, (mm['now'], len(mm['nodes']), k))
        node(page, '절 8').click()
        page.keyboard.press('Shift+Space')
        mm = steady(page)
        check('Shift+Space 는 그 아래를 모두', '세부 5-2' in mm['nodes'] and '절 7' in mm['folded'], mm['folded'])
        check('고른 가지가 화면 안에', page.evaluate(INSIDE, '절 8'))
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('ArrowRight')
        for _ in range(3):
            page.keyboard.press('ArrowDown')
        page.wait_for_timeout(500)
        sel = page.evaluate(MM)['sel']
        check('화살표로 간 가지가 화면 안에', sel and page.evaluate(INSIDE, sel), sel)
        page.keyboard.press('0')
        mm = steady(page)
        check("'맞추기'(0) 는 모두 보이게", page.evaluate(INSIDE, '절 1') and page.evaluate(INSIDE, '세부 5-2'), mm['t'])

        print('[마인드맵만]')
        go(page, '검토.md')
        mode(page, 'map')
        page.click('.lec-docmap [data-dm-level="all"]')
        steady(page)
        r = page.evaluate(RECTS)
        check('문서 칸을 덮는다', r['map'] == r['pane'], r)
        check('글은 누르거나 초점을 받지 못한다', page.evaluate("() => window.__S.pane.scroller.inert"))
        check('초점은 마인드맵에', page.evaluate("() => document.activeElement === window.__S.pane.docmap.box"))
        check('Alt+G 가 켤 모양을 기억한다', page.evaluate(CONFIG, 'docmap') == 'map', page.evaluate(CONFIG, 'docmap'))
        node(page, '표 1.').click()
        expect(page, '표를 누르면 실제 표의 카드', lambda: '11,220' in page.evaluate(MM)['card'] and '자료: 월별 가격' in page.evaluate(MM)['card'], lambda: page.evaluate(MM)['card'][:200])
        page.wait_for_timeout(400)
        box = page.evaluate("""() => { const m = window.__S.pane.docmap.box; const a = m.querySelector('.dm-n.sel').getBoundingClientRect(), c = m.querySelector('.dm-card').getBoundingClientRect(); return [a.bottom, c.top, c.height, m.querySelectorAll('.dm-card table').length]; }""")
        check('카드가 고른 가지를 가리지 않는다', box[0] <= box[1] + 1 and box[3] == 1, box)
        node(page, '그림 1.').click()
        expect(page, '차트도 그려진 그대로', "() => { const s = window.__S.pane.docmap.box.querySelector('.dm-card-body svg, .dm-card-body canvas'); return !!s && s.getBoundingClientRect().height > 60; }", ms=8000)
        node(page, '석 달에 나눠').click()
        expect(page, '줄인 문단은 전문', lambda: '둘째 달 값이 가장 낮았기 때문임' in page.evaluate(MM)['card'], lambda: page.evaluate(MM)['card'])
        ids = page.evaluate("() => { const ids = [...document.querySelectorAll('[id]')].map((e) => e.id); return ids.filter((x, i) => ids.indexOf(x) !== i && !x.startsWith('clip')); }")
        check('카드의 사본이 문서의 id 를 겹치지 않는다', not ids, ids[:5])
        page.keyboard.press('Escape')
        expect(page, 'Esc 로 카드를 닫는다', lambda: page.evaluate(MM)['card'] == '')
        node(page, '맺음').click()
        page.wait_for_timeout(200)
        check('줄이지 않은 가지는 카드가 없다', page.evaluate(MM)['card'] == '')
        now = doc.read_bytes()
        for key in ['Backspace', 'Control+m', 'j', 'd', 'x']:   # 문서의 글을 바꾸는 키 가운데 마인드맵의 것(D264 — mapedit.py)이 아닌 것
            page.evaluate("() => window.__S.pane.docmap.box.focus()")
            page.keyboard.press(key)
            page.wait_for_timeout(120)
            page.keyboard.press('Escape')
        page.wait_for_timeout(500)
        check('마인드맵에 초점이 있으면 문서의 다른 키가 줄을 바꾸지 않는다', doc.read_bytes() == now)
        if page.evaluate(MODE) != 'map':
            mode(page, 'map')
        node(page, '새 항목').click()
        page.wait_for_timeout(200)
        page.keyboard.press('Enter')
        expect(page, 'Enter 는 마인드맵에서 바로 고친다 (D264)', lambda: page.evaluate(MODE) == 'map' and page.evaluate("() => document.querySelector('.dm-edit textarea')?.value ?? ''") == '새 항목', lambda: page.evaluate(MODE))
        page.keyboard.press('Escape')
        node(page, '표 1.').click()
        page.wait_for_timeout(200)
        page.keyboard.press('Enter')
        expect(page, '표에서 Enter 는 나란히로 바꾸고 글에서 고친다', lambda: page.evaluate(MODE) == 'split', lambda: page.evaluate(MODE))
        page.keyboard.press('Escape')
        node(page, '새 항목').click()
        page.wait_for_timeout(200)
        page.locator('.lec-docmap:visible .dm-n.sel').click(button='right')
        page.keyboard.press('Escape')
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Enter')
        until(page, "() => !!document.querySelector('.dm-edit textarea')")
        page.keyboard.press('End')
        page.keyboard.type(' 고침')
        page.keyboard.press('Control+s')
        expect(page, '고친 글이 문서와 가지에', lambda: '새 항목 고침' in doc.read_text(encoding='utf-8') and any('새 항목 고침' in x for x in page.evaluate(MM)['nodes']), lambda: page.evaluate(MM)['nodes'], ms=10000)
        page.keyboard.press('Escape')
        mode(page, 'map')
        page.keyboard.press('Control+f')
        expect(page, '찾기는 글이 보이게 하고', lambda: page.evaluate(MODE) == 'split' and page.evaluate("() => !document.querySelector('#lec-findbar').hidden"), lambda: page.evaluate(MODE))
        page.keyboard.press('Escape')
        mode(page, 'map')
        page.keyboard.press('Alt+g')
        page.wait_for_timeout(200)
        check('Alt+G 로 글로 돌아오고', page.evaluate(MODE) == 'text' and page.evaluate(MM) is None and not page.evaluate("() => window.__S.pane.scroller.inert"), page.evaluate(MODE))
        page.keyboard.press('Alt+g')
        steady(page)
        check('다시 누르면 마지막에 고른 마인드맵만', page.evaluate(MODE) == 'map', page.evaluate(MODE))

        print('[우클릭·보내기]')
        node(page, '재고가 23만').click(button='right')
        items = menu_items(page)
        check('우클릭 메뉴 — 글에서 보기·글 고치기·접기·보내기·위치 복사', all(any(w in x for x in items) for w in ['글에서 보기', '글 고치기', '접기', '위치 복사']) and any('보내기' in x for x in items), items)
        page.keyboard.press('Escape')
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Shift+ArrowLeft')
        expect(page, '위치 복사는 아래 가지까지의 줄', lambda: '검토.md 8~11행' in page.evaluate("() => navigator.clipboard.readText()"), lambda: page.evaluate("() => navigator.clipboard.readText()"))

        print('[칸과 함께]')
        mode(page, 'split')
        g = page.locator('.lec-docmap:visible .dm-grip').bounding_box()
        page.mouse.move(g['x'] + 3, g['y'] + 200)
        page.mouse.down()
        page.mouse.move(g['x'] + 203, g['y'] + 200, steps=4)
        page.mouse.up()
        page.wait_for_timeout(300)
        r = page.evaluate(RECTS)
        share = page.evaluate(CONFIG, 'docmap_width')
        check('경계를 끌면 폭이 바뀌고 기억한다', abs(r['map'][2] / r['pane'][2] - share) < 0.02 and share < 0.42, (r, share))
        page.locator('.lec-docmap:visible .dm-grip').dblclick()
        page.wait_for_timeout(300)
        check('두 번 누르면 반반', page.evaluate(CONFIG, 'docmap_width') == 0.5, page.evaluate(CONFIG, 'docmap_width'))
        page.evaluate("() => window.__S.pane.scroller.focus()")
        page.keyboard.press('F6')
        check('F6 은 글 다음에 마인드맵', page.evaluate("() => window.__S.pane.docmap.box.contains(document.activeElement)"), page.evaluate("() => document.activeElement?.className"))
        page.keyboard.press('Shift+F6')
        check('Shift+F6 은 글로', page.evaluate("() => window.__S.pane.scroller.contains(document.activeElement)"), page.evaluate("() => document.activeElement?.className"))
        page.set_viewport_size({'width': 900, 'height': 900})
        page.wait_for_timeout(500)
        r = page.evaluate(RECTS)
        check('좁은 칸은 위아래로', r['map'][1] > r['text'][1] and abs(r['map'][2] - r['pane'][2]) < 3, r)
        page.set_viewport_size({'width': 1400, 'height': 900})
        page.wait_for_timeout(400)
        mode(page, 'map')
        page.click('#lec-doctab-spread')
        page.wait_for_timeout(500)
        check('모두 펼치기 중에는 글만 — 단추도 없다', page.evaluate(RECTS)['map'] is None and page.evaluate(MODE) == '' and not page.evaluate("() => window.__S.pane.scroller.inert"), page.evaluate(RECTS))
        page.keyboard.press('Escape')
        page.wait_for_timeout(500)
        if page.evaluate("() => document.documentElement.classList.contains('spread-on')"):
            page.evaluate("() => import('/static/js/spread.js').then((m) => m.leaveSpread())")
            page.wait_for_timeout(400)
        check('끝내면 마인드맵으로', page.evaluate(MODE) == 'map' and page.evaluate(RECTS)['map'] is not None and page.evaluate("() => window.__S.pane.scroller.inert"), page.evaluate(MODE))
        page.evaluate("() => import('/static/js/editor.js').then((m) => m.toggleEditor())")
        until(page, "() => !!window.__S.pane.editor", ms=15000)
        page.wait_for_timeout(300)
        over = page.evaluate("() => { const r = window.__S.pane.el.getBoundingClientRect(); return !!document.elementFromPoint(r.left + r.width * 0.75, r.top + 200)?.closest('.lec-editor'); }")
        check('편집 모드는 마인드맵 위를 덮고 원문을 고칠 수 있다', over and page.evaluate("() => !window.__S.pane.editor.cm.getWrapperElement().closest('[inert]')"), over)
        page.evaluate("() => import('/static/js/editor.js').then((m) => m.toggleEditor())")
        page.wait_for_timeout(400)
        page.emulate_media(media='print')
        check('인쇄에는 나오지 않는다', page.evaluate("() => { const b = window.__S.pane.docmap?.box; return !b || getComputedStyle(b).display === 'none'; }"))
        page.emulate_media(media='screen')
        page.emulate_media(color_scheme='dark')
        page.wait_for_timeout(400)
        dark = page.evaluate("() => { const b = window.__S.pane.docmap.box; const lum = (c) => { const [r, g, u] = c.match(/[\\d.]+/g).map(Number); return (r + g + u) / 3; }; return [lum(getComputedStyle(b).backgroundColor), lum(getComputedStyle(b.querySelector('.dm-item, .dm-head')).color)]; }")
        check('어두운 화면에서 글이 읽힌다', dark[1] - dark[0] > 90, dark)
        check('화면 오류 없음', not errors, errors[:3])
        check('바깥 요청 없음', not outside, outside[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)

base2 = Path(tempfile.mkdtemp(prefix='lec-dmap-en-'))
write(base2 / 'copper' / 'review.md', '# Review\n\nBuy in three lots. Prices are high.\n\n## Split the order\n\n- Move up if prices fall\n')
(base2 / 'config').mkdir()
(base2 / 'config' / 'config.json').write_text(json.dumps({'language': 'en', 'toc_visible': False}), encoding='utf-8')
server, url, port = serve(base2 / 'copper', base2 / 'config')
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 900})
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        print('[영어]')
        go(page, 'review.md')
        mm = mode(page, 'split')
        texts = page.evaluate("() => [...document.querySelectorAll('#lec-docmap-mode button')].map((x) => x.textContent).concat(document.querySelector('.dm-levels').textContent, document.querySelector('[data-dm-act=\"fit\"]').textContent)")
        check('영어 화면의 말', texts[:3] == ['Text', 'Side by side', 'Mind map'] and not any('가' <= c <= '힣' for x in texts for c in x), texts)
        check('영어 문서', mm and mm['nodes'][:2] == ['Review', 'Buy in three lots.\u00a0…'], mm and mm['nodes'])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외 (영어)')
finally:
    stop(server, base2)
report()
