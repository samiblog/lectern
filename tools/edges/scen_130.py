"""0.130.0 사람 시나리오 — 노트북 창(1366×700)에서 보고서를 다듬고 발표 자료를 짜는 하루, 우클릭으로만 (우클릭 메뉴 정리 D248).

1. 보고서를 연다. 문단 우클릭 — 열두 줄 안쪽이고 창 안에 다 보인다, 맨 위는 '여기서 편집 F2', 단축키는 이름과 같은 줄 오른쪽.
   머리말이 제자리 이름: 캡션 · 자료·주 줄 · 강조글 · 박스글 · 각주, 표는 캡션으로.
2. 문단을 '여기서 편집' 으로 고쳐 저장한다.
3. 문단을 'Claude로 보내기' — 터미널에 '@경로 N행' 이 간다. 복사 옆의 '터미널' 단추는 없다.
4. 표 우클릭 — '아래에 행 더하기' 로 행 하나, '표 고치기 ▸' 를 키로 열어 (→ · ↓ · Enter) '이 열 가운데 맞춤'.
5. 낱말을 골라 우클릭 — 서식 · 형광펜 · 글자색이 한 줄에 칸 여럿. ← · → 로 칸을 옮겨 형광펜 초록. 다른 근거함은 '더 보기' 안에.
6. 두 문단을 '이 줄 바꾸기…' 창에서 '박스글로 묶기' — 문단 통째로 박스글. 탭 막대 'AI 요청' 의 '대화를 박스글로 요청'.
7. 제목 우클릭 '이 절 하이라이트' — 툴바 버튼의 이름도 '절 하이라이트'. 슬라이드는 '장 하이라이트' 그대로.
8. Shift+F10 으로 메뉴를 열고 키로 '더 보기 ▸' — → 로 펼치고 Esc 는 하위 메뉴만, 한 번 더 Esc 로 메뉴를 닫는다.
9. 문서 빈 곳 — '내보내기 ▸' 에 PDF · 인쇄, 다듬기 점검은 없고 'AI 요청' 에 있다.
10. 발표 자료를 연다 — 장 위 우클릭의 첫 줄이 '새 장…'. '앞에 새 장…' 으로 맨 앞에 넣었다가 Ctrl+Z.
11. 장과 장 사이를 우클릭 '여기에 새 장…' — 그 자리에 들어간다. 맨 아래는 '맨 끝에 새 장…'.
12. 오른쪽 '슬라이드' 목록을 우클릭 — '이 장 ▸' 의 '장 복제'.
13. 장 모아 보기에서 우클릭 '새 장…' — 템플릿 창이 모아 보기 위에 뜨고, 넣은 장이 골라진다. 템플릿 창의 Esc 는 그 창만,
    메뉴의 Esc 는 메뉴만 닫는다 (모아 보기는 그대로). Ctrl+M · '새 장' 단추도.
14. 장의 '{AI} 에게 이 장을 ▸' — '이 장 다듬기' 요청 글이 터미널로.
15. 사이드바 문서 행 — '새 창에서 열기' 하나 (지금 탭에서 열기는 없다), 'Lectern 슬라이드로 바꾸기 요청' 은 아래쪽.
    프로젝트 탭 — '개요' · '모아 보기'. '폴더' 묶음 — '파일 복사'.
16. 영어 화면 — 'Send to Claude' · 'More' · 'Format' · 'Section focus' · 'This slide'.
17. 원격 모드(터미널 꺼짐) — 보내기 줄은 빠지고 '더 보기' 는 남는다, 집 PC 의 일(외부 편집기 · 탐색기)은 더 보기에서도 빠진다."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, check, fails, menu_items, menu_pick, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen130-'))
proj = base / '연구'
proj.mkdir(parents=True)
REPORT = proj / '보고서.md'
REPORT.write_text('''# 시장 보고서

첫 문단입니다. 매출이 늘었습니다.

## 1. 개요

둘째 문단입니다.
이어지는 줄입니다.

셋째 문단입니다.

표 1. 매출

| 연도 | 매출 |
|---|---|
| 2024 | 10 |
| 2025 | 12 |

자료: 회사 (2025)

> [!NOTE]
> 참고 강조글입니다.

<!-- box -->
**박스 1. 정리**

박스 안 글입니다.
<!-- /box -->

각주가 있는 문장입니다[^1].

[^1]: 각주 글.

## 2. 결론

끝 문단입니다.
''', encoding='utf-8', newline='\n')
DECK = proj / '발표.md'
DECK.write_text('---\nmarp: true\n---\n\n# 표지\n\n부제\n\n---\n\n## 글 장\n\n- 첫째 요점\n- 둘째 요점\n\n---\n\n## 끝 장\n\n고맙습니다\n', encoding='utf-8', newline='\n')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko'}), encoding='utf-8')
server, url, port = serve(proj, config)
others = []
extra = []
OPEN = "(path) => import('/static/js/store.js').then(({ emit }) => emit('open', { type: 'doc', path, force: true }))"
CAPTURE = "() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })"
MENU_BOX = """() => { const m = document.querySelector('#lec-menu'); if (m.hidden) return null; const r = m.getBoundingClientRect();
  return { top: r.top, bottom: r.bottom, scroll: m.scrollHeight > m.clientHeight + 2, n: m.querySelectorAll('button[data-i]:not(.menu-chip)').length + m.querySelectorAll('.menu-chips').length,
    heads: [...m.querySelectorAll('.menu-head')].map((h) => h.textContent.trim()),
    first: m.querySelector('button[data-i] > span')?.textContent.trim(),
    oneLine: [...m.querySelectorAll('button[data-i]')].every((b) => b.getBoundingClientRect().height < 40) }; }"""
GALLERY = '#lec-gallery-list .lec-tpl'
src = lambda: REPORT.read_text(encoding='utf-8')
deck = lambda: DECK.read_text(encoding='utf-8')


def hide(page):
    page.evaluate("() => import('/static/js/ui.js').then((m) => m.hideMenu())")
    page.wait_for_timeout(100)


def right(page, loc, x=None, y=None):
    loc.scroll_into_view_if_needed()
    box = loc.bounding_box()
    page.mouse.click(box['x'] + (x if x is not None else min(20, box['width'] / 2)), box['y'] + (y if y is not None else box['height'] / 2), button='right')
    until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
    return page.evaluate(MENU_BOX)


def run():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1366, 'height': 700})
        page.on('pageerror', lambda e: extra.append(str(e)[:200]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row')
        page.evaluate(CAPTURE)
        page.evaluate(OPEN, '보고서.md')
        page.wait_for_selector('#lec-view h1', timeout=10000)
        page.wait_for_timeout(800)
        v = page.locator('#lec-view')

        print('[1. 문단 우클릭 — 열두 줄 안쪽, 창 안에, 머리말]')
        m = right(page, v.locator('p', has_text='첫 문단'), x=200)
        check('문단 메뉴는 열두 줄 안쪽이고 내리지 않고 다 보인다', m and m['n'] <= 12 and not m['scroll'] and m['top'] >= 0 and m['bottom'] <= 700, m)
        check("맨 위는 '여기서 편집', 단축키는 같은 줄", m and m['first'] == '여기서 편집' and m['oneLine'], m)
        names = menu_items(page, sub=False)
        check('복사 옆의 터미널 단추는 없고 보내기 한 줄', page.locator('#lec-menu .menu-term, #lec-menu .menu-side').count() == 0 and 'Claude로 보내기' in names, names)
        hide(page)
        heads = {}
        for name, loc in [('캡션', v.locator('p', has_text='표 1. 매출')), ('자료·주 줄', v.locator('p', has_text='자료: 회사')),
                          ('강조글', v.locator('blockquote p', has_text='참고 강조글')), ('박스글', v.locator('aside.lec-textbox p', has_text='박스 안')),
                          ('각주', v.locator('.footnotes li').first), ('표 1. 매출 · 2행 2열', v.locator('td', has_text='2024'))]:
            got = right(page, loc)
            heads[name] = got and got['heads'][:1]
            hide(page)
        check('머리말이 제자리 이름 (캡션 · 자료·주 줄 · 강조글 · 박스글 · 각주 · 표의 캡션)', all(h == [k] for k, h in heads.items()), heads)

        print('[2. 여기서 편집으로 고친다]')
        right(page, v.locator('p', has_text='첫 문단'), x=200)
        menu_pick(page, '여기서 편집', exact=True)
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=5000)
        page.keyboard.press('End')
        page.keyboard.type(' 고친 글.')
        page.keyboard.press('Enter')
        until(page, lambda: '매출이 늘었습니다. 고친 글.' in src(), 5000)
        page.keyboard.press('Escape')
        check('여기서 편집으로 그 줄을 고쳐 저장했다', '첫 문단입니다. 매출이 늘었습니다. 고친 글.\n' in src(), src()[:200])

        print('[3. 보내기 한 줄]')
        page.wait_for_timeout(300)
        right(page, v.locator('p', has_text='셋째 문단'), x=100)
        menu_pick(page, 'Claude로 보내기', exact=True)
        line = src().split('\n').index('셋째 문단입니다.') + 1
        got = until(page, "() => window.__pasted.length && window.__pasted[window.__pasted.length - 1]", 4000)
        check("보내기는 '@보고서.md N행' 을 터미널로", got and got.startswith('@보고서.md') and f'{line}' in got, (got, line))

        print('[4. 표 — 행 더하기, 표 고치기 ▸ 를 키로]')
        right(page, v.locator('td', has_text='2025'))
        menu_pick(page, '아래에 행 더하기')
        until(page, lambda: src().count('\n|') >= 5, 5000)
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        check('아래에 행 더하기로 행 하나', src().count('\n| ') + src().count('\n|  |') >= 4, src()[src().find('|'):src().find('자료')])
        right(page, v.locator('td', has_text='2024'), x=120)
        btn = page.locator('#lec-menu button.has-sub', has_text='표 고치기')
        btn.focus()
        page.keyboard.press('ArrowRight')
        until(page, "() => !document.querySelector('#lec-submenu').hidden", 2000)
        focused = page.evaluate("() => document.activeElement?.closest('#lec-submenu') ? document.activeElement.textContent.trim() : ''")
        check('→ 로 하위 메뉴가 열리고 첫 항목에 초점', focused.startswith('위에 행 더하기'), focused)
        for _ in range(8):
            if page.evaluate("() => document.activeElement.textContent.trim()").startswith('이 열 가운데 맞춤'):
                break
            page.keyboard.press('ArrowDown')
        page.keyboard.press('Enter')
        until(page, lambda: '|:---:|' in src().replace(' ', '') or ':---:' in src(), 5000)
        check('키로 고른 이 열 가운데 맞춤', ':---:' in src() or ':-:' in src(), src()[src().find('|'):src().find('자료')])

        print('[5. 고른 글 — 칸 줄]')
        p_end = v.locator('p', has_text='끝 문단').first
        p_end.scroll_into_view_if_needed()
        bb = p_end.bounding_box()
        page.mouse.move(bb['x'] + 2, bb['y'] + bb['height'] / 2)
        page.mouse.down()
        page.mouse.move(bb['x'] + 60, bb['y'] + bb['height'] / 2, steps=5)
        page.mouse.up()
        page.mouse.click(bb['x'] + 20, bb['y'] + bb['height'] / 2, button='right')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
        rows = page.evaluate("() => [...document.querySelectorAll('#lec-menu .menu-chips')].map((r) => [r.querySelector('.menu-chips-name').textContent, r.querySelectorAll('.menu-chip').length])")
        check('서식 3 · 형광펜 4 · 글자색 4 칸 줄', rows == [['서식', 3], ['형광펜', 4], ['글자색', 4]], rows)
        m = page.evaluate(MENU_BOX)
        check('고른 글 메뉴도 열두 줄 안쪽', m['n'] <= 12 and not m['scroll'], m)
        page.locator('#lec-menu .menu-chips').nth(1).locator('.menu-chip').first.focus()
        page.keyboard.press('ArrowRight')
        label = page.evaluate("() => document.activeElement.getAttribute('aria-label')")
        check('→ 로 다음 칸 (형광펜 — 초록)', label == '형광펜 — 초록', label)
        page.keyboard.press('Enter')
        until(page, lambda: '<mark class="green">' in src(), 5000)
        check('형광펜 초록이 칠해졌다', '<mark class="green">' in src(), src()[-80:])
        page.keyboard.press('Escape')

        print('[6. 박스글로 묶기는 바꾸기 창에서, 박스글 요청은 AI 요청에]')
        right(page, v.locator('p', has_text='둘째 문단'), x=100)
        names = menu_items(page)
        check("블록 메뉴에 '박스글로 묶기' · '박스글 요청' 이 없다", not any('박스글로 묶기' in x or '박스글 요청' in x for x in names), names)
        menu_pick(page, '이 줄 바꾸기')
        page.wait_for_selector('#lec-put:not([hidden])', timeout=3000)
        page.keyboard.type('박스글로 묶기')
        page.wait_for_timeout(200)
        page.keyboard.press('Enter')
        until(page, lambda: src().count('<!-- box -->') == 2, 5000)
        check('두 줄 문단이 통째로 박스글', '<!-- box -->\n**박스 1. 제목**\n\n둘째 문단입니다.\n이어지는 줄입니다.\n<!-- /box -->' in src(), src()[src().find('## 1'):src().find('셋째')])
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        page.click('#lec-btn-ai')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
        menu_pick(page, '대화를 박스글로 요청')
        got = until(page, "() => window.__pasted.length && window.__pasted[window.__pasted.length - 1]", 4000)
        check("AI 요청의 '대화를 박스글로 요청' 이 박스글 요청 글을 보낸다", got and '<!-- box -->' in got and '@보고서.md' in got, got)

        print('[7. 절 하이라이트]')
        right(page, v.locator('h2', has_text='개요'))
        names = menu_items(page, sub=False)
        check("제목 메뉴의 '이 절 하이라이트'", '이 절 하이라이트' in names and not any('장 하이라이트' in x for x in names), names)
        menu_pick(page, '이 절 하이라이트')
        page.wait_for_timeout(300)
        check('절 하이라이트가 켜졌다', page.evaluate("() => document.querySelector('#lec-btn-spot').classList.contains('on')"))
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        title = page.get_attribute('#lec-btn-spot', 'title') or page.get_attribute('#lec-btn-spot', 'data-tip') or ''
        check("툴바 버튼의 이름도 '절 하이라이트'", '절 하이라이트' in title and '장 하이라이트' not in title, title)

        print('[8. 키로 더 보기]')
        v.locator('p', has_text='셋째 문단').click()
        page.keyboard.press('Shift+F10')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
        more = page.locator('#lec-menu button.has-sub', has_text='더 보기')
        more.focus()
        page.keyboard.press('ArrowRight')
        opened = until(page, "() => !document.querySelector('#lec-submenu').hidden", 2000)
        page.keyboard.press('Escape')
        page.wait_for_timeout(150)
        state = page.evaluate("() => [document.querySelector('#lec-submenu').hidden, document.querySelector('#lec-menu').hidden, document.activeElement.textContent.trim()]")
        check('→ 로 펼치고 Esc 는 하위 메뉴만 — 초점은 더 보기로', opened and state[0] and not state[1] and state[2].startswith('더 보기'), state)
        page.keyboard.press('Escape')
        page.wait_for_timeout(150)
        check('한 번 더 Esc 로 메뉴를 닫는다', page.locator('#lec-menu').is_hidden())

        print('[9. 문서 빈 곳 — 내보내기 ▸, 다듬기 점검은 AI 요청에]')
        last = v.locator('p', has_text='끝 문단').first
        last.scroll_into_view_if_needed()
        page.mouse.click(v.bounding_box()['x'] + 6, last.bounding_box()['y'] + 8, button='right')   # 본문 왼쪽 여백
        until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
        m = page.evaluate(MENU_BOX)
        check('빈 곳 메뉴의 머리말은 문서 경로', m['heads'][:1] == ['보고서.md'], m)
        names = menu_items(page)
        check('빈 곳 메뉴에 내보내기 ▸ 안의 PDF · 인쇄', any('PDF' in x for x in names) and any('인쇄' in x for x in names), names)
        check('빈 곳 메뉴에 다듬기 점검 · 내 문체가 없다', not any('다듬기 점검' in x or '내 문체' in x for x in names), names)
        hide(page)
        page.click('#lec-btn-ai')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
        names = menu_items(page, sub=False)
        check("'AI 요청' 에 다듬기 점검 · 내 문체 · 슬라이드로 바꾸기 요청", '다듬기 점검 요청' in names and '내 문체 견본으로 보내기' in names and 'Lectern 슬라이드로 바꾸기 요청' in names, names)
        hide(page)

        print('[10. 발표 자료 — 장 위의 첫 줄이 새 장]')
        page.evaluate(OPEN, '발표.md')
        page.wait_for_selector('#lec-view .lec-slide-wrap', timeout=10000)
        page.wait_for_timeout(800)
        slide = lambda n: page.locator('#lec-view .lec-slide-wrap').nth(n)
        m = right(page, slide(1).locator('li').first)
        names = menu_items(page, sub=False)
        check("장 위 메뉴 — 머리말 '2장 · 글 장', 첫 줄 '새 장…', 창 안에", m['heads'][0] == '2장 · 글 장' and m['first'] == '새 장…' and not m['scroll'] and m['bottom'] <= 700, m)
        check("슬라이드에서는 '절' 항목이 없다", not any('절' in x for x in menu_items(page)), menu_items(page))
        hide(page)
        before = deck()
        right(page, slide(0).locator('h1'))
        menu_pick(page, '앞에 새 장')
        page.wait_for_selector(GALLERY, timeout=6000)
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=6000)   # 새 장의 제목이 바로 열린다 (D247)
        page.keyboard.press('Escape')
        page.wait_for_timeout(500)
        page.keyboard.press('Escape')
        check('맨 앞에 새 장 — 머리 설정 바로 뒤', deck().startswith('---\nmarp: true\n---\n') and deck().count('\n---\n') == before.count('\n---\n') + 1, deck()[:160])
        page.keyboard.press('Control+z')
        until(page, lambda: deck() == before, 5000)
        check('Ctrl+Z 로 되돌린다', deck() == before)
        page.wait_for_timeout(500)

        print('[11. 장 사이 — 여기에 새 장 · 맨 끝에]')
        gap = page.evaluate("() => { const a = document.querySelectorAll('#lec-view .lec-slide-wrap'); const r0 = a[0].getBoundingClientRect(), r1 = a[1].getBoundingClientRect(); return [r0.left + 30, (r0.bottom + r1.top) / 2]; }")
        page.mouse.click(gap[0], gap[1], button='right')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
        names = menu_items(page, sub=False)
        check("장 사이 우클릭 — '여기에 새 장…', 그 아래는 문서의 메뉴 (내보내기)", names[:1] == ['여기에 새 장…'] and '내보내기' in names, names)
        menu_pick(page, '여기에 새 장')
        page.wait_for_selector(GALLERY, timeout=6000)
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=6000)
        page.keyboard.press('Escape')
        page.wait_for_timeout(500)
        page.keyboard.press('Escape')
        until(page, lambda: deck().count('\n---\n') == before.count('\n---\n') + 1, 6000)
        heads = page.evaluate("() => [...document.querySelectorAll('#lec-view .lec-slide')].map((s) => (s.querySelector('h1,h2')?.textContent || '').trim())")
        check('표지와 글 장 사이에 들어갔다', len(heads) == 4 and heads[0] == '표지' and heads[2] == '글 장', heads)
        page.evaluate("() => import('/static/js/store.js').then(({ S }) => { S.pane.scroller.scrollTop = 1e9; })")
        page.wait_for_timeout(400)
        low = page.evaluate("() => { const a = [...document.querySelectorAll('#lec-view .lec-slide-wrap')]; const r = a[a.length - 1].getBoundingClientRect(); const v = document.querySelector('#lec-view').getBoundingClientRect(); return [r.left + 30, Math.min(v.bottom - 4, r.bottom + 14), r.bottom, v.bottom]; }")
        page.mouse.click(low[0], low[1], button='right')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
        names = menu_items(page, sub=False)
        check("마지막 장 아래 — '맨 끝에 새 장…'", '맨 끝에 새 장…' in names, (names, low))
        hide(page)

        print('[12. 오른쪽 슬라이드 목록 — 이 장 ▸ 장 복제]')
        if not page.locator('#lec-toc .toc-slides a').first.is_visible():
            page.click('#lec-btn-toc')
            page.wait_for_selector('#lec-toc .toc-slides a', state='visible', timeout=3000)
        n0 = deck().count('\n---\n')
        right(page, page.locator('#lec-toc .toc-slides a').nth(2))
        names = menu_items(page, sub=False)
        check("목록 우클릭 — 새 장 · 이 장 ▸", names[:3] == ['새 장…', '앞에 새 장…', '이 장'], names)
        menu_pick(page, '장 복제')
        until(page, lambda: deck().count('\n---\n') == n0 + 1, 5000)
        check('목록에서 장을 복제했다', deck().count('## 글 장') == 2, deck())
        page.wait_for_timeout(500)

        print('[13. 장 모아 보기 — 우클릭 · Ctrl+M · 단추]')
        page.locator('#lec-view .lec-slide-wrap').first.locator('h1').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+Shift+g')
        page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb', timeout=5000)
        n0 = deck().count('\n---\n')
        right(page, page.locator('.so-thumb').nth(1), x=60, y=40)
        names = menu_items(page, sub=False)
        check("모아 보기 장 우클릭 — 새 장 · 장 복제 · 장 지우기", names[:2] == ['새 장…', '앞에 새 장…'] and '장 복제' in names and '장 지우기' in names, names)
        page.keyboard.press('Escape')
        page.wait_for_timeout(150)
        check('메뉴의 Esc 는 메뉴만 — 모아 보기는 그대로', page.locator('#lec-menu').is_hidden() and page.locator('#lec-sorter').is_visible())
        right(page, page.locator('.so-thumb').nth(1), x=60, y=40)
        menu_pick(page, '새 장…', exact=True)
        page.wait_for_selector(GALLERY, timeout=6000)
        on_top = page.evaluate("() => { const g = document.querySelector('#lec-gallery .gallery, #lec-gallery > div') || document.querySelector('#lec-gallery'); const r = g.getBoundingClientRect(); const el = document.elementFromPoint(r.left + r.width / 2, r.top + 20); return !!el?.closest('#lec-gallery'); }")
        check('템플릿 창이 모아 보기 위에 뜬다', on_top)
        page.keyboard.press('Enter')
        until(page, lambda: deck().count('\n---\n') == n0 + 1, 6000)
        page.wait_for_timeout(600)
        sel = page.evaluate("() => [...document.querySelectorAll('.so-thumb.selected')].map((c) => +c.dataset.i)")
        check('넣은 장(3번째)이 골라져 있다', sel == [2] and page.locator('#lec-sorter').is_visible(), sel)
        page.keyboard.press('Control+m')
        page.wait_for_selector(GALLERY, timeout=6000)
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        check('Ctrl+M 의 템플릿 창 Esc 는 그 창만 — 모아 보기는 그대로', page.locator('#lec-gallery').is_hidden() and page.locator('#lec-sorter').is_visible())
        page.click('#lec-sorter [data-act="add"]')
        page.wait_for_selector(GALLERY, timeout=6000)
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        check("'새 장' 단추도 템플릿 창", page.locator('#lec-sorter').is_visible() and deck().count('\n---\n') == n0 + 1)
        page.locator('.so-thumb').first.focus()
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        check('Esc 로 모아 보기를 닫는다', page.locator('#lec-sorter').is_hidden())

        print('[14. {AI} 에게 이 장을 ▸]')
        page.evaluate("() => { window.__pasted = []; }")
        right(page, page.locator('#lec-view .lec-slide-wrap li', has_text='첫째 요점').first)
        picked = menu_pick(page, '이 장 다듬기')
        check("'Claude 에게 이 장을 ▸' 안의 '이 장 다듬기'", picked is not None, menu_items(page) if picked is None else '')
        got = until(page, "() => window.__pasted.length && window.__pasted[window.__pasted.length - 1]", 4000)
        check('이 장 다듬기 요청 글이 터미널로', got and '@발표.md' in got, got)

        print('[15. 사이드바 · 프로젝트 탭 · 폴더 묶음]')
        right(page, page.locator('#lec-tree .row', has_text='보고서'))
        names = menu_items(page, sub=False)
        check("문서 행 — '새 창에서 열기' 하나, 슬라이드로 바꾸기는 아래쪽", '새 창에서 열기' in names and '지금 탭에서 열기' not in names and '새 문서 탭에서 열기' not in names
              and names.index('Lectern 슬라이드로 바꾸기 요청') > names.index('위치 복사'), names)
        hide(page)
        right(page, page.locator('#lec-tablist .lec-tab').first)
        names = menu_items(page, sub=False)
        check("프로젝트 탭 — '개요' · '모아 보기'", '개요' in names and '모아 보기' in names, names)
        hide(page)
        b.close()

        print('[16. 영어 화면]')
        cfg_en = base / 'config-en'
        cfg_en.mkdir()
        (cfg_en / 'config.json').write_text(json.dumps({'language': 'en'}), encoding='utf-8')
        s_en, url_en, _ = serve(proj, cfg_en)
        others.append(s_en)
        b = p.chromium.launch()
        pe = b.new_page(viewport={'width': 1366, 'height': 700})
        pe.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pe.goto(url_en)
        pe.wait_for_selector('#lec-tree .row')
        pe.evaluate(OPEN, '보고서.md')
        pe.wait_for_selector('#lec-view h1', timeout=10000)
        pe.wait_for_timeout(600)
        right(pe, pe.locator('#lec-view p', has_text='셋째 문단'), x=100)
        names = menu_items(pe)
        check("영어 — 'Edit here' · 'Send to Claude' · 'More' · 'Focus this section'", all(x in names for x in ('Edit here', 'Send to Claude', 'More', 'Focus this section')), names)
        hide(pe)
        right(pe, pe.locator('#lec-view td').first)
        names = menu_items(pe, sub=False)
        check("영어 — 표 'Edit table'", 'Edit table' in names and 'Preview as chart' in names, names)
        hide(pe)
        pe.evaluate(OPEN, '발표.md')
        pe.wait_for_selector('#lec-view .lec-slide-wrap', timeout=10000)
        pe.wait_for_timeout(600)
        right(pe, pe.locator('#lec-view .lec-slide-wrap').nth(1), x=80, y=80)
        names = menu_items(pe, sub=False)
        check("영어 — 'New slide…' · 'This slide'", names[:3] == ['New slide…', 'New slide before…', 'This slide'], names)
        hide(pe)
        pe.close()

        print('[17. 원격 모드 — 터미널 꺼짐]')
        cfg_r = base / 'config-remote'
        user = 'me@example.com'
        s_r, url_r, _ = serve_remote(proj, cfg_r, {'remote_users': [user], 'remote_roots': [str(base)], 'restore_last': False})
        others.append(s_r)
        ctx = b.new_context(viewport={'width': 1366, 'height': 700}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(user)})
        pr = ctx.new_page()
        pr.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pr.goto(url_r)
        pr.wait_for_selector('#lec-tree .row')
        pr.evaluate(OPEN, '보고서.md')
        pr.wait_for_selector('#lec-view h1', timeout=10000)
        pr.wait_for_timeout(600)
        right(pr, pr.locator('#lec-view p', has_text='셋째 문단'), x=100)
        names = menu_items(pr)
        check("원격 — 보내기 줄은 빠지고 '더 보기' 는 남는다", not any('보내기' == x[-3:] and 'Claude' in x for x in names) and '더 보기' in names and '원문 복사' in names, names)
        check('원격 — 외부 편집기 · 탐색기는 더 보기에서도 빠진다', not any('외부 편집기' in x or '탐색기' in x for x in names), names)
        hide(pr)
        ctx.close()

        check('화면 오류 없음', not extra, extra[:3])
        b.close()


try:
    run()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    for s in others:
        try:
            s.terminate()
            s.wait(10)
        except Exception:
            pass
    stop(server, base)
report()
