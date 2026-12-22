"""0.138.0 사람 시나리오 — 보고서와 분석을 반씩 하는 연구원의 하루 (D256): 보고서 공간에서 글을 쓰고, 분석 공간에서 추정하고, 나란히 놓고 옮긴다.

1. 아침 — 보고서 초안을 읽다가 소비 절이 비어 있는 것을 본다. F9 로 분석 공간에 가서, 어제 Claude 가 만들어 둔 작업 파일을 연다.
2. 할 일 메뉴의 폼으로 소비함수를 추정하고, 명령 줄로 진단한다. 모형을 만들어 시나리오를 푼다. 한 일은 아래에 한 줄씩 쌓인다.
3. 나란히 놓고 보고서를 편집하며, 추정 결과를 커서 자리로 보낸다. 저장은 직접.
4. 터미널의 Claude 가 자료를 고친다 — 식에 '낡음', 기록에 Claude 의 줄. 다시 추정하면 사라진다. 보고서는 그대로다.
5. 다음 분기 — '명령 모두 복사' 로 같은 일을 새 작업 파일에 차례로 친다. 같은 식이 생긴다.
6. 점심 뒤 다른 프로젝트의 문서를 읽는다 — 거기는 보고서 공간. 돌아오면 분석 공간과 치던 글 그대로.
7. 껐다 켠다 — 분석 공간, 열어 둔 창, 접어 둔 것까지 그대로.

실제 equion(0.12 이상)을 띄운다 — 없으면 건너뛴다. Claude 는 equion 명령으로 흉내 낸다 (EQUION_WHO=claude)."""
import traceback

from kit import (ACTIVE, FILES, INPUT, LINE, LOG, NOTICE, OUT, ROWS, SPACE, TABS, WHO, WIN, claude, example, load, make, open_file, open_obj, ready, row, submit, typed, verb)
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, report, serve, stop, until

base, proj, config = make('lec-scen138-', '소비 전망')
REPORT = proj / '소비 전망 보고서.md'
REPORT.write_text('# 소비 전망 보고서\n\n소비는 소득을 따라 움직인다.\n\n## 추정 결과\n\n여기에 표를 넣는다.\n\n## 전망\n\n아직 쓰지 않았다.\n', encoding='utf-8')
other = base / '물가 분석'
other.mkdir()
(other / '물가.md').write_text('# 물가 메모\n\n글\n', encoding='utf-8')
A, NEXT = '거시모형.equion', '거시모형-3분기.equion'
claude(proj, 'new', A, '--example', 'macro_q', '--title', '가상 나라 거시 모형')
VIEW = '.st-win:not([hidden])'
errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1600, 'height': 950})
        page = load(ctx, url, errors, analysis=False)

        print('[1. 아침 — 보고서를 읽다가 분석으로]')
        page.locator('#lec-tree .row.file', has_text='소비 전망 보고서').click()
        until(page, "() => window.__S.pane.view.innerText.includes('여기에 표를 넣는다')", 15000)
        page.keyboard.press('F9')
        check('F9 — 분석 공간, 어제 만든 작업 파일이 보인다', until(page, lambda: page.evaluate(SPACE) == [True, False] and page.locator(FILES).count() == 1, 30000))
        check('두 번 누르면 열리고, 어제 Claude 가 한 일이 기록에', open_file(page, A) and until(page, lambda: any('Claude' in w and c.startswith('new') for w, c in page.evaluate(WHO)), 10000), page.evaluate(WHO))

        print('[2. 추정 · 진단 · 시나리오]')
        page.click('.eq-group[data-group="추정"]')
        menu_click(page, '식 추정')
        until(page, f"() => !!{WIN}?.querySelector('.eq-form [name=\"a:spec\"]')", 20000)
        page.fill(f'{VIEW} [name="a:name"]', 'cons')
        page.fill(f'{VIEW} [name="a:spec"]', 'dlog(CP) c dlog(Y) dlog(CP(-1))')
        submit(page)
        check('폼으로 추정 — 식의 창에 계수 표', until(page, lambda: page.evaluate(ACTIVE) == 'cons' and 'dlog(Y)' in page.evaluate(OUT), 60000), page.evaluate(NOTICE))
        ready(page, 'cons')
        typed(page, 'an diag cons')
        page.keyboard.press('Enter')
        check('명령 줄로 진단 — 결과 창에', until(page, lambda: page.evaluate(ACTIVE) == '결과' and '진단' in page.evaluate(OUT), 30000), [page.evaluate(ACTIVE), page.evaluate(OUT)[:80]])
        typed(page, "model nara --add cons --identity 'Y = CP + I + G + X - M + SD'")
        page.keyboard.press('Enter')
        check('모형을 만들면 그 모형의 창', until(page, lambda: page.evaluate(ACTIVE) == 'nara', 30000) and ready(page), [page.evaluate(TABS), page.evaluate('() => document.querySelector(".st-dock .eq-pre").innerText')])
        page.click('.eq-group[data-group="모형"]')
        menu_click(page, '시나리오')
        until(page, f"() => !!{WIN}?.querySelector('.eq-form [name=\"a:name\"]')", 20000)
        check('— 폼의 모형 칸은 보던 모형으로', page.locator(f'{VIEW} [name="a:model"]').input_value() == 'nara')
        page.fill(f'{VIEW} [name="a:name"]', 'gup')
        page.fill(f'{VIEW} [name="o:shock"]', 'G=+5%@2025Q1:2026Q4')
        submit(page)
        check('시나리오 — 결과에 정부지출을 늘린 시나리오', until(page, lambda: 'gup' in page.evaluate(OUT), 60000), page.evaluate(NOTICE))
        cmds = page.evaluate(LOG)
        check('한 일이 차례대로 한 줄씩', [any(k in c for c in cmds) for k in ('est cons', 'an diag cons', 'model nara', 'scenario')] == [True] * 4, cmds)

        print('[3. 나란히 — 결과를 보고서로]')
        page.locator('.st-tab', has_text='cons').click()
        ready(page, 'cons')
        page.keyboard.press('Shift+F9')
        check('왼쪽 보고서, 오른쪽 분석', until(page, lambda: page.evaluate(SPACE) == [False, True], 3000) and '여기에 표를 넣는다' in page.evaluate("() => window.__S.pane.view.innerText"))
        page.keyboard.press('F9')
        page.keyboard.press('Control+e')
        until(page, "() => !!document.querySelector('.CodeMirror')", 10000)
        page.evaluate("() => { const cm = document.querySelector('.CodeMirror').CodeMirror; const n = cm.getValue().split('\\n').findIndex((l) => l.includes('여기에 표를')); cm.setCursor(n + 1, 0); }")
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        menu_click(page, '편집 중인 문서의 커서 자리로')
        check('편집 중인 보고서의 커서 자리에 결과가', until(page, "() => document.querySelector('.CodeMirror').CodeMirror.getValue().includes('dlog(Y)')", 10000) and page.evaluate(SPACE) == [False, True])
        body = page.evaluate("() => document.querySelector('.CodeMirror').CodeMirror.getValue()")
        check('— 앞뒤 절은 그대로, 결과의 제목은 그 절 아래 단계로', body.index('## 추정 결과') < body.index('dlog(Y)') < body.index('## 전망') and '\n# ' not in body[body.index('## 추정 결과'):], body[:600])
        check('— 저장하기 전에는 파일이 그대로', 'dlog(Y)' not in REPORT.read_text(encoding='utf-8'))
        page.locator('.CodeMirror textarea').focus()
        page.keyboard.press('Control+s')
        check('Ctrl+S 로 저장', until(page, lambda: 'dlog(Y)' in REPORT.read_text(encoding='utf-8'), 10000))
        page.keyboard.press('Control+e')

        print('[4. 터미널의 Claude 가 자료를 고친다]')
        saved = REPORT.read_bytes()
        claude(proj, A, 'genr', 'CP = CP * 1.002')
        check("보던 식에 '낡음' — 결과를 몰래 다시 계산하지 않는다", until(page, lambda: page.locator(f'{VIEW} .st-win-head .eq-stale').is_visible(), 20000))
        check('— 기록에 Claude 의 줄', until(page, lambda: any('Claude' in w and 'CP * 1.002' in c for w, c in page.evaluate(WHO)), 10000), page.evaluate(WHO)[-3:])
        ready(page)
        verb(page, '다시 추정')
        if until(page, f"() => {{ const f = {WIN}.querySelector('.eq-form'); return !f.hidden && f.querySelector('[type=submit]'); }}", 3000):
            submit(page)
        check('다시 추정하면 사라지고, 보고서는 사람이 고칠 때까지 그대로', until(page, lambda: not page.locator(f'{VIEW} .st-win-head .eq-stale').is_visible(), 30000) and REPORT.read_bytes() == saved, page.evaluate(NOTICE))
        page.locator(VIEW).focus()
        page.keyboard.press('Shift+F9')
        until(page, lambda: page.evaluate(SPACE) == [True, False], 3000)

        print('[5. 다음 분기 — 같은 일을 새 작업 파일에]')
        page.evaluate("() => { window.__copied = ''; navigator.clipboard.writeText = (x) => { window.__copied = x; return Promise.resolve(); }; }")
        page.click('[data-out=script]')
        script = [x for x in page.evaluate('() => window.__copied').split('\n') if x]
        check('명령 모두 복사 — 고친 명령만, 차례대로 (보기만 한 진단은 빠진다)', any('est cons' in x for x in script) and not any('an diag' in x for x in script), script)
        example(proj, NEXT)
        until(page, lambda: page.locator(FILES).count() == 2, 20000)
        open_file(page, NEXT)
        for line in [x.removeprefix(f'equion {A} ') for x in script if 'new ' not in x and 'CP * 1.002' not in x]:
            typed(page, line)
            page.keyboard.press('Enter')
            until(page, lambda: page.evaluate(LINE) == '', 5000)
            until(page, lambda: not page.locator('.st-dock [data-line-act=stop]').is_visible(), 30000)
        check('차례로 치면 같은 식과 모형이 새 파일에', until(page, lambda: row(page, 'cons', NEXT).count() == 1 and row(page, 'nara', NEXT).count() == 1, 20000), [page.evaluate(ROWS)[-6:], page.evaluate('() => document.querySelector(".st-dock .eq-pre").innerText')])

        print('[6. 다른 프로젝트에 다녀오기]')
        open_obj(page, 'cons', path=NEXT)
        typed(page, 'an stats dlog(CP')
        page.evaluate("(p) => import('/static/js/tabs.js').then((m) => m.openFolder(p))", str(other))
        check('다른 프로젝트는 보고서 공간', until(page, lambda: page.evaluate('() => window.__S.tab.name') == '물가 분석' and page.evaluate(SPACE) == [False, False], 10000))
        page.locator('.lec-tab', has_text='소비 전망').click()
        check('돌아오면 분석 공간과 보던 식, 치던 글 그대로', until(page, lambda: page.evaluate(SPACE) == [True, False] and page.evaluate(ACTIVE) == 'cons' and page.evaluate(LINE) == 'an stats dlog(CP', 10000), [page.evaluate(ACTIVE), page.evaluate(LINE)])

        print('[7. 껐다 켠다]')
        page.click('[data-out=fold]')
        want = [x for x in page.evaluate(TABS) if x != '결과']
        page.wait_for_timeout(900)
        page.close()
        page = load(ctx, url, errors, analysis=False)
        check('분석 공간 · 열어 둔 창 · 접어 둔 출력 기록까지', until(page, lambda: page.evaluate(SPACE) == [True, False] and page.evaluate(TABS) == want and page.evaluate(ACTIVE) == 'cons', 20000) and page.evaluate("() => !document.querySelector('.st-log')?.checkVisibility()"), [want, page.evaluate(TABS), page.evaluate(ACTIVE)])
        page.keyboard.press('F9')
        check('F9 — 보고서도 읽던 문서 그대로', until(page, lambda: page.evaluate(SPACE) == [False, False] and 'dlog(Y)' in page.evaluate("() => window.__S.pane.view.innerText"), 10000))
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
