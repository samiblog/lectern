"""0.140 사람 시나리오 넷째 — 계산을 걸어 두고 보고서를 쓰는 날 (S9). 확률적 모의처럼 오래 걸리는 일을 시키고, 그사이 다른 일을 한다.

1. 횟수를 잘못 적었다 — 40 을 적으려다 1500 을 적었다. 얼마나 왔는지 보고 그만둔 뒤, 돌려받은 줄에서 횟수만 고쳐 다시 시킨다.
2. 걸어 두고 보고서를 쓴다 — 긴 모의를 메모로 남기게 하고 보고서 공간에서 글을 고쳐 저장한다. 돌아오면 아직 도는 중이고 막대가 나아가 있다.
3. 도는 동안 다른 것을 본다 — 새 창은 앞의 계산이 끝나면 보인다고 하고, 오른쪽 메뉴는 바로 뜬다. 창 여섯을 열어도 그만두기는 듣는다. 그만두면 모두 보인다.
4. 줄을 세운다 — 하나가 도는 동안 추정을 시켜 둔다. 앞의 것을 그만두면 추정은 이어서 된다. 그 추정은 되돌릴 수 있다.
5. 화면을 다시 불러왔다 — 도는 계산의 줄이 이어지고, 거기서 그만둔다.
6. 도는 사이 Claude 도 같은 파일에서 일한다 — 보기만 하는 계산이면 바로 고치고, 파일에 남기는 계산이면 기다렸다가 이어서 한다. 파일은 온전하다.
7. 다른 프로젝트 — 거기서는 기다리지 않고 일한다. 줄은 저마다의 것만 보인다.
8. 영어 화면 — 진행과 그만두기의 말.

실제 equion(0.13 — 규약 판 3)을 띄운다 — 없으면 건너뛴다. 횟수 1500 의 모의는 1분이 넘게 걸려 점검 안에서는 끝나지 않는다. Claude 가 하는 일은 equion 명령으로 흉내 낸다."""
import json
import shutil
import threading
import time
import traceback

from kit import ACTIVE, FILES, INFO, INPUT, LINE, LOG, NOTICE, OUT, PRE, TITLE, claude, eq, example, load, make, open_file, open_obj, ready, row, typed
from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base, proj, config = make('lec-scen140d-', '전망 연구')
A = example(proj, extra=(['est', 'cons', 'dlog(CP) c dlog(Y)'], ['model', 'nara', '--add', 'cons', '--identity', 'Y = CP + I + G + X - M + SD']))
REPORT = proj / '보고서.md'
REPORT.write_text('# 소비 전망\n\n소비는 소득과 함께 움직인다.\n\n## 불확실성\n\n모의 결과를 넣을 자리.\n', encoding='utf-8')
other = base / '물가 연구'
other.mkdir()
B = example(other, '물가.equion')
(other / '메모.md').write_text('# 물가\n\n글\n', encoding='utf-8')
errors = []
server = None

ROWS = """() => [...document.querySelectorAll('.st-work:not([hidden]) .st-work-row')].map((r) => { const b = r.querySelector('progress');
  return [r.querySelector('.st-work-label').textContent, r.querySelector('.st-work-text').textContent, b.hidden ? null : b.value, r.querySelector('button').textContent]; })"""
UNDO = "() => document.querySelector('.st-top [data-act=undo]').title"
SHOWN = "() => !!window.__st().active?.shown"
LONG = 'an stochastic nara --reps 1500'


def go(page, text: str) -> None:
    typed(page, text)
    page.keyboard.press('Enter')


def moving(page, ms: int = 15000) -> bool:
    return until(page, lambda: any(r[2] is not None for r in page.evaluate(ROWS)), ms)


def idle(page, ms: int = 12000) -> bool:
    return until(page, lambda: page.evaluate(ROWS) == [], ms)


def halt(page, n: int = 0) -> None:
    page.locator('.st-work button').nth(n).click()


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = load(ctx, url, errors)
        page.set_default_timeout(8000)
        page.on('dialog', lambda d: d.accept())

        print('[1. 횟수를 잘못 적었다]')
        open_file(page, A)
        go(page, LONG)
        check('얼마나 왔는지 보인다', moving(page), page.evaluate(ROWS))
        halt(page)
        check('그만두면 친 줄을 돌려받는다', idle(page, 6000) and until(page, lambda: page.evaluate(LINE) == LONG, 4000), page.evaluate(LINE))
        page.keyboard.press('End')
        for _ in '1500':
            page.keyboard.press('Backspace')
        page.keyboard.type('40')
        page.keyboard.press('Enter')
        check('— 횟수만 고쳐 다시', until(page, lambda: page.evaluate(ACTIVE) == '결과' and '확률적 모의' in page.evaluate(OUT), 30000) and idle(page), page.evaluate(PRE))
        check('— 기록에는 끝까지 한 것만', [x for x in page.evaluate(LOG) if 'stochastic' in x] == ['an stochastic nara --reps 40'], page.evaluate(LOG))

        print('[2. 걸어 두고 보고서를 쓴다]')
        before = (proj / A).read_bytes()
        go(page, f'{LONG} --keep 띠')
        moving(page)
        at = [r[2] for r in page.evaluate(ROWS)][0]
        page.keyboard.press('F9')
        page.locator('#lec-tree .row', has_text='보고서').first.click()
        page.wait_for_selector('#lec-view h2')
        page.locator('#lec-view p', has_text='소득과 함께').click()
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view .lec-line-edit')
        page.keyboard.press('End')
        page.keyboard.type(' 전망의 폭은 모의로 본다.')
        page.keyboard.press('Enter')
        check('계산하는 동안 보고서를 고쳐 저장한다', until(page, lambda: '모의로 본다' in REPORT.read_text(encoding='utf-8'), 8000), REPORT.read_text(encoding='utf-8'))
        page.keyboard.press('Escape')
        page.keyboard.press('F9')
        check('돌아오면 막대가 나아가 있다', until(page, lambda: (page.evaluate(ROWS) or [[0, 0, 0]])[0][2] > at, 8000), [at, page.evaluate(ROWS)])

        print('[3. 도는 동안 다른 것을 본다]')
        row(page, 'CP').dblclick()
        check('새 창은 앞의 계산이 끝나면 보인다고', until(page, lambda: '끝나면 보입니다' in page.evaluate(NOTICE), 5000), page.evaluate(NOTICE))
        page.screenshot(path='ui-shots/edges/scen_140d-wait.png')
        t0 = time.time()
        row(page, 'Y').click(button='right')
        check('오른쪽 메뉴는 바로 뜬다 — 할 일은 끝난 뒤라고', until(page, lambda: page.locator('#lec-menu').is_visible(), 3000) and time.time() - t0 < 2 and '끝난 뒤에' in page.locator('#lec-menu').inner_text(), page.locator('#lec-menu').inner_text())
        page.keyboard.press('Escape')
        for n in ('I', 'G', 'X', 'M', 'SD'):
            row(page, n).dblclick()
            page.wait_for_timeout(150)
        t0 = time.time()
        halt(page)
        check('창 여섯이 기다려도 그만두기는 듣는다', idle(page, 6000) and time.time() - t0 < 4, f'{time.time() - t0:.1f}초')
        check('— 기다리던 창이 보인다', until(page, lambda: page.evaluate(TITLE) == 'SD' and page.evaluate(SHOWN) and page.evaluate(NOTICE) == '', 15000), [page.evaluate(TITLE), page.evaluate(NOTICE)])
        page.locator('.st-tab', has_text='CP').first.click()
        check('— 먼저 연 창도', until(page, lambda: page.evaluate(TITLE) == 'CP' and page.evaluate(SHOWN) and page.evaluate(NOTICE) == '', 15000), [page.evaluate(TITLE), page.evaluate(NOTICE)])
        check('— 그만둔 메모는 남지 않았다', (proj / A).read_bytes() == before)

        print('[4. 줄을 세운다]')
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page)
        page.locator(INPUT).fill('')
        open_obj(page, 'nara')
        page.locator('.st-win:not([hidden]) .eq-verbs button', has_text='확률적 모의').first.click()
        reps = page.locator('.st-win:not([hidden]) .eq-form [name="x:reps"]')
        reps.fill('1500')
        page.wait_for_timeout(500)
        page.locator('.st-win:not([hidden]) .eq-form [type=submit]').click()
        moving(page)
        go(page, 'est inv dlog(I) c dlog(Y)')
        check('뒤에 시킨 추정은 기다린다', until(page, lambda: len(page.evaluate(ROWS)) == 2 and '기다리는 중' in page.evaluate(ROWS)[1][1], 6000), page.evaluate(ROWS))
        halt(page, 0)
        check('앞의 것을 그만두면 추정이 이어서 된다', until(page, lambda: page.evaluate(TITLE) == 'inv', 15000) and idle(page), page.evaluate(LOG)[-2:])
        page.locator('.st-tab', has_text='nara').first.click()
        ready(page, 'nara')
        check('— 폼의 창에는 적은 횟수가 그대로, 다시 시킬 수 있다', until(page, lambda: reps.count() == 1 and reps.input_value() == '1500' and page.locator('.st-win:not([hidden]) .eq-form [type=submit]').is_enabled(), 8000), page.evaluate(INFO))
        check('— 그 추정은 되돌릴 수 있다', until(page, lambda: 'est inv' in page.evaluate(UNDO), 6000), page.evaluate(UNDO))

        print('[5. 화면을 다시 불러왔다]')
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page)
        go(page, LONG)
        moving(page)
        page.wait_for_timeout(900)
        page.close()
        page = load(ctx, url, errors)
        page.set_default_timeout(8000)
        check('도는 계산의 줄이 이어진다', until(page, lambda: [r[0] for r in page.evaluate(ROWS)] == ['앞서 시킨 계산'], 10000) and moving(page), page.evaluate(ROWS))
        halt(page)
        check('— 거기서 그만둔다', idle(page, 6000), page.evaluate(ROWS))
        check('— 창이 다시 보인다', ready(page) and until(page, lambda: page.evaluate(SHOWN), 12000), page.evaluate(NOTICE))

        print('[6. 도는 사이 Claude 가 파일을 고쳤다]')
        page.locator('.st-tab', has_text='소비').first.click()
        ready(page)
        go(page, LONG)
        moving(page)
        claude(proj, A, 'est', 'gy', 'dlog(G) c dlog(Y)')
        check('보기만 하는 계산이 도는 동안 Claude 가 고친다', bool(page.evaluate(ROWS)) and 'gy' in (proj / A).read_text(encoding='utf-8'), page.evaluate(ROWS))
        halt(page)
        check('— 그만두면 Claude 가 한 일이 보인다', idle(page, 6000) and until(page, lambda: any('est gy' in x for x in page.evaluate(LOG)) and row(page, 'gy').count() == 1, 15000), page.evaluate(LOG)[-2:])
        page.locator(INPUT).fill('')
        go(page, f'{LONG} --keep 띠')
        moving(page)
        late = threading.Thread(target=claude, args=(proj, A, 'est', 'gm', 'dlog(M) c dlog(Y)'))
        late.start()
        page.wait_for_timeout(3000)
        halt(page)
        idle(page, 6000)
        late.join(35)
        check('파일에 남기는 계산이면 Claude 가 기다렸다가 — 그만둔 뒤 이어서 한다', until(page, lambda: row(page, 'gm').count() == 1, 15000), page.evaluate(LOG)[-2:])
        check('— 파일은 온전하다', all(x in eq(proj, A, 'show') for x in ('gy', 'gm')) and '띠' not in eq(proj, A, 'show'), eq(proj, A, 'show')[-300:])

        print('[7. 다른 프로젝트]')
        page.locator(INPUT).fill('')
        go(page, LONG)
        moving(page)
        page.evaluate("async (p) => { const m = await import('/static/js/tabs.js'); await m.openFolder(p); }", str(other))
        until(page, lambda: page.evaluate('() => window.__S.tab.name') == '물가 연구', 10000)
        if page.evaluate("() => !document.documentElement.classList.contains('space-over')"):
            page.keyboard.press('F9')
        page.wait_for_selector(FILES)
        check('거기서는 줄이 없다', page.evaluate(ROWS) == [], page.evaluate(ROWS))
        open_file(page, B)
        t0 = time.time()
        go(page, 'an stats CPI')
        check('— 기다리지 않고 일한다', until(page, lambda: page.evaluate(ACTIVE) == '결과', 12000) and time.time() - t0 < 6, f'{time.time() - t0:.1f}초')
        page.locator('.lec-tab', has_text='전망 연구').first.click()
        check('돌아오면 그 계산은 그대로 돈다', moving(page) and page.evaluate(ROWS)[0][0] == LONG, page.evaluate(ROWS))
        halt(page)
        idle(page)

        print('[8. 영어 화면]')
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
        open_file(page, A)
        go(page, LONG)
        check('영어로 — 그만두기', moving(page) and page.evaluate(ROWS)[0][3] == 'Cancel', page.evaluate(ROWS))
        halt(page)
        check('— 그만두었다고', idle(page, 6000) and until(page, lambda: 'Stopped' in page.evaluate(PRE), 4000), page.evaluate(PRE))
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
