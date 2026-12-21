"""AI 에게 사용법 묻기 (D241, 2026-12-17 사용자 요청 — '상황에 맞게 사용법을 AI 에게 묻고, 설명서는 그 문서를 새 창에 바로'):
탭 막대 AI 요청 '사용법 묻기' · 명령 찾기 · 사용설명서의 'AI 에게 묻기' · 쪽 끝 '이 쪽을 AI 와 해 보기' 가 지금 상황을 붙인 요청 글을 터미널에.
쪽 번호로 설명서 열기(manual-page — --manual·lectern: 링크가 쓰는 길): 절 앵커·절 이름 글 그대로·틀린 절은 쪽 맨 위.
터미널의 lectern:7.6#절 링크 — 한글이 앞에 있어도 링크 자리가 맞다. 설정: 'Lectern 스킬' 넷(셋만 있으면 맞출 것), '기능 권하기' 끄면 요청 글이 그 줄을 빼게"""
import json
import shutil
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-askai-'))
proj = base / 'proj'
proj.mkdir()
(proj / '보고서.md').write_text('# 보고서\n\n첫 문단.\n\n| 해 | 값 |\n|---|---|\n| 2025 | 10 |\n\n둘째 문단.\n', encoding='utf-8')
(proj / '발표.md').write_text('---\nmarp: true\n---\n\n# 첫 장\n\n- 하나\n\n---\n\n# 둘째 장\n\n- 둘\n', encoding='utf-8')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'work_alerts': False}), encoding='utf-8')
home = base / 'home'
for name in ('pptx-to-lectern', 'lectern-to-pptx', 'lectern-to-docx'):   # 예전 판처럼 셋만 설치 — 길잡이가 없다
    shutil.copytree(ROOT / 'skills' / name, home / '.claude' / 'skills' / name)
server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})

CAPTURE = "() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })"
LAST = "() => (window.__pasted || []).at(-1) || ''"
CUR = "() => document.querySelector('#lec-help-toc li.doc.current a')?.textContent.trim() || ''"
OPEN = "() => !document.querySelector('#lec-help').hidden"
HEAD_TOP = """(name) => { const h = [...document.querySelectorAll('#lec-help-view h2')].find((x) => x.textContent.trim() === name);
  if (!h) return null; return Math.round(h.getBoundingClientRect().top - document.querySelector('#lec-help-scroll').getBoundingClientRect().top); }"""
SCROLL = "() => document.querySelector('#lec-help-scroll').scrollTop"
PAGE = "(at) => import('/static/js/store.js').then((m) => m.emit('manual-page', at))"
VERSION = "() => document.querySelector('meta[name=\"lec-version\"]').content"
SKILLS_DIR = str(ROOT / 'skills')
MANUAL_DIR = str(ROOT / 'web' / 'help' / 'manual')


def saved(key):
    return json.loads((config / 'config.json').read_text(encoding='utf-8')).get(key)


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        page.evaluate(CAPTURE)
        ver = page.evaluate(VERSION)
        menu = page.locator('#lec-menu:not([hidden]) button[data-i]')

        print('[AI 요청 › 사용법 묻기 — md 문서를 읽는 중]')
        page.locator('#lec-tree .row.file', has_text='보고서').first.click()
        page.wait_for_selector('#lec-view table')
        page.locator('#lec-view p').first.click()
        page.click('#lec-btn-ai')
        page.wait_for_selector('#lec-menu:not([hidden])')
        labels = [x.strip() for x in menu.all_inner_texts()]
        check("메뉴 맨 위에 '사용법 묻기'", bool(labels) and labels[0].startswith('사용법 묻기'), labels[:3])
        menu.filter(has_text='사용법 묻기').first.click()
        text = until(page, lambda: page.evaluate(LAST))
        check('요청 글 — 길잡이 스킬, 없으면 스킬 파일의 경로와 설명서 폴더', 'lectern-guide 스킬이 있으면' in text and f'{SKILLS_DIR}\\lectern-guide\\SKILL.md' in text and MANUAL_DIR in text, text[:300])
        check('— 설명서를 읽고 짧게, 맞는 쪽 하나를 띄우라고', '설명서를 읽고 짧게 답한 뒤' in text and 'Lectern 에 띄워 줘' in text, text[:300])
        line = next((x for x in text.splitlines() if x.startswith('지금 상황: ')), '')
        check(f'지금 상황 — 판 {ver} · 창 · 한국어 화면', line.startswith(f'지금 상황: Lectern {ver} · 창 · 한국어 화면'), line)
        check('— 문서와 보기 (Lectern 문서)', '문서: 보고서.md (Lectern 문서)' in line, line)
        check('— 터미널 자리', ' · 터미널: ' in line, line)
        check("끝은 '물음: ' — 사람이 이어 쓴다", text.endswith('\n물음: '), repr(text[-30:]))
        check('Enter 는 넣지 않는다 (요청 글에 줄 끝의 CR 없음)', '\r' not in text)

        print('[슬라이드를 보는 중 — 지금 상황에 보기와 상태줄]')
        page.locator('#lec-tree .row.file', has_text='발표').first.click()
        page.wait_for_selector('#lec-view .lec-slide', timeout=15000)
        page.wait_for_timeout(400)
        page.click('#lec-btn-ai')
        page.wait_for_selector('#lec-menu:not([hidden])')
        menu.filter(has_text='사용법 묻기').first.click()
        page.wait_for_function("() => (window.__pasted || []).length >= 2")
        line = next((x for x in page.evaluate(LAST).splitlines() if x.startswith('지금 상황: ')), '')
        check('— Lectern 슬라이드 — 슬라이드로 보기', '발표.md (Lectern 슬라이드 — 슬라이드로 보기)' in line, line)
        zoom = page.evaluate("() => { const b = document.querySelector('#lec-st-zoom'); return b && !b.hidden && b.offsetParent ? b.textContent.trim() : ''; }")
        check('— 상태줄에 보이는 화면 N% 가 붙는다', not zoom or f'상태줄: ' in line and zoom in line, (zoom, line))

        print('[명령 찾기]')
        n0 = page.evaluate("() => window.__pasted.length")
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+Shift+P')
        page.keyboard.type('사용법 묻기')
        page.wait_for_timeout(200)
        page.keyboard.press('Enter')
        page.wait_for_function(f"() => window.__pasted.length > {n0}")
        check("명령 찾기 'AI 에게 사용법 묻기' — 같은 요청 글", page.evaluate(LAST).startswith('Lectern 사용법을 물을게.'), page.evaluate(LAST)[:80])

        print('[쪽 번호로 설명서 열기 — --manual · lectern: 링크의 길]')
        page.evaluate(PAGE, '7.6#세-갈래')
        expect(page, "7.6#세-갈래 — 설명서가 7.6 쪽에서 열린다", lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('7.6'), lambda: page.evaluate(CUR))
        expect(page, "— '세 갈래' 절이 맨 위 가까이", lambda: (page.evaluate(HEAD_TOP, '세 갈래') or 999) < 60, lambda: page.evaluate(HEAD_TOP, '세 갈래'))
        page.evaluate(PAGE, '4.9#숫자 대조')
        expect(page, "4.9#숫자 대조 (절 이름 글 그대로) — 그 절로", lambda: page.evaluate(CUR).startswith('4.9') and (page.evaluate(HEAD_TOP, '숫자 대조') or 999) < 60,
               lambda: (page.evaluate(CUR), page.evaluate(HEAD_TOP, '숫자 대조')))
        page.evaluate(PAGE, '4.9#없는-절')
        expect(page, '틀린 절 — 그 쪽의 맨 위', lambda: page.evaluate(CUR).startswith('4.9') and page.evaluate(SCROLL) < 5, lambda: page.evaluate(SCROLL))
        page.evaluate(PAGE, '7.8')
        expect(page, '7.8 — 새 쪽 AI 에게 사용법 묻기', lambda: page.evaluate(CUR).startswith('7.8 AI 에게 사용법 묻기'), lambda: page.evaluate(CUR))
        page.evaluate(PAGE, '99.9')
        page.wait_for_timeout(300)
        check('없는 쪽 — 읽던 쪽 그대로', page.evaluate(CUR).startswith('7.8'), page.evaluate(CUR))
        page.evaluate(PAGE, '../7.6')
        page.wait_for_timeout(200)
        check('쪽 번호가 아니면 받지 않는다', page.evaluate(CUR).startswith('7.8'), page.evaluate(CUR))

        print('[설명서의 AI 에게 묻기 · 이 쪽을 AI 와 해 보기]')
        check("차례 아래 'AI 에게 묻기' 가 보인다", page.is_visible('#lec-help-ask'))
        n0 = page.evaluate("() => window.__pasted.length")
        page.click('#lec-help-ask')
        page.wait_for_function(f"() => window.__pasted.length > {n0}")
        line = next((x for x in page.evaluate(LAST).splitlines() if x.startswith('지금 상황: ')), '')
        check('— 지금 상황은 읽는 쪽 (문서 · 상태줄은 붙지 않는다)', '사용설명서의 7.8 쪽을 읽는 중' in line and '문서:' not in line, line)
        check('— 덮어 보는 설명서는 닫힌다 (터미널까지 가리니)', not page.evaluate(OPEN))
        page.evaluate(PAGE, '7.8')
        expect(page, '— 다시 7.8', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('7.8'))
        page.locator('#lec-help-view button[data-try]').scroll_into_view_if_needed()
        check("쪽 끝 '이 쪽을 AI 와 해 보기'", page.is_visible('#lec-help-view button[data-try]'))
        n0 = page.evaluate("() => window.__pasted.length")
        page.click('#lec-help-view button[data-try]')
        page.wait_for_function(f"() => window.__pasted.length > {n0}")
        text = page.evaluate(LAST)
        check("— 그 쪽의 파일을 읽고 사례로", "Lectern 설명서의 '7.8 AI 에게 사용법 묻기' 쪽(" in text and f'{MANUAL_DIR}\\7.8-AI-에게-사용법-묻기.md' in text, text[:200])
        check('— 연습 폴더인지 내 프로젝트인지 먼저 묻게', '연습 폴더' in text and '먼저 물어봐' in text and text.endswith('더 할 말: '), text[-120:])
        check('— 설명서가 닫히고 요청 글이 든 터미널이 보인다', not page.evaluate(OPEN) and page.is_visible('#lec-term .term-box:not([hidden])'))
        page.evaluate(PAGE, '1')
        expect(page, "장 머리 쪽(1)에도 '해 보기' — 하위 문서 표와 함께", lambda: page.evaluate(CUR).startswith('1 ') and page.locator('#lec-help-view button[data-try]').count() == 1, lambda: page.evaluate(CUR))
        page.keyboard.press('Escape')

        print('[터미널의 lectern: 링크 — 한글 뒤에 있어도 그 자리]')
        if not page.is_visible('#lec-term .term-box:not([hidden])'):   # 앞의 요청 글이 터미널을 열고 셸을 띄웠다 — 닫혀 있으면 연다
            page.keyboard.press('Control+`')
        TERM = "() => import('/static/js/store.js').then((m) => !!m.S.tab?.term?.alive)"
        until(page, lambda: page.evaluate(TERM), ms=20000)
        PANE = """() => import('/static/js/store.js').then((m) => { const x = m.S.tab.term.xterm; const b = x.buffer.active; let out = '';
          for (let i = 0; i < b.length; i++) out += b.getLine(i).translateToString(true) + '\\n'; return out; })"""
        until(page, lambda: 'PS' in page.evaluate(PANE), ms=20000)
        page.locator('#lec-term .term-box:not([hidden])').first.click()
        page.keyboard.press('Escape')   # 앞의 요청 글이 프롬프트에 남긴 것을 지운다 (PSReadLine)
        page.keyboard.type("Write-Output ('한글 앞 lect' + 'ern:7.6#세-갈래 뒤')")
        page.keyboard.press('Enter')
        until(page, lambda: '\n한글 앞 lectern:7.6#세-갈래 뒤' in page.evaluate(PANE), ms=15000)
        CELL = """(col) => import('/static/js/store.js').then((m) => { const x = m.S.tab.term.xterm; const b = x.buffer.active;
          let row = -1; for (let i = b.length - 1; i >= 0; i--) if (b.getLine(i).translateToString(true).startsWith('한글 앞 lectern')) { row = i; break; }
          const s = x.element.querySelector('.xterm-screen').getBoundingClientRect();
          const cw = s.width / x.cols, ch = s.height / x.rows;
          return { x: s.left + (col + 0.5) * cw, y: s.top + (row - b.viewportY + 0.5) * ch, row }; })"""

        def click_cell(col):
            at = page.evaluate(CELL, col)
            page.mouse.move(at['x'] - 30, at['y'])
            page.mouse.move(at['x'], at['y'], steps=4)
            page.wait_for_timeout(350)
            page.mouse.click(at['x'], at['y'])
            return at

        at = click_cell(2)   # '글' — 링크가 아니다
        page.wait_for_timeout(500)
        check('한글 위를 누르면 아무것도 열지 않는다', not page.evaluate(OPEN), at)
        click_cell(10)   # 'lectern' 의 c — 한글 셋(6칸)과 빈칸 둘 뒤의 8번째 칸부터 링크
        expect(page, '링크를 누르면 설명서가 7.6 쪽 세 갈래에서', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('7.6') and (page.evaluate(HEAD_TOP, '세 갈래') or 999) < 60,
               lambda: (page.evaluate(OPEN), page.evaluate(CUR)))
        page.keyboard.press('Escape')
        expect(page, '— Esc 로 닫힌다', lambda: not page.evaluate(OPEN))
        click_cell(25)   # 링크의 끝 글자 '래' (두 칸 글자의 오른쪽 칸)
        expect(page, '링크 끝의 두 칸 글자를 눌러도 열린다', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('7.6'))
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        click_cell(28)   # '뒤' — 링크 밖
        page.wait_for_timeout(500)
        check("링크 뒤의 '뒤' 는 링크가 아니다", not page.evaluate(OPEN))

        print('[화면 폭에 접힌 링크 — 두 줄에 걸쳐도]')
        cols = page.evaluate("() => import('/static/js/store.js').then((m) => m.S.tab.term.xterm.cols)")
        page.locator('#lec-term .term-box:not([hidden])').first.click()
        page.keyboard.type(f"Write-Output (('x' * {cols - 15}) + ' lect' + 'ern:7.6#세-갈래')")
        page.keyboard.press('Enter')
        WRAP = """() => import('/static/js/store.js').then((m) => { const x = m.S.tab.term.xterm; const b = x.buffer.active;
          for (let i = b.length - 1; i > 0; i--) { const l = b.getLine(i); if (l.isWrapped && l.translateToString(true).startsWith('-갈래')) {
            const s = x.element.querySelector('.xterm-screen').getBoundingClientRect(); const cw = s.width / x.cols, ch = s.height / x.rows;
            return { x2: s.left + 1.5 * cw, y2: s.top + (i - b.viewportY + 0.5) * ch, x1: s.left + (x.cols - 10 + 0.5) * cw, y1: s.top + (i - 1 - b.viewportY + 0.5) * ch }; } } return null; })"""
        at = until(page, lambda: page.evaluate(WRAP), ms=15000)
        check('셸이 접은 줄 (isWrapped) — 링크가 두 줄에', bool(at))

        def click_at(x, y):
            page.mouse.move(x - 30, y)
            page.mouse.move(x, y, steps=4)
            page.wait_for_timeout(350)
            page.mouse.click(x, y)

        if at:
            click_at(at['x2'], at['y2'])   # 둘째 줄의 '갈'
            expect(page, '— 둘째 줄을 눌러도 7.6 세 갈래', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('7.6') and (page.evaluate(HEAD_TOP, '세 갈래') or 999) < 60)
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)
            click_at(at['x1'], at['y1'])   # 첫 줄의 'lectern'
            expect(page, '— 첫 줄을 눌러도', lambda: page.evaluate(OPEN) and page.evaluate(CUR).startswith('7.6'))
            page.keyboard.press('Escape')

        print("[설정 — 'Lectern 스킬' 넷, 기능 권하기]")

        def ai_settings():   # 터미널 버튼이 초점을 터미널로 옮긴다 — 문서 화면에서 연다
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+,')
            page.wait_for_selector('#lec-settings:not([hidden])')
            page.click('#lec-settings .set-nav button[data-set="ai"]')

        ai_settings()
        check("칸 이름 'Lectern 스킬'", page.inner_text('#lec-skills-title').strip() == 'Lectern 스킬', page.inner_text('#lec-skills-title'))
        expect(page, '바뀌는 파일 — 스킬 다섯 (길잡이 lectern-guide 포함)', lambda: page.locator('#lec-skills-files li').count() >= 5 and 'lectern-guide' in page.inner_text('#lec-skills-files'),
               lambda: page.inner_text('#lec-skills-files'))
        row = page.locator('#lec-aiov tr', has_text='Lectern 스킬')
        expect(page, '셋만 설치돼 있으면 한눈에 — 맞출 것 (같음 3 · 없음 2 — 길잡이·보고서 쓰기)', lambda: 'ai-ov-old' in (row.get_attribute('class') or '') and '같음 3' in row.inner_text() and '없음 2' in row.inner_text(),
               lambda: (row.get_attribute('class'), row.inner_text()))
        box = page.locator('#lec-settings input[data-key="ai_suggest"]')
        check('기능 권하기 — 기본 켬', box.is_checked())
        page.click('#lec-skills-term')
        page.wait_for_function("() => (window.__pasted || []).at(-1)?.includes('lectern-guide(Lectern 사용법 길잡이)')")
        check('스킬 요청 글 — 다섯 개, 길잡이·보고서 쓰기 포함', '스킬 다섯 개' in page.evaluate(LAST), page.evaluate(LAST)[:120])
        ai_settings()
        page.click('#lec-aiguide-term')
        page.wait_for_function("() => (window.__pasted || []).at(-1)?.includes('작성 안내')")
        check('켜 두면 문서 규칙 요청 글에 빼라는 말이 없다', "'기능 권하기' 줄은 빼고" not in page.evaluate(LAST))
        ai_settings()
        box.uncheck()
        expect(page, '끄면 설정 파일에 ai_suggest: false', lambda: saved('ai_suggest') is False)
        page.click('#lec-aiguide-term')
        page.wait_for_function("() => (window.__pasted || []).at(-1)?.includes(\"'기능 권하기' 줄은 빼고\")")
        check('— 문서 규칙 요청 글이 그 줄을 빼고, 이미 있으면 지울지 묻게', '지워도 되는지 물어봐' in page.evaluate(LAST))
        ai_settings()
        box.check()
        expect(page, '다시 켜면 true', lambda: saved('ai_suggest') is True)
        page.keyboard.press('Escape')

        print('[보기만 하는 프로젝트(예제) — 입구가 없다]')
        page.evaluate("() => import('/static/js/store.js').then((m) => { m.S.tab.readonly = true; m.S.tab.viewOnly = true; })")
        page.click('#lec-btn-ai')
        page.wait_for_selector('#lec-menu:not([hidden])')
        labels = [x.strip() for x in menu.all_inner_texts()]
        check("'사용법 묻기' 가 없다", not any(x.startswith('사용법 묻기') for x in labels), labels[:3])
        page.keyboard.press('Escape')
        page.keyboard.press('F1')
        page.wait_for_selector('#lec-help-toc a')
        page.evaluate(PAGE, '7.8')
        expect(page, "설명서의 'AI 에게 묻기' · '해 보기' 도 없다", lambda: not page.is_visible('#lec-help-ask') and page.locator('#lec-help-view button[data-try]').count() == 0)
        page.evaluate("() => import('/static/js/store.js').then((m) => { m.S.tab.readonly = false; m.S.tab.viewOnly = false; })")

        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
