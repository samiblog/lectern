"""시나리오 — 리서치 지도 (D219), 사람의 쓰임대로 (Claude 가 쓰는 것은 점검이 파일로 흉내 낸다):
1. 지도가 없는 프로젝트 — '작업' 에 리서치가 없고, AI 요청의 '새 리서치 시작 요청…' 으로 시작한다. Claude 가 지도를 만들면 목록·막대가 저절로.
2. 넓게 쌓기 — Claude 가 자료를 모아 링크를 더하면 연결 수·빈 곳이 따라온다. 질문을 바꾸면 막대의 질문도.
3. 소유하지 않음 — 두 번째 리서치가 같은 자료를 가리키면 상태줄 '리서치 2', 한 지도를 지워도 자료는 그대로이고 '리서치 1'. 자료의 이름이 바뀌면 지도에 '없는 연결'.
4. 하위 폴더의 지도·폴더 링크·자유로운 지도(절 없음).
5. 연결 150개 — 메뉴는 60개와 '…더', 종합 요청은 150개 모두.
6. 영어 화면 · 좁은 창."""
import json
import os
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen115-'))
proj = base / '원자재'
config = base / 'config'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


write(proj / 'README.md', '# 원자재 리서치\n\n지도가 아직 없다.\n')
write(proj / 'data' / '구리-가격.csv', '월,가격\n1,9000\n2,9100\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

V = "const v = window.__S?.pane?.scroller?.querySelector(':scope > .rs-bar');"
BAR = "() => { " + V + " return v ? { q: v.querySelector('.rs-q').textContent, links: v.querySelector('.rs-links').textContent, gaps: [...v.querySelectorAll('.rs-gap')].map((g) => g.textContent), w: [v.scrollWidth, v.clientWidth] } : null; }"
KINDS = "() => [...document.querySelectorAll('#lec-work .kind-head')].map((b) => b.dataset.kind + ':' + (b.querySelector('.n')?.textContent || ''))"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim()) : null; }"
ST = "() => { const b = document.querySelector('#lec-st-research'); return b && !b.hidden ? b.textContent.trim() : ''; }"
VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"

MAP1 = """---
lectern: research
question: 구리 가격은 3분기에 오를까?
---

# 구리 가격 3분기

## 평가 기준
- 거래소 재고와 가격으로

## 하위 질문
- Q1 가격 흐름 — [구리 가격](../data/구리-가격.csv)
- Q2 재고

## 답
"""


def open_doc(page, path, kind='doc'):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: {json.dumps(kind)}, path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'{kind}|{path}', ms=10000)
    page.wait_for_timeout(300)


def bar(page, ms=12000):
    return until(page, lambda: page.evaluate(BAR), ms=ms)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 950})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))

        def boot():
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
            page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")

        boot()
        print('[1. 지도가 없는 프로젝트에서 시작]')
        page.click('#lec-work-head')
        kinds = until(page, lambda: page.evaluate(KINDS) or None)
        check("'작업' 에 리서치가 없다 (지도가 없으면)", kinds and not any(k.startswith('research') for k in kinds), kinds)
        page.click('#lec-btn-ai')
        page.wait_for_selector('#lec-menu:not([hidden])')
        page.locator('#lec-menu button[data-i]', has_text='새 리서치 시작 요청…').click()
        got = page.evaluate('() => window.__pasted')[-1]
        check('새 리서치 시작 요청 — 이어서 질문을 적는다', got.endswith('질문: ') and 'lectern: research' in got, got)
        write(proj / '리서치' / '구리-3분기.md', MAP1)   # Claude 가 지도를 만든다
        expect(page, "Claude 가 지도를 만들면 '작업' 에 리서치 1", lambda: any(k == 'research:1' for k in page.evaluate(KINDS)), lambda: page.evaluate(KINDS), ms=15000)
        open_doc(page, '리서치/구리-3분기.md')
        got = bar(page)
        check('막대 — 질문·연결 1·연결 없는 하위 질문 1·답이 비었다', got and got['q'] == '구리 가격은 3분기에 오를까?' and got['links'] == '연결 1'
              and got['gaps'] == ['연결 없는 하위 질문 1', '답이 비었습니다'], got)

        print('[2. 넓게 쌓기 — Claude 가 자료를 모으고 링크를 더한다]')
        time.sleep(1.1)
        write(proj / 'data' / '재고.csv', '월,재고\n1,250\n')
        write(proj / '리서치' / '구리-3분기.md', MAP1.replace('- Q2 재고', '- Q2 재고 — [거래소 재고](../data/재고.csv)'))
        expect(page, '링크를 더하면 연결 2, 하위 질문의 빈 곳이 없어진다', lambda: (page.evaluate(BAR) or {}).get('links') == '연결 2' and page.evaluate(BAR)['gaps'] == ['답이 비었습니다'], lambda: page.evaluate(BAR), ms=15000)
        time.sleep(1.1)
        text = (proj / '리서치' / '구리-3분기.md').read_text(encoding='utf-8')
        write(proj / '리서치' / '구리-3분기.md', text.replace('question: 구리 가격은 3분기에 오를까?', 'question: 3분기 구리 구매를 앞당겨야 하나?').replace('## 평가 기준', '## 질문\n- 바뀐 질문: 가격 전망 → 구매 시점 (까닭: 결정이 필요한 것은 시점)\n\n## 평가 기준'))
        expect(page, '질문을 바꾸면 막대의 질문도', lambda: (page.evaluate(BAR) or {}).get('q') == '3분기 구리 구매를 앞당겨야 하나?', lambda: page.evaluate(BAR), ms=15000)

        print('[3. 소유하지 않음 — 두 리서치가 한 자료를]')
        write(proj / '공급-리서치.md', '---\nlectern: research\nquestion: 공급은 언제 풀리나\n---\n\n# 공급\n\n- [재고](data/재고.csv)\n')
        expect(page, "'작업' › 리서치 2", lambda: any(k == 'research:2' for k in page.evaluate(KINDS)), lambda: page.evaluate(KINDS), ms=15000)
        open_doc(page, 'data/재고.csv', 'code')
        expect(page, '자료를 열면 상태줄 리서치 2', lambda: page.evaluate(ST) == '리서치 2', lambda: page.evaluate(ST), ms=10000)
        (proj / '공급-리서치.md').unlink()   # 지도 하나를 지운다
        expect(page, '지도를 지워도 자료는 그대로 — 리서치 1', lambda: page.evaluate(ST) == '리서치 1' and (proj / 'data' / '재고.csv').exists(), lambda: page.evaluate(ST), ms=15000)
        os.replace(proj / 'data' / '재고.csv', proj / 'data' / '거래소-재고.csv')   # 자료의 이름이 바뀐다
        open_doc(page, '리서치/구리-3분기.md')
        expect(page, "자료 이름이 바뀌면 지도에 '없는 연결 1' — 고치는 것은 사람·Claude", lambda: '없는 연결 1' in ((page.evaluate(BAR) or {}).get('gaps') or []), lambda: page.evaluate(BAR), ms=15000)

        print('[4. 하위 폴더의 지도 · 폴더 링크 · 자유로운 지도]')
        write(proj / '깊은' / '곳' / '자유.md', '---\nlectern: research\n---\n\n# 자유롭게 적는 지도\n\n생각나는 대로. [자료 폴더](../../data/) · [위의 README](../../README.md)\n')
        until(page, lambda: any(k == 'research:2' for k in page.evaluate(KINDS)), ms=15000)
        open_doc(page, '깊은/곳/자유.md')
        got = bar(page)
        check('자유로운 지도 — 질문·평가 기준이 없다는 것과 답은 아직만 (하위 질문 절이 없어 그 빈 곳은 말하지 않는다)', got and got['gaps'] == ['질문이 없습니다 — 머리 설정의 question', '평가 기준이 없습니다', '답은 아직'] and got['links'] == '연결 2', got)
        page.click('.rs-bar:visible .rs-links')
        page.wait_for_selector('#lec-menu:not([hidden])')
        page.locator('#lec-menu button[data-i]', has_text='data').first.click()
        expect(page, '폴더 링크는 그 폴더의 개요로', lambda: page.evaluate(VIEW) == 'overview|data')

        print('[5. 연결 150개]')
        lines = '\n'.join(f'- [자료 {i}](data/many/{i:03d}.csv)' for i in range(150))
        for i in range(150):
            write(proj / 'data' / 'many' / f'{i:03d}.csv', 'a\n1\n')
        write(proj / '많은.md', f'---\nlectern: research\nquestion: 많은 연결\n---\n\n# 많은 연결\n\n## 평가 기준\n- 기준\n\n{lines}\n\n## 답\n- 있음\n')
        until(page, lambda: any(k == 'research:3' for k in page.evaluate(KINDS)), ms=20000)
        open_doc(page, '많은.md')
        got = bar(page, ms=15000)
        check('연결 150', got and got['links'] == '연결 150' and not got['gaps'], got)
        page.click('.rs-bar:visible .rs-links')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        check("메뉴는 60개와 '…90개 더'", items and items[0] == '연결된 것 150개' and items[-1] == '…90개 더' and len(items) == 62, (len(items or []), (items or [])[-1:]))
        page.keyboard.press('Escape')
        page.click('.rs-bar:visible .rs-ask')
        page.locator('#lec-menu button[data-i]', has_text='종합 요청').click()
        got = page.evaluate('() => window.__pasted')[-1]
        check('종합 요청은 150개 모두 — Lectern 이 고르거나 줄이지 않는다', got.count('@data/many/') == 150, got.count('@data/many/'))

        print('[6. 영어 화면 · 좁은 창]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en' }))")
        boot()
        open_doc(page, '리서치/구리-3분기.md')
        got = bar(page)
        top = page.evaluate("() => { " + V + " return v ? [v.querySelector('.rs-top > b').textContent, v.querySelector('.rs-ask').textContent] : null; }")
        check('영어: Research map · Ask Claude ▾ · 1 missing links', top == ['Research map', 'Ask Claude ▾'] and got and '1 missing links' in got['gaps'], (top, got))
        page.set_viewport_size({'width': 760, 'height': 900})
        page.wait_for_timeout(400)
        got = page.evaluate(BAR)
        check('좁은 창에서도 막대가 옆으로 넘치지 않는다', got and got['w'][0] <= got['w'][1] + 1, got and got['w'])
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'ko' }))")
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
