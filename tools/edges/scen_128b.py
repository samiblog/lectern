"""0.128.0 사람 시나리오 b — 영어 화면의 동료, 그리고 집 PC 를 원격으로 쓰는 날 (D244 · D245).

영어 화면을 쓰는 동료가 처음 Lectern 을 켠다.
1. 영어 팁이 뜬다 — 첫 팁의 Tutorials 로 과정 창, 연습 폴더(Lectern practice)를 만들면 First steps 가 시작된다.
2. 첫걸음 첫 과제만 하고 카드를 닫는다. 과정 창의 추천 길이 영어로 (New here? …), 22개 과정의 영어 이름.
3. Document check 를 영어 연습 문서로 끝까지 — 점검 목록의 영어 문구로 고치기, F2 와 Ctrl+Alt+3, 표의 칸.
4. 영어 설명서 1.1 쪽 끝의 단추 · 영어 가이드는 없다 (가이드 상태줄은 예제 가이드에서만).
그날 저녁 집 PC 의 Lectern 을 원격 모드(브라우저)로 연다.
5. 원격에서도 팁 — 이 PC 에서만 되는 '새 창' 팁은 빠지고 (전체 수가 하나 적다), 설명서는 덮는 보기로.
6. 원격에서 팁을 끈다 — 원격 모드의 설정 파일(remote\\config.json)에 남아 다시 들어와도 뜨지 않는다."""
import json
import re
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, access_jwt, check, expect, fails, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen128b-'))
NOW = "() => import('/static/js/tutor.js').then((m) => m.tutorNow())"
VIEW = "() => import('/static/js/store.js').then((m) => m.S.view ? m.S.view.type + ':' + (m.S.view.path || '') : '')"
EMIT = "([name, data]) => import('/static/js/store.js').then((m) => m.emit(name, data))"
TIPS = json.loads((ROOT / 'web' / 'help' / 'tips.json').read_text(encoding='utf-8'))
COURSES = json.loads((ROOT / 'web' / 'help' / 'tutorials' / 'index.json').read_text(encoding='utf-8'))
USER = 'me@example.com'


def now(page):
    return page.evaluate(NOW) or {}


def passed(page, i, name, ms=8000):
    got = until(page, lambda: now(page).get('i') == i + 1 and not now(page).get('passed'), ms=ms)
    check(name, bool(got), f"{now(page)} · {page.inner_text('#lec-tutor-card')[:90] if page.is_visible('#lec-tutor-card') else '-'}")
    return got


def tip_text(page):
    return page.inner_text('#lec-tip') if page.is_visible('#lec-tip') else ''


def cfg(config):
    return json.loads((config / 'config.json').read_text(encoding='utf-8'))


def f2(page, text=None):
    if text:
        page.locator('#lec-view [data-lines]', has_text=text).last.click()
    page.keyboard.press('F2')
    page.wait_for_timeout(450)


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        proj = base / 'work'
        proj.mkdir()
        (proj / 'plan.md').write_text('# Plan\n\nThis week.\n', encoding='utf-8')
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'language': 'en', 'restore_last': False, 'work_alerts': False, 'startup_tips': True}), encoding='utf-8')
        parent = base / 'learn'
        parent.mkdir()
        server, url, port = serve(proj, config)
        try:
            page = b.new_page(viewport={'width': 1500, 'height': 950})
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.on('dialog', lambda d: d.accept())
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)

            print('[1. 영어 팁에서 과정으로]')
            expect(page, 'English first tip', lambda: TIPS[0]['en'][:20] in tip_text(page) and f'1/{len(TIPS)}' in tip_text(page), lambda: tip_text(page), ms=8000)
            check('— 한국어가 섞이지 않는다', not re.search('[가-힣]', tip_text(page)), tip_text(page))
            page.click('#lec-tip button[data-act="course"]')
            expect(page, '— asks where to make the practice folder', lambda: page.is_visible('#lec-tutor-make') and not page.is_visible('#lec-tip'))
            check('— 이름은 Lectern practice', page.input_value('#lec-tutor-name') == 'Lectern practice', page.input_value('#lec-tutor-name'))
            page.fill('#lec-tutor-parent', str(parent))
            page.click('#lec-tutor-create')
            practice = parent / 'Lectern practice'
            expect(page, '— First steps starts', lambda: now(page).get('course') == 'first-steps' and page.evaluate(VIEW) == 'doc:README.en.md', lambda: (now(page), page.evaluate(VIEW)), ms=15000)
            check('— 카드가 영어', 'First steps' in page.inner_text('#lec-tutor-card') and not re.search('[가-힣]', page.inner_text('#lec-tutor-card')), page.inner_text('#lec-tutor-card')[:200])

            print('[2. 카드를 닫고 과정 창]')
            page.click('#lec-tutor-card button[data-act="stop"]')
            page.evaluate(EMIT, ['tutor', None])
            page.wait_for_selector('#lec-tutor:not([hidden])')
            path = page.inner_text('#lec-tutor-path')
            check('추천 길이 영어로', 'New here? Start with these five' in path and 'AI first steps' in path and not re.search('[가-힣]', path), path)
            ids = page.eval_on_selector_all('#lec-tutor-list li[data-id]', 'els => els.map((e) => e.dataset.id)')
            check(f'과정 {len(COURSES)}개가 차례대로', ids == COURSES, ids)
            listing = page.inner_text('#lec-tutor-list')
            check('— 과정 이름 · 소개가 영어 (소개의 ** 같은 표시는 글자로 남지 않는다)', not re.search('[가-힣]', listing) and '**' not in listing and '`' not in listing, re.findall('.{20}(?:[가-힣]|\\*\\*|`).{20}', listing)[:3])

            print('[3. Document check 를 끝까지]')
            page.click('#lec-tutor-list li[data-id="doc-check"] button[data-act="go"]')
            expect(page, 'doc-check — English practice doc', lambda: now(page).get('course') == 'doc-check' and page.evaluate(VIEW) == 'doc:tutorial/doc-check-practice.md', lambda: (now(page), page.evaluate(VIEW)), ms=10000)
            expect(page, '— the check shows 6', lambda: page.is_visible('#lec-st-lint') and re.sub(r'\D', '', page.inner_text('#lec-st-lint')) == '6', lambda: page.inner_text('#lec-st-lint') if page.is_visible('#lec-st-lint') else '-', ms=10000)
            page.click('#lec-st-lint')
            passed(page, 0, '1. open the check')
            page.locator('#lec-menu .menu-row', has_text='not a rule').locator('.menu-side').first.click()
            passed(page, 1, '2. Fix — rule')
            page.click('#lec-st-lint')
            page.locator('#lec-menu .menu-row', has_text='differs from the item above').locator('.menu-side').first.click()
            passed(page, 2, '3. Fix — bullet')
            page.keyboard.press('Escape')
            f2(page, 'Details')
            page.keyboard.press('Control+Alt+3')
            page.wait_for_timeout(300)
            page.keyboard.press('Enter')
            passed(page, 3, '4. F2 → Ctrl+Alt+3', ms=10000)
            page.keyboard.press('Escape')
            page.locator('#lec-view td', has_text='205').first.click()
            f2(page)
            page.keyboard.press('Tab')
            page.wait_for_timeout(200)
            page.keyboard.press('Control+a')
            page.keyboard.type('250')
            page.keyboard.press('Enter')
            passed(page, 4, '5. the number', ms=10000)
            page.keyboard.press('Escape')
            expect(page, '6. the check is clear — done card', lambda: page.locator('#lec-tutor-card button[data-act="next"]').count() > 0, lambda: now(page), ms=10000)
            text = (practice / 'tutorial' / 'doc-check-practice.md').read_text(encoding='utf-8')
            check('— 파일: ### Details · 250 · 글머리표 하나로', '### Details' in text and '| May | 250 |' in text and '\n* ' not in text, text[:600])
            page.click('#lec-tutor-card button[data-act="stop"]')

            print('[4. 영어 설명서 1.1 의 쪽 끝]')
            page.evaluate(EMIT, ['manual-page', '3.5'])
            page.wait_for_selector('.help-try button[data-tutor]', timeout=15000)
            names = page.eval_on_selector_all('.help-try button[data-tutor]', 'els => els.map((e) => e.textContent.trim())')
            check('3.5 쪽 끝 — Tutorial: Highlights, notes and clips', names == ['Tutorial: Highlights, notes and clips'], names)
            page.evaluate(EMIT, ['manual-page', '1.1'])
            expect(page, '1.1 — 22 courses in the tables', lambda: page.locator('#lec-help-view table').count() >= 3 and 'Several AIs at once' in page.inner_text('#lec-help-view'), ms=10000)
            check('— 추천 길의 절', 'Recommended path' in page.inner_text('#lec-help-view'))
            page.keyboard.press('F1')
        finally:
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base)

        print('[5. 원격 — 이 PC 의 팁은 빠진다]')
        base2 = Path(tempfile.mkdtemp(prefix='lec-scen128b-r-'))
        home = base2 / 'home-work'
        home.mkdir()
        (home / 'notes.md').write_text('# Notes\n\nFrom home.\n', encoding='utf-8')
        config2 = base2 / 'config'
        config2.mkdir()
        window_at = next(i for i, x in enumerate(TIPS) if x['id'] == 'window')
        server, url, port = serve_remote(home, config2, {'remote_users': [USER], 'remote_roots': [str(home)], 'restore_last': False,
                                                         'language': 'en', 'startup_tips': True, 'tip_next': window_at})   # 원격 모드의 설정은 remote\\config.json (D229)
        try:
            ctx = b.new_context(viewport={'width': 1366, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append('remote: ' + str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            n = len(TIPS) - sum(1 for x in TIPS if x.get('pc'))
            expect(page, f'원격의 팁 — 전체 {n}개, 새 창 팁은 없다', lambda: f'/{n}' in tip_text(page) and TIPS[window_at]['en'][:20] not in tip_text(page), lambda: tip_text(page), ms=8000)
            seen = set()
            for _ in range(n):
                seen.add(tip_text(page))
                page.click('#lec-tip button[data-act="next"]')
            check('— 한 바퀴 돌아도 새 창 팁은 없다', not any(TIPS[window_at]['en'][:20] in s for s in seen) and len(seen) == n, len(seen))
            page.click('#lec-tip button[data-act="manual"]')
            expect(page, '— 설명서는 덮는 보기로 (창을 띄우지 않는다)', lambda: page.is_visible('#lec-help') and len(ctx.pages) == 1)
            page.keyboard.press('F1')

            print('[6. 원격에서 팁을 끈다]')
            page.uncheck('#lec-tip input[data-act="start"]')
            expect(page, '— 원격 모드의 설정 파일에 꺼짐', lambda: cfg(config2 / 'remote').get('startup_tips') is False, lambda: cfg(config2 / 'remote'))
            page.reload()
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            page.wait_for_timeout(3500)
            check('— 다시 들어와도 팁이 없다', not page.is_visible('#lec-tip'))
        finally:
            check('화면 오류 없음 (원격)', not errors, errors[:3])
            stop(server, base2)
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
