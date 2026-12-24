"""0.144.0 사람 시나리오 셋 — 창·탭·기계가 바뀌고 일이 끊기는 자리 (마인드맵에서 고치기 D264).

1. 쓰다가 자리를 옮긴다 — 글 칸을 연 채 다른 문서로(탭·사이드바), 모양 바꾸기(Alt+G), 전체 편집(Ctrl+E), 문서 탭 닫기(Ctrl+W), 터미널로(F6). 쓰던 글은 저장된다.
2. 쓰는 동안 화면이 바뀐다 — 창 크기, 확대, 스타일, 다른 가지 접기. 칸은 그 가지를 따라간다.
3. 같은 문서를 두 창에서 — 독립창에서 가지를 옮기면 메인 창의 글과 가지가 따라온다. 이어서 메인 창에서 되돌리지 않고 더한다.
4. 문서 탭 둘에 같은 문서 — 한 탭에서 고치면 다른 탭도.
5. 연결이 끊긴다 — 고친 글이 저장되지 않으면 칸에 남고, 이어지면 그대로 저장된다.
6. 쓰는 사이 이름이 바뀌거나 지워진다 — 다른 문서를 덮거나 되살리지 않는다.
7. 끌기의 실수 — 창 밖에 놓기, 끌다가 Esc, 자기 하위에, 빈 곳에, 오른쪽 단추, 접은 가지 위에 머물기, 가장자리에서 마인드맵이 따라 움직이기.
8. 보기만 하는 예제 — 키·메뉴·끌기 모두 고치지 않고 까닭을 말한다.
9. 저녁, 노트북에서 원격으로 — 고치기·끌기·되돌리기. 영어 화면의 문구."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, TERM_TEXT, access_jwt, check, expect, menu_items, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen144c-'))
proj = base / '창 여럿'
config = base / 'config'
proj.mkdir()
config.mkdir()
BODY = """# 보고

## 요약

- 나눠서 산다
- 재고가 얇다
  - 거래소
  - 창고
- 환율을 본다

## 근거

- 둘째 달이 쌌다
- 네 분기 내리

## 남은 일

- 회의
"""


def put(rel, text):
    (proj / rel).write_bytes(text.encode('utf-8'))
    return proj / rel


doc = put('보고.md', BODY)
put('다른글.md', '# 다른 글\n\n- 가\n- 나\n')
long = put('긴글.md', '# 긴 글\n\n' + '\n'.join(f'## 절 {i}\n\n' + '\n'.join(f'- 항목 {i}-{j}' for j in range(1, 6)) + '\n' for i in range(1, 21)))
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'docmap': 'map', 'toc_visible': False}, ensure_ascii=False), encoding='utf-8')

NOW = """() => { const p = window.__S?.pane; const m = p?.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling') || !m.mm?.state?.data || m.querySelector('.dm-gone')) return null;
  const of = (e) => { const c = e.cloneNode(true); c.querySelectorAll('.dm-count').forEach((x) => x.remove()); return c.textContent.trim(); };
  return { nodes: [...m.querySelectorAll('.dm-n[data-i]')].sort((a, b) => a.dataset.i - b.dataset.i).map(of), sel: of(m.querySelector('.dm-n.sel') ?? document.createElement('i')), edit: m.querySelector('.dm-edit textarea')?.value ?? null,
    folded: [...m.querySelectorAll('g.markmap-fold .dm-n')].map(of), t: m.querySelector('svg.dm-svg > g').getAttribute('transform') }; }"""
AT = "(text) => { const e = [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].find((x) => x.textContent.startsWith(text)); const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }"
NEAR = """(text) => { const m = window.__S.pane.docmap.box; const e = [...m.querySelectorAll('.dm-n:not(.dm-gone)')].find((x) => x.textContent.startsWith(text)).getBoundingClientRect(), a = m.querySelector('.dm-edit').getBoundingClientRect();
  return [Math.round(a.left - e.left), Math.round(a.top - e.top)]; }"""
INSIDE = "() => { const m = window.__S.pane.docmap.box, a = m.querySelector('.dm-edit').getBoundingClientRect(), b = m.getBoundingClientRect(); return a.left >= b.left && a.right <= b.right && a.top >= b.top && a.bottom <= b.bottom; }"
TOAST = "() => { const x = document.querySelector('#lec-toast'); return x && !x.hidden ? x.textContent : ''; }"
MODE = "() => { const e = document.querySelector('#lec-docmap-mode'); return e.hidden ? '' : e.querySelector('[aria-pressed=\"true\"]').dataset.mode; }"
extra = []


def text(path=doc):
    return path.read_bytes().decode('utf-8')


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


def go(page, path, mode='map'):
    page.evaluate(f"() => window.__emit('open', {{ type: 'doc', path: {json.dumps(path)} }})")
    until(page, f"() => window.__S.view?.path === {json.dumps(path)} && window.__S.pane.source?.path === {json.dumps(path)}", ms=15000)
    page.wait_for_timeout(150)
    page.click(f'#lec-docmap-mode [data-mode="{mode}"]')
    return steady(page)


def pick(page, start):
    page.evaluate("() => window.__S.pane.docmap.box.focus()")
    page.evaluate("(t) => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].find((e) => e.textContent.startsWith(t)).click()", start)
    return steady(page)


def begin(page, start, add):
    """그 가지의 글 칸을 열고 add 를 덧붙여 쓴다 — 저장하지 않은 채"""
    pick(page, start)
    page.keyboard.press('Enter')
    until(page, lambda: (page.evaluate(NOW) or {}).get('edit') is not None)
    page.keyboard.insert_text(add)


def reset(page, body=BODY):
    doc.write_bytes(body.encode('utf-8'))
    page.wait_for_timeout(700)


def hold(page, what, x, y, steps=6):
    a = page.evaluate(AT, what)
    page.mouse.move(a[0] + 10, a[1] + a[3] / 2)
    page.mouse.down()
    page.mouse.move(a[0] + 40, a[1] + a[3] / 2 + 12, steps=3)
    page.mouse.move(x, y, steps=steps)
    page.wait_for_timeout(120)


server, url, port = serve(proj, config)
servers = [server]
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        boot(page)

        print('[1. 쓰다가 자리를 옮긴다]')
        go(page, '보고.md')
        moves = [('사이드바의 다른 문서로', lambda: page.locator('#lec-tree .row.file', has_text='다른글').first.click(), '다른글.md'),
                 ('Alt+G 로 글에', lambda: page.keyboard.press('Alt+g'), None),
                 ('모양 단추로 나란히', lambda: page.click('#lec-docmap-mode [data-mode="split"]'), None),
                 ('Ctrl+E 로 전체 편집', lambda: page.keyboard.press('Control+e'), None),
                 ('F6 으로 나간다', lambda: page.keyboard.press('F6'), None)]
        for k, (name, act, lands) in enumerate(moves):
            begin(page, '환율을 본다', f' 가{k}')
            act()
            ok = until(page, lambda: f'- 환율을 본다 가{k}\n' in text(), ms=5000)
            check(f'{name} — 쓰던 글은 저장된다', ok and text() == BODY.replace('환율을 본다', f'환율을 본다 가{k}'), text()[:200])
            if lands:
                check('그리고 그리로 간다', until(page, lambda: page.evaluate("() => window.__S.view.path") == lands, ms=4000), page.evaluate("() => window.__S.view.path"))
            if 'Ctrl+E' in name:
                until(page, "() => !!window.__S.pane.editor?.cm", ms=5000)
                src = page.evaluate("() => window.__S.pane.editor?.cm?.getValue() ?? ''")
                check('전체 편집에 저장한 글이 보인다', f'가{k}' in src, src[:80])
                page.keyboard.press('Control+e')
                until(page, "() => !window.__S.pane.editor?.cm", ms=5000)
            reset(page)
            go(page, '보고.md')
        begin(page, '환율을 본다', ' 닫음')
        page.keyboard.press('Control+w')
        ok = until(page, lambda: '환율을 본다 닫음' in text(), ms=5000)
        check('문서 탭을 닫아도 — 쓰던 글은 저장된다', ok, text()[:160])
        reset(page)
        go(page, '보고.md')

        print('[2. 쓰는 동안 화면이 바뀐다]')
        begin(page, '환율을 본다', ' — 쓰는 중')
        at = page.evaluate(NEAR, '환율을 본다')
        page.set_viewport_size({'width': 1150, 'height': 720})
        page.wait_for_timeout(700)
        off, inside = page.evaluate(NEAR, '환율을 본다'), page.evaluate(INSIDE)
        check('창 크기를 바꿔도 칸은 그 가지에, 화면 안에', abs(off[1] - at[1]) <= 14 and off[0] <= 0 and inside, (at, off, inside))
        b0 = page.evaluate(AT, '환율을 본다')
        page.mouse.move(b0[0] - 30, b0[1] + 60)
        t0 = page.evaluate(NOW)['t']
        page.keyboard.down('Control')
        page.mouse.wheel(0, -240)
        page.keyboard.up('Control')
        page.wait_for_timeout(500)
        off = page.evaluate(NEAR, '환율을 본다')
        inside = page.evaluate(INSIDE)
        check('확대해도 — 가지의 줄에, 칸 안에', page.evaluate(NOW)['t'] != t0 and abs(off[1] - at[1]) <= 14 and off[0] <= 0 and inside, (at, off, inside))
        check('글은 그대로', page.evaluate(NOW)['edit'] == '환율을 본다 — 쓰는 중', page.evaluate(NOW)['edit'])
        page.keyboard.press('Escape')
        page.set_viewport_size({'width': 1400, 'height': 900})
        page.wait_for_timeout(300)
        page.click('.lec-docmap:visible [data-dm-act="fit"]')
        steady(page)
        check('Esc 뒤 문서는 그대로', text() == BODY)

        print('[3. 독립창과 함께]')
        pid = page.evaluate("() => window.__S.tab.id")
        solo = ctx.new_page()
        solo.goto(f'{url}?solo={pid}&w=0123456789abcdef&type=doc&path=%EB%B3%B4%EA%B3%A0.md')
        solo.wait_for_selector('#lec-view h1', timeout=20000)
        boot(solo)
        until(solo, "() => !document.querySelector('#lec-docmap-mode').hidden", ms=8000)
        solo.click('#lec-docmap-mode [data-mode="map"]')
        steady(solo)
        pick(solo, '환율을')
        solo.keyboard.press('Alt+ArrowUp')
        moved = BODY.replace('- 환율을 본다\n', '').replace('- 재고가 얇다', '- 환율을 본다\n- 재고가 얇다')
        check('독립창에서 옮긴다', until(solo, lambda: text() == moved), text()[:160])
        expect(page, '메인 창의 가지도', lambda: (page.evaluate(NOW) or {}).get('nodes', [])[2:4] == ['나눠서 산다', '환율을 본다'], lambda: page.evaluate(NOW)['nodes'], ms=10000)
        page.bring_to_front()
        pick(page, '환율을')
        page.keyboard.press('Shift+Enter')
        until(page, lambda: page.evaluate(NOW)['edit'] is not None)
        page.keyboard.insert_text('메인에서 더한 것')
        page.keyboard.press('Enter')
        both = moved.replace('- 환율을 본다\n', '- 환율을 본다\n- 메인에서 더한 것\n')
        check('메인 창에서 이어 더한다 — 둘 다', until(page, lambda: text() == both), text()[:200])
        expect(solo, '독립창에도', lambda: '메인에서 더한 것' in (solo.evaluate(NOW) or {}).get('nodes', []), ms=10000)
        solo.close()
        reset(page)

        print('[4. 문서 탭 둘]')
        page.evaluate("() => import('/static/js/doctabs.js').then((m) => m.openInNewTab({ type: 'doc', path: '다른글.md' }))")
        until(page, "() => window.__S.view.path === '다른글.md'")
        go(page, '다른글.md')
        pick(page, '나')
        page.keyboard.press('Alt+ArrowUp')
        check('새 탭의 문서만 바뀐다', until(page, lambda: text(proj / '다른글.md') == '# 다른 글\n\n- 나\n- 가\n') and text() == BODY)
        page.keyboard.press('Control+w')
        page.wait_for_timeout(400)
        go(page, '보고.md')

        print('[5. 연결이 끊긴다]')
        begin(page, '환율을 본다', ' (끊김)')
        ctx.set_offline(True)
        page.keyboard.press('Enter')
        page.wait_for_timeout(1500)
        check('저장하지 못한 글은 칸에 남는다', (page.evaluate(NOW) or {}).get('edit') == '환율을 본다 (끊김)', page.evaluate(NOW))
        check('까닭을 알린다', '저장하지 못' in page.evaluate(TOAST), page.evaluate(TOAST))
        ctx.set_offline(False)
        page.wait_for_timeout(1500)
        page.evaluate("() => document.querySelector('.dm-edit textarea').focus()")
        page.keyboard.press('Enter')
        check('이어지면 Enter 로 저장', until(page, lambda: text() == BODY.replace('환율을 본다', '환율을 본다 (끊김)'), ms=8000), text()[:200])
        reset(page)
        steady(page)

        print('[6. 이름이 바뀌거나 지워진다]')
        begin(page, '환율을 본다', ' 옛 이름')
        doc.rename(proj / '새이름.md')
        page.wait_for_timeout(1500)
        page.keyboard.press('Enter')
        page.wait_for_timeout(1200)
        check('밖에서 이름을 바꾼 문서를 옛 이름으로 되살리지 않는다', not doc.exists(), [x.name for x in proj.iterdir()])
        page.keyboard.press('Escape')
        (proj / '새이름.md').write_bytes(BODY.encode('utf-8'))
        doc.write_bytes(BODY.encode('utf-8'))
        page.wait_for_timeout(1500)
        go(page, '다른글.md')
        go(page, '보고.md')

        print('[7. 끌기의 실수]')
        a = page.evaluate(AT, '환율을')
        hold(page, '환율을', 1390, 880)
        page.mouse.move(1500, 1000)
        page.mouse.up()
        page.wait_for_timeout(400)
        check('빈 곳·창 밖에 놓으면 그대로', text() == BODY and page.evaluate("() => !document.querySelector('.dm-ghost')"))
        steady(page)
        page.click('.lec-docmap:visible [data-dm-act="fit"]')
        steady(page)
        c = page.evaluate(AT, '거래소')
        hold(page, '재고가', c[0] + 20, c[1] + c[3] / 2)
        page.mouse.up()
        page.wait_for_timeout(500)
        check('자기 하위에 놓으면 그대로', text() == BODY, text()[:200])
        a = page.evaluate(AT, '환율을')
        page.mouse.move(a[0] + 8, a[1] + 8)
        page.mouse.down(button='right')
        page.mouse.move(a[0] + 90, a[1] - 60, steps=4)
        page.mouse.up(button='right')
        page.wait_for_timeout(300)
        page.keyboard.press('Escape')
        check('오른쪽 단추로는 끌리지 않는다', text() == BODY and page.evaluate("() => !document.querySelector('.dm-ghost')"))
        pick(page, '재고가')
        page.keyboard.press('Space')
        steady(page)
        c = page.evaluate(AT, '재고가')
        hold(page, '환율을', c[0] + c[2] / 2, c[1] + c[3] / 2)
        ok = until(page, lambda: page.evaluate("() => [...document.querySelectorAll('.dm-n:not(.dm-gone)')].some((e) => e.textContent.startsWith('거래소'))"), ms=3000)
        check('접은 가지 위에 머물면 펼친다', ok)
        page.wait_for_timeout(300)
        c = page.evaluate(AT, '거래소')
        page.mouse.move(c[0] + c[2] / 2, c[1] + c[3] * 0.1, steps=3)
        page.wait_for_timeout(150)
        page.mouse.up()
        check('펼쳐진 하위 앞에 놓는다', until(page, lambda: text() == BODY.replace('- 환율을 본다\n', '').replace('  - 거래소', '  - 환율을 본다\n  - 거래소')), text()[:200])
        steady(page)
        page.keyboard.press('Control+z')
        until(page, lambda: text() == BODY)
        go(page, '긴글.md')
        page.click('.lec-docmap:visible [data-dm-level="all"]')
        steady(page)
        pick(page, '항목 2-1')
        now = steady(page)
        a = page.evaluate(AT, '항목 2-1')
        t0 = now['t']
        hold(page, '항목 2-1', a[0] + 30, 885)
        page.wait_for_timeout(700)
        t1 = page.evaluate("() => window.__S.pane.docmap.box.querySelector('svg.dm-svg > g').getAttribute('transform')")
        page.keyboard.press('Escape')
        page.mouse.up()
        check('가장자리에 닿으면 마인드맵이 따라 움직인다', t1 != t0, (t0, t1))

        print('[8. 보기만 하는 예제]')
        page.evaluate("() => import('/static/js/tabs.js').then((m) => m.openSamples('reports/3분기-구리-구매-전략.md'))")
        sample = ROOT / 'samples/reports/3분기-구리-구매-전략.md'
        until(page, "() => window.__S.view?.path === 'reports/3분기-구리-구매-전략.md' && window.__S.pane.source?.path === 'reports/3분기-구리-구매-전략.md'", ms=20000)
        was = sample.read_bytes()
        page.click('#lec-docmap-mode [data-mode="map"]')
        now = steady(page)
        pick(page, now['nodes'][3][:6])
        for key in ['Enter', 'Shift+Enter', 'Delete', 'Alt+ArrowDown', 'Tab', 'Alt+Shift+ArrowLeft']:
            page.keyboard.press(key)
            page.wait_for_timeout(150)
            if page.evaluate(NOW) and page.evaluate(NOW)['edit'] is not None:
                check(f'{key} 로 칸이 열리지 않는다', False)
                page.keyboard.press('Escape')
        check('키로는 고치지 않고 까닭을 말한다', sample.read_bytes() == was and '보기만' in page.evaluate(TOAST), page.evaluate(TOAST))
        two = page.evaluate(NOW)['nodes']
        c = page.evaluate(AT, two[1][:6])
        hold(page, two[3][:6], c[0] + 10, c[1] + 4)
        page.mouse.up()
        page.wait_for_timeout(500)
        check('끌어도', sample.read_bytes() == was and page.evaluate("() => !document.querySelector('.dm-ghost')"))

        print('[9. 원격과 영어]')
        doc.write_bytes(BODY.encode('utf-8'))
        user = 'me@example.com'
        cr = base / 'config-remote'
        s2, u2, _ = serve_remote(proj, cr, {'language': 'en', 'docmap': 'map', 'remote_users': [user], 'remote_roots': [str(proj)], 'remote_host': '', 'remote_terminal': False})
        servers.append(s2)
        rc = b.new_context(viewport={'width': 1280, 'height': 800}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(user)})
        pr = rc.new_page()
        pr.goto(u2)
        pr.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        boot(pr)
        go(pr, '보고.md')
        begin(pr, '환율을 본다', ' (원격)')
        hint = pr.evaluate("() => document.querySelector('.dm-edit-hint').textContent")
        check('영어 화면의 안내', 'Enter save' in hint and not any('가' <= ch <= '힣' for ch in hint), hint)
        pr.keyboard.press('Enter')
        check('원격에서도 고친다', until(pr, lambda: text() == BODY.replace('환율을 본다', '환율을 본다 (원격)')), text()[:200])
        steady(pr)
        c = pr.evaluate(AT, '나눠서')
        hold(pr, '환율을', c[0] + 20, c[1] + 2)
        pr.mouse.up()
        check('끌어서 옮기고', until(pr, lambda: text().index('환율을') < text().index('나눠서')), text()[:200])
        steady(pr)
        pr.evaluate("() => window.__S.pane.docmap.box.focus()")
        pr.keyboard.press('Control+z')
        pr.keyboard.press('Control+z')
        check('되돌린다', until(pr, lambda: text() == BODY), text()[:200])
        steady(pr)
        pr.locator('.lec-docmap .dm-n', has_text='환율을').first.click(button='right')
        items = menu_items(pr)
        check('영어 메뉴', any('Edit text' in x for x in items) and any('Move' in x for x in items) and not any('가' <= ch <= '힣' for x in items for ch in x if '환율' not in x), items)
        check('화면 오류가 없다', not extra, extra[:6])
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False)
finally:
    for s in servers[1:]:
        s.terminate()
    stop(servers[0], base)
report()
