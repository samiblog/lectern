"""0.144.1 사람 시나리오 — 긴 보고서를 마인드맵으로 놓고 크게 했다 작게 했다 하며 읽는 팀장 (단계별 확대 D265).

1. 휠로 다가간다 — 휠 한 칸에 한 단계(10% 쯤, Ctrl 을 눌러도 같다), 마우스가 가리킨 가지는 그 자리에. 다섯 칸 올렸다 다섯 칸 내리면 제자리. 막대의 % 가 따라온다.
2. 급히 돌린다 — 쉬지 않고 돌린 여섯 칸은 여섯 단계. 끝(300%·15%)에서 멈추고 마인드맵이 사라지지 않는다.
3. 단추와 키 — + − 단추와 + − 키도 같은 단계, % 를 누르면 100%, 0 과 '맞추기' 는 전체.
4. 민다 — Shift+휠은 옆으로, 빈 곳을 끌면 어디로든. 크기는 그대로. 커지는 중에 밀어도.
5. 크게 해 놓고 고친다 — 글 칸 위에서도 휠, 쓰던 글은 그대로, 칸은 가지를 따라간다. 저장한 뒤에도 그 크기. 넘치는 글 칸은 휠로 그 글을 넘긴다.
   가지를 끄는 중에 굴리면 마우스를 옮기지 않고 놓아도 보이는 자리로 간다.
6. 막대·카드·사이드바 위에서 — 막대 위의 휠은 마인드맵을, 카드 위의 휠은 카드의 글을, 사이드바 위의 휠은 목록을. 앱 화면은 커지지 않는다.
7. 노트북의 터치패드 — 손가락 벌리기는 단계 없이 따라오고, 두 손가락으로 밀면 민 만큼(위아래 확대·옆으로 밀기).
8. 나란히(좁은 칸) — 막대가 넘치지 않고, 마인드맵 위의 휠은 마인드맵만, 글 위의 휠은 글을 스크롤.
9. 리서치 지도와 폴더 개요의 마인드맵은 Ctrl+휠 한 칸에 한 단계, 휠만이면 글이 스크롤된다."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen1441-'))
proj = base / '확대'
config = base / 'config'
(proj / '근거').mkdir(parents=True)
config.mkdir()
long = '# 긴 보고서\n\n' + '\n'.join(f'## 절 {i}\n\n' + '\n'.join(f'- 항목 {i}-{j}' for j in range(1, 6)) + '\n' for i in range(1, 13))
doc = proj / '보고서.md'
doc.write_bytes((long + '\n표 1. 가격\n\n| 달 | 값 |\n|---|---:|\n| 1월 | 9,754 |\n').encode('utf-8'))
(proj / '지도.md').write_bytes(('---\nlectern: research\n---\n\n# 구리는 오를까\n\n## 하위 질문\n\n' + '\n'.join(f'- 질문 {i}\n  - 근거 {i}' for i in range(1, 7)) + '\n\n## 기록\n\n' + '\n\n'.join(f'글 {i}' for i in range(60)) + '\n').encode('utf-8'))
for i in range(12):
    (proj / '근거' / f'문서{i}.md').write_bytes(f'# 근거 {i}\n'.encode('utf-8'))
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'docmap': 'map', 'toc_visible': False, 'research_mindmap': True}), encoding='utf-8')

NOW = """() => { const p = window.__S?.pane; const m = p?.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling') || !m.mm?.state?.data || m.querySelector('.dm-gone')) return null;
  const of = (e) => { const c = e.cloneNode(true); c.querySelectorAll('.dm-count').forEach((x) => x.remove()); return c.textContent.trim(); };
  return { nodes: [...m.querySelectorAll('.dm-n[data-i]')].sort((a, b) => a.dataset.i - b.dataset.i).map(of), sel: of(m.querySelector('.dm-n.sel') ?? document.createElement('i')), edit: m.querySelector('.dm-edit textarea')?.value ?? null,
    folded: [...m.querySelectorAll('g.markmap-fold .dm-n')].map(of), t: m.querySelector('svg.dm-svg > g').getAttribute('transform') }; }"""
AT = "(text) => { const e = [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].find((x) => x.textContent.startsWith(text)); const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.width, r.height]; }"
SCALE = "() => document.querySelector('.lec-docmap .dm-scale').textContent"
K = "(sel) => { const t = document.querySelector(sel + ' > g').getAttribute('transform'); const m = /translate\\(([-\\d.]+),([-\\d.]+)\\) scale\\(([-\\d.]+)\\)/.exec(t); return m && m.slice(1).map(Number); }"
MAP = '.lec-docmap svg.dm-svg'
extra = []


def steady(page):
    last = None
    for _ in range(60):
        page.wait_for_timeout(80)
        now = page.evaluate(NOW)
        if now and now == last:
            return now
        last = now
    return last


def boot(page):
    page.set_default_timeout(8000)
    page.on('pageerror', lambda e: extra.append(str(e)[:300]))
    page.on('console', lambda m: extra.append(m.text[:200]) if m.type == 'error' and 'attribute' in m.text else None)
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
    page.evaluate("() => { window.__app = 0; window.addEventListener('wheel', (e) => { if (e.ctrlKey && !e.defaultPrevented) window.__app += 1; }); }")   # 막지 않은 Ctrl+휠은 앱 화면을 키운다


def go(page, path, kind='doc'):
    page.evaluate(f"() => window.__emit('open', {{ type: {json.dumps(kind)}, path: {json.dumps(path)} }})")
    until(page, f"() => window.__S.view?.path === {json.dumps(path)}", ms=15000)
    page.wait_for_timeout(500)


def notch(page, n, wait=220, key=None):
    """휠을 n 칸 (+ 는 아래로 — 작게)"""
    if key:
        page.keyboard.down(key)
    for _ in range(abs(n)):
        page.mouse.wheel(0, 100 if n > 0 else -100)
        if wait:
            page.wait_for_timeout(wait)
    if key:
        page.keyboard.up(key)
    page.wait_for_timeout(260)


def k(page, sel=MAP):
    return round(page.evaluate(K, sel)[2], 3)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 900})
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        boot(page)
        go(page, '보고서.md')
        page.click('#lec-docmap-mode [data-mode="map"]')
        steady(page)
        page.click('.lec-docmap [data-dm-level="all"]')
        steady(page)
        page.click('.lec-docmap [data-dm-act="real"]')
        steady(page)

        print('[1. 휠로 다가간다]')
        check('% 를 누르면 100%', k(page) == 1 and page.evaluate(SCALE) == '100%', (k(page), page.evaluate(SCALE)))
        x, y, *_ = page.evaluate(AT, '항목 6-3')
        page.mouse.move(x, y)
        seen = [k(page)]
        for _ in range(5):
            notch(page, -1)
            seen.append(k(page))
        check('한 칸에 10% 씩 커진다', seen == [1, 1.1, 1.2, 1.3, 1.4, 1.5], seen)
        now = page.evaluate(AT, '항목 6-3')
        check('마우스가 가리킨 가지는 그 자리에', abs(now[0] - x) < 2.5 and abs(now[1] - y) < 2.5, (x, y, now))
        check('막대의 % 가 따라온다', page.evaluate(SCALE) == '150%', page.evaluate(SCALE))
        notch(page, 5)
        now = page.evaluate(AT, '항목 6-3')
        check('다섯 칸 내리면 제자리', k(page) == 1 and abs(now[0] - x) < 2.5 and abs(now[1] - y) < 2.5, (k(page), now))
        notch(page, -2, key='Control')
        one = k(page)
        notch(page, 2, key='Control')
        check('Ctrl 을 눌러도 같은 단계 — 쓰던 손 그대로', one == 1.2 and k(page) == 1, (one, k(page)))

        print('[2. 급히 돌린다]')
        notch(page, -6, wait=0)
        check('쉬지 않고 여섯 칸 — 여섯 단계', k(page) == 1.7, k(page))
        now = page.evaluate(AT, '항목 6-3')
        check('급히 돌려도 가리킨 자리', abs(now[0] - x) < 4 and abs(now[1] - y) < 4, (x, y, now))
        notch(page, -20, wait=0)
        check('300% 에서 멈춘다', k(page) == 3 and page.evaluate(SCALE) == '300%', k(page))
        notch(page, 40, wait=0)
        r = page.evaluate("() => { const a = document.querySelector('.lec-docmap svg.dm-svg > g').getBoundingClientRect(), b = document.querySelector('.lec-docmap svg.dm-svg').getBoundingClientRect(); return a.right > b.left && a.left < b.right && a.bottom > b.top && a.top < b.bottom; }")
        check('15% 에서 멈추고 마인드맵은 화면 안에', k(page) == 0.15 and r, (k(page), r))

        print('[3. 단추와 키]')
        page.keyboard.press('0')
        steady(page)
        fit = k(page)
        page.click('.lec-docmap [data-dm-act="in"]')
        page.wait_for_timeout(300)
        one = k(page)
        page.keyboard.press('+')
        page.wait_for_timeout(300)
        two = k(page)
        page.keyboard.press('-')
        page.wait_for_timeout(300)
        back = k(page)
        page.click('.lec-docmap [data-dm-act="out"]')
        page.wait_for_timeout(300)
        check('맞춘 크기에서 + 는 다음 단계로', fit < one < two and one / fit < 1.35 and two / one < 1.35, (fit, one, two))
        check('− 는 앞 단계로', back == one and k(page) < one, (one, back, k(page)))
        page.click('.lec-docmap [data-dm-act="real"]')
        page.wait_for_timeout(300)
        page.click('.lec-docmap [data-dm-act="fit"]')
        steady(page)
        check("'맞추기' 는 전체", k(page) == fit and page.evaluate(SCALE) == f'{round(fit * 100)}%', (k(page), fit))

        print('[4. 민다]')
        page.click('.lec-docmap [data-dm-act="real"]')
        steady(page)
        page.mouse.move(700, 500)
        a = page.evaluate(K, MAP)
        page.keyboard.down('Shift')
        page.mouse.wheel(0, 100)
        page.keyboard.up('Shift')
        page.wait_for_timeout(200)
        d = page.evaluate(K, MAP)
        check('Shift+휠은 옆으로 — 크기는 그대로', d[2] == a[2] and d[1] == a[1] and d[0] != a[0], (a, d))
        empty = page.evaluate("() => { const r = document.querySelector('.lec-docmap svg.dm-svg').getBoundingClientRect(); for (let x = r.left + 20; x < r.right - 160; x += 12) for (let y = r.top + 20; y < r.bottom - 220; y += 12) { if ([0, 60].every((d) => document.elementFromPoint(x + d, y + d)?.matches('svg.dm-svg'))) return [x, y]; } return null; }")
        page.mouse.move(*empty)
        page.mouse.down()
        page.mouse.move(empty[0] + 40, empty[1] + 90, steps=5)
        page.mouse.up()
        page.wait_for_timeout(200)
        e = page.evaluate(K, MAP)
        check('빈 곳을 끌면 위아래로도', e[2] == a[2] and abs(e[0] - d[0] - 40) < 1.5 and abs(e[1] - d[1] - 90) < 1.5, (d, e))
        page.mouse.wheel(0, -100)
        page.keyboard.down('Shift')
        page.mouse.wheel(0, 100)   # 커지는 중에 바로 민다
        page.keyboard.up('Shift')
        page.wait_for_timeout(350)
        check('커지는 중에 밀어도 그 단계까지 간다', k(page) == 1.1 and page.evaluate(SCALE) == '110%', (k(page), page.evaluate(SCALE)))

        print('[5. 크게 해 놓고 고친다]')
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].find((e) => e.textContent.startsWith('항목 6-3')).click()")
        steady(page)
        page.keyboard.press('Enter')
        until(page, lambda: (page.evaluate(NOW) or {}).get('edit') is not None)
        page.keyboard.insert_text(' — 확대')
        e = page.evaluate("() => { const r = document.querySelector('.dm-edit textarea').getBoundingClientRect(); return [r.left + 20, r.top + r.height / 2]; }")
        page.mouse.move(*e)
        before = k(page)
        notch(page, -2)
        off = page.evaluate("() => { const a = document.querySelector('.dm-edit').getBoundingClientRect(); const n = [...document.querySelectorAll('.lec-docmap .dm-n')].find((e) => e.textContent.startsWith('항목 6-3')).getBoundingClientRect(); return [Math.round(a.left - n.left), Math.round(a.top - n.top)]; }")
        check('글 칸 위에서도 커진다 — 칸은 가지에, 글은 그대로', k(page) == round(before + 0.2, 3) and page.evaluate(NOW)['edit'] == '항목 6-3 — 확대' and abs(off[0]) < 25 and abs(off[1]) < 16, (before, k(page), off))
        page.keyboard.press('Enter')
        ok = until(page, lambda: '- 항목 6-3 — 확대\n' in doc.read_text(encoding='utf-8'))
        steady(page)
        check('저장한 뒤에도 그 크기', ok and k(page) == round(before + 0.2, 3), (ok, k(page)))
        page.keyboard.press('Enter')
        until(page, lambda: (page.evaluate(NOW) or {}).get('edit') is not None)
        page.keyboard.insert_text(' 아주 긴 글을 이어서 쓴다.' * 60)
        page.wait_for_timeout(200)
        e = page.evaluate("() => { const t = document.querySelector('.dm-edit textarea'); t.scrollTop = 0; const r = t.getBoundingClientRect(); return [r.left + 30, r.top + 30, t.scrollHeight > t.clientHeight + 1]; }")
        was = k(page)
        if e[2]:
            page.mouse.move(e[0], e[1])
            page.mouse.wheel(0, 100)
            page.wait_for_timeout(400)
        check('넘치는 글 칸 위의 휠은 그 글을 넘긴다', e[2] and k(page) == was and page.evaluate("() => document.querySelector('.dm-edit textarea').scrollTop") > 0, (e, was, k(page)))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        page.click('.lec-docmap [data-dm-act="real"]')
        steady(page)
        a, c = page.evaluate(AT, '항목 6-1'), page.evaluate(AT, '항목 6-5')
        page.mouse.move(a[0], a[1])
        page.mouse.down()
        page.mouse.move(a[0], a[1] + 12, steps=4)
        page.mouse.move(c[0] - 10, c[1] + c[3] * 0.3, steps=8)
        page.wait_for_timeout(150)
        page.mouse.wheel(0, -100)
        page.wait_for_timeout(400)
        page.mouse.wheel(0, -100)
        page.wait_for_timeout(500)
        seen = page.evaluate("""([x, y]) => { const m = document.querySelector('.dm-drop'), r = m.getBoundingClientRect();
          const n = [...document.querySelectorAll('.lec-docmap .dm-n:not(.dm-gone)')].find((e) => e.textContent.startsWith('항목 6-5')).getBoundingClientRect();
          return { shown: !m.hidden, gap: Math.round(Math.min(Math.abs(r.top - n.bottom), Math.abs(r.bottom - n.bottom), Math.abs(r.top - n.top))), k: document.querySelector('.lec-docmap .dm-scale').textContent }; }""", [c[0], c[1]])
        page.mouse.up()
        moved = until(page, lambda: doc.read_text(encoding='utf-8').index('- 항목 6-1') > doc.read_text(encoding='utf-8').index('- 항목 6-5'), ms=6000)
        steady(page)
        check('가지를 끄는 중에 굴려도 커지고, 표시는 그 가지를 따라간다', seen['shown'] and seen['k'] == '120%' and seen['gap'] < 14, seen)
        check('마우스를 옮기지 않고 놓아도 그 자리로', moved, doc.read_text(encoding='utf-8')[doc.read_text(encoding='utf-8').index('## 절 6'):][:160])

        print('[6. 막대·카드·사이드바 위에서]')
        r = page.locator('.lec-docmap .dm-tools').bounding_box()
        page.mouse.move(r['x'] + r['width'] / 2, r['y'] + r['height'] / 2)
        was = k(page)
        notch(page, 1)
        check('막대 위의 휠도 마인드맵을', k(page) < was, (was, k(page)))
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].find((e) => e.textContent.includes('가격')).click()")
        page.wait_for_selector('.dm-card:not([hidden])')
        steady(page)
        r = page.locator('.dm-card').bounding_box()
        page.mouse.move(r['x'] + 40, r['y'] + r['height'] - 10)
        was = k(page)
        notch(page, 1)
        check('카드 위의 휠은 카드의 것 — 마인드맵은 그대로', k(page) == was, (was, k(page)))
        notch(page, 1, key='Control')
        check('카드 위의 Ctrl+휠은 마인드맵만', k(page) < was, (was, k(page)))
        page.keyboard.press('Escape')
        r = page.locator('#lec-tree').bounding_box()
        page.mouse.move(r['x'] + 40, r['y'] + 20)
        was = k(page)
        notch(page, -2)
        check('마우스가 사이드바에 있을 때 굴려도 앱 화면과 마인드맵은 그대로', k(page) == was and page.evaluate('() => window.__app') == 0, (was, k(page), page.evaluate('() => window.__app')))

        print('[7. 터치패드]')
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.click('.lec-docmap [data-dm-act="real"]')
        steady(page)
        PINCH = """([n, dy, ticks]) => { const s = document.querySelector('.lec-docmap svg.dm-svg'), r = s.getBoundingClientRect();
          for (let i = 0; i < n; i += 1) { const e = new WheelEvent('wheel', { deltaY: dy, ctrlKey: true, clientX: r.left + 500, clientY: r.top + 300, bubbles: true, cancelable: true }); Object.defineProperty(e, 'wheelDeltaY', { value: ticks }); s.dispatchEvent(e); } }"""
        page.evaluate(PINCH, [10, -2, 120])
        page.wait_for_timeout(200)
        check('손가락 벌리기는 손가락만큼 (열 번에 1.22배)', abs(k(page) - 1.221) < 0.01 and page.evaluate(SCALE) == '122%', (k(page), page.evaluate(SCALE)))
        page.click('.lec-docmap [data-dm-act="real"]')
        steady(page)
        page.evaluate(PINCH, [4, -25, 30])
        page.wait_for_timeout(300)
        check('잘게 도는 휠은 네 번이 한 칸', k(page) == 1.1, k(page))
        SWIPE = PINCH.replace('ctrlKey: true', 'ctrlKey: false')
        page.click('.lec-docmap [data-dm-act="real"]')
        steady(page)
        page.evaluate(SWIPE, [6, -50, 60])
        page.wait_for_timeout(300)
        check('두 손가락으로 위로 밀면 민 만큼 — 여섯 번에 세 단계', k(page) == 1.3, k(page))
        a = page.evaluate(K, MAP)
        page.mouse.move(700, 500)
        page.mouse.wheel(80, 10)
        page.wait_for_timeout(200)
        c = page.evaluate(K, MAP)
        check('옆으로 밀면 옆으로', c[2] == a[2] and abs(c[0] - (a[0] - 80)) < 1, (a, c))

        print('[8. 나란히]')
        page.click('#lec-docmap-mode [data-mode="split"]')
        steady(page)
        page.set_viewport_size({'width': 1080, 'height': 760})
        page.wait_for_timeout(600)
        over = page.evaluate("() => { const t = document.querySelector('.lec-docmap .dm-tools'), f = t.querySelector('[data-dm-act=\"fit\"]').getBoundingClientRect(), r = t.getBoundingClientRect(); return [Math.round(r.width), t.scrollWidth - t.clientWidth, f.right <= r.right + 0.5]; }")
        check('좁은 칸에서도 막대가 넘치지 않는다', over[1] <= 0 and over[2], over)
        r = page.locator('.lec-docmap svg.dm-svg').bounding_box()
        page.mouse.move(r['x'] + r['width'] / 2, r['y'] + r['height'] / 2)
        was = k(page)
        size = page.evaluate("() => getComputedStyle(document.querySelector('#lec-view')).fontSize")
        notch(page, -1)
        check('나란히에서도 한 단계 — 글의 크기는 그대로', 1 < k(page) / was < 1.35 and page.evaluate("() => getComputedStyle(document.querySelector('#lec-view')).fontSize") == size, (was, k(page)))
        was = k(page)
        v = page.evaluate("() => { const s = window.__S.pane.scroller; s.scrollTop = 0; const r = s.getBoundingClientRect(); return [r.left + 60, r.top + r.height / 2]; }")
        page.mouse.move(*v)
        page.mouse.wheel(0, 300)
        page.wait_for_timeout(500)
        check('글 위의 휠은 글을 스크롤', page.evaluate("() => window.__S.pane.scroller.scrollTop") > 100 and k(page) == was, (page.evaluate("() => window.__S.pane.scroller.scrollTop"), was, k(page)))
        page.set_viewport_size({'width': 1400, 'height': 900})
        page.click('#lec-docmap-mode [data-mode="text"]')

        print('[9. 리서치 지도와 폴더 개요]')
        go(page, '지도.md')
        svg = '.rs-mm svg.rs-mm-svg'
        page.wait_for_selector(f'{svg} g.markmap-node', state='attached')
        page.wait_for_timeout(700)
        r = page.locator(svg).bounding_box()
        page.mouse.move(r['x'] + r['width'] / 2, r['y'] + r['height'] / 2)
        a = k(page, svg)
        notch(page, -1, key='Control')
        c = k(page, svg)
        notch(page, -1, key='Control')
        d = k(page, svg)
        check('리서치 지도 — 한 칸에 한 단계', 1 < c / a < 1.35 and 1 < d / c < 1.35, (a, c, d))
        notch(page, 2, key='Control')
        check('내리면 돌아온다', abs(k(page, svg) - a) / a < 0.12, (a, k(page, svg)))
        notch(page, -3, wait=0, key='Control')
        page.wait_for_timeout(300)
        big = k(page, svg)
        page.click('.rs-mm [data-mm="fit"]')
        page.wait_for_timeout(700)
        check("급히 돌려도 단계대로, '맞추기' 로 처음 크기", big > d and abs(k(page, svg) - a) < 0.01, (big, a, k(page, svg)))
        page.mouse.move(r['x'] + r['width'] / 2, r['y'] + r['height'] / 2)
        page.mouse.wheel(0, 300)
        page.wait_for_timeout(400)
        check('휠만 굴리면 글이 스크롤된다', page.evaluate('() => window.__S.pane.scroller.scrollTop') > 0 and abs(k(page, svg) - a) < 0.01)
        go(page, '', 'overview')
        svg = '.ov-mm svg.ov-mm-svg'
        page.wait_for_selector(f'{svg} g.markmap-node', state='attached')
        page.wait_for_timeout(600)
        page.locator(svg).scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        r = page.locator(svg).bounding_box()
        page.mouse.move(r['x'] + r['width'] / 2, r['y'] + min(100, r['height'] / 2))
        a = k(page, svg)
        notch(page, -1, key='Control')
        c = k(page, svg)
        notch(page, 1, key='Control')
        check('폴더 개요 — 한 칸에 한 단계', 1 < c / a < 1.35 and k(page, svg) < c, (a, c, k(page, svg)))
        check('여기서도 앱 화면은 커지지 않는다', page.evaluate('() => window.__app') == 0, page.evaluate('() => window.__app'))
        check('화면 오류가 없다', not extra, extra[:6])
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False)
finally:
    stop(server, base)
report()
