"""이어진 표·차트에서 할 일 (S5) — 분석에서 열기 · 하나만 보내기 · 연결 끊기 · 고치는 명령이 적힌 문서 · 옮긴 파일 · 결과물 · 편집 모드 · 보기만 하는 프로젝트."""
import re
import traceback

from kit import ACTIVE, PRESSED, SPACE, TABS, eq, example, load, make, open_obj, ready, typed, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop, until

base, proj, config = make('lec-stlinks-')
A = '분석/소비.equion'
(proj / '분석').mkdir()
example(proj, A, (['est', 'eq_c', 'dlog(CP) c dlog(Y)'], ['graph', 'g1', 'Y', 'CP']))
REPORT = proj / '보고서.md'
REPORT.write_text('# 소비 보고서\n\n소비를 본다.\n\n표 1. 있던 표\n\n| 가 |\n|---|\n| 1 |\n\n## 추정\n\n여기에 표를 넣는다.\n\n## 전망\n\n끝.\n', encoding='utf-8')
VIEW = '.st-win:not([hidden])'
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
STATUS = "() => { const b = document.querySelector('#lec-st-sent'); return b && !b.hidden ? b.textContent.trim() + (b.classList.contains('warn') ? '!' : '') : null; }"
errors = []
server = None


def read() -> str:
    return REPORT.read_text(encoding='utf-8')


def send(page, where: str, one: str = '') -> None:
    """분석 공간에서 지금 창의 결과를 보고 있는 문서로 (보고서 공간으로 바뀐다)"""
    page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
    until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
    if one:
        page.locator('#lec-menu button', has_text=one).first.hover()
        page.locator('#lec-submenu button', has_text=where).first.click()
    else:
        menu_click(page, where)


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

        print('[0. 표 둘과 차트 하나를 보내 둔다]')
        HERE = '보고 있는 문서의 현재 줄 아래에'
        page.locator('#lec-tree .row', has_text='보고서').first.click()
        until(page, "() => document.querySelector('#lec-view')?.innerText.includes('여기에 표를 넣는다')", 10000)
        follow(page, '여기에 표를')
        page.keyboard.press('F9')
        page.locator('.st-list .row.st-file').first.dblclick()
        ready(page, '소비')
        open_obj(page, 'eq_c')
        send(page, HERE)
        marks(page, ['ok', 'ok'])
        page.keyboard.press('F9')
        open_obj(page, 'g1')
        page.keyboard.press('F9')
        follow(page, '끝.')
        page.keyboard.press('F9')
        send(page, HERE)
        check('표 둘과 차트 하나', marks(page, ['ok', 'ok', 'ok']), page.evaluate(MARKS))

        print('[5. 분석에서 열기 · 연결 끊기 (우클릭)]')
        page.locator('#lec-view table').nth(1).click(button='right')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        items = menu_items(page, sub=False)
        check('표의 우클릭에 분석에서 열기 — 낡지 않았으면 다시 보내기는 없다', any(x.startswith('분석에서 열기') for x in items) and not any('다시 보내기' in x for x in items), items)
        menu_click(page, '분석에서 열기')
        check('분석 공간의 그 객체 창으로', until(page, lambda: page.evaluate(SPACE)[0] and page.evaluate(ACTIVE) == 'eq_c', 15000), [page.evaluate(SPACE), page.evaluate(ACTIVE)])
        verb(page, '진단')
        until(page, lambda: page.evaluate(PRESSED) == ['진단'], 15000)
        ready(page, 'eq_c')
        page.keyboard.press('F9')
        follow(page, '끝.')
        page.keyboard.press('F9')
        send(page, HERE, '표 1.')
        check('다른 보기의 표 하나만', until(page, lambda: 'view="an diag eq_c" item=1' in read(), 15000) and marks(page, ['ok'] * 4), [page.evaluate(MARKS), read()[-700:]])
        page.keyboard.press('F9')
        verb(page, '결과')
        until(page, lambda: page.evaluate(PRESSED) == ['결과'], 15000)
        page.keyboard.press('F9')
        page.locator('#lec-view .st-src[title*="an diag"]').click()
        menu_click(page, '분석에서 열기')
        check('그 보기가 눌린 채로', until(page, lambda: page.evaluate(PRESSED) == ['진단'], 15000), page.evaluate(PRESSED))
        typed(page, 'an granger Y CP --lags 2')
        page.keyboard.press('Enter')
        until(page, lambda: page.evaluate(ACTIVE) == '결과' and page.locator(f'{VIEW} .eq-out table').count() > 0, 20000)
        page.keyboard.press('F9')
        follow(page, '끝.')
        page.keyboard.press('F9')
        send(page, HERE)
        check('명령 줄의 결과도 이어진다 — 자료 줄에는 그 명령의 이름들', until(page, lambda: 'view="an granger Y CP --lags 2"' in read().replace('&#45;-', '--'), 15000) and '자료: 소비.equion · Y · CP · 고친 차례' in read(), re.findall(r'^자료:.*$', read(), re.M))
        page.keyboard.press('F9')
        page.locator('.st-tab', has_text='결과').click(button='middle')
        page.keyboard.press('F9')
        until(page, lambda: len(page.evaluate(MARKS)) >= 5)
        at = next(i for i, x in enumerate(re.findall(r'view="([^"]*)"', read())) if 'granger' in x)
        page.locator('#lec-view .st-src').nth(at).click()
        menu_click(page, '분석에서 열기')
        check('단추에 없는 보기는 결과 창에', until(page, lambda: page.evaluate(ACTIVE) == '결과' and page.locator(f'{VIEW} .eq-out table').count() > 0, 15000), page.evaluate(TABS))
        page.keyboard.press('F9')
        before = page.evaluate(MARKS)
        page.locator('#lec-view .st-src').nth(at).click()
        menu_click(page, '분석과의 연결 끊기')
        check('연결 끊기 — 자료 글과 표는 남는다', until(page, lambda: len(page.evaluate(MARKS)) == len(before) - 1, 10000) and '자료: 소비.equion · Y · CP · 고친 차례' in read() and 'granger' not in read().split('자료: 소비.equion · Y · CP')[1].split('\n')[0], read()[-500:])

        print('[6. 파일을 고치는 명령이 적힌 문서 · 없어진 것]')
        kept = (proj / A).read_bytes()
        good = re.search(r'<!-- equion .*?-->', read()).group(0)
        bad = [good.replace('view="show eq_c"', f'view="{v}"') for v in ('delete eq_c', 'Y = Y * 0', 'smpl all', '? est', 'show 없는것')] + [good.replace('분석/소비', '없는/자료')]
        EVIL = proj / '받은 문서.md'
        EVIL.write_text('# 받은 문서\n\n' + '\n\n'.join(f'| 가 |\n|---|\n| {i} |\n\n자료: 남의 글 {i} {x}' for i, x in enumerate(bad)) + '\n', encoding='utf-8')
        until(page, "() => [...document.querySelectorAll('#lec-tree .row')].some((r) => r.textContent.includes('받은 문서'))", 15000)
        page.locator('#lec-tree .row', has_text='받은 문서').first.click()
        check('모두 출처 없음 — 파일은 그대로', marks(page, ['gone'] * 6) and (proj / A).read_bytes() == kept, page.evaluate(MARKS))
        check("— 'delete' 의 까닭", '보기만 하는 명령이 아니' in page.locator('#lec-view .st-src').first.get_attribute('title'), page.locator('#lec-view .st-src').first.get_attribute('title'))
        moved = proj / '옮긴 분석'
        moved.mkdir()
        (proj / A).rename(moved / '소비.equion')
        page.locator('#lec-tree .row', has_text='보고서').first.click()
        check('작업 파일을 다른 폴더로 옮겨도 이름으로 찾는다', marks(page, ['ok'] * 5), page.evaluate(MARKS))
        (moved / '소비.equion').rename(proj / A)
        marks(page, ['ok'] * 5)

        print('[7. 결과물 · 편집 모드 · 보기만]')
        page.emulate_media(media='print')
        check('인쇄에서는 표시가 없다', page.evaluate("() => [...document.querySelectorAll('#lec-view .st-src')].every((m) => getComputedStyle(m).display === 'none')"))
        page.emulate_media(media='screen')
        html = page.evaluate("() => import('/static/js/mdhtml.js').then((m) => m.buildMdHtml(window.__S.pane, '보고서.md', { printCss: '' })).then((r) => r.text)")
        check('html 로 저장한 것에도 없다', html and 'st-src' not in html.split('</style>')[-1] and '자료: 소비.equion' in html, html[-300:])
        check('고른 글에 표시의 글자가 섞이지 않는다', page.evaluate("() => [...document.querySelectorAll('#lec-view .st-src')].every((m) => !m.textContent)"))
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+e')
        until(page, "() => !!document.querySelector('.CodeMirror')", 10000)
        check('편집 모드에서는 상태줄에서 빠진다', until(page, lambda: page.evaluate(STATUS) is None, 5000), page.evaluate(STATUS))
        page.keyboard.press('Control+e')
        check('— 마치면 다시', until(page, lambda: page.evaluate(STATUS) == '분석 출처 5', 15000), page.evaluate(STATUS))
        eq(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y) dlog(I)')
        until(page, lambda: 'changed' in page.evaluate(MARKS), 20000)
        page.evaluate("() => { window.__S.tab.readonly = true; }")
        page.locator('#lec-view .st-src.src-changed').first.click()
        items = menu_items(page, sub=False)
        check('보기만 하는 프로젝트 — 열기만', not any('다시 보내기 —' in x or '연결 끊기' in x for x in items) and any(x.startswith('분석에서 열기') for x in items), items)
        page.keyboard.press('Escape')
        check('화면의 오류 없음', not errors, errors)
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
report()
