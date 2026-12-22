"""되돌리기의 화면 점검 (S8): 단추와 키 · 남이 한 일이면 묻기 · 다시 하기 · 되돌려서 닫힌 창 · 출력 기록의 줄 · 값 격자에서 한 번 더 · 입력 칸 ·

그사이 바뀐 파일 · 밖에서 고친 파일 · 보기만 하는 프로젝트. 실제 equion(0.13 — 요청 undo · redo)을 띄운다 — 없으면 건너뛴다."""
import json
import shutil
import traceback

from kit import ACTIVE, INPUT, LINE, LOG, MENU, TABS, claude, eq, example, load, make, open_file, open_obj, ready, row, typed, until, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop

base, proj, config = make('lec-undo-')
A = example(proj, extra=(['est', 'eq_c', 'dlog(CP) c dlog(Y)'],))
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
errors = []
server = None

BTN = "(act) => { const b = document.querySelector(`.st-top [data-act=${act}]`); return [!b.hidden, b.getAttribute('aria-disabled') === 'false', b.title]; }"
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t.hidden ? '' : t.textContent; }"
UNDONE = "() => [...document.querySelectorAll('.st-log-row.undone')].map((r) => r.querySelector('code').textContent)"
FOCUSED = "() => [...document.querySelectorAll('.st-win:not([hidden]) .st-gc.on')].length"
HAS = "(name) => (window.__st().outlines.get('소비.equion')?.sections || []).some((s) => (s.items || []).some((x) => x.name === name))"


def body() -> dict:
    """파일의 내용 — 고친 차례와 고친 때를 뺀 것"""
    d = json.loads((proj / A).read_text(encoding='utf-8'))
    return {k: v for k, v in d.items() if k not in ('revision', 'modified', 'updated')}


def btn(page, act: str = 'undo') -> list:
    return page.evaluate(BTN, act)


def line(page, text: str, name: str | None = None) -> bool:
    typed(page, text)
    page.keyboard.press('Enter')
    return until(page, lambda: not page.evaluate(LINE), 15000) and ready(page, name)


def press(page, act: str = 'undo') -> None:
    """단추 누르기 — 흐린 단추도 눌리면 까닭을 말한다"""
    page.locator(f'.st-top [data-act={act}]').click(force=True)


def quiet(page) -> None:
    """초점을 창으로 — 입력 칸이 아닌 곳"""
    page.evaluate("() => { const w = document.querySelector('.st-win:not([hidden])'); w.tabIndex = -1; w.focus(); }")


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = load(ctx, url, errors)
        page.set_default_timeout(6000)
        asked = []
        answer = {'ok': True}
        page.on('dialog', lambda d: (asked.append(d.message), d.accept() if answer['ok'] else d.dismiss()))

        print('[1. 단추]')
        check('파일을 열기 전에는 단추가 없다', btn(page)[0] is False)
        open_file(page, A)
        check('열면 나온다 — 마지막 일과 누가 했는지', until(page, lambda: btn(page)[:2] == [True, True], 8000) and 'est eq_c' in btn(page)[2] and '터미널' in btn(page)[2], btn(page))
        check('— 다시 할 것은 없다', btn(page, 'redo')[:2] == [True, False] and '다시 할 일이 없습니다' in btn(page, 'redo')[2], btn(page, 'redo'))

        print('[2. 여기서 한 일은 묻지 않는다]')
        kept = body()
        line(page, 'series g1 = dlog(Y)')
        check('명령 하나를 하면 단추가 그 일을', until(page, lambda: 'g1' in btn(page)[2], 8000), btn(page))
        open_obj(page, 'g1')
        quiet(page)
        page.keyboard.press('Control+z')
        check('Ctrl+Z 로 되돌린다 — 파일이 앞의 것과 같다', until(page, lambda: not page.evaluate(HAS, 'g1'), 15000) and body() == kept and asked == [], [asked, page.evaluate(TOAST)])
        check('— 무엇을 했는지 알린다', until(page, lambda: '되돌렸습니다' in page.evaluate(TOAST) and 'g1' in page.evaluate(TOAST), 5000), page.evaluate(TOAST))
        check('— 사라진 객체의 창은 닫힌다', until(page, lambda: 'g1' not in page.evaluate(TABS), 5000), page.evaluate(TABS))
        check('— 기록의 줄은 그어진다', until(page, lambda: any('g1' in x for x in page.evaluate(UNDONE)), 8000), [page.evaluate(UNDONE), page.evaluate(LOG)])
        quiet(page)
        page.keyboard.press('Control+y')
        check('Ctrl+Y 로 다시 한다 — 창도 돌아온다', until(page, lambda: page.evaluate(HAS, 'g1') and 'g1' in page.evaluate(TABS), 15000), page.evaluate(TABS))
        check('— 그은 줄이 없다', until(page, lambda: page.evaluate(UNDONE) == [], 8000), page.evaluate(UNDONE))
        ready(page)
        quiet(page)
        page.keyboard.press('Control+z')
        until(page, lambda: not page.evaluate(HAS, 'g1'), 15000)
        page.keyboard.press('Control+Shift+z')
        check('Ctrl+Shift+Z 도 다시 하기', until(page, lambda: page.evaluate(HAS, 'g1'), 15000))
        ready(page)
        line(page, 'series h1 = dlog(Y)')
        line(page, 'series h2 = dlog(I)')
        until(page, lambda: 'h2' in btn(page)[2], 8000)
        quiet(page)
        page.keyboard.press('Control+z')
        page.keyboard.press('Control+z')
        check('빠르게 두 번 누르면 둘을', until(page, lambda: not page.evaluate(HAS, 'h1') and page.evaluate(HAS, 'g1') and len(page.evaluate(UNDONE)) == 2, 15000), page.evaluate(UNDONE))
        for w in page.locator('.st-tab').all()[::-1]:
            if 'g1' not in w.inner_text():
                w.locator('button').last.click()
        check('— 창을 g1 하나만 남기고', until(page, lambda: page.evaluate(TABS) == ['g1'], 5000), page.evaluate(TABS))
        quiet(page)
        page.keyboard.press('Control+z')
        check('마지막 창까지 닫히면 파일의 창이 열린다', until(page, lambda: page.evaluate(TABS) == ['소비'] and btn(page, 'redo')[1], 15000), [page.evaluate(TABS), btn(page, 'redo')])
        ready(page)
        quiet(page)
        page.keyboard.press('Control+y')
        check('— 거기서 다시 하면 돌아온다', until(page, lambda: 'g1' in page.evaluate(TABS) and page.evaluate(ACTIVE) == 'g1', 15000), page.evaluate(TABS))
        ready(page)

        print('[3. 새 일을 하면 다시 할 수 없다]')
        press(page)
        check('단추로도', until(page, lambda: not page.evaluate(HAS, 'g1') and btn(page, 'redo')[1], 15000))
        line(page, 'series g2 = dlog(I)')
        check('새 일 뒤에는 다시 할 것이 없다', until(page, lambda: btn(page, 'redo')[1] is False and 'g2' in btn(page)[2], 8000), btn(page, 'redo'))
        check('— 되돌린 줄은 기록에서도 사라진다', until(page, lambda: not any('g1' in x for x in page.evaluate(LOG)), 8000), page.evaluate(LOG))
        press(page, 'redo')
        check('— 눌러도 까닭만', until(page, lambda: '다시 할 일이 없습니다' in page.evaluate(TOAST), 4000), page.evaluate(TOAST))

        print('[4. Claude 가 한 일이면 묻는다]')
        claude(proj, A, 'delete', 'I')
        check('단추가 Claude 의 일을 가리킨다', until(page, lambda: 'Claude' in btn(page)[2] and 'delete' in btn(page)[2], 15000), btn(page))
        answer['ok'] = False
        now = body()
        press(page)
        check('묻는다 — 아니라고 하면 그대로', until(page, lambda: len(asked) == 1, 4000) and 'Claude' in asked[0] and 'delete I' in asked[0] and body() == now, asked)
        answer['ok'] = True
        press(page)
        check('— 그러라고 하면 되돌린다', until(page, lambda: page.evaluate(HAS, 'I'), 15000) and len(asked) == 2)

        print('[5. 누르는 사이 파일이 바뀌었다]')
        ready(page)
        eq(proj, A, 'genr', 'g3 = dlog(G)')
        now = body()
        page.evaluate("() => document.querySelector('.st-top [data-act=undo]').click()")
        page.wait_for_timeout(1500)
        asked_now = len(asked)
        check('앞의 일을 되돌리지 않는다', body() == now or asked_now > 2, page.evaluate(TOAST))
        check('— 새로 읽은 뒤에는 그 일을 가리킨다', until(page, lambda: 'g3' in btn(page)[2], 15000) or not page.evaluate(HAS, 'g3'), btn(page))

        page.keyboard.press('Shift+F9')
        page.wait_for_timeout(600)
        rows = page.evaluate("() => new Set([...document.querySelectorAll('.st-top button, .st-top .st-state')].filter((x) => x.offsetWidth).map((x) => Math.round((x.getBoundingClientRect().top + x.getBoundingClientRect().bottom) / 2 / 14))).size")
        check('나란히 볼 때 맨 위 줄은 두 줄까지', rows <= 2 and page.locator('.st-top [data-act=undo]').is_visible(), rows)
        page.keyboard.press('Shift+F9')
        page.wait_for_timeout(400)

        print('[6. 출력 기록의 메뉴]')
        line(page, 'series g4 = dlog(CP)')
        until(page, lambda: 'g4' in btn(page)[2], 8000)
        r4 = page.locator('.st-log-row', has_text='g4').last
        r4.click(button='right')
        until(page, MENU, 5000)
        check('마지막 일의 줄에 되돌리기', any('이 일 되돌리기' in x for x in menu_items(page)), menu_items(page))
        menu_click(page, '이 일 되돌리기')
        check('— 되돌아간다', until(page, lambda: not page.evaluate(HAS, 'g4') and any('g4' in x for x in page.evaluate(UNDONE)), 15000), page.evaluate(UNDONE))
        page.locator('.st-log-row.undone', has_text='g4').click(button='right')
        until(page, MENU, 5000)
        check('그은 줄에는 다시 하기', any('다시 하기' in x for x in menu_items(page)) and not any('이 일 되돌리기' in x for x in menu_items(page)), menu_items(page))
        page.keyboard.press('Escape')
        page.locator('.st-log-row', has_text='est eq_c').first.click(button='right')
        until(page, MENU, 5000)
        check('앞의 일에는 없다 — 하나씩만 돌아간다', not any('되돌리기' in x for x in menu_items(page)), menu_items(page))
        page.keyboard.press('Escape')

        print('[7. 명령 줄 · 입력 칸]')
        now = body()
        typed(page, 'abc')
        page.keyboard.press('Control+z')
        page.wait_for_timeout(700)
        check('명령 줄에서는 글을 되돌린다 — 파일은 그대로', body() == now and page.evaluate(LINE) != 'abc', page.evaluate(LINE))
        line(page, 'series g5 = dlog(Y)')
        until(page, lambda: 'g5' in btn(page)[2], 8000)
        line(page, 'undo')
        check('명령 줄의 undo 도 된다', until(page, lambda: not page.evaluate(HAS, 'g5'), 15000) and not any(x == 'undo' for x in page.evaluate(LOG)), page.evaluate(LOG))

        print('[8. 값 격자]')
        open_obj(page, 'CP')
        verb(page, '값 고치기')
        until(page, lambda: page.evaluate("() => { const w = window.__st().active; return !!w?.grid && w.drawn && !w.drawing && !w.dirty; }"), 15000)
        now = body()
        for ch in ('900', '901'):
            page.keyboard.type(ch)
            page.keyboard.press('Enter')
        page.keyboard.press('Control+s')
        check('칸 둘을 저장하면 단추가 그 일을', until(page, lambda: 'edit' in btn(page)[2], 15000) and body() != now, btn(page))
        page.keyboard.type('902')
        page.keyboard.press('Enter')
        page.keyboard.press('Control+z')
        after = body()
        check('적던 칸이 먼저', until(page, lambda: page.evaluate("() => window.__st().active.grid.draft.size") == 0, 4000) and body() == after)
        page.keyboard.press('Control+z')
        check('더 되돌릴 칸이 없으면 무엇을 되돌릴지 말한다', until(page, lambda: '한 번 더 누르면' in page.evaluate(TOAST) and 'edit' in page.evaluate(TOAST), 4000) and body() == after, page.evaluate(TOAST))
        page.keyboard.press('Control+z')
        page.wait_for_timeout(700)
        check('— 바로 이어 누른 것은 듣지 않는다 (칸을 되돌리던 손)', body() == after)
        page.keyboard.press('Control+z')
        check('— 읽고 한 번 더 누르면 한꺼번에', until(page, lambda: body() == now, 15000), page.evaluate(TOAST))
        page.keyboard.press('Control+y')   # 창이 새 값을 읽기 전에 눌러도 지운 칸(902)이 살아나지 않는다
        until(page, lambda: '한 번 더 누르면' in page.evaluate(TOAST), 5000)
        page.wait_for_timeout(700)
        page.keyboard.press('Control+y')
        check('— 다시 하기도 같게', until(page, lambda: body() == after, 15000), page.evaluate(TOAST))

        print('[8b. 할 일 메뉴에서]')
        page.locator('.st-groups .eq-group', has_text='파일').click()
        n = page.locator('#lec-menu button', has_text='되돌리기').count()
        if n:   # equion 이 할 일로도 내면 — 단추와 같은 길로
            page.locator('#lec-menu button', has_text='되돌리기').first.click()
            check('할 일 메뉴의 되돌리기도 바로 한다 — 폼을 열지 않는다', until(page, lambda: body() == now, 15000), page.evaluate(TOAST))
            page.locator('.st-top [data-act=redo]').click()
            check('— 다시 하기로 돌아온다', until(page, lambda: body() == after, 15000), page.evaluate(TOAST))
        else:
            page.keyboard.press('Escape')

        print('[9. 밖에서 고친 파일]')
        d = json.loads((proj / A).read_text(encoding='utf-8'))
        d['title'] = '손으로 고친 제목'
        d['revision'] = d.get('revision', 0) + 1
        (proj / A).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
        check('되돌릴 수 없고 까닭을 말한다', until(page, lambda: btn(page)[1] is False and '되돌릴 일이 없습니다' not in btn(page)[2], 20000), btn(page))
        now = (proj / A).read_bytes()
        press(page)
        page.wait_for_timeout(600)
        check('— 눌러도 파일은 그대로', (proj / A).read_bytes() == now and page.evaluate(TOAST) != '', page.evaluate(TOAST))

        print('[10. 새 파일]')
        eq(proj, 'new', '빈것.equion', '--example', 'macro_q')
        until(page, lambda: page.locator('.st-list .row.st-file', has_text='빈것').count() == 1, 15000)
        open_file(page, '빈것.equion')
        check('한 일이 없는 파일은 흐리다', until(page, lambda: btn(page)[:2] == [True, False], 6000), btn(page))

        check('페이지 오류 없음', errors == [], errors)
        ctx.close()
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
    shutil.rmtree(base, ignore_errors=True)
report()
