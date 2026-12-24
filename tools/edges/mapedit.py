"""마인드맵에서 고치기 (D264).

- 가지의 글: Enter·F2 로 그 자리에 칸, Enter 저장, Esc 그만두기, 바깥을 누르면 저장. 문서에는 그 줄만 바뀐다.
- 새 가지: Shift+Enter 아래에(이어 쓰기), Ctrl+Shift+Enter 위에, 문서 제목에서는 하위에. 글을 쓰지 않으면 문서는 그대로.
- 옮기기·레벨·지우기: Alt+↑·↓, Tab, Alt+Shift+←·→, Delete — 한 번에. 할 수 없으면 까닭을 알리고 문서는 그대로.
- 끌기: 앞·뒤·하위에. 놓을 수 없는 곳은 끄는 동안 알리고, Esc 는 그만두기. 표는 캡션·자료 줄까지 한 덩어리.
- Ctrl+Z·Y 는 마인드맵에서도. 접고 펼친 것과 고른 가지가 이어진다. 나란히에서도, 보기만 하는 프로젝트에서는 고치지 않는다.
"""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, menu_items, menu_pick, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-dmed-'))
proj = base / '구리 과제'
config = base / 'config'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


REPORT = """# 구매 시점 검토

석 달에 나눠 사기를 건의함. 6월 값이 전망 범위의 위쪽 끝에 있음.

## 1. 나눠 삼

- 가격이 낮으면 앞당김
- 재고가 23만 t 아래면 **바로** 사들임
  - 거래소 재고는 매주 봄
  - 창고 재고는 매달 봄
- 환율은 따로 봄

## 2. 둘째 달이 가장 쌌음

- 네 분기 내리 낮았음

표 1. 분기 평균

| 분기 | 평균 |
|---|---:|
| 1분기 | 9,754 |

자료: 월별 가격 (2026)

## 3. 맺음

끝.
"""
doc = write(proj / '검토.md', REPORT)
box_doc = write(proj / '네모.md', '# 네모 보고서\n\n□ 배경\n\n○ 값이 오름\n\n- 상반기 26%\n\n- 하반기 둔화\n\n□ 결론\n\n○ 나눠 삼\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
MM = """() => { const m = window.__S?.pane?.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling')) return null; const g = m.querySelector('svg.dm-svg > g');
  const of = (e) => { const c = e.cloneNode(true); c.querySelectorAll('.dm-count').forEach((x) => x.remove()); return c.textContent.trim(); };
  if (m.querySelector('.dm-gone')) return null;
  const all = [...m.querySelectorAll('.dm-n[data-i]')].sort((a, b) => a.dataset.i - b.dataset.i);
  return { nodes: all.map(of), sel: of(m.querySelector('.dm-n.sel') ?? document.createElement('i')), t: g?.getAttribute('transform'),
    folded: [...m.querySelectorAll('g.markmap-fold .dm-n')].map(of), edit: m.querySelector('.dm-edit textarea')?.value ?? null, focus: document.activeElement === m || m.contains(document.activeElement) }; }"""
TOAST = "() => { const x = document.querySelector('#lec-toast'); return x && !x.hidden ? x.textContent : ''; }"
AT = """(text) => { const e = [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].find((x) => x.textContent.includes(text)); const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }"""


def go(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{path}', ms=10000)
    page.wait_for_timeout(250)


def steady(page):
    last = None
    for _ in range(50):
        page.wait_for_timeout(100)
        now = page.evaluate(MM)
        if now and last and now == last:
            return now
        last = now
    return last


def pick(page, text):
    """그 가지를 고른다"""
    page.locator('.lec-docmap:visible .dm-n:not(.dm-gone)', has_text=text).first.click()
    steady(page)


def lines(path):
    return path.read_text(encoding='utf-8').split('\n')


def became(page, name, path, want, ms=5000):
    """문서가 그렇게 바뀌고 마인드맵이 따라왔는지"""
    ok = until(page, lambda: path.read_text(encoding='utf-8') == want, ms=ms)
    check(name, ok, '\n'.join(f'{a!r}  <- {b!r}' for a, b in zip(want.split('\n'), lines(path)) if a != b)[:700] or len(lines(path)))
    return steady(page)


def reset(page, path, text):
    path.write_text(text, encoding='utf-8', newline='\n')
    page.wait_for_timeout(700)
    return steady(page)


def drag(page, what, to, fx=0.5, fy=0.5, drop=True, dx=0):
    a, b = page.evaluate(AT, what), page.evaluate(AT, to)
    page.mouse.move(a[0] + 12, a[1] + a[3] / 2)
    page.mouse.down()
    x, y = b[0] + b[2] * fx + dx, b[1] + b[3] * fy
    page.mouse.move((a[0] + x) / 2, (a[1] + y) / 2, steps=4)
    page.mouse.move(x, y, steps=6)
    page.wait_for_timeout(120)
    if drop:
        page.mouse.up()


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = ctx.new_page()
        page.set_default_timeout(8000)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('console', lambda m: errors.append(m.text[:200]) if m.type == 'error' and 'attribute' in m.text else None)   # 그림의 자리가 NaN 이면
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        go(page, '검토.md')
        page.click('#lec-docmap-mode [data-mode="map"]')
        steady(page)
        page.click('.lec-docmap [data-dm-level="all"]')
        steady(page)

        print('[가지의 글]')
        pick(page, '환율은')
        page.keyboard.press('Enter')
        expect(page, 'Enter — 그 자리에 칸이 열린다', lambda: page.evaluate(MM)['edit'] == '환율은 따로 봄', lambda: page.evaluate(MM))
        page.keyboard.type(' (월말)')
        page.keyboard.press('Enter')
        mm = became(page, 'Enter 로 저장 — 그 줄만', doc, REPORT.replace('환율은 따로 봄', '환율은 따로 봄 (월말)'))
        check('가지도 바뀌고 고른 채', mm['sel'] == '환율은 따로 봄 (월말)' and mm['edit'] is None and mm['focus'], mm)
        page.keyboard.press('Control+z')
        mm = became(page, 'Ctrl+Z 로 되돌리기', doc, REPORT)
        check('되돌린 가지가 보인다', '환율은 따로 봄' in mm['nodes'], mm['nodes'])
        page.keyboard.press('Control+y')
        became(page, 'Ctrl+Y 로 다시', doc, REPORT.replace('환율은 따로 봄', '환율은 따로 봄 (월말)'))
        page.keyboard.press('Control+z')
        became(page, '다시 되돌리기', doc, REPORT)
        page.keyboard.press('F2')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        box = "() => { const a = document.querySelector('.dm-edit textarea'); return [a.offsetWidth, a.clientHeight / parseFloat(getComputedStyle(a).lineHeight)]; }"
        wide0, high0 = page.evaluate(box)
        page.keyboard.type('지울 글 — 쓰는 만큼 칸이 넓어지고, 그래도')
        wide1, high1 = page.evaluate(box)
        page.keyboard.type(' 모자라면 줄이 바뀌어 아래로 길어진다. 가려지는 글이 없게')
        wide2, high2 = page.evaluate(box)
        check('칸은 글을 따라 넓어지고, 끝까지 가면 아래로', high0 < 1.7 and high1 < 1.7 and wide1 > wide0 and wide2 <= 460 and high2 > 1.9, [wide0, high0, wide1, high1, wide2, high2])
        page.keyboard.press('Escape')
        page.wait_for_timeout(400)
        check('Esc 는 그만두기 — 문서 그대로', doc.read_text(encoding='utf-8') == REPORT and page.evaluate(MM)['edit'] is None and page.evaluate(MM)['focus'], page.evaluate(MM))
        pick(page, '바로')
        page.keyboard.press('Enter')
        expect(page, '칸에는 원문이 (굵게 표시도)', lambda: page.evaluate(MM)['edit'] == '재고가 23만 t 아래면 **바로** 사들임', lambda: page.evaluate(MM)['edit'])
        page.keyboard.press('End')
        page.keyboard.type('!')
        page.mouse.click(700, 860)
        became(page, '바깥을 누르면 저장', doc, REPORT.replace('사들임', '사들임!'))
        page.locator('.lec-docmap .dm-n.sel').first.wait_for()
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Control+z')
        became(page, '되돌리기', doc, REPORT)
        pick(page, '2. 둘째')
        page.keyboard.press('Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.press('Control+a')
        page.keyboard.type('둘째 달이 쌌음')
        page.keyboard.press('Enter')
        became(page, '제목도 — 번호를 지워도 문서의 차례대로 다시 달린다', doc, REPORT.replace('2. 둘째 달이 가장 쌌음', '2. 둘째 달이 쌌음'))
        reset(page, doc, REPORT)

        print('[새 가지]')
        pick(page, '창고 재고')
        page.keyboard.press('Shift+Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.press('Enter')
        page.wait_for_timeout(300)
        check('글을 쓰지 않으면 문서는 그대로', doc.read_text(encoding='utf-8') == REPORT and page.evaluate(MM)['edit'] is None)
        page.keyboard.press('Shift+Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.type('하나')
        page.keyboard.press('Shift+Enter')
        page.keyboard.type('둘')
        page.keyboard.press('Shift+Enter')
        page.keyboard.type('셋')
        page.keyboard.press('Enter')
        three = REPORT.replace('  - 창고 재고는 매달 봄\n', '  - 창고 재고는 매달 봄\n  - 하나\n  - 둘\n  - 셋\n')
        mm = became(page, 'Shift+Enter 로 이어 쓰기 셋', doc, three)
        check('마지막 것을 고른 채', mm['sel'] == '셋', mm['sel'])
        for _ in range(3):
            page.keyboard.press('Control+z')
        became(page, 'Ctrl+Z 세 번이면 처음으로', doc, REPORT)
        pick(page, '거래소 재고')
        page.keyboard.press('Control+Shift+Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.type('위에 하나')
        page.keyboard.press('Enter')
        became(page, 'Ctrl+Shift+Enter 는 위에', doc, REPORT.replace('  - 거래소', '  - 위에 하나\n  - 거래소'))
        reset(page, doc, REPORT)
        pick(page, '네 분기')
        page.keyboard.press('Shift+Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.type('하위로 갈 것')
        page.keyboard.press('Tab')
        page.keyboard.press('Enter')
        became(page, '새 가지의 칸에서 Tab 은 하위로', doc, REPORT.replace('- 네 분기 내리 낮았음\n', '- 네 분기 내리 낮았음\n  - 하위로 갈 것\n'))
        reset(page, doc, REPORT)
        pick(page, '1. 나눠')
        page.keyboard.press('Shift+Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.type('새 절')
        page.keyboard.press('Enter')
        t = REPORT.replace('## 2. 둘째', '## 2. 새 절\n\n## 3. 둘째').replace('## 3. 맺음', '## 4. 맺음')
        became(page, '절 아래에 새 절 — 제목 번호가 맞춰진다', doc, t)
        page.keyboard.press('Control+z')
        became(page, '번호까지 한 번에 되돌린다', doc, REPORT)

        print('[옮기기 · 레벨 · 지우기]')
        pick(page, '환율은')
        page.keyboard.press('Alt+ArrowUp')
        page.keyboard.press('Alt+ArrowUp')
        moved = REPORT.replace('- 환율은 따로 봄\n', '').replace('- 가격이 낮으면', '- 환율은 따로 봄\n- 가격이 낮으면')
        mm = became(page, 'Alt+↑ 두 번을 잇달아 — 형제 둘을 넘는다', doc, moved)
        check('고른 가지가 따라간다', mm['sel'] == '환율은 따로 봄', mm['sel'])
        page.keyboard.press('Alt+ArrowUp')
        expect(page, '첫째에서 더 위로는 알린다', lambda: '더 옮길 곳이 없습니다' in page.evaluate(TOAST), lambda: page.evaluate(TOAST))
        page.keyboard.press('Tab')
        expect(page, '앞 가지가 없으면 안으로 못 간다', lambda: '앞에 같은 수준의' in page.evaluate(TOAST), lambda: page.evaluate(TOAST))
        check('문서는 그대로', doc.read_text(encoding='utf-8') == moved)
        reset(page, doc, REPORT)
        pick(page, '재고가 23만')
        page.keyboard.press('Tab')
        became(page, 'Tab — 하위까지 안으로', doc, REPORT.replace('- 재고가', '  - 재고가').replace('  - 거래소', '    - 거래소').replace('  - 창고', '    - 창고'))
        page.keyboard.press('Shift+Tab')
        became(page, 'Shift+Tab — 다시 밖으로', doc, REPORT)
        pick(page, '2. 둘째')
        page.keyboard.press('Alt+ArrowDown')
        head, one, two, three_ = REPORT.split('## ')[0], *['## ' + x for x in REPORT.split('## ')[1:]]
        t = head + one + '## 2. 맺음\n\n끝.\n\n' + two.replace('## 2.', '## 3.').rstrip('\n') + '\n'
        became(page, '절을 아래로 — 글과 표가 함께, 번호도', doc, t)
        page.keyboard.press('Control+z')
        became(page, '되돌리기', doc, REPORT)
        pick(page, '표 1.')
        page.keyboard.press('Delete')
        t = REPORT.replace('표 1. 분기 평균\n\n| 분기 | 평균 |\n|---|---:|\n| 1분기 | 9,754 |\n\n자료: 월별 가격 (2026)\n\n', '')
        became(page, 'Delete — 표는 캡션과 자료 줄까지', doc, t)
        page.keyboard.press('Control+z')
        became(page, '되돌리기', doc, REPORT)
        pick(page, '재고가 23만')
        page.keyboard.press('Delete')
        became(page, 'Delete — 하위까지', doc, REPORT.replace('- 재고가 23만 t 아래면 **바로** 사들임\n  - 거래소 재고는 매주 봄\n  - 창고 재고는 매달 봄\n', ''))
        expect(page, '하위의 수를 알린다', lambda: '하위 2개까지' in page.evaluate(TOAST), lambda: page.evaluate(TOAST))
        reset(page, doc, REPORT)
        pick(page, '구매 시점')
        page.keyboard.press('Delete')
        expect(page, '문서 제목은 지우지 않는다', lambda: '문서 제목과 각주' in page.evaluate(TOAST) and doc.read_text(encoding='utf-8') == REPORT, lambda: page.evaluate(TOAST))

        print('[서두를 때]')
        pick(page, '창고 재고')
        page.keyboard.press('Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.press('Shift+Tab')
        page.keyboard.type(' 이어서 친 글', delay=15)
        page.keyboard.press('Enter')
        became(page, '글 칸에서 Shift+Tab 을 누르고 바로 이어 쳐도 글이 새지 않는다', doc, REPORT.replace('  - 창고 재고는 매달 봄', '- 창고 재고는 매달 봄 이어서 친 글'))
        reset(page, doc, REPORT)
        pick(page, '가격이 낮으면')
        page.keyboard.press('Alt+ArrowDown')
        page.keyboard.press('Shift+Enter')
        page.keyboard.type('곧바로 쓴 것', delay=10)
        page.keyboard.press('Enter')
        became(page, '옮기고 곧바로 새 가지 — 옮긴 자리의 아래에', doc, REPORT.replace('- 가격이 낮으면 앞당김\n', '').replace('  - 창고 재고는 매달 봄\n', '  - 창고 재고는 매달 봄\n- 가격이 낮으면 앞당김\n- 곧바로 쓴 것\n'))
        page.keyboard.press('Control+z')
        page.keyboard.press('Control+z')
        became(page, '되돌리기 둘을 잇달아', doc, REPORT)
        page.keyboard.press('Alt+ArrowDown')
        page.keyboard.press('Control+z')
        page.wait_for_timeout(900)
        check('옮기고 곧바로 Ctrl+Z — 옮긴 것을 되돌린다', doc.read_text(encoding='utf-8') == REPORT, lines(doc)[4:12])
        pick(page, '환율은')
        page.keyboard.press('Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.type(' — 내가 쓴 글')
        theirs = REPORT.replace('- 환율은 따로 봄', '- 환율은 매주 봄')
        doc.write_text(theirs, encoding='utf-8', newline='\n')
        page.wait_for_timeout(900)
        page.keyboard.press('Enter')
        page.wait_for_timeout(900)
        check('같은 줄을 다른 곳에서 고쳤으면 덮지 않는다', doc.read_text(encoding='utf-8') == theirs, lines(doc)[10])
        check('쓰던 글은 칸에 남는다', page.evaluate(MM)['edit'] == '환율은 따로 봄 — 내가 쓴 글', page.evaluate(MM)['edit'])
        expect(page, '까닭을 알린다', lambda: '다른 곳에서' in page.evaluate(TOAST), lambda: page.evaluate(TOAST))
        page.keyboard.press('Escape')
        reset(page, doc, REPORT)
        pick(page, '환율은')
        page.keyboard.press('Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.type('!')
        doc.write_text(REPORT.replace('끝.', '끝.\n\n- 다른 곳의 새 글'), encoding='utf-8', newline='\n')
        page.wait_for_timeout(900)
        page.keyboard.type('!')
        page.keyboard.press('Enter')
        became(page, '쓰는 사이 다른 곳이 바뀌었으면 둘 다 남는다', doc, REPORT.replace('따로 봄', '따로 봄!!').replace('끝.', '끝.\n\n- 다른 곳의 새 글'))
        reset(page, doc, REPORT)
        pick(page, '환율은')
        page.keyboard.press('Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')
        page.keyboard.press('Enter')
        page.wait_for_timeout(400)
        check('빈 글로 바꾸지 않는다', doc.read_text(encoding='utf-8') == REPORT and 'Delete' in page.evaluate(TOAST), page.evaluate(TOAST))

        print('[끌기]')
        drag(page, '환율은', '거래소 재고', fy=0.1)
        became(page, '위쪽에 놓으면 그 앞 — 하위의 수준으로', doc, REPORT.replace('- 환율은 따로 봄\n', '').replace('  - 거래소', '  - 환율은 따로 봄\n  - 거래소'))
        page.keyboard.press('Control+z')
        became(page, '되돌리기', doc, REPORT)
        drag(page, '환율은', '네 분기', fy=0.5)
        became(page, '가운데에 놓으면 하위로 — 다른 절로도', doc, REPORT.replace('- 환율은 따로 봄\n', '').replace('- 네 분기 내리 낮았음\n', '- 네 분기 내리 낮았음\n  - 환율은 따로 봄\n'))
        page.keyboard.press('Control+z')
        became(page, '되돌리기', doc, REPORT)
        drag(page, '표 1.', '3. 맺음', fy=0.5)
        table = '표 1. 분기 평균\n\n| 분기 | 평균 |\n|---|---:|\n| 1분기 | 9,754 |\n\n자료: 월별 가격 (2026)\n'
        became(page, '표를 다른 절에 — 캡션·자료 줄까지', doc, REPORT.replace(table + '\n', '').rstrip('\n') + '\n\n' + table)
        page.keyboard.press('Control+z')
        became(page, '되돌리기', doc, REPORT)
        drag(page, '2. 둘째', '거래소 재고', drop=False)
        ghost = page.evaluate("() => { const g = document.querySelector('.dm-ghost'); return g ? g.textContent : ''; }")
        check('끄는 동안 무엇을 끄는지 (하위의 수도)', '둘째 달이 가장 쌌음' in ghost and '+2' in ghost, ghost)
        page.keyboard.press('Escape')
        page.mouse.up()
        page.wait_for_timeout(300)
        check('Esc 는 그만두기', doc.read_text(encoding='utf-8') == REPORT and page.evaluate("() => !document.querySelector('.dm-ghost, .dm-drop')"))
        drag(page, '재고가 23만', '끝.', drop=False)
        page.wait_for_timeout(100)
        no = page.evaluate("() => [document.querySelector('.dm-ghost').className, document.querySelector('.dm-ghost').textContent, document.querySelector('.dm-drop').className]")
        page.mouse.up()
        page.wait_for_timeout(500)
        check('문단에 놓으면 그 앞이나 뒤로 (하위는 안 된다)', 'dm-drop-into' not in no[2] and 'dm-no' not in no[0], no)
        reset(page, doc, REPORT)
        t0 = page.evaluate(MM)['t']
        page.mouse.move(1300, 700)
        page.mouse.down()
        page.mouse.move(1240, 660, steps=5)
        page.mouse.up()
        page.wait_for_timeout(300)
        check('빈 곳을 끌면 마인드맵이 움직인다', page.evaluate(MM)['t'] != t0 and doc.read_text(encoding='utf-8') == REPORT)

        print('[메뉴 · 접은 가지]')
        page.click('.lec-docmap [data-dm-act="fit"]')
        steady(page)
        page.locator('.lec-docmap .dm-n', has_text='환율은').first.click(button='right')
        items = menu_items(page)
        check('우클릭 메뉴에 고치는 항목', all(any(w in x for x in items) for w in ['글 고치기', '아래에 새 항목', '하위에 새 항목', '옮기기', '지우기', '글에서 보기']), items)
        menu_pick(page, '하위에 새 항목')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.type('원/달러')
        page.keyboard.press('Enter')
        became(page, '메뉴로 하위에 새 항목', doc, REPORT.replace('- 환율은 따로 봄\n', '- 환율은 따로 봄\n  - 원/달러\n'))
        reset(page, doc, REPORT)
        pick(page, '재고가 23만')
        page.keyboard.press('Space')
        steady(page)
        check('접는다', '재고가 23만 t 아래면 바로 사들임' in page.evaluate(MM)['folded'], page.evaluate(MM)['folded'])
        page.keyboard.press('Alt+ArrowUp')
        mm = became(page, '접은 채 옮긴다', doc, REPORT.replace('- 가격이 낮으면 앞당김\n', '').replace('  - 창고 재고는 매달 봄\n', '  - 창고 재고는 매달 봄\n- 가격이 낮으면 앞당김\n'))
        check('옮긴 가지는 접힌 채, 다른 가지는 펼친 채', mm['folded'] == ['재고가 23만 t 아래면 바로 사들임'], mm['folded'])
        reset(page, doc, REPORT)

        print('[글머리 글자 · 나란히]')
        go(page, '네모.md')
        page.click('#lec-docmap-mode [data-mode="split"]')
        steady(page)
        page.click('.lec-docmap:visible [data-dm-level="all"]')
        steady(page)
        BOX = box_doc.read_text(encoding='utf-8')
        pick(page, '하반기')
        page.keyboard.press('Alt+Shift+ArrowLeft')
        became(page, '밖으로 — 글머리 글자가 수준을 따른다', box_doc, BOX.replace('- 하반기 둔화', '○ 하반기 둔화'))
        page.keyboard.press('Control+z')
        became(page, '되돌리기', box_doc, BOX)
        pick(page, '나눠 삼')
        page.keyboard.press('Shift+Enter')
        until(page, lambda: page.evaluate(MM)['edit'] is not None)
        page.keyboard.type('석 달에')
        page.keyboard.press('Enter')
        became(page, '새 항목도 ○ 로', box_doc, BOX.rstrip('\n') + '\n\n○ 석 달에\n')
        expect(page, '글에도 바로 보인다', "() => window.__S.pane.view.textContent.includes('석 달에')")
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False)
finally:
    stop(server, base)
report()
