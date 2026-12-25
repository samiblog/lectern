"""0.146.0 사람 시나리오 둘 — 보기 전용 화면을 거칠게 쓰는 사람과 깔끔하지 않은 폴더 (D269).
회의실의 큰 화면에 띄워 두고 여럿이 만지는 하루: 아무 데나 누르고, 아무 키나 치고, 온갖 파일의 링크를 따라간다.

1. 문서가 하나도 없는 폴더, 문서가 아주 많은 폴더로 연다.
2. 표시가 많은 문서: 물음·주장과 근거 표·할 일·리서치 지도·깨진 머리 설정·넓은 표·긴 제목.
3. 온갖 링크: 없는 문서, 폴더, 프로젝트 밖, 코드의 줄, 엑셀, PDF, 그림, 숨긴 파일, 슬라이드의 장.
4. 아무 키나 300번, 보이는 것을 모두 한 번씩 누른다 — 파일도 설정도 바뀌지 않고, 쓰는 요청이 나가지 않는다.
5. 그 뒤에도 문서를 골라 읽을 수 있다.
6. 슬라이드를 발표하고 끝낸다.
7. 영어 화면, 태블릿의 중간 폭, 어두운 스타일.
8. 인쇄하면 막대가 찍히지 않는다."""
import json
import random
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, access_jwt, check, expect, fails, report, serve_remote, stop

USER = 'me@example.com'
base = Path(tempfile.mkdtemp(prefix='lec-s146b-'))
roots, config = base / 'roots', base / 'config'
proj, empty = roots / '회의', roots / '빈 폴더'
(proj / '많은 글').mkdir(parents=True)
(proj / '.lectern' / 'clips').mkdir(parents=True)
empty.mkdir()
for i in range(300):
    (proj / '많은 글' / f'기록 {i:03d}.md').write_text(f'# 기록 {i}\n\n글 {i}\n', encoding='utf-8')
(proj / '.lectern' / 'notes.md').write_text('# 메모\n\n비공개 메모\n', encoding='utf-8')
(proj / '회의 자료.md').write_text("""---
부제: "따옴표: 와 쌍점"
작성: [깨진
---
# 회의 자료 — 아주 길어서 한 줄에 들어가지 않는 제목이고 막대에서는 말줄임으로 보여야 하는 제목이다 그리고 더 길다

==중요한 말== 과 <!-- ask: 이 말의 뜻은? -->물음<!-- /ask --> 이 있다. `셈.py:3` 도 본다.

- [ ] 첫 할 일
- [x] 끝난 일

[없는 문서](없는.md) · [폴더](많은%20글/) · [밖](../../밖.md) · [코드](셈.py#L3) · [엑셀](표.xlsx) · [그림](점.png) · [숨긴 것](.lectern/notes.md) · [둘째 장](발표.md#2) · [인터넷](https://example.com/a)
· [스크립트](javascript:alert(1)) · [메일](mailto:a@example.com) · [기록](많은%20글/기록%20001.md) · [PDF](문서.pdf)

| 주장 | 근거 |
|---|---|
| 수요가 늘었다 | [기록](많은%20글/기록%20002.md) |

| 하나 | 둘 | 셋 | 넷 | 다섯 | 여섯 | 일곱 | 여덟 | 아홉 | 열 |
|---|---|---|---|---|---|---|---|---|---|
| 아주 긴 칸의 글이 들어 있다 | 아주 긴 칸의 글이 들어 있다 | 아주 긴 칸의 글이 들어 있다 | 아주 긴 칸의 글이 들어 있다 | 아주 긴 칸의 글이 들어 있다 | 1 | 2 | 3 | 4 | 5 |

```mermaid
flowchart LR
  A[수집] --> B[정리] --> C[보고]
```

```vega-lite
{"data": {"values": [{"x": 1, "y": 2}, {"x": 2, "y": 3}]}, "mark": "line", "encoding": {"x": {"field": "x", "type": "quantitative"}, "y": {"field": "y", "type": "quantitative"}}}
```

<!-- box -->
**박스 1. 상자**

상자의 글.
<!-- /box -->
""", encoding='utf-8')
(proj / '지도.md').write_text('---\nlectern: research\nquestion: 수요는 늘었나?\n---\n# 수요 리서치\n\n## 답\n\n- [회의 자료](회의%20자료.md)\n\n## 빈 곳\n\n- 2025년 자료\n', encoding='utf-8')
(proj / '발표.md').write_text('---\nmarp: true\n---\n# 표지\n\n---\n\n## 둘째 장\n\n- 하나\n\n---\n\n## 셋째 장\n\n- 둘\n', encoding='utf-8')
(proj / '셈.py').write_text('import os\n\nprint(1)\n', encoding='utf-8')
import base64
(proj / '점.png').write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='))
with zipfile.ZipFile(proj / '표.xlsx', 'w') as z:
    z.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
    z.writestr('xl/workbook.xml', '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="값" sheetId="1" r:id="r1"/></sheets></workbook>')
    z.writestr('xl/_rels/workbook.xml.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="x/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
    z.writestr('xl/worksheets/sheet1.xml', '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1"><v>7</v></c></row></sheetData></worksheet>')
pdf = next((ROOT / 'samples').rglob('*.pdf'), None) or next((ROOT / 'tests').rglob('*.pdf'), None)
if pdf:
    (proj / '문서.pdf').write_bytes(pdf.read_bytes())
(base / '밖.md').write_text('# 밖의 글\n', encoding='utf-8')
settings = {'remote_host': 'lectern.example.com', 'remote_users': [USER], 'remote_roots': [str(roots)], 'remote_terminal': True, 'ai_setup_seen': True}
server, url, port = serve_remote(empty, config, settings)
files = {q: q.read_bytes() for q in roots.rglob('*') if q.is_file()}

TITLE = "() => document.querySelector('#lec-viewbar .vb-title')?.textContent"
SHOWN = "(sel) => { const el = document.querySelector(sel); return !!el && el.getClientRects().length > 0; }"
ST = "import('/static/js/store.js')"
VIEW = f"async () => {{ const s = (await {ST}).S; return [s.view?.type, s.view?.path, s.tab?.panes.length]; }}"
OPENED = ['.lec-editor', '.lec-line-edit', '#lec-put', '#lec-term', '.lec-docmap', '#lec-toolbar', '#lec-tabbar', '#lec-notes', '#lec-status', '#lec-settings', '#lec-palette']


def new(b, box, **kw):
    ctx = b.new_context(**({'viewport': {'width': 1280, 'height': 800}} | kw), extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
    page = ctx.new_page()
    page.set_default_timeout(8000)
    page.on('request', lambda r: box['asked'].append((r.method, r.url.replace(url, '/'))))
    page.on('response', lambda r: box['refused'].append((r.request.method, r.url.replace(url, '/'))) if r.status == 403 else None)
    page.on('pageerror', lambda e: box['errors'].append(str(e)))
    page.on('dialog', lambda d: (box['errors'].append('대화상자 ' + d.message), d.dismiss()))
    return ctx, page


def back_to(page):
    page.evaluate(f"async () => {{ (await {ST}).emit('open', {{ type: 'doc', path: '회의 자료.md' }}); }}")
    page.wait_for_function("() => document.querySelector('.vb-title').textContent.startsWith('회의 자료')")


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        box = {'asked': [], 'refused': [], 'errors': []}
        ctx, page = new(b, box)
        print('[1. 빈 폴더와 큰 폴더]')
        page.goto(url + 'view')
        page.wait_for_selector('#lec-viewbar')
        expect(page, '빈 폴더 — 문서가 없다고 보인다', lambda: '문서' in page.inner_text('#lec-view') and page.evaluate(TITLE) == '빈 폴더', lambda: [page.evaluate(TITLE), page.inner_text('#lec-view')[:80]])
        for act in ('list', 'list', 'toc', 'toc', 'find', 'size'):
            page.click(f'[data-act="{act}"]')
        page.keyboard.press('Escape')
        check('빈 폴더에서 단추를 눌러도 오류가 없다', not box['errors'], box['errors'])
        page.evaluate("() => fetch('/api/state')")   # 토큰 없는 요청은 막힌다 (아래에서 뺀다)
        time.sleep(0.2)
        box['refused'].clear()
        import urllib.request
        token = page.evaluate("async (u) => { const h = await (await fetch('/')).text(); return h.match(/lec-token\" content=\"([^\"]*)/)[1]; }", url)
        req = urllib.request.Request(url + 'api/open', data=json.dumps({'path': str(proj)}).encode(), method='POST', headers={
            'Cf-Access-Jwt-Assertion': access_jwt(USER), 'Content-Type': 'application/json', 'X-Token': token, 'Origin': 'https://lectern.example.com'})
        print('  다른 화면이 폴더를 엶:', urllib.request.urlopen(req, timeout=10).status)
        time.sleep(3)
        check('보던 폴더를 지킨다', page.evaluate(TITLE) == '빈 폴더', page.evaluate(TITLE))
        page.click('[data-act="more"]')
        page.locator('#lec-menu button', has_text='회의').click()
        expect(page, '큰 폴더로', lambda: page.evaluate(TITLE) == '회의', lambda: page.evaluate(TITLE))
        if not page.evaluate(SHOWN, '#lec-sidebar'):
            page.click('[data-act="list"]')
        page.fill('#lec-filter', '기록 27')
        expect(page, '거르기', lambda: page.locator('#lec-tree .row.file').count() == 13, lambda: page.locator('#lec-tree .row.file').count())
        page.keyboard.press('ArrowDown')
        page.keyboard.press('Enter')
        expect(page, '거른 목록에서 Enter 로 연다', lambda: page.evaluate(TITLE).startswith('기록 27'), lambda: page.evaluate(TITLE))
        page.fill('#lec-filter', '')

        print('[2. 표시가 많은 문서]')
        page.locator('#lec-tree [data-doc="회의 자료.md"]').click()
        expect(page, '열린다', lambda: page.evaluate(TITLE).startswith('회의 자료'))
        page.wait_for_selector('#lec-view svg')
        page.set_viewport_size({'width': 780, 'height': 800})
        time.sleep(0.2)
        r = page.evaluate("() => { const t = document.querySelector('.vb-title'); const bar = document.querySelector('#lec-viewbar'); return [t.scrollWidth > t.clientWidth, bar.scrollWidth <= bar.clientWidth, document.documentElement.scrollWidth <= innerWidth]; }")
        check('긴 제목은 막대 안에서 줄인다', r == [True, True, True], r)
        page.set_viewport_size({'width': 1280, 'height': 800})
        page.locator('#lec-view svg').first.click()
        expect(page, '그림을 누르면 크게', lambda: page.evaluate(SHOWN, '#lec-lightbox'))
        page.go_back()
        time.sleep(0.3)
        check('뒤로 누르면 그림만 닫힌다', not page.evaluate(SHOWN, '#lec-lightbox') and page.evaluate(TITLE).startswith('회의 자료'), page.evaluate(TITLE))
        page.locator('#lec-view svg').first.click()
        page.wait_for_selector('#lec-lightbox:not([hidden])')
        page.keyboard.press('Escape')
        expect(page, 'Esc 로도', lambda: not page.evaluate(SHOWN, '#lec-lightbox'))
        page.locator('#lec-tree [data-doc="지도.md"]').click()
        expect(page, '리서치 지도도 글로 읽는다', lambda: page.evaluate(TITLE) == '수요 리서치' and not page.evaluate(SHOWN, '.rs-bar'))
        page.click('#lec-view a:has-text("회의 자료")')
        expect(page, '지도의 링크로', lambda: page.evaluate(TITLE).startswith('회의 자료'))

        print('[3. 온갖 링크]')
        for name, want in [('없는 문서', '없는.md'), ('폴더', None), ('코드', '셈.py'), ('엑셀', '표.xlsx'), ('둘째 장', '발표.md'), ('기록', '많은 글/기록 001.md')] + ([('PDF', '문서.pdf')] if pdf else []):
            back_to(page)
            page.locator('#lec-view a', has_text=name).first.click()
            time.sleep(0.5)
            v = page.evaluate(VIEW)
            check(f'{name} 링크', (v[1] == want or (want is None and v[1] in ('많은 글', '회의 자료.md'))) and v[2] == 1, v)
        for name in ('밖', '숨긴 것', '스크립트', '메일', '그림'):
            back_to(page)
            pages = len(ctx.pages)
            link = page.locator('#lec-view a', has_text=name)
            if link.count():
                try:
                    link.first.click(timeout=1500, no_wait_after=True)
                except Exception:
                    pass
            time.sleep(0.4)
            v = page.evaluate(VIEW)
            check(f'{name} 링크 — 안의 글이 보이지 않는다', '비공개 메모' not in page.inner_text('#lec-view') and '밖의 글' not in page.inner_text('#lec-view') and page.url.startswith(url), v)
            for extra in ctx.pages[pages:]:
                extra.close()
        back_to(page)
        check('본문 속 경로 표기도 링크', page.locator('#lec-view a:has-text("셈.py:3")').count() == 1)

        print('[4. 아무 키나, 아무 데나]')
        box['asked'].clear()
        rnd = random.Random(146)
        keys = ['Enter', 'Shift+Enter', 'Delete', 'Backspace', 'Tab', 'Shift+Tab', 'F2', 'F6', 'F7', 'Insert', 'Escape', 'Home', 'End', 'PageDown', 'ArrowDown', 'ArrowUp', 'Shift+ArrowRight', 'Shift+ArrowLeft', 'Shift+ArrowDown',
                'Alt+ArrowUp', 'Alt+ArrowDown', 'Alt+Shift+ArrowRight', 'Alt+g', 'Alt+o', 'Control+Enter', 'Control+Space', 'Control+s', 'Control+x', 'Control+v', 'Control+z', 'Control+y', 'Control+m', 'Control+e',
                'Control+d', 'Control+h', 'Control+b', 'Control+g', 'Control+Shift+p', 'Control+Shift+e', 'Control+Shift+f', 'Control+,', 'Control+`', 'Control+\\', 'Shift+F1', ' ', '/', '?', *'abcdefghijklmnopqrstuvwxyz0123456789']
        page.locator('#lec-view p').first.click()
        for _ in range(300):
            page.keyboard.press(rnd.choice(keys))
        time.sleep(0.6)
        seen = [s for s in OPENED if page.evaluate(SHOWN, s)]
        check('키 300번 뒤에도 고치는 자리가 열리지 않았다', not seen, seen)
        page.keyboard.press('Escape')
        back_to(page)
        n = page.evaluate("""async () => { let n = 0; const wait = (ms) => new Promise((r) => setTimeout(r, ms));
          const all = [...document.querySelectorAll('#lec-view *, #lec-viewfoot *')].filter((el) => el.getClientRects().length && !el.closest('a[href]'));
          for (const el of all) { for (const type of ['mousedown', 'mouseup', 'click', 'dblclick']) el.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, button: 0, detail: type === 'dblclick' ? 2 : 1 })); n++; if (n % 40 === 0) await wait(5); }
          return n; }""")
        time.sleep(0.6)
        seen = [s for s in OPENED if page.evaluate(SHOWN, s)]
        check(f'본문의 {n}곳을 눌러도', not seen and n > 100, seen)
        for r in page.locator('#lec-tree .row').all()[:6]:
            r.click(button='right')
            page.keyboard.press('Escape')
        check('목록의 우클릭 메뉴는 없다', not page.evaluate(SHOWN, '#lec-menu'))
        page.evaluate("""() => { const d = new DataTransfer(); d.setData('text/plain', '붙인 글'); document.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true }));
          document.querySelector('#lec-view').dispatchEvent(new DragEvent('drop', { dataTransfer: d, bubbles: true })); }""")
        time.sleep(0.4)
        posts = [a for a in box['asked'] if a[0] not in ('GET', 'HEAD') and a[1] != '/api/exists']
        check('쓰는 요청을 보내지 않았다', not posts, posts[:6])
        check('막힌 요청도 없다', not box['refused'], sorted(set(box['refused']))[:8])
        check('화면 오류도 없다', not box['errors'], box['errors'][:5])
        now = {q: q.read_bytes() for q in roots.rglob('*') if q.is_file()}
        check('파일은 하나도 바뀌지 않았다', now == files, [str(k) for k in set(now) ^ set(files)][:4])

        print('[5. 그 뒤에도 읽는다]')
        for _ in range(3):
            page.keyboard.press('Escape')
        if not page.evaluate(SHOWN, '#lec-sidebar'):
            page.click('[data-act="list"]')
        page.fill('#lec-filter', '')
        page.locator('#lec-tree [data-doc="지도.md"]').click()
        expect(page, '문서를 고른다', lambda: page.evaluate(TITLE) == '수요 리서치', lambda: page.evaluate(TITLE))

        print('[6. 발표]')
        page.locator('#lec-tree [data-doc="발표.md"]').click()
        page.wait_for_selector('#lec-view.lec-deck')
        page.keyboard.press('Shift+F5')
        PRES = "async () => (await import('/static/js/present.js')).presenting()"
        expect(page, 'Shift+F5 로 발표', lambda: page.evaluate(PRES))
        for key in ('ArrowRight', 'ArrowRight', 'ArrowLeft', 'n', 'b', 'o'):
            page.keyboard.press(key)
        for _ in range(3):
            page.keyboard.press('Escape')
            time.sleep(0.15)
        expect(page, 'Esc 로 끝난다', lambda: not page.evaluate(PRES))
        check('발표 뒤에도 막대가 있다', page.evaluate(SHOWN, '#lec-viewbar'))

        print('[7. 영어·태블릿·어두운 스타일]')
        conf = config / 'remote' / 'config.json'
        c = json.loads(conf.read_text(encoding='utf-8'))
        check('집 PC 의 설정에 이 화면의 것이 없다', not ({'text_scale', 'show_titles'} & set(c)) or c.get('show_titles') is not True, {k: c.get(k) for k in ('text_scale', 'show_titles', 'toc_visible')})
        server.terminate()
        server.wait(timeout=10)
        c.update(language='en', theme='github-dark')
        conf.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8')
        server, _, _ = serve_remote(proj, config, port=port)
        ebox = {'asked': [], 'refused': [], 'errors': []}
        ectx, tab = new(b, ebox, viewport={'width': 820, 'height': 1100}, has_touch=True)
        tab.goto(url + 'view')
        tab.wait_for_selector('#lec-tree .row')
        tab.locator('#lec-tree [data-doc="회의 자료.md"]').click()
        tab.wait_for_selector('#lec-view svg')
        tab.click('[data-act="more"]')
        words = tab.inner_text('#lec-menu') + ''.join(tab.evaluate("() => [...document.querySelectorAll('#lec-viewbar [title], #lec-viewfoot [title]')].map((e) => e.title).filter((x) => !x.startsWith('회의'))")) + tab.inner_text('.vf-when')
        import re
        check('영어 화면에 한국어가 남지 않았다', not re.search('[가-힣]', re.sub('회의|빈 폴더', '', words)), words[:300])
        tab.keyboard.press('Escape')
        tab.click('[data-act="toc"]')
        w = tab.evaluate("() => [document.documentElement.scrollWidth <= innerWidth, document.querySelector('#lec-viewbar').scrollWidth <= innerWidth]")
        check('태블릿 폭에서 넘치지 않는다', w == [True, True], w)
        tab.screenshot(path=str(ROOT / 'ui-shots' / 'view146-tablet.png'))

        print('[8. 인쇄]')
        tab.emulate_media(media='print')
        gone = [s for s in ('#lec-viewbar', '#lec-viewfoot', '#lec-sidebar', '#lec-toc') if tab.evaluate(SHOWN, s)]
        tall = tab.evaluate("() => document.querySelector('#lec-view').getBoundingClientRect().height <= document.documentElement.scrollHeight")
        check('막대와 목록은 찍히지 않고 글은 다 나온다', not gone and tall, [gone, tall])
        check('영어 화면에서도 막힌 요청·오류 없음', not ebox['refused'] and not ebox['errors'], [ebox['refused'][:4], ebox['errors'][:4]])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
