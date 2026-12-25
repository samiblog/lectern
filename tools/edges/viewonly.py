"""보기 전용 화면 (D269 — 원격 모드의 /view): 막대 둘과 문서 하나만 보이고, 읽기만 되고, 원래 화면에는 닿지 않는다.
화면이 스스로 막힌 요청을 부르지 않는지(403 이 하나도 없는지)와, 눌러도 고치는 길이 열리지 않는지를 함께 본다."""
import json
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, check, expect, fails, report, serve_remote, stop, until

USER = 'me@example.com'
base = Path(tempfile.mkdtemp(prefix='lec-viewonly-'))
roots = base / 'roots'
proj, other = roots / '연구', roots / '둘째'
config = base / 'config'
(proj / '절').mkdir(parents=True)
other.mkdir()
LONG = '\n\n'.join(f'문단 {i}. 읽는 글이 이어진다. 숫자와 근거를 차례로 적는다.' for i in range(60))
(proj / '보고서.md').write_text(f"""---
부제: 2026년 하반기
작성: 연구진
---
# 수요 보고서

첫 문단이다. [부록](절/부록.md#둘째-절) 과 [표 1](#표-1) , [자료](자료.csv) , [바깥](https://example.com/) , [화면](화면.html) 을 본다.[^1]

- [ ] 할 일 하나
- [x] 끝난 일

## 첫 절

{LONG}

표 1. 해마다의 값 {{#표-1}}

| 해 | 값 |
|---|---:|
| 2024 | 1 |
| 2025 | 2 |

## 끝 절

마지막 문단.

[^1]: 각주의 글.
""", encoding='utf-8')
(proj / '절' / '부록.md').write_text(f'# 부록\n\n머리말.\n\n{LONG}\n\n## 둘째 절\n\n부록의 둘째 절. [보고서로](../보고서.md)\n\n{LONG}\n', encoding='utf-8')
(proj / '발표.md').write_text('---\nmarp: true\n---\n# 표지\n\n---\n\n## 둘째 장\n\n- 하나\n- 둘\n', encoding='utf-8')
(proj / '화면.html').write_text('<!doctype html><title>화면 문서</title><h1>화면 문서</h1><p>글 <a href="보고서.md">보고서</a></p>', encoding='utf-8')
(proj / '자료.csv').write_text('해,값\n2024,1\n2025,2\n', encoding='utf-8')
(proj / '셈.py').write_text('print(1)\n', encoding='utf-8')
(other / 'README.md').write_text('# 둘째 폴더의 글\n\n본문\n', encoding='utf-8')
before = {p: p.read_bytes() for p in roots.rglob('*') if p.is_file()}
server, url, port = serve_remote(proj, config, {'remote_host': 'lectern.example.com', 'remote_users': [USER], 'remote_roots': [str(roots)],
                                                'remote_terminal': True, 'ai_setup_seen': True})

TITLE = "() => document.querySelector('#lec-viewbar .vb-title')?.textContent"
SHOWN = "(sel) => { const el = document.querySelector(sel); return !!el && el.getClientRects().length > 0; }"
MENU = "() => [...document.querySelectorAll('#lec-menu:not([hidden]) button')].map((b) => b.textContent.trim())"
ST = "import('/static/js/store.js')"


def shown(page, sel):
    return page.evaluate(SHOWN, sel)


def title_is(page, text, name=None):
    expect(page, name or f"제목이 '{text}'", lambda: page.evaluate(TITLE) == text, lambda: page.evaluate(TITLE))


def press(page, act):
    page.click(f'#lec-viewbar [data-act="{act}"]')


def new_page(b, asked, refused, errors, **kw):
    ctx = b.new_context(**({'viewport': {'width': 1280, 'height': 800}} | kw), extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
    page = ctx.new_page()
    page.set_default_timeout(8000)
    page.on('request', lambda r: asked.append((r.method, r.url.replace(url, '/'))))
    page.on('response', lambda r: refused.append((r.request.method, r.url.replace(url, '/'), r.status)) if r.status == 403 else None)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    return ctx, page


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        asked, refused, errors = [], [], []
        ctx, page = new_page(b, asked, refused, errors)
        page.goto(url + 'view')
        page.wait_for_selector('#lec-tree .row', timeout=20000)

        print('[1. 보이는 것]')
        check('막대 둘과 목록', all(shown(page, s) for s in ('#lec-viewbar', '#lec-viewfoot', '#lec-tree', '#lec-filter')))
        gone = ['#lec-toolbar', '#lec-tabbar', '#lec-doctabs', '#lec-status', '.side-tabs', '#lec-others', '#lec-code', '#lec-work', '#lec-folder', '#lec-stars', '#lec-term', '#lec-docs-new']
        check('나머지는 없다', not [s for s in gone if shown(page, s)], [s for s in gone if shown(page, s)])
        names = page.evaluate("() => [...document.querySelectorAll('#lec-tree .row.file')].map((r) => r.dataset.doc)")
        check('목록에는 문서만', set(names) >= {'보고서.md', '발표.md', '화면.html'} and not any(n.endswith(('.csv', '.py')) for n in names), names)
        check('터미널 비밀값과 꽂힌 것이 페이지에 없다', page.evaluate("() => document.querySelector('meta[name=\"lec-term\"]')?.content || ''") == '')
        box = page.evaluate("() => { const r = (s) => document.querySelector(s).getBoundingClientRect(); return [r('#lec-viewbar').height, r('#lec-main').top, r('#lec-main').bottom, r('#lec-viewfoot').bottom, innerHeight]; }")
        check('막대와 본문이 창을 꼭 채운다', abs(box[0] - box[1]) <= 1 and abs(box[3] - box[4]) <= 1, box)

        print('[2. 문서는 하나, 링크와 뒤로]')
        page.click('#lec-tree [data-doc="보고서.md"]')
        title_is(page, '수요 보고서')
        page.wait_for_selector('#lec-view table:visible')
        check('부제가 보이고 메타데이터 상자는 없다', '2026년 하반기' in page.inner_text('#lec-view') and not shown(page, '.front-matter'), page.inner_text('#lec-view')[:80])
        expect(page, '아래 줄에 경로·읽은 정도·고친 시각', lambda: page.evaluate("() => [...document.querySelectorAll('#lec-viewfoot span')].map((s) => s.textContent).join('|')").startswith('보고서.md||0%|수정 '),
               lambda: page.evaluate("() => document.querySelector('#lec-viewfoot').textContent"))
        page.evaluate("() => { document.querySelector('#lec-content').scrollTop = 900; }")
        expect(page, '굴리면 읽은 정도가 바뀐다', lambda: 0 < int(page.inner_text('#lec-viewfoot .vf-pct').rstrip('%')) < 100, lambda: page.inner_text('#lec-viewfoot .vf-pct'))
        page.evaluate("() => { document.querySelector('#lec-content').scrollTop = 0; }")
        page.click('#lec-view a[href*="부록"], #lec-view a:has-text("부록")')
        title_is(page, '부록', '다른 문서의 절로 간다')
        expect(page, '그 절이 화면 위에', lambda: page.evaluate("() => { const h = [...document.querySelectorAll('#lec-view h2')].find((x) => x.textContent.includes('둘째 절')); const t = h.getBoundingClientRect().top; return t > 30 && t < 300; }"))
        check('문서는 하나만 열려 있다', page.evaluate(f"async () => (await {ST}).S.tab.panes.length") == 1)
        press(page, 'back')
        title_is(page, '수요 보고서', '뒤로 — 읽던 문서')
        press(page, 'forward')
        title_is(page, '부록', '앞으로')
        page.go_back()
        title_is(page, '수요 보고서', '브라우저의 뒤로도 문서 사이를 오간다')
        page.click('#lec-view a:has-text("자료")')
        title_is(page, '자료.csv', '목록에 없는 자료도 링크로 열린다')
        expect(page, '표로 보인다', lambda: page.locator('#lec-view table, #lec-view .cv-grid, #lec-view .csv-table').count() > 0)
        page.keyboard.press('Alt+ArrowLeft')
        title_is(page, '수요 보고서', 'Alt+← 로 뒤로')
        page.click('#lec-view a:has-text("화면")')
        title_is(page, '화면 문서', 'html 문서')
        frame = page.frame_locator('#lec-view iframe')
        frame.locator('a').click()
        title_is(page, '수요 보고서', 'html 문서 속 링크')
        with ctx.expect_page() as popup:
            page.click('#lec-view a:has-text("바깥")', no_wait_after=True)
        check('인터넷 링크는 새 탭', popup.value is not None)
        popup.value.close()

        print('[3. 눌러도 고치는 길이 없다]')
        page.evaluate("() => { document.querySelector('#lec-content').scrollTop = 0; }")
        first = page.locator('#lec-view p').first
        first.click()
        for key in ('Enter', 'Shift+Enter', 'Delete', 'e', 'F2', 'Control+e', 'Control+n', 'Control+z', 'Alt+ArrowUp', 'Shift+ArrowRight', 'Control+Enter', 'Tab', 'x', '/', 'Alt+g'):
            page.keyboard.press(key)
        page.locator('#lec-view input[type=checkbox]').first.click(force=True)
        page.locator('#lec-tree [data-doc="발표.md"]').click(button='right')
        page.locator('#lec-tree [data-doc="보고서.md"]').focus()
        for key in ('F2', 'Delete', 'Shift+ArrowRight'):
            page.keyboard.press(key)
        time.sleep(0.6)
        opened = [s for s in ('.lec-editor', '.lec-line-edit', '#lec-put', '#lec-menu', '.overlay:not([hidden])', '#lec-term', '.lec-docmap') if shown(page, s)]
        check('편집·넣기·메뉴·터미널·마인드맵이 열리지 않는다', not opened, opened)
        posts = [a for a in asked if a[0] != 'GET' and a[0] != 'HEAD' and not a[1].startswith('/api/exists')]
        check('쓰는 요청을 하나도 보내지 않았다', not posts, posts)
        first.click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        check('우클릭은 복사만', page.evaluate(MENU) == ['여기의 글 복사'], page.evaluate(MENU))
        page.keyboard.press('Escape')

        print('[4. 막대의 단추]')
        press(page, 'list')
        expect(page, '목록 감추기', lambda: not shown(page, '#lec-sidebar'))
        page.keyboard.press('Control+b')
        expect(page, 'Ctrl+B 로 다시', lambda: shown(page, '#lec-sidebar'))
        press(page, 'toc')
        expect(page, '목차', lambda: shown(page, '#lec-toc') and '끝 절' in page.inner_text('#lec-toc'))
        page.click('#lec-toc a:has-text("끝 절")')
        expect(page, '목차로 그 절에', lambda: page.evaluate("() => document.querySelector('#lec-content').scrollTop") > 500)
        press(page, 'back')
        expect(page, '같은 문서 안에서도 뒤로', lambda: page.evaluate("() => document.querySelector('#lec-content').scrollTop") < 200, lambda: page.evaluate("() => document.querySelector('#lec-content').scrollTop"))
        title_is(page, '수요 보고서', '그 문서 그대로')
        press(page, 'size')
        page.locator('#lec-menu button', has_text='크게').click()
        expect(page, '글자 크기 — 메뉴가 다시 열린다', lambda: page.locator('#lec-menu:not([hidden])').count() == 1 and '100%' not in page.inner_text('#lec-menu'), lambda: page.inner_text('#lec-menu'))
        page.keyboard.press('Escape')
        press(page, 'find')
        page.wait_for_selector('#lec-findbar:not([hidden]) input')
        page.keyboard.type('마지막 문단')
        expect(page, '찾기', lambda: '1' in page.inner_text('#lec-findbar'))
        page.keyboard.press('Escape')
        expect(page, 'Esc 로 찾기 닫기', lambda: not shown(page, '#lec-findbar'))

        print('[5. ⋯ 메뉴와 발표]')
        press(page, 'more')
        items = page.evaluate(MENU)
        check('프로젝트·돌아가기·로그아웃', any('모든 기능으로 돌아가기' in i for i in items) and any('로그아웃' in i for i in items) and not any('발표' in i for i in items), items)
        page.keyboard.press('Escape')
        page.click('#lec-tree [data-doc="발표.md"]')
        page.wait_for_selector('#lec-view.lec-deck')
        press(page, 'more')
        page.locator('#lec-menu button', has_text='발표').click()
        expect(page, '발표', lambda: page.evaluate("async () => (await import('/static/js/present.js')).presenting()"))
        check('청중 화면 단추가 없다', not shown(page, '[data-act="audience"]'))
        page.keyboard.press('ArrowRight')
        page.go_back()
        expect(page, '뒤로 누르면 발표만 끝난다', lambda: not page.evaluate("async () => (await import('/static/js/present.js')).presenting()"))
        time.sleep(0.3)
        check('문서는 그대로', page.evaluate(f"async () => (await {ST}).S.view.path") == '발표.md')

        print('[6. 이 브라우저의 기억, 원래 화면은 그대로]')
        page.click('#lec-tree [data-doc="보고서.md"]')
        title_is(page, '수요 보고서')
        page.evaluate("() => { document.querySelector('#lec-content').scrollTop = 700; }")
        time.sleep(0.8)
        page.reload()
        title_is(page, '수요 보고서', '새로 고쳐도 읽던 문서')
        expect(page, '읽던 자리', lambda: abs(page.evaluate("() => document.querySelector('#lec-content').scrollTop") - 700) < 60, lambda: page.evaluate("() => document.querySelector('#lec-content').scrollTop"))
        conf = json.loads((config / 'remote' / 'config.json').read_text(encoding='utf-8'))
        check('집 PC 의 설정에 적지 않았다', 'text_scale' not in conf and conf.get('toc_visible') is not False and not json.dumps(conf.get('projects', {}), ensure_ascii=False).count('보고서.md'), {k: conf.get(k) for k in ('toc_visible', 'text_scale', 'projects', 'sidebar_visible')})

        print('[7. 모든 기능으로, 다시 보기 전용으로]')
        press(page, 'more')
        page.locator('#lec-menu button', has_text='모든 기능으로').click()
        page.wait_for_selector('#lec-toolbar', timeout=20000)
        page.wait_for_selector('#lec-tree .row')
        check('원래 화면', page.url == url and shown(page, '#lec-btn-remote') and not page.query_selector('#lec-viewbar'), page.url)
        page.click('#lec-tree [data-doc="절/부록.md"]') if page.query_selector('#lec-tree [data-doc="절/부록.md"]') else page.click('#lec-tree [data-doc="보고서.md"]')
        page.wait_for_selector('#lec-view h1')
        page.click('#lec-btn-remote')
        page.locator('#lec-menu button', has_text='보기 전용으로').click()
        page.wait_for_selector('#lec-viewbar', timeout=20000)
        check('보기 전용으로', page.url == url + 'view', page.url)
        page.goto(url)
        page.wait_for_selector('#lec-viewbar', timeout=20000)
        check('이 브라우저는 다음에도 보기 전용', page.url == url + 'view', page.url)

        print('[8. 휴대폰]')
        ctx2, phone = new_page(b, asked, refused, errors, viewport={'width': 390, 'height': 760}, has_touch=True, is_mobile=True)
        phone.goto(url + 'view')
        phone.wait_for_selector('#lec-viewbar')
        phone.wait_for_selector('#lec-view h1')
        check('목록은 닫혀 있다', not shown(phone, '#lec-sidebar'))
        press(phone, 'list')
        expect(phone, '목록이 문서 위로', lambda: shown(phone, '#lec-sidebar') and shown(phone, '#lec-viewshade'))
        phone.tap('#lec-tree [data-doc="보고서.md"]')
        title_is(phone, '수요 보고서')
        expect(phone, '고르면 닫힌다', lambda: not shown(phone, '#lec-sidebar'))
        wide = phone.evaluate("() => [document.documentElement.scrollWidth, innerWidth, document.querySelector('#lec-viewbar').scrollWidth, document.querySelector('#lec-viewbar').clientWidth]")
        check('옆으로 넘치지 않는다', wide[0] <= wide[1] and wide[2] <= wide[3], wide)
        press(phone, 'list')
        phone.go_back()
        time.sleep(0.4)
        check('목록을 연 채 뒤로 누르면 목록만 닫힌다', not shown(phone, '#lec-sidebar') and phone.evaluate(TITLE) == '수요 보고서', phone.evaluate(TITLE))
        press(phone, 'toc')
        expect(phone, '목차가 문서 위로', lambda: shown(phone, '#lec-toc'))
        phone.tap('#lec-toc a:has-text("끝 절")')
        expect(phone, '고르면 목차가 닫히고 그 절로', lambda: not shown(phone, '#lec-toc') and phone.evaluate("() => document.querySelector('#lec-content').scrollTop") > 500)

        print('[9. 막힌 요청]')
        check('화면이 막힌 요청을 부르지 않는다 (403 없음)', not refused, refused[:8])
        check('화면 오류 없음', not [e for e in errors if 'example.com' not in e], errors[:6])
        got = sorted({(m, u.split('?')[0]) for m, u in asked if u.startswith('/api/')})
        print('  부른 것:', got)
        b.close()
    check('파일은 하나도 바뀌지 않았다', before == {p: p.read_bytes() for p in roots.rglob('*') if p.is_file()})
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
