"""0.143.0 사람 시나리오 — Claude 가 써 준 개조식 초안을 받아, 글보다 구조부터 살피는 연구원의 하루 (마인드맵 보기 D262 · 스타일 D263).

1. 아침. 긴 초안(절 7, 항목 60여 개)을 열어 Alt+G — 제목까지만 펼친 마인드맵이 글 옆에. 어느 절이 두껍고 얇은지 본다.
2. 스타일을 고른다 — S 를 눌러 화살표로 몇 개를 입혀 보고 '가지별 색'. 접고 펼친 것과 보던 가지는 그대로.
3. 얇은 절로 간다 — 화살표로 옮기면 글도 그 줄로. 펼쳐서 훑고, 표 가지를 눌러 글의 표를 본다.
4. 오타를 고친다 — 가지에서 Enter, 그 자리에서 고쳐 Ctrl+S (0.144 부터 마인드맵에서 — D264). 가지의 글이 바뀌고 펼친 것은 그대로. Ctrl+Z 로 되돌리면 가지도.
5. 얇은 절을 Claude 에게 — 가지에서 Shift+→, 터미널에 그 절의 줄만 간다. Claude 가 항목을 더하고 새 절을 넣는 동안 마인드맵이 따라온다.
6. 터미널이 열려 칸이 좁아졌다 — 마인드맵은 글 아래로. 터미널을 닫으면 다시 옆으로.
7. 회의 — 마인드맵만, '진한 바탕'. 차트 가지를 눌러 그림을 보이고, Esc, 다음 절로.
8. 다른 일 — 다른 문서·다른 프로젝트에 다녀와도 그 문서의 모양 그대로. 같은 문서를 옆 탭으로 또 열어도 섞이지 않는다.
9. 꼬인 때 — 보는 중에 문서가 지워진다, 제목이 하나도 없는 글, 아주 긴 문서(2,400줄), 빠르게 모양을 여러 번 바꾼다.
10. Lectern 을 껐다 켠다 — 문서는 글로 열리고, 스타일은 고른 것, Alt+G 는 마지막에 고른 모양.
11. 저녁, 노트북에서 원격으로 — 같은 마인드맵과 스타일."""
import json
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import TERM_TEXT, access_jwt, check, expect, fails, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen143-'))
proj = base / '구리 연구'
other = base / '다른 과제'
config = base / 'config'
config.mkdir()


def put(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode('utf-8'))
    return p


SECTIONS = ['요약', '수요는 전력망이 이끎', '공급은 광산이 늦음', '가격은 전망 상단에 가까움', '재고가 얇음', '구매는 나눠서', '남은 일']
body = ['# 구리 수급 점검', '', '3분기 구매를 나눠서 하기를 건의함. 재고가 얇고 값이 전망 상단에 가깝기 때문임.', '']
for i, name in enumerate(SECTIONS):
    body += [f'## {name}', '']
    if name == '재고가 얇음':
        body += ['- 거래소 재고가 24만 톤임', '']
        continue
    for j in range(1, 5):
        body += [f'- {name} — 근거 {j}', f'  - 숫자 {i}{j}.1', f'  - 숫자 {i}{j}.2']
    body += ['']
    if name.startswith('가격'):
        body += ['표 1. 분기 평균 가격', '', '| 분기 | 달러 |', '|---|---:|', '| 1분기 | 9,754 |', '| 2분기 | 11,220 |', '', '자료: 월별 가격 (2026)', '',
                 '그림 1. 월별 가격', '', '```vega-lite', '{"data": {"values": [{"m": "1월", "p": 9.7}, {"m": "2월", "p": 10.4}, {"m": "3월", "p": 11.2}]}, "mark": "bar", "encoding": {"x": {"field": "m"}, "y": {"field": "p", "type": "quantitative"}}}', '```', '']
DRAFT = '\n'.join(body)
doc = put(proj, '보고서/구리-수급-점검.md', DRAFT)
put(proj, '메모.md', '# 메모\n\n- 하나\n- 둘\n')
gone = put(proj, '곧-지울-글.md', '# 곧 지울 글\n\n## 절\n\n- 항목\n')
put(proj, '제목-없는-글.md', '첫 문단임. 이어지는 글.\n\n- 하나\n- 둘\n  - 셋\n')
put(proj, '아주-긴-글.md', '# 아주 긴 글\n\n' + '\n'.join(f'## 절 {i}\n\n' + '\n'.join(f'- 항목 {i}-{j}' for j in range(1, 28)) + '\n' for i in range(1, 81)))
put(other, '기획.md', '# 기획\n\n## 하나\n\n- 가\n')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'ai_tool': 'claude', 'recent': [str(other)]}, ensure_ascii=False), encoding='utf-8')

NOW = """() => { const p = window.__S?.pane; const m = p?.docmap?.box; const sw = document.querySelector('#lec-docmap-mode'); const mode = sw.hidden ? '' : sw.querySelector('[aria-pressed="true"]').dataset.mode;
  if (!m?.isConnected || m.classList.contains('dm-settling') || !m.mm?.state?.data) return { mode, nodes: [], folded: [], sel: '', line: p?.here?.line ?? 0 };
  const of = (e) => { const c = e.cloneNode(true); c.querySelectorAll('.dm-count').forEach((x) => x.remove()); return c.textContent.trim(); };
  return { mode, nodes: [...m.querySelectorAll('.dm-n')].sort((a, b) => a.dataset.i - b.dataset.i).map(of), folded: [...m.querySelectorAll('g.markmap-fold .dm-n')].map(of), sel: of(m.querySelector('.dm-n.sel') ?? document.createElement('i')),
    look: m.look?.key, below: p.el.classList.contains('dm-below'), line: p.here?.line ?? 0, card: m.querySelector('.dm-card').hidden ? '' : m.querySelector('.dm-card-body').innerHTML.slice(0, 4000), t: m.querySelector('svg.dm-svg > g').getAttribute('transform') }; }"""


def steady(page):
    last = None
    for _ in range(60):
        page.wait_for_timeout(100)
        now = page.evaluate(NOW)
        if now['nodes'] and now == last:
            return now
        last = now
    return last


def go(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, f"() => window.__S.view?.path === {json.dumps(path)} && window.__S.pane.source?.path === {json.dumps(path)}", ms=15000)
    page.wait_for_timeout(200)


def focus_map(page):
    page.evaluate("() => window.__S.pane.docmap.box.focus()")


def walk_to(page, text, key='ArrowDown', n=20):
    for _ in range(n):
        if page.evaluate(NOW)['sel'].startswith(text):
            return True
        page.keyboard.press(key)
        page.wait_for_timeout(60)
    return page.evaluate(NOW)['sel'].startswith(text)


extra = []
servers = []
server, url, port = serve(proj, config)
servers.append(server)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1500, 'height': 900})
        page.set_default_timeout(8000)
        page.on('pageerror', lambda e: extra.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[1. 아침 — 초안의 구조부터]')
        go(page, '보고서/구리-수급-점검.md')
        page.keyboard.press('Alt+g')
        now = steady(page)
        check('글 옆에 제목까지만 펼친 마인드맵', now['mode'] == 'split' and [x for x in now['nodes'] if x in SECTIONS] == SECTIONS and set(SECTIONS) - {'재고가 얇음'} <= set(now['folded']), now)
        counts = page.evaluate("() => Object.fromEntries([...window.__S.pane.docmap.box.querySelectorAll('g.markmap-fold .dm-n')].map((e) => [e.firstElementChild.textContent, e.querySelector('.dm-count').textContent]))")
        check('절마다 그 아래 가지의 수 — 얇은 절이 드러난다', counts.get('재고가 얇음') == '1' and counts.get('요약') == '12', counts)

        print('[2. 스타일 고르기]')
        focus_map(page)
        page.keyboard.press('s')
        for _ in range(3):
            page.keyboard.press('ArrowRight')
            page.wait_for_timeout(120)
        page.keyboard.press('ArrowLeft')
        page.keyboard.press('ArrowLeft')
        page.keyboard.press('Enter')
        got = steady(page)
        check("화살표로 견주고 '가지별 색' 으로", got['look'] == 'branch' and got['folded'] == now['folded'] and got['sel'] == now['sel'], (got['look'], got['folded']))

        print('[3. 얇은 절로]')
        page.keyboard.press('ArrowRight')
        page.wait_for_timeout(200)
        check('화살표로 그 절까지', walk_to(page, '재고가 얇음') or walk_to(page, '재고가 얇음', 'ArrowUp'), page.evaluate(NOW)['sel'])
        head = DRAFT.split('\n').index('## 재고가 얇음') + 1
        expect(page, '글도 그 절의 줄로', lambda: page.evaluate(NOW)['line'] == head, lambda: page.evaluate(NOW)['line'])
        page.keyboard.press(' ')
        now = steady(page)
        check('그 절만 펼친다', '거래소 재고가 24만 톤임' in now['nodes'] and '요약 — 근거 1' not in now['nodes'], now['nodes'])
        walk_to(page, '가격은', 'ArrowUp')
        page.keyboard.press(' ')
        steady(page)
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n')].find((e) => e.textContent.startsWith('표 1.')).click()")
        expect(page, '표 가지를 누르면 글에 그 표가 보인다', "() => { const t = window.__S.pane.view.querySelector('table').getBoundingClientRect(), v = window.__S.pane.scroller.getBoundingClientRect(); return t.top >= v.top - 1 && t.bottom <= v.bottom + 1; }")

        print('[4. 오타 고치기]')
        focus_map(page)
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n')].find((e) => e.textContent.startsWith('거래소 재고가')).click()")
        page.wait_for_timeout(200)
        before = steady(page)
        page.keyboard.press('Enter')
        until(page, "() => !!document.activeElement?.closest('.dm-edit')")
        page.keyboard.press('End')
        page.keyboard.type(' (6월 말)')
        page.keyboard.press('Control+s')
        expect(page, '고친 글이 가지에', lambda: '거래소 재고가 24만 톤임 (6월 말)' in page.evaluate(NOW)['nodes'], lambda: page.evaluate(NOW)['nodes'], ms=10000)
        now = steady(page)
        check('펼친 것과 고른 가지는 그대로', now['folded'] == before['folded'] and now['sel'].startswith('거래소 재고가'), (now['folded'], now['sel']))
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        page.keyboard.press('Control+z')
        expect(page, 'Ctrl+Z 로 되돌리면 가지도', lambda: '거래소 재고가 24만 톤임' in page.evaluate(NOW)['nodes'] and doc.read_text(encoding='utf-8') == DRAFT, lambda: page.evaluate(NOW)['nodes'], ms=10000)

        print('[5. 얇은 절을 Claude 에게]')
        page.keyboard.press('Control+`')
        page.wait_for_selector('.xterm', timeout=15000)
        until(page, lambda: '>' in page.evaluate(TERM_TEXT, 0), ms=20000)
        steady(page)
        focus_map(page)
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n')].find((e) => e.textContent.startsWith('재고가 얇음')).click()")
        focus_map(page)
        page.keyboard.press('Shift+ArrowRight')
        want = f'@보고서/구리-수급-점검.md{head}~{head + 2}행'
        expect(page, '터미널에 그 절의 줄만', lambda: want in ''.join(page.evaluate(TERM_TEXT, 0).split()), lambda: (want, page.evaluate(TERM_TEXT, 0)[-200:]), ms=10000)
        fold = page.evaluate(NOW)['folded']
        text = DRAFT.replace('- 거래소 재고가 24만 톤임\n', '- 거래소 재고가 24만 톤임\n  - 1분기보다 10.1% 줄어듦\n- 창고 재고도 줄었음\n')
        doc.write_bytes(text.encode('utf-8'))
        expect(page, 'Claude 가 더한 항목이 따라온다', lambda: '창고 재고도 줄었음' in page.evaluate(NOW)['nodes'], lambda: page.evaluate(NOW)['nodes'], ms=12000)
        doc.write_bytes(text.replace('## 남은 일', '## 위험\n\n- 환율\n\n## 남은 일').encode('utf-8'))
        expect(page, '새 절도', lambda: '위험' in page.evaluate(NOW)['nodes'], lambda: page.evaluate(NOW)['nodes'], ms=12000)
        now = steady(page)
        check('그동안 접어 둔 절은 그대로', set(fold) <= set(now['folded']), (fold, now['folded']))

        print('[6. 좁아진 칸]')
        page.set_viewport_size({'width': 1180, 'height': 900})
        page.wait_for_timeout(500)
        now = steady(page)
        check('터미널 옆의 좁은 칸에서는 글 아래로', now['below'], now['below'])
        page.keyboard.press('Control+`')
        page.wait_for_timeout(300)
        if page.evaluate("() => !document.documentElement.classList.contains('term-off') && !!document.querySelector('#lec-term')?.offsetParent"):
            page.evaluate("() => import('/static/js/terminal.js').then((m) => m.toggleTerminal(false))")
        page.set_viewport_size({'width': 1500, 'height': 900})
        page.wait_for_timeout(500)
        check('넓어지면 다시 옆으로', not steady(page)['below'])

        print('[7. 회의 — 마인드맵만]')
        page.click('#lec-docmap-mode [data-mode="map"]')
        page.click('[data-dm-act="looks"]')
        page.click('[data-dm-look="8"]')
        page.keyboard.press('Escape')
        now = steady(page)
        check("'진한 바탕' 으로 덮는다", now['mode'] == 'map' and now['look'] == 'board', now['look'])
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n')].find((e) => e.textContent.startsWith('그림 1.')).click()")
        expect(page, '차트의 실제 모습', "() => { const s = window.__S.pane.docmap.box.querySelector('.dm-card-body svg'); return !!s && s.getBoundingClientRect().height > 60; }")
        page.keyboard.press('Escape')
        page.keyboard.press('ArrowLeft')   # 차트에서 그 절로, 그다음 절로
        page.keyboard.press('ArrowDown')
        now = steady(page)
        check('Esc 뒤에 다음 절로 — 카드는 없다', now['card'] == '' and now['sel'] == '재고가 얇음', now['sel'])

        print('[8. 다른 일을 하고 돌아온다]')
        go(page, '메모.md')
        check('다른 문서는 글', page.evaluate(NOW)['mode'] == 'text')
        page.evaluate("(p) => import('/static/js/tabs.js').then((m) => m.openFolder(p))", str(other))
        until(page, "() => document.querySelector('#lec-tablist .lec-tab.active')?.textContent.includes('다른 과제')", ms=10000)
        page.wait_for_timeout(500)
        page.evaluate("() => [...document.querySelectorAll('#lec-tablist .lec-tab')].find((e) => e.textContent.includes('구리 연구')).click()")
        page.wait_for_timeout(500)
        go(page, '보고서/구리-수급-점검.md')
        now = steady(page)
        check('돌아오면 마인드맵 그대로', now['mode'] == 'map' and now['look'] == 'board' and set(fold) <= set(now['folded']), (now['mode'], now['folded']))

        print('[9. 꼬인 때]')
        go(page, '곧-지울-글.md')
        page.click('#lec-docmap-mode [data-mode="split"]')
        steady(page)
        gone.unlink()
        page.wait_for_timeout(2500)
        check('보는 중에 지워져도 화면이 멎지 않는다', not extra, extra)
        go(page, '제목-없는-글.md')
        page.click('#lec-docmap-mode [data-mode="split"]')
        now = steady(page)
        check('제목이 없는 글 — 가운데는 파일 이름', now['nodes'] == ['제목-없는-글', '첫 문단임.\u00a0…', '하나', '둘', '셋'], now['nodes'])
        go(page, '아주-긴-글.md')
        t0 = time.monotonic()
        page.click('#lec-docmap-mode [data-mode="split"]')
        until(page, lambda: len(page.evaluate(NOW)['nodes']) >= 81, ms=15000)
        took = time.monotonic() - t0
        now = steady(page)
        check('2,400줄 문서도 곧 그린다 — 절만', len(now['nodes']) == 81 and took < 6, (len(now['nodes']), round(took, 1)))
        for m in ['map', 'text', 'split', 'map', 'split', 'text', 'map', 'split']:
            page.click(f'#lec-docmap-mode [data-mode="{m}"]')
        now = steady(page)
        n = page.evaluate("() => window.__S.pane.el.querySelectorAll('.lec-docmap').length")
        check('모양을 빠르게 바꿔도 하나만 남는다', now['mode'] == 'split' and n == 1 and len(now['nodes']) == 81, (now['mode'], n, len(now['nodes'])))
        page.click('#lec-docmap-mode [data-mode="map"]')
        check('화면 오류가 없다', not extra, extra)
        page.wait_for_timeout(600)
        page.close()
        stop(server, base / '없는 폴더')   # 폴더는 두고 서버만
        servers.remove(server)

        print('[10. 껐다 켠다]')
        server, url, port = serve(proj, config)
        servers.append(server)
        page = b.new_page(viewport={'width': 1500, 'height': 900})
        page.set_default_timeout(8000)
        page.on('pageerror', lambda e: extra.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        go(page, '보고서/구리-수급-점검.md')
        check('문서는 글로 열린다', page.evaluate(NOW)['mode'] == 'text')
        page.evaluate("() => window.__S.pane.scroller.focus()")
        page.keyboard.press('Alt+g')
        now = steady(page)
        check('Alt+G 는 마지막에 고른 마인드맵만, 스타일도 그대로', now['mode'] == 'map' and now['look'] == 'board', (now['mode'], now.get('look')))
        check('문서는 Claude 가 고친 그대로', '## 위험' in doc.read_text(encoding='utf-8'))

        print('[11. 저녁 — 노트북에서 원격으로]')
        user = 'me@example.com'
        cr = base / 'config-remote'
        s_re, url_re, _ = serve_remote(proj, cr, {'language': 'ko', 'docmap_style': 6, 'remote_users': [user], 'remote_roots': [str(proj)], 'remote_host': '', 'remote_terminal': False})
        servers.append(s_re)
        rc = b.new_context(viewport={'width': 1100, 'height': 760}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(user)})
        pr = rc.new_page()
        pr.set_default_timeout(8000)
        pr.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pr.goto(url_re)
        pr.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        pr.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        go(pr, '보고서/구리-수급-점검.md')
        pr.click('#lec-docmap-mode [data-mode="map"]')
        now = steady(pr)
        check('원격에서도 마인드맵 — 그 PC 의 스타일로', now['look'] == 'card' and '재고가 얇음' in now['nodes'], now)
        pr.click('[data-dm-act="looks"]')
        pr.click('[data-dm-look="5"]')
        expect(pr, '스타일을 바꾸고 기억한다', lambda: steady(pr)['look'] == 'zone' and json.loads((cr / 'remote' / 'config.json').read_text(encoding='utf-8')).get('docmap_style') == 5)
        check('원격의 화면 오류가 없다', not extra, extra)
        rc.close()
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    for i, s in enumerate(servers):
        stop(s, base if i == len(servers) - 1 else base / '없는 폴더')
report()
