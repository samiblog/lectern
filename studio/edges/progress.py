"""진행과 멈춤의 화면 점검 (S9): 하는 일의 줄 · 얼마나 왔는지 · 그만두기 · 줄 서 있는 일 · 창과 파일을 옮겨도 · 폼에서 · 파일은 그대로 · 이어서 바로.

실제 equion(0.13 — 규약 판 3)을 띄운다 — 없으면 건너뛴다. 오래 걸리는 일은 확률적 모의(횟수를 크게)."""
import shutil
import time
import traceback

from kit import ACTIVE, FILES, INFO, INPUT, LINE, LOG, PRE, STOP, example, load, make, open_file, open_obj, ready, submit, typed, verb
from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base, proj, config = make('lec-progress-')
A = example(proj, extra=(['est', 'cons', 'dlog(CP) c dlog(Y)'], ['model', 'nara', '--add', 'cons', '--identity', 'Y = CP + I + G + X - M + SD']))
B = example(proj, '다른.equion')
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
errors = []
server = None

ROWS = """() => [...document.querySelectorAll('.st-work:not([hidden]) .st-work-row')].map((r) => { const b = r.querySelector('progress');
  return [r.querySelector('.st-work-label').textContent, r.querySelector('.st-work-text').textContent, b.hidden ? null : b.value, r.querySelector('.st-work-count').textContent]; })"""
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t.hidden ? '' : t.textContent; }"
WORKER = "() => fetch('/api/equion/status').then(() => 1)"
LONG = 'an stochastic nara --reps 1500'   # 한 번에 0.05초쯤 — 1분 넘게 걸리므로 점검 안에서는 끝나지 않는다


def one(page):
    """하는 일의 첫 줄 — 진행이 보일 때"""
    rows = page.evaluate(ROWS)
    return rows[0] if rows else None


def moving(page, ms: int = 15000) -> bool:
    """막대가 나와 움직일 때까지"""
    return until(page, lambda: (one(page) or [0, 0, None])[2] is not None, ms)


def halt(page, n: int = 0) -> None:
    page.locator('.st-work button').nth(n).click()


def idle(page, ms: int = 12000) -> bool:
    return until(page, lambda: page.evaluate(ROWS) == [], ms)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = load(ctx, url, errors)
        page.set_default_timeout(6000)

        print('[1. 하는 일의 줄]')
        open_file(page, B)
        open_file(page, A)
        check('하는 일이 없으면 줄도 없다', page.evaluate(ROWS) == [])
        page.evaluate("() => { window.__rows = 0; new MutationObserver(() => { window.__rows += document.querySelectorAll('.st-work-row').length; }).observe(document.querySelector('.st-work'), { childList: true }); }")
        typed(page, 'an stats Y')
        page.keyboard.press('Enter')
        until(page, lambda: not page.evaluate(LINE), 10000) and ready(page)
        check('짧은 일은 나오지 않는다', page.evaluate('() => window.__rows') == 0)
        kept = (proj / A).read_bytes()
        typed(page, LONG)
        page.keyboard.press('Enter')
        check('긴 일은 친 줄과 함께 나온다', until(page, lambda: bool(one(page)), 6000) and one(page)[0] == LONG, page.evaluate(ROWS))
        check('— 무엇을 얼마나', moving(page) and '모의' in one(page)[1] and '/' in one(page)[3], one(page))
        first = one(page)[2]
        check('— 막대가 나아간다', until(page, lambda: (one(page) or [0, 0, 0])[2] > first, 8000), [first, one(page)])
        check('— 지난 시간', until(page, lambda: '초' in (one(page) or ['', '', 0, ''])[3], 6000), one(page))

        print('[2. 창과 파일을 옮겨도]')
        page.locator('.st-tab', has_text='다른').first.click()
        until(page, lambda: page.evaluate(ACTIVE) == '다른', 4000)
        check('다른 파일의 창에서도 보인다', moving(page) and one(page)[0] == LONG, page.evaluate(ROWS))
        page.keyboard.press('F9')
        page.wait_for_timeout(400)
        page.keyboard.press('F9')
        check('보고서 공간에 다녀와도', until(page, lambda: bool(one(page)), 3000), page.evaluate(ROWS))

        print('[3. 줄 서 있는 일]')
        typed(page, 'show Y')
        page.keyboard.press('Enter')
        check('그사이 시킨 일은 기다린다고 한다', until(page, lambda: len(page.evaluate(ROWS)) == 2 and '기다리는 중' in page.evaluate(ROWS)[1][1], 6000), page.evaluate(ROWS))
        halt(page, 1)
        check('— 그 일만 뺀다. 앞의 일은 그대로', until(page, lambda: len(page.evaluate(ROWS)) == 1, 5000) and one(page)[0] == LONG and one(page)[1] != '그만두는 중…', page.evaluate(ROWS))
        check('— 친 줄은 돌려준다', until(page, lambda: page.evaluate(LINE) == 'show Y', 4000), page.evaluate(LINE))

        print('[4. 그만두기]')
        t0 = time.time()
        halt(page)
        check('그만두면 곧 끝난다', idle(page, 6000) and time.time() - t0 < 4, f'{time.time() - t0:.1f}초')
        check('— 파일은 그대로', (proj / A).read_bytes() == kept)
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page)
        t0 = time.time()
        typed(page, 'show CP')
        page.keyboard.press('Enter')
        until(page, lambda: any('show CP' in x for x in page.evaluate(LOG)), 10000)
        check('— 이어서 시킨 일이 바로 된다 (작업 프로세스가 그대로)', time.time() - t0 < 4, f'{time.time() - t0:.1f}초')
        typed(page, f'{LONG} --keep 띠')
        page.keyboard.press('Enter')
        check('파일을 고치는 긴 일도', moving(page))
        page.locator(STOP).click()
        check('— 명령 줄의 단추로 그만둔다', idle(page, 6000) and until(page, lambda: page.evaluate(LINE) == f'{LONG} --keep 띠', 4000), page.evaluate(LINE))
        check('— 까닭이 아니라 그만두었다고', '그만두었습니다' in page.evaluate(PRE), page.evaluate(PRE))
        check('— 파일은 그대로다', (proj / A).read_bytes() == kept and not list(proj.glob('*.tmp*')), [x.name for x in proj.iterdir()])

        print('[5. 폼에서]')
        page.locator(INPUT).fill('')
        open_obj(page, 'nara', path=A)
        verb(page, '확률적 모의')
        F = '.st-win:not([hidden]) .eq-form'
        until(page, lambda: page.locator(f'{F} [name="x:reps"]').count() == 1, 8000)
        if page.locator(f'{F} [name="x:reps"]').is_hidden():
            page.locator(f'{F} details summary').first.click()
        page.locator(f'{F} [name="x:reps"]').fill('1500')
        page.wait_for_timeout(500)
        submit(page)
        check('폼에서 시킨 일도 그 줄에 — 객체와 할 일의 이름으로', moving(page) and one(page)[0] == 'nara — 분석', page.evaluate(ROWS))
        page.screenshot(path='ui-shots/edges/progress-work.png')
        page.locator(f'{F} [data-act=stop]').click()
        check('— 폼의 그만두기', idle(page, 6000) and until(page, lambda: '그만두었습니다' in page.evaluate(INFO), 4000), page.evaluate(INFO))
        check('— 적은 것은 남고 다시 누를 수 있다', page.locator(f'{F} [name="x:reps"]').input_value() == '1500' and page.locator(f'{F} [type=submit]').is_enabled())
        page.locator(f'{F} [name="x:reps"]').fill('40')
        page.wait_for_timeout(500)
        submit(page)
        check('횟수를 줄이면 끝까지 — 결과가 나온다', until(page, lambda: '확률적 모의' in page.locator('.st-win:not([hidden]) .eq-out').inner_text(), 30000) and idle(page), page.evaluate(ACTIVE))
        check('— 파일은 여전히 그대로 (보기만 한 일)', (proj / A).read_bytes() == kept)

        page.close()
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
    shutil.rmtree(base, ignore_errors=True)
report()
