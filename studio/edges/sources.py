"""보고서로 보낸 표·차트의 출처 (S5) — 자료 줄 · 낡음 · 다시 보내기 · 손으로 고친 것. 나머지는 sourcelinks."""
import re
import traceback

from kit import eq, example, load, make, open_obj, ready
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop, until

base, proj, config = make('lec-stsource-')
A = '분석/소비.equion'
(proj / '분석').mkdir()
example(proj, A, (['est', 'eq_c', 'dlog(CP) c dlog(Y)'], ['graph', 'g1', 'Y', 'CP']))
REPORT = proj / '보고서.md'
REPORT.write_text('# 소비 보고서\n\n소비를 본다.\n\n표 1. 있던 표\n\n| 가 |\n|---|\n| 1 |\n\n## 추정\n\n여기에 표를 넣는다.\n\n## 전망\n\n끝.\n', encoding='utf-8')
PLAIN = proj / '메모.md'
PLAIN.write_text('# 메모\n\n이어진 표가 없다.\n', encoding='utf-8')
VIEW = '.st-win:not([hidden])'
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
STATUS = "() => { const b = document.querySelector('#lec-st-sent'); return b && !b.hidden ? b.textContent.trim() + (b.classList.contains('warn') ? '!' : '') : null; }"
errors, asked = [], []
server = None


def read() -> str:
    return REPORT.read_text(encoding='utf-8')


def follow(page, text: str) -> None:
    """그 글이 든 문단을 현재 줄로"""
    page.locator('#lec-view p', has_text=text).first.click()


def marks(page, want: list, ms: int = 20000) -> bool:
    return until(page, lambda: page.evaluate(MARKS) == want, ms)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = load(ctx, url, errors, analysis=False)
        page.on('request', lambda r: asked.append(r.url.split('/api/')[-1]) if '/api/equion/' in r.url else None)

        print('[1. 이어진 것이 없는 문서]')
        page.locator('#lec-tree .row', has_text='메모').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('이어진 표가 없다')", 10000)
        page.wait_for_timeout(700)
        check('아무것도 묻지 않는다 — 상태줄도 그대로', not [x for x in asked if x.startswith(('equion/look', 'equion/call'))] and page.evaluate(STATUS) is None, asked)

        print('[2. 보고 있는 문서로 보내기]')
        page.locator('#lec-tree .row', has_text='보고서').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('여기에 표를 넣는다')", 10000)
        follow(page, '여기에 표를')
        page.keyboard.press('F9')
        page.locator('.st-list .row.st-file').first.dblclick()
        ready(page, '소비')
        open_obj(page, 'eq_c')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        items = menu_items(page, sub=False)
        check('보내는 자리 — 보고 있는 문서 · 새 문서, 표마다 하나만', items[0].startswith('보고 있는 문서의 현재 줄 아래에 — 보고서.md') and items[1].startswith('새 문서로') and any('표 2. 적합 통계' in x for x in items), items)
        menu_click(page, '보고 있는 문서의 현재 줄 아래에')
        check('바로 저장되고 표시가 달린다', until(page, lambda: read().count('<!-- equion path=') == 2, 15000) and marks(page, ['ok', 'ok']), [page.evaluate(MARKS), read()[-900:]])
        t = read()
        check('— 자료 줄의 글: 파일 · 객체 · 고친 차례', re.search(r'^자료: 소비\.equion · eq_c · 고친 차례 \d+ <!-- equion path="분석/소비\.equion" view="show eq_c" item=1 rev=\d+ sum=\w{8}-\w{8} -->$', t, re.M), t[-600:])
        check('— 그 절 아래, 결과의 제목은 한 단계 아래', t.index('여기에 표를') < t.index('### ') < t.index('## 전망'), t)
        check('— 캡션 번호는 문서의 것에 이어서', [m for m in re.findall(r'^표 (\d)\.', t, re.M)] == ['1', '2', '3'], re.findall(r'^표 .*$', t, re.M))
        check('— 글에는 주석이 보이지 않고 자료 줄은 작은 글', page.evaluate("() => { const v = document.querySelector('#lec-view'); return !v.innerText.includes('equion path') && [...v.querySelectorAll('p.lec-source')].filter((x) => x.textContent.startsWith('자료: 소비')).length; }") == 2)
        check('상태줄', page.evaluate(STATUS) == '분석 출처 2', page.evaluate(STATUS))
        page.keyboard.press('F9')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        menu_click(page, '새 문서로')
        until(page, lambda: page.locator('#lec-put-find').is_visible())
        page.keyboard.press('Escape')
        open_obj(page, 'g1')
        page.keyboard.press('F9')
        follow(page, '자료: 소비')
        page.keyboard.press('F9')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        menu_click(page, '보고 있는 문서의 현재 줄 아래에')
        check('자료 줄이 현재 줄이면 그 표 다음에 — 차트도 이어진다', until(page, lambda: '```vega-lite' in read(), 15000) and marks(page, ['ok', 'ok', 'ok']), [page.evaluate(MARKS), read()])
        t = read()
        check('— 표와 자료 줄 사이를 가르지 않는다, 앞서 보낸 결과와 나란한 단계', re.search(r'item=1 [^\n]*-->\n\n### g1', t), t[-1600:])

        print('[3. 분석이 바뀌면 — 낡음과 다시 보내기]')
        saved = REPORT.read_bytes()
        eq(proj, A, 'genr', 'CP = CP * 1.05')
        check('자료를 고치면 차트는 낡음, 추정하지 않은 식은 다시 계산', marks(page, ['stale', 'changed', 'stale']) and page.evaluate(STATUS) == '낡은 표·차트 3/3!', [page.evaluate(MARKS), page.evaluate(STATUS)])
        check('— 보고서는 그대로', REPORT.read_bytes() == saved)
        eq(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y) dlog(CP(-1))')
        check('다시 추정하면 표도 낡음', marks(page, ['changed', 'changed', 'changed']), page.evaluate(MARKS))
        page.locator('#lec-view .st-src').first.click()
        items = menu_items(page, sub=False)
        check('표시를 누르면 까닭과 할 일', any('다시 보내기 — 지금 값으로' in x for x in items) and any('모두 다시 보내기 (3)' in x for x in items) and any('분석에서 열기' in x for x in items), items)
        menu_click(page, '다시 보내기 — 지금 값으로')
        check('그 표만 새 값으로 — 나머지는 그대로', until(page, lambda: 'CP(-1)' in read(), 15000) and marks(page, ['ok', 'changed', 'changed']), [page.evaluate(MARKS), read()[-1800:]])
        t = read()
        check('— 캡션 번호와 나머지 글은 그대로, 고친 차례는 새것', '표 2. 계수 추정값' in t and '여기에 표를 넣는다.' in t and len(set(re.findall(r'고친 차례 (\d+)', t))) == 2, re.findall(r'^자료:.*$', t, re.M))
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+z')
        check('Ctrl+Z — 되돌리면 다시 낡음', until(page, lambda: 'CP(-1)' not in read(), 10000) and marks(page, ['changed'] * 3), page.evaluate(MARKS))
        page.locator('#lec-st-sent').click()
        menu_click(page, '낡은 것 모두 다시 보내기 (3)', exact=False)
        check('모두 다시 보내기', marks(page, ['ok'] * 3) and page.evaluate(STATUS) == '분석 출처 3', [page.evaluate(MARKS), page.evaluate(STATUS)])
        page.keyboard.press('Control+z')
        check('— 되돌리기는 한 걸음', until(page, lambda: read().encode() == saved.replace(b'\r\n', b'\n'), 10000) and marks(page, ['changed'] * 3))
        page.keyboard.press('Control+y')
        marks(page, ['ok'] * 3)

        print('[4. 손으로 고친 것]')
        t = read()
        n = re.search(r'\| R² \|[^\n]*\n\|[-| :]*\n\| ([\d.]+)', t) or re.search(r'^\| ([\d.]+) \|', t, re.M)
        REPORT.write_text(t.replace(n.group(1), '0.99', 1).replace('표 2. 계수 추정값', '표 2. 소비함수의 계수'), encoding='utf-8')
        page.wait_for_timeout(1500)
        check('분석이 그대로면 손으로 고친 표도 낡음이 아니다', marks(page, ['ok'] * 3), page.evaluate(MARKS))
        eq(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y)')
        check('다시 추정하면 표 둘만 낡음', marks(page, ['changed', 'ok', 'changed']) or marks(page, ['changed', 'changed', 'ok'], 1000), page.evaluate(MARKS))
        page.locator('#lec-st-sent').click()
        menu_click(page, '낡은 것 모두 다시 보내기 (2)')
        check('모두 — 손으로 고친 것은 두고 알린다', until(page, lambda: sorted(page.evaluate(MARKS)) == ['changed', 'ok', 'ok'], 15000) and '손으로 고친 1개는 두었습니다' in page.evaluate("() => document.querySelector('#lec-toast, .toast')?.textContent || document.body.innerText"), page.evaluate(MARKS))
        check('— 고쳐 쓴 캡션은 남는다', '표 2. 소비함수의 계수' in read() and '0.99' in read())
        page.locator('#lec-view .st-src.src-changed').click()
        menu_click(page, '손으로 고친 값을 버리고 다시 보내기')
        check('하나씩 고르면 바꾼다', marks(page, ['ok'] * 3) and '| 0.99 |' not in read(), page.evaluate(MARKS))
        check('화면의 오류 없음', not errors, errors)
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
report()
