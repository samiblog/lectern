"""0.124.0 사람 시나리오 — 밖에서 원격으로 집 PC 의 Claude Code 와 일하는 저녁 (터미널 입력창 D239). Claude Code 는 harness 의 흉내(MINI_AI).

1. 노트북 브라우저로 원격 Lectern 을 연다 — 터미널을 열면 입력창이 처음부터 있고 초점도 거기, 받는 터미널 → 1.
2. 입력창에서 AI 도구를 띄운다 (PowerShell 에 명령 한 줄).
3. 첫 요청을 쓰다 고친다 — Shift+← 로 고른 낱말을 바꾸고, Shift+Enter 로 둘째 줄, 부호(· — …). Enter 한 번에 요청 하나로 간다.
4. 도구가 고르라고 묻는다 — 빈 칸에서 ↓ ↓ ↑ 와 Enter 로 고른다.
5. 오래 걸리는 일 — 그사이 다음 요청을 쓰다가 Esc 로 멈춘다 (쓰던 글은 칸에 남는다), 그 글을 보낸다.
   다음 일에서는 일하는 중에 보낸 요청이 줄을 섰다가 끝나면 간다.
6. 빈 칸의 Shift+Tab 으로 계획 모드, Tab.
7. 문서를 보다 Shift+→ — 위치가 입력창에 들어가고, 이어 써서 보낸다.
8. 보낸 요청을 Ctrl+↑ 로 불러 고쳐 다시.
9. 와이파이가 잠깐 끊긴다 — 보내지 못한 글은 칸에 남고, 다시 Enter 로 한 번만 간다.
10. 로그인 시간이 지났다 — 보내지 못하고, 안내대로 F5. 다시 불러와도 글이 칸에 남아 있고, 도구도 그대로 돌고 있어 보낸다.
11. 긴 자료를 붙여 넣어 묻는다 (16,377자 — 보내는 조각의 경계가 붙여넣기 끝 표시의 ESC 바로 뒤에 온다).
12. 입력창을 끄고 터미널에 직접 쳐서 도구를 끝낸다 — 원격 설정 파일에만 남는다."""
import hashlib
import json
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, ai_events, check, expect, fails, mini_ai, report, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen124-'))
proj = base / '보고서 과제'
config = base / 'config'
(proj / 'docs').mkdir(parents=True)
(proj / 'docs' / '보고서.md').write_text('# 구리 수요 보고서\n\n## 1. 요약\n\n구리 값은 올해 12% 올랐다.\n\n## 2. 시장\n\n재고가 줄고 수요가 늘었다.\n\n'
                                       '## 3. 전망\n\n내년에도 오를 것으로 본다.\n', encoding='utf-8')
AI = mini_ai(base)
USER = 'me@example.com'
SETTINGS = {'remote_users': [USER], 'remote_roots': [str(base)], 'remote_terminal': True, 'restore_last': False}

VALUE = "() => document.querySelector('#lec-term-input').value"
SHOWN = "() => !document.querySelector('#lec-term-compose').hidden && !!document.querySelector('#lec-term-compose').offsetHeight"
FOCUSED = "() => document.activeElement?.id === 'lec-term-input'"
TO = "() => document.querySelector('#lec-term-compose-to').textContent"
FAILED = "() => document.querySelector('#lec-term-compose').classList.contains('failed')"
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t && !t.hidden ? t.textContent : ''; }"


def norm(s):
    return ''.join(s.split())


def said(text):
    """도구가 찍는 요청의 꼴 (빈칸을 뺀 repr)"""
    if len(text) <= 400:
        return norm(repr(text)[1:-1])
    return norm(f"len={len(text)} sha={hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]} head={repr(text[:20])[1:-1]} tail={repr(text[-20:])[1:-1]}")


server, url, port = serve_remote(proj, config, SETTINGS)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
        page = ctx.new_page()
        dialogs = []
        page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: 'docs/보고서.md' }))")
        page.wait_for_selector('#lec-view h1')
        ev = lambda: ai_events(page)  # noqa: E731
        asks = lambda: [v for t, v in ev() if t.startswith('ASK#')]  # noqa: E731
        has = lambda tag, value=None: any(t == tag and (value is None or v == norm(str(value))) for t, v in ev())  # noqa: E731

        def box(*keys):
            for k in keys:
                if k.startswith('@'):
                    page.keyboard.press(k[1:])
                else:
                    page.keyboard.type(k)

        print('[1. 원격 화면 — 입력창이 처음부터]')
        page.keyboard.press('Control+`')
        expect(page, '터미널을 열면 입력창이 보이고 초점이 거기', lambda: page.evaluate(SHOWN) and page.evaluate(FOCUSED), ms=20000)
        check('받는 터미널 → 1', page.evaluate(TO) == '→ 1', page.evaluate(TO))
        until(page, lambda: 'PS ' in page.evaluate("() => document.querySelector('#lec-term').innerText"), ms=20000)

        print('[2. 입력창에서 AI 도구를 띄운다]')
        box(f'& "{sys.executable}" "{AI}"', '@Enter')
        expect(page, '도구가 떴다 (READY)', lambda: has('READY'), ms=20000)
        check('입력창은 비고 초점은 그대로', page.evaluate(VALUE) == '' and page.evaluate(FOCUSED))

        print('[3. 첫 요청 — 칸 안에서 고치고 둘째 줄]')
        box('보고서 2절을 늘여 줘', '@ArrowLeft', '@ArrowLeft', '@Shift+ArrowLeft', '@Shift+ArrowLeft', '줄여')
        check('Shift+← 로 고른 낱말을 바꿈 — 도구는 아직 받지 않음', page.evaluate(VALUE) == '보고서 2절을 줄여 줘' and not asks(), (page.evaluate(VALUE), asks()))
        box('@End', '@Shift+Enter', '표는 그대로 두고 · 숫자는 바꾸지 마 — 꼭…')
        first = '보고서 2절을 줄여 줘\n표는 그대로 두고 · 숫자는 바꾸지 마 — 꼭…'
        check('두 줄이 칸에 (Shift+Enter 는 새 줄)', page.evaluate(VALUE) == first, repr(page.evaluate(VALUE)))
        page.keyboard.press('Enter')
        expect(page, 'Enter 한 번 — 두 줄이 요청 하나로, 부호도 그대로', lambda: asks() == [said(first)], lambda: asks())
        expect(page, '— 도구가 끝냄', lambda: has('DONE', 1))
        check('칸은 비었다', page.evaluate(VALUE) == '')

        print('[4. 도구가 고르라고 묻는다 — 빈 칸의 ↓ ↑ Enter]')
        box('결론을 고를 수 있게 물어봐 줘', '@Enter')
        expect(page, '고르는 창', lambda: has('MENU'))
        box('@ArrowDown', '@ArrowDown', '@ArrowUp')
        expect(page, '↓ ↓ ↑ 가 도구로 (셋째에 갔다가 둘째)', lambda: [v for t, v in ev() if t == 'AT'] == ['2', '3', '2'], lambda: ev()[-4:])
        page.keyboard.press('Enter')
        expect(page, '빈 칸의 Enter 로 고름 — 아니오', lambda: has('PICK', '아니오'), lambda: ev()[-3:])

        print('[5. 오래 걸리는 일 — 쓰던 글을 두고 Esc 로 멈춤, 줄 선 요청]')
        box('자료를 오래 찾아 줘', '@Enter')
        expect(page, '도구가 일한다', lambda: has('WORK', 3))
        box('그 대신 3절부터 봐 줘')
        page.keyboard.press('Escape')
        expect(page, 'Esc — 도구가 멈춤', lambda: has('INTERRUPTED', 3), lambda: ev()[-3:])
        check('— 쓰던 글은 칸에 그대로', page.evaluate(VALUE) == '그 대신 3절부터 봐 줘', page.evaluate(VALUE))
        page.keyboard.press('Enter')
        expect(page, '그 글을 보냄', lambda: asks()[-1:] == [said('그 대신 3절부터 봐 줘')], lambda: asks()[-2:])
        box('다시 오래 찾아 줘', '@Enter')
        expect(page, '다시 일한다', lambda: has('WORK', 5))
        box('끝나면 표로 정리해 줘', '@Enter')
        expect(page, '일하는 중에 보낸 요청은 줄을 선다', lambda: has('QUEUED', 1))
        expect(page, '— 일이 끝나면 그 요청이 간다', lambda: asks()[-1:] == [said('끝나면 표로 정리해 줘')] and has('DONE', 6), lambda: ev()[-4:], ms=10000)

        print('[6. 빈 칸의 Shift+Tab·Tab]')
        page.keyboard.press('Shift+Tab')
        expect(page, 'Shift+Tab — 계획 모드', lambda: has('MODE', 'plan'))
        check('초점은 입력창에 남는다', page.evaluate(FOCUSED))
        page.keyboard.press('Shift+Tab')
        page.keyboard.press('Shift+Tab')
        expect(page, '— 두 번 더 누르면 기본 모드로', lambda: [v for t, v in ev() if t == 'MODE'] == ['plan', 'auto', 'default'])
        page.keyboard.press('Tab')
        expect(page, '빈 칸의 Tab 도 도구로', lambda: has('TAB'))

        print('[7. 문서를 보다 Shift+→]')
        page.locator('#lec-view p', has_text='내년에도').click()
        page.keyboard.press('Shift+ArrowRight')
        expect(page, '위치가 입력창에 (초점도)', lambda: page.evaluate(VALUE).startswith('@docs/보고서.md') and page.evaluate(FOCUSED), lambda: page.evaluate(VALUE))
        check('— 도구에는 아직 가지 않았다', len(asks()) == 6, asks()[-1:])
        where = page.evaluate(VALUE)
        box('@End', '근거를 붙여 줘', '@Enter')
        sent = where + '근거를 붙여 줘'
        expect(page, '이어 쓴 요청이 위치와 함께 간다', lambda: asks()[-1:] == [said(sent)], lambda: (asks()[-1:], said(sent)))

        print('[8. 보낸 요청을 다시]')
        page.keyboard.press('Control+ArrowUp')
        check('Ctrl+↑ — 바로 앞 요청', page.evaluate(VALUE) == sent, page.evaluate(VALUE))
        page.keyboard.press('Control+ArrowUp')
        check('Ctrl+↑ 한 번 더 — 그 앞', page.evaluate(VALUE) == '끝나면 표로 정리해 줘', page.evaluate(VALUE))
        box('@End', ' — 두 줄로')
        page.keyboard.press('Enter')
        expect(page, '고쳐 보냄', lambda: asks()[-1:] == [said('끝나면 표로 정리해 줘 — 두 줄로')], lambda: asks()[-1:])

        print('[9. 와이파이가 잠깐 끊긴다]')
        n = len(asks())
        page.route('**/api/term/input', lambda route: route.abort())
        box('끊겨도 남아야 할 요청', '@Enter')
        expect(page, '보내지 못하면 글이 칸에 남고 테두리가 붉다', lambda: page.evaluate(VALUE) == '끊겨도 남아야 할 요청' and page.evaluate(FAILED), lambda: page.evaluate(VALUE))
        lost_toast = page.evaluate(TOAST)
        check('— 알림: 입력창에 남겨 두었다', '입력창에 남겨' in lost_toast, lost_toast)
        page.wait_for_timeout(600)
        check('— 도구는 받지 않았다', len(asks()) == n, asks()[n:])
        page.unroute('**/api/term/input')
        page.keyboard.press('Enter')
        expect(page, '다시 Enter — 한 번만 간다', lambda: asks()[n:] == [said('끊겨도 남아야 할 요청')], lambda: asks()[n:])
        page.wait_for_timeout(600)
        check('— 두 번 가지 않았다', asks()[n:] == [said('끊겨도 남아야 할 요청')], asks()[n:])

        print('[10. 로그인 시간이 지났다 — F5]')
        n = len(asks())
        page.route('**/api/term/**', lambda route: route.abort('accessdenied'))
        box('로그인 뒤에도 보낼 요청', '@Enter')
        expect(page, '보내지 못하고 글이 남는다', lambda: page.evaluate(VALUE) == '로그인 뒤에도 보낼 요청' and page.evaluate(FAILED))
        expired_toast = page.evaluate(TOAST)
        check('— 알림이 F5 를 알려 준다 (원격에서 로그인 시간이 지났을 때 할 일)', 'F5' in expired_toast and '입력창에 남' in expired_toast, expired_toast)
        page.unroute('**/api/term/**')
        page.reload()
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        expect(page, '다시 불러와도 글이 칸에 남아 있다', lambda: page.evaluate(VALUE) == '로그인 뒤에도 보낼 요청', lambda: page.evaluate(VALUE), ms=10000)
        if not page.evaluate(SHOWN):
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+`')
        expect(page, '터미널을 열면 입력창에 초점', lambda: page.evaluate(SHOWN) and page.evaluate(FOCUSED), ms=15000)
        expect(page, '도구는 그대로 돌고 있다 (지난 출력이 다시 보임)', lambda: has('READY') and len(asks()) == n, lambda: len(asks()), ms=15000)
        page.keyboard.press('Enter')
        expect(page, '보낸다', lambda: asks()[n:] == [said('로그인 뒤에도 보낼 요청')], lambda: asks()[n:])
        expect(page, '— 칸은 빈다', lambda: page.evaluate(VALUE) == '')

        print('[11. 긴 자료를 붙여 넣어 묻는다]')
        line = '2024-01 구리 재고 10,593 t · 출처 LME — 월말 값…\n'
        long_text = (line * (16377 // len(line) + 1))[:16376] + '?'
        check('자료의 길이 16,377자 (보내는 조각 16,384 = 표시 6 + 글 + ESC)', len(long_text) == 16377)
        page.fill('#lec-term-input', long_text)
        page.keyboard.press('Enter')
        expect(page, '긴 요청이 하나로 온전히 간다', lambda: asks()[-1:] == [said(long_text)], lambda: asks()[-1:], ms=15000)
        check('— 도구가 중간에 Esc 를 받지 않았다', not [x for x in ev() if x[0] == 'ESC'], [x for x in ev() if x[0] == 'ESC'])

        print('[12. 입력창을 끄고 터미널에 직접]')
        page.click('#lec-term-compose-btn')
        expect(page, '입력창이 사라진다', lambda: not page.evaluate(SHOWN))
        page.locator('#lec-term .term-box:not([hidden])').first.click()
        page.keyboard.type('QUIT')
        page.keyboard.press('Enter')
        expect(page, '직접 친 QUIT 으로 도구가 끝난다', lambda: has('BYE'), lambda: ev()[-3:], ms=8000)
        rfile = config / 'remote' / 'config.json'
        saved = json.loads(rfile.read_text(encoding='utf-8')).get('terminal_composer')
        check('원격 설정 파일에 끔', saved == 'off', saved)
        desk = config / 'config.json'
        check('창 모드의 설정 파일은 그대로', not desk.exists() or json.loads(desk.read_text(encoding='utf-8')).get('terminal_composer') in (None, 'auto'))
        check('묻는 창은 뜨지 않았다 (보낸 것은 모두 도구 안 — 붙여넣기 모드)', not dialogs, dialogs)
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
