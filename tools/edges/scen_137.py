"""0.137.0 사람 시나리오 — 분기 모형으로 소비를 보는 분석가의 하루: 객체를 골라 일하고, 익숙해지면 맨 아래 줄에 친다. 터미널의 Claude 는 같은 파일에서 일한다 (D255).

1. 아침 — 어제 파일을 열고 시리즈가 많아 '소비' 로 거른다. 소비와 생산을 골라 함께 열고, 오른쪽 메뉴에서 상관.
2. 식을 손으로 친다 — 앞 글자 몇 개와 Tab, 미리보기로 '파일을 고침' 을 보고 Enter. 순소득을 만들고 그것으로 추정. 오타는 줄이 돌려준다.
3. 만든 식의 화면에서 진단, 불필요 변수 검정(폼), 그 뒤에도 단추는 그 자리에.
4. 터미널의 Claude 가 식 하나를 더하고 자료를 고친다 — 목록에 새 식과 '낡음', 보던 결과는 새 내용으로. 기록 창에 Claude 가 한 일.
5. 낡은 식을 오른쪽 메뉴로 다시 추정 — '낡음' 이 사라진다. 기록 창에서 Claude 의 줄을 가져와 고쳐 친다.
6. 결과를 새 문서로 보내 저장한다. 문서에서 / 는 넣기 창, Equion 화면에서 / 는 명령 줄 — vi 키를 켜도.
7. 다른 프로젝트 — 그 프로젝트의 줄 기록은 따로. 돌아오면 치던 글과 보던 객체 그대로. 모두 펼치기에서도 줄을 친다.
8. 시험 삼아 만든 것 셋을 골라 한 번에 지운다 — 보던 것이 없어지면 파일 전체로.
9. 영어 화면 — 단추와 안내가 영어로 (equion 이 보낸 글은 한국어).
10. 저녁 — 원격 모드로 밖에서: 같은 목록과 명령 줄, 이 파일의 한 일. 친 줄은 원격 모드의 설정에 따로 쌓인다.

실제 equion(0.12 이상)을 띄운다 — 없으면 건너뛴다. Claude 는 equion 명령으로 흉내 낸다 (EQUION_WHO=claude)."""
import json
import os
import subprocess
import traceback

from playwright.sync_api import sync_playwright

from equionkit import (ACTIVE, CMD, CUR, DOCK, EXE, FORM, GHOST, HINT, HIST, LINE, NOTICE, OUT, OUT_H1, PICKED, PRE, PRESSED, REV, ROWS, TITLE, VERBS, eq, hook,
                       load, make, ready, row)
from harness import access_jwt, check, fails, menu_items, menu_pick, report, serve, serve_remote, stop, until

base, proj, config = make('lec-scen137-', '소비 분석')
(proj / '메모.md').write_text('# 분석 메모\n\n소비가 생산보다 덜 흔들리는지 본다\n', encoding='utf-8')
other = base / '물가 분석'
other.mkdir()
(other / '물가.md').write_text('# 물가\n\n글\n', encoding='utf-8')
FILE = '나라.equion'
eq(proj, 'new', FILE, '--example', 'macro_q')
eq(other, 'new', '물가.equion', '--example', 'macro_q')
USER = 'me@example.com'


def claude(*args):
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'VIRTUAL_ENV')} | {'EQUION_WHO': 'claude', 'PYTHONIOENCODING': 'utf-8'}
    r = subprocess.run([EXE, *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    check(f'Claude: equion {" ".join(args)[:60]}', r.returncode == 0, (r.stdout + r.stderr)[-300:])


def typed(page, text):
    page.locator('.eq-dock:visible .eq-input').focus()
    page.keyboard.press('Control+a')
    page.keyboard.press('Delete')
    page.keyboard.type(text, delay=15)


def menu_on(page, name):
    row(page, name, FILE).click(button='right')
    until(page, "() => !document.querySelector('#lec-menu').hidden", 8000)


def submit(page):
    page.locator('.eq-view:visible .eq-form [type=submit]').click()


errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = load(ctx, url, errors)

        print('[1. 아침 — 거르고, 골라서, 상관]')
        page.locator('#lec-equion-list .row.eq-file').first.click()
        ready(page, until, '나라')
        page.fill('#lec-equion-filter', '소비')
        check("'소비' 로 거르면 민간소비와 소비자물가만", until(page, lambda: page.evaluate(ROWS) == ['CP', 'CPI'], 5000), page.evaluate(ROWS))
        row(page, 'CP').click()
        page.fill('#lec-equion-filter', '')
        until(page, lambda: 'Y' in page.evaluate(ROWS), 5000)
        check('거르기를 비워도 고른 것은 그대로', page.evaluate(PICKED) == ['CP'], page.evaluate(PICKED))
        row(page, 'Y').click(modifiers=['Control'])
        menu_on(page, 'Y')
        menu_pick(page, '상관')
        check('두 시리즈의 화면에 상관 표', until(page, lambda: page.evaluate(TITLE) == '2개' and '상관' in page.evaluate(OUT), 20000), [page.evaluate(TITLE), page.evaluate(OUT)[:80]])
        check('— 눌러 둔 보기는 상관', until(page, lambda: page.evaluate(PRESSED) == ['상관'], 3000), page.evaluate(PRESSED))

        print('[2. 줄에 친다]')
        page.locator('#lec-content').focus()
        page.keyboard.press('/')
        page.keyboard.type('YN = Y - G', delay=20)
        check("미리보기에 '파일을 고침'", until(page, lambda: '파일을 고침' in page.evaluate(PRE), 6000), page.evaluate(PRE))
        page.keyboard.press('Enter')
        check('새 시리즈가 목록에', until(page, lambda: row(page, 'YN', FILE).count() == 1, 20000))
        typed(page, 'ls eq_c dlog(CP) c dlog(YN')
        page.keyboard.type(')', delay=20)
        page.keyboard.press('Enter')
        check('추정 — 결과가 바로 위에, 다음 줄을 칠 수 있게', until(page, lambda: page.evaluate(OUT_H1).startswith('eq_c'), 20000) and page.evaluate(LINE) == '' and page.evaluate("() => document.activeElement.className") == 'eq-input', page.evaluate(OUT_H1))
        typed(page, 'ls eq_d dlog(CPP) c')
        page.keyboard.press('Enter')
        check('오타 — 줄을 돌려주고 까닭 (CPP)', until(page, lambda: 'CPP' in page.evaluate(PRE) and page.evaluate(LINE) == 'ls eq_d dlog(CPP) c', 10000), [page.evaluate(LINE), page.evaluate(PRE)])
        page.keyboard.press('Escape')

        print('[3. 식의 화면]')
        row(page, 'eq_c', FILE).click()
        ready(page, until, 'eq_c')
        verbs = page.evaluate(VERBS)
        page.locator('.eq-view:visible .eq-verbs button', has_text='진단').click()
        check('진단 — 결과만 바뀐다', until(page, lambda: page.evaluate(PRESSED) == ['진단'], 20000) and page.evaluate(VERBS) == verbs, page.evaluate(PRESSED))
        page.locator('.eq-view:visible .eq-verbs button', has_text='불필요 변수').click()
        check('더 적을 것이 있으면 폼', until(page, lambda: '불필요' in page.evaluate(FORM), 10000), page.evaluate(FORM)[:80])
        page.locator('.eq-view:visible .eq-form [data-act=close-form]').first.click()

        print('[4. 터미널의 Claude]')
        page.locator('.eq-view:visible .eq-verbs button', has_text='결과').first.click()
        until(page, lambda: page.evaluate(PRESSED) == ['결과'], 10000)
        claude(FILE, 'est', 'eq_long', 'log(CP) c log(YN)')
        claude(FILE, 'genr', 'CP = CP*1.002')
        check('목록에 Claude 의 식, 내 식에 낡음', until(page, lambda: row(page, 'eq_long', FILE).count() == 1 and row(page, 'eq_c', FILE).locator('.eq-stale').count() == 1, 20000), page.evaluate(ROWS))
        check('— 보던 화면은 그 식 그대로', page.evaluate(TITLE) == 'eq_c' and page.evaluate(PRESSED) == ['결과'], [page.evaluate(TITLE), page.evaluate(PRESSED)])
        page.click('.eq-dock:visible [data-line-act=history]')
        check('기록 창에 Claude 가 한 일', until(page, lambda: page.locator('.eq-hist-row:visible', has_text='eq_long').filter(has_text='Claude').count() >= 1, 10000), page.evaluate(HIST))

        print('[5. 다시 추정 · 기록에서 가져오기]')
        page.locator('.eq-hist-row:visible', has_text='eq_long').first.click()
        check('누르면 줄에', 'eq_long' in page.evaluate(LINE), page.evaluate(LINE))
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')
        menu_on(page, 'eq_c')
        got = menu_pick(page, '다시 추정')
        if until(page, lambda: page.evaluate(FORM), 3000):
            submit(page)
        check("다시 추정 — '낡음' 이 사라진다", got is not None and until(page, lambda: row(page, 'eq_c', FILE).locator('.eq-stale').count() == 0, 20000), page.evaluate(NOTICE))

        print('[6. 결과를 문서로]')
        page.locator('.eq-view:visible .eq-bar [data-act=send]').click()
        menu_pick(page, '새 문서로')
        page.locator('#lec-put-find').fill('소비 결과.md')
        page.locator('#lec-put-find').press('Enter')
        check('새 문서에 결과가', until(page, lambda: (proj / '소비 결과.md').is_file() and page.evaluate("() => !!document.querySelector('.CodeMirror')"), 20000))
        page.keyboard.press('Control+s')
        check('— 저장한 글에 식의 이름', until(page, lambda: 'eq_c' in (proj / '소비 결과.md').read_text(encoding='utf-8'), 10000), (proj / '소비 결과.md').read_text(encoding='utf-8')[:200])
        page.keyboard.press('Escape')
        page.evaluate("() => import('/static/js/api.js').then((a) => a.postJSON('/api/config', { vi_keys: true })).then(() => { window.__S.config.vi_keys = true; })")
        page.evaluate(f"() => window.__open('{FILE}', ['eq_c'])")
        ready(page, until, 'eq_c')
        page.locator('#lec-content').focus()
        page.keyboard.press('/')
        check('vi 키를 켜도 Equion 화면의 / 는 명령 줄', page.evaluate("() => document.activeElement.className") == 'eq-input', page.evaluate("() => document.activeElement.className"))

        print('[7. 다른 프로젝트 · 모두 펼치기]')
        page.keyboard.type('an gra', delay=20)
        page.evaluate("(path) => import('/static/js/api.js').then((a) => a.postJSON('/api/open', { path }))", str(other))
        until(page, lambda: page.evaluate("() => window.__S.tab?.name") == '물가 분석', 15000)
        if not page.locator('#lec-equion-list').is_visible():   # 처음 연 프로젝트는 '파일' 탭부터
            page.locator('[role=tab]', has_text='Equion').first.click()
        until(page, "() => document.querySelector('#lec-equion-list .row.eq-file')?.dataset.eq === '물가.equion'", 15000)
        page.locator('#lec-equion-list .row.eq-file').first.click()
        ready(page, until, '물가')
        page.locator('.eq-dock:visible .eq-input').focus()
        page.keyboard.press('ArrowUp')
        check('이 프로젝트에서 친 줄은 아직 없다', page.evaluate(LINE) == '', page.evaluate(LINE))
        page.keyboard.press('Control+1')
        until(page, lambda: page.evaluate("() => window.__S.tab?.name") == '소비 분석', 10000)
        check('돌아오면 치던 글과 보던 식 그대로', until(page, lambda: page.evaluate(LINE) == 'an gra' and page.evaluate(TITLE) == 'eq_c', 8000), [page.evaluate(LINE), page.evaluate(TITLE)])
        page.click('#lec-doctab-spread')
        page.wait_for_timeout(500)
        cell = page.locator('.lec-pane.sp-cell:has(.eq-dock)').first
        ok = cell.locator('.eq-input').is_visible()
        box, dock = cell.bounding_box(), cell.locator('.eq-dock').bounding_box()
        check('모두 펼치기 — 줄은 그 칸의 맨 아래에, 칸을 넘지 않는다', ok and dock['x'] >= box['x'] - 1 and dock['x'] + dock['width'] <= box['x'] + box['width'] + 1 and dock['y'] + dock['height'] <= box['y'] + box['height'] + 1, [box, dock])
        page.click('#lec-doctab-spread')

        print('[8. 한 번에 지우기]')
        page.evaluate(f"() => window.__open('{FILE}', [])")
        ready(page, until, '나라')
        for x in ('t1 = Y + 1', 't2 = Y + 2', 't3 = Y + 3'):
            typed(page, x)
            page.keyboard.press('Enter')
            until(page, lambda x=x: row(page, x[:2], FILE).count() == 1, 15000)
        row(page, 't1', FILE).click()
        ready(page, until, 't1')
        row(page, 't3', FILE).click(modifiers=['Shift'])
        check('셋을 골랐다', page.evaluate(PICKED) == ['t1', 't2', 't3'], page.evaluate(PICKED))
        menu_on(page, 't2')
        check('— 앞서 다시 추정한 폼은 닫혔다', page.evaluate(FORM) == '', page.evaluate(FORM)[:60])
        menu_pick(page, '지우기')
        until(page, lambda: '지운다' in page.evaluate(FORM) or '지우기' in page.evaluate(FORM), 10000)
        check('지우기 폼에 셋의 이름', 't1' in page.evaluate(f"() => [...{CUR}.querySelectorAll('.eq-form input, .eq-form textarea')].map((i) => i.value).join(' ')"), page.evaluate(FORM)[:120])
        submit(page)
        check('셋이 목록에서 없어지고 파일 전체의 화면으로', until(page, lambda: not {'t1', 't2', 't3'} & set(page.evaluate(ROWS)) and page.evaluate(TITLE) == '나라', 20000), [page.evaluate(ROWS)[-6:], page.evaluate(TITLE)])
        check('— 고른 것도 비었다', page.evaluate(PICKED) == [], page.evaluate(PICKED))
        page.close()

        print('[9. 영어 화면]')
        saved = json.loads((config / 'config.json').read_text(encoding='utf-8'))
        en = ctx.new_page()
        en.on('pageerror', lambda e: errors.append('영어: ' + str(e)[:300]))
        en.goto(url)
        en.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        en.evaluate("() => import('/static/js/api.js').then((a) => a.postJSON('/api/config', { language: 'en', vi_keys: false }))")
        en.close()
        en = load(ctx, url, errors)
        en.locator('#lec-equion-list .row.eq-file').first.click()
        until(en, DOCK, 30000)
        hint = en.evaluate(HINT)
        check('명령 줄의 안내와 단추가 영어로', 'Enter run' in hint and en.inner_text('.eq-dock:visible [data-line-act=history]') == 'History', [hint, en.inner_text('.eq-dock:visible')])
        row(en, 'Y', FILE).click()
        row(en, 'CP', FILE).click(modifiers=['Control'])
        menu_on(en, 'CP')
        check('메뉴도', menu_items(en, sub=False)[0].startswith('Open 2 together'), menu_items(en, sub=False))
        en.keyboard.press('Escape')
        en.evaluate("() => import('/static/js/api.js').then((a) => a.postJSON('/api/config', { language: 'ko' }))")
        b.close()
    stop(server, base / 'none')

    print('[10. 저녁 — 원격 모드]')
    server, url, port = serve_remote(proj, config, {'remote_users': [USER], 'remote_roots': [str(base)], 'restore_last': False, 'remote_terminal': True})
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1024, 'height': 720}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
        page = load(ctx, url, errors)
        page.locator('#lec-equion-list .row.eq-file').first.click()
        check('같은 목록과 줄', ready(page, until, '나라') and until(page, DOCK, 10000) and 'eq_long' in page.evaluate(ROWS), page.evaluate(ROWS))
        page.locator('.eq-dock:visible .eq-input').focus()
        page.keyboard.press('ArrowUp')
        check('친 줄은 원격 모드의 설정에 따로 — 아직 없다', page.evaluate(LINE) == '', page.evaluate(LINE))
        page.click('.eq-dock:visible [data-line-act=history]')
        check('— 기록 창의 이 파일의 한 일은 같다 (Claude 의 것도)', until(page, lambda: page.locator('.eq-hist-row:visible', has_text='eq_long').count() >= 1, 10000), page.evaluate(HIST))
        page.keyboard.press('Escape')
        typed(page, 'an des')
        check('제안도', until(page, lambda: page.evaluate(GHOST) or page.evaluate(PRE), 8000), page.evaluate(PRE))
        typed(page, 'show eq_long')
        page.keyboard.press('Enter')
        check('실행', until(page, lambda: page.evaluate(OUT_H1).startswith('eq_long'), 20000), page.evaluate(OUT_H1))
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
