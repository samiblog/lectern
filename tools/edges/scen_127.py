"""0.127.0 사람 시나리오 — 따라 해 보기로 Lectern 을 익히는 첫날 (D242). AI 도구는 흉내(mini_ai), AI 가 고치는 파일은 시험이 쓴다.

새로 온 연구원이 Lectern 을 처음 켠다. 자기 프로젝트 폴더가 하나 열려 있다.
1. 설치만 했을 뿐 연습 폴더는 어디에도 없다. 프로젝트 탭을 닫아 처음 화면으로 — **따라 해 보기** 를 누른다.
2. 과정을 고르면 만들 자리를 묻는다 — 자기 '공부' 폴더에 '렉턴 익히기' 라는 이름으로 만든다. 연습 폴더 탭이 열리고 첫걸음이 시작된다.
3. 첫걸음을 하다가 메신저로 온 일 때문에 자기 프로젝트를 연다 — 카드는 '연습 폴더의 탭에서 이어 합니다' 로 기다린다. 다른 탭에서 한 일은 과제로 치지 않는다.
   카드의 '연습 폴더로' 로 돌아와 잇는다.
4. 창을 다시 불러온다 (F5 — 앱을 껐다 켠 것처럼). 과정 창에 진도가 남아 있고 그 과정을 고르면 하던 과제부터.
5. AI 첫걸음 — 터미널에 AI 도구를 띄우고 '요청 넣기'. 요청 글은 터미널에 들어가기만 하고 사람이 읽은 뒤 Enter 를 친다.
   AI 가 보고서를 고치자 다음 과제로. 바뀐 곳을 본다.
6. 둘째 과제에서 막혀 '막혔어요' — 지금 과제를 붙인 사용법 묻기가 터미널에 들어간다.
7. 한 줄 편집 연습 파일을 마구 고쳐 망쳤다 — 과정 창의 '처음 상태로' (묻는다) → 그 과정의 파일만 처음 것. 보고서(다른 과정의 파일)는 AI 가 고친 그대로.
8. 연습 파일을 탐색기에서 지워 버렸다 — 과정을 다시 시작하면 없는 파일만 채운다.
9. 영어 화면을 쓰는 동료가 같은 PC 에서 — 화면 언어를 English 로 바꾸고 한 줄 편집을 시작하면 같은 연습 폴더에 영어 연습 파일(tutorial/)이 생긴다. 한국어 파일은 그대로.
10. 밖에서 원격으로 — 열 수 있는 곳 밖에는 연습 폴더를 만들지 않고, 안에는 만든다."""
import json
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, ai_events, check, expect, fails, mini_ai, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen127-'))
NOW = "() => import('/static/js/tutor.js').then((m) => m.tutorNow())"
EMIT = "([name, data]) => import('/static/js/store.js').then((m) => m.emit(name, data))"
VIEW = "() => import('/static/js/store.js').then((m) => m.S.view ? m.S.view.type + ':' + (m.S.view.path || '') : '')"
TAB_ROOT = "() => import('/static/js/store.js').then((m) => m.S.tab?.root || '')"
CAPTURE = "() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })"
LAST = "() => (window.__pasted || []).slice(-1)[0] || ''"
USER = 'staff@example.com'


def now(page):
    return page.evaluate(NOW) or {}


def at(page, i, ms=8000):
    return until(page, lambda: now(page).get('i') == i and not now(page).get('passed'), ms=ms)


def passed(page, i, name, ms=8000):
    got = at(page, i + 1, ms)
    check(name, bool(got), now(page))
    return got


def open_tutor(page):
    page.evaluate(EMIT, ['tutor', None])
    page.wait_for_selector('#lec-tutor:not([hidden])')


def go(page, course):
    open_tutor(page)
    page.click(f'#lec-tutor-list li[data-id="{course}"] button[data-act="go"]')
    until(page, lambda: now(page).get('course') == course, ms=10000)


def focus_doc(page):
    page.locator('#lec-content').focus()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        mine = base / '내 프로젝트'
        mine.mkdir()
        (mine / '할 일.md').write_text('# 할 일\n\n- 거래처 회신\n', encoding='utf-8')
        study = base / '공부'
        study.mkdir()
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': True, 'language': 'ko'}), encoding='utf-8')
        fake = mini_ai(base)
        server, url, port = serve(mine, config)
        try:
            ctx = b.new_context(viewport={'width': 1500, 'height': 950})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            asked = []
            page.on('dialog', lambda d: (asked.append(d.message), d.accept()))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)

            print('[1. 처음 화면의 따라 해 보기]')
            conf = json.loads((config / 'config.json').read_text(encoding='utf-8'))
            check('설치만 한 때 — 연습 폴더가 없다 (설정에도)', not conf.get('practice_dir') and list(study.iterdir()) == [], conf.get('practice_dir'))
            focus_doc(page)
            page.keyboard.press('Control+Shift+w')
            page.wait_for_selector('.welcome button[data-act="tutor"]')
            check('처음 화면에 따라 해 보기 단추', page.is_visible('.welcome button[data-act="tutor"]'))
            page.click('.welcome button[data-act="tutor"]')
            page.wait_for_selector('#lec-tutor:not([hidden])')
            check('과정 창 — 연습 폴더가 아직 없다고', '아직 없습니다' in page.inner_text('#lec-tutor-where'))

            print('[2. 연습 폴더 만들기]')
            page.click('#lec-tutor-list li[data-id="first-steps"] button[data-act="go"]')
            page.wait_for_selector('#lec-tutor-make:not([hidden])')
            page.fill('#lec-tutor-parent', str(study))
            page.fill('#lec-tutor-name', '렉턴 익히기')
            page.click('#lec-tutor-create')
            practice = study / '렉턴 익히기'
            expect(page, '만들기 → 첫걸음이 시작된다', lambda: now(page).get('course') == 'first-steps', ms=15000)
            check('— 고른 자리 · 이름으로', (practice / '.lectern' / 'practice.json').is_file() and (practice / 'README.md').is_file())
            check('— 연습 폴더 탭', page.evaluate(TAB_ROOT).lower().rstrip('\\/') == str(practice).lower(), page.evaluate(TAB_ROOT))
            conf = json.loads((config / 'config.json').read_text(encoding='utf-8'))
            check('— 설정에 연습 폴더', Path(conf.get('practice_dir', '')) == practice, conf.get('practice_dir'))
            page.locator('#lec-tree .row', has_text='plans').first.locator('.name, .label, span').last.click()
            passed(page, 0, '첫 과제(폴더 개요)를 한다')

            print('[3. 다른 프로젝트에 다녀오기]')
            page.evaluate("(p) => import('/static/js/tabs.js').then((m) => m.openFolder(p))", str(mine))
            expect(page, '내 프로젝트 탭으로', lambda: page.evaluate(TAB_ROOT).lower().rstrip('\\/') == str(mine).lower())
            expect(page, "카드가 '연습 폴더의 탭에서 이어 합니다' 로 기다린다", lambda: '연습 폴더의 탭에서 이어 합니다' in page.inner_text('#lec-tutor-card'), lambda: page.inner_text('#lec-tutor-card'))
            focus_doc(page)
            page.keyboard.press('Control+p')
            page.keyboard.type('구리-시장')
            page.wait_for_timeout(400)
            page.keyboard.press('Escape')
            page.wait_for_timeout(600)
            check('— 다른 탭에서 한 일은 과제로 치지 않는다', now(page).get('i') == 1, now(page))
            page.click('#lec-tutor-card a[data-act="back"]')
            expect(page, "'연습 폴더로' — 연습 폴더 탭으로 돌아온다", lambda: page.evaluate(TAB_ROOT).lower().rstrip('\\/') == str(practice).lower())
            focus_doc(page)
            page.keyboard.press('Control+p')
            page.keyboard.type('구리-시장')
            page.wait_for_timeout(400)
            page.keyboard.press('Enter')
            passed(page, 1, '— 돌아와서 이어 한다 (Ctrl+P)')

            print('[4. 다시 불러오기 — 진도가 남는다]')
            page.reload()
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            check('다시 불러오면 카드는 닫혀 있다', not page.is_visible('#lec-tutor-card'))
            open_tutor(page)
            meta = page.inner_text('#lec-tutor-list li[data-id="first-steps"] .m')
            check('과정 창에 진도 2/10', '2/10' in meta, meta)
            check('— 연습 폴더 경로가 보인다', str(practice) in page.inner_text('#lec-tutor-where'))
            page.click('#lec-tutor-list li[data-id="first-steps"] button[data-act="go"]')
            expect(page, '그 과정을 고르면 하던 과제(3번째)부터', lambda: now(page).get('course') == 'first-steps' and now(page).get('i') == 2, lambda: now(page))

            print('[5. AI 첫걸음 — 요청 넣기, Enter 는 사람이]')
            go(page, 'ai-first')
            page.evaluate(CAPTURE)
            focus_doc(page)
            page.keyboard.press('Control+`')
            passed(page, 0, '터미널을 연다', ms=15000)
            page.wait_for_timeout(1500)
            page.locator('#lec-term .term-box:not([hidden])').first.click()
            page.keyboard.type(f'& "{sys.executable}" "{fake}"')
            page.keyboard.press('Enter')
            passed(page, 1, 'AI 도구를 띄운다 (터미널이 바쁨)', ms=15000)
            page.wait_for_timeout(800)
            page.click('#lec-tutor-card button[data-act="put"]')
            passed(page, 2, '요청 넣기')
            page.wait_for_timeout(800)
            check('— AI 도구는 아직 받지 않았다 (Enter 없음)', not [e for e in ai_events(page) if e[0].startswith('ASK')], ai_events(page))
            page.locator('#lec-term .term-box:not([hidden])').first.click()
            page.keyboard.press('Enter')
            expect(page, '사람이 Enter — AI 도구가 넣어 둔 요청 글을 받는다', lambda: any(e[0].startswith('ASK') and '결론을글머리세줄로' in e[1] for e in ai_events(page)), lambda: ai_events(page))
            report_doc = practice / 'reports' / '3분기-구리-구매-전략.md'
            lines = report_doc.read_text(encoding='utf-8').split('\n')
            k = next(i for i, x in enumerate(lines) if x and not x.startswith('#') and i > 0)
            report_doc.write_text('\n'.join(lines[:k + 1] + ['', '- 결론 하나', '- 결론 둘', '- 결론 셋'] + lines[k + 1:]), encoding='utf-8', newline='\n')
            passed(page, 3, 'AI 가 보고서를 고치면 다음 과제로', ms=10000)

            print('[6. 막혔어요]')
            page.click('#lec-tutor-card button[data-act="ask"]')
            text = until(page, lambda: page.evaluate(LAST))
            check("'막혔어요' — 지금 과제를 붙인 사용법 묻기", "'AI 첫걸음' 과정 5번째 과제" in text and '바뀜' in text, text[-200:])
            check('— 과제는 그대로', now(page).get('i') == 4)
            page.click('#lec-tutor-card button[data-act="stop"]') if page.locator('#lec-tutor-card button[data-act="stop"]').count() else None

            print('[7. 망친 연습 파일을 처음 상태로]')
            line_doc = practice / '따라-해-보기' / '한-줄-편집-연습.md'
            first = line_doc.read_text(encoding='utf-8')
            line_doc.write_text('# 엉망\n\n다 지워 버렸다.\n', encoding='utf-8')
            open_tutor(page)
            asked.clear()
            page.click('#lec-tutor-list li[data-id="line-edit"] button[data-act="reset"]')
            expect(page, '묻고 되돌린다', lambda: line_doc.read_text(encoding='utf-8') == first, lambda: line_doc.read_text(encoding='utf-8')[:60])
            check('— 그 과정의 파일 목록을 보이며 묻는다', asked and '한-줄-편집-연습.md' in asked[0], asked)
            check('— 다른 과정의 파일(AI 가 고친 보고서)은 그대로', '- 결론 셋' in report_doc.read_text(encoding='utf-8'))
            page.keyboard.press('Escape')

            print('[8. 지운 연습 파일]')
            check_doc = practice / '따라-해-보기' / '점검-연습.md'
            check_doc.unlink()
            line_doc.write_text(first + '\n내가 더한 줄.\n', encoding='utf-8')
            go(page, 'check-with-ai')
            expect(page, '과정을 시작하면 지운 연습 파일을 채운다', lambda: check_doc.is_file())
            check('— 있는 파일은 건드리지 않는다', line_doc.read_text(encoding='utf-8').endswith('내가 더한 줄.\n'))

            print('[9. 영어 화면의 동료]')
            page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en' }))")
            page.wait_for_timeout(500)
            page.reload()
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            open_tutor(page)
            check('과정 창이 영어', 'Tutorials' in page.inner_text('#lec-tutor-title') and 'Line editing' in page.inner_text('#lec-tutor-list'), page.inner_text('#lec-tutor-title'))
            page.click('#lec-tutor-list li[data-id="line-edit"] button[data-act="go"]')
            en_doc = practice / 'tutorial' / 'line-edit-practice.md'
            expect(page, '한 줄 편집을 시작하면 같은 연습 폴더에 영어 연습 파일', lambda: en_doc.is_file() and now(page).get('course') == 'line-edit', lambda: now(page))
            expect(page, '— 영어 연습 파일이 열린다', lambda: page.evaluate(VIEW) == 'doc:tutorial/line-edit-practice.md', lambda: page.evaluate(VIEW))
            check('— 한국어 연습 파일은 그대로', line_doc.read_text(encoding='utf-8').endswith('내가 더한 줄.\n'))
            check('— 카드가 영어', 'Skip' in page.inner_text('#lec-tutor-card') or 'Done' in page.inner_text('#lec-tutor-card'), page.inner_text('#lec-tutor-card')[:120])
        finally:
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base / 'gone')

        print('[10. 원격 — 열 수 있는 곳 안에만]')
        home = base / '원격 자리'
        home.mkdir()
        outside = base / '밖'
        outside.mkdir()
        config2 = base / 'config2'
        config2.mkdir()
        server, url, port = serve_remote(home, config2, {'remote_users': [USER], 'remote_roots': [str(home)], 'remote_terminal': True, 'restore_last': False})
        try:
            ctx = b.new_context(viewport={'width': 1400, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append('remote: ' + str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree', timeout=20000)
            open_tutor(page)
            page.click('#lec-tutor-list li[data-id="first-steps"] button[data-act="go"]')
            page.wait_for_selector('#lec-tutor-make:not([hidden])')
            check('원격 — 처음 권하는 자리는 메인 폴더', Path(page.input_value('#lec-tutor-parent')) == home, page.input_value('#lec-tutor-parent'))
            page.fill('#lec-tutor-parent', str(outside))
            page.click('#lec-tutor-create')
            expect(page, '— 열 수 있는 곳 밖이면 만들지 않고 알린다', lambda: page.is_visible('#lec-toast.error') and 'remote_roots' in page.inner_text('#lec-toast'), lambda: page.inner_text('#lec-toast'))
            check('— 밖에는 아무것도 생기지 않았다', list(outside.iterdir()) == [])
            page.fill('#lec-tutor-parent', str(home))
            page.click('#lec-tutor-create')
            expect(page, '— 안에는 만들고 과정이 시작된다', lambda: now(page).get('course') == 'first-steps', lambda: now(page), ms=15000)
            check('— 원격 자리 안에 연습 폴더', (home / 'Lectern 연습' / '.lectern' / 'practice.json').is_file())
        finally:
            check('화면 오류 없음 (원격)', not errors, errors[:3])
            stop(server, base)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
