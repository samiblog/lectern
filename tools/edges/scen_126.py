"""0.126.0 사람 시나리오 — AI 에게 Lectern 사용법을 묻고, 답과 함께 설명서의 그 쪽을 본다 (D241). AI 도구는 길잡이 흉내(GUIDE_AI).

1. 보고서를 쓰던 사람이 터미널에 AI 도구를 띄워 둔다 (Lectern 의 터미널 — 셸에 LECTERN_DIR · LECTERN_MODE 가 있다).
2. 표의 숫자가 자료와 맞는지 보는 법이 궁금하다 — 탭 막대 AI 요청 › 사용법 묻기. 요청 글이 들어가고(Enter 없음) 물음을 이어 써서 보낸다.
3. AI 가 짧게 답하고 링크 lectern:4.9#숫자-대조 를 단다 — 누르면 설명서가 그 쪽의 그 절에서 열린다.
4. 설명서를 읽다가 '이 쪽을 AI 와 해 보기' — 내 보고서로 해 달라고 덧붙여 보낸다.
5. AI 가 일을 마친 뒤 기능을 권하는 게 번거롭다 — 설정에서 '기능 권하기' 를 끄고 문서 규칙 요청 글을 다시 보낸다 (그 줄을 빼라는 말이 간다).
6. 영어 화면의 동료 — 같은 흐름이 영어로. 영어 절 링크는 그 절로, 한글 절 링크는 그 쪽 맨 위로.
7. 밖에서 원격으로 — 셸의 LECTERN_MODE 는 remote, 링크를 누르면 브라우저 화면에 설명서가 덮인다."""
import json
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, access_jwt, ai_events, check, expect, fails, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen126-'))
GUIDE_AI = base / 'guide_ai.py'
GUIDE_AI.write_text(r'''
import ctypes, os, sys
k = ctypes.windll.kernel32
h = k.GetStdHandle(-10)
k.SetConsoleMode(h, 0x0200)   # ENABLE_VIRTUAL_TERMINAL_INPUT 만 — 받은 그대로
k.SetConsoleCP(65001)
sys.stdout.reconfigure(encoding='utf-8')


def say(tag, value=''):
    sys.stdout.write(f'<<{tag}|{value}>>\r\n')
    sys.stdout.flush()


sys.stdout.write('\x1b[?2004h')   # 붙여넣기 모드 — Lectern 이 요청 글을 한 덩이로 (D138)
say('READY')
buf, pasting = '', False
while True:
    b = os.read(0, 65536)
    if not b:
        break
    s = b.decode('utf-8', 'replace')
    while s:
        if s.startswith('\x1b[200~'):
            pasting, s = True, s[6:]
            continue
        if s.startswith('\x1b[201~'):
            pasting, s = False, s[6:]
            continue
        ch, s = s[0], s[1:]
        if ch == '\r' and not pasting:
            text, buf = buf, ''
            say('DIR', os.environ.get('LECTERN_DIR', '-'))
            say('MODE', os.environ.get('LECTERN_MODE', '-'))
            say('EXE', os.environ.get('LECTERN_EXE', '-'))
            say('HEAD', ' '.join(text.split())[:160])
            say('GOT', ' '.join(text.split())[-200:])
            if 'question about using Lectern' in text:
                sys.stdout.write('Answer: the status bar Check compares numbers. lectern:4.9#number-check also lectern:7.6#세-갈래\r\n')
            elif 'Lectern 사용법을 물을게' in text:
                sys.stdout.write('답: 상태줄 점검의 숫자 대조를 쓰세요 → lectern:4.9#숫자-대조\r\n')
            elif '사례로 보여 줘' in text:
                say('TRY', '연습폴더' if '연습 폴더' in text else '-')
            elif '작성 안내' in text:
                say('RULES', '뺌' if "'기능 권하기' 줄은 빼고" in text else '넣음')
            sys.stdout.flush()
        elif ch == '\x7f':
            buf = buf[:-1]
        else:
            buf += ch
''', encoding='utf-8')

CUR = "() => document.querySelector('#lec-help-toc li.doc.current a')?.textContent.trim() || ''"
OPEN = "() => !document.querySelector('#lec-help').hidden"
HEAD_TOP = """(name) => { const h = [...document.querySelectorAll('#lec-help-view h2')].find((x) => x.textContent.trim() === name);
  if (!h) return null; return Math.round(h.getBoundingClientRect().top - document.querySelector('#lec-help-scroll').getBoundingClientRect().top); }"""
SCROLL = "() => document.querySelector('#lec-help-scroll').scrollTop"
LINK_AT = """(word) => import('/static/js/store.js').then((m) => { const x = m.S.tab.term.xterm; const b = x.buffer.active;
  for (let top = b.length - 1; top >= 0; top--) { if (b.getLine(top).isWrapped) continue; let text = ''; const at = [];
    for (let r = top; r === top || b.getLine(r)?.isWrapped; r++) { const line = b.getLine(r); if (!line) break;
      for (let c = 0; c < line.length; c++) { const cell = line.getCell(c); if (!cell || cell.getWidth() === 0) continue;
        for (const ch of (cell.getChars() || ' ')) { at.push([c, r]); text += ch; } } }
    const k = text.indexOf(word); if (k < 0 || text.includes('<<')) continue;
    const s = x.element.querySelector('.xterm-screen').getBoundingClientRect(); const cw = s.width / x.cols, ch = s.height / x.rows;
    const [c, r] = at[k + 3]; return { x: s.left + (c + 0.5) * cw, y: s.top + (r - b.viewportY + 0.5) * ch }; } return null; })"""


def project(name):
    proj = base / name
    (proj / 'data').mkdir(parents=True)
    (proj / '보고서.md').write_text('# 구리 보고서\n\n구리 값이 올랐다.\n\n표 1. 연도별 값\n\n| 해 | 값 |\n|---|---|\n| 2025 | 10 |\n\n자료: [값](data/값.csv)\n', encoding='utf-8')
    (proj / 'data' / '값.csv').write_text('해,값\n2025,10\n', encoding='utf-8')
    return proj


def run_guide(page):
    """터미널을 열고 길잡이 흉내를 띄운다"""
    if not page.is_visible('#lec-term .term-box:not([hidden])'):
        page.keyboard.press('Control+`')
    until(page, lambda: 'PS' in page.evaluate("() => import('/static/js/store.js').then((m) => m.S.tab?.term?.xterm?.buffer.active.getLine(0)?.translateToString(true) || '')")
          or any(t == 'READY' for t, _ in ai_events(page)), ms=20000)
    page.locator('#lec-term .term-box:not([hidden])').first.click()
    page.wait_for_timeout(1500)
    page.keyboard.type(f'& "{sys.executable}" "{GUIDE_AI}"')
    page.keyboard.press('Enter')
    until(page, lambda: any(t == 'READY' for t, _ in ai_events(page)), ms=20000)


def last(page, tag):
    vals = [v for t, v in ai_events(page) if t == tag]
    return vals[-1] if vals else None


def count(page, tag):
    return sum(1 for t, _ in ai_events(page) if t == tag)


def click_link(page, word):
    at = until(page, lambda: page.evaluate(LINK_AT, word), ms=10000)
    page.mouse.move(at['x'] - 40, at['y'])
    page.mouse.move(at['x'], at['y'], steps=4)
    page.wait_for_timeout(350)
    page.mouse.click(at['x'], at['y'])


def type_in_terminal(page, text):
    page.locator('#lec-term .term-box:not([hidden])').first.click()
    page.keyboard.type(text)
    page.keyboard.press('Enter')


def ask_menu(page, label):
    page.locator('#lec-content').focus()
    page.click('#lec-btn-ai')
    page.wait_for_selector('#lec-menu:not([hidden])')
    page.locator('#lec-menu:not([hidden]) button[data-i]').filter(has_text=label).first.click()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []

        # ---- 1~5. 한국어 화면 ----
        proj = project('구리 과제')
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False}), encoding='utf-8')
        server, url, port = serve(proj, config)
        try:
            ctx = b.new_context(viewport={'width': 1400, 'height': 900})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            page.locator('#lec-tree .row.file', has_text='보고서').first.click()
            page.wait_for_selector('#lec-view table')

            print('[1. 터미널에 AI 도구를 띄운다]')
            run_guide(page)
            check('흉내가 떴다', count(page, 'READY') == 1)

            print('[2. AI 요청 › 사용법 묻기 — 요청 글 뒤에 물음을 이어 쓴다]')
            ask_menu(page, '사용법 묻기')
            page.wait_for_timeout(800)
            check('요청 글만으로는 보내지지 않는다 (Enter 는 사람이)', count(page, 'GOT') == 0, ai_events(page)[-3:])
            type_in_terminal(page, '표의 숫자가 자료와 맞는지 보려면?')
            until(page, lambda: count(page, 'GOT') == 1, ms=10000)
            got = last(page, 'GOT') or ''
            check('AI 가 받은 글 — 지금 상황 뒤에 물음', '물음:표의숫자가자료와맞는지보려면?' in got and '문서:보고서.md(Lectern문서)' in got, got)
            check('— 터미널은 열려 있다고 (오른쪽)', '터미널:오른쪽' in got, got)
            check('— 앞머리는 길잡이 스킬', 'lectern-guide스킬이있으면' in (last(page, 'HEAD') or ''), last(page, 'HEAD'))
            check('셸의 LECTERN_DIR — 설명서 · 예제 · 스킬이 있는 Lectern 폴더', last(page, 'DIR') == ''.join(str(ROOT).split()), last(page, 'DIR'))
            check('셸의 LECTERN_MODE — browser (개발용 실행)', last(page, 'MODE') == 'browser', last(page, 'MODE'))
            check('LECTERN_EXE 는 빌드본에만', last(page, 'EXE') == '-', last(page, 'EXE'))

            print('[3. 답의 링크를 누른다]')
            click_link(page, 'lectern:4.9#숫자-대조')
            expect(page, '설명서가 4.9 문서 점검에서', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('4.9'), lambda: page.evaluate(CUR))
            expect(page, "— '숫자 대조' 절이 맨 위", lambda: (page.evaluate(HEAD_TOP, '숫자 대조') or 999) < 60, lambda: page.evaluate(HEAD_TOP, '숫자 대조'))
            page.screenshot(path=str(ROOT / 'ui-shots' / 'scen126-manual.png'))

            print("[4. '이 쪽을 AI 와 해 보기' — 내 보고서로]")
            page.locator('#lec-help-view button[data-try]').scroll_into_view_if_needed()
            page.click('#lec-help-view button[data-try]')
            page.wait_for_timeout(600)
            check('— 들어가기만 했다', count(page, 'GOT') == 1)
            check('— 덮어 본 설명서는 닫히고 터미널이 보인다', not page.evaluate(OPEN) and page.is_visible('#lec-term .term-box:not([hidden])'))
            type_in_terminal(page, '내 보고서로 해 줘')
            until(page, lambda: count(page, 'TRY') == 1, ms=10000)
            got = last(page, 'GOT') or ''
            check('AI 가 받은 글 — 이 쪽(4.9)과 덧붙인 말', "'4.9문서점검'쪽(" in (last(page, 'HEAD') or '') and '더할말:내보고서로해줘' in got, (last(page, 'HEAD'), got))
            check('— 연습 폴더인지 먼저 묻게 되어 있다', last(page, 'TRY') == '연습폴더')

            print("[5. 기능 권하기를 끄고 문서 규칙을 다시]")
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+,')
            page.wait_for_selector('#lec-settings:not([hidden])')
            page.click('#lec-settings .set-nav button[data-set="ai"]')
            page.locator('#lec-settings input[data-key="ai_suggest"]').uncheck()
            expect(page, '설정 파일에 ai_suggest: false', lambda: json.loads((config / 'config.json').read_text(encoding='utf-8')).get('ai_suggest') is False)
            page.click('#lec-aiguide-term')
            page.wait_for_timeout(600)
            type_in_terminal(page, '')
            until(page, lambda: count(page, 'RULES') == 1, ms=10000)
            check("AI 가 받은 문서 규칙 요청 — 기능 권하기 줄을 빼라고", last(page, 'RULES') == '뺌')
            check('화면 스크립트 오류 없음 (한국어)', not errors, errors[:3])
            ctx.close()
        finally:
            stop(server, base / 'unused')

        # ---- 6. 영어 화면 ----
        print('[6. 영어 화면]')
        proj2 = project('copper')
        config2 = base / 'config-en'
        config2.mkdir()
        (config2 / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'en'}), encoding='utf-8')
        server, url, port = serve(proj2, config2)
        try:
            ctx = b.new_context(viewport={'width': 1400, 'height': 900})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            page.locator('#lec-tree .row.file').first.click()
            page.wait_for_selector('#lec-view table')
            run_guide(page)
            ask_menu(page, 'Ask how to use Lectern')
            page.wait_for_timeout(800)
            type_in_terminal(page, 'How do I check numbers?')
            until(page, lambda: count(page, 'GOT') == 1, ms=10000)
            got = last(page, 'GOT') or ''
            check('영어 요청 — 상황에 English, 물음', 'English' in got and 'Question:HowdoIchecknumbers?' in got, got)
            click_link(page, 'lectern:4.9#number-check')
            expect(page, '영어 절 링크 — 4.9 Document check 의 Number check', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('4.9') and (page.evaluate(HEAD_TOP, 'Number check') or 999) < 60,
                   lambda: (page.evaluate(CUR), page.evaluate(HEAD_TOP, 'Number check')))
            page.keyboard.press('Escape')
            click_link(page, 'lectern:7.6#세-갈래')
            expect(page, '한글 절 링크 — 영어 7.6 쪽의 맨 위', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('7.6') and page.evaluate(SCROLL) < 5,
                   lambda: (page.evaluate(CUR), page.evaluate(SCROLL)))
            check('화면 스크립트 오류 없음 (영어)', not errors, errors[:3])
            ctx.close()
        finally:
            stop(server, base / 'unused')

        # ---- 7. 원격 ----
        print('[7. 원격 — 링크는 이 화면에]')
        proj3 = project('원격 과제')
        config3 = base / 'config-remote'
        USER = 'me@example.com'
        server, url, port = serve_remote(proj3, config3, {'remote_users': [USER], 'remote_roots': [str(base)], 'remote_terminal': True, 'restore_last': False})
        try:
            ctx = b.new_context(viewport={'width': 1400, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            page.locator('#lec-tree .row.file', has_text='보고서').first.click()
            page.wait_for_selector('#lec-view table')
            page.keyboard.press('Control+`')
            until(page, lambda: page.is_visible('#lec-term-input'), ms=20000)
            page.click('#lec-term-input')
            page.wait_for_timeout(1500)
            page.keyboard.type(f'& "{sys.executable}" "{GUIDE_AI}"')
            page.keyboard.press('Enter')
            until(page, lambda: any(t == 'READY' for t, _ in ai_events(page)), ms=20000)
            ask_menu(page, '사용법 묻기')
            expect(page, '원격 — 요청 글이 입력창에 들어간다', lambda: 'Lectern 사용법을 물을게' in page.evaluate("() => document.querySelector('#lec-term-input').value"))
            page.click('#lec-term-input')
            page.keyboard.press('End')
            page.keyboard.type('원격에서 숫자를 보려면?')
            page.keyboard.press('Enter')
            until(page, lambda: count(page, 'GOT') == 1, ms=15000)
            check('원격 — 상황에 원격 (브라우저)', '원격(브라우저)' in (last(page, 'GOT') or ''), last(page, 'GOT'))
            check('셸의 LECTERN_MODE — remote (길잡이는 띄우지 않고 링크만)', last(page, 'MODE') == 'remote', last(page, 'MODE'))
            click_link(page, 'lectern:4.9#숫자-대조')
            expect(page, '링크 — 원격 화면에 설명서가 덮인다 (4.9 숫자 대조)', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('4.9') and (page.evaluate(HEAD_TOP, '숫자 대조') or 999) < 60,
                   lambda: (page.evaluate(OPEN), page.evaluate(CUR)))
            check('화면 스크립트 오류 없음 (원격)', not errors, errors[:3])
            ctx.close()
        finally:
            stop(server, base)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
