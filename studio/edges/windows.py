"""객체 창 — 보기 · 할 일 · 결과 창 · 창 탭의 키 · 밖에서 고친 것 · 지워진 것 · 결과 보내기 · 되살리기 · 보기만 하는 프로젝트 (S2)."""
import json
import traceback

from kit import ACTIVE, CMD, FORM, LOG, NOTICE, OUT, PRESSED, ROWS, TABS, TITLE, VERBS, eq, example, load, make, open_file, open_obj, ready, row, submit, typed, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop, until

base, proj, config = make('lec-stwin-')
(proj / '메모.md').write_text('# 메모\n\n나라의 소비\n', encoding='utf-8')
(proj / '보고서').mkdir()
A = '나라.equion'
example(proj, A, (['est', 'eq_cp', 'CP c Y', '--method', 'ls'], ['graph', 'g1', 'Y', 'CP']))
errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = load(ctx, url, errors)
        until(page, "() => document.querySelector('.st-list .row.st-file')", 30000)

        print('[1. 보기와 할 일]')
        open_file(page, A)
        check('새 작업 파일 창은 파일을 열면 비킨다', page.evaluate(TABS) == ['나라'], page.evaluate(TABS))
        open_obj(page, 'CP')
        verbs = page.evaluate(VERBS)
        check('보기와 할 일 단추 — 폼이 열리는 것은 …', '값 표' in verbs and '지우기…' in verbs and page.evaluate(PRESSED) == ['개요'], [verbs, page.evaluate(PRESSED)])
        verb(page, '기술 통계')
        check('보기를 바꾸면 결과만 — 눌린 단추도', until(page, lambda: page.evaluate(PRESSED) == ['기술 통계'], 15000) and page.evaluate(VERBS) == verbs and page.evaluate(ACTIVE) == 'CP', page.evaluate(PRESSED))
        check('— 같은 일의 명령', '같은 일을 터미널에서' in page.evaluate(CMD), page.evaluate(CMD))
        page.locator('.st-win:not([hidden])').focus()
        page.keyboard.press('2')
        second = verbs[1]
        check('숫자 키 — 그 순번의 보기', until(page, lambda: page.evaluate(PRESSED) == [second], 15000), [second, page.evaluate(PRESSED)])
        check('보기도 출력 기록에 한 줄 (흐리게)', any('CP' in x for x in page.evaluate(LOG)) and page.locator('.st-log-row.view').count() >= 1, page.evaluate(LOG))
        verb(page, '로그로 새 시리즈')
        until(page, lambda: page.evaluate(FORM), 10000)
        submit(page)
        made = until(page, lambda: page.locator('.st-list .row.st-sec[data-sec=series]').inner_text().split()[-1] == '16', 20000)
        check('할 일을 하면 파일이 고쳐지고 목록에 새 시리즈', made, page.evaluate(NOTICE))
        check('— 시리즈를 만들면 창은 그대로, 결과에 무엇을 만들었는지', until(page, lambda: page.evaluate(ACTIVE) == 'CP' and page.locator('.st-win:not([hidden]) .eq-out h1').first.is_visible() and 'log(CP)' in page.evaluate(OUT), 8000), [page.evaluate(TABS), page.evaluate(OUT)[:80]])
        new = [x for x in page.evaluate(ROWS) if x.startswith('CP_')][0]
        open_obj(page, new)

        print('[2. 창 탭]')
        open_obj(page, 'eq_cp')
        tabs = page.evaluate(TABS)
        page.locator('.st-win:not([hidden])').focus()
        page.keyboard.press('Alt+1')
        check('Alt+1 — 첫 창', until(page, lambda: page.evaluate(ACTIVE) == tabs[0], 3000), [tabs, page.evaluate(ACTIVE)])
        page.keyboard.press('Alt+9')
        check('Alt+9 — 마지막 창', until(page, lambda: page.evaluate(ACTIVE) == tabs[-1], 3000))
        page.keyboard.press('Control+PageDown')
        check('Ctrl+PageDown — 다음 창 (돌아서 처음으로)', until(page, lambda: page.evaluate(ACTIVE) == tabs[0], 3000), page.evaluate(ACTIVE))
        page.locator('.st-tab.active [role=tab]').focus()
        page.keyboard.press('ArrowRight')
        check('탭 줄에서 → — 다음 창, 초점은 탭 줄에', until(page, lambda: page.evaluate(ACTIVE) == tabs[1] and page.evaluate("() => document.activeElement.getAttribute('role')") == 'tab', 3000), page.evaluate(ACTIVE))
        open_obj(page, 'eq_cp')
        check('열려 있는 것을 다시 열면 그 창으로', page.evaluate(TABS) == tabs, page.evaluate(TABS))
        page.locator('.st-tab', has_text='eq_cp').click(button='right')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        items = menu_items(page, sub=False)
        check('창 탭의 메뉴 — 닫기 셋 · 맡기기 · 경로 복사', len(items) == 5 and items[0].startswith('닫기') and '경로 복사' in items, items)
        page.keyboard.press('Escape')
        page.locator(f'.st-tab[title$="{new}"]').click(button='middle')
        check('가운데 누르기 — 닫는다', until(page, lambda: new not in page.evaluate(TABS), 3000))
        page.locator('.st-win:not([hidden])').focus()
        page.keyboard.press('Control+w')
        check('Ctrl+W — 지금 창을 닫고 옆 창으로 (문서 탭은 그대로)', until(page, lambda: 'eq_cp' not in page.evaluate(TABS), 3000) and page.evaluate(ACTIVE) != '' and page.evaluate('() => window.__S.tab.docs?.length !== 0'), page.evaluate(TABS))

        print('[3. 밖에서 고침 · 지움]')
        open_obj(page, 'CP')
        verb(page, '값 표')
        until(page, lambda: page.evaluate(PRESSED) == ['값 표'], 15000)
        eq(proj, A, 'meta', 'CP', '--desc', '터미널이 고친 설명')
        check('터미널이 고치면 보던 보기를 새 내용으로 — 눌러 둔 보기 그대로', until(page, lambda: '터미널이 고친 설명' in page.locator('.st-win:not([hidden]) .eq-before').inner_text(), 20000)
              and until(page, lambda: page.evaluate(PRESSED) == ['값 표'], 8000) and '다시 읽었습니다' in page.evaluate(NOTICE), [page.evaluate(PRESSED), page.evaluate(NOTICE)])
        open_obj(page, 'eq_cp')
        eq(proj, A, 'genr', 'CP = CP*1.01')
        check('자료가 바뀌면 — 창 머리와 창 탭에 낡음', until(page, lambda: page.locator('.st-win:not([hidden]) .st-win-head .eq-stale').is_visible() and page.locator('.st-tab.active.stale').count() == 1, 20000))
        ready(page)
        verb(page, '다시 추정')
        if until(page, lambda: page.evaluate(FORM), 3000):
            submit(page)
        check('— 다시 추정하면 사라진다', until(page, lambda: not page.locator('.st-win:not([hidden]) .st-win-head .eq-stale').is_visible() and page.locator('.st-tab.stale').count() == 0, 20000), page.evaluate(NOTICE))
        open_obj(page, 'g1')
        check('그래프 창 — 본문과 같은 렌더러로 그린다', until(page, "() => !!document.querySelector('.st-win:not([hidden]) .eq-out svg, .st-win:not([hidden]) .eq-out canvas')", 20000))
        eq(proj, A, 'delete', 'g1')
        check('보던 것을 터미널이 지우면 파일 전체의 창으로 — 까닭과 함께, 같은 창이 둘이 되지 않게', until(page, lambda: page.evaluate(ACTIVE) == '나라' and 'g1' in page.evaluate(NOTICE), 20000) and page.evaluate(TABS).count('나라') == 1, [page.evaluate(TABS), page.evaluate(NOTICE)])
        open_obj(page, 'CP_L')
        verb(page, '지우기')
        until(page, lambda: page.evaluate(FORM), 8000)
        submit(page)
        check('여기서 지워도 — 파일 전체의 창에 무엇을 지웠는지', until(page, lambda: page.evaluate(ACTIVE) == '나라' and 'CP_L' not in page.evaluate(TABS) and 'CP_L' in page.evaluate(OUT) and row(page, 'CP_L').count() == 0, 20000), [page.evaluate(TABS), page.evaluate(OUT)[:80]])

        print('[4. 결과 창과 보내기]')
        typed(page, 'an stats Y')
        page.keyboard.press('Enter')
        check('명령 줄로 본 결과는 결과 창에', until(page, lambda: page.evaluate(ACTIVE) == '결과' and page.locator('.st-win:not([hidden]) .eq-out table').count() > 0, 20000), page.evaluate(TABS))
        page.locator('.st-win:not([hidden]) .st-win-head [data-act=send]').click()
        menu_click(page, '새 문서로')
        expect(page, '— 경로를 묻는 창', lambda: page.locator('#lec-put-find').is_visible())
        box = page.locator('#lec-put-find')
        box.fill('보고서/소비 결과.md')
        box.press('Enter')
        DOC = proj / '보고서' / '소비 결과.md'
        expect(page, '— 새 문서가 생기고 보고서 공간에서 편집 중', lambda: DOC.exists() and page.evaluate("() => { const cm = document.querySelector('.CodeMirror')?.CodeMirror; return !!cm && cm.getValue().includes('Y') && !document.documentElement.classList.contains('space-over'); }"), ms=20000)
        check('— 저장은 사람이 — 파일에는 아직 결과가 없다', '|' not in DOC.read_text(encoding='utf-8'))
        page.keyboard.press('Control+s')
        expect(page, '— Ctrl+S 로 저장', lambda: '|' in DOC.read_text(encoding='utf-8'), ms=10000)
        page.keyboard.press('Escape')
        page.keyboard.press('F9')
        check('F9 로 돌아오면 보던 창 그대로', until(page, lambda: page.evaluate(ACTIVE) == '결과', 5000), page.evaluate(TABS))

        print('[5. 좁은 폭 · 되살리기 · 보기만]')
        open_obj(page, 'CP')
        page.set_viewport_size({'width': 820, 'height': 700})
        page.wait_for_timeout(300)
        check('좁아도 창이 옆으로 넘치지 않는다', page.evaluate("() => { const s = document.querySelector('.st-win:not([hidden])'); return s.scrollWidth <= s.clientWidth + 1 && document.documentElement.scrollWidth <= innerWidth; }"))
        page.set_viewport_size({'width': 1400, 'height': 900})
        want = [x for x in page.evaluate(TABS) if x != '결과']
        page.wait_for_timeout(900)   # 자리를 적는 것은 잠시 뒤에 한꺼번에
        until(page, lambda: any('CP' in (w.get('names') or []) for e in json.loads((config / 'config.json').read_text(encoding='utf-8')).get('projects', {}).values() for w in (e.get('studio') or {}).get('windows', [])), 5000)
        page.close()
        page = load(ctx, url, errors)
        check('다시 켜도 열어 둔 창들과 보던 창', until(page, lambda: page.evaluate(TABS) == want and page.evaluate(ACTIVE) == 'CP', 20000) and ready(page), [want, page.evaluate(TABS)])
        page.evaluate("() => { window.__S.tab.readonly = true; }")
        open_obj(page, 'Y')
        check('보기만 하는 프로젝트 — 보이지만 명령 줄이 없고 새 작업 파일도 못 만든다', page.locator('.st-dock').is_hidden() and page.locator('.st-top [data-act=new]').is_disabled())
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
