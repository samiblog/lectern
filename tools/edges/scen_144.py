"""0.144.0 사람 시나리오 — Claude 가 써 준 초안의 뼈대를 마인드맵에서 다시 세우는 연구원의 하루 (마인드맵에서 고치기 D264).

1. 아침. 초안을 마인드맵으로만 본다 (Alt+G). 요약이 맨 뒤에 있다 — 끌어서 맨 앞 절로. 제목 번호가 다시 매겨진다 (요약은 번호 없이 쓰는 절 — D107).
2. '재고가 얇음' 은 따로 절일 만큼이 아니다 — '공급' 절에 끌어 넣어 하위 절로. 그 절의 표가 함께 가고 표 번호와 본문의 참조 링크가 맞춰진다.
3. 요약에 항목 셋을 잇달아 쓴다 — Shift+Enter 로 이어서, 한글 조합 중의 Enter 에는 칸이 닫히지 않는다. 하나는 Tab 으로 하위에.
4. 근거의 차례를 바꾼다 — Alt+↑ 를 여러 번 빠르게, 접은 가지도 하위까지. 군더더기 항목은 Delete.
5. 옆에 글을 놓고 확인한다 (나란히) — 글에 그대로. 글에서 한 줄을 고치면 가지가 바뀌고, 마인드맵에서 Ctrl+Z 를 누르면 그것부터 되돌아온다.
6. 마음이 바뀌었다 — Ctrl+Z 를 빠르게 여러 번, 아침의 초안까지. Ctrl+Y 로 다시 끝까지.
7. Claude 가 같은 문서에 절을 더하는 동안 가지의 글을 고친다 — 둘 다 남는다. 가지 하나를 Claude 에게 보낸다 (Shift+→).
8. 저녁. 글로 돌아와 읽는다 — 번호·참조·목록이 성하다."""
import json
import re
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import TERM_TEXT, check, expect, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen144-'))
proj = base / '구리 연구'
config = base / 'config'
(proj / '보고서').mkdir(parents=True)
config.mkdir()
DRAFT = """# 구리 구매 검토

9월 안에 석 달로 나눠 사기를 건의함. 값이 전망 상단에 가깝고 재고가 얇기 때문임 ([표 2](#표-2)).

## 1. 수요는 전력망이 이끎

- 전력망 투자가 늘었음
- 전기차는 기대보다 느림
- 건설은 회복이 늦음

표 1. 용도별 수요

| 용도 | 비중 |
|---|---:|
| 전력망 | 41 |
| 건설 | 26 |

자료: 국제구리연구회 (2026)

## 2. 공급은 광산이 늦음

- 새 광산의 가동이 밀림
  - 칠레 두 곳
  - 페루 한 곳
- 제련 수수료가 낮음
- 재활용은 그대로임
- 참고로 적어 둔 말임

## 3. 재고가 얇음

- 거래소 재고가 24만 톤임

표 2. 거래소 재고

| 월 | 재고 |
|---|---:|
| 5월 | 26.1 |
| 6월 | 24.0 |

자료: 거래소 월보 (2026)

- [표 1](#표-1)의 수요와 견주면 열흘 치가 안 됨

## 4. 남은 일

- 환율 시나리오를 더함

## 5. 요약

- 석 달로 나눠 삼
"""
doc = proj / '보고서' / '구리-구매-검토.md'
doc.write_bytes(DRAFT.encode('utf-8'))
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'ai_tool': 'claude', 'docmap': 'map', 'toc_visible': False}, ensure_ascii=False), encoding='utf-8')

NOW = """() => { const p = window.__S?.pane; const m = p?.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling') || !m.mm?.state?.data || m.querySelector('.dm-gone')) return null;
  const of = (e) => { const c = e.cloneNode(true); c.querySelectorAll('.dm-count').forEach((x) => x.remove()); return c.textContent.trim(); };
  return { mode: document.querySelector('#lec-docmap-mode [aria-pressed="true"]').dataset.mode, nodes: [...m.querySelectorAll('.dm-n[data-i]')].sort((a, b) => a.dataset.i - b.dataset.i).map(of),
    folded: [...m.querySelectorAll('g.markmap-fold .dm-n')].map(of), sel: of(m.querySelector('.dm-n.sel') ?? document.createElement('i')), line: p.here?.line ?? 0, edit: m.querySelector('.dm-edit textarea')?.value ?? null,
    t: m.querySelector('svg.dm-svg > g').getAttribute('transform') }; }"""
AT = """(text) => { const e = [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].find((x) => x.textContent.startsWith(text)); const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }"""
extra = []


def text():
    return doc.read_text(encoding='utf-8')


def steady(page):
    last = None
    for _ in range(60):
        page.wait_for_timeout(90)
        now = page.evaluate(NOW)
        if now and now == last:
            return now
        last = now
    return last


def pick(page, start):
    page.evaluate("() => window.__S.pane.docmap.box.focus()")
    page.evaluate("(t) => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].find((e) => e.textContent.startsWith(t)).click()", start)
    return steady(page)


def drag(page, what, to, fy):
    a, b = page.evaluate(AT, what), page.evaluate(AT, to)
    page.mouse.move(a[0] + 10, a[1] + a[3] / 2)
    page.mouse.down()
    page.mouse.move(b[0] + b[2] / 2, b[1] - 30, steps=5)
    page.mouse.move(b[0] + b[2] / 2, b[1] + b[3] * fy, steps=5)
    page.wait_for_timeout(100)
    page.mouse.up()


def heads():
    return re.findall(r'^#+ .*$', text(), re.M)[1:]


def edit(page, key='Enter'):
    page.keyboard.press(key)
    until(page, lambda: (page.evaluate(NOW) or {}).get('edit') is not None)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1500, 'height': 950})
        page.set_default_timeout(8000)
        page.on('pageerror', lambda e: extra.append(str(e)[:300]))
        page.on('console', lambda m: extra.append(m.text[:200]) if m.type == 'error' and 'attribute' in m.text else None)   # 그림의 자리가 NaN 이면
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; m.emit('open', { type: 'doc', path: '보고서/구리-구매-검토.md' }); })")
        until(page, "() => window.__S.pane?.source?.path === '보고서/구리-구매-검토.md'", ms=15000)

        print('[1. 요약을 앞으로]')
        page.wait_for_timeout(300)
        page.keyboard.press('Alt+g')
        now = steady(page)
        check('마인드맵만', now['mode'] == 'map', now['mode'])
        page.click('.lec-docmap [data-dm-level="1"]')
        now = steady(page)
        drag(page, '5. 요약', '1. 수요', 0.1)
        expect(page, '요약이 첫 절로, 번호가 다시 매겨진다', lambda: heads() == ['## 요약', '## 1. 수요는 전력망이 이끎', '## 2. 공급은 광산이 늦음', '## 3. 재고가 얇음', '## 4. 남은 일'], heads)
        now = steady(page)
        check('접은 채 그대로, 옮긴 절을 고른 채', '1. 수요는 전력망이 이끎' in now['folded'] and now['sel'] == '요약', (now['folded'], now['sel']))

        print('[2. 재고 절을 공급 절에]')
        drag(page, '3. 재고가', '2. 공급은', 0.5)
        expect(page, '하위 절로 — 뒤의 번호도', lambda: heads()[2:] == ['## 2. 공급은 광산이 늦음', '### 2.1 재고가 얇음', '## 3. 남은 일'], heads)
        t = text()
        check('표가 캡션·자료 줄까지 함께', '표 2. 거래소 재고\n\n| 월 | 재고 |' in t and '자료: 거래소 월보 (2026)' in t and t.index('재활용은') < t.index('표 2. 거래소'), t[-700:])
        now = steady(page)
        check('들어간 절이 보인다', any('재고가 얇음' in x for x in now['nodes']) and '재고가 얇음' in now['sel'], now['sel'])
        before = text()
        # 표를 앞 절로 — 두 표의 차례가 바뀌어 번호와 참조가 맞춰진다
        page.click('.lec-docmap [data-dm-level="all"]')
        steady(page)
        page.click('.lec-docmap [data-dm-act="fit"]')
        steady(page)
        drag(page, '표 2.', '요약', 0.5)
        expect(page, '표를 요약에 — 번호가 바뀌고', lambda: '표 1. 거래소 재고' in text() and '표 2. 용도별 수요' in text(), lambda: re.findall(r'^표 .*$', text(), re.M))
        check('본문의 참조도 따라간다', '([표 1](#표-1))' in text() and '- [표 2](#표-2)의 수요와' in text(), re.findall(r'\[표.*?\)', text()))
        steady(page)
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Control+z')
        expect(page, '한 번에 되돌린다', lambda: text() == before, lambda: text()[:900])
        steady(page)

        print('[3. 요약을 쓴다]')
        pick(page, '석 달로')
        edit(page, 'Shift+Enter')
        page.keyboard.insert_text('9월에 30%를 먼저')
        page.evaluate("() => { const a = document.activeElement; a.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', isComposing: true, bubbles: true, cancelable: true })); }")
        check('한글 조합 중의 Enter 는 칸을 닫지 않는다', page.evaluate(NOW)['edit'] == '9월에 30%를 먼저', page.evaluate(NOW)['edit'])
        page.keyboard.insert_text(' 삼')
        page.keyboard.press('Shift+Enter')
        page.keyboard.insert_text('값이 11,000달러 아래면 앞당김')
        page.keyboard.press('Tab')
        page.wait_for_timeout(50)
        page.keyboard.press('Shift+Enter')
        page.keyboard.insert_text('재고가 20만 톤 아래여도')
        page.keyboard.press('Enter')
        want = '- 석 달로 나눠 삼\n- 9월에 30%를 먼저 삼\n  - 값이 11,000달러 아래면 앞당김\n  - 재고가 20만 톤 아래여도\n'
        expect(page, '셋이 이어서 들어간다 — 둘은 하위에', lambda: want in text(), lambda: text().split('요약\n')[1][:260])
        steady(page)

        print('[4. 근거의 차례와 군더더기]')
        pick(page, '재활용은')
        for _ in range(2):
            page.keyboard.press('Alt+ArrowUp')
        expect(page, '두 번 올린다 — 하위가 있는 형제를 넘어', lambda: '- 재활용은 그대로임\n- 새 광산의 가동이 밀림\n  - 칠레 두 곳\n  - 페루 한 곳\n- 제련 수수료' in text(), lambda: text().split('공급은')[1][:240])
        steady(page)
        pick(page, '새 광산')
        page.keyboard.press('Space')
        steady(page)
        page.keyboard.press('Alt+ArrowDown')
        expect(page, '접은 가지는 하위까지', lambda: '- 제련 수수료가 낮음\n- 새 광산의 가동이 밀림\n  - 칠레 두 곳\n  - 페루 한 곳\n- 참고로' in text(), lambda: text().split('공급은')[1][:240])
        now = steady(page)
        check('접힌 채', now['folded'] == ['새 광산의 가동이 밀림'], now['folded'])
        pick(page, '참고로')
        page.keyboard.press('Delete')
        expect(page, '군더더기를 지운다', lambda: '참고로' not in text())
        now = steady(page)
        check('지운 뒤 가까운 가지를 고른 채', now['sel'] != '' and now['sel'] in now['nodes'], now['sel'])

        print('[5. 글 옆에 놓고]')
        page.keyboard.press('Alt+g')
        page.wait_for_timeout(200)
        page.click('#lec-docmap-mode [data-mode="split"]')
        steady(page)
        check('글에 그대로 있다', page.evaluate("() => ['9월에 30%를 먼저 삼', '재고가 20만 톤 아래여도'].every((x) => window.__S.pane.view.textContent.includes(x))"))
        page.evaluate("() => [...window.__S.pane.view.querySelectorAll('li')].find((x) => x.textContent.startsWith('전기차는')).scrollIntoView({ block: 'center' })")
        page.wait_for_timeout(200)
        page.locator('.lec-pane:visible .lec-scroll li', has_text='전기차는').first.click()
        page.wait_for_timeout(200)
        page.keyboard.press('Enter')
        until(page, "() => !!document.activeElement?.closest('.lec-line-edit')")
        page.keyboard.press('End')
        page.keyboard.type(' (8월)')
        page.keyboard.press('Control+s')
        expect(page, '글에서 고치면 가지도', lambda: '전기차는 기대보다 느림 (8월)' in (page.evaluate(NOW) or {}).get('nodes', []), lambda: page.evaluate(NOW)['nodes'])
        steady(page)
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Control+z')
        expect(page, '마인드맵에서 Ctrl+Z — 글에서 한 것부터', lambda: '(8월)' not in text() and '참고로' not in text(), lambda: text()[400:900])
        steady(page)

        print('[6. 되돌리기와 다시 하기]')
        end = text()
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        for _ in range(16):
            page.keyboard.press('Control+z')
        check('빠르게 여러 번 — 아침의 초안까지', until(page, lambda: text() == DRAFT, ms=15000), text()[:1500])
        steady(page)
        for _ in range(16):
            page.keyboard.press('Control+y')
        check('다시 끝까지', until(page, lambda: text() == end, ms=15000), text()[-900:])
        steady(page)

        print('[7. Claude 와 함께]')
        pick(page, '환율 시나리오')
        edit(page)
        page.keyboard.insert_text(' (1,350원')
        mine = text()
        doc.write_bytes((mine.rstrip('\n') + '\n\n## 4. 위험\n\n- 중국 수요가 꺾일 수 있음\n').encode('utf-8'))
        expect(page, 'Claude 가 더한 절이 마인드맵에', lambda: any('위험' in x for x in (page.evaluate(NOW) or {}).get('nodes', [])), ms=12000)
        check('쓰던 칸은 그대로', page.evaluate(NOW)['edit'] == '환율 시나리오를 더함 (1,350원', page.evaluate(NOW)['edit'])
        page.keyboard.insert_text(' 기준)')
        page.keyboard.press('Enter')
        expect(page, '둘 다 남는다', lambda: '- 환율 시나리오를 더함 (1,350원 기준)' in text() and '## 4. 위험' in text(), lambda: text()[-220:])
        now = steady(page)
        page.keyboard.press('Control+`')
        page.wait_for_selector('.xterm', timeout=15000)
        until(page, lambda: '>' in page.evaluate(TERM_TEXT, 0), ms=20000)
        steady(page)
        pick(page, '환율 시나리오')
        page.keyboard.press('Shift+ArrowRight')
        at = text().split('\n').index('- 환율 시나리오를 더함 (1,350원 기준)') + 1
        expect(page, '고친 가지를 Claude 에게', lambda: f'구리-구매-검토.md{at}행' in ''.join(page.evaluate(TERM_TEXT, 0).split()), lambda: (at, page.evaluate(TERM_TEXT, 0)[-200:]), ms=10000)
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Control+z')
        expect(page, 'Claude 가 고친 뒤에도 내가 한 것은 되돌아온다', lambda: '- 환율 시나리오를 더함\n' in text() and '## 4. 위험' in text(), lambda: text()[-220:])
        page.keyboard.press('Control+y')
        steady(page)

        print('[8. 저녁 — 글로 읽는다]')
        page.click('#lec-docmap-mode [data-mode="text"]')
        page.wait_for_timeout(400)
        check('제목의 번호가 차례대로', [h.split()[1] for h in heads() if h.startswith('## ')] == ['요약', '1.', '2.', '3.', '4.'], heads())
        check('두 줄씩 빈 곳이 없다', '\n\n\n' not in text())
        dead = page.evaluate("() => [...window.__S.pane.view.querySelectorAll('a[href^=\"#\"]')].filter((a) => !document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)))).map((a) => a.textContent)")
        check('참조 링크가 모두 제 표로', dead == [], dead)
        check('화면 오류가 없다', not extra, extra)
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False)
finally:
    stop(server, base)
report()
