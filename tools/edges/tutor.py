"""따라 해 보기 (D242) — 과정 창 · 연습 폴더 만들기 · 과정마다 처음부터 끝까지 (사람이 하는 대로 누르고 친다).

AI 도구가 하는 일(파일 고치기)은 흉내 낸다: 터미널에는 기다리기만 하는 흉내(mini_ai)를 띄워 '바쁨' 을 만들고, AI 가 파일을 고치는 것은
시험이 연습 폴더의 파일을 직접 쓴다. 과제 카드의 지금 과제는 tutor.js 의 tutorNow() 로 본다."""
import json
import re
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, mini_ai, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-tutor-'))
NOW = "() => import('/static/js/tutor.js').then((m) => m.tutorNow())"
EMIT = "([name, data]) => import('/static/js/store.js').then((m) => m.emit(name, data))"
VIEW = "() => import('/static/js/store.js').then((m) => m.S.view ? m.S.view.type + ':' + (m.S.view.path || '') : '')"
TAB_ROOT = "() => import('/static/js/store.js').then((m) => m.S.tab?.root || '')"


def now(page):
    return page.evaluate(NOW)


def at(page, i, ms=8000):
    """지금 과제가 i 번째(0부터)가 될 때까지 — 마친 과제는 0.9초 뒤 다음으로 간다"""
    return until(page, lambda: (now(page) or {}).get('i') == i and not (now(page) or {}).get('passed'), ms=ms)


def step_text(page):
    return page.inner_text('#lec-tutor-card .lec-tutor-text') if page.is_visible('#lec-tutor-card .lec-tutor-text') else ''


def passed(page, i, name, ms=8000):
    """i 번째 과제를 마쳐 i+1 번째가 되었는지"""
    got = at(page, i + 1, ms)
    check(name, bool(got), f'{now(page)} · {step_text(page)[:80]}')
    return got


def open_tutor(page):
    page.evaluate(EMIT, ['tutor', None])
    page.wait_for_selector('#lec-tutor:not([hidden])')


def go(page, course):
    open_tutor(page)
    page.click(f'#lec-tutor-list li[data-id="{course}"] button[data-act="go"]')
    until(page, lambda: (now(page) or {}).get('course') == course, ms=10000)


def focus_doc(page):
    page.locator('#lec-content').focus()


def doc_line(page, text):
    """본문에서 그 글이 든 블록 (현재 줄로 누를 곳)"""
    return page.locator('#lec-view [data-lines]', has_text=text).last


def write_file(proj, rel, text):
    (proj / rel).write_text(text, encoding='utf-8', newline='\n')


def start_fake_ai(page, fake):
    if not page.is_visible('#lec-term .term-box:not([hidden])'):
        focus_doc(page)
        page.keyboard.press('Control+`')
    until(page, lambda: page.is_visible('#lec-term .term-box:not([hidden])'), ms=10000)
    page.wait_for_timeout(1500)
    page.locator('#lec-term .term-box:not([hidden])').first.click()
    page.keyboard.type(f'& "{sys.executable}" "{fake}"')
    page.keyboard.press('Enter')


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        proj = base / '내 일'
        proj.mkdir()
        (proj / '메모.md').write_text('# 메모\n\n내 프로젝트.\n', encoding='utf-8')
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'ko'}), encoding='utf-8')
        parent = base / '문서'
        parent.mkdir()
        fake = mini_ai(base)
        server, url, port = serve(proj, config)
        try:
            ctx = b.new_context(viewport={'width': 1500, 'height': 950})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.on('dialog', lambda d: d.accept())
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)

            print('[과정 창]')
            open_tutor(page)
            ids = page.eval_on_selector_all('#lec-tutor-list li[data-id]', 'els => els.map((e) => e.dataset.id)')
            order = json.loads((ROOT / 'web' / 'help' / 'tutorials' / 'index.json').read_text(encoding='utf-8'))
            check('과정 22개가 묶음별로 index.json 차례로 (D244)', len(ids) == 22 and ids[:3] == ['first-steps', 'reading', 'line-edit'] and ids[-1] == 'multi-ai'
                  and ids == [x for x in order if x in ids], ids)
            path_ids = page.eval_on_selector_all('#lec-tutor-path button[data-act="path"]', 'els => els.map((e) => e.dataset.id)')
            check('추천 길 다섯 — 처음이면 이 다섯 (D244)', path_ids == ['first-steps', 'ai-first', 'point-and-ask', 'reading', 'ask-explain'], path_ids)
            heads = page.eval_on_selector_all('#lec-tutor-list li.lec-tutor-head', 'els => els.map((e) => e.textContent.trim())')
            check('묶음 둘 — 기본 · AI', heads == ['기본 — 손으로', 'AI 와 함께'], heads)
            meta = page.inner_text('#lec-tutor-list li[data-id="point-and-ask"] .m')
            check('과정마다 시간 · 과제 수 · AI 요청 수', '10분' in meta and '과제 9개' in meta and 'AI 요청 3번' in meta, meta)
            check('연습 폴더가 아직 없다고', '아직 없습니다' in page.inner_text('#lec-tutor-where'))
            check("'처음 상태로' 는 연습 폴더가 생긴 뒤에", page.locator('#lec-tutor-list button[data-act="reset"]').count() == 0)
            check('Lectern 은 아직 아무 폴더도 만들지 않았다', list(parent.iterdir()) == [])

            print('[과정을 고르면 만들 자리를 묻는다]')
            page.click('#lec-tutor-list li[data-id="first-steps"] button[data-act="go"]')
            page.wait_for_selector('#lec-tutor-make:not([hidden])')
            check('— 기본 이름', page.input_value('#lec-tutor-name') == 'Lectern 연습', page.input_value('#lec-tutor-name'))
            check('— 기본 자리가 채워져 있다', bool(page.input_value('#lec-tutor-parent')), page.input_value('#lec-tutor-parent'))
            page.fill('#lec-tutor-parent', str(parent / '없는 곳'))
            page.click('#lec-tutor-create')
            expect(page, '없는 자리면 만들지 않고 알린다', lambda: page.is_visible('#lec-toast.error') and '만들지 못했습니다' in page.inner_text('#lec-toast'))
            check('— 만들기 칸은 그대로', page.is_visible('#lec-tutor-make'))
            page.fill('#lec-tutor-parent', str(parent))
            page.click('#lec-tutor-create')
            practice = parent / 'Lectern 연습'
            expect(page, '만들기 → 연습 폴더가 생기고 과정이 시작된다', lambda: (now(page) or {}).get('course') == 'first-steps', ms=15000)
            check('— 예제를 복사했다', (practice / 'README.md').is_file() and (practice / 'research' / '구리-시장-동향.md').is_file())
            check('— 과정용 파일은 따라-해-보기 폴더에', (practice / '따라-해-보기' / '점검-연습.md').is_file() and (practice / '따라-해-보기' / '한-줄-편집-연습.md').is_file())
            check('— 연습 폴더 표시', (practice / '.lectern' / 'practice.json').is_file())
            check('— 새 탭이 연습 폴더', page.evaluate(TAB_ROOT).lower().rstrip('\\/') == str(practice).lower(), page.evaluate(TAB_ROOT))
            expect(page, '— 과정의 첫 문서(README)가 열렸다', lambda: page.evaluate(VIEW) == 'doc:README.md', lambda: page.evaluate(VIEW))
            check('과제 카드가 보인다', page.is_visible('#lec-tutor-card'))
            check('— 1/10', '1/10' in page.inner_text('#lec-tutor-card .lec-tutor-n'), page.inner_text('#lec-tutor-card'))
            box = page.locator('#lec-tutor-card').bounding_box()
            panes = page.locator('#lec-panes').bounding_box()
            check('— 문서 칸의 오른쪽 아래', box and panes and box['x'] + box['width'] <= panes['x'] + panes['width'] and box['y'] + box['height'] <= panes['y'] + panes['height'] + 1, (box, panes))
            page.screenshot(path=str(ROOT / 'ui-shots' / 'tutor-card.png'))

            print('[첫걸음]')
            page.locator('#lec-tree .row', has_text='plans').first.locator('.name, .label, span').last.click()
            passed(page, 0, '1. 폴더 이름 → 폴더 개요')
            focus_doc(page)
            page.keyboard.press('Control+p')
            page.keyboard.type('구리-시장')
            page.wait_for_timeout(400)
            page.keyboard.press('Enter')
            passed(page, 1, '2. Ctrl+P 동향 Enter')
            page.locator('#lec-toc a', has_text='전망').first.click()
            passed(page, 2, '3. 목차의 절')
            focus_doc(page)
            page.keyboard.press('Alt+ArrowLeft')
            passed(page, 3, '4. Alt+←')
            page.click('#lec-code-head')
            passed(page, 4, '5. 코드 머리줄')
            page.click('#lec-docs-head')
            passed(page, 5, '6. 문서 머리줄')
            focus_doc(page)
            page.keyboard.press('Control+b')
            passed(page, 6, '7. Ctrl+B 숨기기')
            focus_doc(page)
            page.keyboard.press('Control+b')
            passed(page, 7, '8. Ctrl+B 보이기')
            focus_doc(page)
            page.keyboard.press('Control+/')
            passed(page, 8, '9. Ctrl+/ 단축키 표')
            page.keyboard.press('Escape')
            check('10. 확인할 것이 없는 과제는 했어요 단추', page.is_visible('#lec-tutor-card button[data-act="did"]'))
            page.click('#lec-tutor-card button[data-act="did"]')
            expect(page, '다 하면 마침 카드 — 다음 과정', lambda: page.locator('#lec-tutor-card button[data-act="next"]').count() > 0, ms=4000)
            check('— 다음은 추천 길의 AI 첫걸음 (D244)', 'AI 첫걸음' in page.inner_text('#lec-tutor-card button[data-act="next"]'), page.inner_text('#lec-tutor-card'))
            prog = json.loads((config / 'config.json').read_text(encoding='utf-8')).get('tutor_progress', {})
            check('진도가 설정에 남았다', prog.get('first-steps', {}).get('at') == 10, prog)

            print('[읽기 — 추천 길에서]')
            open_tutor(page)
            check('— 추천 길의 첫걸음은 마침 표시, 다음은 AI 첫걸음', 'done' in (page.get_attribute('#lec-tutor-path li:first-child', 'class') or '')
                  and page.locator('#lec-tutor-path li.next button[data-id="ai-first"]').count() == 1, page.inner_html('#lec-tutor-path')[:300])
            page.click('#lec-tutor-path button[data-id="reading"]')
            expect(page, '읽기가 시작되고 첫 문서가 열린다', lambda: (now(page) or {}).get('course') == 'reading' and page.evaluate(VIEW) == 'doc:research/구리-시장-동향.md', lambda: (now(page), page.evaluate(VIEW)))
            page.wait_for_selector('#lec-view table')
            doc_line(page, '평균 가격은 분기의').click()
            passed(page, 0, '1. 문단을 누르면 현재 줄')
            page.keyboard.press('ArrowDown')
            passed(page, 1, '2. ↓')
            page.keyboard.press('Control+ArrowDown')
            passed(page, 2, '3. Ctrl+↓')
            focus_doc(page)
            page.keyboard.press('Control+f')
            page.keyboard.type('재고')
            passed(page, 3, '4. Ctrl+F 재고')
            page.keyboard.press('Escape')
            focus_doc(page)
            page.keyboard.press('Control+Shift+f')
            page.wait_for_selector('#lec-search-input')
            page.keyboard.type('구리')
            passed(page, 4, '5. Ctrl+Shift+F 구리')
            page.click('.side-tabs button[data-tab="files"]')
            passed(page, 5, '6. 파일 탭으로')
            h = page.locator('#lec-view h2', has_text='월별 흐름').first
            h.scroll_into_view_if_needed()
            hb = h.bounding_box()
            page.mouse.move(hb['x'] + 30, hb['y'] + hb['height'] / 2)
            page.mouse.click(hb['x'] - 14, hb['y'] + hb['height'] / 2)
            passed(page, 6, '7. 제목 왼쪽 화살표로 접기')
            hb = h.bounding_box()
            page.mouse.click(hb['x'] - 14, hb['y'] + hb['height'] / 2)
            passed(page, 7, '8. 다시 펴기')
            doc_line(page, '평균 가격은 분기의').click()
            page.keyboard.press('Control+Enter')
            passed(page, 8, '9. Ctrl+Enter 하이라이트')
            page.keyboard.press('Escape')
            page.locator('#lec-view a', has_text='후속 과제').first.click()
            passed(page, 9, '10. 후속 과제 링크')
            focus_doc(page)
            page.keyboard.press('Alt+ArrowLeft')
            passed(page, 10, '11. Alt+← 로 돌아온다')
            check('읽기를 마쳤다', page.locator('#lec-tutor-card button[data-act="list"]').count() > 0)

            print('[한 줄 편집 — 과정 창에서]')
            go(page, 'line-edit')
            practice_doc = practice / '따라-해-보기' / '한-줄-편집-연습.md'
            expect(page, '연습 문서가 열린다', lambda: page.evaluate(VIEW) == 'doc:따라-해-보기/한-줄-편집-연습.md', lambda: page.evaluate(VIEW))
            page.wait_for_selector('#lec-view h2')
            doc_line(page, '구리 가격은 3분기에').click()
            page.keyboard.press('F2')
            passed(page, 0, '1. F2 로 칸')
            page.keyboard.press('End')
            page.keyboard.type(' (잠정)')
            page.keyboard.press('Enter')
            passed(page, 1, '2. 고치고 Enter — 저장')
            check('— 파일에', '9,400달러까지 올랐다. (잠정)' in practice_doc.read_text(encoding='utf-8'))
            focus_doc(page)
            page.keyboard.press('Control+z')
            passed(page, 2, '3. Ctrl+Z')
            doc_line(page, '재고는 석 달째').click()
            page.keyboard.press('Shift+Enter')
            page.wait_for_selector('#lec-view .lec-new-line')
            page.keyboard.type('전망은 다음 주에 쓴다.')
            page.keyboard.press('Enter')
            passed(page, 3, '4. Shift+Enter 로 새 줄')
            doc_line(page, '첫째 할 일').click()
            page.keyboard.press('Alt+ArrowUp')
            page.wait_for_timeout(200)
            check('— 처음 누름은 띠만 (파일 그대로)', '- 셋째 할 일\n- 첫째 할 일' in practice_doc.read_text(encoding='utf-8'))
            page.keyboard.press('Alt+ArrowUp')
            passed(page, 4, '5. Alt+↑ 두 번')
            doc_line(page, '이 줄은 지워도 된다').click()
            page.keyboard.press('Delete')
            page.wait_for_timeout(150)
            page.keyboard.press('Delete')
            passed(page, 5, '6. Delete 두 번')
            page.click('#lec-tutor-card button[data-act="did"]')
            at(page, 7)
            doc_line(page, '이 문장의').scroll_into_view_if_needed()
            r = page.evaluate("""(word) => { const w = document.createTreeWalker(document.querySelector('#lec-view'), NodeFilter.SHOW_TEXT);
              for (let n = w.nextNode(); n; n = w.nextNode()) { const k = n.data.indexOf(word); if (k < 0) continue;
                const r = document.createRange(); r.setStart(n, k); r.setEnd(n, k + word.length); const b = r.getBoundingClientRect();
                return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; } return null; }""", '낱말')
            page.mouse.dblclick(r['x'], r['y'])
            page.keyboard.press('b')
            passed(page, 7, '8. 낱말을 골라 B')
            text = practice_doc.read_text(encoding='utf-8')
            check('— 파일: 고친 것이 모두', '**낱말**' in text and '전망은 다음 주에 쓴다.' in text and '지워도 된다' not in text and '(잠정)' not in text, text)

            print("[과정 창 — '처음 상태로']")
            open_tutor(page)
            check('연습 폴더 자리가 보인다', str(practice) in page.inner_text('#lec-tutor-where'), page.inner_text('#lec-tutor-where'))
            check('마친 과정은 ✓', page.locator('#lec-tutor-list li[data-id="first-steps"].done').count() == 1 and page.locator('#lec-tutor-list li[data-id="line-edit"].done').count() == 1)
            page.click('#lec-tutor-list li[data-id="line-edit"] button[data-act="reset"]')
            expect(page, '처음 글로 돌아왔다', lambda: '**낱말**' not in practice_doc.read_text(encoding='utf-8') and '지워도 된다' in practice_doc.read_text(encoding='utf-8'))
            check('— 다른 파일은 그대로 (예제의 README)', (practice / 'README.md').is_file())
            page.click('#lec-tutor-list li[data-id="line-edit"] button[data-act="again"]')
            expect(page, "'처음부터' — 1번 과제부터", lambda: (now(page) or {}).get('course') == 'line-edit' and now(page).get('i') == 0)
            page.click('#lec-tutor-card button[data-act="stop"]')
            check('그만두기 — 카드가 닫힌다', not page.is_visible('#lec-tutor-card'))

            print('[AI 첫걸음 — AI 도구는 흉내, 파일 고치기는 시험이]')
            go(page, 'ai-first')
            report_doc = practice / 'reports' / '3분기-구리-구매-전략.md'
            focus_doc(page)
            page.keyboard.press('Control+`')
            passed(page, 0, '1. Ctrl+` 터미널', ms=15000)
            start_fake_ai(page, fake)
            passed(page, 1, '2. AI 도구를 띄우면 (터미널이 바쁨)', ms=15000)
            check("3. '요청 넣기' 단추와 요청 글", page.is_visible('#lec-tutor-card button[data-act="put"]') and '결론을 글머리 세 줄로' in page.inner_text('#lec-tutor-card .lec-tutor-put'))
            page.click('#lec-tutor-card button[data-act="put"]')
            passed(page, 2, "— 누르면 터미널에 (확인)")
            text = report_doc.read_text(encoding='utf-8')
            lines = text.split('\n')
            k = next(i for i, x in enumerate(lines) if x and not x.startswith('#') and i > 0)
            write_file(practice, 'reports/3분기-구리-구매-전략.md', '\n'.join(lines[:k + 1] + ['', '- 결론 하나', '- 결론 둘', '- 결론 셋'] + lines[k + 1:]))
            passed(page, 3, '4. AI 가 고치면 (밖에서 바뀜)', ms=10000)
            page.click('#lec-btn-changed')
            passed(page, 4, '5. 바뀜 단추')
            page.click('#lec-tutor-card button[data-act="did"]')
            expect(page, 'AI 첫걸음을 마쳤다 — 다음은 AI 묶음의 짚어서 맡기기', lambda: '짚어서 맡기기' in (page.inner_text('#lec-tutor-card') if page.is_visible('#lec-tutor-card button[data-act="next"]') else ''))

            print('[짚어서 맡기기]')
            page.click('#lec-tutor-card button[data-act="next"]')
            expect(page, '시작 — 문서가 열린다', lambda: (now(page) or {}).get('course') == 'point-and-ask' and page.evaluate(VIEW) == 'doc:research/구리-시장-동향.md')
            passed(page, 0, '1. AI 도구가 이미 떠 있으면 바로 넘어간다', ms=10000)
            page.wait_for_selector('#lec-view table')
            doc_line(page, '광산 가동률').click()
            page.keyboard.press('Shift+ArrowRight')
            passed(page, 1, '2. 표에서 Shift+→')
            page.keyboard.type("이 표에 '자료:' 줄이 없으면 넣어 줘.")
            page.keyboard.press('Enter')
            src = practice / 'research' / '구리-시장-동향.md'
            write_file(practice, 'research/구리-시장-동향.md', src.read_text(encoding='utf-8').replace('| 광산 가동률 (%) | 88.2 | 91.4 | +3.2%p |\n', '| 광산 가동률 (%) | 88.2 | 91.4 | +3.2%p |\n\n자료: 예제 (2026)\n', 1))
            passed(page, 2, '3. AI 가 표 아래에 자료 줄', ms=10000)
            doc_line(page, '평균 가격은 분기의').click()
            page.keyboard.press('Control+Shift+ArrowRight')
            doc_line(page, '자료: 예제').click()
            page.keyboard.press('Control+Shift+ArrowRight')
            passed(page, 3, '4. Ctrl+Shift+→ 두 곳')
            page.click('#lec-tutor-card button[data-act="did"]')
            at(page, 5)
            focus_doc(page)
            page.click('#lec-btn-ai')
            page.wait_for_selector('#lec-menu:not([hidden])')
            page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text='이 문서 가리키기').first.click()
            passed(page, 5, '6. AI 요청 › 이 문서 가리키기')
            page.click('#lec-tutor-card button[data-act="did"]')
            at(page, 7)
            page.click('#lec-term-new')
            passed(page, 7, '8. 터미널 + 로 둘째 터미널', ms=15000)
            page.wait_for_timeout(1200)
            doc_line(page, '평균 가격은 분기의').click()
            page.keyboard.press('Shift+2')
            passed(page, 8, '9. Shift+2 — 2번 터미널로')

            print('[물음과 풀이 — 첫 과제는 어느 터미널의 AI 도구든]')
            go(page, 'ask-explain')
            passed(page, 0, '1. 1번 터미널에 AI 도구가 떠 있다 (지금 터미널은 2번)', ms=10000)
            ask_doc = practice / '따라-해-보기' / '물음-연습.md'
            expect(page, '물음 연습 문서가 열린다', lambda: page.evaluate(VIEW) == 'doc:따라-해-보기/물음-연습.md', lambda: page.evaluate(VIEW))
            page.wait_for_selector('#lec-view h2')
            check('— 처음에는 물음이 없다', not page.is_visible('#lec-st-ask'))

            def mark(word):
                doc_line(page, word).scroll_into_view_if_needed()
                r = page.evaluate("""(word) => { const w = document.createTreeWalker(document.querySelector('#lec-view'), NodeFilter.SHOW_TEXT);
                  for (let n = w.nextNode(); n; n = w.nextNode()) { const k = n.data.indexOf(word); if (k < 0) continue;
                    const r = document.createRange(); r.setStart(n, k); r.setEnd(n, k + word.length); const b = r.getBoundingClientRect();
                    return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; } return null; }""", word)
                page.mouse.dblclick(r['x'], r['y'])
                page.keyboard.press('Shift+Slash')
            mark('백워데이션')
            passed(page, 1, '2. 백워데이션에 ?')
            check('— 고른 말만', '<mark class="ask">백워데이션</mark> 상태로' in ask_doc.read_text(encoding='utf-8'), ask_doc.read_text(encoding='utf-8'))
            mark('프리미엄')
            passed(page, 2, '3. 프리미엄에도 — 물음 2')
            page.click('#lec-st-ask')
            page.wait_for_selector('#lec-menu:not([hidden])')
            page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text='이 문서의 물음을').first.click()
            passed(page, 3, '4. 상태줄 물음 › 이 문서의 물음을 … 에')
            expl = practice / '풀이.md'
            row = next(i for i, x in enumerate(ask_doc.read_text(encoding='utf-8').split('\n')) if '백워데이션' in x) + 1
            write_file(practice, '풀이.md', expl.read_text(encoding='utf-8').rstrip('\n')
                       + f'\n\n## 백워데이션\n\n> 물음: 「백워데이션」 — [물음-연습.md {row}행](따라-해-보기/물음-연습.md)\n\n가까운 달의 값이 먼 달보다 비싼 상태다.\n'
                       + f'\n## 프리미엄\n\n> 물음: 「프리미엄」 — [물음-연습.md {row}행](따라-해-보기/물음-연습.md)\n\n거래소 값에 얹어 주는 웃돈이다.\n')
            passed(page, 4, '5. AI 가 풀이.md 에 풀이', ms=10000)
            expect(page, '— 물음이 ✓ (풀이 2)', lambda: '풀이 2' in page.inner_text('#lec-st-ask'), lambda: page.inner_text('#lec-st-ask'))
            page.click('#lec-st-ask')
            page.wait_for_selector('#lec-menu:not([hidden])')
            page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text='풀이 문서 열기').first.click()
            passed(page, 5, '6. 풀이 문서 열기')
            focus_doc(page)
            page.keyboard.press('Alt+ArrowLeft')
            page.wait_for_selector('#lec-st-ask:not([hidden])')
            page.click('#lec-st-ask')
            page.wait_for_selector('#lec-menu:not([hidden])')
            page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text='풀린 물음 지우기').first.click()
            passed(page, 6, '7. 풀린 물음 지우기 (글은 그대로)', ms=10000)
            check('— 글은 그대로', '구리 선물 곡선이 백워데이션 상태로 돌아섰다. 중국의 현물 프리미엄 상승도' in ask_doc.read_text(encoding='utf-8'), ask_doc.read_text(encoding='utf-8'))
            page.click('#lec-st-checked')
            page.wait_for_selector('#lec-menu:not([hidden])')
            page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text='확인함으로').first.click()
            passed(page, 7, '8. 확인함으로')

            print('[점검을 AI 와]')
            go(page, 'check-with-ai')
            lint_doc = practice / '따라-해-보기' / '점검-연습.md'
            passed(page, 0, '1. AI 도구', ms=10000)
            expect(page, '연습 문서에 점검할 곳이 여럿', lambda: page.is_visible('#lec-st-lint') and int(re.sub(r'\D', '', page.inner_text('#lec-st-lint')) or 0) >= 4, lambda: page.inner_text('#lec-st-lint'))
            page.click('#lec-st-lint')
            passed(page, 1, '2. 점검 누르기')
            items = page.inner_text('#lec-menu')
            check('— 강조글 오타 · 제목 건너뜀 · 글머리표 섞임 · 표의 칸 · 없는 절 링크', all(w in items for w in ['NOTES', '제목', '글머리', '칸', '#재고-추이']), items)
            page.locator('#lec-menu .menu-row', has_text='NOTES').locator('.menu-side').click()
            passed(page, 2, '3. 강조글 오타는 고치기 단추로')
            page.click('#lec-st-lint')
            page.wait_for_selector('#lec-menu:not([hidden])')
            page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text='목록을 터미널에 붙여 넣기').first.click()
            passed(page, 3, '4. 목록을 터미널에')
            fixed = lint_doc.read_text(encoding='utf-8').replace('#### 세부 사항', '### 세부 사항').replace('* 5월보다', '- 5월보다') \
                .replace('| 5월 | 250 |\n', '| 5월 | 250 | -9 |\n').replace('## 재고 표', '## 재고 추이')
            write_file(practice, '따라-해-보기/점검-연습.md', fixed)
            passed(page, 4, '5. AI 가 고치면 점검이 사라진다', ms=10000)
            check('— 상태줄에 점검이 없다', not page.is_visible('#lec-st-lint'), page.inner_text('#lec-st-lint') if page.is_visible('#lec-st-lint') else '')
            page.click('#lec-tutor-card button[data-act="did"]')

            print('[사용법 묻기]')
            go(page, 'ask-howto')
            passed(page, 0, '1. AI 도구', ms=10000)
            focus_doc(page)
            page.click('#lec-btn-ai')
            page.wait_for_selector('#lec-menu:not([hidden])')
            page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text='사용법 묻기').first.click()
            passed(page, 1, '2. AI 요청 › 사용법 묻기')
            page.keyboard.type('표를 옮기면 표 번호도 바뀌어?')
            page.keyboard.press('Enter')
            passed(page, 2, '3. 물음을 이어 쓰고 Enter')
            page.evaluate(EMIT, ['manual-page', '4.6'])   # AI 가 Lectern.exe --manual 로 띄운 것 (D241)
            passed(page, 3, '4. 설명서가 뜬다')
            page.keyboard.press('Escape')
            page.click('#lec-tutor-card button[data-act="did"]')
            at(page, 5)
            page.click('#lec-tutor-card button[data-act="did"]')
            expect(page, '마침 카드', lambda: page.locator('#lec-tutor-card button[data-act="list"]').count() > 0)
            prog = json.loads((config / 'config.json').read_text(encoding='utf-8')).get('tutor_progress', {})
            check('여덟 과정의 진도 (한 줄 편집은 처음부터 다시 해 1번)', {k: v.get('at') for k, v in prog.items()}
                  == {'first-steps': 10, 'reading': 11, 'line-edit': 0, 'ai-first': 6, 'point-and-ask': 9, 'ask-explain': 8, 'check-with-ai': 6, 'ask-howto': 6}, prog)
        finally:
            if errors:
                print('화면 오류:', errors[:5])
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base)

        print('[영어 화면 — 영어 과정과 영어 연습 파일]')
        base2 = Path(tempfile.mkdtemp(prefix='lec-tutor-en-'))
        proj = base2 / 'work'
        proj.mkdir()
        (proj / 'notes.md').write_text('# Notes\n\nMy project.\n', encoding='utf-8')
        config = base2 / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'en'}), encoding='utf-8')
        parent = base2 / 'docs'
        parent.mkdir()
        server, url, port = serve(proj, config)
        try:
            page = b.new_context(viewport={'width': 1500, 'height': 950}).new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.on('dialog', lambda d: d.accept())
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            open_tutor(page)
            heads = page.eval_on_selector_all('#lec-tutor-list li.lec-tutor-head', 'els => els.map((e) => e.textContent.trim())')
            check('묶음 이름이 영어', heads == ['Basics — by hand', 'With AI'], heads)
            titles = page.eval_on_selector_all('#lec-tutor-list .lec-tutor-go .t', 'els => els.map((e) => e.textContent.trim())')
            check('과정 이름이 영어 (….en.md)', titles[:3] == ['First steps', 'Reading', 'Line editing'], titles)
            check('창의 글이 영어', page.inner_text('#lec-tutor-title') == 'Tutorials' and 'No practice folder yet' in page.inner_text('#lec-tutor-where'), page.inner_text('#lec-tutor'))
            page.click('#lec-tutor-list li[data-id="line-edit"] button[data-act="go"]')
            page.wait_for_selector('#lec-tutor-make:not([hidden])')
            check('— 기본 이름도 영어', page.input_value('#lec-tutor-name') == 'Lectern practice', page.input_value('#lec-tutor-name'))
            page.fill('#lec-tutor-parent', str(parent))
            page.click('#lec-tutor-create')
            practice = parent / 'Lectern practice'
            expect(page, '만들기 → 영어 과정이 시작된다', lambda: (now(page) or {}).get('course') == 'line-edit', ms=15000)
            check('— 영어 연습 파일은 tutorial 폴더에, 한국어 것은 없다', (practice / 'tutorial' / 'check-practice.md').is_file() and not (practice / '따라-해-보기').exists()
                  and not (practice / 'tutorial' / 'en').exists(), [x.name for x in practice.iterdir()])
            expect(page, '— 영어 연습 문서가 열린다', lambda: page.evaluate(VIEW) == 'doc:tutorial/line-edit-practice.md', lambda: page.evaluate(VIEW))
            check('— 카드도 영어', 'Line editing' in page.inner_text('#lec-tutor-card') and 'Skip' in page.inner_text('#lec-tutor-card'), page.inner_text('#lec-tutor-card'))
            en_doc = practice / 'tutorial' / 'line-edit-practice.md'
            page.wait_for_selector('#lec-view h2')
            doc_line(page, 'Copper rose').click()
            page.keyboard.press('F2')
            passed(page, 0, 'en 1. F2')
            page.keyboard.press('End')
            page.keyboard.type(' (draft)')
            page.keyboard.press('Enter')
            passed(page, 1, 'en 2. (draft)')
            focus_doc(page)
            page.keyboard.press('Control+z')
            passed(page, 2, 'en 3. Ctrl+Z')
            doc_line(page, 'Stocks have fallen').click()
            page.keyboard.press('Shift+Enter')
            page.wait_for_selector('#lec-view .lec-new-line')
            page.keyboard.type('The outlook comes next week.')
            page.keyboard.press('Enter')
            passed(page, 3, 'en 4. Shift+Enter')
            doc_line(page, 'First task').click()
            page.keyboard.press('Alt+ArrowUp')
            page.wait_for_timeout(150)
            page.keyboard.press('Alt+ArrowUp')
            passed(page, 4, 'en 5. Alt+↑ 두 번')
            doc_line(page, 'You can delete this line').click()
            page.keyboard.press('Delete')
            page.wait_for_timeout(150)
            page.keyboard.press('Delete')
            passed(page, 5, 'en 6. Delete 두 번')
            page.click('#lec-tutor-card button[data-act="did"]')
            at(page, 7)
            doc_line(page, 'Make one word').scroll_into_view_if_needed()
            r = page.evaluate("""(word) => { const w = document.createTreeWalker(document.querySelector('#lec-view'), NodeFilter.SHOW_TEXT);
              for (let n = w.nextNode(); n; n = w.nextNode()) { const k = n.data.indexOf(word); if (k < 0) continue;
                const r = document.createRange(); r.setStart(n, k); r.setEnd(n, k + word.length); const b = r.getBoundingClientRect();
                return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; } return null; }""", ' word ')
            page.mouse.dblclick(r['x'], r['y'])
            page.keyboard.press('b')
            passed(page, 7, 'en 8. word 를 굵게')
            check('— 파일', '**word**' in en_doc.read_text(encoding='utf-8'), en_doc.read_text(encoding='utf-8'))

            print('[영어 — 점검을 AI 와 (지운 연습 파일은 과정을 시작할 때 채운다)]')
            (practice / 'tutorial' / 'check-practice.md').unlink()
            go(page, 'check-with-ai')
            check('— 지웠던 연습 파일이 다시 생겼다', (practice / 'tutorial' / 'check-practice.md').is_file())
            focus_doc(page)
            page.click('#lec-tutor-card button[data-act="skip"]')
            at(page, 1)
            expect(page, '연습 문서의 점검', lambda: page.is_visible('#lec-st-lint') and int(re.sub(r'\D', '', page.inner_text('#lec-st-lint')) or 0) >= 4, lambda: page.inner_text('#lec-st-lint') if page.is_visible('#lec-st-lint') else '-')
            page.click('#lec-st-lint')
            passed(page, 1, 'en 2. Check 누르기')
            page.locator('#lec-menu .menu-row', has_text='NOTES').locator('.menu-side').click()
            passed(page, 2, 'en 3. NOTES 고치기')
            page.click('#lec-st-lint')
            page.wait_for_selector('#lec-menu:not([hidden])')
            page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text='Paste the list into the terminal').first.click()
            passed(page, 3, 'en 4. 목록을 터미널에')
            lint_doc = practice / 'tutorial' / 'check-practice.md'
            fixed = lint_doc.read_text(encoding='utf-8').replace('#### Details', '### Details').replace('* That is', '- That is') \
                .replace('| May | 250 |\n', '| May | 250 | -9 |\n').replace('## Stock table', '## Stock trend')
            write_file(practice, 'tutorial/check-practice.md', fixed)
            passed(page, 4, 'en 5. AI 가 고치면 점검이 사라진다', ms=10000)
            check('— 상태줄에 점검이 없다', not page.is_visible('#lec-st-lint'))

            print('[영어 — 처음 상태로]')
            open_tutor(page)
            page.click('#lec-tutor-list li[data-id="line-edit"] button[data-act="reset"]')
            expect(page, '영어 연습 파일이 처음 글로', lambda: '**word**' not in en_doc.read_text(encoding='utf-8') and 'You can delete this line.' in en_doc.read_text(encoding='utf-8'))
        finally:
            check('화면 오류 없음 (영어)', not errors, errors[:3])
            stop(server, base2)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
