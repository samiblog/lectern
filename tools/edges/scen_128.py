"""0.128.0 사람 시나리오 — 첫걸음만 해 본 연구원이 새 판을 받은 날 (D244 따라 해 보기 2차 · D245 시작할 때 팁). AI 도구는 흉내(mini_ai).

지난달 첫걸음만 해 보고 그만둔 연구원이 0.128 로 올렸다. 자기 프로젝트가 열려 있다.
1. 켜자 팁이 뜬다 — 첫 팁은 따라 해 보기. '다음 팁' 을 두 번 눌러 보고, 단축키 표 팁의 '설명서에서 보기' 로 그 쪽을 본다.
2. 설명서를 거슬러 4.9 문서 점검 쪽을 읽다가 쪽 끝의 '따라 해 보기: 문서 점검' — 연습 폴더가 없어 만들 자리를 묻는다. 만들면 그 과정이 바로 시작된다.
3. 둘째 과제를 하다 메신저 일로 자기 프로젝트 탭에서 메모를 적는다 — 카드는 기다리고, 그쪽에서 한 일은 과제로 치지 않는다. 돌아와 잇는다.
4. 창을 다시 불러온다 (F5) — 팁이 다음 차례로 뜬다. 과정 창에서 문서 점검을 고르면 하던 과제부터, 팁은 과제 카드에 자리를 내준다.
5. 문서 점검을 끝까지 — 마친 카드의 다음 과정은 추천 길의 AI 첫걸음 (첫걸음은 지난달에 마쳤다).
6. 설명서를 따로 창으로 띄워 3.5 쪽을 보다가 쪽 끝의 '따라 해 보기: 형광펜·메모·담기' — 메인 창이 그 과정을 연다.
7. 그 과정을 하다 말고 연습 폴더의 예제 가이드 09 를 연다 — 상태줄의 '따라 해 보기: 슬라이드' 로 슬라이드 과정으로 갈아탄다. 하던 과정의 진도는 남는다.
8. 팁이 귀찮아 카드에서 '시작할 때 팁 보이기' 를 끈다 — 다시 불러와도 뜨지 않는다. 명령 찾기의 '팁 보기' 로는 여전히 본다."""
import json
import re
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen128-'))
NOW = "() => import('/static/js/tutor.js').then((m) => m.tutorNow())"
EMIT = "([name, data]) => import('/static/js/store.js').then((m) => m.emit(name, data))"
VIEW = "() => import('/static/js/store.js').then((m) => m.S.view ? m.S.view.type + ':' + (m.S.view.path || '') : '')"
TAB_ROOT = "() => import('/static/js/store.js').then((m) => m.S.tab?.root || '')"
TIPS = json.loads((ROOT / 'web' / 'help' / 'tips.json').read_text(encoding='utf-8'))


def now(page):
    return page.evaluate(NOW) or {}


def at(page, i, ms=8000):
    return until(page, lambda: now(page).get('i') == i and not now(page).get('passed'), ms=ms)


def passed(page, i, name, ms=8000):
    got = at(page, i + 1, ms)
    check(name, bool(got), f"{now(page)} · {page.inner_text('#lec-tutor-card')[:90] if page.is_visible('#lec-tutor-card') else '-'}")
    return got


def cfg(config):
    return json.loads((config / 'config.json').read_text(encoding='utf-8'))


def tip_text(page):
    return page.inner_text('#lec-tip') if page.is_visible('#lec-tip') else ''


def f2(page, text=None):
    if text:
        page.locator('#lec-view [data-lines]', has_text=text).last.click()
    page.keyboard.press('F2')
    page.wait_for_timeout(450)


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        proj = base / '내 일'
        proj.mkdir()
        (proj / '주간-메모.md').write_text('# 주간 메모\n\n이번 주 할 일을 적는다.\n', encoding='utf-8')
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'language': 'ko', 'restore_last': False, 'work_alerts': False, 'startup_tips': True,
                                                        'tutor_progress': {'first-steps': {'at': 10, 'skip': []}}}), encoding='utf-8')
        parent = base / '공부'
        parent.mkdir()
        server, url, port = serve(proj, config)
        try:
            ctx = b.new_context(viewport={'width': 1500, 'height': 950})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.on('dialog', lambda d: d.accept())
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)

            print('[1. 켜자 팁]')
            expect(page, '첫 팁 — 따라 해 보기', lambda: TIPS[0]['ko'][:10] in tip_text(page), lambda: tip_text(page), ms=8000)
            page.click('#lec-tip button[data-act="next"]')
            page.click('#lec-tip button[data-act="next"]')
            check('— 다음 팁 두 번이면 단축키 표 팁', TIPS[2]['ko'][:10] in tip_text(page), tip_text(page))
            page.click('#lec-tip button[data-act="manual"]')
            expect(page, '— 설명서의 단축키 쪽', lambda: page.is_visible('#lec-help') and page.inner_text('#lec-help h1').strip() == '단축키', lambda: page.inner_text('#lec-help h1') if page.is_visible('#lec-help') else '-')
            check('— 팁 카드는 그대로 (닫는 것은 사람이)', page.is_visible('#lec-tip'))

            print('[2. 설명서 4.9 쪽 끝에서 문서 점검으로]')
            page.evaluate(EMIT, ['manual-page', '4.9'])
            page.wait_for_selector('.help-try button[data-tutor="doc-check"]', timeout=15000)
            page.locator('.help-try button[data-tutor="doc-check"]').scroll_into_view_if_needed()
            names = page.eval_on_selector_all('.help-try button[data-tutor]', 'els => els.map((e) => e.textContent.trim())')
            check('쪽 끝에 그 쪽의 과정 둘', names == ['따라 해 보기: 문서 점검', '따라 해 보기: 점검을 AI 와'], names)
            page.click('.help-try button[data-tutor="doc-check"]')
            expect(page, '— 설명서가 닫히고 만들 자리를 묻는다 (연습 폴더가 없다)', lambda: not page.is_visible('#lec-help') and page.is_visible('#lec-tutor-make'))
            check('— 팁은 걷혔다', not page.is_visible('#lec-tip'))
            page.fill('#lec-tutor-parent', str(parent))
            page.click('#lec-tutor-create')
            practice = parent / 'Lectern 연습'
            expect(page, '— 만들면 문서 점검이 바로 시작', lambda: now(page).get('course') == 'doc-check' and page.evaluate(VIEW) == 'doc:따라-해-보기/문서-점검-연습.md', ms=15000)
            page.click('#lec-st-lint')
            passed(page, 0, '— 1. 점검 목록')
            page.locator('#lec-menu .menu-row', has_text='가로줄이 아니라 제목').locator('.menu-side').first.click()
            passed(page, 1, '— 2. 고치기')

            print('[3. 자기 프로젝트에 다녀오기]')
            page.locator('#lec-tabbar .lec-tab', has_text='내 일').first.click()
            expect(page, '카드는 연습 폴더의 탭을 기다린다', lambda: 'away' in (page.get_attribute('#lec-tutor-card', 'class') or ''), lambda: page.get_attribute('#lec-tutor-card', 'class'))
            page.keyboard.press('Alt+m')
            page.wait_for_selector('#lec-notes:not([hidden])')
            page.click('#lec-notes-new')
            page.locator('#lec-notes-list textarea.note-body').first.fill('메신저: 3분기 재고 숫자 다시 보내기')
            page.keyboard.press('Escape')
            page.wait_for_timeout(1500)
            check('— 다른 탭에서 한 일은 과제로 치지 않는다', now(page).get('i') == 2, now(page))
            notes = proj / '.lectern' / 'notes.md'
            expect(page, '— 메모는 자기 프로젝트에', lambda: notes.is_file() and '재고 숫자' in notes.read_text(encoding='utf-8'))
            page.locator('#lec-tabbar .lec-tab', has_text='Lectern 연습').first.click()
            page.locator('#lec-st-lint').click()
            page.locator('#lec-menu .menu-row', has_text='글머리표가 앞 항목').locator('.menu-side').first.click()
            passed(page, 2, '— 돌아와 3. 고치기')
            page.keyboard.press('Escape')

            print('[4. 다시 불러오기]')
            page.reload()
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            expect(page, '팁이 다음 차례 (넷째)', lambda: TIPS[3]['ko'][:10] in tip_text(page), lambda: tip_text(page), ms=8000)
            page.evaluate(EMIT, ['tutor', None])
            page.wait_for_selector('#lec-tutor:not([hidden])')
            meta = page.inner_text('#lec-tutor-list li[data-id="doc-check"] .m')
            check('과정 창에 진도 3/6', '3/6' in meta, meta)
            page.click('#lec-tutor-list li[data-id="doc-check"] button[data-act="go"]')
            expect(page, '— 하던 과제부터 · 팁은 과제 카드에 자리를 내준다', lambda: now(page).get('i') == 3 and page.is_visible('#lec-tutor-card') and not page.is_visible('#lec-tip'),
                   lambda: (now(page), page.is_visible('#lec-tip')), ms=10000)

            print('[5. 문서 점검을 끝까지]')
            page.wait_for_selector('#lec-view h4, #lec-view h3')
            f2(page, '세부 사항')
            page.keyboard.press('Control+Alt+3')
            page.wait_for_timeout(300)
            page.keyboard.press('Enter')
            passed(page, 3, '4. 제목 수준', ms=10000)
            page.keyboard.press('Escape')
            page.locator('#lec-view td', has_text='205').first.click()
            f2(page)
            page.keyboard.press('Tab')
            page.wait_for_timeout(200)
            page.keyboard.press('Control+a')
            page.keyboard.type('250')
            page.keyboard.press('Enter')
            passed(page, 4, '5. 숫자 대조', ms=10000)
            page.keyboard.press('Escape')
            expect(page, '6. 점검이 사라지면 마침 카드', lambda: page.locator('#lec-tutor-card button[data-act="next"]').count() > 0, lambda: now(page), ms=10000)
            nxt = page.inner_text('#lec-tutor-card button[data-act="next"]')
            check('— 다음 과정은 추천 길의 AI 첫걸음 (첫걸음은 지난달에)', 'AI 첫걸음' in nxt, nxt)
            page.click('#lec-tutor-card button[data-act="list"]') if page.locator('#lec-tutor-card button[data-act="list"]').count() else None
            if page.is_visible('#lec-tutor-card'):
                page.click('#lec-tutor-card button[data-act="stop"]')
            if page.is_visible('#lec-tutor'):
                page.keyboard.press('Escape')

            print('[6. 설명서 창의 쪽 끝에서]')
            with ctx.expect_page(timeout=15000) as info:
                page.evaluate("() => import('/static/js/help.js').then((m) => m.manualToWindow({ file: '3.5', anchor: '' }))")
            win = info.value
            win.on('pageerror', lambda e: errors.append('창: ' + str(e)[:300]))
            win.wait_for_selector('.help-try button[data-tutor="marks-notes"]', timeout=20000)
            check('설명서 창은 팁을 띄우지 않는다', not win.is_visible('#lec-tip'))
            win.locator('.help-try button[data-tutor="marks-notes"]').scroll_into_view_if_needed()
            win.click('.help-try button[data-tutor="marks-notes"]')
            expect(win, '— 메인 창에 맡긴다고 알린다', lambda: '메인 창에서 따라 해 보기를 엽니다' in (win.text_content('#lec-toast') or ''), lambda: win.text_content('#lec-toast'))
            expect(page, '— 메인 창이 형광펜·메모·담기를 연다', lambda: now(page).get('course') == 'marks-notes', lambda: now(page), ms=15000)
            check('— 설명서 창은 그대로', not win.is_closed() and win.is_visible('#lec-help'))
            win.close()
            expect(page, '— 연습 문서가 열렸다', lambda: page.evaluate(VIEW) == 'doc:research/구리-시장-동향.md', lambda: page.evaluate(VIEW))
            page.wait_for_selector('#lec-view table')
            first = page.locator('#lec-view [data-lines]', has_text='2분기 구리 가격은').last
            bb = first.bounding_box()
            page.mouse.dblclick(bb['x'] + bb['width'] * 0.75, bb['y'] + 10)
            page.keyboard.press('m')
            passed(page, 0, '— 1. 형광펜', ms=10000)

            print('[7. 가이드 09 의 상태줄에서 슬라이드로 갈아타기]')
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+p')
            page.wait_for_selector('#lec-palette:not([hidden])')
            page.keyboard.type('09-Lectern')
            page.wait_for_timeout(400)
            page.keyboard.press('Enter')
            expect(page, '가이드 09 — 상태줄에 따라 해 보기: 슬라이드', lambda: page.evaluate(VIEW) == 'doc:guide/09-Lectern-슬라이드.md' and page.is_visible('#lec-st-tutor')
                   and '슬라이드' in page.inner_text('#lec-st-tutor'), lambda: (page.evaluate(VIEW), page.inner_text('#lec-st-tutor') if page.is_visible('#lec-st-tutor') else '-'), ms=10000)
            page.click('#lec-st-tutor')
            expect(page, '— 슬라이드 과정으로', lambda: now(page).get('course') == 'slides' and page.evaluate(VIEW) == 'doc:따라-해-보기/슬라이드-연습.md', lambda: (now(page), page.evaluate(VIEW)), ms=10000)
            prog = cfg(config).get('tutor_progress', {})
            check('— 하던 형광펜·메모·담기의 진도는 남았다 (1)', prog.get('marks-notes', {}).get('at') == 1, prog)
            check('— 지난달의 첫걸음 · 오늘의 문서 점검', prog.get('first-steps', {}).get('at') == 10 and prog.get('doc-check', {}).get('at') == 6, prog)
            page.click('#lec-tutor-card button[data-act="stop"]')

            print('[8. 팁 끄기]')
            page.evaluate("() => import('/static/js/tips.js').then((m) => m.showTip())")
            page.wait_for_selector('#lec-tip:not([hidden])')
            page.uncheck('#lec-tip input[data-act="start"]')
            expect(page, '설정에 꺼짐', lambda: cfg(config).get('startup_tips') is False)
            page.click('#lec-tip button[data-act="close"]')
            page.reload()
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            page.wait_for_timeout(3500)
            check('다시 불러와도 팁이 없다', not page.is_visible('#lec-tip'))
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+Shift+p')
            page.wait_for_selector('#lec-palette:not([hidden])')
            page.keyboard.type('팁 보기')
            page.wait_for_timeout(300)
            page.keyboard.press('Enter')
            expect(page, '명령 찾기의 팁 보기로는 본다', lambda: page.is_visible('#lec-tip'))
            check('— 카드의 칸은 꺼진 상태로', not page.is_checked('#lec-tip input[data-act="start"]'))
            check('연습 폴더 밖(자기 프로젝트)에는 연습 파일이 생기지 않았다', not (proj / '따라-해-보기').exists() and sorted(x.name for x in proj.iterdir()) == ['.lectern', '주간-메모.md'],
                  sorted(x.name for x in proj.iterdir()))
            check('설정 탭 루트가 연습 폴더', page.evaluate(TAB_ROOT).lower().rstrip('\\/') == str(practice).lower(), page.evaluate(TAB_ROOT))
        finally:
            if errors:
                print('화면 오류:', errors[:5])
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base)
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
