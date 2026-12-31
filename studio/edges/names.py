"""작업 파일 창의 변수들 (S11) — 이름판: 여러 열 · 만든 것 아래 · 가리킨 것의 설명 · 옆 칸과 위아래 줄로 가는 키 · 보는 법과 차례 · 기억. 목록의 나머지는 files."""
import traceback

from kit import FILES, FOCUS, MENU, PICKED, ROWS, SECS, SPACE, eq, example, hook, load, make, open_file, ready, row, wide
from playwright.sync_api import sync_playwright

from harness import check, fails, menu_items, report, serve, stop, until

base, proj, config = make('lec-stnames-')
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
W, B = '세계.equion', '나라.equion'
NAMES = wide(proj, base, W)
eq(proj, W, 'est', 'eq_cp', 'KORCP c KORY', '--method', 'ls')
eq(proj, W, 'graph', 'g1', 'KORY', 'KORCP')
example(proj, B, (['est', 'eq_cp', 'CP c Y', '--method', 'ls'],))
errors = []
server = None

ABOUT = "() => { const a = document.querySelector('.st-about'); return a.hidden ? null : a.textContent; }"
GRID = "() => [...document.querySelectorAll('.st-names .row')].map((r) => { const b = r.getBoundingClientRect(); const l = r.querySelector('.label'); return { name: r.dataset.obj, x: Math.round(b.left), y: Math.round(b.top), w: b.width, h: b.height, cut: l.scrollWidth > l.clientWidth }; })"
SER = '.st-list .row.st-sec[data-sec=series]'
KEPT = "() => fetch('/api/state').then((r) => r.json()).then((s) => s.projects[0].ext)"


def lines(cells: list) -> list:
    """보이는 줄마다의 이름들"""
    out: dict[int, list] = {}
    for c in cells:
        out.setdefault(c['y'], []).append(c['name'])
    return [out[y] for y in sorted(out)]


def view(page, label: str) -> None:
    page.click(f'{SER} [data-view]')
    page.locator('#lec-menu').get_by_text(label).click()


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = load(b.new_context(viewport={'width': 1400, 'height': 900}), url, errors)
        until(page, lambda: page.locator(FILES).count() == 2, 30000)

        print('[1. 이름판]')
        check('펼친 파일이 없으면 설명 칸도 없다', page.evaluate(ABOUT) is None)
        open_file(page, W)
        secs = list(page.evaluate(SECS))
        check('만든 것(식 · 그래프)이 먼저, 변수는 맨 아래', secs[-1] == 'series' and set(secs[:-1]) == {'equation', 'graph'}, secs)
        check('변수가 많으면 접혀 있다 — 개수는 보인다', page.evaluate(SECS)['series'] is False and page.inner_text(SER).split() == ['Series', '124'], page.inner_text(SER))
        page.click(SER)
        cells = page.evaluate(GRID)
        check('124개 모두, 파일에 든 차례로', [c['name'] for c in cells] == NAMES, len(cells))
        rows = lines(cells)
        check('한 줄에 셋씩 — 줄 수가 반보다 적다', max(map(len, rows)) >= 3 and len(rows) < 62, [len(rows), max(map(len, rows))])
        check('잘린 이름이 없다', not [c['name'] for c in cells if c['cut']], [c['name'] for c in cells if c['cut']])
        check('누를 만한 크기 — 폭 36 · 높이 22 이상', min(c['w'] for c in cells) >= 36 and min(c['h'] for c in cells) >= 22, [min(c['w'] for c in cells), min(c['h'] for c in cells)])
        over = page.evaluate("() => { const l = document.querySelector('.st-list'); return l.scrollWidth > l.clientWidth; }")
        check('옆으로 넘치지 않는다', not over)
        page.evaluate("() => { document.querySelector('.st-list').scrollTop = 700; }")
        stuck = page.evaluate(f"() => document.querySelector('{SER}').getBoundingClientRect().top - document.querySelector('.st-list').getBoundingClientRect().top")
        check('내려 보는 동안 묶음 이름이 위에 붙어 있다', -1 <= stuck <= 3, stuck)
        page.click(SER)
        check('— 그대로 눌러 접으면 그 행이 보이는 자리에 남는다', page.evaluate(f"() => {{ const r = document.querySelector('{SER}').getBoundingClientRect(); const l = document.querySelector('.st-list').getBoundingClientRect(); return r.top >= l.top - 1 && r.bottom <= l.bottom + 1; }}"))
        page.click(SER)
        page.evaluate("() => { document.querySelector('.st-list').scrollTop = 0; }")

        print('[2. 가리킨 것의 설명]')
        page.locator(FILES, has_text='나라').click()
        until(page, lambda: page.locator(f'.st-names .row[data-eq="{B}"]').count() > 10, 15000)
        row(page, 'CP', B).hover()
        check('가리키면 이름 · 뜻 · 단위 · 기간', until(page, lambda: all(x in (page.evaluate(ABOUT) or '') for x in ('CP', '민간소비', '단위', '~')), 3000), page.evaluate(ABOUT))
        row(page, 'Y', B).click()
        page.mouse.move(900, 500)
        check('떠나면 고른 것의 설명', until(page, lambda: (page.evaluate(ABOUT) or '').startswith('Y '), 3000), page.evaluate(ABOUT))
        row(page, 'I', B).click(modifiers=['Control'])
        page.mouse.move(900, 500)
        check('여럿이면 개수와 이름 — 고른 차례로', until(page, lambda: page.evaluate(ABOUT) == '2개 고름 Y · I', 3000), page.evaluate(ABOUT))
        page.locator(FILES, has_text='나라').click()
        page.mouse.move(900, 500)
        check('파일이면 주기와 기간', until(page, lambda: '분기' in (page.evaluate(ABOUT) or ''), 3000) and B not in page.evaluate(ABOUT), page.evaluate(ABOUT))
        size = "() => document.querySelector('.st-about').offsetHeight"
        tall = page.evaluate(size)
        row(page, 'eq_cp', B).hover()
        check('칸의 높이는 그대로 — 목록이 흔들리지 않는다', page.evaluate(size) == tall and 40 <= tall <= 56, tall)
        page.locator(FILES, has_text='나라').locator('[data-toggle]').click()

        print('[3. 키 — 옆 칸과 위아래 줄]')
        cells = page.evaluate(GRID)
        rows = lines(cells)
        at = {c['name']: c for c in cells}
        page.locator(SER).focus()
        page.keyboard.press('ArrowDown')
        check('묶음에서 ↓ — 첫 칸', page.evaluate(FOCUS) == NAMES[0], page.evaluate(FOCUS))
        path = [NAMES[0]]
        for _ in range(len(rows) - 1):
            page.keyboard.press('ArrowDown')
            path.append(page.evaluate(FOCUS))
        check('↓ — 한 번에 한 줄, 끝줄까지', all(x in r for x, r in zip(path, rows)), [x for x, r in zip(path, rows) if x not in r][:4])
        page.keyboard.press('ArrowDown')
        check('끝줄에서 ↓ — 이름판 밖이 없으면 그대로', page.evaluate(FOCUS) == path[-1], page.evaluate(FOCUS))
        for _ in range(len(rows) - 1):
            page.keyboard.press('ArrowUp')
        check('↑ — 도로 첫 줄로', page.evaluate(FOCUS) in rows[0], page.evaluate(FOCUS))
        row(page, rows[0][0]).click()
        seen = [rows[0][0]]
        for _ in range(12):
            page.keyboard.press('ArrowRight')
            seen.append(page.evaluate(FOCUS))
        check('→ — 옆 칸으로, 줄 끝에서는 다음 줄로', seen == NAMES[:13] and page.evaluate(PICKED) == [NAMES[12]], seen)
        page.keyboard.press('ArrowLeft')
        check('← — 앞 칸으로', page.evaluate(FOCUS) == NAMES[11], page.evaluate(FOCUS))
        row(page, rows[1][1]).click()
        page.keyboard.press('Shift+ArrowDown')
        got = page.evaluate(PICKED)
        end = page.evaluate(FOCUS)
        check('Shift+↓ — 아랫줄 같은 자리까지 사이 모두', end in rows[2] and got == NAMES[NAMES.index(rows[1][1]):NAMES.index(end) + 1], got)
        page.keyboard.press('Control+ArrowDown')
        check('Ctrl+↓ — 고른 것을 둔 채 아랫줄로', page.evaluate(PICKED) == got and page.evaluate(FOCUS) in rows[3], page.evaluate(FOCUS))
        row(page, NAMES[-1]).focus()
        page.keyboard.press('ArrowRight')
        check('끝 칸의 → 는 그대로', page.evaluate(FOCUS) == NAMES[-1])
        row(page, NAMES[0]).focus()
        page.keyboard.press('ArrowUp')
        check('첫 줄의 ↑ — 묶음의 이름', page.evaluate(FOCUS) == 'series', page.evaluate(FOCUS))
        page.locator(FILES, has_text='나라').locator('[data-toggle]').click()
        until(page, lambda: page.locator(f'.st-names .row[data-eq="{B}"]').count() > 10, 15000)
        page.locator(FILES, has_text='세계').focus()
        page.keyboard.press('ArrowUp')
        small = [c for c in page.evaluate(GRID) if c['name'] in page.evaluate(ROWS)[:17]]
        check('아래 파일에서 ↑ — 위 이름판의 끝줄로', page.evaluate("() => document.activeElement.dataset.eq") == B and page.evaluate(FOCUS) in lines([c for c in small if c['y'] < at[NAMES[0]]['y'] + 9999])[-1],
              page.evaluate(FOCUS))
        page.locator(FILES, has_text='나라').locator('[data-toggle]').click()

        print('[4. 보는 법과 차례]')
        view(page, '이름 차례로')
        cells = [c['name'] for c in page.evaluate(GRID)]
        check('이름 차례로', cells[:3] == ['BRENT', 'CHNCP', 'CHNER'] and sorted(cells) == sorted(NAMES), cells[:5])
        page.locator(SER).focus()
        page.keyboard.press('Shift+F10')
        check('Shift+F10 도 같은 메뉴 — 다섯 줄', until(page, MENU, 5000) and len(menu_items(page, sub=False)) == 5, menu_items(page, sub=False))
        page.locator('#lec-menu').get_by_text('설명과 함께').click()
        info = page.evaluate("() => [...document.querySelectorAll('.st-rows .row')].filter((r) => r.dataset.obj === 'KORY').map((r) => [r.querySelector('.label').textContent, r.querySelector('.st-info').textContent])")
        check('설명과 함께 — 한 줄에 하나', page.locator('.st-names').count() == 0 and info == [['KORY', '2010Q1~2024Q4']], info)
        left = page.evaluate("() => new Set([...document.querySelectorAll('.st-rows .row')].filter((r) => /^KOR(Y|CP|X|M2|WAGE)$/.test(r.dataset.obj)).map((r) => Math.round(r.querySelector('.st-info').getBoundingClientRect().left))).size")
        check('— 설명이 한 자리에서 시작한다', left == 1, left)
        until(page, lambda: page.evaluate(KEPT).get('info') is True, 5000)
        kept = page.evaluate(KEPT)
        check('고른 것을 기억해 둔다', kept.get('info') is True and kept.get('byName') is True and [W, 'series', True] in kept.get('folds', []), kept)
        page.reload()
        page.wait_for_selector('.st-files')
        hook(page)
        check('다시 열어도 그대로 — 펼친 묶음 · 설명 · 차례', until(page, lambda: page.evaluate(SECS).get('series') and page.locator('.st-rows .row[data-obj=KORY]').count() == 1, 30000)
              and page.evaluate("() => [...document.querySelectorAll('.st-rows .row')].map((r) => r.dataset.obj).filter((x) => /^[A-Z]/.test(x))[0]") == 'BRENT', page.evaluate(SECS))
        view(page, '이름만 촘촘히')
        view(page, '파일에 든 차례로')
        check('도로 이름판으로, 파일에 든 차례로', [c['name'] for c in page.evaluate(GRID)][:3] == NAMES[:3])

        print('[5. 거르기 · 모두 고르기]')
        page.locator('.st-filter input').fill('KORCP')
        until(page, lambda: 'KORY' not in page.evaluate(ROWS), 3000)
        check('거르면 만든 식도 함께 남는다', {'KORCP', 'eq_cp'} <= set(page.evaluate(ROWS)), page.evaluate(ROWS))
        page.locator('.st-filter input').press('Enter')
        check('Enter — 그 이름의 변수부터 (식이 위에 있어도)', page.evaluate(PICKED) == ['KORCP'], page.evaluate(PICKED))
        page.locator('.st-filter input').fill('usa')
        until(page, lambda: 'KORCP' not in page.evaluate(ROWS), 3000)
        view(page, '모두 고르기')
        check('모두 고르기 — 거른 것만', page.evaluate(PICKED) == [x for x in NAMES if x.startswith('USA')], page.evaluate(PICKED))
        row(page, 'USAY').press('Enter')
        check('— Enter 로 함께 연다', until(page, lambda: '외 13' in page.evaluate("() => document.querySelector('.st-tab.active').textContent"), 20000) and ready(page), page.evaluate("() => document.querySelector('.st-tab.active').textContent"))
        page.locator('.st-filter input').fill('')
        until(page, lambda: len(page.evaluate(GRID)) == 124, 3000)
        cut = [c['name'] for c in page.evaluate(GRID) if c['cut']]
        check('창에 연 변수의 이름도 잘리지 않는다', page.locator('.st-names .row.active').count() == 15 and not cut, cut)

        print('[6. 폭]')
        width = "(w) => { document.querySelector('.st-top').parentElement.style.setProperty('--st-files', w + 'px'); }"
        many = {}
        for w in (160, 250, 400, 560):
            page.evaluate(width, w)
            page.wait_for_timeout(150)
            got = page.evaluate(GRID)
            many[w] = max(map(len, lines(got)))
            check(f'폭 {w} — 잘린 이름이 없다', not [c['name'] for c in got if c['cut']] or w == 160, [c['name'] for c in got if c['cut']])
        check('넓히면 열이 늘고 좁히면 준다', many[160] < many[250] < many[400] < many[560], many)
        page.evaluate(width, 250)
        if not page.evaluate(SPACE)[1]:
            page.keyboard.press('Shift+F9')
        check('나란히 볼 때도', until(page, lambda: page.evaluate(SPACE)[1], 5000))

        print('[7. 영어]')
        page.evaluate("() => fetch('/api/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ language: 'en' }) })")
        page.reload()
        page.wait_for_selector('.st-files', state='attached')
        if page.locator('.st-strip').is_visible():
            page.click('.st-strip')
        until(page, lambda: page.locator(SER).count() == 1, 30000)
        page.click(f'{SER} [data-view]')
        until(page, MENU, 5000)
        check('영어 화면의 메뉴', menu_items(page, sub=False)[:4] == ['Names only', 'With descriptions', 'File order', 'By name'], menu_items(page, sub=False))
        page.keyboard.press('Escape')
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
