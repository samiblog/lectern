"""0.124.0 사람 시나리오 2 — 창에서 하루 종일 터미널 둘로 일하다 입력창을 켠다 (터미널 입력창 D239). Claude Code 는 harness 의 흉내(MINI_AI).

1. 아침 — 창 모드라 입력창이 없다. 터미널에 바로 친다.
2. 오후 — 오래 쓴 터미널의 입력이 느려 설정 창에서 '터미널 입력창: 켬'. 칸이 생기고 터미널 화면은 그 위에서 끝난다.
3. 1번에 AI 도구를 띄우고, 터미널을 하나 더(2번 — 명령용). 새 터미널이 받는 곳(→ 2)이 되고, 명령은 2번에만 간다.
4. Shift+F6 으로 받는 곳을 1번으로 바꿔 도구에 요청.
5. 문서의 두 곳을 Ctrl+Shift+→ 로 모으고(초점은 문서) F6 으로 입력창에 와 이어 쓴다.
6. Shift+2 로 2번에 보낸 위치 — 칸 머리줄을 눌러 받는 곳을 1번으로 바꿔 도구에 보낸다 (글은 그대로).
7. 2번 셸을 ↻ 로 다시 시작 — 초점은 입력창. 셸을 exit 로 끝내면 보내지 않고 알리고, 빈 칸의 Enter 로 다시 띄운다.
8. 다른 프로젝트 탭에 쓰다 만 글 — 돌아오면 이 프로젝트의 글이, 다시 가면 그 글이.
9. 패널을 감췄다 다시 열면(Ctrl+`) 초점은 입력창.
10. 영어 화면으로 — 입력창의 안내 글이 영어, 도구는 그대로 돌고 있어 보낸다.
11. 설정을 '자동'으로 되돌리면 창에서는 입력창이 사라지고, Shift+→ 는 도구에 바로 (Enter 는 사람이 — 터미널에서)."""
import json
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ai_events, check, expect, fails, mini_ai, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen124b-'))
proj = base / '분석'
other = base / '다른 과제'
config = base / 'config'
(proj / 'docs').mkdir(parents=True)
other.mkdir(parents=True)
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'restore_last': False}), encoding='utf-8')
(proj / 'docs' / '분석.md').write_text('# 가격 분석\n\n첫째 문단 — 1분기 가격.\n\n둘째 문단 — 2분기 가격.\n\n셋째 문단 — 전망.\n', encoding='utf-8')
(other / '메모.md').write_text('# 다른 메모\n\n다른 프로젝트의 글.\n', encoding='utf-8')
AI = mini_ai(base)

VALUE = "() => document.querySelector('#lec-term-input').value"
SHOWN = "() => !document.querySelector('#lec-term-compose').hidden && !!document.querySelector('#lec-term-compose').offsetHeight"
FOCUSED = "() => document.activeElement?.id === 'lec-term-input'"
TO = "() => document.querySelector('#lec-term-compose-to').textContent"
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t && !t.hidden ? t.textContent : ''; }"
IN_DOC = "() => !document.activeElement?.closest?.('#lec-term')"
PANE = """(n) => import('/static/js/store.js').then((m) => { const term = (m.S.tab?.terms || []).find((x) => x.n === n); if (!term) return '';
  const b = term.xterm.buffer.active; let out = ''; for (let i = 0; i < b.length; i++) out += b.getLine(i).translateToString(true) + '\\n'; return out; })"""


def norm(s):
    return ''.join(s.split())


def saved(key):
    try:
        return json.loads((config / 'config.json').read_text(encoding='utf-8')).get(key)
    except (OSError, ValueError):
        return None


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = ctx.new_page()
        dialogs = []
        page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        OPEN = "(path) => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path }))"
        page.evaluate(OPEN, 'docs/분석.md')
        page.wait_for_selector('#lec-view h1')
        ev = lambda: ai_events(page, 0)  # noqa: E731
        asks = lambda: [v for t, v in ev() if t.startswith('ASK#')]  # noqa: E731
        pane = lambda n: norm(page.evaluate(PANE, n))  # noqa: E731

        def box(*keys):
            for k in keys:
                if k.startswith('@'):
                    page.keyboard.press(k[1:])
                else:
                    page.keyboard.type(k)

        print('[1. 아침 — 창 모드, 터미널에 바로]')
        page.keyboard.press('Control+`')
        until(page, lambda: 'PS' in pane(0), ms=20000)
        check('입력창이 없다 (창 모드 — 자동)', not page.evaluate(SHOWN))
        page.locator('#lec-term .term-box:not([hidden])').first.click()
        page.keyboard.type('Write-Output ("아침" + "-직접")')
        page.keyboard.press('Enter')
        expect(page, '터미널에 바로 친 명령이 실행된다', lambda: pane(0).count('아침-직접') >= 1 and pane(0).count('아침') >= 2, lambda: pane(0)[-80:])

        print('[2. 오후 — 설정 창에서 켬]')
        page.locator('#lec-view p').first.click()
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        page.click('#lec-settings .set-nav button[data-set="term"]')
        page.locator('#lec-settings input[name="terminal_composer"][value="on"]').check()
        expect(page, '설정에 켬', lambda: saved('terminal_composer') == 'on')
        page.keyboard.press('Escape')
        expect(page, '입력창이 생긴다', lambda: page.evaluate(SHOWN))
        BELOW = """() => { const s = document.querySelector('#lec-term .term-box:not([hidden]) .xterm-screen').getBoundingClientRect();
          const b = document.querySelector('#lec-term-compose').getBoundingClientRect(); return s.bottom <= b.top + 1; }"""
        expect(page, '— 터미널 화면은 입력창 위에서 끝난다', BELOW)

        print('[3. 1번에 AI 도구, 2번은 명령용]')
        page.click('#lec-term-input')
        box(f'& "{sys.executable}" "{AI}"', '@Enter')
        expect(page, '1번에 도구가 떴다', lambda: ('READY', '') in ev(), ms=20000)
        page.click('#lec-term-new')
        until(page, lambda: 'PS' in pane(1), ms=20000)
        expect(page, '새 터미널이 받는 곳 (→ 2), 초점은 입력창', lambda: page.evaluate(TO) == '→ 2' and page.evaluate(FOCUSED), lambda: (page.evaluate(TO), page.evaluate(FOCUSED)))
        box('Write-Output ("둘째" + "-셸")', '@Enter')
        expect(page, '명령은 2번에서 실행된다', lambda: '둘째-셸' in pane(1), lambda: pane(1)[-80:])
        check('— 1번의 도구는 받지 않았다', not asks(), asks())

        print('[4. Shift+F6 으로 1번에]')
        page.keyboard.press('Shift+F6')
        expect(page, '받는 곳이 → 1, 초점은 입력창', lambda: page.evaluate(TO) == '→ 1' and page.evaluate(FOCUSED), lambda: page.evaluate(TO))
        box('분석.md 의 1분기를 다시 봐 줘', '@Enter')
        expect(page, '도구가 요청을 받았다', lambda: asks() == [norm('분석.md 의 1분기를 다시 봐 줘')], lambda: asks())
        check('— 2번에는 가지 않았다', '1분기' not in pane(1))

        print('[5. 문서의 두 곳을 모아서]')
        page.locator('#lec-view p', has_text='첫째 문단').click()
        page.keyboard.press('Control+Shift+ArrowRight')
        page.locator('#lec-view p', has_text='셋째 문단').click()
        page.keyboard.press('Control+Shift+ArrowRight')
        two = page.evaluate(VALUE)
        check('두 위치가 입력창에 (사이를 띄어), 초점은 문서', two.count('@docs/분석.md') == 2 and ' @docs' in two and page.evaluate(IN_DOC), (two, page.evaluate(IN_DOC)))
        page.keyboard.press('F6')
        expect(page, 'F6 — 입력창으로', lambda: page.evaluate(FOCUSED))
        box('@End', ' 두 곳을 견줘 줘', '@Enter')
        expect(page, '모은 위치와 요청이 함께 간다', lambda: asks()[-1:] == [norm(two + ' 두 곳을 견줘 줘')], lambda: asks()[-1:])

        print('[6. Shift+2 로 보낸 위치를 1번으로]')
        page.locator('#lec-view p', has_text='둘째 문단').click()
        page.keyboard.press('Shift+2')
        expect(page, 'Shift+2 — 입력창에, 받는 곳 → 2', lambda: page.evaluate(VALUE).startswith('@docs/분석.md') and page.evaluate(TO) == '→ 2', lambda: (page.evaluate(VALUE), page.evaluate(TO)))
        where = page.evaluate(VALUE)
        page.locator('#lec-term .term-pane[data-n="0"] .term-pane-head').click()
        expect(page, '1번 칸 머리줄을 누르면 → 1 (글은 그대로)', lambda: page.evaluate(TO) == '→ 1' and page.evaluate(VALUE) == where, lambda: (page.evaluate(TO), page.evaluate(VALUE)))
        page.click('#lec-term-input')
        box('@End', ' 이것도', '@Enter')
        expect(page, '1번의 도구가 받는다', lambda: asks()[-1:] == [norm(where + ' 이것도')], lambda: asks()[-1:])
        check('— 2번 셸에는 위치가 가지 않았다', '@docs' not in pane(1), pane(1)[-80:])

        print('[7. 2번 셸 — 다시 시작·끝내기]')
        page.locator('#lec-term .term-pane[data-n="1"] .term-pane-head').click()
        page.click('#lec-term-restart')
        expect(page, '↻ 뒤 초점은 입력창, → 2', lambda: page.evaluate(FOCUSED) and page.evaluate(TO) == '→ 2', lambda: (page.evaluate(FOCUSED), page.evaluate(TO)), ms=15000)
        until(page, lambda: 'PS' in pane(1), ms=20000)
        box('Write-Output ("새" + "-셸")', '@Enter')
        expect(page, '새 셸에서 실행', lambda: '새-셸' in pane(1), lambda: pane(1)[-80:])
        box('exit', '@Enter')
        expect(page, '셸이 끝났다는 줄', lambda: '셸이끝났습니다' in pane(1), lambda: pane(1)[-80:], ms=10000)
        box('Write-Output 끝난-셸에')
        page.keyboard.press('Enter')
        expect(page, '끝난 셸에는 보내지 않고 알린다', lambda: '셸이 끝나 있습니다' in page.evaluate(TOAST), lambda: page.evaluate(TOAST))
        check('— 글은 칸에 남는다', page.evaluate(VALUE) == 'Write-Output 끝난-셸에', page.evaluate(VALUE))
        box('@Control+a', '@Delete', '@Enter')
        box('Write-Output ("다시" + "-띄움")', '@Enter')
        expect(page, '빈 칸의 Enter 로 셸을 다시 띄우고, 보낸 명령이 그 셸에서', lambda: '다시-띄움' in pane(1), lambda: pane(1)[-80:], ms=20000)
        check('1번의 도구는 그대로', ('BYE', '') not in ev() and len(asks()) == 3, ev()[-2:])

        print('[8. 다른 프로젝트 탭의 쓰다 만 글]')
        page.locator('#lec-term .term-pane[data-n="0"] .term-pane-head').click()
        page.click('#lec-term-input')
        box('분석 프로젝트에서 쓰던 글')
        page.evaluate("(p) => import('/static/js/api.js').then((m) => m.postJSON('/api/open', { path: p }))", str(other))
        expect(page, '둘째 프로젝트 탭', "() => document.querySelectorAll('#lec-tablist .lec-tab').length === 2", ms=15000)
        page.locator('#lec-tablist .lec-tab').filter(has_text='다른 과제').first.click()
        expect(page, '그 탭의 입력창은 비어 있다', lambda: page.evaluate(VALUE) == '', lambda: page.evaluate(VALUE), ms=10000)
        until(page, lambda: page.evaluate(SHOWN), ms=15000)
        page.click('#lec-term-input')
        box('다른 과제에서 쓰던 글')
        page.locator('#lec-tablist .lec-tab').filter(has_text='분석').first.click()
        expect(page, '돌아오면 이 프로젝트의 글', lambda: page.evaluate(VALUE) == '분석 프로젝트에서 쓰던 글', lambda: page.evaluate(VALUE), ms=10000)
        page.locator('#lec-tablist .lec-tab').filter(has_text='다른 과제').first.click()
        expect(page, '다시 가면 그 탭의 글', lambda: page.evaluate(VALUE) == '다른 과제에서 쓰던 글', lambda: page.evaluate(VALUE), ms=10000)
        page.locator('#lec-tablist .lec-tab').filter(has_text='분석').first.click()
        until(page, lambda: page.evaluate(VALUE) == '분석 프로젝트에서 쓰던 글', ms=10000)

        print('[9. 패널을 감췄다 다시]')
        page.locator('#lec-view p').first.click()
        page.keyboard.press('Control+`')
        expect(page, '감춰졌다', lambda: not page.evaluate(SHOWN))
        page.keyboard.press('Control+`')
        expect(page, '다시 열면 초점은 입력창, 글도 그대로', lambda: page.evaluate(SHOWN) and page.evaluate(FOCUSED) and page.evaluate(VALUE) == '분석 프로젝트에서 쓰던 글',
               lambda: (page.evaluate(SHOWN), page.evaluate(FOCUSED), page.evaluate(VALUE)), ms=10000)

        print('[10. 영어 화면]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en' }))")
        page.reload()
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.locator('#lec-tablist .lec-tab').filter(has_text='분석').first.click()
        page.wait_for_timeout(500)
        if not page.evaluate(SHOWN):
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+`')
        expect(page, '입력창이 다시 보이고 글도 남았다', lambda: page.evaluate(SHOWN) and page.evaluate(VALUE) == '분석 프로젝트에서 쓰던 글', lambda: page.evaluate(VALUE), ms=15000)
        ph = page.evaluate("() => document.querySelector('#lec-term-input').placeholder")
        check('안내 글이 영어', ph.startswith('Text to send') or ('Enter' in ph and not any('가' <= c <= '힣' for c in ph)), ph)
        btn = page.evaluate("() => document.querySelector('#lec-term-compose-btn').title")
        check('머리줄 버튼의 설명도 영어', btn and not any('가' <= c <= '힣' for c in btn), btn)
        expect(page, '도구는 그대로 돌고 있다', lambda: ('READY', '') in ev() and len(asks()) == 3, lambda: len(asks()), ms=15000)
        page.click('#lec-term-input')
        box('@End', ' — in English UI', '@Enter')
        expect(page, '보낸다', lambda: asks()[-1:] == [norm('분석 프로젝트에서 쓰던 글 — in English UI')], lambda: asks()[-1:])
        n = len(asks())   # 다시 불러온 뒤에는 터미널이 다시 붙기 전이라 셀 수 없다 — 여기서 센다

        print('[11. 설정을 자동으로 — 창에서는 입력창이 사라진다]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'ko' }))")
        page.reload()
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.locator('#lec-tablist .lec-tab').filter(has_text='분석').first.click()
        page.evaluate(OPEN, 'docs/분석.md')
        page.wait_for_selector('#lec-view h1')
        page.locator('#lec-view p').first.click()
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        page.click('#lec-settings .set-nav button[data-set="term"]')
        page.locator('#lec-settings input[name="terminal_composer"][value="auto"]').check()
        expect(page, '설정에 자동', lambda: saved('terminal_composer') == 'auto')
        page.keyboard.press('Escape')
        page.locator('#lec-view p', has_text='셋째 문단').click()
        page.keyboard.press('Shift+ArrowRight')
        until(page, lambda: page.evaluate("() => !document.querySelector('#lec-term').hidden") and len(asks()) >= n, ms=15000)
        check('입력창은 없다', not page.evaluate(SHOWN))
        page.wait_for_timeout(800)
        check('Shift+→ 는 도구에 바로 — 보내지는 않는다 (Enter 는 사람이)', len(asks()) == n, asks()[n:])
        page.keyboard.press('Enter')
        expect(page, '터미널에서 Enter — 위치가 요청으로', lambda: len(asks()) == n + 1 and '@docs/분석.md' in asks()[-1], lambda: asks()[n:])
        page.keyboard.type('QUIT')
        page.keyboard.press('Enter')
        expect(page, '도구를 끝낸다', lambda: ('BYE', '') in ev(), lambda: ev()[-2:], ms=8000)
        check('묻는 창은 뜨지 않았다', not dialogs, dialogs)
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
