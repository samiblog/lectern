"""시나리오 — 마인드맵을 날마다 쓰는 연구원 (D225). 지도는 크고, Claude 가 수시로 고치고, 사람도 직접 고친다.
1. 아주 큰 지도(하위 질문 150)도 오래 걸리지 않고, 노드는 사백에서 끊는다.
2. 실제에 가까운 큰 지도(하위 질문 마흔) — 아래 항목은 접혀 읽을 만한 크기, 동그라미로 펼치고 절을 접는다.
3. 작은 지도를 새 문서 탭에 — 두 탭의 마인드맵이 따로, 모두 펼치기에서도 둘 다 그려진다.
4. 확대해 둔 채 Claude 가 지도를 고친다 — 새 노드는 생기되 확대·자리는 그대로, 맞추기로 다시 전체.
5. 사람이 전체 편집(Ctrl+E)으로 하위 질문을 더하고 저장 — 마인드맵에 바로.
6. 찾기(Ctrl+F)는 문서만 — 마인드맵의 글은 세지 않는다. 마인드맵의 글을 누른 뒤에도 PageDown 은 문서를 넘긴다.
7. 자유로운 지도(제목 없이 목록만)·질문도 제목도 없는 지도.
8. 지도의 이름을 바꿔도 마인드맵이 따라오고, 밖에서 지도를 지우면 마인드맵도 걷힌다.
9. 어두운 스타일·좁은 창."""
import json
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scenrsc-'))
proj = base / '거시 전망'
config = base / 'config'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


write(proj / '자료' / '물가.md', '# 물가\n\n물가가 오른다.\n')
write(proj / '자료' / '금리.md', '# 금리\n\n금리는 그대로.\n')
big = ['---', 'lectern: research', 'question: 내년 성장률은 2% 를 넘나?', '---', '', '# 내년 성장률', '', '## 평가 기준', '', '- 잠재성장률 대비', '- 수출 기여도', '', '## 하위 질문', '']
for i in range(150):
    link = f' — [물가](../자료/물가.md)' if i % 10 == 0 else ''
    big += [f'- Q{i + 1} 부문 {i + 1} 의 기여{link}', f'  - Q{i + 1}-1 수요', f'  - Q{i + 1}-2 공급']
big += ['', '## 답', '', '## 기록', '', '- 2026-11-01 시작']
write(proj / '리서치' / '성장률.md', '\n'.join(big) + '\n')
# 실제에 가까운 큰 지도 — 하위 질문 마흔 (항목마다 아래 항목 둘), 다섯 번째마다 연결, 답 다섯, 기록 서른
mid = ['---', 'lectern: research', 'question: 다음 분기 소비는 살아나나?', '---', '', '# 분기 소비 전망', '', '## 평가 기준', '', '- 실질소득', '- 소비심리', '- 신용 여건', '', '## 하위 질문', '']
for i in range(40):
    link = ' — [물가](../자료/물가.md)' if i % 5 == 0 else ''
    mid += [f'- Q{i + 1} 품목 {i + 1}{link}', f'  - Q{i + 1}-1 수요', f'  - Q{i + 1}-2 가격']
mid += ['', '## 답', ''] + [f'- 답 {i + 1}' for i in range(5)] + ['', '## 기록', ''] + [f'- 2026-10-{i + 1:02d} 기록 {i + 1}' for i in range(30)]
write(proj / '리서치' / '분기-소비.md', '\n'.join(mid) + '\n')
SMALL = """---
lectern: research
question: 금리는 언제 내리나?
---

# 금리 경로

## 평가 기준

- 물가 상승률이 목표에 닿는지

## 하위 질문

- Q1 물가는 — [물가](../자료/물가.md)
- Q2 고용은

## 답
"""
write(proj / '리서치' / '금리.md', SMALL)
write(proj / '리서치' / '메모-지도.md', '---\nlectern: research\nquestion: 환율은 어디로?\n---\n\n- 달러 강세\n  - 금리 차\n- 무역 수지 — [금리](../자료/금리.md)\n')
write(proj / '리서치' / '빈-머리.md', '---\nlectern: research\n---\n\n- 생각만 적어 둔다\n')
# 실제 Claude Code 가 '질문 세우기 요청' 으로 채운 지도 (2026-11-30, claude -p — 평가 기준·잠정 목차의 항목이 길다)
write(proj / '리서치' / '선복.md', "---\nlectern: research\nquestion: 선복 과잉은 언제 풀리나?\n---\n\n# 선복 과잉은 언제 풀리나\n\n## 질문\n\n- 핵심 질문: 선복 과잉은 언제 풀리나?\n\n## 평가 기준\n\n- 범위: 컨테이너선 시장 (가진 자료가 SCFI·TEU 기준). 벌크선·탱커는 다루지 않는다\n- '풀린다'의 뜻(잠정): 연간 수요 증가율이 선복 증가율을 웃돌기 시작하는 해. 운임·용선료·계선율이 같은 방향인지로 확인한다\n- 답의 모양: 해소 시점을 연도(가능하면 반기)로, 기준·낙관·비관 시나리오마다 전제와 함께 적는다\n- 근거의 조건: 수치는 출처와 기준 연월이 있고 코드로 다시 계산한 것만. 전망치는 기관 둘 이상을 대조하고, 사실·해석·가정을 구분한다\n- 답이 바뀌는 조건(홍해 통항 정상화, 발주 급증 등)을 답과 함께 적는다\n\n## 하위 질문\n\n- Q1 지금 과잉은 얼마나 큰가, 운임이 오르는데도 과잉이라 할 수 있나 — [시장 동향](../시장-동향.md), [운임 자료](../data/운임.csv)\n- Q2 신조선 인도는 언제까지 얼마나 이어지나 (수주잔량·인도 일정) — [인도 자료](../data/인도.csv)\n- Q3 선복은 얼마나 빠지나 (해체, 감속 운항, 환경 규제, 계선)\n- Q4 물동량 수요는 얼마나 늘어나나 (지역별 물동량, 운송 거리)\n- Q5 홍해 우회가 끝나면 묶여 있던 선복이 얼마나 풀려나오나 — [시장 동향](../시장-동향.md)\n- Q6 과거의 과잉 국면은 무엇으로, 얼마 만에 풀렸나\n- Q7 Q2~Q5를 합치면 시나리오별로 수급이 균형에 닿는 때는 언제인가\n\n## 잠정 목차\n\n1. 요약 — 해소 시점 한 문장과 시나리오 표\n2. 지금 과잉의 크기 (Q1)\n3. 공급: 인도와 퇴출 (Q2·Q3)\n4. 수요와 홍해 변수 (Q4·Q5)\n5. 과거 국면과의 비교 (Q6)\n6. 시나리오별 해소 시점 (Q7)\n7. 위험 요인과 지켜볼 지표\n8. 부록: 자료와 계산 방법\n\n## 답\n\n## 산출물\n\n## 기록\n\n- 2026-11-30 리서치를 시작함\n- 2026-11-30 평가 기준·하위 질문·잠정 목차 초안을 씀\n".replace('../시장-동향.md', '../자료/물가.md').replace('../data/운임.csv', '../자료/금리.md').replace('../data/인도.csv', '../자료/물가.md'))
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'research_mindmap': True}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
MM = """() => { const m = window.__S?.pane?.scroller?.querySelector(':scope > .rs-mm'); if (!m) return null;
  return { nodes: m.querySelectorAll('g.markmap-node').length, texts: [...m.querySelectorAll('foreignObject')].map((f) => f.textContent.trim()), links: [...m.querySelectorAll('a.mm-link')].map((a) => a.dataset.path),
    root: m.querySelector('.mm-root')?.textContent, t: m.querySelector('svg.rs-mm-svg > g')?.getAttribute('transform'), w: m.querySelector('svg.rs-mm-svg').getBoundingClientRect().width }; }"""


def open_doc(page, path, new_tab=False):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)}{', newTab: true' if new_tab else ''} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{path}', ms=10000)
    page.wait_for_timeout(300)


def steady(page):
    last = None
    for _ in range(40):
        page.wait_for_timeout(150)
        now = (page.evaluate(MM) or {}).get('t')
        if now and now == last:
            return now
        last = now
    return last


def node(page, text):
    """마인드맵에서 글이 text 인 노드 (g.markmap-node)"""
    return page.locator('.rs-mm:visible g.markmap-node', has=page.locator('foreignObject', has_text=text)).first


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 950})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[1. 아주 큰 지도 — 하위 질문 150]')
        t0 = time.time()
        open_doc(page, '리서치/성장률.md')
        mm = until(page, lambda: (m := page.evaluate(MM)) and 'Q132 부문 132 의 기여' in m['texts'] and m, ms=20000)
        took = time.time() - t0
        check('아주 큰 지도도 몇 초 안에 — 노드 사백에서 끊는다 (Q132 까지, 그 뒤는 …)', mm and took < 8 and not any(x.startswith('Q133 ') for x in mm['texts']), (mm and mm['nodes'], round(took, 1)))
        check('끊기 전까지의 연결 열넷', mm and len(mm['links']) == 14 and set(mm['links']) == {'자료/물가.md'}, mm and len(mm['links']))

        print('[2. 실제에 가까운 큰 지도 — 접고 펼친다]')
        open_doc(page, '리서치/분기-소비.md')
        mm = until(page, lambda: (m := page.evaluate(MM)) and m['root'] == '다음 분기 소비는 살아나나?' and m, ms=15000)
        t_fit = steady(page)
        check('잎이 많으면 항목의 아래 항목은 접혀 있다 — 하위 질문 마흔·연결 여덟이 보인다', mm and 'Q1-1 수요' not in mm['texts'] and 'Q40 품목 40' in mm['texts']
              and len(mm['links']) == 8 and '기록 1' not in mm['texts'], mm and (mm['nodes'], len(mm['links'])))
        scale = float(t_fit.split('scale(')[1].rstrip(')')) if t_fit and 'scale(' in t_fit else 0
        check('맞춘 크기가 읽을 만하다 (글이 너무 작지 않게)', scale >= 0.3, t_fit)
        node(page, 'Q1 품목 1').locator('circle').click()
        expect(page, '항목의 동그라미를 누르면 그 아래 항목이 펼쳐진다', lambda: 'Q1-1 수요' in page.evaluate(MM)['texts'], lambda: page.evaluate(MM)['nodes'])
        before = page.evaluate(MM)['nodes']
        node(page, '하위 질문').locator('circle').click()
        expect(page, '하위 질문을 접으면 그 아래가 걷힌다', lambda: page.evaluate(MM)['nodes'] < 20, lambda: page.evaluate(MM)['nodes'])
        node(page, '하위 질문').locator('circle').click()
        expect(page, '다시 펼치면 돌아온다', lambda: page.evaluate(MM)['nodes'] == before, lambda: page.evaluate(MM)['nodes'])

        print('[2-2. 실제 Claude 가 채운 지도 — 긴 항목이 많다]')
        open_doc(page, '리서치/선복.md')
        mm = until(page, lambda: (m := page.evaluate(MM)) and m['root'] == '선복 과잉은 언제 풀리나?' and m, ms=15000)
        t_cc = steady(page)
        k = float(t_cc.split('scale(')[1].rstrip(')')) if t_cc and 'scale(' in t_cc else 0
        mm = page.evaluate(MM)
        check('작으면 하위 질문만 펼쳐 둔다 — 일곱이 읽을 만한 크기로, 평가 기준·잠정 목차는 접힘', k >= 0.7 and sum(1 for x in mm['texts'] if x.startswith('Q')) == 7
              and not any(x.startswith('범위') for x in mm['texts']), (round(k, 2), mm['nodes']))
        node(page, '평가 기준').locator('circle').click()
        expect(page, '평가 기준의 동그라미를 누르면 펼쳐진다', lambda: any(x.startswith('범위') for x in page.evaluate(MM)['texts']))

        print('[3. 작은 지도를 새 문서 탭에 — 모두 펼치기]')
        open_doc(page, '리서치/금리.md', new_tab=True)
        small = until(page, lambda: (m := page.evaluate(MM)) and m['root'] == '금리는 언제 내리나?' and m, ms=15000)
        check('새 문서 탭의 마인드맵', small and small['links'] == ['자료/물가.md'], small)
        page.click('#lec-doctab-spread')
        page.wait_for_timeout(1200)
        widths = page.evaluate("() => [...document.querySelectorAll('.rs-mm svg.rs-mm-svg')].map((s) => Math.round(s.getBoundingClientRect().width))")
        check('모두 펼치기 — 두 칸의 마인드맵이 둘 다 그려진다', len(widths) == 2 and min(widths) > 150, widths)
        page.click('#lec-doctab-spread')
        page.wait_for_timeout(600)

        print('[4. 확대해 둔 채 Claude 가 고친다]')
        t_fit = steady(page)
        box = page.locator('.rs-mm:visible svg.rs-mm-svg').bounding_box()
        page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
        page.keyboard.down('Control')
        page.mouse.wheel(0, -300)
        page.keyboard.up('Control')
        t_zoom = steady(page)
        time.sleep(1.1)
        write(proj / '리서치' / '금리.md', SMALL.replace('- Q2 고용은\n', '- Q2 고용은\n- Q3 집값은 — [금리](../자료/금리.md)\n'))
        mm = until(page, lambda: (m := page.evaluate(MM)) and 'Q3 집값은 — 금리' in m['texts'] and m, ms=15000)
        t_after = steady(page)
        check('Claude 가 더한 하위 질문이 마인드맵에', bool(mm), page.evaluate(MM) and page.evaluate(MM)['texts'])
        check('확대해 둔 것은 그대로 — 저절로 맞추지 않는다', t_zoom != t_fit and t_after == t_zoom, (t_fit, t_zoom, t_after))
        page.locator('.rs-mm:visible [data-mm="fit"]').click()
        check('맞추기로 다시 전체', steady(page) != t_zoom)

        print('[5. 사람이 전체 편집으로 고친다]')
        page.locator('#lec-view h1').click()
        page.keyboard.press('Control+e')
        page.wait_for_selector('.CodeMirror', timeout=15000)
        page.evaluate("() => { const cm = document.querySelector('.CodeMirror').CodeMirror; cm.setValue(cm.getValue().replace('- Q2 고용은\\n', '- Q2 고용은\\n  - Q2-1 실업률\\n')); }")
        page.keyboard.press('Control+s')
        page.wait_for_timeout(600)
        page.keyboard.press('Control+e')
        page.wait_for_selector('.CodeMirror', state='detached', timeout=10000)
        expect(page, '저장하면 마인드맵에 Q2-1', lambda: 'Q2-1 실업률' in (page.evaluate(MM) or {}).get('texts', []), lambda: page.evaluate(MM), ms=15000)

        print('[6. 찾기와 키는 문서의 것]')
        page.keyboard.press('Control+f')
        page.wait_for_selector('#lec-find-input', state='visible')
        page.fill('#lec-find-input', '고용은')
        cnt = until(page, lambda: page.text_content('#lec-find-count') or None)
        check('찾기는 문서만 — 마인드맵의 같은 글은 세지 않는다', cnt == '1/1', cnt)
        page.keyboard.press('Escape')
        node(page, 'Q2 고용은').locator('foreignObject span[data-line]').click()
        page.wait_for_timeout(500)
        sc = page.evaluate("() => window.__S.pane.scroller.scrollTop")
        focused = page.evaluate("() => document.activeElement === window.__S.pane.scroller")
        page.keyboard.press('PageUp')
        page.wait_for_timeout(500)
        check('마인드맵의 글을 누르면 초점은 문서에 — PageUp 이 문서를 넘긴다', focused and page.evaluate("() => window.__S.pane.scroller.scrollTop") < sc, (focused, sc))

        print('[7. 자유로운 지도 · 질문도 제목도 없는 지도]')
        open_doc(page, '리서치/메모-지도.md')
        free = until(page, lambda: (m := page.evaluate(MM)) and m['root'] == '환율은 어디로?' and m, ms=15000)
        check('제목 없이 목록만 — 항목이 바로 가지, 아래 항목도', free and {'달러 강세', '금리 차', '무역 수지 — 금리'} <= set(free['texts']) and free['links'] == ['자료/금리.md'], free)
        open_doc(page, '리서치/빈-머리.md')
        bare = until(page, lambda: (m := page.evaluate(MM)) and m['root'] == '빈-머리' and m, ms=15000)
        check('질문도 제목도 없으면 파일 이름이 가운데 — 앞 지도의 노드는 남지 않는다', bare and bare['texts'] == ['생각만 적어 둔다', '빈-머리'] or (bare and sorted(bare['texts']) == sorted(['생각만 적어 둔다', '빈-머리'])), bare)

        print('[8. 이름 바꾸기 · 밖에서 지우기]')
        open_doc(page, '리서치/금리.md')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('rename', { path: '리서치/금리.md' }))")
        page.wait_for_selector('#lec-rename:not([hidden])')
        page.fill('#lec-rename-input', '금리-경로.md')
        page.keyboard.press('Enter')
        expect(page, '이름을 바꾸면 그 문서 그대로, 마인드맵도', lambda: page.evaluate(VIEW) == 'doc|리서치/금리-경로.md' and (page.evaluate(MM) or {}).get('root') == '금리는 언제 내리나?', lambda: [page.evaluate(VIEW), page.evaluate(MM)], ms=15000)
        open_doc(page, '리서치/분기-소비.md')
        until(page, lambda: page.evaluate(MM), ms=10000)
        (proj / '리서치' / '분기-소비.md').unlink()
        expect(page, '밖에서 지우면 막대와 마인드맵이 걷힌다', lambda: page.evaluate("() => !window.__S.pane.scroller.querySelector(':scope > .rs-mm') && !window.__S.pane.scroller.querySelector(':scope > .rs-bar')"), ms=15000)

        print('[9. 어두운 스타일 · 좁은 창]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ theme: 'dark' }))")
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: '리서치/금리-경로.md' }))")
        page.reload()
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        open_doc(page, '리서치/금리-경로.md')
        until(page, lambda: page.evaluate(MM), ms=15000)
        colors = page.evaluate("() => { const m = window.__S.pane.scroller.querySelector(':scope > .rs-mm'); return [getComputedStyle(m.querySelector('.mm-root')).color, getComputedStyle(window.__S.pane.view).color, getComputedStyle(m).backgroundColor]; }")
        check('어두운 스타일 — 마인드맵의 글자는 문서 글자색', colors[0] == colors[1], colors)
        page.set_viewport_size({'width': 820, 'height': 760})
        page.wait_for_timeout(1200)
        fit = page.evaluate("() => { const m = window.__S.pane.scroller.querySelector(':scope > .rs-mm'); const r = m.getBoundingClientRect(); return { right: r.right, vw: innerWidth, h: r.height }; }")
        check('좁은 창 — 마인드맵이 창 안에', fit['right'] <= fit['vw'] and fit['h'] >= 250, fit)
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
