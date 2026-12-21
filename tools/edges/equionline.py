"""Equion 화면 맨 아래의 명령 줄 — 흐린 글자 · 제안 · 미리보기 · 실행 · 앞의 줄 · 기록 창 · 설명서 (D255). 목록과 객체 화면은 equionobj.

실제 equion(0.12 이상)을 띄운다 — 없으면 건너뛴다. 무엇을 제안하는지는 equion 의 일이라 여기는 받는 키와 자리만 본다."""
import json
import traceback

from playwright.sync_api import sync_playwright

from equionkit import CMD, CUR, DOCK, GHOST, HINT, HIST, LINE, NOTICE, OUT, OUT_H1, PRE, REV, SUGS, TITLE, eq, hook, load, make, ready, row
from harness import check, fails, report, serve, stop, until

base, proj, config = make('lec-eqline-')
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
eq(proj, 'new', '나라.equion', '--example', 'macro_q')
eq(proj, 'new', '둘째.equion', '--example', 'macro_q')
FOCUS = "() => document.activeElement?.classList.contains('eq-input')"
# 친 줄의 실행만 1.6초 붙든다 — 긴 계산 흉내 (route 로 붙들면 점검의 키 입력까지 멈춰서 화면 안에서)
SLOW = """(on) => { window.__fetch ??= window.fetch; window.fetch = !on ? window.__fetch : async (u, o) => {
  const d = String(u).endsWith('/api/equion/call') ? JSON.parse(o.body) : null;
  if (d?.op === 'line' && !d.args.dry) await new Promise((r) => setTimeout(r, 1600));
  return window.__fetch(u, o); }; }"""


def typed(page, text, clear=True):
    page.locator('.eq-dock:visible .eq-input').focus()
    if clear:
        page.keyboard.press('Control+a')
        page.keyboard.press('Delete')
    page.keyboard.type(text, delay=15)


def open_file(page, name):
    page.locator('#lec-equion-list .row.eq-file', has_text=name).click()
    ready(page, until, name)


errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = load(ctx, url, errors)

        print('[1. 자리와 초점]')
        page.evaluate("() => window.__open('')")
        until(page, f"() => !!{CUR}", 15000)
        check('시작 화면에는 명령 줄이 없다', page.locator('.eq-dock').count() == 0)
        open_file(page, '나라')
        check('파일을 열면 맨 아래에 화면 너비의 줄', until(page, DOCK, 10000) and page.evaluate("() => { const p = window.__S.pane.el.getBoundingClientRect(), d = window.__S.pane.eqline.el.getBoundingClientRect(); return Math.abs(p.bottom - d.bottom) < 2 && Math.abs(p.width - d.width) < 2; }"))
        check('— 안내 글은 equion 이', '빠른 실행' in page.get_attribute('.eq-dock:visible .eq-input', 'placeholder'))
        page.evaluate("() => import('/static/js/tips.js').then((m) => (m.showTip || m.openTip || m.nextTip || (() => {}))())")
        over = page.evaluate("""() => import('/static/js/util.js').then((u) => { u.toast('길어도 가리지 않게'); const d = document.querySelector('.eq-dock').getBoundingClientRect();
          return ['lec-tip', 'lec-toast'].map((id) => document.getElementById(id)).filter((e) => e && !e.hidden && e.offsetHeight).map((e) => [e.id, Math.round(e.getBoundingClientRect().bottom - d.top)]); })""")
        check('팁과 알림이 줄을 가리지 않는다', len(over) >= 1 and all(y <= 2 for _, y in over), over)
        page.locator('#lec-content').focus()
        page.keyboard.press('/')
        check('/ 를 누르면 줄로 — 글자는 들어가지 않는다', page.evaluate(FOCUS) and page.evaluate(LINE) == '', page.evaluate(LINE))

        print('[2. 흐린 글자와 제안]')
        typed(page, 'an gran')
        check('흐린 글자로 이어 보인다', until(page, lambda: page.evaluate(GHOST) == 'ger', 6000), page.evaluate(GHOST))
        check('— 목록과 설명 줄도, 덜 친 까닭은 내지 않는다', page.evaluate(SUGS) == ['granger'] and 'an' in page.evaluate(HINT) and page.evaluate(PRE) == '', [page.evaluate(SUGS), page.evaluate(HINT), page.evaluate(PRE)])
        page.keyboard.press('Tab')
        check('Tab 으로 받는다 — 초점은 줄에', page.evaluate(LINE).startswith('an granger') and page.evaluate(FOCUS) and page.evaluate(SUGS) is None, page.evaluate(LINE))
        page.keyboard.type(' Y CP', delay=15)
        check('미리보기 — 이 줄이 할 명령', until(page, lambda: 'an granger Y CP' in page.evaluate(PRE), 6000) and '파일을 고침' not in page.evaluate(PRE), page.evaluate(PRE))
        typed(page, 'x1 = Y + 1')
        check('— 파일을 고치는 줄이면 표시', until(page, lambda: '파일을 고침' in page.evaluate(PRE), 6000), page.evaluate(PRE))
        typed(page, 'an un')
        until(page, lambda: page.evaluate(GHOST), 6000)
        page.keyboard.press('ArrowRight')
        check('→ 로도 받는다', page.evaluate(LINE).startswith('an unitroot'), page.evaluate(LINE))
        typed(page, 'an v')
        check('여럿이 맞으면 목록에서', until(page, lambda: len(page.evaluate(SUGS) or []) >= 2, 6000), page.evaluate(SUGS))
        want = page.evaluate(SUGS)[1]
        page.keyboard.press('ArrowDown')
        page.keyboard.press('ArrowDown')
        page.keyboard.press('Enter')
        check('↓ 로 고르고 Enter — 받기만, 실행하지 않는다', page.evaluate(LINE).strip() == f'an {want}' and page.evaluate("() => !window.__S.pane.eqline.running"), page.evaluate(LINE))
        typed(page, 'an v')
        until(page, lambda: page.evaluate(SUGS), 6000)
        page.keyboard.press('Escape')
        check('Esc — 목록만 닫고 글은 둔다', page.evaluate(SUGS) is None and page.evaluate(LINE) == 'an v')
        page.keyboard.press('Escape')
        check('— 한 번 더면 줄을 비운다', page.evaluate(LINE) == '' and page.evaluate(FOCUS))
        typed(page, 'ls CP c Y ')
        page.wait_for_timeout(500)
        check('식 안의 빈자리에서는 목록이 저절로 뜨지 않는다', page.evaluate(SUGS) is None, page.evaluate(SUGS))
        page.keyboard.press('Control+Space')
        check('— Ctrl+Space 로 부른다', until(page, lambda: 'Y' in (page.evaluate(SUGS) or []), 6000), page.evaluate(SUGS))
        page.keyboard.press('Escape')

        print('[3. 실행]')
        rev = page.evaluate(REV)
        typed(page, 'ls CP c Y')
        page.keyboard.press('Enter')
        check('Enter — 줄은 바로 비고 결과가 위에', page.evaluate(LINE) == '' and until(page, lambda: 'eq_cp' in page.evaluate(OUT_H1), 20000), page.evaluate(OUT_H1))
        check('— 친 줄과 같은 일의 명령', 'ls CP c Y' in page.evaluate(CMD) and 'est eq_cp' in page.evaluate(CMD), page.evaluate(CMD))
        check('— 고친 차례가 오르고 목록에 새 식, 초점은 줄에', until(page, lambda: page.evaluate(REV) == rev + 1 and row(page, 'eq_cp', '나라.equion').count() == 1, 10000) and page.evaluate(FOCUS), page.evaluate(REV))
        typed(page, 'ls CP c 없는것')
        page.keyboard.press('Enter')
        check('틀린 줄 — 글을 돌려놓고 까닭을 줄 위에', until(page, lambda: page.evaluate(LINE) == 'ls CP c 없는것' and page.evaluate("() => window.__S.pane.eqline.el.querySelector('.eq-pre').classList.contains('bad')"), 10000), [page.evaluate(LINE), page.evaluate(PRE)])
        check('— 파일은 그대로', page.evaluate(REV) == rev + 1 and 'eq_cp' in page.evaluate(OUT_H1))
        eq(proj, '나라.equion', 'genr', 'Z9 = Y*2')
        typed(page, 'x2 = Z9 + 1')
        page.keyboard.press('Enter')
        check('터미널이 막 고친 뒤 친 줄 — 되거나, 파일이 바뀌었다고 알린다', until(page, lambda: row(page, 'x2', '나라.equion').count() == 1 or '바뀌었' in page.evaluate(NOTICE), 20000), page.evaluate(NOTICE))
        until(page, lambda: row(page, 'Z9', '나라.equion').count() == 1, 15000)

        print('[4. 긴 계산 — 그사이 치기 · 한글 · 여러 줄 붙이기]')
        page.evaluate(SLOW, True)
        typed(page, 'an desc Y')
        page.keyboard.press('Enter')
        page.keyboard.type('show CP', delay=10)
        check('계산하는 동안 그만두기 단추', until(page, lambda: page.locator('.eq-dock:visible [data-line-act=stop]').is_visible(), 3000))
        page.keyboard.press('Enter')
        check('— 다음 줄은 끝난 뒤에 (글은 그대로)', page.evaluate(LINE) == 'show CP' and '계산하는 중' in page.evaluate(PRE), [page.evaluate(LINE), page.evaluate(PRE)])
        check('— 끝나면 치던 줄은 남고 단추는 사라진다', until(page, lambda: not page.evaluate("() => window.__S.pane.eqline.running"), 15000) and page.evaluate(LINE) == 'show CP' and not page.locator('.eq-dock:visible [data-line-act=stop]').is_visible(), page.evaluate(LINE))
        page.evaluate(SLOW, False)
        n = len(page.evaluate("() => window.__S.tab.eqLines"))
        page.evaluate("() => { const i = window.__S.pane.eqline.input; i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', isComposing: true, keyCode: 229, bubbles: true, cancelable: true })); }")
        page.wait_for_timeout(200)
        check('한글을 조합하는 중의 Enter 는 실행하지 않는다', page.evaluate(LINE) == 'show CP' and len(page.evaluate("() => window.__S.tab.eqLines")) == n)
        typed(page, '')
        page.evaluate("() => { const d = new DataTransfer(); d.setData('text/plain', 'ls CP\\r\\n  c Y\\n'); window.__S.pane.eqline.input.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }")
        check('여러 줄을 붙이면 한 줄로', page.evaluate(LINE) == 'ls CP c Y', page.evaluate(LINE))

        print('[5. 앞의 줄 · 기록 창 · 설명서]')
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')
        typed(page, '치던 글')
        page.keyboard.press('Escape')
        typed(page, '치던 글')
        page.keyboard.press('ArrowUp')
        first = page.evaluate(LINE)
        page.keyboard.press('ArrowUp')
        second = page.evaluate(LINE)
        page.keyboard.press('ArrowDown')
        page.keyboard.press('ArrowDown')
        check('↑ 앞의 줄, ↓ 로 치던 글까지', first == 'an desc Y' and second != first and page.evaluate(LINE) == '치던 글', [first, second, page.evaluate(LINE)])
        page.keyboard.press('Control+r')
        check('Ctrl+R — 기록 창: 여기서 친 줄과 이 파일의 한 일', until(page, lambda: len(page.evaluate(HIST) or []) > 5, 10000) and page.locator('.eq-hist-head:visible').count() == 2, page.evaluate(HIST))
        check('— 틀린 줄은 흐리게', 'ls CP c 없는것' in page.locator('.eq-hist-row.bad').evaluate_all('(xs) => xs.map((x) => x.dataset.cmd)'),
              page.locator('.eq-hist-row.bad').evaluate_all('(xs) => xs.map((x) => x.dataset.cmd)'))
        page.keyboard.type('genr')
        check('— 거르기 (터미널이 한 것도)', until(page, lambda: page.evaluate(HIST) and all('genr' in x or '=' in x for x in page.evaluate(HIST)), 3000), page.evaluate(HIST))
        page.keyboard.press('Enter')
        check('— Enter 는 줄에 넣기만', page.evaluate(HIST) is None and 'genr' in page.evaluate(LINE) and page.evaluate(FOCUS), page.evaluate(LINE))
        page.click('.eq-dock:visible [data-line-act=history]')
        until(page, lambda: page.evaluate(HIST), 8000)
        page.keyboard.press('Escape')
        check('단추로 열고 Esc 로 닫기 — 줄로', page.evaluate(HIST) is None and page.evaluate(FOCUS))
        typed(page, 'ls CP')
        page.keyboard.press('F1')
        check('F1 — 치던 명령의 설명서가 결과 자리에, 글은 그대로', until(page, lambda: 'ls' in page.evaluate(OUT_H1) or 'est' in page.evaluate(OUT_H1), 10000) and page.evaluate(LINE) == 'ls CP', page.evaluate(OUT_H1))
        typed(page, '? an')
        page.keyboard.press('Enter')
        check('? an — 분석의 설명서', until(page, lambda: page.evaluate(OUT_H1).startswith('an'), 10000), page.evaluate(OUT_H1))

        print('[6. 파일마다 · 다른 화면 · 껐다 켜기]')
        typed(page, 'ls 치던')
        open_file(page, '둘째')
        check('다른 파일의 줄은 따로', page.evaluate(LINE) == '', page.evaluate(LINE))
        page.evaluate("() => window.__emit('open', { type: 'equion', path: '나라.equion', hash: '' })")
        until(page, lambda: page.evaluate("() => window.__S.pane.eqv?.path") == '나라.equion', 10000)
        check('— 돌아오면 치던 글 그대로', page.evaluate(LINE) == 'ls 치던', page.evaluate(LINE))
        page.emulate_media(media='print')
        check('인쇄에는 나오지 않는다', page.locator('.eq-dock:visible').count() == 0)
        page.emulate_media(media='screen')
        page.close()
        page = load(ctx, url, errors)
        open_file(page, '나라')
        until(page, DOCK, 10000)
        until(page, "() => (window.__S.tab.eqLines || []).length > 3", 8000)
        page.locator('.eq-dock:visible .eq-input').focus()
        page.keyboard.press('ArrowUp')
        check('껐다 켜도 앞의 줄이 남는다', page.evaluate(LINE) == '? an', page.evaluate(LINE))
        saved = json.loads((config / 'config.json').read_text(encoding='utf-8'))
        check('— 설정 파일의 그 프로젝트 칸에', any(len(e.get('equion_lines', [])) > 3 for e in saved['projects'].values()))

        print('[7. 보기만 하는 프로젝트]')
        page.evaluate("() => { window.__S.tab.readonly = true; window.__open('둘째.equion', ['Y']); }")
        until(page, lambda: page.evaluate(TITLE) == 'Y', 15000)
        check('보기만 하는 프로젝트에는 줄이 없다', page.evaluate(DOCK) is False)
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
