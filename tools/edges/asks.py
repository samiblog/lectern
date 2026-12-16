"""물음 (D235): 고른 글·고른 줄의 ? 로 물음을 달고 풀기, 상태줄 '물음 n', AI 도구에 보내는 요청 글, 풀이 문서의 `> 물음:` 줄로 ✓,
사이드바 '작업' › 물음과 그 메뉴, 지우기(형광펜 모두 지우기에는 들지 않는다), html 저장·인쇄에서는 걷는다."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-asks-'))
proj = base / 'proj'
(proj / 'research').mkdir(parents=True)
DOC = '# 구리 시장\n\n구리 가격은 콘탱고 상태다 그리고 <mark>재고</mark>는 줄었다.\n\n- 헤지 비율을 높인다\n- 선물로 고정한다\n\n끝 문단이다.\n'
PATH = 'research/구리.md'
doc = proj / 'research' / '구리.md'
doc.write_text(DOC, encoding='utf-8')
SOLVED = '# 풀이\n\n## 콘탱고\n\n> 물음: 「콘탱고」 — [구리.md 3행](research/구리.md)\n\n먼 달 가격이 가까운 달보다 높은 상태다.\n'
server, url, port = serve(proj, base / 'config')

SEL = 'getSelection().toString()'
WORD_AT = """([sel, word]) => { const el = [...document.querySelectorAll(sel)].find((x) => x.textContent.includes(word));
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const at = n.data.indexOf(word); if (at < 0) continue; const r = document.createRange(); r.setStart(n, at); r.setEnd(n, at + word.length);
    const b = r.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; } return null; }"""
MENU = "[...document.querySelectorAll('#lec-menu button[data-i] > span')].map((e) => e.textContent)"
STATUS = "(() => { const b = document.querySelector('#lec-st-ask'); return b && !b.hidden ? b.textContent.trim() : null; })()"
SHOWN = "[...document.querySelectorAll('#lec-view mark.ask')].map((m) => (m.classList.contains('solved') ? '✓' : '?') + m.textContent)"
ITEMS = "() => [...document.querySelectorAll('#lec-work-list .row.item')].map((r) => r.dataset.itemDoc + '#' + r.dataset.line + ':' + r.querySelector('.label').textContent)"
HERE = "import('/static/js/store.js').then(({ S }) => S.pane?.here && `${S.pane.here.path}#${S.pane.here.line}`)"


def read():
    return doc.read_text(encoding='utf-8').replace('\r\n', '\n')


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('dialog', lambda d: d.accept())   # '이 문서의 … 지우기…' 의 확인 창
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")

        def open_doc(path):
            page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
            until(page, lambda: page.evaluate(f"import('/static/js/store.js').then(({{ S }}) => S.pane?.view?.dataset.docPath === {json.dumps(path)})"), 10000)
            page.wait_for_timeout(300)

        def dbl(word):
            page.keyboard.press('Escape')
            page.keyboard.press('Escape')
            page.mouse.dblclick(*page.evaluate(WORD_AT, ['#lec-view p', word]))
            page.wait_for_timeout(350)

        def menu_of(selector, button='left'):
            page.click(selector, button=button)
            page.wait_for_selector('#lec-menu:not([hidden])')
            return page.evaluate(MENU)

        def menu_click(text):
            page.locator('#lec-menu button[data-i]', has_text=text).first.click()

        open_doc(PATH)
        check('물음이 없으면 상태줄에 물음이 없다', page.evaluate(STATUS) is None, page.evaluate(STATUS))

        print('[고른 글의 ?]')
        dbl('콘탱고')
        check('두 번 누르면 낱말', page.evaluate(SEL).strip() == '콘탱고', page.evaluate(SEL))
        page.keyboard.press('Shift+Slash')
        check('? — 고른 글을 물음으로 (바로 저장)', until(page, lambda: '구리 가격은 <mark class="ask">콘탱고</mark> 상태다' in read()), read())
        check('화면에 물음 — 점선 밑줄과 ?', until(page, lambda: page.evaluate(SHOWN) == ['?콘탱고']), page.evaluate(SHOWN))
        style = page.evaluate("(() => { const m = document.querySelector('#lec-view mark.ask'); const s = getComputedStyle(m); return [s.textDecorationStyle, getComputedStyle(m, '::after').content]; })()")
        check('모양: 점선 밑줄, 끝에 ?', style == ['dotted', '"?"'], style)
        check("상태줄 '물음 1'", until(page, lambda: page.evaluate(STATUS) == '물음 1'), page.evaluate(STATUS))
        check('고른 채 남는다', page.evaluate(SEL).strip() == '콘탱고', page.evaluate(SEL))
        page.keyboard.press('Shift+Slash')
        check('? 를 다시 — 푼다', until(page, lambda: read() == DOC), read())
        check('상태줄의 물음도 사라진다', until(page, lambda: page.evaluate(STATUS) is None), page.evaluate(STATUS))
        dbl('콘탱고')
        page.mouse.click(*page.evaluate(WORD_AT, ['#lec-view p', '콘탱고']), button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        labels = page.evaluate(MENU)
        check("고른 글의 우클릭에 '물음 표시' (?)", '물음 표시' in labels, labels)
        menu_click('물음 표시')
        check('메뉴로도 물음', until(page, lambda: '<mark class="ask">콘탱고</mark>' in read()), read())

        print('[고른 줄의 ?]')
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')
        page.locator('#lec-view li', has_text='헤지 비율을 높인다').click()
        page.keyboard.press('Shift+Slash')
        page.wait_for_timeout(300)
        check('아무것도 고르지 않은 현재 줄의 ? 는 듣지 않는다', '<mark class="ask">헤지' not in read(), read())
        page.keyboard.press('Control+Enter')   # 그 줄을 고른다
        page.keyboard.press('Shift+Slash')
        check('고른 줄의 ? — 줄 통째로 (목록 표시는 그대로)', until(page, lambda: '- <mark class="ask">헤지 비율을 높인다</mark>\n' in read()), read())
        check("상태줄 '물음 2'", until(page, lambda: page.evaluate(STATUS) == '물음 2'), page.evaluate(STATUS))
        page.keyboard.press('Escape')

        print('[AI 도구에 보내기]')
        labels = menu_of('#lec-st-ask')
        check('상태줄 메뉴: 물음 둘과 보내기', labels[:2] == ['? 콘탱고', '? 헤지 비율을 높인다'] and any(x.startswith('이 문서의 물음을') for x in labels), labels)
        check('풀이 문서가 없으면 열기 항목도 없다', '풀이 문서 열기' not in labels, labels)
        menu_click('이 문서의 물음을')
        sent = until(page, lambda: page.evaluate('window.__pasted.at(-1)'))
        check('요청 글: 풀이 안내의 경로와 풀이 문서 이름', bool(sent) and 'explain.md' in sent and '풀이.md 에 풀어 줘' in sent, sent)
        check('요청 글: 물음마다 @경로 N행 「글」', bool(sent) and f'@{PATH} 3행 「콘탱고」' in sent and f'@{PATH} 5행 「헤지 비율을 높인다」' in sent, sent)
        guide = page.evaluate("import('/static/js/store.js').then(({ S }) => S.explainGuide)")
        check('풀이 안내 파일이 있다', bool(guide) and Path(guide).is_file() and '> 물음:' in Path(guide).read_text(encoding='utf-8'), guide)

        print('[풀이 문서 — ✓]')
        (proj / '풀이.md').write_text(SOLVED, encoding='utf-8')
        check('풀이 문서에 `> 물음:` 줄이 생기면 그 물음은 ✓', until(page, lambda: page.evaluate(SHOWN) == ['✓콘탱고', '?헤지 비율을 높인다'], 10000), page.evaluate(SHOWN))
        check("상태줄 '물음 2 · 풀이 1'", until(page, lambda: page.evaluate(STATUS) == '물음 2 · 풀이 1'), page.evaluate(STATUS))
        page.evaluate('window.__pasted.length = 0')
        labels = menu_of('#lec-st-ask')
        check('상태줄 메뉴: ✓ 와 풀이 문서 열기·풀린 물음 지우기', labels[:2] == ['✓ 콘탱고', '? 헤지 비율을 높인다'] and '풀이 문서 열기' in labels and '풀린 물음 지우기…' in labels, labels)
        menu_click('이 문서의 물음을')
        sent = until(page, lambda: page.evaluate('window.__pasted.at(-1)'))
        check('다시 보내면 풀이가 없는 것만', bool(sent) and '「헤지 비율을 높인다」' in sent and '「콘탱고」' not in sent, sent)

        print("[사이드바 '작업' › 물음]")
        page.click('#lec-work-head')
        page.click('#lec-work .kind-head[data-kind="asks"]')
        check('물음: 문서 아래에 물음 줄', until(page, lambda: page.evaluate(ITEMS) == [f'{PATH}#3:콘탱고', f'{PATH}#5:헤지 비율을 높인다'], 10000), page.evaluate(ITEMS))
        signs = page.evaluate("() => [...document.querySelectorAll('#lec-work-list .row.item .swatch')].map((s) => s.className + '|' + s.textContent)")
        check('풀이가 있으면 ✓, 없으면 ?', signs == ['swatch ask solved|✓', 'swatch ask|?'], signs)
        kinds = page.evaluate("() => [...document.querySelectorAll('#lec-work .kind-head')].map((b) => b.dataset.kind + ':' + (b.querySelector('.n')?.textContent || ''))")
        check('하위 묶음의 개수', 'asks:2' in kinds and 'marks:1' in kinds, kinds)
        labels = menu_of('#lec-work-list .row.item >> nth=0', button='right')
        check('풀린 물음 줄의 우클릭: 그 자리로·풀이 보기·지우기·문서의 물음', labels[:3] == ['그 자리로 가기', '풀이 보기', '이 물음 지우기'] and '풀린 물음 지우기…' in labels, labels)
        menu_click('풀이 보기')
        check('풀이 보기 — 풀이 문서의 그 절', until(page, lambda: page.evaluate(HERE) == '풀이.md#3'), page.evaluate(HERE))
        labels = menu_of('#lec-work-list .row.item >> nth=1', button='right')
        check('풀리지 않은 물음 줄: AI 도구에 보내기', labels[1].startswith('이 물음을'), labels)
        page.keyboard.press('Escape')
        labels = menu_of('#lec-work-list .row[data-doc]', button='right')
        check('문서 줄: 프로젝트의 물음 모두', any(x.startswith('프로젝트의 물음 모두') for x in labels), labels)
        page.evaluate('window.__pasted.length = 0')
        menu_click('프로젝트의 물음 모두')
        sent = until(page, lambda: page.evaluate('window.__pasted.at(-1)'))
        check('프로젝트의 물음 — 풀이가 없는 것만', bool(sent) and '「헤지 비율을 높인다」' in sent and '「콘탱고」' not in sent, sent)

        print('[지우기]')
        open_doc(PATH)
        page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('clear-marks', {{ path: {json.dumps(PATH)} }}))")
        check('형광펜 모두 지우기에 물음은 들지 않는다', until(page, lambda: '그리고 재고는' in read()) and read().count('class="ask"') == 2, read())
        menu_of('#lec-st-ask')
        menu_click('풀린 물음 지우기')
        check('풀린 물음 지우기 — 풀이가 있는 것만', until(page, lambda: '구리 가격은 콘탱고 상태다' in read()) and '<mark class="ask">헤지 비율을 높인다</mark>' in read(), read())
        check("상태줄 '물음 1'", until(page, lambda: page.evaluate(STATUS) == '물음 1'), page.evaluate(STATUS))

        print('[결과물에서는 걷는다]')
        out = page.evaluate(f"""async () => {{ const {{ S }} = await import('/static/js/store.js'); const m = await import('/static/js/mdhtml.js');
          return (await m.buildMdHtml(S.pane, {json.dumps(PATH)}, {{ printCss: '' }})).text; }}""")
        check('html 로 저장 — 물음 표시 없이 글만', 'class="ask"' not in out and '헤지 비율을 높인다' in out, out[:200])
        page.emulate_media(media='print')
        pr = page.evaluate("(() => { const m = document.querySelector('#lec-view mark.ask'); const s = getComputedStyle(m); return [s.textDecorationLine, s.backgroundColor, getComputedStyle(m, '::after').content]; })()")
        page.emulate_media(media='screen')
        check('인쇄 — 밑줄·바탕·? 없이', pr == ['none', 'rgba(0, 0, 0, 0)', 'none'], pr)
        check('스크립트 오류 없음', not errors, errors)
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
