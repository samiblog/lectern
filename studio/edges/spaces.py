"""두 공간 — F9 로 바꾸기 · Shift+F9 나란히 · 폭 끌기 · 터미널 옆과 위 · 키가 덮인 문서로 새지 않기 · 프로젝트마다 · 되살리기 · 독립창 (D256)."""
import json
import time
import traceback

from kit import ACTIVE, FOCUS, SPACE, TABS, example, load, make, open_file, open_obj, ready
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base, proj, config = make('lec-stspace-')
long_doc = '# 소비 보고서\n\n요약 한 줄.\n\n' + '\n\n'.join(f'## {i}절\n\n{"글이 이어진다. " * 60}' for i in range(1, 30)) + '\n\n[작업 파일](나라.equion)\n'
(proj / '보고서.md').write_text(long_doc, encoding='utf-8')
(proj / '둘째.md').write_text('# 둘째 문서\n\n글\n', encoding='utf-8')
example(proj, '나라.equion')
other = base / '물가 분석'
other.mkdir()
(other / '물가.md').write_text('# 물가\n\n글\n', encoding='utf-8')
SRC = proj / '보고서.md'
BOX = "() => { const r = document.querySelector('#lec-space').getBoundingClientRect(); return { l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom) }; }"
rect = lambda sel: f"() => {{ const r = document.querySelector('{sel}').getBoundingClientRect(); return {{ l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom) }}; }}"
TOP = "() => Math.round(window.__S.pane.scroller.scrollTop)"
errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 900})
        page = load(ctx, url, errors, analysis=False)
        page.evaluate("() => window.__emit('open', { type: 'doc', path: '보고서.md' })")
        until(page, "() => window.__S.pane.view.innerText.includes('29절')", 15000)

        print('[1. 바꾸기 — 덮어서]')
        check('탭 막대 왼쪽에 보고서 · 분석 · 나란히', page.locator('#lec-spaces button').count() == 3 and page.evaluate(SPACE) == [False, False] and page.locator('#lec-space').is_hidden())
        page.locator('#lec-content').focus()
        page.evaluate("() => { window.__S.pane.scroller.scrollTop = 3000; }")
        page.wait_for_timeout(200)
        top = page.evaluate(TOP)
        page.keyboard.press('F9')
        check('F9 — 분석 공간이 보고서 공간을 덮는다', until(page, lambda: page.evaluate(SPACE) == [True, False], 3000) and page.locator('#lec-space').is_visible())
        side, box = page.evaluate(rect('#lec-sidebar')), page.evaluate(BOX)
        check('— 사이드바까지, 빈틈 없이', box['l'] <= side['l'] and box['r'] >= 1499 and box['b'] >= side['b'] - 1, [side, box])
        check('— 덮인 것에는 초점이 가지 않는다 (inert)', page.evaluate("() => ['#lec-sidebar', '#lec-panes', '#lec-toc'].every((s) => document.querySelector(s).inert)"))
        check('— 스위치의 분석이 눌린 모양', page.locator('#lec-spaces [data-space=ext]').get_attribute('aria-pressed') == 'true')
        until(page, "() => document.querySelector('.st-list .row.st-file')", 30000)
        open_file(page, '나라.equion')
        page.keyboard.press('F9')
        check('F9 — 돌아오면 읽던 자리 그대로', until(page, lambda: page.evaluate(SPACE) == [False, False], 3000) and abs(page.evaluate(TOP) - top) <= 2, [top, page.evaluate(TOP)])

        print('[2. 키가 새지 않는다]')
        page.keyboard.press('F9')
        page.locator('.st-win:not([hidden])').focus()
        before = SRC.read_bytes()
        for key in ('m', 'e', 'Delete', 'Control+e', 'Control+z', 'Alt+ArrowDown', 'Enter', 'Control+m'):
            page.keyboard.press(key)
        page.wait_for_timeout(500)
        check('분석 공간에서 친 키가 덮인 문서를 고치지 않는다', SRC.read_bytes() == before and page.locator('.CodeMirror').count() == 0 and page.evaluate(SPACE) == [True, False])
        page.locator('.st-win:not([hidden])').focus()
        page.keyboard.press('Control+b')
        check('Ctrl+B — 작업 파일 창을 접는다 (사이드바가 아니라)', until(page, lambda: page.locator('.st-files').is_hidden() and page.locator('.st-strip').is_visible(), 3000))
        page.click('.st-strip')
        check('— 세로 띠를 누르면 펼친다', page.locator('.st-files').is_visible())
        page.keyboard.press('Control+p')
        check('Ctrl+P — 문서 열기 창은 뜬다', until(page, "() => !document.querySelector('.overlay:not([hidden])')?.hidden && !!document.querySelector('.overlay:not([hidden])')", 3000))
        page.keyboard.type('둘째')
        page.wait_for_timeout(400)
        page.keyboard.press('Enter')
        check('— 문서를 열면 보고서 공간으로', until(page, lambda: page.evaluate(SPACE) == [False, False] and page.evaluate("() => window.__S.pane.view.innerText.includes('둘째 문서')"), 10000))
        page.evaluate("() => window.__emit('open', { type: 'doc', path: '보고서.md' })")
        until(page, "() => window.__S.pane.view.innerText.includes('29절')", 15000)
        page.locator('#lec-view a, .pane a', has_text='작업 파일').last.click()
        check('문서 속 .equion 링크 — 분석 공간에서 그 파일이 열린다', until(page, lambda: page.evaluate(SPACE) == [True, False] and page.evaluate(ACTIVE) == '나라', 10000) and page.evaluate(TABS) == ['나라'], page.evaluate(TABS))

        print('[3. 나란히]')
        page.locator('.st-win:not([hidden])').focus()
        page.keyboard.press('Shift+F9')
        check('Shift+F9 — 왼쪽 문서, 오른쪽 분석', until(page, lambda: page.evaluate(SPACE) == [False, True], 3000))
        panes, box = page.evaluate(rect('#lec-panes')), page.evaluate(BOX)
        check('— 겹치지 않고 양쪽 다 보인다', panes['r'] <= box['l'] + 1 and panes['r'] - panes['l'] >= 380 and box['r'] - box['l'] >= 380 and box['t'] <= panes['t'] + 1, [panes, box])
        check('— 작업 파일 창은 접어 두고, 목차도 감춘다', page.locator('.st-files').is_hidden() and page.locator('#lec-toc').is_hidden())
        check('— 문서는 다시 읽고 고칠 수 있다', page.evaluate("() => !document.querySelector('#lec-panes').inert"))
        h = page.evaluate(rect('#lec-space-resizer'))
        page.mouse.move((h['l'] + h['r']) / 2, 400)
        page.mouse.down()
        page.mouse.move((h['l'] + h['r']) / 2 - 150, 400, steps=5)
        page.mouse.up()
        wide = page.evaluate(BOX)
        check('경계를 끌면 폭이 바뀐다', wide['l'] <= box['l'] - 120, [box, wide])
        page.locator('.st-win:not([hidden])').focus()
        page.keyboard.press('F9')
        check('F9 — 나란히면 초점만 문서로', until(page, "() => document.querySelector('#lec-panes').contains(document.activeElement) || document.activeElement.id === 'lec-content'", 3000) and page.evaluate(SPACE) == [False, True], page.evaluate(FOCUS))
        page.keyboard.press('F9')
        check('— 한 번 더면 분석으로', until(page, "() => document.querySelector('#lec-space').contains(document.activeElement)", 3000), page.evaluate(FOCUS))
        page.set_viewport_size({'width': 1000, 'height': 800})
        check('창이 좁아지면 나란히 대신 하나만', until(page, lambda: page.evaluate(SPACE)[1] is False, 3000) and page.evaluate("() => document.documentElement.scrollWidth <= innerWidth"), page.evaluate(SPACE))
        page.set_viewport_size({'width': 1500, 'height': 900})
        check('— 넓어지면 다시 나란히', until(page, lambda: page.evaluate(SPACE) == [False, True], 3000), page.evaluate(SPACE))
        page.keyboard.press('Shift+F9')
        check('Shift+F9 — 끄면 초점이 있던 분석이 남는다', until(page, lambda: page.evaluate(SPACE) == [True, False], 3000), page.evaluate(SPACE))

        print('[4. 터미널과 함께]')
        page.evaluate("() => { document.documentElement.classList.contains('term-on') || document.querySelector('#lec-tabbar [data-act=term], #lec-btn-term, #lec-term-btn')?.click(); }")
        if not until(page, "() => document.documentElement.classList.contains('term-on')", 4000):
            page.keyboard.press('Control+Backquote')
        on = until(page, "() => document.documentElement.classList.contains('term-on')", 4000)
        t = page.evaluate(rect('#lec-term'))
        check('오른쪽 터미널을 가리지 않는다', on and until(page, lambda: page.evaluate(BOX)['r'] <= page.evaluate(rect('#lec-term'))['l'] + 1, 3000), [page.evaluate(BOX), t])
        page.evaluate("() => { window.__S.config.term_place = 'bottom'; window.__emit('term-place'); document.documentElement.classList.add('term-bottom'); window.dispatchEvent(new Event('resize')); }")
        page.wait_for_timeout(500)
        t = page.evaluate(rect('#lec-term'))
        check('아래 터미널이면 그 위까지', page.evaluate(BOX)['b'] <= t['t'] + 1 or page.evaluate(BOX)['r'] <= t['l'] + 1, [page.evaluate(BOX), t])
        page.locator('.st-win:not([hidden])').focus()
        seen = []
        for _ in range(8):
            page.keyboard.press('F6')
            page.wait_for_timeout(120)
            seen.append(page.evaluate("() => ['.st-files', '.st-windows', '.st-output', '.st-dock', '#lec-term'].find((s) => document.querySelector(s)?.contains(document.activeElement)) || document.activeElement.id || document.activeElement.className"))
        check('F6 — 작업 파일 · 창 · 출력 기록 · 명령 줄 · 터미널을 한 바퀴, 덮인 문서에는 들르지 않는다', {'.st-files', '.st-windows', '.st-output', '.st-dock', '#lec-term'} <= set(seen) and not {'lec-content', 'lec-tree'} & set(seen), seen)

        print('[5. 다른 단추 · 프로젝트마다 · 되살리기]')
        page.evaluate("() => window.__emit('activity')")
        check("'한 일' 같은 보고서 공간의 화면을 부르면 그쪽으로", until(page, lambda: page.evaluate(SPACE) == [False, False], 5000))
        page.keyboard.press('F9')
        until(page, lambda: page.evaluate(SPACE) == [True, False], 3000)
        page.evaluate("(p) => import('/static/js/tabs.js').then((m) => m.openFolder(p))", str(other))
        check('새로 연 프로젝트는 보고서 공간부터', until(page, lambda: page.evaluate("() => window.__S.tab.name") == '물가 분석' and page.evaluate(SPACE) == [False, False], 10000), page.evaluate("() => window.__S.tab.name"))
        page.locator('.lec-tab', has_text='경제 자료').click()
        check('— 돌아오면 그 프로젝트의 분석 공간 그대로', until(page, lambda: page.evaluate(SPACE) == [True, False] and page.evaluate(ACTIVE) == '나라', 10000), page.evaluate(SPACE))
        until(page, lambda: any((e.get('studio') or {}).get('space') == 'ext' for e in json.loads((config / 'config.json').read_text(encoding='utf-8')).get('projects', {}).values()), 5000)
        page.close()
        page = load(ctx, url, errors, analysis=False)
        check('다시 켜도 그 프로젝트는 분석 공간으로, 열어 둔 창과 함께', until(page, lambda: page.evaluate(SPACE) == [True, False] and page.evaluate(ACTIVE) == '나라', 20000), [page.evaluate(SPACE), page.evaluate(TABS)])

        page.locator('.lec-tab', has_text='경제 자료').click()
        page.wait_for_timeout(300)
        check('지금 프로젝트의 탭을 다시 눌러도 분석 공간에 남는다', page.evaluate(SPACE) == [True, False])

        print('[6. 독립창 · 폴더가 없을 때]')
        solo = ctx.new_page()
        solo.on('pageerror', lambda e: errors.append('독립창: ' + str(e)[:300]))
        solo.goto(url + '?solo=' + page.evaluate('() => window.__S.tab.id') + '&w=edgesolo&type=doc&path=둘째.md')
        solo.wait_for_function("() => document.body.innerText.includes('둘째 문서')", timeout=20000)
        check('독립창에는 공간 스위치가 없다', solo.locator('#lec-spaces').count() == 0 and solo.locator('#lec-space').count() == 0)
        solo.close()
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
