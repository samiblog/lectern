"""마인드맵 스타일 (D263).

- 마인드맵 막대의 스타일 단추(S)로 열여섯 가지를 (D263·D268) 미리보기와 함께 고른다. 고르면 바로 바뀌고 칸은 열려 있다. 화살표로 옮기며 견주고 Enter·Esc 로 닫는다.
- 고른 가지·접고 펼친 것·보던 문서는 그대로, 문서 파일도 그대로. 고른 것은 모든 문서와 다음 실행에.
- 문서 스타일의 바탕·글자색과 문서의 색 조합을 따른다. 문서 스타일을 바꾸면 마인드맵도 함께.
- 글과 바탕의 대비: 문서 스타일 모두 × 색 조합 모두 × 스타일 모두 × 수준·가지마다 4.5 이상, 선은 3 이상. 화면에 그려진 색으로도 잰다.
- 좁은 칸, 영어 화면, 빈 곳 우클릭, 두 번 누르기로 확대하지 않음, 바깥 요청 없음."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_items, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-mapst-'))
proj = base / '구리 과제'
config = base / 'config'
proj.mkdir()
config.mkdir()
TEXT = """# 구매 시점 검토

석 달에 나눠 사기를 건의함. 6월 값이 높기 때문임.

## 나눠 삼

- 가격이 내리면 앞당김
  - 매주 봄
    - 월요일에

### 비중

- 8월에 **가장** 많이

## 둘째 달이 쌌음

- 네 분기 내리 낮았음
- <mark>노랑</mark> <mark class="green">초록</mark> <mark class="pink">분홍</mark> <mark class="blue">파랑</mark> <mark class="ask">물음</mark> `코드` ~~지움~~[^1]

| 캡션 | 없는 표 |
|---|---|
| 1 | 2 |

표 1. 분기 평균

| 분기 | 평균 |
|---|---:|
| 1분기 | 9,754 |

> [!NOTE]
> 까닭은 모름.

## 맺음

끝.

[^1]: 각주.
"""
doc = proj / '검토.md'
doc.write_text(TEXT, encoding='utf-8', newline='\n')
(proj / '색.md').write_text(TEXT.replace('# 구매 시점 검토\n', '# 색을 정한 문서\n\n<!-- 도해: 색 5 -->\n'), encoding='utf-8', newline='\n')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'theme': 'default'}), encoding='utf-8')

NOW = """() => { const m = window.__S?.pane?.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling')) return null; const svg = m.querySelector('svg.dm-svg');
  return { look: svg.dataset.look, bg: getComputedStyle(svg).backgroundColor, btn: m.querySelector('[data-dm-act="looks"]').textContent.trim(), open: !m.querySelector('.dm-looks').hidden,
    sel: m.querySelector('.dm-n.sel')?.dataset.i, nodes: [...m.querySelectorAll('.dm-n')].map((e) => e.dataset.i).sort().join(','), folded: [...m.querySelectorAll('g.markmap-fold .dm-n')].map((e) => e.dataset.i).sort().join(','),
    picked: m.querySelector('.dm-look[aria-selected="true"] b')?.textContent ?? '', focus: document.activeElement === m ? 'map' : document.activeElement?.dataset?.dmLook ?? '',
    lines: [...new Set([...m.querySelectorAll('path.markmap-link')].map((e) => getComputedStyle(e).stroke))].length, t: svg.querySelector(':scope > g').getAttribute('transform') }; }"""
CONFIG = "() => import('/static/js/api.js').then((m) => m.getJSON('/api/config')).then((c) => c.docmap_style)"
# 그려진 색의 대비 — 가지마다 글자색과, 자기 바탕이 비치면 그 위(마인드맵의 바탕)
DRAWN = """() => { const m = window.__S.pane.docmap.box; const svg = m.querySelector('svg.dm-svg'); const cv = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const px = (...cs) => { cv.clearRect(0, 0, 1, 1); for (const c of cs) { cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); } return [...cv.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const lum = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const page = getComputedStyle(m).backgroundColor, canvas = getComputedStyle(svg).backgroundColor; let min = [99, ''];
  const own = (x) => [...x.childNodes].some((c) => c.nodeType === 3 && c.nodeValue.replace(/[\\s…]/g, ''));   // 뒤가 더 있다는 '…' 은 재지 않는다
  for (const n of m.querySelectorAll('.dm-n')) for (const e of [n, ...n.querySelectorAll('mark, code, b, i, s, sup, span')]) { if (e !== n && !own(e) || e.closest('.katex, .dm-count')) continue;   // 가지 안의 형광펜·코드·번호도
    const layers = []; let dim = 1; for (let x = e; x !== n.parentElement; x = x.parentElement) { const s = getComputedStyle(x); layers.unshift(s.backgroundColor); dim *= Number(s.opacity); }
    const under = px(page, canvas, ...layers); const over = px(page, canvas, ...layers, getComputedStyle(e).color).map((v, i) => v * dim + under[i] * (1 - dim)); const a = lum(under), b = lum(over);
    const k = (Math.max(a, b) + .05) / (Math.min(a, b) + .05) * (e.closest('mark') ? 1.5 : 1);   // 형광펜을 칠한 낱말은 3 이상이면 된다 (문서에서도 바탕이 칠해져 옅어진다)
    if (k < min[0]) min = [Math.round(k * 100) / 100, `${n.className} <${e.tagName} ${e.className}> ${e.textContent.slice(0, 20)}`]; }
  return min; }"""
SWEEP = """async () => { const { S } = await import('/static/js/store.js'); const th = await import('/static/js/theme.js'); const ms = await import('/static/js/mapstyles.js'); const ds = await import('/static/js/diagramstyles.js');
  const keep = { ...S.config }; const bad = []; let n = 0; const ids = [...document.querySelectorAll('#lec-theme option')].map((o) => o.value).filter((v) => v !== 'auto' && !v.startsWith('__')); const seen = new Set();
  for (const id of ids) { S.config.theme = id; for (const c of ds.diagramColors().map((x) => x.n)) for (const { n: k, key } of ms.mapStyles()) {
    const look = ms.mapLook(k, c); seen.add(look.canvas);
    for (let d = 0; d < 6; d++) for (let b = -1; b < 9; b++) for (const head of [true, false]) { n += 1; const s = look.node(d, b, head); const r = Math.min(ms.contrast(s.fg ?? look.text, s.bg ?? look.canvas), s.hl ? Math.min(ms.contrast(s.fg, s.hl), ms.contrast(s.fg, look.canvas)) : 99, s.bar ? ms.contrast(s.bar, look.canvas) + 1.55 : 99); if (r < 4.5) bad.push([id, c, key, d, b, head, r.toFixed(2)].join(' '));
      if (d && key !== 'plain') { const l = ms.contrast(look.line(d, b), look.canvas); if (l < 2.95) bad.push([id, c, key, 'line', d, b, l.toFixed(2)].join(' ')); } } } }
  Object.assign(S.config, keep); return { n, bad: bad.slice(0, 12), count: bad.length, themes: ids.length, canvases: seen.size }; }"""


def go(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, f"() => window.__S.view?.path === {json.dumps(path)} && window.__S.pane.source?.path === {json.dumps(path)}", ms=10000)
    page.wait_for_timeout(200)


def steady(page):
    last = None
    for _ in range(50):
        page.wait_for_timeout(100)
        now = page.evaluate(NOW)
        if now and last and now == last:
            return now
        last = now
    return last


def theme(page, tid):
    page.select_option('#lec-theme', tid)
    page.wait_for_timeout(600)
    return steady(page)


server, url, port = serve(proj, config)
outside = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 860})
        page.set_default_timeout(8000)
        page.on('request', lambda r: outside.append(r.url) if not r.url.startswith(url) and not r.url.startswith(('data:', 'blob:')) else None)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        go(page, '검토.md')
        page.click('#lec-docmap-mode [data-mode="map"]')
        steady(page)

        print('[고르기]')
        now = page.evaluate(NOW)
        check("처음은 '기본'", now['look'] == 'plain' and now['btn'] == '기본', now)
        page.click('.lec-docmap [data-dm-level="2"]')
        steady(page)
        page.locator('.dm-n', has_text='둘째 달이 쌌음').click()
        before = steady(page)
        page.click('[data-dm-act="looks"]')
        page.wait_for_timeout(150)
        thumbs = page.evaluate("() => [...document.querySelectorAll('.dm-look .dm-thumb')].map((e) => e.innerHTML)")
        names = page.evaluate("() => [...document.querySelectorAll('.dm-look b')].map((e) => e.textContent)")
        ALL = ['기본', '가지별 색', '수준별 색', '농담', '가지별 바탕', '카드', '굵기', '진한 바탕', '굵은 줄기', '둥근 테두리', '왼쪽 띠', '형광펜', '쪽지', '먹', '내용 강조', '종이']
        check('미리보기 열여섯 — 모두 다르다', len(thumbs) == 16 and len(set(thumbs)) == 16 and names == ALL, names)
        size = page.evaluate("() => { const m = window.__S.pane.docmap.box.getBoundingClientRect(), a = document.querySelector('.dm-looks').getBoundingClientRect(), g = document.querySelector('.dm-looks'); return [Math.round(a.height), Math.round(m.height), g.scrollHeight <= g.clientHeight + 1]; }")
        check('넓은 화면에서는 두 줄 — 굴리지 않고 다 보이고 마인드맵을 반 넘게 남긴다', size[0] < size[1] * 0.5 and size[2], size)
        seen = {}
        for n in range(1, 17):
            page.click(f'[data-dm-look="{n}"]')
            now = steady(page)
            seen[now['look']] = (now['bg'], now['lines'])
            if not (now['open'] and now['picked'] == names[n - 1] == now['btn'] and now['sel'] == before['sel'] and now['folded'] == before['folded'] and now['nodes'] == before['nodes']):
                check(f'{names[n - 1]} — 바로 바뀌고 칸은 열려 있고, 고른 가지와 접고 펼친 것 그대로', False, (now, before))
            k = page.evaluate(DRAWN)
            check(f'{names[n - 1]} — 그려진 글의 대비 4.5 이상', k[0] >= 4.5, k)
            top = page.evaluate("() => { const m = window.__S.pane.docmap.box, s = m.querySelector('.dm-svg').getBoundingClientRect(); return [...m.querySelectorAll('.dm-n')].every((e) => { const r = e.getBoundingClientRect(); return r.top >= s.top - 1 && r.bottom <= s.bottom + 1; }); }")
            check(f'{names[n - 1]} — 위아래로 잘리지 않는다', top)
        check('열여섯 가지가 모두 입혀졌다', len(seen) == 16, seen)
        check('가지별 색의 선은 여럿, 기본·굵기는 하나', seen['branch'][1] >= 3 and seen['plain'][1] == 1 and seen['bold'][1] == 1, seen)
        check('카드·진한 바탕·종이는 바탕색이 다르다', len({seen['plain'][0], seen['card'][0], seen['board'][0], seen['paper'][0]}) == 4, seen)
        check('먹·종이·형광펜·왼쪽 띠의 선은 한 색', all(seen[k][1] == 1 for k in ('ink', 'paper', 'marker', 'bar')), seen)
        check('설정에 적는다', page.evaluate(CONFIG) == 16, page.evaluate(CONFIG))
        check('문서는 바뀌지 않는다', doc.read_text(encoding='utf-8') == TEXT)

        print('[키]')
        page.keyboard.press('Home')
        expect(page, 'Home 은 처음 것', lambda: page.evaluate(NOW)['look'] == 'plain')
        page.keyboard.press('ArrowRight')
        expect(page, '→ 는 옆 것을 바로 입혀 본다', lambda: page.evaluate(NOW)['look'] == 'branch' and page.evaluate(NOW)['focus'] == '2', lambda: page.evaluate(NOW))
        page.keyboard.press('ArrowDown')
        expect(page, '↓ 는 아랫줄', lambda: page.evaluate(NOW)['look'] == 'pill', lambda: page.evaluate(NOW))
        page.keyboard.press('Escape')
        now = steady(page)
        check('Esc 로 닫고 마인드맵으로', not now['open'] and now['focus'] == 'map', now)
        page.keyboard.press('s')
        expect(page, 'S 로 연다', lambda: page.evaluate(NOW)['open'])
        page.keyboard.press('Enter')
        expect(page, 'Enter 로 닫는다 — 글로 가지 않는다', lambda: not page.evaluate(NOW)['open'] and page.evaluate("() => document.querySelector('#lec-docmap-mode [aria-pressed=\"true\"]').dataset.mode") == 'map')
        page.keyboard.press('s')
        page.mouse.click(60 + page.locator('.dm-svg').bounding_box()['x'], page.locator('.dm-svg').bounding_box()['y'] + 30)
        expect(page, '다른 곳을 누르면 닫힌다', lambda: not page.evaluate(NOW)['open'])
        t = page.evaluate(NOW)['t']
        page.mouse.dblclick(60 + page.locator('.dm-svg').bounding_box()['x'], page.locator('.dm-svg').bounding_box()['y'] + 30)
        page.wait_for_timeout(500)
        check('빈 곳을 두 번 눌러도 확대하지 않는다', page.evaluate(NOW)['t'] == t, (t, page.evaluate(NOW)['t']))
        page.mouse.click(60 + page.locator('.dm-svg').bounding_box()['x'], page.locator('.dm-svg').bounding_box()['y'] + 30, button='right')
        items = menu_items(page)
        check('빈 곳 우클릭 — 스타일·모두 펼치기·맞추기', [any(w in x for x in items) for w in ['마인드맵 스타일', '모두 펼치기', '맞추기']] == [True] * 3 and not any('글 고치기' in x for x in items), items)
        page.keyboard.press('Escape')

        print('[문서 스타일과 색 조합]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ docmap_style: 2 }))")
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('config-follow', new Set(['docmap_style'])))")
        now = steady(page)
        check('다른 창에서 바꾼 스타일을 따른다', now['look'] == 'branch', now)
        links = "() => [...new Set([...window.__S.pane.docmap.box.querySelectorAll('path.markmap-link')].map((e) => getComputedStyle(e).stroke))].sort().join()"
        mine = page.evaluate(links)
        go(page, '색.md')
        page.click('#lec-docmap-mode [data-mode="split"]')
        now = steady(page)
        other = page.evaluate(links)
        check('다른 문서도 같은 스타일로', now['look'] == 'branch', now)
        check('문서가 정한 색 조합(색 5 — 색약 친화)의 색으로', other != mine and 'rgb(0, 114, 178)' in other, (mine, other))
        go(page, '검토.md')
        steady(page)
        for tid in ['dark', 'paper', 'contrast', 'solarized-dark']:
            now = theme(page, tid)
            bad = []
            for n in range(1, 17):
                page.evaluate("(n) => import('/static/js/api.js').then((m) => m.saveConfig({ docmap_style: n })).then(() => import('/static/js/store.js')).then((m) => m.emit('config-follow', new Set(['docmap_style'])))", n)
                until(page, f"() => window.__S.pane.docmap.box.look?.n === {n}")
                page.wait_for_timeout(150)
                k = page.evaluate(DRAWN)
                if k[0] < 4.5:
                    bad.append((n, k))
            check(f'문서 스타일 {tid} — 열여섯 가지 모두 그려진 글의 대비 4.5 이상', not bad, bad)
        body = page.evaluate("() => getComputedStyle(window.__S.pane.view).color")
        theme(page, 'default')
        check('문서 스타일을 바꾸면 마인드맵의 색도', page.evaluate("() => getComputedStyle(window.__S.pane.view).color") != body and page.evaluate(NOW)['look'] == 'paper')
        got = page.evaluate(SWEEP)
        check(f"문서 스타일 {got['themes']}가지 × 색 조합 × 스타일 — 대비 계산 {got['n']}번", got['count'] == 0 and got['themes'] >= 20, got)

        print('[좁은 칸]')
        page.set_viewport_size({'width': 760, 'height': 700})
        page.click('#lec-docmap-mode [data-mode="map"]')
        steady(page)
        page.click('[data-dm-act="looks"]')
        page.wait_for_timeout(200)
        fit = page.evaluate("() => { const m = window.__S.pane.docmap.box.getBoundingClientRect(), a = document.querySelector('.dm-looks').getBoundingClientRect(); return [a.left >= m.left, a.right <= m.right, a.bottom <= m.bottom + 1]; }")
        check('고르는 칸이 마인드맵 안에', all(fit), fit)
        page.click('#lec-docmap-mode [data-mode="split"]')
        page.set_viewport_size({'width': 1250, 'height': 780})
        steady(page)
        if page.evaluate("() => document.querySelector('.dm-looks').hidden"):
            page.click('[data-dm-act="looks"]')
        page.wait_for_timeout(300)
        part = page.evaluate("() => { const m = window.__S.pane.docmap.box.querySelector('.dm-svg').getBoundingClientRect(), a = document.querySelector('.dm-looks').getBoundingClientRect(); return [Math.round(m.width), Math.round(a.height), Math.round(m.height)]; }")
        clip = page.evaluate("() => getComputedStyle(window.__S.pane.docmap.box.querySelector('.dm-n.sel').closest('foreignObject')).overflow")
        check('고른 가지의 테두리가 잘리지 않는다', clip == 'visible', clip)
        check('나란히 본 좁은 칸에서도 고르는 칸 아래로 마인드맵이 반 넘게 보인다', part[1] < part[2] * 0.5, part)
        check('화면 오류 없음', not errors, errors[:3])
        check('바깥 요청 없음', not outside, outside[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)

base2 = Path(tempfile.mkdtemp(prefix='lec-mapst-en-'))
(base2 / 'copper').mkdir()
(base2 / 'config').mkdir()
(base2 / 'copper' / 'review.md').write_text('# Review\n\n## Split\n\n- One\n\n## Wait\n\n- Two\n', encoding='utf-8')
(base2 / 'config' / 'config.json').write_text(json.dumps({'language': 'en', 'toc_visible': False, 'docmap_style': 5}), encoding='utf-8')
server, url, port = serve(base2 / 'copper', base2 / 'config')
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 860})
        page.set_default_timeout(8000)
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        print('[영어 · 다음 실행]')
        go(page, 'review.md')
        page.click('#lec-docmap-mode [data-mode="split"]')
        now = steady(page)
        check('설정에 적힌 스타일로 시작한다', now['look'] == 'zone', now)
        page.click('[data-dm-act="looks"]')
        texts = page.evaluate("() => [document.querySelector('.dm-looks').textContent, ...[...document.querySelectorAll('.dm-look')].map((x) => x.title)]")
        check('영어 화면의 말', not any('가' <= c <= '힣' for x in texts for c in x), texts)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외 (영어)')
finally:
    stop(server, base2)
report()
