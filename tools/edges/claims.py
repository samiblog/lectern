"""근거 층 (D237): 주장-근거 표의 주장 칸 끝 표시(색·확인한 근거의 ✓), 상태줄 '근거 m/n' 과 상태마다 목록·터미널 글, 표시를 누르면 근거,
근거 파일이 바뀌면 다시, 인쇄·html 에서 걷음, 근거함 조각의 구분·확인이 파일에 남고 다시 읽힌다. 문서는 고치지 않는다."""
import json
import os
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-claims-'))
proj = base / 'proj'
config = base / 'config'
DOC = """# 보고서

| 주장 | 구분 | 근거 |
|---|---|---|
| 재고가 줄었다 | 사실 | [재고 메모](재고.md) |
| 값이 오른다 | 해석 | [자료](data/값.csv) |
| 수요가 이어진다 | 가정 | (출처 필요) |
| 칠레 생산이 준다 | 사실 | [없는 글](없음.md) |
| 공급이 빠듯하다 | 해석 | 업계 보고서 |

끝.
"""
BOX = """<!-- lectern-clips: read and written by Lectern, safe to edit by hand. Relative paths in a piece are relative to its source document (path=) -->
# 구리 근거

<!-- lectern-clip id=c1 path=%EC%9E%AC%EA%B3%A0.md line=3 kind=block -->
<!-- lectern-clip-text -->
거래소 재고가 줄었다.
<!-- /lectern-clip -->
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


doc = write(proj / '보고서.md', DOC)
stock = write(proj / '재고.md', '# 재고 메모\n\n거래소 재고가 줄었다.\n')
data = write(proj / 'data' / '값.csv', '월,값\n1,10\n')
box = write(proj / '.lectern' / 'clips' / '구리-근거.md', BOX)
old = time.time() - 3600
for f in (stock, data):
    os.utime(f, (old, old))
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

ST = "() => { const b = document.querySelector('#lec-st-claims'); return b && !b.hidden ? b.textContent.trim() + (b.classList.contains('warn') ? '!' : '') : null; }"
MARKS = "() => [...document.querySelectorAll('#lec-view .lec-claim')].map((m) => m.closest('td').textContent.trim() + ':' + m.className.replace('lec-claim ', ''))"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim().replace(/\\s+/g, ' ')) : null; }"

server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 900})
        errors = []
        pasted = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; m.on('term-paste', (t) => { (window.__pasted ||= []).push(t); }); })")

        def open_doc(path, kind='doc'):
            page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: {json.dumps(kind)}, path: {json.dumps(path)} }}))")
            page.wait_for_timeout(400)

        def menu(selector):
            page.click(selector)
            page.wait_for_selector('#lec-menu:not([hidden])')
            return page.evaluate(MENU)

        print('[표시와 상태줄]')
        open_doc('보고서.md')
        want = ['재고가 줄었다:cl-ok', '값이 오른다:cl-ok', '수요가 이어진다:cl-none', '칠레 생산이 준다:cl-missing', '공급이 빠듯하다:cl-text']
        check('주장 칸마다 표시 — 근거 있음·없음·없는 근거·링크 없는 근거', until(page, lambda: page.evaluate(MARKS) == want, 10000), page.evaluate(MARKS))
        check("상태줄 '근거 2/5' (다시 볼 것이 있어 색)", page.evaluate(ST) == '근거 2/5!', page.evaluate(ST))
        check('표시는 글자가 아니다 — 칸의 글은 그대로', page.evaluate("() => document.querySelector('#lec-view .lec-claim').textContent") == ''
              and page.evaluate("() => document.querySelector('#lec-view tbody td').innerText.trim()") == '재고가 줄었다')
        items = menu('#lec-st-claims')
        check('목록: 나쁜 것부터 상태마다 — 그리고 터미널·복사', items and items[0] == '근거 없음 1' and '근거 있음 2' in items and items[-2:] == ['다시 볼 주장을 터미널에 붙여 넣기', '목록 복사'], items)
        check('목록에 구분과 줄', any('수요가 이어진다' in x and '가정' in x and '7행' in x for x in items), items)
        page.locator('#lec-menu button[data-i]', has_text='다시 볼 주장을 터미널에').click()
        sent = page.evaluate('() => window.__pasted || []')
        check('터미널 글 — 다시 볼 주장 셋, 근거 있는 것은 빼고', len(sent) == 1 and sent[0].count('@보고서.md') == 3 and '「수요가 이어진다」 — 근거 없음' in sent[0] and '재고가 줄었다' not in sent[0], sent)

        print('[표시를 누르면 근거]')
        page.locator('#lec-view .lec-claim').first.click()
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        check('사실 · 근거 있음 — 재고 메모', items and items[0].startswith('사실 · 근거 있음') and any('재고 메모 — 재고.md' in x for x in items), items)
        page.locator('#lec-menu button[data-i]', has_text='재고.md').click()
        check('고르면 그 문서', until(page, lambda: page.evaluate("() => window.__S.pane?.view?.dataset.docPath") == '재고.md'))

        print('[확인한 근거 · 바뀐 근거]')
        page.evaluate("() => import('/static/js/checked.js').then((m) => m.setChecked('재고.md', true))")
        open_doc('보고서.md')
        check('확인한 근거는 ✓', until(page, lambda: page.evaluate(MARKS)[0] == '재고가 줄었다:cl-ok cl-checked', 10000), page.evaluate(MARKS))
        write(data, '월,값\n1,11\n')
        check('근거 파일이 문서보다 나중에 바뀌면 노랑', until(page, lambda: page.evaluate(MARKS)[1] == '값이 오른다:cl-newer', 10000), page.evaluate(MARKS))
        check("바뀐 근거도 '따라갈 근거' 로 센다", page.evaluate(ST) == '근거 2/5!', page.evaluate(ST))

        print('[결과물에서는 걷는다]')
        html = page.evaluate("() => import('/static/js/mdhtml.js').then((m) => m.buildMdHtml(window.__S.pane, '보고서.md', { printCss: '' })).then((r) => r.text)")
        check('html 보내기에 표시가 없다', 'class="lec-claim' not in str(html) and '재고가 줄었다' in str(html), str(html)[-300:])
        page.emulate_media(media='print')
        check('인쇄에서는 보이지 않는다', page.evaluate("() => getComputedStyle(document.querySelector('#lec-view .lec-claim')).display") == 'none')
        page.emulate_media(media='screen')
        check('문서는 그대로', doc.read_text(encoding='utf-8') == DOC)

        print('[근거함 조각의 구분과 확인]')
        open_doc('구리-근거.md', 'clips')
        page.wait_for_selector('#lec-view.clips-view .cb-card', timeout=15000)
        card = page.locator('#lec-view .cb-card').first
        check('처음은 구분 없음 · 확인 전', card.locator('.cb-type').input_value() == '' and card.locator('.cb-ok').get_attribute('aria-pressed') == 'false')
        card.locator('.cb-type').select_option('fact')
        card.locator('.cb-ok').click()
        check('누르면 ✓ 확인함', card.locator('.cb-ok').inner_text().strip() == '✓ 확인함' and card.locator('.cb-ok').get_attribute('aria-pressed') == 'true')
        today = page.evaluate("() => new Date().toLocaleDateString('sv-SE')")
        check('파일의 조각 머리 줄에 type=fact ok=날짜', until(page, lambda: f'type=fact ok={today} -->' in box.read_text(encoding='utf-8'), 10000), box.read_text(encoding='utf-8'))
        check('조각의 글은 그대로', '거래소 재고가 줄었다.\n<!-- /lectern-clip -->' in box.read_text(encoding='utf-8'))
        write(box, box.read_text(encoding='utf-8').replace('type=fact', 'type=assume'))
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")   # 밖에서 고친 근거함은 창으로 돌아올 때 다시 읽는다
        check('손으로 고치면 다시 읽는다', until(page, lambda: page.locator('#lec-view .cb-card .cb-type').first.input_value() == 'assume', 10000))
        page.locator('#lec-view .cb-card .cb-ok').first.click()
        check('다시 누르면 걷는다', until(page, lambda: ' ok=' not in box.read_text(encoding='utf-8') and 'type=assume' in box.read_text(encoding='utf-8'), 10000), box.read_text(encoding='utf-8'))
        check('스크립트 오류 없음', not errors, errors)
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
