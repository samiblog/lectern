"""0.143.0 사람 시나리오 넷 — 기계와 창이 다른 자리, 글이 거친 때 (마인드맵 보기 D262 · 스타일 D263).

1. 거친 글 — 2만 자 한 문단, 400행 표, 띄어쓰기 없는 긴 주소, 이모지·일본어·아랍어, 글 속의 스크립트 조각, 여덟 수준까지 내려가는 목록, 제목 수준을 건너뛴 글, '#' 가 여럿인 글. 가지가 겹치거나 넘치지 않고 아무것도 돌지 않는다.
2. 노트북·큰 글자·세로 모니터 — 배율 1.25·1.5, 글자 150%, 좁은 창·세로로 긴 창. 도구·카드·스타일 창이 칸 안에, 가지는 읽히는 크기로.
3. 마인드맵만 보다가 문서의 키를 누른다 — 형광펜(M)·물음(?)·지우기·할 일·줄 옮기기. 보이지 않는 글이 바뀌지 않는다.
4. 다른 창(독립창)에 같은 문서 — 한쪽에서 고치면 두 마인드맵이 모두 새 글로, 스타일을 바꾸면 따라온다.
5. 회의실에서 연결이 끊긴다 — 보던 마인드맵은 남고, 돌아오면 그사이 바뀐 글로.
6. 마인드맵을 보다가 html 로 내보낸다 — 글이 모두 나온다. 화면을 어둡게 해도 글자가 읽힌다."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen143d-'))
proj = base / '회의실'
config = base / 'config'
proj.mkdir()
config.mkdir()


def put(rel, text):
    p = proj / rel
    p.write_text(text, encoding='utf-8', newline='\n')
    return p


put('긴 문단.md', '# 긴 문단\n\n## 하나\n\n' + '구리 값은 오르내린다 그리고 ' * 1400 + '.\n\n## 둘\n\n' + '짧은 문장이다. ' * 1500 + '\n')
put('큰 표.md', '# 큰 표\n\n표 1. 날마다의 값\n\n| 날 | 값 | 메모 |\n|---|---:|---|\n' + '\n'.join(f'| {i}일 | {9000 + i} | 메모 {i} |' for i in range(1, 401)) + '\n\n자료: 거래소 (2026)\n\n## 끝\n\n- 항목\n')
put('긴 주소.md', '# 긴 주소\n\n- https://example.com/' + 'a' * 300 + '\n- ' + '가' * 260 + '\n- [이름이 있는 링크](https://example.com/' + 'b' * 300 + ')\n\n## ' + '아주긴제목' * 40 + '\n\n- 하나\n')
put('여러 말.md', '# 여러 말 🌍\n\n## 日本語の見出し\n\n- 銅の価格が上がった。在庫は減った。\n- مرحبا بالعالم\n- 👨‍👩‍👧‍👦 가족 🇰🇷 국기\n\n## English heading\n\nThe price rose, e.g. by 26%. It fell later.\n')
put('조각.md', '# 조각 <img src=x onerror="window.__hit=1">\n\n- <script>window.__hit=2</script>글\n- <img src=x onerror="window.__hit=3">\n- [누르기](javascript:window.__hit=4)\n- "따옴표" & <b onclick="window.__hit=5">굵은</b> \' 글\n- <mark class="green" onmouseover="window.__hit=6">칠한</mark> 글\n\n> [!NOTE] <svg onload="window.__hit=7">\n> 글\n\n`<script>window.__hit=8</script>`\n')
put('깊은 목록.md', '# 깊은 목록\n\n' + '\n'.join('  ' * i + f'- {i + 1}수준' for i in range(8)) + '\n- 다시 1수준\n')
put('건너뛴 제목.md', '#### 넷부터\n\n글\n\n## 둘\n\n###### 여섯\n\n- 항목\n\n# 하나\n\n### 셋\n\n# 또 하나\n\n글이다.\n')
BODY = '# 구매 보고\n\n## 요약\n\n- 나눠서 산다\n- 재고가 얇다\n\n## 근거\n\n둘째 달이 가장 쌌다. 네 분기 내리 그랬다.\n\n표 1. 값\n\n| 분기 | 값 |\n|---|---:|\n| 1 | 9 |\n\n> [!TIP]\n> 매주 본다.\n'
doc = put('보고.md', BODY)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}, ensure_ascii=False), encoding='utf-8')

READY = "() => { const m = window.__S?.pane?.docmap?.box; return !!m?.isConnected && !m.settling && !m.classList.contains('dm-settling') && !!m.mm?.state?.data && m.dataset.path === window.__S.view.path; }"
FIT = """() => { const m = window.__S.pane.docmap.box; const es = [...m.querySelectorAll('.dm-n')]; const rs = es.map((e) => ({ r: e.getBoundingClientRect(), t: e.textContent.slice(0, 20), w: e.scrollWidth - e.clientWidth })).sort((a, b) => a.r.top - b.r.top);
  let over = []; for (let i = 0; i < rs.length; i += 1) for (let j = i + 1; j < rs.length && rs[j].r.top < rs[i].r.bottom - 1; j += 1) if (rs[i].r.left < rs[j].r.right - 1 && rs[j].r.left < rs[i].r.right - 1) over.push([rs[i].t, rs[j].t]);
  const box = m.getBoundingClientRect(); const inside = (s) => { const e = m.querySelector(s); if (!e || e.hidden || !e.getClientRects().length) return null; const r = e.getBoundingClientRect(); return r.left >= box.left - 1 && r.right <= box.right + 1 && r.top >= box.top - 1 && r.bottom <= box.bottom + 1; };
  const size = Math.min(...es.map((e) => parseFloat(getComputedStyle(e).fontSize))) * m.querySelector('svg.dm-svg > g').getCTM().a;
  return { n: es.length, over: over.slice(0, 4), spill: rs.filter((x) => x.w > 1).map((x) => [x.t, x.w]), size: Math.round(size * 10) / 10, tools: inside('.dm-tools'), card: inside('.dm-card'), looks: inside('.dm-looks'), wide: Math.round(Math.max(...rs.map((x) => x.r.width / m.querySelector('svg.dm-svg > g').getCTM().a))) }; }"""
NODES = "() => { const m = window.__S.pane.docmap?.box; return m?.isConnected ? [...m.querySelectorAll('.dm-n')].map((e) => e.textContent.replace(/\\u00a0/g, ' ')) : []; }"

errors = []
server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()

        def fresh(where=url, **kw):
            ctx = b.new_context(**({'viewport': {'width': 1500, 'height': 900}} | kw))
            pg = ctx.new_page()
            pg.on('pageerror', lambda e: errors.append(str(e)[:300]))
            pg.goto(where)
            pg.wait_for_selector('#lec-doctabs, #lec-view', state='attached', timeout=30000)
            pg.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
            return pg

        def go(pg, path, mode='map'):
            pg.evaluate("(p) => window.__emit('open', { type: 'doc', path: p })", path)
            until(pg, f"() => window.__S.view?.path === {json.dumps(path)} && window.__S.pane.source?.path === {json.dumps(path)}", ms=20000)
            until(pg, "() => !document.querySelector('#lec-docmap-mode').hidden")
            pg.click(f'#lec-docmap-mode [data-mode="{mode}"]')
            return until(pg, READY, ms=12000)

        def still(pg):
            was = None
            for _ in range(40):
                pg.wait_for_timeout(80)
                now = pg.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.markmap-node')].map((g) => g.getAttribute('transform')).join() + window.__S.pane.docmap.box.querySelector('svg.dm-svg > g').getAttribute('transform')")
                if now == was:
                    return
                was = now

        page = fresh()
        print('[1. 거친 글]')
        for name in ['긴 문단.md', '큰 표.md', '긴 주소.md', '여러 말.md', '조각.md', '깊은 목록.md', '건너뛴 제목.md']:
            ok = go(page, name)
            page.click('[data-dm-level="all"]') if page.locator('[data-dm-level="all"]').count() else None
            still(page)
            f = page.evaluate(FIT)
            check(f'{name}: 그려지고, 겹치거나 넘치지 않고, 가지의 폭이 정해진 안', ok and f['n'] > 1 and not f['over'] and not f['spill'] and f['wide'] <= 380, f)
        page.wait_for_timeout(300)
        check('글 속의 스크립트 조각은 돌지 않는다', page.evaluate('() => window.__hit') is None and page.evaluate("() => window.__S.pane.docmap.box.querySelectorAll('script, [onerror], [onclick], [onmouseover], [onload], .dm-n img').length") == 0)
        go(page, '긴 문단.md')
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-para')][0].click()")
        page.wait_for_timeout(300)
        f = page.evaluate(FIT)
        check('2만 자 문단의 카드도 칸 안에서 굴려 읽는다', f['card'] is True and page.evaluate("() => { const e = window.__S.pane.docmap.box.querySelector('.dm-card-body'); return e.scrollHeight > e.clientHeight; }"), f)
        go(page, '큰 표.md')
        page.evaluate("() => window.__S.pane.docmap.box.querySelector('.dm-table').click()")
        page.wait_for_timeout(400)
        f = page.evaluate(FIT)
        check('400행 표의 카드도', f['card'] is True, f)
        go(page, '건너뛴 제목.md')
        page.click('[data-dm-level="all"]')
        still(page)
        nodes = [x.rstrip('0123456789') for x in page.evaluate(NODES)]
        check("제목 수준을 건너뛰고 '#' 가 여럿이어도 모두 있다", all(w in nodes for w in ('넷부터', '둘', '여섯', '하나', '셋', '또 하나', '항목')), nodes)
        page.context.close()

        print('[2. 배율·글자 크기·창 모양]')
        for tag, kw, zoom in [('노트북 1.25', {'viewport': {'width': 1229, 'height': 690}, 'device_scale_factor': 1.25}, 100), ('노트북 1.5·글자 150%', {'viewport': {'width': 1024, 'height': 600}, 'device_scale_factor': 1.5}, 150),
                              ('세로 모니터', {'viewport': {'width': 1080, 'height': 1800}}, 100), ('반으로 나눈 창', {'viewport': {'width': 760, 'height': 900}}, 120)]:
            pg = fresh(**kw)
            if zoom != 100:
                pg.evaluate("(z) => import('/static/js/api.js').then((m) => m.saveConfig({ font_scale: z }))", zoom / 100)
                until(pg, lambda: json.loads((config / 'config.json').read_text(encoding='utf-8')).get('font_scale') == zoom / 100)
                pg.reload()
                pg.wait_for_selector('#lec-doctabs, #lec-view', state='attached', timeout=30000)
                pg.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
            for mode in ('split', 'map'):
                go(pg, '보고.md', mode)
                still(pg)
                if mode == 'map':
                    pg.evaluate("() => window.__S.pane.docmap.box.querySelector('.dm-table').click()")
                    pg.wait_for_timeout(250)
                f = pg.evaluate(FIT)
                pg.click('[data-dm-act="looks"]')
                pg.wait_for_timeout(200)
                g = pg.evaluate(FIT)
                pg.keyboard.press('Escape')
                pg.keyboard.press('Escape')
                check(f'{tag} · {mode}: 겹치지 않고 읽히는 크기, 도구·카드·스타일 창이 칸 안에', not f['over'] and not f['spill'] and f['size'] >= 9 and f['tools'] is not False and f['card'] is not False and g['looks'] is True, (f, g['looks']))
            if zoom != 100:
                check(f'{tag}: 글자 크기가 바뀐 채로 본 것이다', pg.evaluate("() => window.__S.config.font_scale") == zoom / 100)
                pg.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ font_scale: 1 }))")
                until(pg, lambda: json.loads((config / 'config.json').read_text(encoding='utf-8')).get('font_scale') == 1)
            pg.context.close()

        page = fresh()
        print('[3. 마인드맵에서 문서의 키]')
        for mode in ('map', 'split'):
            go(page, '보고.md', mode)
            page.evaluate("() => { const m = window.__S.pane.docmap.box; m.focus(); [...m.querySelectorAll('.dm-n')].find((e) => e.textContent.startsWith('재고가')).click(); m.focus(); }")
            page.wait_for_timeout(200)
            for key in ['m', '?', 'x', 'Delete', 'Backspace', 'Alt+ArrowUp', 'Alt+ArrowDown', 'Tab', 'Shift+Tab', 'Control+m', 'Control+b', 'Control+d', 'i', 'o', '1', 'Control+x', 'Control+v', 'Control+z']:
                page.evaluate("() => window.__S.pane.docmap.box.focus()")
                page.keyboard.press(key)
                page.wait_for_timeout(60)
                extra = page.evaluate("() => { const e = document.activeElement?.closest('.lec-line-edit, dialog, .lec-dialog, .lec-editor'); return e ? e.className : ''; }")
                if extra:
                    page.keyboard.press('Escape')
                    page.keyboard.press('Escape')
                now = doc.read_text(encoding='utf-8')
                if now != BODY:
                    check(f'{mode}: {key} 가 글을 바꾸지 않는다', False, (extra, now[:200]))
                    doc.write_text(BODY, encoding='utf-8', newline='\n')
                    page.wait_for_timeout(900)
            page.wait_for_timeout(500)
            check(f'{mode}: 문서의 키를 눌러도 보던 글이 그대로', doc.read_text(encoding='utf-8') == BODY and page.evaluate(READY), page.evaluate("() => document.querySelector('#lec-docmap-mode [aria-pressed=\"true\"]')?.dataset.mode"))

        print('[4. 다른 창에 같은 문서]')
        go(page, '보고.md', 'split')
        pid = page.evaluate("() => window.__S.tab?.id ?? window.__S.project?.id ?? window.__S.pid ?? ''") or page.evaluate("() => import('/static/js/store.js').then((m) => Object.entries(m.S).filter(([k, v]) => typeof v === 'string' && /^[0-9a-f]{6,}$/.test(v)).map(([, v]) => v)[0] ?? '')")
        solo = page.context.new_page()
        solo.on('pageerror', lambda e: errors.append('독립창 ' + str(e)[:300]))
        solo.goto(f'{url}?solo={pid}&w=0123456789abcdef&type=doc&path=%EB%B3%B4%EA%B3%A0.md')
        solo.wait_for_selector('#lec-view h1', timeout=20000)
        solo.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
        until(solo, "() => !document.querySelector('#lec-docmap-mode').hidden", ms=8000)
        solo.click('#lec-docmap-mode [data-mode="map"]')
        check('독립창에서도 마인드맵으로 본다', until(solo, READY, ms=10000))
        doc.write_text(BODY.replace('재고가 얇다', '재고가 두껍다'), encoding='utf-8', newline='\n')
        expect(solo, '한쪽의 글이 바뀌면 독립창의 가지도', lambda: any('두껍다' in x for x in solo.evaluate(NODES)), lambda: solo.evaluate(NODES), ms=10000)
        expect(page, '메인 창의 가지도', lambda: any('두껍다' in x for x in page.evaluate(NODES)), lambda: page.evaluate(NODES), ms=10000)
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('s')
        page.wait_for_selector('.dm-looks:not([hidden])', timeout=5000)
        page.keyboard.press('ArrowRight')
        page.keyboard.press('Enter')
        page.wait_for_timeout(300)
        look = page.evaluate('() => window.__S.pane.docmap.box.look.key')
        solo.bring_to_front()
        solo.evaluate("() => { window.dispatchEvent(new Event('focus')); document.dispatchEvent(new Event('visibilitychange')); }")
        expect(solo, '스타일도 따라온다', lambda: solo.evaluate('() => window.__S.pane.docmap.box.look.key') == look, lambda: (look, solo.evaluate('() => window.__S.pane.docmap.box.look.key')), ms=10000)
        solo.close()
        page.bring_to_front()

        print('[5. 끊겼다가]')
        page.context.set_offline(True)
        page.wait_for_timeout(1500)
        check('끊겨도 보던 마인드맵은 남고, 접고 펼칠 수 있다', page.evaluate(READY) and page.evaluate("() => { const n = document.querySelectorAll('.lec-docmap .dm-n').length; return n > 3; }"))
        page.click('[data-dm-level="1"]')
        page.click('[data-dm-level="all"]')
        doc.write_text(BODY.replace('나눠서 산다', '한꺼번에 산다'), encoding='utf-8', newline='\n')
        page.wait_for_timeout(1200)
        page.context.set_offline(False)
        expect(page, '돌아오면 그사이 바뀐 글로', lambda: any('한꺼번에' in x for x in page.evaluate(NODES)), lambda: page.evaluate(NODES), ms=25000)

        print('[6. 내보내기와 어두운 화면]')
        go(page, '보고.md', 'map')
        out = page.evaluate("""async () => { const { buildMdHtml } = await import('/static/js/mdhtml.js'); const r = await buildMdHtml(window.__S.pane, window.__S.view.path, { printCss: '' }); const h = typeof r === 'string' ? r : r.html ?? r.text ?? JSON.stringify(r).slice(0, 400);
          return { all: ['한꺼번에 산다', '둘째 달이 가장 쌌다', '매주 본다', '<table'].filter((x) => !h.includes(x)), map: /dm-n|lec-docmap/.test(h), inert: /\\binert\\b/.test(h) }; }""")
        check('마인드맵을 보다가 만든 html 에 글이 모두 있고 마인드맵은 없다', out['all'] == [] and not out['map'] and not out['inert'], out)
        for theme in ['github-dark', 'solarized-dark']:
            page.evaluate("(t) => { const s = [...document.querySelectorAll('select')].find((x) => [...x.options].some((o) => o.value === t)); if (s) { s.value = t; s.dispatchEvent(new Event('change', { bubbles: true })); } }", theme)
            page.wait_for_timeout(700)
            low = page.evaluate("""() => { const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true }); const rgb = (s) => { c.clearRect(0, 0, 1, 1); c.fillStyle = s; c.fillRect(0, 0, 1, 1); const d = c.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
              const lum = ([r, g, b]) => [r, g, b].map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }).reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0);
              const m = window.__S.pane.docmap.box; const out = []; for (const e of m.querySelectorAll('.dm-n')) { let bg = [0, 0, 0, 0]; for (let x = e; x && bg[3] < 1; x = x.parentElement) { const n = rgb(getComputedStyle(x).backgroundColor); bg = [0, 1, 2].map((i) => bg[i] * bg[3] + n[i] * n[3] * (1 - bg[3])).map((v) => v / Math.max(.0001, bg[3] + n[3] * (1 - bg[3]))).concat(bg[3] + n[3] * (1 - bg[3])); }
                const a = lum(rgb(getComputedStyle(e).color)), b2 = lum(bg); const k = (Math.max(a, b2) + .05) / (Math.min(a, b2) + .05); if (k < 4) out.push([e.textContent.slice(0, 16), Math.round(k * 10) / 10]); } return out; }""")
            check(f'{theme}: 가지의 글자가 바탕과 뚜렷하다', not low, low)
        check('화면 오류 없음', not errors, errors[:4])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
