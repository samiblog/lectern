"""0.140 사람 시나리오 셋째 — 마음 놓고 해 보는 날 (S8). 식을 바꿔 보고, 잘못 지우고, Claude 에게 맡겼다가 되돌린다. 보고서에는 표가 가 있다.

1. 아침 — 계수 표를 보고서로 보내 둔다. 투자를 넣은 식을 둘 시험해 보고 하나씩 되돌려 처음 식으로 온다. 보고서의 '낡음' 도 사라진다.
2. 잘못 지웠다 — 투자를 지운다. 되돌리면 시리즈도 메모도 식도 앞과 같다.
3. 값을 고쳤다가 — 격자에서 두 분기를 적어 저장한다. 식이 낡았다고 한다. 되돌리면 그 말도 사라진다.
4. Claude 에게 맡겼다 — Claude 가 셋을 해 놓았다. 뒤의 둘만 되돌린다. 그때마다 무엇인지 묻는다. Claude 가 스스로 되돌리면 화면이 따라간다.
5. 파일 둘 — 다른 작업 파일에서 일하고 와도, 보고 있는 파일의 일만 되돌아간다.
6. 적어 둔 차례 — '명령 모두 복사' 를 새 파일에 차례로 치면 지금과 같은 객체가 생긴다. 되돌린 것은 없다.
7. 다음 날, 영어 화면 — 어제 한 일도 되돌린다.
8. 이름을 바꾼 파일 — 되돌릴 것이 없다고 하고, 파일은 그대로.

실제 equion(0.13 — 요청 undo · redo)을 띄운다 — 없으면 건너뛴다. Claude 가 하는 일은 equion 명령으로 흉내 낸다."""
import json
import re
import shutil
import traceback

from kit import FILES, LINE, LOG, MENU, NOTICE, TABS, WHO, claude, eq, example, load, make, open_file, open_obj, ready, row, typed, verb
from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base, proj, config = make('lec-scen140c-', '소비 연구')
A = example(proj, extra=(['est', 'eq_c', 'dlog(CP) c dlog(Y)'],))
B = example(proj, '수출.equion')
REPORT = proj / '보고서.md'
REPORT.write_text('# 소비와 소득\n\n소비는 소득과 함께 움직인다.\n\n## 추정\n\n표를 넣을 자리.\n', encoding='utf-8')
errors = []
server = None

VIEW = '.st-win:not([hidden])'
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
BTN = "(act) => { const b = document.querySelector(`.st-top [data-act=${act}]`); return [b.getAttribute('aria-disabled') === 'false', b.title]; }"
UNDONE = "() => [...document.querySelectorAll('.st-log-row.undone')].map((r) => r.querySelector('code').textContent)"
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t.hidden ? '' : t.textContent; }"


def body(name: str = A) -> dict:
    """파일의 내용 — 고친 차례와 고친 때를 뺀 것"""
    d = json.loads((proj / name).read_text(encoding='utf-8'))
    return {k: v for k, v in d.items() if k not in ('revision', 'modified', 'updated')}


def objects(name: str) -> list:
    """그 파일의 객체 이름들 (기록 · 시각을 뺀)"""
    return sorted(re.findall(r'^\|\s*`?([\w:]+)`?\s*\|', eq(proj, name, 'show'), re.M))


def does(page, text: str, mark: str) -> bool:
    """명령 줄로 한 일이 되돌리기 단추에 올 때까지"""
    typed(page, text)
    page.keyboard.press('Enter')
    return until(page, lambda: not page.evaluate(LINE) and mark in page.evaluate(BTN, 'undo')[1], 20000) and ready(page)


def back(page, want, ms: int = 20000) -> bool:
    """창에 초점을 두고 Ctrl+Z — want 가 될 때까지"""
    page.evaluate(f"() => document.querySelector('{VIEW}').focus()")
    page.keyboard.press('Control+z')
    return until(page, want, ms) and until(page, lambda: page.evaluate("() => !window.__st().active?.drawing"), 8000)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = load(ctx, url, errors, analysis=False)
        page.set_default_timeout(8000)
        asked = []
        page.on('dialog', lambda d: (asked.append(d.message), d.accept()))

        print('[1. 아침 — 식을 바꿔 본다]')
        page.locator('#lec-tree .row', has_text='보고서').first.click()
        page.locator('#lec-view p', has_text='표를 넣을 자리').click()
        page.keyboard.press('F9')
        until(page, "() => import('/ext/js/engine.js').then((e) => e.engineInfo().ready)", 60000)
        page.locator(FILES, has_text='소비').dblclick()
        ready(page, '소비')
        open_obj(page, 'eq_c', path=A)
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        until(page, MENU, 5000)
        page.locator('#lec-menu button', has_text='표 1.').first.hover()
        page.locator('#lec-submenu button', has_text='현재 줄 아래에').first.click()
        check('계수 표를 보고서로 보내 두었다', until(page, lambda: page.evaluate(MARKS) == ['ok'], 15000), page.evaluate(MARKS))
        page.keyboard.press('F9')
        first = body()
        does(page, 'est eq_c dlog(CP) c dlog(Y) dlog(I)', 'dlog(I)')
        check('투자를 넣으면 보고서의 표가 낡음으로', until(page, lambda: page.evaluate(MARKS) == ['changed'], 20000), page.evaluate(MARKS))
        second = body()
        does(page, 'est eq_c dlog(CP) c dlog(Y) dlog(I) dlog(G)', 'dlog(G)')
        check('하나 되돌리면 투자만 넣은 식', back(page, lambda: body() == second))
        check('— 또 하나면 처음 식, 파일이 아침과 같다', back(page, lambda: body() == first))
        check('— 보고서의 낡음도 사라진다', until(page, lambda: page.evaluate(MARKS) == ['ok'], 20000), page.evaluate(MARKS))
        check('— 보고서는 고치지 않았다', '낡음' not in REPORT.read_text(encoding='utf-8') and REPORT.read_text(encoding='utf-8').count('<!-- equion') == 1)
        check('— 되돌린 둘은 기록에 그어져 있다', until(page, lambda: len(page.evaluate(UNDONE)) == 2, 8000), page.evaluate(UNDONE))
        check('— 묻지 않았다 (모두 여기서 한 일)', asked == [], asked)

        print('[2. 잘못 지웠다]')
        open_obj(page, 'I', path=A)
        does(page, 'delete I', 'delete')
        check('지우면 창도 목록의 줄도 사라진다', until(page, lambda: 'I' not in page.evaluate(TABS) and row(page, 'I', A).count() == 0, 10000), page.evaluate(TABS))
        check('되돌리면 앞과 같다', back(page, lambda: body() == first) and until(page, lambda: row(page, 'I', A).count() == 1, 10000))
        check('— 앞서 되돌린 식들은 다시 할 수 없다 (새 일을 했다)', until(page, lambda: len(page.evaluate(UNDONE)) == 1 and 'delete' in page.evaluate(UNDONE)[0], 8000), page.evaluate(UNDONE))

        print('[3. 값을 고쳤다가]')
        open_obj(page, 'CP', path=A)
        verb(page, '값 고치기')
        until(page, lambda: page.evaluate("() => { const w = window.__st().active; return !!w?.grid && w.drawn && !w.drawing && !w.dirty; }"), 15000)
        page.keyboard.press('Control+g')
        page.keyboard.type('2015Q1')
        page.keyboard.press('Enter')
        for v in ('700', '705'):
            page.keyboard.type(v)
            page.keyboard.press('Enter')
        page.keyboard.press('Control+s')
        check('저장하면 식이 낡았다고 한다', until(page, lambda: 'eq_c' in page.evaluate(NOTICE), 15000), page.evaluate(NOTICE))
        check('— 보고서의 표에도 낡음이 붙는다 (다시 계산할 것)', until(page, lambda: page.evaluate(MARKS) == ['stale'], 10000), page.evaluate(MARKS))
        page.keyboard.press('Control+z')
        until(page, lambda: '한 번 더 누르면' in page.evaluate(TOAST), 5000)
        page.wait_for_timeout(800)
        page.keyboard.press('Control+z')
        check('한 번 더 눌러 되돌리면 두 분기가 함께 돌아온다', until(page, lambda: body() == first, 15000), page.evaluate(TOAST))
        check('— 낡았다는 말도 사라진다', until(page, lambda: 'eq_c' not in page.evaluate(NOTICE), 8000), page.evaluate(NOTICE))
        check('— 보고서의 낡음도', until(page, lambda: page.evaluate(MARKS) == ['ok'], 10000), page.evaluate(MARKS))

        print('[4. Claude 에게 맡겼다]')
        claude(proj, A, 'genr', 'k1 = dlog(Y)')
        mine = body()
        claude(proj, A, 'genr', 'k2 = dlog(I)')
        claude(proj, A, 'est', 'eq_c', 'dlog(CP) c k1 k2')
        until(page, lambda: 'est eq_c' in page.evaluate(BTN, 'undo')[1], 20000)
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page)
        check('뒤의 둘을 되돌린다', back(page, lambda: len(asked) == 1 and row(page, 'k2', A).count() == 1 and 'k2' in page.evaluate(BTN, 'undo')[1]) and back(page, lambda: body() == mine), asked)
        check('— 그때마다 무엇인지 물었다', len(asked) == 2 and 'est eq_c' in asked[0] and 'k2 = dlog(I)' in asked[1] and all('Claude' in x for x in asked), asked)
        claude(proj, A, 'undo')
        check('Claude 가 스스로 되돌리면 화면이 따라간다', until(page, lambda: row(page, 'k1', A).count() == 0 and page.evaluate(BTN, 'redo')[0], 20000) and body() == first, page.evaluate(BTN, 'redo'))
        page.locator('.st-top [data-act=redo]').click()
        check('— 다시 하기는 묻지 않는다', until(page, lambda: body() == mine, 15000) and len(asked) == 2, asked)
        ready(page)

        print('[5. 파일 둘]')
        open_file(page, B)
        does(page, 'series x1 = dlog(EX)' if row(page, 'EX', B).count() else 'series x1 = dlog(Y)', 'x1')
        kept = (proj / B).read_bytes()
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page, '소비')
        check('보고 있는 파일의 마지막 일을 가리킨다', until(page, lambda: 'k1' in page.evaluate(BTN, 'undo')[1], 5000), page.evaluate(BTN, 'undo'))
        check('되돌려도 다른 파일은 그대로', back(page, lambda: body() == first) and (proj / B).read_bytes() == kept)

        print('[6. 적어 둔 차례]')
        does(page, 'series gy = dlog(Y)', 'gy')
        does(page, 'est eq_c dlog(CP) c gy', 'c gy')
        does(page, 'series bad = dlog(M)' if row(page, 'M', A).count() else 'series bad = dlog(G)', 'bad')
        back(page, lambda: row(page, 'bad', A).count() == 0)
        until(page, lambda: len(page.evaluate(UNDONE)) == 1, 8000)
        page.evaluate("() => { window.__copied = ''; navigator.clipboard.writeText = (x) => { window.__copied = x; return Promise.resolve(); }; }")
        page.click('[data-out=script]')
        script = [x for x in page.evaluate('() => window.__copied').split('\n') if x]
        check('되돌린 것은 모두 복사에 없다', len(script) >= 3 and not any('bad' in x or 'k1' in x for x in script), script)
        example(proj, '다음.equion')
        until(page, lambda: page.locator(FILES, has_text='다음').count() == 1, 20000)
        open_file(page, '다음.equion')
        for x in script:
            if not x.removeprefix('equion ').startswith('new'):
                typed(page, x)
                page.keyboard.press('Enter')
                until(page, lambda: page.evaluate(LINE) == '' and not page.locator('.st-dock [data-line-act=stop]').is_visible(), 30000)
                ready(page)
        check('새 파일에 차례로 치면 같은 객체가', until(page, lambda: objects('다음.equion') == objects(A), 10000) and len(objects(A)) > 5, [objects('다음.equion'), objects(A)])

        print('[7. 다음 날, 영어 화면]')
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page, '소비')
        page.wait_for_timeout(900)
        page.close()
        c = json.loads((config / 'config.json').read_text(encoding='utf-8'))
        c['language'] = 'en'
        stop(server, base / 'none')
        server = None
        (config / 'config.json').write_text(json.dumps(c), encoding='utf-8')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors)
        page.set_default_timeout(8000)
        page.on('dialog', lambda d: (asked.append(d.message), d.accept()))
        until(page, lambda: len(page.evaluate(TABS)) > 0, 15000)
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page, '소비')
        check('어제 한 일을 가리킨다 — 영어로', until(page, lambda: page.evaluate(BTN, 'undo')[1].startswith('Undo (Ctrl+Z)') and 'eq_c' in page.evaluate(BTN, 'undo')[1], 10000), page.evaluate(BTN, 'undo'))
        n = len(asked)
        check('— 되돌린다', back(page, lambda: 'gy' in page.evaluate(BTN, 'undo')[1] and 'est' not in page.evaluate(BTN, 'undo')[1].split('\n')[1]) and len(asked) == n, page.evaluate(BTN, 'undo'))
        check('— 알림도 영어로', until(page, lambda: page.evaluate(TOAST).startswith('Undone:'), 5000), page.evaluate(TOAST))

        print('[8. 이름을 바꾼 파일]')
        (proj / A).rename(proj / '소비-최종.equion')
        until(page, lambda: page.locator(FILES, has_text='소비-최종').count() == 1, 20000)
        kept = (proj / '소비-최종.equion').read_bytes()
        open_file(page, '소비-최종.equion')
        check('되돌릴 것이 없다', until(page, lambda: page.evaluate(BTN, 'undo')[0] is False, 6000), page.evaluate(BTN, 'undo'))
        page.evaluate(f"() => document.querySelector('{VIEW}').focus()")
        page.keyboard.press('Control+z')
        check('— 눌러도 말만 하고 파일은 그대로', until(page, lambda: page.evaluate(TOAST) == 'Nothing to undo', 4000) and (proj / '소비-최종.equion').read_bytes() == kept, page.evaluate(TOAST))
        page.close()
        check('화면의 오류 없음', not errors, errors)
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
    shutil.rmtree(base, ignore_errors=True)
report()
