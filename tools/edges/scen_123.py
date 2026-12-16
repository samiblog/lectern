"""0.123.0 사람 시나리오 — 연구원의 이틀: AI 가 넓힌 리서치를 사람이 따라잡는다 (물음 D235 · 확인 D236). Claude Code 가 하는 일은 파일로 흉내 낸다.

첫날
1. 리서치 지도에서 시작한다 — 막대의 '확인 0/2', 누르면 연결된 문서마다 '확인 전', 골라서 재고 메모로.
2. 모르는 말에 ? — 두 번 눌러 고른 낱말에 ?, 다른 낱말은 우클릭 '물음 표시'. 그 자리만 바뀐다. 상태줄 '물음 2', 확인 메뉴는 남은 물음을 알린다.
3. Claude 에 묻는다 — 상태줄에서 이 문서의 물음을 터미널에. Claude 가 풀이.md 에 하나를 쓰면 ✓ 와 '물음 2 · 풀이 1'.
4. 풀이를 읽는다 — 고른 물음의 우클릭 '풀이 보기' 로 그 절, Alt+← 로 돌아온다. 나머지 풀이도 오면 '풀이 2'.
5. 납득했으면 — 풀린 물음 지우기(문서는 처음 그대로), 확인함으로 (.lectern/checked.md 에 한 줄).
6. 수요 메모(Windows 의 Claude 가 쓴 BOM·CRLF) — Ctrl+P 로 열어 ? (BOM·CRLF 그대로), 물음이 남은 채 확인함으로.
7. 지도로 돌아오면 '확인 2/2 · 물음 1'.
이튿날
8. Claude 가 밤사이 재고 메모를 고쳤다 — 지도 막대 '확인 1/2', 목록에 '확인 뒤 바뀜', 열어 읽고 다시 확인함으로 (줄은 하나 그대로).
9. 사이드바 '작업' › 물음 — 프로젝트의 물음 모두 Claude 에 (풀이가 없는 것만). 풀이가 오면 ✓, 그 줄의 우클릭으로 지운다 (BOM·CRLF 그대로).
10. 물음 표시만 걷어도 확인은 그대로. 사람이 checked.md 에 적은 메모 줄은 Lectern 이 고쳐 써도 남는다. 확인 표시 걷기는 그 문서의 줄만."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen123-'))
proj = base / '원자재'
config = base / 'config'
MAP = """---
lectern: research
question: 구리 값은 내년에도 오를까?
---

# 구리 리서치

## 하위 질문
- Q1 재고는 줄고 있나 — [재고 메모](../조사/재고-메모.md)
- Q2 수요는 이어지나 — [수요 메모](../조사/수요-메모.md)

## 답
"""
STOCK = """# 재고 메모

LME 재고가 석 달째 줄었다. 시장은 콘탱고 상태에서 백워데이션 상태로 돌아섰다.

- 지정 창고 밖의 재고는 잡히지 않는다.
- 중국 보세 창고 재고도 줄었다.
"""
DEMAND = '﻿# 수요 메모\r\n\r\n중국의 전력망 투자가 수요를 받친다.\r\n\r\n전기차 보급은 더디다.\r\n'


def write(path: Path, text: str, newline='\n') -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline=newline)
    return path


mapf = write(proj / '리서치' / '구리-지도.md', MAP)
stock = write(proj / '조사' / '재고-메모.md', STOCK)
demand = proj / '조사' / '수요-메모.md'
demand.write_bytes(DEMAND.encode('utf-8'))
explain = proj / '풀이.md'
record = proj / '.lectern' / 'checked.md'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

WORD_AT = """([sel, word]) => { const el = [...document.querySelectorAll(sel)].find((x) => x.textContent.includes(word));
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const at = n.data.indexOf(word); if (at < 0) continue; const r = document.createRange(); r.setStart(n, at); r.setEnd(n, at + word.length);
    const b = r.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; } return null; }"""
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim().replace(/\\s+/g, ' ')) : null; }"
ASK = "() => { const b = document.querySelector('#lec-st-ask'); return b && !b.hidden ? b.textContent.trim() : null; }"
CHECK = "() => { const b = document.querySelector('#lec-st-checked'); return b && !b.hidden ? b.textContent.trim() : null; }"
SHOWN = "() => [...document.querySelectorAll('#lec-view mark.ask')].map((m) => (m.classList.contains('solved') ? '✓' : '?') + m.textContent)"
FOLLOW = "() => { const b = [...document.querySelectorAll('.rs-bar .rs-follow')].find((x) => x.offsetParent); return b ? b.textContent.trim() : null; }"
DOC = "() => import('/static/js/store.js').then(({ S }) => S.pane?.view?.dataset.docPath || null)"
HERE = "() => import('/static/js/store.js').then(({ S }) => S.pane?.here && `${S.pane.here.path}#${S.pane.here.line}`)"

server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('dialog', lambda d: d.accept())   # '풀린 물음 지우기…' 의 확인 창
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")

        def at_doc(path, ms=10000):
            return until(page, lambda: page.evaluate(DOC) == path, ms)

        def menu(selector, button='left'):
            page.locator(selector).first.click(button=button)
            page.wait_for_selector('#lec-menu:not([hidden])')
            return page.evaluate(MENU)

        def pick(text):
            page.locator('#lec-menu button[data-i]', has_text=text).first.click()
            page.wait_for_timeout(200)

        def word(w, sel='#lec-view p'):
            page.keyboard.press('Escape')
            page.keyboard.press('Escape')
            xy = page.evaluate(WORD_AT, [sel, w])
            page.mouse.dblclick(*xy)
            page.wait_for_timeout(350)
            return xy

        def pasted():
            return until(page, lambda: page.evaluate('window.__pasted.at(-1)'))

        def quick(name, path):
            page.keyboard.press('Escape')
            page.keyboard.press('Control+p')
            page.wait_for_selector('#lec-palette:not([hidden])', timeout=5000)
            page.keyboard.type(name)
            page.wait_for_timeout(400)
            page.keyboard.press('Enter')
            return at_doc(path)

        print('[첫날 1. 리서치 지도에서 시작]')
        row = page.locator('#lec-tree .row.file[data-doc="리서치/구리-지도.md"]')
        if not row.is_visible():
            page.locator('#lec-tree .row[data-dir="리서치"]').click()   # 접힌 폴더를 편다
        row.click()
        at_doc('리서치/구리-지도.md')
        expect(page, "지도 막대 '확인 0/2' — 연결된 md 문서 둘", lambda: page.evaluate(FOLLOW) == '확인 0/2', lambda: page.evaluate(FOLLOW), ms=10000)
        items = menu('.rs-bar .rs-follow >> visible=true')
        check('누르면 연결된 문서마다 확인 전', items and items[0] == '연결된 문서 2개' and sum('확인 전' in x for x in items) == 2, items)
        pick('조사/재고-메모.md')
        check('골라서 재고 메모로', at_doc('조사/재고-메모.md'))
        expect(page, "상태줄 '확인 전'", lambda: page.evaluate(CHECK) == '확인 전', lambda: page.evaluate(CHECK))
        check('읽기만 해서는 아무 파일도 쓰지 않는다', not (proj / '.lectern').exists() and stock.read_text(encoding='utf-8') == STOCK)

        print('[2. 모르는 말에 ?]')
        word('콘탱고')
        page.keyboard.press('Shift+Slash')
        expect(page, '두 번 눌러 고른 낱말에 ? — 그 자리만', lambda: stock.read_text(encoding='utf-8') == STOCK.replace('콘탱고 상태', '<mark class="ask">콘탱고</mark> 상태'), lambda: stock.read_text(encoding='utf-8'))
        xy = word('백워데이션')
        page.mouse.click(*xy, button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        pick('물음 표시')
        expect(page, "다른 낱말은 우클릭 '물음 표시'", lambda: '<mark class="ask">백워데이션</mark> 상태로' in stock.read_text(encoding='utf-8'), lambda: stock.read_text(encoding='utf-8'))
        expect(page, "상태줄 '물음 2'", lambda: page.evaluate(ASK) == '물음 2', lambda: page.evaluate(ASK))
        check('화면에 ? 둘', page.evaluate(SHOWN) == ['?콘탱고', '?백워데이션'], page.evaluate(SHOWN))
        items = menu('#lec-st-checked')
        check('확인 메뉴는 남은 물음을 알린다', items and '풀이가 없는 물음 2곳이 남아 있습니다' in items and '확인함으로' in items, items)
        page.keyboard.press('Escape')

        print('[3. Claude 에 묻는다]')
        items = menu('#lec-st-ask')
        check('물음 메뉴 — 이 문서의 물음 둘과 보내기', items and items[:3] == ['이 문서의 물음', '? 콘탱고3행', '? 백워데이션3행'] and any(x.startswith('이 문서의 물음을') for x in items), items)
        pick('이 문서의 물음을')
        sent = pasted()
        check('터미널 글 — 두 물음과 풀이 파일', bool(sent) and '@조사/재고-메모.md 3행 「콘탱고」' in sent and '「백워데이션」' in sent and '풀이.md' in sent, sent)
        write(explain, '# 풀이\n\n## 콘탱고\n\n> 물음: 「콘탱고」 — [재고-메모.md 3행](조사/재고-메모.md)\n\n먼 달 선물이 가까운 달보다 비싼 상태다. 재고가 넉넉할 때 흔하다.\n')
        expect(page, 'Claude 가 하나를 풀면 ✓', lambda: page.evaluate(SHOWN) == ['✓콘탱고', '?백워데이션'], lambda: page.evaluate(SHOWN), ms=10000)
        expect(page, "상태줄 '물음 2 · 풀이 1'", lambda: page.evaluate(ASK) == '물음 2 · 풀이 1', lambda: page.evaluate(ASK))

        print('[4. 풀이를 읽는다]')
        xy = word('콘탱고')
        page.mouse.click(*xy, button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        check("풀린 물음의 우클릭 — '풀이 보기' (물음 표시가 아니라)", items and '풀이 보기' in items and '이 물음 지우기' in items and '이 물음을 Claude 에' not in items, items)
        pick('풀이 보기')
        expect(page, '풀이 문서의 그 절', lambda: page.evaluate(HERE) == '풀이.md#3', lambda: page.evaluate(HERE))
        page.keyboard.press('Alt+ArrowLeft')
        check('Alt+← 로 메모에 돌아온다', at_doc('조사/재고-메모.md'))
        write(explain, explain.read_text(encoding='utf-8') + '\n## 백워데이션\n\n> 물음: 「백워데이션」 — [재고-메모.md 3행](조사/재고-메모.md)\n\n가까운 달이 더 비싼 상태 — 지금 물건이 모자란다는 신호다.\n')
        expect(page, "나머지 풀이도 오면 '풀이 2'", lambda: page.evaluate(ASK) == '물음 2 · 풀이 2', lambda: page.evaluate(ASK), ms=10000)

        print('[5. 납득했으면 — 지우고 확인]')
        menu('#lec-st-ask')
        pick('풀린 물음 지우기')
        expect(page, '풀린 물음 지우기 — 문서는 처음 그대로', lambda: stock.read_text(encoding='utf-8') == STOCK, lambda: stock.read_text(encoding='utf-8'))
        expect(page, '상태줄의 물음이 사라진다', lambda: page.evaluate(ASK) is None, lambda: page.evaluate(ASK))
        menu('#lec-st-checked')
        pick('확인함으로')
        expect(page, "'✓ 확인함'", lambda: page.evaluate(CHECK) == '✓ 확인함', lambda: page.evaluate(CHECK))
        text = record.read_text(encoding='utf-8') if record.exists() else ''
        check('.lectern/checked.md 에 그 문서 한 줄', text.count('\n- 20') == 1 and '[조사/재고-메모.md](<조사/재고-메모.md>)' in text, text)
        check('풀이 문서는 Lectern 이 쓰지 않는다', '먼 달 선물' in explain.read_text(encoding='utf-8') and explain.read_text(encoding='utf-8').count('## ') == 2)

        print('[6. 수요 메모 — BOM·CRLF]')
        check('Ctrl+P 로 연다', quick('수요', '조사/수요-메모.md'))
        word('전력망')
        page.keyboard.press('Shift+Slash')
        want = DEMAND.replace('중국의 전력망 투자', '중국의 <mark class="ask">전력망</mark> 투자').encode('utf-8')
        expect(page, '? — BOM·CRLF 그대로, 그 낱말만', lambda: demand.read_bytes() == want, lambda: demand.read_bytes()[:80])
        menu('#lec-st-checked')
        pick('확인함으로')
        expect(page, '물음이 남아도 확인함으로 할 수 있다', lambda: page.evaluate(CHECK) == '✓ 확인함', lambda: page.evaluate(CHECK))
        check('기록은 두 줄', record.read_text(encoding='utf-8').count('\n- 20') == 2, record.read_text(encoding='utf-8'))

        print('[7. 지도로 돌아온다]')
        check('Ctrl+P 로 지도', quick('구리-지도', '리서치/구리-지도.md'))
        expect(page, "막대 '확인 2/2 · 물음 1'", lambda: page.evaluate(FOLLOW) == '확인 2/2 · 물음 1', lambda: page.evaluate(FOLLOW), ms=10000)

        print('[이튿날 8. 밤사이 Claude 가 재고 메모를 고쳤다]')
        write(stock, STOCK.replace('- 중국 보세 창고 재고도 줄었다.\n', '- 중국 보세 창고 재고도 줄었다.\n- 3월에는 칠레 수출이 늘어 감소 폭이 줄었다.\n'))
        expect(page, "막대 '확인 1/2 · 물음 1'", lambda: page.evaluate(FOLLOW) == '확인 1/2 · 물음 1', lambda: page.evaluate(FOLLOW), ms=10000)
        items = menu('.rs-bar .rs-follow >> visible=true')
        check("목록에 '확인 뒤 바뀜'", items and any('조사/재고-메모.md' in x and '확인 뒤 바뀜' in x for x in items) and any('조사/수요-메모.md' in x and '✓ 확인함 · 물음 1' in x for x in items), items)
        pick('조사/재고-메모.md')
        at_doc('조사/재고-메모.md')
        expect(page, "상태줄 '확인 뒤 바뀜'", lambda: page.evaluate(CHECK) == '확인 뒤 바뀜', lambda: page.evaluate(CHECK))
        menu('#lec-st-checked')
        pick('다시 확인함으로')
        expect(page, '다시 확인 — 줄은 하나 그대로', lambda: page.evaluate(CHECK) == '✓ 확인함' and record.read_text(encoding='utf-8').count('[조사/재고-메모.md]') == 1, lambda: record.read_text(encoding='utf-8'))

        print("[9. 사이드바 '작업' › 물음 — 프로젝트의 물음 모두]")
        page.click('#lec-work-head')
        page.click('#lec-work .kind-head[data-kind="asks"]')
        expect(page, '물음 목록 — 수요 메모의 물음 하나', lambda: page.evaluate("() => [...document.querySelectorAll('#lec-work-list .row.item')].map((r) => r.dataset.itemDoc + ':' + r.querySelector('.label').textContent)") == ['조사/수요-메모.md:전력망'], ms=10000)
        page.evaluate('window.__pasted.length = 0')
        menu('#lec-work-list .row[data-doc="조사/수요-메모.md"]', button='right')
        pick('프로젝트의 물음 모두')
        sent = pasted()
        check('풀이가 없는 것만 — 지운 물음은 없다', bool(sent) and '「전력망」' in sent and '콘탱고' not in sent, sent)
        write(explain, explain.read_text(encoding='utf-8') + '\n## 전력망\n\n> 물음: 「전력망」 — [수요-메모.md 3행](조사/수요-메모.md)\n\n발전소에서 집까지 전기를 보내는 선과 변전 설비. 구리가 많이 든다.\n')
        expect(page, '풀이가 오면 사이드바의 물음에 ✓', lambda: page.evaluate("() => [...document.querySelectorAll('#lec-work-list .row.item .swatch')].map((s) => s.textContent)") == ['✓'], ms=10000)
        items = menu('#lec-work-list .row.item', button='right')
        check('그 줄의 우클릭 — 그 자리로·풀이 보기·지우기', items and items[1:4] == ['그 자리로 가기', '풀이 보기', '이 물음 지우기'], items)
        pick('이 물음 지우기')
        expect(page, '지우면 BOM·CRLF 그대로 처음 글', lambda: demand.read_bytes() == DEMAND.encode('utf-8'), lambda: demand.read_bytes()[:80])

        print('[10. 확인 기록]')
        quick('수요', '조사/수요-메모.md')
        expect(page, '물음 표시만 걷어도 확인은 그대로', lambda: page.evaluate(CHECK) == '✓ 확인함', lambda: page.evaluate(CHECK))
        write(record, record.read_text(encoding='utf-8') + '\n메모: 수요는 다음 주 회의 뒤에 다시 본다.\n')
        menu('#lec-st-checked')
        pick('확인 표시 걷기')
        expect(page, "걷으면 '확인 전'", lambda: page.evaluate(CHECK) == '확인 전', lambda: page.evaluate(CHECK))
        text = record.read_text(encoding='utf-8')
        check('그 문서의 줄만 걷고 사람이 적은 메모는 남는다', '[조사/수요-메모.md]' not in text and '[조사/재고-메모.md]' in text and '메모: 수요는 다음 주 회의 뒤에 다시 본다.' in text, text)
        quick('구리-지도', '리서치/구리-지도.md')
        expect(page, "지도 막대 '확인 1/2'", lambda: page.evaluate(FOLLOW) == '확인 1/2', lambda: page.evaluate(FOLLOW), ms=10000)
        check('지도는 그대로', mapf.read_text(encoding='utf-8') == MAP)
        check('스크립트 오류 없음', not errors, errors)
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
