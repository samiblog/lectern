"""시나리오 — 리서치를 처음 쓰는 연구원 (D223·D224·D225). Claude Code 가 쓰는 것은 점검이 파일로 흉내 낸다.
1. 두 프로젝트를 오가다 한쪽을 닫는다 — 다음에 ∨ 를 열면 방금까지 쓰던 프로젝트가 맨 위.
2. 리서치 탭이 비었을 때 — 세 단계를 읽고 예제 지도를 열어 본다 (마인드맵으로 한눈에), 내 프로젝트로 돌아온다.
3. 질문을 적고 빈 지도로 시작 — 자리는 맨 위(research 폴더가 없다), 막대의 빈 곳을 보고 '질문 세우기 요청' 을 Claude 에.
4. Claude 가 지도를 채운다 — 빈 곳이 줄고, 마인드맵에 하위 질문과 연결, 연결 없는 하위 질문은 빈 곳의 색.
5. 근거를 담는다 — 리서치 줄의 ● 로 지금 리서치, Alt+C. 근거 1.
6. 두 번째 리서치는 Claude 에 시작 요청으로 — Claude 가 지도를 만들면 리서치 탭의 맨 위 (최근 순), 마인드맵도 그대로 펼쳐 있다.
7. 다시 켜도 — 마인드맵 켬과 최근 순이 남는다. 어두운 스타일에서도 마인드맵 글자가 문서 글자색.
8. 좁은 창 — 새 리서치 칸이 잘리지 않는다."""
import json
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scenrs-'))
proj = base / '해운 시장'
side = base / '참고 자료'
config = base / 'config'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


write(proj / '시장-동향.md', '# 시장 동향\n\n## 운임\n\n컨테이너 운임은 3주째 올랐다.\n\n## 선복\n\n신조선 인도가 늘었다.\n')
write(proj / 'data' / '운임.csv', '주,지수\n1,100\n2,104\n')
write(side / '용어.md', '# 용어\n\nTEU — 컨테이너 단위.\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
BAR = "() => { const b = window.__S?.pane?.scroller?.querySelector(':scope > .rs-bar'); return b ? { q: b.querySelector('.rs-q').textContent, gaps: [...b.querySelectorAll('.rs-gap')].map((g) => g.textContent), ev: b.querySelector('.rs-evidence')?.textContent } : null; }"
GROUPS = "() => [...document.querySelectorAll('#lec-basket-list .bk-group[data-group]:not([data-group=\"\"])')].map((r) => r.dataset.group)"
MM = "() => { const m = window.__S?.pane?.scroller?.querySelector(':scope > .rs-mm'); return m ? { nodes: m.querySelectorAll('g.markmap-node').length, links: [...m.querySelectorAll('a.mm-link')].map((a) => a.dataset.path), root: m.querySelector('.mm-root')?.textContent, gap: [...m.querySelectorAll('.mm-gap')].map((x) => x.textContent), fg: getComputedStyle(m.querySelector('.mm-root')).color } : null; }"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.querySelector('.label, span')?.textContent.trim() || b.textContent.trim()) : null; }"
MAP = '단기 운임.md'
FILLED = """---
lectern: research
question: 다음 달 운임은 오르나?
---

# 다음 달 운임은 오르나

## 질문

- 핵심 질문: 다음 달 운임은 오르나?

## 평가 기준

- 운임 지수의 4주 추세와 선복 증가율로 판단한다

## 하위 질문

- Q1 수요는 늘었나 — [시장 동향](시장-동향.md#운임)
- Q2 선복은 얼마나 늘었나 — [운임 자료](data/운임.csv)
- Q3 항만 적체는

## 답

## 산출물

## 기록

- {today} 리서치를 시작함
"""


def boot(page):
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")


def open_doc(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{path}', ms=10000)
    page.wait_for_timeout(300)


def research_tab(page):
    page.click('#lec-sidebar [data-tab="basket"]')
    page.wait_for_timeout(300)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1360, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        boot(page)

        print('[1. 두 프로젝트를 오가다 한쪽을 닫는다]')
        page.evaluate("(p) => import('/static/js/tabs.js').then((m) => m.openFolder(p))", str(side))
        until(page, lambda: page.locator('#lec-tablist .lec-tab').count() == 2)
        page.locator('#lec-tablist .lec-tab').nth(0).click()
        page.wait_for_timeout(300)
        page.locator('#lec-tablist .lec-tab').nth(1).click()   # 참고 자료를 마지막으로 썼다
        page.wait_for_timeout(300)
        page.locator('#lec-tablist .lec-tab', has_text='참고 자료').click(button='middle')
        until(page, lambda: page.locator('#lec-tablist .lec-tab').count() == 1)
        page.click('#lec-btn-recent')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        page.keyboard.press('Escape')
        check('∨ — 방금 닫은 참고 자료가 맨 위, 열린 해운 시장은 없다', items and items[:2] == ['최근에 쓴 프로젝트', '참고 자료'] and '해운 시장' not in items, items)

        print('[2. 리서치 탭이 비었을 때 — 예제를 먼저 본다]')
        research_tab(page)
        steps = page.evaluate("() => [...document.querySelectorAll('#lec-rs-steps li')].map((li) => li.textContent)")
        check('세 단계 — 질문·담기·막대의 요청', len(steps) == 3 and 'Alt+C' in steps[1], steps)
        page.click('#lec-rs-example')
        expect(page, '예제 지도가 열린다 (예제 프로젝트 탭)', lambda: page.evaluate(VIEW) == 'doc|research/리서치-3분기-구리-구매.md', ms=15000)
        until(page, lambda: page.evaluate(BAR), ms=10000)
        page.locator('.rs-bar:visible .rs-mm-btn').click()
        ex = until(page, lambda: (page.evaluate(MM) or {}).get('nodes', 0) > 10 and page.evaluate(MM), ms=20000)
        check('예제를 마인드맵으로 — 질문이 가운데, 연결 넷, 연결 없는 하위 질문 Q3', ex and ex['root'] == '3분기 구리 구매를 앞당겨야 하나?' and len(set(ex['links'])) == 4
              and ex['gap'] == ['Q3 재고가 얼마나 줄면 앞당기나'], ex)
        page.locator('#lec-tablist .lec-tab', has_text='해운 시장').click()
        page.wait_for_timeout(400)

        print('[3. 질문을 적고 빈 지도로 시작]')
        research_tab(page)
        page.fill('#lec-rs-q', '다음 달 운임은 오르나?')
        page.click('#lec-rs-blank')
        page.wait_for_selector('#lec-newdoc:not([hidden])')
        check('research 폴더가 없으면 자리는 맨 위', page.input_value('#lec-newdoc-folder') == '', page.input_value('#lec-newdoc-folder'))
        page.fill('#lec-newdoc-title', '단기 운임')
        page.click('#lec-newdoc-go')
        expect(page, '만든 지도를 연다', lambda: page.evaluate(VIEW) == f'doc|{MAP}', ms=10000)
        bar = until(page, lambda: page.evaluate(BAR), ms=10000)
        check('막대 — 질문, 할 일 넷', bar and bar['q'] == '다음 달 운임은 오르나?' and bar['gaps'] == ['평가 기준이 없습니다', '하위 질문이 없습니다', '연결이 없습니다', '답이 비었습니다'], bar)
        mm = until(page, lambda: page.evaluate(MM), ms=15000)
        check('마인드맵도 펼쳐 있다 — 예제에서 켠 것이 남는다, 빈 절은 비었음', mm and mm['root'] == '다음 달 운임은 오르나?', mm)
        page.click('.rs-bar:visible .rs-ask')
        page.locator('#lec-menu button[data-i]', has_text='질문 세우기 요청').first.click()
        got = until(page, lambda: page.evaluate('() => window.__pasted')[-1:] or None)
        check("'질문 세우기 요청' — 이 지도의 @경로와 함께", got and f'@{MAP}' in got[0] and '평가 기준' in got[0], got)

        print('[4. Claude 가 지도를 채운다]')
        time.sleep(1.1)
        write(proj / MAP, FILLED.replace('{today}', time.strftime('%Y-%m-%d')))
        bar = until(page, lambda: (page.evaluate(BAR) or {}).get('gaps') == ['연결 없는 하위 질문 1', '답이 비었습니다'] and page.evaluate(BAR), ms=15000)
        check('빈 곳이 줄었다 — 연결 없는 하위 질문 1·답', bool(bar), page.evaluate(BAR))
        mm = until(page, lambda: (page.evaluate(MM) or {}).get('links') == ['시장-동향.md', 'data/운임.csv'] and page.evaluate(MM), ms=15000)
        check('마인드맵에 하위 질문의 연결 둘, Q3 는 빈 곳의 색', mm and mm['gap'] == ['Q3 항만 적체는'], mm)
        page.locator('.rs-mm:visible a.mm-link', has_text='시장 동향').click()
        expect(page, '마인드맵의 연결 — 시장 동향', lambda: page.evaluate(VIEW) == 'doc|시장-동향.md')

        print('[5. 근거를 담는다]')
        research_tab(page)
        row = page.locator('#lec-basket-list .bk-group', has_text='다음 달 운임은 오르나')
        row.hover()   # ● 는 마우스를 올리면 보인다
        row.locator('.bk-here').click()
        page.wait_for_timeout(500)
        page.locator('#lec-view p', has_text='3주째').click()
        page.keyboard.press('Alt+c')
        open_doc(page, MAP)
        expect(page, '막대의 근거 1', lambda: (page.evaluate(BAR) or {}).get('ev') == '근거 1', lambda: page.evaluate(BAR))

        print('[6. 두 번째 리서치 — Claude 에 시작 요청]')
        research_tab(page)
        page.fill('#lec-rs-q', '선복 과잉은 언제 풀리나?')
        page.click('#lec-rs-ask')
        got = until(page, lambda: page.evaluate('() => window.__pasted')[-1:] or None)
        check('시작 요청 글 — 질문이 끝에, Enter 없이', got and got[0].endswith('질문: 선복 과잉은 언제 풀리나?'), got)
        time.sleep(1.1)
        write(proj / 'research' / '선복.md', '---\nlectern: research\nquestion: 선복 과잉은 언제 풀리나?\n---\n\n# 선복 과잉\n\n## 평가 기준\n\n- 인도 일정\n\n## 하위 질문\n\n- Q1 인도 일정 — [시장 동향](../시장-동향.md#선복)\n')
        groups = until(page, lambda: (page.evaluate(GROUPS) or [''])[0] == 'research/선복.md' and page.evaluate(GROUPS), ms=15000)
        check('리서치 탭 — 새 리서치가 맨 위 (최근 순)', groups == ['research/선복.md', MAP], page.evaluate(GROUPS))
        page.locator('#lec-basket-list .bk-group', has_text='선복 과잉').locator('.label').click()
        mm = until(page, lambda: (page.evaluate(MM) or {}).get('root') == '선복 과잉은 언제 풀리나?' and page.evaluate(MM), ms=15000)
        check('새 지도도 마인드맵으로', mm and mm['links'] == ['시장-동향.md'], mm)

        print('[7. 다시 켜도 — 마인드맵·최근 순, 어두운 스타일]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ theme: 'dark' }))")
        page.wait_for_timeout(400)
        boot(page)
        open_doc(page, MAP)
        mm = until(page, lambda: (page.evaluate(MM) or {}).get('nodes', 0) > 5 and page.evaluate(MM), ms=20000)
        fg = page.evaluate("() => getComputedStyle(window.__S.pane.view).color")
        check('다시 켜도 마인드맵이 펼쳐 있고, 어두운 스타일에서 글자는 문서 글자색', mm and mm['fg'] == fg, (mm and mm['fg'], fg))
        research_tab(page)
        check('최근 순 그대로', page.text_content('#lec-basket-sort') == '최근 순' and (page.evaluate(GROUPS) or [''])[0] == 'research/선복.md', page.evaluate(GROUPS))

        print('[8. 좁은 창]')
        page.set_viewport_size({'width': 760, 'height': 700})
        page.wait_for_timeout(500)
        page.evaluate("() => { const s = document.querySelector('#lec-sidebar'); if (s && getComputedStyle(s).display === 'none') document.querySelector('#lec-btn-sidebar')?.click(); }")
        page.wait_for_timeout(300)
        research_tab(page)
        fit = page.evaluate("""() => { const box = document.querySelector('#lec-rs-start'); const r = box.getBoundingClientRect(); const side = document.querySelector('#lec-basket').getBoundingClientRect();
          const btns = [...box.querySelectorAll('button')].filter((x) => !x.hidden).map((x) => x.getBoundingClientRect());
          return { inside: r.left >= side.left - 1 && r.right <= side.right + 1, btns: btns.every((x) => x.right <= r.right + 1 && x.width > 0) }; }""")
        check('새 리서치 칸과 단추가 사이드바 안에', fit['inside'] and fit['btns'], fit)
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
