"""0.145.0 사람 시나리오 — AI 가 쓴 보고서를 받아 부제를 달고, 다듬어, 팀장에게 내는 연구원의 하루 (부제 D266).

1. 받은 글 — 'A — B' 로 이어 쓴 긴 제목을 둘로: 제목을 줄이고 넣기 창에서 부제를 단다. 목차·폴더의 제목은 그대로 제목만.
2. AI 가 같은 문서를 고친다 — 부제를 바꾸면 화면이 따라온다. 부제 칸을 연 채 본문이 바뀌면 둘 다 남고, 부제 자체가 바뀌었으면 덮어쓰지 않고 쓴 글을 클립보드에 남긴다.
3. 나란히 — 글의 부제를 고르면 마인드맵은 가운데 제목, 마인드맵에서 고치면 글이 바뀐다.
4. 말썽 많은 글 — 쌍점·따옴표·#·대괄호·이모지·아주 긴 글·여러 줄 붙여 넣기. 저장하고 다시 열어도 같은 글. 윈도우 줄바꿈과 BOM 도 그대로.
5. 여러 줄과 보내기 — 문서 전체를 고르고, 복사하고, 부제를 터미널로 보낸다.
6. 되돌리기 — 제목·부제·본문을 고친 뒤 Ctrl+Z 세 번, 부제가 맨 앞 설정을 만들었던 것까지.
7. 찾기와 전체 편집 — Ctrl+F 와 본문 검색으로 부제를 찾아가고, 편집 모드에서 그 줄을 고친다.
8. 끊김 — 저장하지 못하면 쓰던 부제는 클립보드에 남고, 이어지면 붙여 넣어 저장한다.
9. 내기 — PDF·html·Word·지면 틀에 부제가 한 번씩.
10. 영어 화면 — 새 부제는 subtitle 로, 마인드맵도 영어로."""
import json
import tempfile
import traceback
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import TERM_TEXT, check, expect, menu_items, menu_pick, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen145-'))
proj = base / '구리 과제'
config = base / 'config'
proj.mkdir()
config.mkdir()
AI = '# 구리 비축 전략 — 분기 구매를 셋으로 나누는 방안\n\n석 달에 나눠 사는 편이 평균 가격이 낮았다.\n\n## 1. 배경\n\n재고가 줄었다.\n\n## 2. 방안\n\n- 나눠 산다\n- 환율을 본다\n'
doc = proj / '보고서.md'
doc.write_bytes(AI.encode('utf-8'))
win = proj / '윈도우.md'
WIN = '\ufeff---\r\n제목: 점검\r\n담당: 자원팀\r\n---\r\n\r\n# 점검\r\n\r\n글이다.\r\n'
win.write_bytes(WIN.encode('utf-8'))
odd = proj / '말썽.md'
odd.write_bytes('# 말썽\n\n글이다.\n'.encode('utf-8'))
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': True, 'show_titles': True}), encoding='utf-8')

SUB = "() => document.querySelector('#lec-view > h1 + .lec-subtitle')?.textContent ?? null"
CELL = "() => { const c = document.querySelector('#lec-view .lec-line-edit'); return c ? { text: c.textContent, sub: !!c.closest('.lec-subtitle') } : null; }"
MAPSUB = "() => { const m = window.__S?.pane?.docmap?.box; return m?.isConnected && !m.classList.contains('dm-settling') && !m.querySelector('.dm-gone') ? m.querySelector('.dm-root .dm-sub')?.textContent ?? '' : null; }"
SEL = "() => window.__S.pane.docmap.box.querySelector('.dm-n.sel')?.className ?? ''"
TOAST = "() => { const x = document.querySelector('#lec-toast'); return x && !x.hidden ? x.textContent : ''; }"
extra = []


def text(path=doc):
    return path.read_bytes().decode('utf-8')


def write(path, s):
    path.write_bytes(s.encode('utf-8'))


def boot(page, url):
    page.set_default_timeout(8000)
    page.on('pageerror', lambda e: extra.append(str(e)[:300]))
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")


def go(page, path):
    page.evaluate(f"() => window.__emit('open', {{ type: 'doc', path: {json.dumps(path)} }})")
    until(page, f"() => window.__S.view?.path === {json.dumps(path)}", ms=15000)
    page.wait_for_timeout(400)


def at(page, line):
    page.evaluate(f"() => import('/static/js/spotlight.js').then((m) => {{ m.stopSpotlight(); m.followLine({line}); }})")
    page.evaluate("() => document.querySelector('#lec-content').focus()")
    page.wait_for_timeout(80)


def put_sub(page, word, at_line):
    at(page, at_line)
    page.keyboard.press('/')
    page.wait_for_selector('#lec-put:not([hidden])')
    page.keyboard.type(word)
    page.wait_for_timeout(120)
    page.keyboard.press('Enter')
    return until(page, f"() => {{ const c = ({CELL})(); return c?.sub && c; }}")


def open_sub(page):
    """부제를 눌러 고르고 Enter"""
    page.click('#lec-view > .lec-subtitle')
    page.wait_for_timeout(80)
    page.keyboard.press('Enter')
    return until(page, f"() => {{ const c = ({CELL})(); return c?.sub && c; }}")


server, url, port = serve(proj, config, env=None)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900}, accept_downloads=True)
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        boot(page, url)

        print('[1. 받은 글]')
        go(page, '보고서.md')
        at(page, 1)
        page.keyboard.press('Enter')
        until(page, CELL)
        page.keyboard.press('Control+a')
        page.keyboard.type('구리 비축 전략')
        page.keyboard.press('Enter')
        until(page, lambda: text().startswith('# 구리 비축 전략\n'))
        page.wait_for_timeout(300)
        check('넣기 창에서 부제', bool(put_sub(page, '부제', 7)))
        page.keyboard.type('분기 구매를 셋으로 나누는 방안')
        page.keyboard.press('Enter')
        body = AI.replace(' — 분기 구매를 셋으로 나누는 방안', '')
        one = '---\n부제: 분기 구매를 셋으로 나누는 방안\n---\n\n' + body
        expect(page, '맨 앞에 부제 한 줄, 본문은 그대로', lambda: text() == one, lambda: text()[:200])
        expect(page, '제목 아래에 보인다', f"() => ({SUB})() === '분기 구매를 셋으로 나누는 방안'")
        toc = page.evaluate("() => document.querySelector('#lec-toc')?.textContent ?? ''")
        check('목차에는 절만', '배경' in toc and '셋으로 나누는' not in toc, toc[:200])
        expect(page, '왼쪽 목록의 제목은 제목만', "() => [...document.querySelectorAll('#lec-tree .row.file')].some((r) => r.textContent.includes('구리 비축 전략') && !r.textContent.includes('나누는'))",
               lambda: page.evaluate("() => document.querySelector('#lec-tree').textContent.slice(0, 200)"), ms=8000)

        print('[2. AI 가 같은 문서를 고친다]')
        write(doc, one.replace('셋으로 나누는 방안', '셋으로 나눈다'))
        expect(page, '부제가 따라온다', f"() => ({SUB})() === '분기 구매를 셋으로 나눈다'", lambda: page.evaluate(SUB), ms=8000)
        two = text()
        c = open_sub(page)
        check('칸에는 값만', c and c['text'] == '분기 구매를 셋으로 나눈다', c)
        page.keyboard.press('End')
        page.keyboard.type(' (안)')
        write(doc, two.replace('재고가 줄었다.', '재고가 석 달째 줄었다.'))
        page.wait_for_timeout(1500)
        check('쓰는 동안 칸이 닫히지 않는다', page.evaluate(CELL) == {'text': '분기 구매를 셋으로 나눈다 (안)', 'sub': True}, page.evaluate(CELL))
        page.keyboard.press('Enter')
        want = two.replace('재고가 줄었다.', '재고가 석 달째 줄었다.').replace('나눈다\n', '나눈다 (안)\n')
        expect(page, '부제도 AI 가 고친 본문도 남는다', lambda: text() == want, lambda: text())
        page.wait_for_timeout(600)
        open_sub(page)
        page.keyboard.press('Control+a')
        page.keyboard.type('내가 쓴 부제')
        write(doc, want.replace('부제: 분기 구매를 셋으로 나눈다 (안)', '부제: AI 가 쓴 부제'))
        page.wait_for_timeout(1500)
        page.keyboard.press('Enter')
        page.wait_for_timeout(900)
        now = text()
        clip = page.evaluate("() => navigator.clipboard.readText()")
        check('부제가 그사이 바뀌었으면 덮어쓰지 않고, 쓴 글은 클립보드에 남기고 알린다', 'AI 가 쓴 부제' in now and clip == '내가 쓴 부제' and '바뀌어' in page.evaluate(TOAST), [now[:80], clip, page.evaluate(TOAST)])
        expect(page, '화면에는 AI 가 쓴 부제', f"() => ({SUB})() === 'AI 가 쓴 부제'", lambda: page.evaluate(SUB))
        for _ in range(3):
            page.keyboard.press('Escape')
            page.wait_for_timeout(120)
        write(doc, one)
        expect(page, '처음 글로', f"() => ({SUB})() === '분기 구매를 셋으로 나누는 방안' && !document.querySelector('.lec-line-edit')", lambda: [page.evaluate(SUB), page.evaluate(CELL)], ms=8000)

        print('[3. 나란히]')
        page.click('#lec-docmap-mode [data-mode="split"], #lec-docmap-mode [data-mode="side"]')
        expect(page, '마인드맵의 가운데 제목에도', f"() => ({MAPSUB})() === '분기 구매를 셋으로 나누는 방안'", lambda: page.evaluate(MAPSUB), ms=10000)
        page.wait_for_timeout(400)
        page.click('#lec-view h2 >> nth=0')
        page.wait_for_timeout(250)
        page.click('#lec-view > .lec-subtitle')
        expect(page, '글에서 부제를 고르면 마인드맵은 가운데 제목', f"() => ({SEL})().includes('dm-root')", lambda: page.evaluate(SEL))
        page.click('.lec-docmap .dm-root', button='right')
        menu_pick(page, '부제 고치기')
        until(page, "() => !!document.querySelector('.dm-edit textarea')")
        page.keyboard.press('Control+a')
        page.keyboard.type('석 달에 나눠 산다')
        page.keyboard.press('Enter')
        expect(page, '마인드맵에서 고치면 글이 바뀐다', f"() => ({SUB})() === '석 달에 나눠 산다'", lambda: page.evaluate(SUB))
        check('파일도 그 줄만', text() == one.replace('분기 구매를 셋으로 나누는 방안', '석 달에 나눠 산다'), text()[:120])
        open_sub(page)
        page.keyboard.press('Control+a')
        page.keyboard.type('분기 구매를 셋으로 나누는 방안')
        page.keyboard.press('Enter')
        expect(page, '글에서 고치면 마인드맵이 바뀐다', f"() => ({MAPSUB})() === '분기 구매를 셋으로 나누는 방안'", lambda: page.evaluate(MAPSUB))
        check('돌아온 글', text() == one, text()[:120])
        page.click('#lec-docmap-mode [data-mode="text"]')

        print('[4. 말썽 많은 글]')
        go(page, '말썽.md')
        cases = ['결론: 나눠 산다', '"따옴표" 로 시작', "'작은' 따옴표: 와 \\ 역빗금", '# 샵으로 시작', '- 줄표로 시작', '[대괄호] 와 {중괄호}', '끝에 #태그', '2026', 'true', '~', '🔶 이모지 · 가운뎃점', '**굵게** 와 `코드`', '아주 긴 부제 ' * 30, '| 막대', '> 꺾쇠', '%% 주석', '&참조 *별', '<b>태그</b>']
        bad = []
        for s in cases:
            s = s.strip()
            if page.evaluate(SUB) is None:
                put_sub(page, '부제', 1)
            else:
                open_sub(page)
                page.keyboard.press('Control+a')
            page.keyboard.insert_text(s)
            page.keyboard.press('Enter')
            if not until(page, lambda s=s: page.evaluate(SUB) == s and page.evaluate(CELL) is None, ms=4000):
                bad.append([s[:30], page.evaluate(SUB), text(odd)[:80]])
                page.keyboard.press('Escape')
        check(f'{len(cases)}가지 글이 쓴 그대로 보인다', not bad, bad[:4])
        check('본문은 그대로', text(odd).endswith('---\n\n# 말썽\n\n글이다.\n'), text(odd)[-60:])
        check('태그는 글자로', page.evaluate("() => !document.querySelector('#lec-view > .lec-subtitle b')"))
        open_sub(page)
        page.keyboard.press('Control+a')
        page.evaluate("() => navigator.clipboard.writeText('첫 줄\\r\\n둘째 줄\\n\\n셋째 줄')")
        page.keyboard.press('Control+v')
        page.wait_for_timeout(300)
        page.keyboard.press('Enter')
        expect(page, '여러 줄을 붙여 넣으면 한 줄로', f"() => ({SUB})() === '첫 줄 둘째 줄 셋째 줄'", lambda: [page.evaluate(SUB), page.evaluate(CELL), text(odd)])
        go(page, '윈도우.md')
        put_sub(page, '부제', 6)
        page.keyboard.type('줄바꿈이 다른 문서')
        page.keyboard.press('Enter')
        expect(page, '윈도우 줄바꿈과 BOM 그대로, 제목 아래 줄에', lambda: text(win) == WIN.replace('제목: 점검\r\n', '제목: 점검\r\n부제: 줄바꿈이 다른 문서\r\n'), lambda: repr(text(win)))

        print('[5. 여러 줄과 보내기]')
        go(page, '보고서.md')
        at(page, 5)
        page.keyboard.press('Control+a')
        page.wait_for_timeout(200)
        page.keyboard.press('Control+c')
        page.wait_for_timeout(300)
        got = page.evaluate("() => navigator.clipboard.readText()").replace('\r\n', '\n')
        check('전체를 고르고 복사해도 맨 앞 설정의 줄은 들지 않는다', '부제:' not in got and '---' not in got and '재고가 줄었다' in got, got[:200])
        page.keyboard.press('Escape')
        page.click('#lec-view > .lec-subtitle', button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = menu_items(page)
        check('부제의 우클릭에도 보내기가 있다', any('보내기' in x for x in items), items)
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')
        page.keyboard.press('Control+`')
        until(page, "() => !!document.querySelector('.xterm')", ms=10000)
        page.wait_for_timeout(1200)
        term = "() => window.__S.tab?.terms?.[0]?.n"
        at(page, 2)
        page.keyboard.press('Shift+ArrowRight')
        expect(page, '부제를 터미널로 — 그 줄 번호', lambda: '보고서.md 2행' in page.evaluate(TERM_TEXT, page.evaluate(term)).replace('\n', ''), lambda: page.evaluate(TERM_TEXT, page.evaluate(term)).strip()[-200:], ms=8000)
        page.keyboard.press('Control+`')
        page.wait_for_timeout(300)

        print('[6. 되돌리기]')
        write(doc, body)
        expect(page, '부제 없는 글', f'() => ({SUB})() === null', ms=8000)
        page.wait_for_timeout(300)
        at(page, 1)
        page.keyboard.press('Enter')
        until(page, CELL)
        page.keyboard.press('End')
        page.keyboard.type(' 검토')
        page.keyboard.press('Enter')
        until(page, lambda: '# 구리 비축 전략 검토\n' in text())
        page.wait_for_timeout(300)
        put_sub(page, '부제', 1)
        page.keyboard.type('셋으로 나눈다')
        page.keyboard.press('Enter')
        until(page, lambda: '부제: 셋으로 나눈다' in text())
        page.wait_for_timeout(300)
        at(page, 11)
        page.keyboard.press('Enter')
        until(page, CELL)
        page.keyboard.press('End')
        page.keyboard.type(' 빨리.')
        page.keyboard.press('Enter')
        until(page, lambda: '빨리.' in text())
        page.wait_for_timeout(300)
        steps = []
        for _ in range(3):
            page.keyboard.press('Control+z')
            page.wait_for_timeout(700)
            steps.append(text())
        check('Ctrl+Z 세 번 — 본문, 부제(맨 앞 설정까지), 제목 차례로',
              '빨리.' not in steps[0] and '부제: 셋으로' in steps[0] and steps[1] == body.replace('전략\n', '전략 검토\n', 1) and steps[2] == body, steps)
        for _ in range(3):
            page.keyboard.press('Control+y')
            page.wait_for_timeout(600)
        check('Ctrl+Y 세 번', '빨리.' in text() and '부제: 셋으로 나눈다' in text() and '전략 검토' in text(), text()[:120])

        print('[7. 찾기와 전체 편집]')
        page.keyboard.press('Control+f')
        page.wait_for_timeout(200)
        page.keyboard.type('셋으로')
        expect(page, 'Ctrl+F 가 부제를 찾는다', "() => { const m = document.querySelector('#lec-view > .lec-subtitle mark, #lec-view > .lec-subtitle .lec-found, #lec-view > .lec-subtitle .lec-hit'); if (m) return true; for (const [, h] of (CSS.highlights ?? new Map())) for (const r of h) if (r.startContainer.parentElement?.closest?.('.lec-subtitle')) return true; return false; }")
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        page.keyboard.press('Control+e')
        page.wait_for_selector('.CodeMirror')
        page.evaluate("() => { const cm = document.querySelector('.CodeMirror').CodeMirror; const n = cm.getValue().split('\\n').findIndex((s) => s.startsWith('부제:')); cm.replaceRange('부제: \"편집 모드에서: 고쳤다\"', { line: n, ch: 0 }, { line: n, ch: cm.getLine(n).length }); }")
        page.keyboard.press('Control+s')
        until(page, lambda: '편집 모드에서' in text())
        page.keyboard.press('Control+e')
        expect(page, '전체 편집에서 고친 부제', f"() => ({SUB})() === '편집 모드에서: 고쳤다'", lambda: page.evaluate(SUB), ms=8000)
        page.wait_for_timeout(300)

        print('[8. 끊김]')
        before = text()
        open_sub(page)
        page.keyboard.press('End')
        page.keyboard.type(' 끊긴 동안')
        ctx.set_offline(True)
        page.keyboard.press('Enter')
        page.wait_for_timeout(1500)
        kept = page.evaluate(CELL)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        check('저장하지 못하면 알리고, 쓰던 글은 클립보드에 남는다', kept is None and clip == '편집 모드에서: 고쳤다 끊긴 동안' and '저장하지 못했습니다' in page.evaluate(TOAST) and text() == before, [kept, clip, page.evaluate(TOAST)])
        ctx.set_offline(False)
        page.wait_for_timeout(800)
        open_sub(page)
        page.keyboard.press('Control+a')
        page.keyboard.press('Control+v')
        page.wait_for_timeout(200)
        page.keyboard.press('Enter')
        expect(page, '다시 이어지면 저장된다', lambda: '고쳤다 끊긴 동안' in text(), lambda: [text()[:80], page.evaluate(TOAST)], ms=8000)

        print('[9. 내기]')
        write(doc, one)
        expect(page, '낼 글', f"() => ({SUB})() === '분기 구매를 셋으로 나누는 방안'", ms=8000)
        html = page.evaluate("() => import('/static/js/mdhtml.js').then(async (m) => (await m.buildMdHtml(window.__S.pane, '보고서.md', { printCss: '' })).text)")
        check('html 에 한 번', html.count('분기 구매를 셋으로 나누는 방안') == 1, html.count('분기 구매를 셋으로 나누는 방안'))
        res = page.evaluate("""() => import('/static/js/layout.js').then(async (m) => { const list = await m.listLayouts(true); const out = {};
          for (const x of list) out[x.id] = new DOMParser().parseFromString((await m.buildLayoutHtml(window.__S.pane, '보고서.md', x)).text, 'text/html').body.textContent.split('분기 구매를 셋으로 나누는 방안').length - 1; return out; })""")
        check(f'지면 틀 {len(res)}가지 — 부제가 빠지거나 겹치지 않는다', res and all(n == 1 for n in res.values()), {k: n for k, n in res.items() if n != 1})
        import subprocess
        import sys as _sys
        out = base / '보고서.docx'
        root = Path(__file__).resolve().parents[2]
        r = subprocess.run([_sys.executable, str(root / 'skills/lectern-to-docx/scripts/build_docx.py'), str(doc), '--out', str(out)], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        xml = zipfile.ZipFile(out).read('word/document.xml').decode('utf-8') if out.exists() else ''
        check('Word 에도 한 번', xml.count('분기 구매를 셋으로 나누는 방안') == 1, [r.returncode, (r.stdout + r.stderr)[-300:]])
        ctx.close()

        print('[10. 영어 화면]')
        write(odd, '# Copper\n\nText.\n')
        ctx = b.new_context(viewport={'width': 1400, 'height': 900}, locale='en-US')
        page = ctx.new_page()
        boot(page, url)
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en' }))")
        page.wait_for_timeout(400)
        page.reload()
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
        go(page, '말썽.md')
        put_sub(page, 'subtitle', 1)
        page.keyboard.type('Buy in thirds')
        page.keyboard.press('Enter')
        expect(page, '새 부제는 subtitle 로', lambda: text(odd) == '---\nsubtitle: Buy in thirds\n---\n\n# Copper\n\nText.\n', lambda: text(odd))
        page.keyboard.press('Alt+g')
        until(page, f"() => ({MAPSUB})() === 'Buy in thirds'", ms=10000)
        page.wait_for_timeout(500)
        page.click('.lec-docmap .dm-root', button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = menu_items(page, sub=False)
        check('마인드맵 메뉴도 영어로', 'Edit the subtitle' in items, items)
        check('화면 오류가 없다', not extra, extra[:4])
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False, traceback.format_exc()[-400:])
finally:
    stop(server, base)
report()
