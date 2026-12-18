"""따라 해 보기 2차 (D244) — 새 과정 14개를 처음부터 끝까지 (사람이 하는 대로 누르고 친다), 추천 길, 설명서 쪽 끝 · 가이드 상태줄의 입구.

AI 도구가 하는 일은 흉내 낸다: 터미널에는 기다리기만 하는 흉내(mini_ai)를 띄워 '바쁨' 을 만들고, AI 가 파일을 고치는 것은 시험이 연습 폴더의
파일을 직접 쓴다. PDF 로 저장은 창(pywebview)에서만 되므로 이 브라우저 점검에서는 그 과제를 건너뛴다 (tools/real 에서 본다)."""
import json
import os
import re
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, mini_ai, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-tutor2-'))
NOW = "() => import('/static/js/tutor.js').then((m) => m.tutorNow())"
EMIT = "([name, data]) => import('/static/js/store.js').then((m) => m.emit(name, data))"
VIEW = "() => import('/static/js/store.js').then((m) => m.S.view ? m.S.view.type + ':' + (m.S.view.path || '') : '')"
BUSY = """() => Promise.all([import('/static/js/store.js'), import('/static/js/terminal.js')]).then(([st, tm]) =>
  Promise.all(tm.termsOf(st.S.tab).map((x) => tm.terminalBusy(x).catch(() => false))).then((r) => r.filter(Boolean).length))"""


def now(page):
    return page.evaluate(NOW)


def at(page, i, ms=8000):
    return until(page, lambda: (now(page) or {}).get('i') == i and not (now(page) or {}).get('passed'), ms=ms)


def step_text(page):
    return page.inner_text('#lec-tutor-card .lec-tutor-text') if page.is_visible('#lec-tutor-card .lec-tutor-text') else ''


def passed(page, i, name, ms=8000):
    got = at(page, i + 1, ms)
    check(name, bool(got), f'{now(page)} · {step_text(page)[:90]}')
    return got


def did(page, i, name):
    """확인할 것이 없는 과제 — 했어요"""
    at(page, i)
    ok = page.is_visible('#lec-tutor-card button[data-act="did"]')
    if ok:
        page.click('#lec-tutor-card button[data-act="did"]')
    check(name, ok and bool(at(page, i + 1) or finished(page)), step_text(page)[:80])


def skip(page, i, name):
    at(page, i)
    page.click('#lec-tutor-card button[data-act="skip"]')
    check(name, bool(at(page, i + 1) or finished(page)), step_text(page)[:80])


def finished(page):
    return page.locator('#lec-tutor-card button[data-act="list"], #lec-tutor-card button[data-act="next"]').count() > 0


def done(page, course):
    expect(page, f'{course} 을 마쳤다 — 마침 카드', lambda: finished(page), lambda: (now(page), step_text(page)[:80]))


def open_tutor(page):
    page.evaluate(EMIT, ['tutor', None])
    page.wait_for_selector('#lec-tutor:not([hidden])')


def go(page, course):
    open_tutor(page)
    page.click(f'#lec-tutor-list li[data-id="{course}"] button[data-act="go"]')
    until(page, lambda: (now(page) or {}).get('course') == course and (now(page) or {}).get('i') == 0, ms=10000)


def focus_doc(page):
    page.locator('#lec-content').focus()


def doc_line(page, text):
    return page.locator('#lec-view [data-lines]', has_text=text).last


def menu(page, label):
    page.wait_for_selector('#lec-menu:not([hidden])')
    page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text=label).first.click()


def write_file(proj, rel, text):
    """AI 도구가 고친 것처럼 — 과제가 시작할 때 찍는 파일의 처음 모습(스냅숏)이 먼저 찍히게 조금 기다린 뒤"""
    time.sleep(1.2)
    (proj / rel).write_text(text, encoding='utf-8', newline='\n')


def start_fake_ai(page, fake):
    if not page.is_visible('#lec-term'):
        focus_doc(page)
        page.keyboard.press('Control+`')
    until(page, lambda: page.locator('#lec-term .term-box:not([hidden])').count() > 0 and page.locator('#lec-term .term-box:not([hidden])').first.is_visible(), ms=10000)
    page.wait_for_timeout(1500)
    page.locator('#lec-term .term-box:not([hidden])').first.click()
    page.keyboard.type(f'& "{sys.executable}" "{fake}"')
    page.keyboard.press('Enter')


def f2(page, text=None):
    """(그 글이 든 줄을 누르고) F2 — 칸이 열릴 때까지 조금 기다린다 (docedit 과 같게)"""
    if text:
        doc_line(page, text).click()
    page.keyboard.press('F2')
    page.wait_for_timeout(450)


def edit_line(page, text, new_text):
    """그 글이 든 줄을 F2 로 열고 글을 통째로 바꿔 Enter"""
    f2(page, text)
    page.keyboard.press('Control+a')
    page.keyboard.type(new_text)
    page.keyboard.press('Enter')
    page.wait_for_timeout(600)


def tree_row(page, rel):
    """트리의 그 문서 줄 — 접힌 폴더는 펼친다"""
    parts = rel.split('/')
    for i in range(1, len(parts)):
        d = '/'.join(parts[:i])
        row = page.locator(f'#lec-tree .row[data-dir="{d}"]')
        if row.count() and page.locator(f'#lec-tree .row[data-dir="{d}"] .caret.open').count() == 0:
            row.first.locator('.caret').click()
            page.wait_for_timeout(250)
    row = page.locator(f'#lec-tree .row.file[data-doc="{rel}"]').first
    row.scroll_into_view_if_needed()
    return row


def others_row(page, folder, name):
    """'자료' 목록의 그 파일 — 접힌 폴더는 펼친다"""
    if not page.is_visible('#lec-others-list'):
        page.click('#lec-others-head')
    row = page.locator('#lec-others-list .row', has_text=name).first
    if not row.is_visible():
        page.locator('#lec-others-list .row', has_text=folder).first.locator('.caret').click()
        page.wait_for_timeout(300)
    row.scroll_into_view_if_needed()
    return row


def ensure_ai(page, fake):
    """1번 터미널에 AI 도구 흉내가 떠 있게 — 이미 바쁘면 그대로"""
    if not page.is_visible('#lec-term'):
        focus_doc(page)
        page.keyboard.press('Control+`')
        page.wait_for_timeout(1200)
    if page.evaluate(BUSY) == 0:
        start_fake_ai(page, fake)
        until(page, lambda: page.evaluate(BUSY) > 0, ms=15000)


def put(page, filt, then=None):
    """현재 줄에서 / — 넣기 창에서 거르고 Enter (then: 다음 창에서 할 일)"""
    page.keyboard.press('/')
    page.wait_for_selector('#lec-put:not([hidden])')
    page.keyboard.type(filt)
    page.wait_for_timeout(200)
    page.keyboard.press('Enter')
    if then:
        then()


def c00(page, practice, fake):
    research = practice / 'research' / '구리-시장-동향.md'
    expect(page, '— 첫 문서', lambda: page.evaluate(VIEW) == 'doc:research/구리-시장-동향.md')
    page.wait_for_selector('#lec-view table')
    first = doc_line(page, '2분기 구리 가격은')
    box = first.bounding_box()
    page.mouse.dblclick(box['x'] + box['width'] * 0.75, box['y'] + 10)
    page.keyboard.press('m')
    passed(page, 0, '1. 두 번 눌러 고르고 M — 형광펜', ms=10000)
    check('— 파일에 <mark>', re.search(r'<mark(?: class="(?:green|pink|blue)")?>', research.read_text(encoding='utf-8')) is not None)
    page.click('#lec-work-head')
    passed(page, 1, '2. 작업 묶음')
    page.locator('#lec-view h1').first.click()
    page.keyboard.press('F8')
    passed(page, 2, '3. F8 다음 형광펜')
    page.click('#lec-docs-head')
    passed(page, 3, '4. 문서 묶음으로')
    focus_doc(page)
    page.keyboard.press('Alt+m')
    passed(page, 4, '5. Alt+M 메모')
    page.click('#lec-notes-new')
    page.locator('#lec-notes-list .note-body').first.fill('재고 숫자는 주간 회의에서 다시 보기')
    passed(page, 5, '6. 새 메모에 재고')
    page.keyboard.press('Escape')
    if page.is_visible('#lec-notes'):
        page.click('#lec-btn-notes')
    passed(page, 6, '7. Esc 로 닫기')
    page.locator('#lec-view h2', has_text='요약').first.click()
    page.keyboard.press('Alt+c')
    passed(page, 7, '8. 제목에서 Alt+C — 절 담기', ms=10000)
    chart = page.locator('#lec-view [data-lines]:has(svg.marks)').first
    chart.scroll_into_view_if_needed()
    chart.click(button='right', position={'x': 30, 'y': 30})
    menu(page, '담기')
    passed(page, 8, '9. 차트 담기', ms=10000)
    page.click('.side-tabs button[data-tab="basket"]')
    passed(page, 9, '10. 리서치 탭')
    page.locator('#lec-basket .row.bk-box').first.click()
    passed(page, 10, '11. 근거함을 펼친다', ms=10000)
    done(page, 'marks-notes')
    page.click('.side-tabs button[data-tab="files"]')



def c01(page, practice, fake):
    go(page, 'data-view')
    others_row(page, 'data', '월별-가격.csv').click()
    passed(page, 0, '1. 자료 목록에서 CSV', ms=10000)
    page.wait_for_selector('#lec-view .csv-filter input')
    page.locator('#lec-view .csv-filter input').nth(1).fill('>10000')
    passed(page, 1, '2. 거르기 >10000')
    page.locator('#lec-view .csv-head th[data-col]').nth(1).click()
    passed(page, 2, '3. 머리행 정렬')
    if not page.is_visible('#lec-view .csv-stats'):
        page.click('#lec-view .csv-stats-toggle input')
    passed(page, 3, '4. 통계')
    others_row(page, '따라-해-보기', '연습-보고서.pdf').click()
    passed(page, 4, '5. 연습 PDF 를 연다', ms=15000)
    page.wait_for_selector('#lec-view .pdf-pg .textLayer span', timeout=20000)
    focus_doc(page)
    page.keyboard.press('Control+f')
    page.fill('#lec-find-input', '재고')
    passed(page, 5, '6. PDF 에서 찾기')
    page.keyboard.press('Escape')
    page.wait_for_selector('#lec-view .pdf-pg[data-n="2"] .textLayer span', timeout=20000)
    span = page.locator('#lec-view .pdf-pg[data-n="2"] .textLayer span').nth(1)
    span.scroll_into_view_if_needed()
    sb = span.bounding_box()
    page.mouse.move(sb['x'] + 2, sb['y'] + sb['height'] / 2)
    page.mouse.down()
    page.mouse.move(sb['x'] + sb['width'] - 2, sb['y'] + sb['height'] / 2, steps=5)
    page.mouse.up()
    page.keyboard.press('Alt+c')
    passed(page, 6, '7. PDF 의 고른 글 담기', ms=10000)
    page.click('#lec-docs-head')
    passed(page, 7, '8. 문서 묶음으로')
    done(page, 'data-view')



def c02(page, practice, fake):
    go(page, 'insert')
    ins = practice / '따라-해-보기' / '넣기-연습.md'
    expect(page, '— 연습 문서', lambda: page.evaluate(VIEW) == 'doc:따라-해-보기/넣기-연습.md')
    doc_line(page, '7월과 8월에 나눠').click()
    page.keyboard.press('/')
    passed(page, 0, '1. / 넣기 창')
    page.keyboard.type('표')
    page.wait_for_timeout(200)
    page.keyboard.press('Enter')
    page.wait_for_timeout(300)
    page.keyboard.press('Enter')   # 크기 3x4
    passed(page, 1, '2. 표 — 캡션과 자료 줄', ms=10000)
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)
    doc_line(page, '3분기에는 구리 가격의').click()
    put(page, 'ㄱㅈ')
    page.wait_for_timeout(300)
    if page.is_visible('#lec-put:not([hidden])'):
        page.keyboard.press('Enter')
    page.wait_for_timeout(300)
    page.keyboard.type('계약 전에 운송비를 확인한다')
    page.keyboard.press('Enter')
    passed(page, 2, '3. ㄱㅈ — 강조글', ms=10000)
    page.keyboard.press('Escape')
    f2(page, '3분기에는 구리 가격의')
    page.keyboard.press('Control+End')
    page.keyboard.press('Control+Alt+f')
    page.wait_for_selector('#lec-put:not([hidden])', timeout=3000)
    page.keyboard.type('예제용 전망이다')
    page.keyboard.press('Enter')
    page.wait_for_timeout(900)
    passed(page, 3, '4. Ctrl+Alt+F — 주', ms=10000)
    page.keyboard.press('Escape')
    f2(page, '견적을 다시 받는다')
    page.keyboard.press('Control+End')
    page.keyboard.type(' 마감 ')
    page.keyboard.press('Control+;')
    page.wait_for_selector('#lec-datepick:not([hidden])', timeout=3000)
    page.keyboard.press('Enter')
    page.wait_for_timeout(400)
    page.keyboard.press('Enter')
    passed(page, 4, '5. Ctrl+; 날짜', ms=10000)
    page.keyboard.press('Escape')
    doc_line(page, '견적을 다시 받는다').click()
    put(page, '박스')
    passed(page, 5, '6. 박스글', ms=10000)
    page.keyboard.press('Escape')
    doc_line(page, '견적을 다시 받는다').click()
    put(page, 'ㅉㄴ')
    passed(page, 6, '7. 쪽 나눔', ms=10000)
    done(page, 'insert')
    page.keyboard.press('Escape')



def c03(page, practice, fake):
    go(page, 'numbering')
    num = practice / '따라-해-보기' / '번호-연습.md'
    expect(page, '— 연습 문서', lambda: page.evaluate(VIEW) == 'doc:따라-해-보기/번호-연습.md')
    doc_line(page, '거래소 재고는').click()
    page.keyboard.press('/')
    page.wait_for_selector('#lec-put:not([hidden])')
    page.keyboard.type('표')
    page.wait_for_timeout(200)
    page.keyboard.press('Enter')
    page.wait_for_timeout(300)
    page.keyboard.press('Enter')
    passed(page, 0, '1. 앞에 표를 넣으면 뒤 번호와 링크가 밀린다', ms=10000)
    text = num.read_text(encoding='utf-8')
    check('— 링크 [표 2]·[표 3]', '[표 2](#표-2)' in text and '[표 3](#표-3)' in text, text[:400])
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)
    page.locator('#lec-view a[href^="#"]', has_text='표 3').first.click()
    passed(page, 1, '2. 링크를 누른다')
    focus_doc(page)
    page.keyboard.press('Control+z')
    passed(page, 2, '3. Ctrl+Z — 처음으로', ms=10000)
    check('— 처음 글', '[표 1](#표-1)' in num.read_text(encoding='utf-8') and '표 3.' not in num.read_text(encoding='utf-8'))
    doc_line(page, '계약 전에 두 공급사').click()
    page.keyboard.press('/')
    page.wait_for_selector('#lec-put:not([hidden])')
    page.keyboard.type('상호')
    page.wait_for_timeout(200)
    page.keyboard.press('Enter')
    page.wait_for_timeout(500)
    page.wait_for_selector('#lec-put:not([hidden])')
    page.keyboard.type('그림 1')
    page.wait_for_timeout(200)
    page.keyboard.press('Enter')
    page.wait_for_timeout(500)
    if (now(page) or {}).get('i') == 3:
        page.keyboard.press('Enter')   # 칸이 열려 있으면 저장
    passed(page, 3, '4. 상호 참조 — 그림 1', ms=10000)
    page.keyboard.press('Escape')
    doc_line(page, '따라 해 보기의 \'번호와 참조\'').click()
    page.keyboard.press('/')
    page.wait_for_selector('#lec-put:not([hidden])')
    page.keyboard.type('목차')
    page.wait_for_timeout(200)
    page.keyboard.press('Enter')
    passed(page, 4, '5. 목차', ms=10000)
    done(page, 'numbering')
    page.keyboard.press('Escape')



def c04(page, practice, fake):
    go(page, 'doc-check')
    chk = practice / '따라-해-보기' / '문서-점검-연습.md'
    expect(page, '— 점검할 곳이 있다', lambda: page.is_visible('#lec-st-lint'), ms=10000)
    # 숫자 대조는 나중에 와서 5곳 → 6곳이 된다 — 다 온 뒤에 읽는다
    until(page, lambda: re.sub(r'\D', '', page.inner_text('#lec-st-lint')) == '6', ms=10000)
    lint_text = page.inner_text('#lec-st-lint')
    page.click('#lec-st-lint')
    passed(page, 0, '1. 점검을 누른다')
    listing = page.inner_text('#lec-menu') if page.is_visible('#lec-menu') else ''
    for want in ('가로줄이 아니라 제목', '글머리표가 앞 항목', '제목 수준을 건너뜁니다', '205'):
        check(f'— 목록에 {want}', want in listing, listing[:600])
    check('— 점검은 과정이 고치는 것만 (글버릇 같은 다른 것이 섞이지 않게)', re.sub(r'\D', '', lint_text) == '6' and '글이 없는 절' in listing, f'{lint_text} · {listing[:800]}')
    page.locator('#lec-menu .menu-row', has_text='가로줄이 아니라 제목').locator('.menu-side').first.click()
    passed(page, 1, '2. 고치기 — 빈 줄', ms=10000)
    page.click('#lec-st-lint')
    page.locator('#lec-menu .menu-row', has_text='글머리표가 앞 항목').locator('.menu-side').first.click()
    passed(page, 2, '3. 고치기 — 글머리표', ms=10000)
    page.keyboard.press('Escape')
    f2(page, '세부 사항')
    page.keyboard.press('Control+Alt+3')
    page.wait_for_timeout(300)
    page.keyboard.press('Enter')
    passed(page, 3, '4. F2 → Ctrl+Alt+3 — 제목 수준', ms=10000)
    page.keyboard.press('Escape')
    page.locator('#lec-view td', has_text='205').first.click()
    f2(page)
    page.keyboard.press('Tab')
    page.wait_for_timeout(200)
    page.keyboard.press('Control+a')
    page.keyboard.type('250')
    page.keyboard.press('Enter')
    passed(page, 4, '5. F2 — 숫자 대조', ms=10000)
    page.keyboard.press('Escape')
    passed(page, 5, '6. 점검이 사라진다', ms=10000)
    done(page, 'doc-check')



def c05(page, practice, fake):
    go(page, 'slides')
    expect(page, '— 연습 슬라이드', lambda: page.evaluate(VIEW) == 'doc:따라-해-보기/슬라이드-연습.md' and page.is_visible('#lec-st-sorter'), ms=10000)
    page.click('#lec-st-sorter')
    passed(page, 0, '1. 장 모아 보기')
    page.keyboard.press('Escape')
    did(page, 1, '2. 장으로 가기 — 했어요')
    page.click('#lec-st-structure')
    passed(page, 2, '3. 구조 보기')
    page.click('#lec-st-structure')
    edit_line(page, '재고 추이', '## 재고가 석 달째 줄었다')
    passed(page, 3, '4. F2 — 장 제목', ms=10000)
    page.keyboard.press('Escape')
    doc_line(page, '8월 첫 주 회의').click()
    page.keyboard.press('Control+m')
    passed(page, 4, '5. Ctrl+M 템플릿 창', ms=10000)
    page.keyboard.press('Enter')
    passed(page, 5, '6. 템플릿을 고르면 새 장', ms=10000)
    page.keyboard.press('Escape')
    expect(page, '— 넘친 장이 있어 점검이 보인다', lambda: page.is_visible('#lec-st-check'), ms=15000)
    page.click('#lec-st-check')
    passed(page, 6, '7. 점검')
    page.keyboard.press('Escape')
    page.locator('#lec-view h1', has_text='3분기 구리 구매').first.click()
    page.keyboard.press('Shift+F5')
    passed(page, 7, '8. Shift+F5 발표', ms=10000)
    page.keyboard.press('ArrowRight')
    passed(page, 8, '9. → 다음 장')
    page.keyboard.press('Escape')
    passed(page, 9, '10. Esc 로 끝냄')
    done(page, 'slides')



def c06(page, practice, fake):
    go(page, 'export')
    expect(page, '— 보고서', lambda: page.evaluate(VIEW) == 'doc:reports/3분기-구리-구매-전략.md', ms=10000)
    page.wait_for_timeout(800)
    page.click('#lec-btn-export')
    passed(page, 0, '1. 내보내기 메뉴')
    menu(page, 'html로 저장…')
    passed(page, 1, '2. 내보내기 창', ms=10000)
    page.wait_for_selector('#lec-print-html:not([hidden]):not([disabled])', timeout=30000)
    page.click('#lec-print-html')
    passed(page, 2, '3. html 로 저장 (브라우저는 내려받기)', ms=15000)
    skip(page, 3, '4. PDF 는 창에서만 — 건너뛰기')
    page.click('#lec-btn-export')
    menu(page, 'Word로 저장…')
    ok = until(page, lambda: page.is_visible('#lec-print-docx:not([hidden]):not([disabled])'), ms=60000)
    if ok:
        page.click('#lec-print-docx')
        passed(page, 4, '5. Word 로 저장', ms=15000)
    else:
        print('  (Word 를 만들지 못하는 환경 — 건너뜀)', page.inner_text('#lec-print')[:200])
        page.keyboard.press('Escape')
        skip(page, 4, '5. Word — 건너뛰기')
    did(page, 5, '6. 열어 보기 — 했어요')
    done(page, 'export')



def c07(page, practice, fake):
    go(page, 'keyboard')
    keys = practice / 'guide' / '단축키-연습' / '연습-문서.md'
    expect(page, '— 연습 문서', lambda: page.evaluate(VIEW) == 'doc:guide/단축키-연습/연습-문서.md', ms=10000)
    focus_doc(page)
    page.keyboard.press('Control+p')
    page.wait_for_selector('#lec-palette:not([hidden])')
    page.keyboard.type('동향')
    page.wait_for_timeout(400)
    page.keyboard.press('Enter')
    passed(page, 0, '1. Ctrl+P', ms=10000)
    focus_doc(page)
    page.keyboard.press('Control+p')
    page.wait_for_selector('#lec-palette:not([hidden])')
    page.keyboard.type('단축키 연습')
    page.wait_for_timeout(400)
    page.keyboard.press('Enter')
    passed(page, 1, '2. Ctrl+P 로 연습 문서에 돌아온다', ms=10000)
    focus_doc(page)
    page.keyboard.press('Control+g')
    page.keyboard.type('23')
    page.keyboard.press('Enter')
    passed(page, 2, '3. Ctrl+G')
    doc_line(page, '구리 가격은 3분기에').click()
    page.keyboard.press('Shift+ArrowDown')
    passed(page, 3, '4. Shift+↓')
    page.keyboard.press('Control+Enter')
    passed(page, 4, '5. Ctrl+Enter')
    page.keyboard.press('Escape')
    page.keyboard.press('Escape')
    doc_line(page, '이 문장 끝에 낱말을').click()
    page.keyboard.press('Enter')
    page.wait_for_timeout(450)
    page.keyboard.press('Control+End')
    page.keyboard.type(' 더')
    page.keyboard.press('Enter')
    passed(page, 5, '6. Enter 로 고치고 저장', ms=10000)
    page.keyboard.press('Escape')
    doc_line(page, '옮길 줄 하나').click()
    page.keyboard.press('Alt+ArrowDown')
    page.keyboard.press('Alt+ArrowDown')
    passed(page, 6, '7. Alt+↓ 두 번 — 옮기기', ms=10000)
    page.keyboard.press('Escape')
    doc_line(page, '제목으로 바꿀 줄').click()
    page.keyboard.press('.')
    page.wait_for_timeout(300)
    page.keyboard.type('제목 3')
    page.wait_for_timeout(200)
    page.keyboard.press('Enter')
    passed(page, 7, '8. . 바꾸기 — 제목', ms=10000)
    focus_doc(page)
    page.keyboard.press('Control+z')
    passed(page, 8, '9. Ctrl+Z', ms=10000)
    page.keyboard.press('Control+/')
    passed(page, 9, '10. Ctrl+/ 단축키 표')
    page.keyboard.press('Escape')
    did(page, 10, '11. F1 — 했어요')
    done(page, 'keyboard')



def c08(page, practice, fake):
    go(page, 'fix-selected')
    pick = practice / '따라-해-보기' / '고른-곳-연습.md'
    ensure_ai(page, fake)
    passed(page, 0, '1. AI 도구가 뜬다', ms=20000)
    doc_line(page, '가 공급사는 6월').click()
    for _ in range(3):
        page.keyboard.press('Shift+ArrowDown')
    page.keyboard.press('Shift+ArrowRight')
    passed(page, 1, '2. 넉 줄을 골라 Shift+→', ms=10000)
    text = pick.read_text(encoding='utf-8')
    write_file(practice, '따라-해-보기/고른-곳-연습.md', re.sub(r'- 가 공급사는.*?- 납기는 3주라고 했다\.', '가 공급사의 6월 견적은 톤당 11,180 달러이고 운송비 60 달러는 따로, 납기는 3주다.', text, flags=re.S))
    passed(page, 2, '3. AI 가 줄인다 (밖에서 바뀜)', ms=10000)
    page.wait_for_timeout(1500)
    focus_doc(page)
    page.keyboard.press('F7')
    passed(page, 3, '4. F7')
    page.locator('#lec-view td').filter(has_text=re.compile(r'^다$')).first.click()
    page.keyboard.press('Shift+ArrowRight')
    passed(page, 4, '5. 표의 행 하나', ms=10000)
    write_file(practice, '따라-해-보기/고른-곳-연습.md', pick.read_text(encoding='utf-8').replace('| 11,250 |', '| 11,210 |'))
    passed(page, 5, '6. AI 가 합계를 고친다', ms=10000)
    did(page, 6, '7. 읽고 했어요')
    done(page, 'fix-selected')



def c09(page, practice, fake):
    go(page, 'teach-ai')
    expect(page, '— CLAUDE.md 에서 시작', lambda: page.evaluate(VIEW) == 'doc:CLAUDE.md', ms=10000)
    focus_doc(page)
    page.keyboard.press('Control+,')
    page.wait_for_selector('#lec-settings:not([hidden])')
    page.locator('#lec-settings [data-set="ai"], #lec-settings .set-nav button', has_text='AI 도구').first.click()
    passed(page, 0, '1. 설정 창의 한눈에', ms=10000)
    page.wait_for_selector('#lec-aiov .ai-go')
    page.locator('#lec-aiov .ai-go').first.click()
    passed(page, 1, '2. 문서 규칙을 누른다')
    page.click('#lec-settings-raw')
    passed(page, 2, '3. 설정 원문 보기', ms=10000)
    page.keyboard.press('Escape')
    page.keyboard.press('Escape')
    if page.is_visible('#lec-settings'):
        page.keyboard.press('Escape')
    tree_row(page, 'CLAUDE.md').click()
    passed(page, 3, '4. CLAUDE.md', ms=10000)
    ensure_ai(page, fake)
    passed(page, 4, '5. AI 도구가 떠 있다', ms=15000)
    page.click('#lec-tutor-card button[data-act="put"]')
    passed(page, 5, '6. 요청 넣기')
    did(page, 6, '7. 답을 견줘 보고 했어요')
    done(page, 'teach-ai')



def c10(page, practice, fake):
    go(page, 'polish-voice')
    polish = practice / '따라-해-보기' / '다듬기-연습.md'
    ensure_ai(page, fake)
    passed(page, 0, '1. AI 도구가 떠 있다', ms=15000)
    page.wait_for_timeout(600)
    page.click('#lec-btn-ai')
    menu(page, '다듬기 점검 요청')
    passed(page, 1, '2. 다듬기 점검 요청', ms=10000)
    write_file(practice, '따라-해-보기/다듬기-연습.md', polish.read_text(encoding='utf-8').replace('두번째', '두 번째').replace('검토 하기로', '검토하기로'))
    passed(page, 2, '3. AI 가 고른 것만 고친다', ms=10000)
    did(page, 3, '4. F7 로 읽고 했어요')
    page.click('#lec-btn-ai')
    menu(page, '내 문체 견본으로 보내기')
    passed(page, 4, '5. 내 문체 견본으로 보내기', ms=10000)
    write_file(practice, '따라-해-보기/내-문체-초안.md', '# 내 문체 초안\n\n## 지킬 것\n\n- 결론을 먼저.\n\n## 참고할 것\n\n- 숫자는 단위와 함께.\n\n## 따라 하지 않을 것\n\n- 진행을 하다.\n')
    passed(page, 5, '6. 연습 폴더 안에 초안', ms=10000)
    expect(page, '— 마지막 과제는 초안을 연다', lambda: page.evaluate(VIEW) == 'doc:따라-해-보기/내-문체-초안.md', ms=10000)
    did(page, 6, '7. 읽고 했어요')
    done(page, 'polish-voice')



def c11(page, practice, fake):
    go(page, 'ai-slides')
    ensure_ai(page, fake)
    passed(page, 0, '1. AI 도구가 떠 있다', ms=15000)
    tree_row(page, 'research/구리-시장-동향.md').click(button='right')
    menu(page, 'Lectern 슬라이드로 바꾸기 요청')
    passed(page, 1, '2. 트리 우클릭 — 슬라이드로 바꾸기 요청', ms=10000)
    deck = '---\nmarp: true\n---\n\n# 구리 시장 동향\n\n---\n\n## 재고는 줄고 가격은 올랐다\n\n' + '\n'.join(f'- 줄 {i} 이 장에는 글이 아주 많아서 넘친다' for i in range(30)) + '\n\n---\n\n## 끝\n'
    write_file(practice, 'research/구리-발표.md', deck)
    passed(page, 2, '3. AI 가 슬라이드를 만든다', ms=10000)
    tree_row(page, 'research/구리-발표.md').click()
    passed(page, 3, '4. 새 슬라이드를 연다', ms=10000)
    did(page, 4, '5. 고를 장을 정했다')
    page.locator('#lec-view h2', has_text='재고는 줄고').first.click(button='right')
    menu(page, '이 장 다듬기')
    passed(page, 5, '6. 이 장 다듬기', ms=10000)
    write_file(practice, 'research/구리-발표.md', deck.replace('\n'.join(f'- 줄 {i} 이 장에는 글이 아주 많아서 넘친다' for i in range(30)), '- 재고 석 달째 감소\n- 가격 6월 최고'))
    passed(page, 6, '7. AI 가 그 장을 고친다', ms=10000)
    page.locator('#lec-view h1').first.click()
    page.keyboard.press('Shift+F5')
    passed(page, 7, '8. 발표', ms=10000)
    page.keyboard.press('Escape')
    done(page, 'ai-slides')



def c12(page, practice, fake):
    go(page, 'activity-resume')
    page.click('#lec-btn-activity')
    passed(page, 0, '1. 한 일', ms=15000)
    if page.locator('#lec-view .act-toggle').count():
        page.locator('#lec-view .act-toggle').first.click()
        passed(page, 1, '2. 요청 펼치기')
    else:
        skip(page, 1, '2. 세션이 없으면 건너뛰기 (점검의 Claude 기록은 비어 있다)')
    did(page, 2, '3. AI 도구를 끝냈다')
    page.evaluate(EMIT, ['term-paste', 'claude --resume 0f1e2d3c'])   # 이어 하기 단추와 같은 길 (점검에는 세션이 없다)
    passed(page, 3, '4. 이어 하기 — 명령이 터미널에', ms=10000)
    page.locator('#lec-term .term-box:not([hidden])').first.click()
    page.keyboard.press('Control+c')   # 점검에는 이을 세션이 없다 — 넣은 명령을 지우고 흉내를 띄운다
    page.wait_for_timeout(600)
    ensure_ai(page, fake)
    passed(page, 4, '5. 이어진 세션 (AI 도구가 떠 있다)', ms=15000)
    did(page, 5, '6. 답을 읽고 했어요')
    done(page, 'activity-resume')



def c13(page, practice, fake):
    go(page, 'multi-ai')
    expect(page, '— 동시-작업-1', lambda: page.evaluate(VIEW) == 'doc:따라-해-보기/동시-작업-1.md', ms=10000)
    ensure_ai(page, fake)
    passed(page, 0, '1. AI 도구가 떠 있다', ms=15000)
    page.click('#lec-term-new')
    page.wait_for_timeout(1500)
    start_fake_ai(page, fake)
    passed(page, 1, '2. 둘째 터미널에도 AI 도구', ms=20000)
    page.wait_for_selector('#lec-view table')
    doc_line(page, '259').click()
    page.keyboard.press('Shift+1')
    passed(page, 2, '3. Shift+1 — 1번 터미널', ms=10000)
    tree_row(page, '따라-해-보기/동시-작업-2.md').click()
    page.wait_for_selector('#lec-view table')
    page.wait_for_timeout(500)
    doc_line(page, '10,820').click()
    page.keyboard.press('Shift+2')
    passed(page, 3, '4. 동시-작업-2 에서 Shift+2', ms=10000)
    page.click('#lec-btn-gather')
    passed(page, 4, '5. 터미널 모음', ms=10000)
    for n in (1, 2):
        f = practice / '따라-해-보기' / f'동시-작업-{n}.md'
        write_file(practice, f'따라-해-보기/동시-작업-{n}.md', f.read_text(encoding='utf-8') + '\n요약: 석 달 흐름이 한 방향이다.\n')
    passed(page, 5, '6. 두 AI 가 모두 고친다', ms=10000)
    page.locator('#lec-tabbar .lec-tab', has_text='Lectern 연습').first.click()
    expect(page, '— 프로젝트 탭을 누르면 터미널 모음이 닫힌다', lambda: not page.is_visible('#lec-gather'))
    did(page, 6, '7. 읽고 했어요')
    done(page, 'multi-ai')



COURSE_IDS = {'c00': 'marks-notes', 'c01': 'data-view', 'c02': 'insert', 'c03': 'numbering', 'c04': 'doc-check', 'c05': 'slides', 'c06': 'export', 'c07': 'keyboard',
              'c08': 'fix-selected', 'c09': 'teach-ai', 'c10': 'polish-voice', 'c11': 'ai-slides', 'c12': 'activity-resume', 'c13': 'multi-ai'}
COURSES = [
    (c00, '형광펜·메모·담기'),
    (c01, '자료 보기'),
    (c02, '넣기'),
    (c03, '번호와 참조'),
    (c04, '문서 점검'),
    (c05, '슬라이드'),
    (c06, '내보내기'),
    (c07, '키보드로'),
    (c08, '고른 곳 고치기 — AI 는 흉내'),
    (c09, 'AI 에게 Lectern 알려 주기'),
    (c10, '다듬기와 내 문체'),
    (c11, 'AI 로 슬라이드'),
    (c12, '한 일과 이어 하기'),
    (c13, '여러 AI 를 동시에'),
]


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
            ctx = b.new_context(viewport={'width': 1500, 'height': 950}, accept_downloads=True)
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.on('dialog', lambda d: d.accept())
            page.on('download', lambda d: d.cancel())
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)

            print('[과정 창 — 22과정과 추천 길]')
            open_tutor(page)
            ids = page.eval_on_selector_all('#lec-tutor-list li[data-id]', 'els => els.map((e) => e.dataset.id)')
            check('과정 22개', len(ids) == 22, ids)
            check('추천 길 다섯이 맨 위에', page.eval_on_selector_all('#lec-tutor-path li', 'els => els.length') == 5 and '처음이면 이 다섯' in page.inner_text('#lec-tutor-path'))
            page.click('#lec-tutor-list li[data-id="marks-notes"] button[data-act="go"]')
            page.wait_for_selector('#lec-tutor-make:not([hidden])')
            page.fill('#lec-tutor-parent', str(parent))
            page.click('#lec-tutor-create')
            practice = parent / 'Lectern 연습'
            expect(page, '연습 폴더를 만들고 형광펜·메모·담기가 시작된다', lambda: (now(page) or {}).get('course') == 'marks-notes', ms=15000)
            for name in ('넣기-연습.md', '번호-연습.md', '문서-점검-연습.md', '분기-재고.csv', '슬라이드-연습.md', '고른-곳-연습.md', '다듬기-연습.md', '동시-작업-1.md', '동시-작업-2.md', '연습-보고서.pdf'):
                check(f'— 연습 파일 {name}', (practice / '따라-해-보기' / name).is_file())

            only = [x for x in os.environ.get('TUTOR2_ONLY', '').split(',') if x]   # 고칠 때 과정 몇만 (함수 이름 c03 등)
            for fn, title in COURSES:
                if only and fn.__name__ not in only:
                    continue
                print(f'[{title}]')
                try:
                    fn(page, practice, fake)
                except Exception as exc:   # 한 과정이 막혀도 다음 과정은 돈다 — 과정 카드를 닫고 이어 간다
                    check(f'{title} — 끝까지', False, f'{type(exc).__name__}: {str(exc)[:300]}')
                    for _ in range(3):
                        page.keyboard.press('Escape')
                    if page.is_visible('#lec-tutor-card button[data-act="stop"]'):
                        page.click('#lec-tutor-card button[data-act="stop"]')
            print('[진도와 추천 길]')
            prog = json.loads((config / 'config.json').read_text(encoding='utf-8')).get('tutor_progress', {})
            want = {'marks-notes': 11, 'data-view': 8, 'insert': 7, 'numbering': 5, 'doc-check': 6, 'slides': 10, 'export': 6, 'keyboard': 11,
                    'fix-selected': 7, 'teach-ai': 7, 'polish-voice': 7, 'ai-slides': 8, 'activity-resume': 6, 'multi-ai': 7}
            if only:   # 고칠 때 과정 몇만 돌렸으면 그 과정만
                ran = {COURSE_IDS[n] for n in only}
                want = {k: v for k, v in want.items() if k in ran}
            check('열네 과정의 진도', {k: v.get('at') for k, v in prog.items() if k in want} == want, prog)
            open_tutor(page)
            check('추천 길의 다섯은 아직 — 첫걸음이 다음', page.locator('#lec-tutor-path li.next button[data-id="first-steps"]').count() == 1, page.inner_html('#lec-tutor-path')[:300])
            page.keyboard.press('Escape')

            print('[설명서 쪽 끝의 따라 해 보기]')
            page.evaluate(EMIT, ['manual-page', '4.9'])
            page.wait_for_selector('.help-try button[data-tutor]', timeout=15000)
            names = page.eval_on_selector_all('.help-try button[data-tutor]', 'els => els.map((e) => e.dataset.tutor)')
            check('4.9 문서 점검 쪽 끝에 과정 둘', names == ['doc-check', 'check-with-ai'], names)
            page.locator('.help-try button[data-tutor="doc-check"]').click()
            expect(page, '— 누르면 설명서가 닫히고 그 과정이 시작된다', lambda: (now(page) or {}).get('course') == 'doc-check', ms=10000)
            page.click('#lec-tutor-card button[data-act="stop"]')

            print('[가이드를 볼 때 상태줄의 따라 해 보기]')
            tree_row(page, 'guide/09-Lectern-슬라이드.md').click()
            expect(page, '가이드 09 를 열면 상태줄에 그 과정', lambda: page.is_visible('#lec-st-tutor') and '슬라이드' in page.inner_text('#lec-st-tutor'),
                   lambda: page.inner_text('#lec-st-tutor') if page.is_visible('#lec-st-tutor') else '-', ms=10000)
            page.click('#lec-st-tutor')
            expect(page, '— 누르면 그 과정이 시작된다', lambda: (now(page) or {}).get('course') == 'slides', ms=10000)
            page.click('#lec-tutor-card button[data-act="stop"]')
            tree_row(page, 'guide/05-수식.md').click()
            expect(page, '— 과정이 없는 가이드에서는 보이지 않는다', lambda: page.evaluate(VIEW) == 'doc:guide/05-수식.md' and not page.is_visible('#lec-st-tutor'), ms=10000)
            tree_row(page, 'guide/13-내보내기-html-틀-Word.md').click()
            expect(page, '— 가이드 13 은 내보내기 (guide: [12, 13])', lambda: page.is_visible('#lec-st-tutor') and '내보내기' in page.inner_text('#lec-st-tutor'), ms=10000)
        finally:
            if errors:
                print('화면 오류:', errors[:5])
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base)
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
