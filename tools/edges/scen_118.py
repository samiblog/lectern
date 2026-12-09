"""0.118.0 사람 시나리오 — 원격 모드(D229)로 집 PC 의 Lectern 을 다른 기기의 브라우저에서 쓰는 하루.

연구원이 출근길 노트북에서 Cloudflare Access 로 들어와 어제 Claude 가 쓴 구리 보고서를 읽고, 고치고, 새로 쓰고, 내보낸다.
집 PC 에서는 그사이 터미널의 Claude 가 같은 문서를 고친다. 사람이 하는 차례대로:
1. 들어온다 — 원격 표시·제목, 트리, README 의 링크로 보고서, 그림, 뒤로, Ctrl+P, 본문 검색.
2. 자료를 본다 — PDF(pdf.js), CSV 표, html 문서(스크립트는 돌지 않는다), Lectern 슬라이드, 코드, 모아 보기, 리서치 탭, 한 일.
   docx 링크는 이 브라우저의 새 탭(내려받기), 코드 화면의 단추는 '브라우저의 새 탭에서 열기'.
3. 고친다 — 한 줄 편집(BOM·CRLF 그대로, 그 줄만), 할 일 체크, 편집 모드 저장, 편집하는 동안 PC 의 Claude 가 고치면 묻고 취소하면 그대로,
   CP949 CSV 에 행 더하기, PC 에서 고친 것이 원격 화면에 보인다.
4. 새로 만든다 — Ctrl+N 새 문서(같은 이름은 만들지 않는다), 그림 붙여 넣기, 이름 바꾸기, 문서 삭제(휴지통).
5. 메모와 근거함 — Alt+M 메모, Alt+C 담기.
6. 내보낸다 — html·Word 는 내려받기, 인쇄/PDF 는 브라우저의 인쇄 창 (집 PC 에 쓰지 않는다).
7. 다른 프로젝트 — 폴더 열기는 remote_roots 안을 둘러보는 창 (D234), 밖은 까닭을 알린다.
8. 새 창·설명서 — 문서를 새 창(브라우저 팝업)에서, F1 설명서.
9. 집 PC 에 닿는 메뉴가 없다 (탐색기·외부 편집기·터미널 붙여 넣기), 화면 스크립트 오류 없음."""
import json
import re
import shutil
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, access_jwt, check, expect, fails, report, serve_remote, stop, until

HOST = 'lectern.example.com'
USER = 'me@example.com'
PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='

base = Path(tempfile.mkdtemp(prefix='lec-scen118-'))
roots = base / 'Works'
proj = roots / '구리-리서치'
other = roots / '다른-프로젝트'
config = base / 'config'
for d in ('보고서', '조사/그림', '발표', '리서치', '웹', '도구'):
    (proj / d).mkdir(parents=True, exist_ok=True)
other.mkdir(parents=True)
(base / 'outside').mkdir()
(base / 'outside' / '비밀.md').write_text('# 밖\n', encoding='utf-8')
(other / 'README.md').write_text('# 다른 프로젝트\n\n다른 일.\n', encoding='utf-8')

REPORT = ('# 구리 수요 전망\r\n\r\n## 1. 요약\r\n\r\n2026년 하반기 구리 수요는 전력망 투자로 늘어난다.\r\n\r\n## 2. 가격\r\n\r\n'
          '표 1. 분기별 구리 가격 (달러/톤)\r\n\r\n| 분기 | 가격 |\r\n| --- | --- |\r\n| 1분기 | 9,400 |\r\n| 2분기 | 9,800 |\r\n\r\n자료: LME\r\n\r\n'
          '![가격 띠](../조사/그림/띠.png)\r\n\r\n## 3. 할 일\r\n\r\n- [ ] 공급사 세 곳에 견적 요청\r\n- [ ] 환율 가정 확인\r\n\r\n'
          '참고: [설계 문서](../조사/설계.docx), [수입 실적](../조사/수입.csv), [원문 PDF](../조사/자료.pdf)\r\n')
RPATH = proj / '보고서' / '구리-수요-전망.md'
RPATH.write_bytes(b'\xef\xbb\xbf' + REPORT.encode('utf-8'))
(proj / 'README.md').write_text('# 구리 리서치\n\n3분기 구리 구매 검토를 모은다.\n\n- [수요 전망 보고서](보고서/구리-수요-전망.md)\n- [초안](보고서/초안.md)\n', encoding='utf-8')
DRAFT = proj / '보고서' / '초안.md'
DRAFT.write_text('# 초안\n\n첫 문단.\n\n둘째 문단.\n', encoding='utf-8')
(proj / '조사' / '가격.csv').write_text('분기,가격\n1분기,9400\n2분기,9800\n', encoding='utf-8')
IMPORT = proj / '조사' / '수입.csv'
IMPORT.write_bytes('품목,물량\r\n구리,120\r\n'.encode('cp949'))
shutil.copy(ROOT / 'tools' / 'edges' / 'pdfs' / 'cid.pdf', proj / '조사' / '자료.pdf')
import base64   # noqa: E402
(proj / '조사' / '그림' / '띠.png').write_bytes(base64.b64decode(PNG))
(proj / '조사' / '설계.docx').write_bytes(b'PK\x03\x04' + b'\0' * 60)
(proj / '발표' / '요약.md').write_text('---\nmarp: true\n---\n\n# 3분기 구리 구매\n\n---\n\n## 결론\n\n- 나눠서 산다\n', encoding='utf-8')
(proj / '리서치' / '리서치-구리.md').write_text('---\nlectern: research\n---\n\n# 3분기 구리 구매 리서치\n\n## 질문\n\n구리를 언제 살까?\n\n'
                                              '## 근거\n\n- [수요 전망](../보고서/구리-수요-전망.md)\n', encoding='utf-8')
(proj / '웹' / '주간.html').write_text('<!doctype html><html><head><meta charset="utf-8"><title>주간</title></head><body><h1>주간 보고</h1>'
                                     '<p>html 본문</p><script>document.title = "스크립트가 돌았다"</script></body></html>', encoding='utf-8')
(proj / '도구' / '정리.py').write_text('print("정리")\n', encoding='utf-8')
(proj / '.env').write_text('SECRET=1\n', encoding='utf-8')

SETTINGS = {'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)], 'language': 'ko', 'toc_visible': False, 'restore_last': False}

MENU = "() => [...document.querySelectorAll('#lec-menu button')].map((b) => b.textContent.trim())"
TOAST = "() => document.querySelector('#lec-toast')?.textContent || ''"
TABS = "() => [...document.querySelectorAll('#lec-doctab-list .doc-tab')].map((t) => t.textContent.trim())"
H1 = "() => document.querySelector('#lec-view h1')?.textContent.trim() || ''"


def report_src():
    for _ in range(50):
        try:
            return RPATH.read_bytes()
        except OSError:   # 앱이 파일을 바꿔 끼우는 순간
            time.sleep(0.02)
    return RPATH.read_bytes()


def text_of(path):
    for _ in range(50):
        try:
            return path.read_text(encoding='utf-8').replace('\r\n', '\n')
        except OSError:
            time.sleep(0.02)
    return path.read_text(encoding='utf-8').replace('\r\n', '\n')


server, url, port = serve_remote(proj, config, SETTINGS)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1366, 'height': 900}, locale='ko-KR', accept_downloads=True,
                            extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        dialogs = []
        answer = {'prompt': None, 'confirm': True}

        def on_dialog(d):
            dialogs.append(d.message)
            if d.type == 'prompt':
                d.accept(answer['prompt']) if answer['prompt'] is not None else d.dismiss()
            elif '덮어쓸까요' in d.message:   # 편집하는 동안 PC 에서 바뀌었다 — 내 편집으로 덮어쓰지 않는다
                d.dismiss()
            else:
                d.accept() if answer['confirm'] else d.dismiss()
        page.on('dialog', on_dialog)
        sent = []
        ctx.on('request', lambda r: sent.append(r.url))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")

        def open_doc(path, kind='doc'):
            page.evaluate("([p, k]) => window.__emit('open', { type: k, path: p })", [path, kind])

        def h1_is(text, ms=15000):
            return until(page, lambda: page.evaluate(H1) == text, ms)

        def settle():
            page.wait_for_timeout(250)
            until(page, lambda: page.evaluate("document.querySelectorAll('#lec-view .lec-line-edit').length") == 0, ms=3000)

        def close_editor():
            page.keyboard.press('Escape')
            page.wait_for_selector('.CodeMirror', state='detached', timeout=8000)

        def new_tab_to(fn, tail):
            """fn 을 하면 이 브라우저의 새 탭이 /doc/…tail 로 열린다 (집 PC 의 앱이 아니다)"""
            n = len(sent)
            with ctx.expect_page(timeout=8000) as got:
                fn()
            newp = got.value
            ok = until(page, lambda: any('/doc/' in u and u.endswith(tail) for u in sent[n:]), 8000)
            newp.close()
            return ok

        print('[1. 들어온다]')
        check('원격 모드로 뜬다 — 툴바에 원격 표시, 탭 제목에 (원격)', page.evaluate("document.documentElement.dataset.mode") == 'remote'
              and page.is_visible('#lec-btn-remote') and '(원격)' in page.title(), page.title())
        page.click('#lec-tree .row[data-doc="README.md"]')
        check('트리에서 README 를 연다', h1_is('구리 리서치'), page.evaluate(H1))
        page.locator('#lec-view a', has_text='수요 전망 보고서').click()
        check('README 의 링크로 보고서', h1_is('구리 수요 전망'), page.evaluate(H1))
        expect(page, '— 문서 속 그림이 터널 너머에서 보인다 (/doc)', lambda: page.evaluate("() => { const i = document.querySelector('#lec-view img'); return !!i && i.complete && i.naturalWidth > 0; }"),
               ms=10000)
        page.keyboard.press('Alt+ArrowLeft')
        check('Alt+← 로 README 로 돌아온다', h1_is('구리 리서치'), page.evaluate(H1))
        page.keyboard.press('Control+p')
        page.wait_for_selector('#lec-palette:not([hidden])', timeout=5000)
        page.keyboard.type('초안')
        page.wait_for_timeout(400)
        page.keyboard.press('Enter')
        check('Ctrl+P 로 초안을 연다', h1_is('초안'), page.evaluate(H1))
        page.keyboard.press('Control+Shift+f')
        page.wait_for_selector('#lec-search-input', state='visible', timeout=5000)
        page.fill('#lec-search-input', '전력망')
        expect(page, '본문 검색 — 보고서가 나온다', lambda: '구리-수요-전망' in page.inner_text('#lec-search-results') or '구리 수요 전망' in page.inner_text('#lec-search-results'),
               lambda: page.inner_text('#lec-search-results')[:200], ms=10000)
        page.click('.side-tabs button[data-tab="files"]')

        print('[2. 자료를 본다]')
        open_doc('보고서/구리-수요-전망.md')
        h1_is('구리 수요 전망')
        page.locator('#lec-view a', has_text='원문 PDF').click()
        expect(page, 'PDF 링크 — Lectern 안의 PDF 보기로 그린다 (pdf.js)', lambda: page.locator('#lec-view .pdf-pg canvas').count() >= 1, ms=20000)
        open_doc('보고서/구리-수요-전망.md')
        h1_is('구리 수요 전망')
        page.locator('#lec-view a', has_text='수입 실적').click()
        expect(page, 'CSV 링크 — 표로 보인다 (CP949 의 한글 그대로)', lambda: page.locator('#lec-view tr.cv-line', has_text='구리').count() == 1, ms=15000)
        open_doc('보고서/구리-수요-전망.md')
        h1_is('구리 수요 전망')
        check("docx 링크 — 이 브라우저의 새 탭으로 (집 PC 의 Word 가 아니다)", new_tab_to(lambda: page.locator('#lec-view a', has_text='설계 문서').click(), '/%EC%84%A4%EA%B3%84.docx')
              or any(u.endswith('설계.docx') for u in sent), [u for u in sent if 'docx' in u][-2:])
        check('— 알림이 브라우저의 새 탭이라고 말한다', '새 탭' in page.evaluate(TOAST), page.evaluate(TOAST))
        open_doc('웹/주간.html')
        expect(page, 'html 문서 — 보인다', lambda: page.frame_locator('#lec-view iframe.lec-html').locator('h1').inner_text(timeout=2000) == '주간 보고', ms=15000)
        check('— 문서 속 스크립트는 돌지 않는다', page.frame_locator('#lec-view iframe.lec-html').locator('title').inner_text() == '주간'
              or page.evaluate("() => document.querySelector('#lec-view iframe.lec-html')?.contentDocument?.title") == '주간',
              page.evaluate("() => document.querySelector('#lec-view iframe.lec-html')?.contentDocument?.title"))
        open_doc('발표/요약.md')
        expect(page, 'Lectern 슬라이드 — 장 둘', lambda: page.locator('#lec-view .lec-slide').count() == 2, lambda: page.locator('#lec-view .lec-slide').count(), ms=15000)
        open_doc('도구/정리.py', 'code')
        expect(page, '코드 화면', lambda: page.locator('#lec-view.code-view').count() == 1, ms=10000)
        btn = page.locator('#lec-view .cv-editor')
        check("— 단추는 '브라우저의 새 탭에서 열기' (외부 편집기가 아니다)", btn.count() == 1 and btn.inner_text().strip() == '브라우저의 새 탭에서 열기',
              btn.inner_text() if btn.count() else None)
        check('— 누르면 이 브라우저의 새 탭', new_tab_to(lambda: btn.click(), '.py'), [u for u in sent if u.endswith('.py')][-2:])
        page.click('#lec-btn-parts')
        expect(page, '모아 보기 — 문서 속 표가 펼쳐진다', lambda: page.locator('#lec-view.parts-view .pv-chunk').count() >= 1, ms=15000)
        page.click('.side-tabs button[data-tab="basket"]')
        expect(page, '리서치 탭 — 리서치 지도가 보인다', lambda: '3분기 구리 구매 리서치' in page.inner_text('#lec-sidebar'), lambda: page.inner_text('#lec-sidebar')[:300], ms=10000)
        page.click('.side-tabs button[data-tab="files"]')
        page.click('#lec-btn-activity')
        expect(page, '한 일 — 오늘 만든 파일이 보인다', lambda: page.locator('.act-view:visible .act-file').count() >= 1, ms=15000)
        check('— Claude 세션은 없다 (집 PC 의 개인 폴더를 읽지 않는다)', page.locator('.act-view:visible .act-sess').count() == 0)

        print('[3. 고친다]')
        open_doc('보고서/구리-수요-전망.md')
        h1_is('구리 수요 전망')
        page.locator('#lec-view p', has_text='전력망 투자로').click()
        page.keyboard.press('F2')
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=5000)
        page.keyboard.press('End')
        page.keyboard.type(' 데이터센터 수요도 더해진다.')
        page.keyboard.press('Enter')
        want = b'\xef\xbb\xbf' + REPORT.replace('전력망 투자로 늘어난다.', '전력망 투자로 늘어난다. 데이터센터 수요도 더해진다.').encode('utf-8')
        expect(page, '한 줄 편집 — 그 줄만 바뀌고 BOM·CRLF 그대로', lambda: report_src() == want, lambda: report_src()[:120], ms=8000)
        settle()
        page.locator('#lec-view li', has_text='공급사 세 곳').locator('input[type=checkbox]').click()
        want = want.replace('- [ ] 공급사'.encode('utf-8'), '- [x] 공급사'.encode('utf-8'))
        expect(page, '할 일 체크 — [x] 로 저장', lambda: report_src() == want, lambda: report_src()[-260:], ms=8000)

        open_doc('보고서/초안.md')
        h1_is('초안')
        page.locator('#lec-view p', has_text='둘째 문단').click()
        page.keyboard.press('Control+e')
        page.wait_for_selector('.CodeMirror', timeout=15000)
        page.keyboard.press('Control+End')
        page.keyboard.type('\n셋째 문단은 원격에서.')
        page.keyboard.press('Control+s')
        expect(page, '편집 모드 Ctrl+S — 저장', lambda: text_of(DRAFT).rstrip().endswith('셋째 문단은 원격에서.'), lambda: text_of(DRAFT), ms=8000)
        page.keyboard.press('Control+End')
        page.keyboard.type(' (덧붙임)')
        claude = '# 초안\n\nClaude 가 고친 첫 문단.\n\n둘째 문단.\n\n셋째 문단은 원격에서.\n'
        DRAFT.write_text(claude, encoding='utf-8')   # 집 PC 의 터미널에서 Claude 가 같은 문서를 고친다
        page.wait_for_timeout(600)
        n = len(dialogs)
        page.keyboard.press('Control+s')
        expect(page, '편집하는 동안 PC 에서 바뀌었으면 묻는다', lambda: any('바뀌었습니다' in m for m in dialogs[n:]), lambda: dialogs[n:], ms=8000)
        page.wait_for_timeout(500)
        check('— 덮어쓰지 않으면 Claude 의 글이 남는다', text_of(DRAFT) == claude, text_of(DRAFT))
        if page.locator('.CodeMirror').count():
            close_editor()
        expect(page, '— 화면도 Claude 가 고친 글', lambda: page.locator('#lec-view p', has_text='Claude 가 고친 첫 문단').count() == 1, ms=8000)

        open_doc('조사/수입.csv', 'code')
        page.wait_for_selector('#lec-view.csv-view tr.cv-line', timeout=15000)
        page.locator('#lec-view tbody.csv-rows tr.cv-line').first.click()
        page.keyboard.press('Control+e')
        page.wait_for_selector('.CodeMirror', timeout=15000)
        page.keyboard.press('Control+End')
        page.keyboard.type('아연,40')
        page.keyboard.press('Control+s')
        expect(page, 'CP949 CSV 에 행 하나 — 원래 인코딩·CRLF 그대로', lambda: IMPORT.read_bytes() == '품목,물량\r\n구리,120\r\n아연,40'.encode('cp949'),
               lambda: IMPORT.read_bytes(), ms=8000)
        close_editor()

        open_doc('보고서/구리-수요-전망.md')
        h1_is('구리 수요 전망')
        RPATH.write_bytes(report_src() + '\r\n## 4. 다음 단계\r\n\r\n견적이 오면 비교표를 만든다.\r\n'.encode('utf-8'))   # 집 PC 의 Claude 가 절을 더한다
        expect(page, 'PC 에서 Claude 가 더한 절이 원격 화면에 보인다', lambda: page.locator('#lec-view h2', has_text='4. 다음 단계').count() == 1, ms=10000)

        print('[4. 새로 만든다]')
        before = {x for x in proj.rglob('*.md')}
        page.keyboard.press('Control+n')
        page.wait_for_selector('#lec-newdoc:not([hidden])', timeout=5000)
        page.fill('#lec-newdoc-title', '회의 메모')
        page.keyboard.press('Enter')
        made = lambda: [x for x in proj.rglob('*.md') if x not in before]   # noqa: E731
        expect(page, 'Ctrl+N 새 문서 — 파일 하나, 제목 한 줄', lambda: len(made()) == 1 and text_of(made()[0]).startswith('# 회의 메모'),
               lambda: [str(x.relative_to(proj)) for x in made()], ms=10000)
        new_doc = made()[0] if made() else proj / '회의-메모.md'
        if page.locator('.CodeMirror').count():
            close_editor()
        page.keyboard.press('Control+n')
        page.wait_for_selector('#lec-newdoc:not([hidden])', timeout=5000)
        page.fill('#lec-newdoc-title', '회의 메모')
        page.keyboard.press('Enter')
        page.wait_for_timeout(800)
        check('같은 이름이면 만들지 않는다 (덮어쓰지 않음)', len(made()) == 1 and text_of(new_doc).startswith('# 회의 메모'), [str(x) for x in made()])
        if page.locator('#lec-newdoc:not([hidden])').count():
            page.keyboard.press('Escape')

        open_doc('보고서/초안.md')
        h1_is('초안')
        page.locator('#lec-view p', has_text='둘째 문단').click()
        page.wait_for_timeout(200)
        page.evaluate('''(b) => { const bytes = Uint8Array.from(atob(b), (c) => c.charCodeAt(0));
          const dt = new DataTransfer(); dt.items.add(new File([bytes], 'x.png', { type: 'image/png' }));
          (document.activeElement ?? document.body).dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }''', PNG)
        pic = proj / '보고서' / '초안-그림' / '그림 1.png'
        expect(page, '그림 붙여 넣기 — 문서 옆 폴더에 파일 하나, 문서에 그림 줄', lambda: pic.exists() and '초안-그림/그림 1.png' in text_of(DRAFT), lambda: text_of(DRAFT), ms=8000)
        page.keyboard.press('Escape')
        settle()
        expect(page, '— 붙인 그림이 보인다', lambda: page.evaluate("() => [...document.querySelectorAll('#lec-view img')].some((i) => i.complete && i.naturalWidth > 0)"), ms=8000)

        rel = str(new_doc.relative_to(proj)).replace('\\', '/')
        page.click('.side-tabs button[data-tab="files"]')
        row = page.locator(f'#lec-tree .row[data-doc="{rel}"]')
        expect(page, '새 문서가 트리에 있다', lambda: row.count() == 1, ms=8000)
        row.click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        items = page.evaluate(MENU)
        check('트리 메뉴 — 탐색기·외부 편집기·터미널 붙여 넣기가 없다', not any('탐색기' in i or '외부 편집기' in i or '터미널' in i for i in items), items)
        page.locator('#lec-menu button', has_text='이름 바꾸기…').click()
        page.wait_for_selector('#lec-rename:not([hidden])', timeout=5000)
        page.fill('#lec-rename-input', '회의-메모-12월.md')
        page.keyboard.press('Enter')
        renamed = new_doc.with_name('회의-메모-12월.md')
        expect(page, '이름 바꾸기 — 같은 폴더 안에서', lambda: renamed.exists() and not new_doc.exists(), ms=8000)
        rel2 = str(renamed.relative_to(proj)).replace('\\', '/')
        until(page, lambda: page.locator(f'#lec-tree .row[data-doc="{rel2}"]').count() == 1, 8000)
        page.locator(f'#lec-tree .row[data-doc="{rel2}"]').click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        page.locator('#lec-menu button', has_text='문서 삭제…').click()
        page.wait_for_selector('#lec-delete:not([hidden])', timeout=5000)
        page.click('#lec-delete-yes')
        expect(page, '문서 삭제 — 물은 뒤 휴지통으로', lambda: not renamed.exists(), ms=8000)

        print('[5. 메모와 근거함]')
        open_doc('보고서/구리-수요-전망.md')
        h1_is('구리 수요 전망')
        page.keyboard.press('Alt+m')
        page.wait_for_selector('#lec-notes:not([hidden])', timeout=5000)
        page.click('#lec-notes-new')
        page.wait_for_timeout(200)
        page.keyboard.type('오후에 공급사에 전화')
        notes = proj / '.lectern' / 'notes.md'
        expect(page, 'Alt+M 메모 — .lectern/notes.md 에', lambda: notes.exists() and '오후에 공급사에 전화' in text_of(notes), ms=8000)
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        if page.is_visible('#lec-notes'):
            page.click('#lec-btn-notes')
        page.locator('#lec-view p', has_text='전력망 투자로').click()
        page.keyboard.press('Alt+c')
        clips = proj / '.lectern' / 'clips'
        expect(page, 'Alt+C 담기 — 근거함 파일에 그 문단', lambda: clips.exists() and any('전력망 투자로' in text_of(x) for x in clips.glob('*.md')), ms=8000)

        print('[5b. AI 요청 — 터미널이 꺼져 있으면 이 기기의 클립보드로]')
        page.keyboard.press('Escape')
        page.click('#lec-btn-ai')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        asks = page.evaluate(MENU)
        first = next((i for i in asks if '요청' in i or '점검' in i), None)
        check('AI 요청 메뉴가 열린다', first is not None, asks)
        if first:
            page.locator('#lec-menu button', has_text=first).first.click()
            expect(page, '— 요청 글을 클립보드에 복사했다고 알린다 (글이 사라지지 않는다)', lambda: '클립보드에 복사했습니다' in page.evaluate(TOAST), lambda: page.evaluate(TOAST), ms=6000)
            clip = page.evaluate("() => navigator.clipboard.readText()")
            check('— 클립보드에 요청 글', len(clip) > 20, clip[:80])
        check('— 터미널 칸은 열리지 않는다', not page.evaluate("() => document.documentElement.classList.contains('term-open')") and page.get_attribute('#lec-btn-term', 'aria-pressed') != 'true')

        print('[6. 내보낸다]')
        page.keyboard.press('Escape')
        page.locator('#lec-view').click(button='right', position={'x': 6, 'y': 6})
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        items = page.evaluate(MENU)
        check("문서 여백 메뉴 — '인쇄 / PDF로 저장…'·'html로 저장…'·'Word로 저장…'", all(any(w in i for i in items) for w in ('인쇄 / PDF로 저장…', 'html로 저장…', 'Word로 저장…')), items)
        tip = page.evaluate("() => [...document.querySelectorAll('#lec-menu button')].find((b) => b.textContent.includes('인쇄 / PDF'))?.title || ''")
        check('— 인쇄/PDF 의 설명은 브라우저의 인쇄 창 (Windows 프린터 이름이 아니다)', 'Microsoft Print to PDF' not in tip and 'PDF' in tip, tip)
        page.evaluate("() => { window.__printed = 0; window.print = () => { window.__printed += 1; }; }")
        page.locator('#lec-menu button', has_text='인쇄 / PDF로 저장…').click()
        check('— 누르면 이 브라우저의 인쇄 창 (집 PC 에 PDF 를 쓰지 않는다)', until(page, lambda: page.evaluate('window.__printed') == 1, 8000))
        page.locator('#lec-view').click(button='right', position={'x': 6, 'y': 6})
        page.locator('#lec-menu button', has_text='html로 저장…').click()
        page.wait_for_selector('#lec-print:not([hidden])', timeout=5000)
        until(page, lambda: page.is_enabled('#lec-print-html') and page.is_hidden('#lec-print-wait'), 30000)
        # 내려받기 요청에는 playwright 가 Access 머리를 붙이지 않는다 (실제로는 브라우저가 Access 쿠키를 보내고 Cloudflare 가 머리를 붙인다) —
        # 내려받기가 시작되는 것(이름)과, 같은 주소를 머리를 붙여 받은 내용을 따로 본다. 실제 터널의 내려받기는 ui_real 이 아니라 사람이 본다
        with page.expect_download(timeout=30000) as dl:
            page.click('#lec-print-html')
        d = dl.value
        got = ctx.request.get(d.url)
        body = got.text() if got.ok else ''
        check('html로 저장 — 이 기기로 내려받는다 (문서 이름.html, 그림은 파일 안에)', d.suggested_filename == '구리-수요-전망.html' and '구리 수요 전망' in body
              and 'data:image/png;base64,' in body, (d.suggested_filename, got.status))
        page.locator('#lec-view').click(button='right', position={'x': 6, 'y': 6})
        page.locator('#lec-menu button', has_text='Word로 저장…').click()
        page.wait_for_selector('#lec-print:not([hidden])', timeout=5000)
        ok = until(page, lambda: page.is_enabled('#lec-print-docx') and page.is_hidden('#lec-print-wait'), 90000)
        if ok:
            with page.expect_download(timeout=60000) as dl:
                page.click('#lec-print-docx')
            d = dl.value
            got = ctx.request.get(d.url)
            check('Word로 저장 — docx 를 내려받는다', d.suggested_filename == '구리-수요-전망.docx' and got.ok and got.body()[:2] == b'PK', (d.suggested_filename, got.status))
        else:
            check('Word로 저장 — docx 를 내려받는다', False, page.inner_text('#lec-print-docx-info'))
            page.keyboard.press('Escape')
        check('— 프로젝트 폴더에는 아무것도 생기지 않았다', not list(proj.rglob('*.docx'))[1:] and not list(proj.rglob('*.html'))[1:],
              [str(x) for x in proj.rglob('*.docx')] + [str(x) for x in proj.rglob('*.html')])

        print('[7. 다른 프로젝트]')
        page.click('#lec-btn-open')
        pick = page.locator('#lec-fpick-list button', has_text='다른-프로젝트')
        expect(page, '폴더 열기 — 열 수 있는 곳의 폴더를 둘러보는 창 (D234 — 입력 창이 아니라)', lambda: page.is_visible('#lec-fpick') and pick.count() == 1,
               lambda: page.evaluate("() => document.querySelector('#lec-fpick-list')?.innerText"), ms=5000)
        pick.click()
        until(page, lambda: page.input_value('#lec-fpick-input') == str(other), 5000)
        page.click('#lec-fpick-open')
        expect(page, '— remote_roots 안의 폴더는 새 프로젝트 탭으로', lambda: page.locator('.lec-tab', has_text='다른-프로젝트').count() == 1, ms=10000)
        tabs_n = page.locator('.lec-tab').count()
        page.click('#lec-btn-open')
        until(page, lambda: page.is_visible('#lec-fpick') and page.input_value('#lec-fpick-input') == str(roots), 5000)
        page.fill('#lec-fpick-input', str(base / 'outside'))
        page.click('#lec-fpick-open')
        expect(page, '— 밖의 폴더는 열지 않고 까닭을 알린다 (remote_roots)', lambda: 'remote_roots' in (page.text_content('#lec-fpick-msg') or ''),
               lambda: page.text_content('#lec-fpick-msg'), ms=8000)
        page.keyboard.press('Escape')
        check('— 탭은 늘지 않는다', page.locator('.lec-tab').count() == tabs_n and page.is_hidden('#lec-fpick'))
        page.locator('.lec-tab', has_text='구리-리서치').click()
        page.wait_for_timeout(500)

        print('[8. 새 창·설명서]')
        open_doc('보고서/구리-수요-전망.md')
        h1_is('구리 수요 전망')
        page.click('.side-tabs button[data-tab="files"]')
        page.locator('#lec-tree .row[data-doc="보고서/구리-수요-전망.md"]').click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        with ctx.expect_page(timeout=10000) as got:
            page.locator('#lec-menu button', has_text='새 창에서 열기').click()
        solo = got.value
        solo.on('pageerror', lambda e: errors.append('새 창: ' + str(e)[:300]))
        ok = until(solo, lambda: solo.evaluate("() => document.querySelector('#lec-view h1')?.textContent.trim()") == '구리 수요 전망', 20000)
        check('새 창에서 열기 — 브라우저 창에 그 문서 (토큰을 받은 페이지)', ok, solo.url)
        solo.close()
        page.keyboard.press('F1')
        expect(page, 'F1 — 사용설명서가 보인다', lambda: page.evaluate("() => !!document.querySelector('.help-view, #lec-help:not([hidden]), #lec-view.help-view')")
               or '사용설명서' in page.inner_text('#lec-doctab-list'), ms=10000)

        print('[9. 마무리]')
        check('집 PC 에 닿는 요청을 보내지 않았다 (탐색기·외부 앱·AI 상태·원문)', not any(re.search(r'/api/(reveal|open-external|ai-status|raw|open-config|files/(copy|paste))', u) for u in sent),
              [u for u in sent if re.search(r'/api/(reveal|open-external|ai-status|raw)', u)])
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)

report()
