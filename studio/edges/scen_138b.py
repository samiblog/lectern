"""0.138.0 사람 시나리오 — 0.137 의 Equion 탭을 쓰던 두 사람이 판을 올린 날 (D256). 한 사람은 Lectern, 한 사람은 Lectern Studio 를 깐다.

1. 보고서만 쓰는 사람 — Lectern 으로 올린다. equion 을 설치하고 등록해 둔 PC 인데도 화면 · 메뉴 · 설정 · 설명서 어디에도 분석이 없다. 보고서 속 .equion 링크는 앱이 열지 않는다.
2. 분석도 하는 사람 — Studio 로 올린다. 같은 프로젝트 · 같은 작업 파일, 예전 명령 줄에서 친 줄도 이어진다. 따로 설치한 equion 을 쓰고 있어도 그대로 돈다.
3. 등록이 틀렸다 — 분석 공간이 까닭과 할 일을 말하고, 보고서 공간은 멀쩡하다.
4. 영어 화면 — 스위치 · 메뉴 · 명령 줄의 단추가 영어로.
5. 저녁, 태블릿에서 원격 모드로 — 원격 터미널을 켜기 전에는 막혀 있다고 말한다. 켜면 같은 작업 파일에 명령을 친다. 프로젝트 밖은 막힌다.

실제 equion(0.12 이상)을 띄운다 — 없으면 건너뛴다."""
import json
import os
import traceback

from kit import ACTIVE, EXE, FILES, HIST, INPUT, OUT, SPACE, TABS, claude, example, hook, load, make, open_file, open_obj, ready, row, typed, version_of
from playwright.sync_api import sync_playwright

from harness import access_jwt, check, expect, fails, report, serve, serve_remote, stop, until

base, proj, config = make('lec-scen138b-', '나라 분석')
(proj / '보고서.md').write_text('# 보고서\n\n소비를 본다. [작업 파일](모형.equion)\n', encoding='utf-8')
A = '모형.equion'
example(proj, A, (['est', 'cons', 'dlog(CP) c dlog(Y)'],))
CONF = config / 'config.json'
REG = config / 'addons' / 'equion.json'
WORDS = ('equion', 'Equion', '분석 공간', '추정', '시리즈', '작업 파일')
USER = 'me@example.com'
CALL = """([op, args]) => Promise.all([import('/static/js/store.js'), import('/static/js/api.js')]).then(([m, a]) => fetch('/api/equion/call', { method: 'POST',
  headers: { 'Content-Type': 'application/json', 'X-Token': a.apiToken() }, body: JSON.stringify({ p: m.S.tab.id, op, args }) }).then(async (r) => [r.status, r.status === 404 ? {} : await r.json()]))"""


def settings(**kw):
    d = json.loads(CONF.read_text(encoding='utf-8'))
    d.update(kw)
    CONF.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')


errors = []
server = None
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})

        print('[1. 보고서만 쓰는 사람 — Lectern]')
        # 0.137 이 적어 둔 것 — 그 프로젝트에서 친 줄
        server, url, port = serve(proj, config, {'LECTERN_TEST_EDITION': 'lectern'})
        stop(server, base / 'none')
        d = json.loads(CONF.read_text(encoding='utf-8'))
        d.setdefault('projects', {}).setdefault(os.path.normcase(str(proj)), {'doc': None, 'scroll': {}, 'docs': []})['equion_lines'] = [{'line': 'an granger Y CP'}, {'line': 'ls cons dlog(CP) c dlog(Y)'}]
        CONF.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')
        server, url, port = serve(proj, config, {'LECTERN_TEST_EDITION': 'lectern'})
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_function("() => document.querySelectorAll('#lec-tree .row').length > 0", timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")
        check('공간 스위치도 꽂힌 파일도 없다', page.locator('#lec-spaces, #lec-space').count() == 0 and page.locator('meta[name=lec-ext]').count() == 0 and page.locator('link[href^="/ext/"]').count() == 0)
        page.locator('#lec-content').focus()
        page.keyboard.press('F9')
        page.keyboard.press('Shift+F9')
        check('F9 는 아무 일도 하지 않는다', page.evaluate(SPACE) == [False, False] and not errors, errors)
        page.locator('#lec-tree .row.file', has_text='보고서').click()
        until(page, "() => window.__S.pane.view.innerText.includes('소비를 본다')", 10000)
        page.locator('.pane a, #lec-view a', has_text='작업 파일').first.click()
        page.wait_for_timeout(600)
        check('보고서 속 작업 파일 링크를 눌러도 보고서 그대로', '소비를 본다' in page.evaluate("() => window.__S.pane.view.innerText"))
        code = page.evaluate("() => Promise.all(['/ext/js/main.js', '/api/equion/status', '/api/studio/state'].map((u) => fetch(u).then((r) => r.status)))")
        check('서버에도 없다 (404)', code == [404, 404, 404], code)
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        text = page.evaluate("() => { document.querySelectorAll('#lec-settings [hidden]').forEach((e) => { e.hidden = false; }); return document.querySelector('#lec-settings').textContent; }")
        check('설정에 분석의 말이 없다', not [w for w in WORDS if w in text], [w for w in WORDS if w in text])
        page.keyboard.press('Escape')
        keys = page.evaluate("() => import('/static/js/help.js').then((h) => JSON.stringify((h.SHORTCUTS || h.shortcuts?.() || [])))")
        check('단축키 표에도', keys != '[]' and not [w for w in WORDS if w in keys], [w for w in WORDS if w in keys])
        page.close()
        stop(server, base / 'none')
        kept = next(v for k, v in json.loads(CONF.read_text(encoding='utf-8'))['projects'].items() if '나라 분석' in k)
        check('— 예전에 친 줄은 지우지 않고 둔다 (Studio 로 올리면 다시 쓴다)', len(kept.get('equion_lines', [])) == 2, kept)

        print('[2. 분석도 하는 사람 — Lectern Studio]')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors)
        check('같은 작업 파일이 그대로', until(page, lambda: page.locator(FILES).count() == 1, 30000) and open_file(page, A), page.evaluate(TABS))
        check('— 추정해 둔 식도', open_obj(page, 'cons') and 'dlog(Y)' in page.evaluate(OUT))
        page.locator(INPUT).focus()
        page.keyboard.press('Control+r')
        check('0.137 의 명령 줄에서 친 줄이 이어진다', until(page, lambda: 'an granger Y CP' in (page.evaluate(HIST) or []), 8000), page.evaluate(HIST))
        page.locator('.eq-hist-row', has_text='granger').first.click()
        page.keyboard.press('Enter')
        check('— 골라서 바로 다시', until(page, lambda: page.evaluate(ACTIVE) == '결과' and 'ranger' in page.evaluate(OUT), 20000), page.evaluate(OUT)[:100])
        page.locator('#lec-spaces [data-space=doc]').click()
        page.locator('#lec-tree .row.file', has_text='보고서').click()
        until(page, "() => window.__S.pane.view.innerText.includes('소비를 본다')", 10000)
        page.locator('.pane a, #lec-view a', has_text='작업 파일').first.click()
        check('보고서 속 작업 파일 링크 — 분석 공간에서 열린다', until(page, lambda: page.evaluate(SPACE) == [True, False] and page.evaluate(ACTIVE) == '모형', 10000), page.evaluate(ACTIVE))
        page.close()
        stop(server, base / 'none')

        print('[3. 등록이 틀렸다]')
        good = REG.read_text(encoding='utf-8')
        REG.write_text(json.dumps(json.loads(good) | {'exe': str(base / '없는' / 'equion.exe')}), encoding='utf-8')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors, analysis=False)
        page.locator('#lec-content').focus()
        page.keyboard.press('F9') if page.evaluate(SPACE) == [False, False] else None
        check('분석 공간이 까닭을 말한다', until(page, "() => /없|찾/.test(document.querySelector('.st-files-info')?.textContent || '')", 20000), page.inner_text('#lec-space')[:200])
        check('— 새 작업 파일도 눌리지 않는다', page.locator('.st-top [data-act=new]').is_disabled())
        page.keyboard.press('F9')
        check('— 보고서 공간은 멀쩡하다', until(page, lambda: page.evaluate(SPACE) == [False, False], 3000) and page.locator('#lec-tree .row').count() > 0)
        page.close()
        stop(server, base / 'none')
        REG.write_text(good, encoding='utf-8')

        print('[4. 영어 화면]')
        settings(language='en')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors)
        until(page, lambda: page.locator(FILES).count() == 1, 30000)
        open_file(page, A)
        words = page.inner_text('#lec-spaces') + page.inner_text('.st-top') + page.inner_text('.st-files-head') + page.inner_text('.st-out-head') + page.get_attribute('.st-filter input', 'placeholder')
        ours = [w for w in words.replace('\n', ' ').split(' ') if any('가' <= c <= '힣' for c in w)]
        groups = ' '.join(page.locator('.st-groups .eq-group').all_inner_texts())
        check('스위치 · 단추 · 기록이 영어로 (equion 이 보낸 글은 그 말 그대로)', 'Analysis' in words and 'Report' in words and not [w for w in ours if w not in groups and w not in page.inner_text('.st-state') and '모형' not in w], ours)
        page.close()
        stop(server, base / 'none')
        settings(language='ko')

        print('[5. 저녁 — 원격 모드]')
        REMOTE = {'remote_users': [USER], 'remote_roots': [str(base)], 'restore_last': False}
        head = {'Cf-Access-Jwt-Assertion': access_jwt(USER)}
        server, url, port = serve_remote(proj, config, REMOTE)
        rctx = b.new_context(viewport={'width': 1024, 'height': 768}, extra_http_headers=head)
        page = load(rctx, url, errors, analysis=False)
        page.locator('#lec-content').focus()
        page.keyboard.press('F9')
        check('원격 터미널을 켜기 전 — 막혀 있다고, 켜는 법과', until(page, "() => (document.querySelector('.st-files-info')?.textContent || '').includes('remote_terminal')", 20000), page.inner_text('#lec-space')[:300])
        code, body = page.evaluate(CALL, ['list', {}])
        check('— 요청도 403', code == 403 and 'remote_terminal' in body.get('error', ''), [code, body])
        page.close()
        rctx.close()
        stop(server, base / 'none')
        server, url, port = serve_remote(proj, config, REMOTE | {'remote_terminal': True})
        (config / 'remote' / 'addons').mkdir(parents=True, exist_ok=True)
        rctx = b.new_context(viewport={'width': 1024, 'height': 768}, extra_http_headers=head)
        page = load(rctx, url, errors)
        check('켜면 — 집 PC 의 작업 파일', until(page, lambda: page.locator(FILES).count() == 1, 40000) and open_file(page, A), page.inner_text('.st-files')[:200])
        typed(page, 'CPL = log(CP)')
        page.keyboard.press('Enter')
        check('명령을 치면 집 PC 의 파일이 바뀐다', until(page, lambda: row(page, 'CPL', A).count() == 1, 20000) and 'CPL' in (proj / A).read_text(encoding='utf-8'), page.evaluate('() => document.querySelector(".st-dock .eq-pre").innerText'))
        check('태블릿 폭에서도 옆으로 넘치지 않는다', page.evaluate("() => document.documentElement.scrollWidth <= innerWidth && document.querySelector('.st-dock').getBoundingClientRect().right <= innerWidth + 1"))
        code, body = page.evaluate(CALL, ['outline', {'path': '../../밖.equion'}])
        check('프로젝트 밖 경로는 막힌다', code in (403, 404), [code, body])
        code, body = page.evaluate(CALL, ['outline', {'path': '보고서.md'}])
        check('— 작업 파일이 아닌 파일도', code in (400, 403, 404), [code, body])
        page.close()
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
