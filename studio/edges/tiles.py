"""객체 창을 나란히 (S12) — 나누기 단추와 Ctrl+\\ · 자리 채우기 · 옆에 열기 · 지금 창 옮기기 · 닫힌 자리 · 결과 창은 옆에 · 경계 끌기 · 좁아지면 하나만 ·
밖에서 고치면 보이는 창 모두 · 되살리기 · 영어."""
import json
import traceback

from kit import ACTIVE, FOCUS, INPUT, TABS, WIN, eq, example, load, make, open_file, open_obj, ready, row, typed, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_click, menu_items, report, serve, stop, until

base, proj, config = make('lec-sttile-')
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
A = '나라.equion'
example(proj, A, (['est', 'eq_cp', 'CP c Y', '--method', 'ls'], ['graph', 'g1', 'Y', 'CP']))
SEEN = """() => [...document.querySelectorAll('.st-win:not([hidden])')].sort((a, b) => (a.dataset.slot || 0) - (b.dataset.slot || 0)).map((w) => {
  const r = w.getBoundingClientRect(), b = document.querySelector('.st-windows').getBoundingClientRect();
  return [w.querySelector('.eq-title').textContent.split(' — ')[0], Math.round((r.left - b.left) / b.width * 100), Math.round((r.top - b.top) / b.height * 100), Math.round(r.width / b.width * 100), Math.round(r.height / b.height * 100)]; })"""
NAMES = "() => window.__st().view.map((w) => w && (w.names.join('+') || w.kind))"
MARK = "() => { const m = document.querySelector('.st-tile-mark'); return m.hidden ? null : Number(m.dataset.slot); }"
DRAWN = "() => [...document.querySelectorAll('.st-win:not([hidden])')].every((w) => w.querySelector('.eq-out')?.innerText.trim() || w.querySelector('.st-grid'))"
errors = []
server = None


def shape(page, label):
    page.locator('.st-tile-btn').click()
    menu_click(page, label)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = load(ctx, url, errors)
        until(page, "() => document.querySelector('.st-list .row.st-file')", 30000)

        print('[1. 나누기]')
        open_file(page, A)
        check('하나일 때는 자리 표시가 없다', page.evaluate(MARK) is None and len(page.evaluate(SEEN)) == 1, page.evaluate(SEEN))
        open_obj(page, 'CP')
        open_obj(page, 'eq_cp')
        shape(page, '좌우로 둘')
        expect(page, '좌우로 둘 — 보던 창은 왼쪽, 다른 열린 창이 오른쪽에 반씩', lambda: [x[1:] for x in page.evaluate(SEEN)] == [[0, 0, 50, 100], [50, 0, 50, 100]] and page.evaluate(NAMES)[0] == 'eq_cp', lambda: [page.evaluate(SEEN), page.evaluate(NAMES)])
        check('탭 줄에는 창이 모두 그대로 있다', len(page.evaluate(TABS)) == 3, page.evaluate(TABS))
        check('지금 창의 자리에 표시, 보이는 다른 창의 탭도 켜진다', page.evaluate(MARK) == 0 and page.locator('.st-tab.seen').count() == 1)
        expect(page, '가려졌던 창도 내용을 그린다', lambda: page.evaluate(DRAWN), lambda: page.evaluate(SEEN))
        shape(page, '위아래로 둘')
        expect(page, '위아래로 둘', lambda: [x[1:] for x in page.evaluate(SEEN)] == [[0, 0, 100, 50], [0, 50, 100, 50]], lambda: page.evaluate(SEEN))
        shape(page, '넷')
        expect(page, '넷 — 창이 셋이면 한 자리는 비고 어떻게 채우는지 적혀 있다', lambda: len(page.evaluate(SEEN)) == 3 and page.locator('.st-slot').count() == 1 and '누르면 여기에' in page.locator('.st-slot').inner_text(), lambda: page.evaluate(SEEN))
        open_obj(page, 'Y')
        expect(page, '새로 열면 빈 자리에', lambda: page.locator('.st-slot').count() == 0 and page.evaluate(NAMES)[3] == 'Y' and page.evaluate(MARK) == 3, lambda: page.evaluate(NAMES))
        before = page.evaluate(NAMES)
        open_obj(page, 'I')
        expect(page, '자리가 다 찼으면 지금 창의 자리에 — 다른 셋은 그대로', lambda: page.evaluate(NAMES) == before[:3] + ['I'], lambda: [before, page.evaluate(NAMES)])

        print('[2. 지금 창]')
        page.locator('.st-win[data-slot="0"] .eq-title').click()
        expect(page, '다른 창을 누르면 그 창이 지금 창 — 탭 · 표시가 따라간다', lambda: page.evaluate(MARK) == 0 and page.evaluate(ACTIVE) == before[0], lambda: [page.evaluate(MARK), page.evaluate(ACTIVE)])
        check('— 목록에서 강조한 객체도', page.locator('.st-list .row.active[data-obj="eq_cp"]').count() == 1)
        page.keyboard.press('2')
        expect(page, '— 숫자 키는 그 창의 보기에', lambda: page.evaluate("() => document.querySelectorAll('.st-win[data-slot=\"0\"] .eq-verbs button')[1].getAttribute('aria-pressed')") == 'true')
        page.keyboard.press('Alt+1')
        expect(page, 'Alt+숫자 — 보이는 창이면 자리를 바꾸지 않고 그 창으로', lambda: page.evaluate(ACTIVE) == page.evaluate(TABS)[0], lambda: page.evaluate(ACTIVE))
        page.locator('.st-tab', has_text='Y').first.click()
        expect(page, '안 보이던 창의 탭을 누르면 지금 창의 자리에 온다', lambda: 'Y' in page.evaluate(NAMES) and len(page.evaluate(SEEN)) == 4, lambda: page.evaluate(NAMES))

        print('[3. 옆에 열기 · 하나로]')
        page.keyboard.press('Control+Backslash')
        expect(page, 'Ctrl+\\ — 하나만 (보던 창)', lambda: len(page.evaluate(SEEN)) == 1 and page.evaluate(MARK) is None and page.evaluate(ACTIVE) == 'Y', lambda: page.evaluate(SEEN))
        page.keyboard.press('Control+Backslash')
        expect(page, '한 번 더 — 앞서 나눴던 모양과 자리 그대로', lambda: len(page.evaluate(SEEN)) == 4 and 'Y' in page.evaluate(NAMES))
        shape(page, '하나만')
        page.evaluate("() => { const st = window.__st(); st.layout.lastTiles = ''; st.view = []; }")
        row(page, 'G').click()
        page.keyboard.press('Control+Enter')
        expect(page, 'Ctrl+Enter — 하나만 보였으면 좌우로 나눠 옆에', lambda: page.evaluate(NAMES) == ['Y', 'G'] and page.evaluate(MARK) == 1, lambda: page.evaluate(NAMES))
        row(page, 'CP').click(button='right')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 8000)
        check('오른쪽 메뉴에도 — 지금 창 옆에 열기', any('옆에 열기' in x for x in menu_items(page, sub=False)), menu_items(page, sub=False)[:4])
        menu_click(page, '지금 창 옆에 열기')
        expect(page, '— 지금 창(G)은 그대로 두고 다른 자리에', lambda: page.evaluate(NAMES) == ['CP', 'G'] and page.evaluate(ACTIVE) == 'CP', lambda: page.evaluate(NAMES))

        print('[4. 명령 줄의 결과 · 밖에서 고침]')
        page.locator('.st-win[data-slot="1"] .eq-title').click()
        typed(page, 'an corr CP Y')
        page.keyboard.press('Enter')
        expect(page, '명령 줄의 결과는 보던 창 옆에 — 보던 창은 남는다', lambda: page.evaluate(NAMES) == ['result', 'G'] and '상관' in page.locator('.st-win[data-slot="0"] .eq-out').inner_text(), lambda: page.evaluate(NAMES))
        check('— 초점은 명령 줄에', page.evaluate("(s) => document.activeElement === document.querySelector(s)", INPUT), page.evaluate(FOCUS))
        open_obj(page, 'CP')
        page.locator('.st-win[data-slot="1"] .eq-title').click()
        for n in ('CP', 'G'):
            eq(proj, A, 'meta', n, '--desc', f'{n} 새 설명')
        expect(page, '터미널이 고치면 보이는 창 둘을 모두 새 내용으로', lambda: all(f'{n} 새 설명' in page.evaluate("() => [...document.querySelectorAll('.st-win:not([hidden])')].map((w) => w.innerText).join('\\n')") for n in ('CP', 'G')), ms=15000)

        print('[5. 닫기 · 지우기]')
        page.locator('.st-win[data-slot="1"]').focus()
        n = len(page.evaluate(TABS))
        page.keyboard.press('Control+w')
        expect(page, '닫으면 그 자리에 안 보이던 창이 온다', lambda: len(page.evaluate(TABS)) == n - 1 and len(page.evaluate(SEEN)) == 2 and page.evaluate(NAMES)[0] == 'CP' and page.evaluate(MARK) == 1 and page.evaluate(DRAWN), lambda: [page.evaluate(NAMES), page.evaluate(MARK)])
        page.locator('.st-tab.active').click(button='right')
        menu_click(page, '다른 창 모두 닫기')
        expect(page, '하나만 남으면 옆자리는 빈다', lambda: len(page.evaluate(TABS)) == 1 and page.locator('.st-slot').count() == 1, lambda: page.evaluate(NAMES))
        page.keyboard.press('Control+w')
        expect(page, '모두 닫으면 나누기 전의 빈 화면', lambda: page.locator('.st-empty').count() == 1 and page.locator('.st-slot').count() == 0 and page.locator('.st-tile-btn').is_hidden())

        print('[6. 경계 · 좁은 자리 · 되살리기]')
        open_obj(page, 'CP')
        open_obj(page, 'eq_cp')
        expect(page, '둘을 열면 정해 둔 모양으로', lambda: page.evaluate(NAMES) == ['CP', 'eq_cp'], lambda: page.evaluate(NAMES))
        box = page.locator('.st-windows').bounding_box()
        h = page.locator('.st-tile-x').bounding_box()
        page.mouse.move(h['x'] + 3, h['y'] + 200)
        page.mouse.down()
        page.mouse.move(box['x'] + box['width'] * .35, h['y'] + 210, steps=5)
        page.mouse.up()
        expect(page, '경계를 끌어 폭을 바꾼다', lambda: abs(page.evaluate(SEEN)[0][3] - 35) <= 1, lambda: page.evaluate(SEEN))
        page.set_viewport_size({'width': 760, 'height': 950})
        expect(page, '자리가 좁으면 지금 창만', lambda: len(page.evaluate(SEEN)) == 1 and page.evaluate(SEEN)[0][3] == 100 and page.locator('.st-tile-x').is_hidden(), lambda: page.evaluate(SEEN))
        page.set_viewport_size({'width': 1500, 'height': 950})
        expect(page, '— 넓어지면 다시 둘', lambda: len(page.evaluate(SEEN)) == 2 and abs(page.evaluate(SEEN)[0][3] - 35) <= 1, lambda: page.evaluate(SEEN))
        page.wait_for_timeout(900)
        saved = [v for v in json.loads((config / 'config.json').read_text(encoding='utf-8'))['projects'].values() if v.get('studio')][0]['studio']
        check('설정 파일에 모양 · 자리 · 비율', saved.get('tiles') == 'cols' and saved.get('view') == [0, 1] and abs(saved.get('tx', 0) - 35) <= 1, {k: saved.get(k) for k in ('tiles', 'view', 'tx')})
        page.close()
        page = load(ctx, url, errors)
        expect(page, '껐다 켜도 두 창이 그대로 나란히, 내용까지', lambda: page.evaluate(NAMES) == ['CP', 'eq_cp'] and len(page.evaluate(SEEN)) == 2 and page.evaluate(DRAWN), lambda: [page.evaluate(NAMES), page.evaluate(SEEN)], ms=20000)
        page.locator('.st-tile-x').dblclick()
        expect(page, '경계를 두 번 누르면 반씩', lambda: page.evaluate(SEEN)[0][3] == 50, lambda: page.evaluate(SEEN))

        print('[7. 영어]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en' }))")
        page.close()
        page = load(ctx, url, errors)
        until(page, lambda: page.locator('.st-tile-btn').is_visible(), 15000)
        page.locator('.st-tile-btn').click()
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        check('영어 메뉴', [x.split('\n')[0] for x in menu_items(page, sub=False)][0].startswith('One window'), menu_items(page, sub=False))
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
