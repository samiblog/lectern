"""확인 (D236): 상태줄 '확인 전' → 확인함으로 (.lectern/checked.md 에 한 줄), 물음·형광펜만 달면 그대로, 내용이 바뀌면 '확인 뒤 바뀜',
다시 확인·걷기, 리서치 지도 막대의 '확인 m/n · 물음 k' 와 그 목록, 누르기 전에는 아무 파일도 쓰지 않는다."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-checked-'))
proj = base / 'proj'
config = base / 'config'
MAP = """---
lectern: research
question: 구리 값은 오를까?
---

# 구리 리서치

## 하위 질문
- Q1 재고 — [재고 메모](재고.md)
- Q2 수요 — [수요 메모](수요.md), [자료](data/값.csv)

## 답
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


STOCK = '# 재고 메모\n\n거래소 재고가 줄었다. <mark class="ask">지정 창고</mark> 가 무엇인지 모른다.\n'
write(proj / '지도.md', MAP)
stock = write(proj / '재고.md', STOCK)
write(proj / '수요.md', '# 수요 메모\n\n중국 수요가 늘었다.\n')
write(proj / 'data' / '값.csv', '월,값\n1,10\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
record = proj / '.lectern' / 'checked.md'

ST = "() => { const b = document.querySelector('#lec-st-checked'); return b && !b.hidden ? b.textContent.trim() + '|' + b.dataset.state : null; }"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim()) : null; }"
FOLLOW = "() => { const b = window.__S?.pane?.scroller?.querySelector(':scope > .rs-bar .rs-follow'); return b ? b.textContent.trim() : null; }"

server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        def open_doc(path):
            page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
            until(page, lambda: page.evaluate(f"() => window.__S.pane?.view?.dataset.docPath === {json.dumps(path)}"), 10000)
            page.wait_for_timeout(300)

        def menu(selector):
            page.click(selector)
            page.wait_for_selector('#lec-menu:not([hidden])')
            return page.evaluate(MENU)

        def pick(text):
            page.locator('#lec-menu button[data-i]', has_text=text).first.click()

        print('[상태줄 — 확인 전]')
        open_doc('재고.md')
        check("md 문서면 상태줄에 '확인 전'", until(page, lambda: page.evaluate(ST) == '확인 전|none'), page.evaluate(ST))
        check('보기만 해서는 아무것도 쓰지 않는다', not (proj / '.lectern').exists())
        items = menu('#lec-st-checked')
        check('메뉴: 확인 전 · 남은 물음 · 확인함으로', items == ['확인 전', '풀이가 없는 물음 1곳이 남아 있습니다', '확인함으로'], items)
        pick('확인함으로')
        check("누르면 '✓ 확인함'", until(page, lambda: page.evaluate(ST) == '✓ 확인함|ok'), page.evaluate(ST))
        text = record.read_text(encoding='utf-8') if record.exists() else ''
        check('.lectern/checked.md 에 그 문서 한 줄 (날짜 · 지문 · 링크)', text.startswith('# 확인한 문서') and text.count('- 20') == 1 and '[재고.md](<재고.md>)' in text, text)

        print('[바뀜]')
        write(stock, STOCK.replace('거래소 재고가', '<mark>거래소 재고</mark>가'))
        page.wait_for_timeout(1500)
        check('형광펜·물음만 달면 그대로 확인함', page.evaluate(ST) == '✓ 확인함|ok', page.evaluate(ST))
        write(stock, STOCK.replace('줄었다', '크게 줄었다'))
        check("내용이 바뀌면 '확인 뒤 바뀜'", until(page, lambda: page.evaluate(ST) == '확인 뒤 바뀜|changed', 10000), page.evaluate(ST))
        items = menu('#lec-st-checked')
        check('메뉴: 다시 확인함으로 · 걷기', items and items[-2:] == ['다시 확인함으로', '확인 표시 걷기'], items)
        pick('다시 확인함으로')
        check('다시 확인 — 그 줄을 새로', until(page, lambda: page.evaluate(ST) == '✓ 확인함|ok') and record.read_text(encoding='utf-8').count('[재고.md]') == 1, record.read_text(encoding='utf-8'))

        print('[리서치 지도 막대]')
        open_doc('지도.md')
        check("막대에 '확인 1/2 · 물음 1' (연결된 md 문서 둘 — 자료는 세지 않는다)", until(page, lambda: page.evaluate(FOLLOW) == '확인 1/2 · 물음 1', 10000), page.evaluate(FOLLOW))
        items = menu('.rs-bar:visible .rs-follow')
        check('누르면 연결된 문서마다 확인과 물음', items and items[0] == '연결된 문서 2개' and any('재고.md' in x and '✓ 확인함' in x and '물음 1' in x for x in items)
              and any('수요.md' in x and '확인 전' in x for x in items), items)
        pick('수요.md')
        check('목록을 누르면 그 문서로', until(page, lambda: page.evaluate("() => window.__S.pane?.view?.dataset.docPath") == '수요.md'))

        print('[걷기]')
        open_doc('재고.md')
        until(page, lambda: page.evaluate(ST) == '✓ 확인함|ok')
        menu('#lec-st-checked')
        pick('확인 표시 걷기')
        check("걷으면 '확인 전' — 그 줄만 지운다", until(page, lambda: page.evaluate(ST) == '확인 전|none') and '[재고.md]' not in record.read_text(encoding='utf-8')
              and record.read_text(encoding='utf-8').startswith('# 확인한 문서'), record.read_text(encoding='utf-8'))
        check('문서는 그대로', stock.read_text(encoding='utf-8') == STOCK.replace('줄었다', '크게 줄었다'))
        check('스크립트 오류 없음', not errors, errors)
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
