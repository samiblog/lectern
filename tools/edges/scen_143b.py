"""0.143.0 사람 시나리오 둘 — 깔끔하지 않은 실제 문서로 (마인드맵 보기 D262). 팀장이 여러 사람의 글을 받아 회의를 준비하는 오후.

1. 워드에서 붙여 온 개조식 — 윈도 줄바꿈, 전각 빈칸·탭, □ ○ - ※ 와 1. 가. ① 이 섞이고, 굵은 표시로 감싼 제목, 빈 줄로 띄운 항목. 빠지는 글이 없다.
2. 서술식 의견서 — 긴 문단뿐인 글. 첫 문장으로 줄거리가 보이고, 고르면 전문.
3. 표와 그림이 많은 조사 보고서 — mermaid·코드 안의 '# ' 줄·각주·긴 제목·링크·수식. 코드 속 줄이 가지가 되지 않는다.
4. Claude 가 보고서를 쓰는 중 — 0.3초마다 파일이 자란다. 옮겨 둔 자리와 접은 것이 흔들리지 않고, 끝난 글이 모두 보인다.
5. 마인드맵만 보다가 목차·검색 결과를 누른다 — 그 가지로 간다. 찾기(Ctrl+F)는 나란히로.
6. 전체 편집(Ctrl+E)으로 여러 줄을 고쳐 저장 — 나란히로 돌아오면 고친 구조.
7. 파일 이름을 바꾼다, 같은 내용으로 다시 저장된다, 그사이 비었다가 채워진다 (동기화 프로그램).
8. 회의 — 화면을 작게 나눠 쓰고, 문서 스타일을 어둡게, 글자를 키우고, 마인드맵 스타일을 잇달아 바꾼다.
9. 인쇄·PDF — 마인드맵을 보다가 내보내도 글이 나온다.
10. 보기만 하는 예제 — 마인드맵은 보이고, 고치기를 누르면 까닭을 말한다."""
import json
import re
import tempfile
import threading
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

ROOT = Path(__file__).resolve().parents[2]
base = Path(tempfile.mkdtemp(prefix='lec-scen143b-'))
proj = base / '회의 준비'
config = base / 'config'
config.mkdir()


def put(rel, text):
    p = proj / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode('utf-8'))
    return p


WORD = '''**2026년 4분기 원료 수급 점검(안)**

**□ 추진 배경**
\u3000○ 상반기 값이 26% 올라 구매 예산을 넘김
\u3000\u3000- 1분기 9,754달러, 2분기 11,220달러
\u3000○ 재고가 얇음 (24만 톤)

**□ 검토 내용**

 ○ 공급

   - 광산 증설이 늦음
   ※ 2027년 하반기에야 가동

 ○ 수요
   - 전력망이 이끎
\t- 신흥국이 절반임

1. 추진 계획
가. 7월에 30%를 삼
나. 8월에 40%를 삼
① 값이 11,000달러 아래면 앞당김
② 재고가 23만 톤 아래면 바로 삼

끝.
'''.replace('\n', '\r\n')
PROSE = '# 구리 구매 의견\n\n' + '\n\n'.join(
    f'{i}번째 까닭은 값보다 재고에 있다. 거래소의 재고가 석 달째 줄었고, 그 폭은 지난해 같은 때의 두 배다. 이 흐름이 이어지면 가을에는 살 물량 자체가 모자랄 수 있다. '
    f'그래서 값을 기다리기보다 물량을 먼저 정해 두는 편이 낫다고 본다.' for i in ['첫', '두', '세', '네']) + '\n'
STUDY = '''# 구리 공급망 조사 — 광산에서 전선까지의 흐름과 막히는 곳을 살펴 4분기 구매 시점을 정하기 위한 기초 조사

[원자료](https://example.com/a) 를 정리했다.[^1]

## 1. 흐름

그림 1. 공급망

```mermaid
flowchart LR
  A["광산"] --> B["제련"]
```

### 1.1 막히는 곳

```python
# 이것은 제목이 아니다
- 이것도 항목이 아니다
```

- 값은 $P_t = P_{t-1}(1+g)$ 로 봄
- `제련 수수료` 가 **마이너스**임

## 2. 표

| 나라 | 비중 |
|---|---:|
| 칠레 | 24 |

자료: 조사 (2026)

> [!NOTE]
> 비중은 정광 기준임.

<!-- box -->
**박스 1. 재고란**
거래소가 쥔 물량이다.
<!-- /box -->

[^1]: 2026년 6월에 받음.
'''
put('받은 글/워드에서.md', WORD)
put('받은 글/의견서.md', PROSE)
study = put('받은 글/조사.md', STUDY)
draft = put('초안.md', '# 4분기 구매 보고\n\n## 요약\n\n- 나눠서 삼\n')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': True}, ensure_ascii=False), encoding='utf-8')

NOW = """() => { const p = window.__S?.pane; const m = p?.docmap?.box; const sw = document.querySelector('#lec-docmap-mode'); const mode = sw.hidden ? '' : sw.querySelector('[aria-pressed="true"]').dataset.mode;
  if (!m?.isConnected || m.classList.contains('dm-settling') || !m.mm?.state?.data) return { mode, nodes: [], folded: [], sel: '', line: p?.here?.line ?? 0, card: '', t: '' };
  const of = (e) => { const c = e.cloneNode(true); c.querySelectorAll('.dm-count, .katex-mathml').forEach((x) => x.remove()); return c.textContent.replace(/\\u00a0/g, ' ').trim(); };
  return { mode, nodes: [...m.querySelectorAll('.dm-n')].sort((a, b) => a.dataset.i - b.dataset.i).map(of), folded: [...m.querySelectorAll('g.markmap-fold .dm-n')].map(of), sel: of(m.querySelector('.dm-n.sel') ?? document.createElement('i')),
    look: m.look?.key, line: p.here?.line ?? 0, card: m.querySelector('.dm-card').hidden ? '' : m.querySelector('.dm-card-body').textContent, t: m.querySelector('svg.dm-svg > g').getAttribute('transform') }; }"""
ALL = "() => { const out = []; const of = (d) => { out.push(d.payload.i); d.children.forEach(of); }; const m = window.__S.pane.docmap?.box; if (m?.mm?.state?.data) of(m.mm.state.data); return out.length; }"
SHOWN = "() => { const m = window.__S.pane.docmap.box, a = m.querySelector('.dm-n.sel').getBoundingClientRect(), b = m.querySelector('.dm-svg').getBoundingClientRect(); return a.left >= b.left - 2 && a.right <= b.right + 2 && a.top >= b.top - 2 && a.bottom <= b.bottom + 2; }"


def steady(page):
    last = None
    for _ in range(60):
        page.wait_for_timeout(100)
        now = page.evaluate(NOW)
        if now['nodes'] and now == last:
            return now
        last = now
    return last


def go(page, path, line=None):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {json.dumps({'type': 'doc', 'path': path} | ({'line': line} if line else {}))}))")
    until(page, f"() => window.__S.view?.path === {json.dumps(path)} && window.__S.pane.source?.path === {json.dumps(path)}", ms=15000)
    page.wait_for_timeout(200)


def shape(page, mode):
    page.click(f'#lec-docmap-mode [data-mode="{mode}"]')
    return steady(page) if mode != 'text' else page.evaluate(NOW)


def spread_all(page):
    page.click('[data-dm-level="all"]')
    return steady(page)


def pick(page, text):
    page.evaluate("(t) => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n')].find((e) => e.textContent.replace(/\\u00a0/g, ' ').trim().startsWith(t)).click()", text)
    page.wait_for_timeout(250)


def words(text):
    """표시를 뗀 낱말들 — 마인드맵에서 빠진 글이 있는지 견준다"""
    return re.findall(r'[가-힣A-Za-z0-9,%.]{2,}', re.sub(r'[*□○※①②\u3000\t]', ' ', text))


extra = []
server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1500, 'height': 900})
        page.set_default_timeout(8000)
        page.on('pageerror', lambda e: extra.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[1. 워드에서 붙여 온 개조식]')
        go(page, '받은 글/워드에서.md')
        shape(page, 'split')
        now = spread_all(page)
        joined = ' '.join(now['nodes'])
        lost = [w for w in words(WORD) if w not in joined]
        check('빠진 글이 없다', not lost, (lost, now['nodes']))
        parents = page.evaluate("""() => { const m = window.__S.pane.docmap.box; const out = {}; const step = (d, up) => { const n = m.nodes[d.payload.i]; out[(n.text || n.name || '').replace(/\\*/g, '').trim()] = up; d.children.forEach((c) => step(c, (n.text || n.name || '').replace(/\\*/g, '').trim())); }; step(m.mm.state.data, ''); return out; }""")
        up = lambda t: next((v for k, v in parents.items() if t in k), '?')   # noqa: E731
        check('□ 아래 ○, ○ 아래 -', '추진 배경' in up('상반기 값이') and '상반기 값이' in up('1분기 9,754') and '검토 내용' in up('수요') and '공급' in up('광산 증설'), parents)
        check('윈도 줄바꿈 글자가 섞이지 않는다', '\r' not in joined)

        print('[2. 서술식 의견서]')
        go(page, '받은 글/의견서.md')
        now = shape(page, 'map')
        check('문단마다 첫 문장', [x.rstrip(' …') for x in now['nodes'][1:]] == [f'{i}번째 까닭은 값보다 재고에 있다.' for i in ['첫', '두', '세', '네']], now['nodes'])
        pick(page, '세번째')
        expect(page, '고르면 전문', lambda: '물량을 먼저 정해 두는 편이 낫다고 본다' in page.evaluate(NOW)['card'], lambda: page.evaluate(NOW)['card'][:200])

        print('[3. 표와 그림이 많은 조사]')
        go(page, '받은 글/조사.md')
        shape(page, 'split')
        now = spread_all(page)
        kinds = page.evaluate("() => window.__S.pane.docmap.box.nodes.map((n) => [n.kind, n.text ?? n.name ?? ''])")
        check('코드 속의 # 과 - 는 제목·항목이 아니다 — 코드 상자 하나', sum(k == 'code' for k, _ in kinds) == 1 and not any(k in ('head', 'item') and '이것' in str(x) for k, x in kinds), kinds)
        check('그림·표·강조글·박스글·각주가 하나씩', all(sum(t in x for x in now['nodes']) == 1 for t in ['그림 1. 공급망', '비중은 정광', '박스 1. 재고란', '각주']), now['nodes'])
        r = page.evaluate("() => { const m = window.__S.pane.docmap.box; const root = m.querySelector('.dm-root').getBoundingClientRect(), k = m.querySelector('svg.dm-svg > g').getCTM().a; return [Math.round(root.width / k), Math.round(root.height / k)]; }")
        check('긴 제목은 여러 줄로 꺾인다', r[0] <= 341 and r[1] > 40, r)

        print('[4. Claude 가 쓰는 중]')
        go(page, '초안.md')
        shape(page, 'split')
        lines = ['# 4분기 구매 보고', '', '## 요약', '', '- 나눠서 삼', '']
        stop_at = threading.Event()

        def writer():
            for i in range(1, 9):
                lines.extend([f'## {i}. 절', '', f'- 근거 {i}', f'  - 숫자 {i}', ''])
                draft.write_bytes('\n'.join(lines).encode('utf-8'))
                time.sleep(0.35)
            stop_at.set()

        th = threading.Thread(target=writer)
        th.start()
        expect(page, '쓰는 동안 가지가 자란다', lambda: any(x.startswith('2. 절') for x in page.evaluate(NOW)['nodes']), ms=12000)
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        pick(page, '요약')
        page.keyboard.press(' ')
        th.join()
        expect(page, '다 쓴 글이 모두', lambda: any(x.startswith('8. 절') for x in page.evaluate(NOW)['nodes']) or page.evaluate(ALL) >= 27, lambda: page.evaluate(NOW)['nodes'], ms=12000)
        now = steady(page)
        check('내가 접은 절은 접힌 채, 고른 가지도 그대로', '요약' in now['folded'] and now['sel'] == '요약', (now['folded'], now['sel']))
        check('가지의 수가 글과 같다', page.evaluate(ALL) == 27, page.evaluate(ALL))

        print('[5. 목차와 검색에서]')
        shape(page, 'map')
        toc = page.locator('#lec-toc a', has_text='5. 절').first
        if toc.count():
            toc.click()
            expect(page, '목차의 절을 누르면 그 가지로', lambda: page.evaluate(NOW)['sel'].startswith('5. 절') and page.evaluate(SHOWN), lambda: page.evaluate(NOW)['sel'])
            check('마인드맵은 그대로', page.evaluate(NOW)['mode'] == 'map', page.evaluate(NOW)['mode'])
        go(page, '초안.md', line=lines.index('- 근거 7') + 1)
        expect(page, '검색에서 온 줄의 가지로', lambda: page.evaluate(NOW)['sel'].startswith(('근거 7', '7. 절')), lambda: (page.evaluate(NOW)['sel'], page.evaluate(NOW)['line']))
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Control+f')
        expect(page, '찾기는 나란히로', lambda: page.evaluate(NOW)['mode'] == 'split')
        page.keyboard.type('숫자 3')
        page.keyboard.press('Enter')
        page.wait_for_timeout(300)
        page.keyboard.press('Escape')

        print('[6. 전체 편집으로]')
        page.keyboard.press('Control+e')
        until(page, "() => !!window.__S.pane.editor?.cm")
        page.evaluate("() => { const cm = window.__S.pane.editor.cm; cm.setValue(cm.getValue().replace('## 8. 절', '## 8. 남은 일').replace('- 근거 8', '- 근거 8\\n- 더한 항목')); }")
        page.keyboard.press('Control+s')
        page.wait_for_timeout(400)
        page.keyboard.press('Control+e')
        expect(page, '저장하고 돌아오면 고친 구조', lambda: any(x.startswith('8. 남은 일') for x in page.evaluate(NOW)['nodes']) and page.evaluate(ALL) == 28, lambda: (page.evaluate(NOW)['nodes'], page.evaluate(ALL)), ms=10000)

        print('[7. 이름 바꾸기와 동기화]')
        fold = steady(page)['folded']
        same = draft.read_bytes()
        draft.write_bytes(same)
        page.wait_for_timeout(1500)
        check('같은 내용으로 다시 저장돼도 그대로', steady(page)['folded'] == fold)
        draft.write_bytes(b'')
        page.wait_for_timeout(1200)
        draft.write_bytes(same)
        expect(page, '비었다가 채워져도 다시 그린다', lambda: page.evaluate(ALL) == 28, lambda: page.evaluate(ALL), ms=12000)
        page.evaluate("() => import('/static/js/rename.js').then((m) => m.askRename('초안.md'))")
        page.wait_for_selector('.rename input, #lec-rename input, dialog input', timeout=5000)
        box = page.locator('#lec-rename input, .rename input, dialog input').first
        box.fill('4분기-보고.md')
        box.press('Enter')
        until(page, "() => window.__S.view?.path === '4분기-보고.md'", ms=8000)
        page.wait_for_timeout(600)
        now = page.evaluate(NOW)
        check('이름을 바꿔도 화면이 성하다', now['mode'] in ('split', 'text') and not extra, (now['mode'], extra))
        shape(page, 'split')
        check('새 이름의 문서로 그린다', page.evaluate("() => window.__S.pane.docmap.box.dataset.path") == '4분기-보고.md')

        print('[8. 회의]')
        shape(page, 'map')
        page.set_viewport_size({'width': 900, 'height': 620})
        page.select_option('#lec-theme', 'dark') if page.locator('#lec-theme option[value="dark"]').count() else None
        page.wait_for_timeout(500)
        now = steady(page)
        check('작은 화면·어두운 스타일에서도 고른 가지가 보인다', page.evaluate(SHOWN), now['t'])
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('s')
        for k in ['ArrowRight'] * 7 + ['ArrowLeft'] * 3 + ['ArrowDown', 'ArrowUp']:
            page.keyboard.press(k)
        page.keyboard.press('Enter')
        now = steady(page)
        check('빠르게 바꿔도 마지막에 고른 스타일', now['look'] == page.evaluate("() => import('/static/js/mapstyles.js').then((m) => m.mapStyles()[m.mapStyle() - 1].key)"), now['look'])
        check('가지는 그대로', page.evaluate(ALL) == 28)

        print('[9. 인쇄]')
        page.emulate_media(media='print')
        out = page.evaluate("() => { const v = window.__S.pane.view.getBoundingClientRect(), m = window.__S.pane.docmap.box; return [Math.round(v.width) > 200, getComputedStyle(m).display, getComputedStyle(window.__S.pane.view).visibility]; }")
        check('마인드맵을 보다가 인쇄해도 글이 나간다', out == [True, 'none', 'visible'], out)
        page.emulate_media(media='screen')
        check('화면 오류가 없다', not extra, extra)

        print('[10. 보기만 하는 예제]')
        page.set_viewport_size({'width': 1500, 'height': 900})
        page.evaluate("() => import('/static/js/tabs.js').then((m) => m.openSamples('reports/3분기-구리-구매-전략.md'))")
        until(page, "() => window.__S.view?.path === 'reports/3분기-구리-구매-전략.md' && window.__S.pane.source?.path === 'reports/3분기-구리-구매-전략.md'", ms=20000)
        now = shape(page, 'split')
        check('예제 보고서도 마인드맵으로', len(now['nodes']) > 4, now['nodes'])
        was = (ROOT / 'samples/reports/3분기-구리-구매-전략.md').read_bytes()
        pick(page, now['nodes'][2][:6])
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('Enter')
        page.wait_for_timeout(600)
        check('고치기는 열리지 않고 파일은 그대로', not page.locator('.lec-line-edit, .dm-edit').count() and (ROOT / 'samples/reports/3분기-구리-구매-전략.md').read_bytes() == was, page.locator('.lec-line-edit').count())
        page.keyboard.press('Shift+ArrowRight')
        page.wait_for_timeout(300)
        check('끝까지 화면 오류가 없다', not extra, extra)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
