"""리서치 지도 (D219): 머리 설정 `lectern: research` 인 문서 — '작업' › 리서치 목록, 지도 막대(질문·연결 n·빈 곳·[요청 ▾]), 연결 열기(문서·근거함·자료),
상태줄 '리서치 n'(거꾸로 연결 — 한 자료를 두 지도가), 단계별 요청 글(종합은 연결된 것을 모두 @경로로), 탭 막대 AI 요청 메뉴의 리서치 요청·새 리서치,
근거 (D220 — 담기가 리서치의 일부): 사이드바 리서치 탭의 묶음·분류 전, 리서치에 붙이기, 지도 막대의 여기에 담기·근거 n, Alt+C 는 지금 리서치의 근거함에, 요청 글에 근거함,
지도를 Claude 가 고치면 막대가 따라온다, 인쇄에는 막대가 없다, 파일은 하나도 바뀌지 않는다 (1판 — Lectern 은 쓰지 않는다)."""
import json
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-research-'))
proj = base / '과제'
config = base / 'config'
MAP = """---
lectern: research
question: AI 확산이 한국 수출에 주는 영향은?
---

# AI 확산과 한국 수출

## 평가 기준
- 수치는 코드로 재계산한 것만

## 하위 질문
- Q1 반도체 수요 — [반도체 자료](../data/반도체.csv), [근거함](../.lectern/clips/반도체.md)
- Q2 다른 업종
- Q3 환율 — [환율 메모](환율.md)

## 답

## 산출물
- [보고서](../reports/보고서.md) · [발표](../reports/발표.md)
"""
OTHER = """---
lectern: research
question: 반도체 가격 전망
---

# 반도체 가격

- [같은 자료](data/반도체.csv)
"""


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


write(proj / '리서치' / '수출.md', MAP)
write(proj / '반도체 가격.md', OTHER)
write(proj / '리서치' / '환율.md', '# 환율 메모\n\n원/달러.\n')
write(proj / 'data' / '반도체.csv', '월,수출\n1,10\n2,12\n')
write(proj / 'reports' / '보고서.md', '# 보고서\n\n본문.\n')
write(proj / '보통.md', '# 보통 문서\n\n지도가 아니다.\n')
write(proj / '.lectern' / 'clips' / '반도체.md', '<!-- lectern-clips: read and written by Lectern, safe to edit by hand. Relative paths in a piece are relative to its source document (path=) -->\n# 반도체 담기\n\n반도체 근거\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
before = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in proj.rglob('*') if p.is_file()}

BAR = "() => { const s = window.__S?.pane?.scroller; const b = s?.querySelector(':scope > .rs-bar'); return b ? { q: b.querySelector('.rs-q').textContent, links: b.querySelector('.rs-links').textContent, gaps: [...b.querySelectorAll('.rs-gap')].map((g) => g.textContent) } : null; }"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim()) : null; }"
PASTED = '() => window.__pasted'
VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
ST = "() => { const b = document.querySelector('#lec-st-research'); return b && !b.hidden ? b.textContent.trim() : ''; }"


def open_doc(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{path}', ms=10000)
    page.wait_for_timeout(300)


def menu_click(page, text):
    page.locator('#lec-menu button[data-i]', has_text=text).first.click()


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 950})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")

        print("[사이드바 — 리서치는 리서치 탭에 (D220 — '작업' 에는 없다)]")
        page.click('#lec-work-head')
        kinds = until(page, lambda: page.evaluate("() => [...document.querySelectorAll('#lec-work .kind-head')].map((b) => b.dataset.kind)") or None)
        check("'작업' 은 형광펜·물음·할 일 셋 (D235)", kinds == ['marks', 'asks', 'tasks'], kinds)
        page.click('#lec-work-head')
        page.click('#lec-sidebar [data-tab="basket"]')
        maps = until(page, lambda: page.evaluate("() => [...document.querySelectorAll('#lec-basket-list .bk-group[data-group]:not([data-group=\"\"])')].map((r) => r.dataset.group)") or None, ms=10000)
        check('리서치 탭에 지도 둘 — 보통 문서는 없다', sorted(maps or []) == ['리서치/수출.md', '반도체 가격.md'], maps)
        page.locator('#lec-basket-list .bk-group', has_text='반도체 가격').locator('.label').click()
        expect(page, '리서치 줄을 누르면 그 지도', lambda: page.evaluate(VIEW) == 'doc|반도체 가격.md')
        page.click('#lec-sidebar [data-tab="files"]')

        print('[지도 막대]')
        open_doc(page, '리서치/수출.md')
        bar = until(page, lambda: page.evaluate(BAR), ms=10000)
        check('질문과 연결 수 (같은 경로는 한 번 — 반도체·근거함·환율·보고서·발표)', bar and bar['q'] == 'AI 확산이 한국 수출에 주는 영향은?' and bar['links'] == '연결 5', bar)
        check('빈 곳: 없는 연결 1 · 연결 없는 하위 질문 1 · 답이 비었습니다', bar and bar['gaps'] == ['없는 연결 1', '연결 없는 하위 질문 1', '답이 비었습니다'], bar and bar['gaps'])
        check('막대는 글 위, 문서 밖 (본문에 없다)', page.evaluate("() => !document.querySelector('#lec-view .rs-bar') && !!window.__S.pane.scroller.querySelector(':scope > .rs-bar + article')"))
        page.click('.rs-bar:visible .rs-gap.unlinked')
        expect(page, '연결 없는 하위 질문을 누르면 지도의 그 줄로', lambda: page.evaluate("() => window.__S.pane?.here?.line") == 13)
        page.click('.rs-bar:visible .rs-gap.missing')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        check('없는 연결 메뉴 — 발표', items and any('reports/발표.md' in x for x in items), items)
        page.keyboard.press('Escape')
        page.click('.rs-bar:visible .rs-links')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        check('연결 메뉴 — 다섯, 근거함 표시', items and items[0] == '연결된 것 5개' and any('근거함' in x for x in items) and any('없음' in x for x in items), items)
        menu_click(page, '근거함 — .lectern/clips/반도체.md')
        expect(page, '근거함을 누르면 그 근거함을 펼친다 (새 문서 탭에 — 지도는 그대로)', lambda: page.evaluate(VIEW) == 'clips|반도체.md')
        open_doc(page, '리서치/수출.md')
        check('지도 탭으로 돌아오면 막대가 그대로', bool(until(page, lambda: page.evaluate(BAR), ms=8000)))

        print('[요청 글 — 단계마다]')
        page.click('.rs-bar:visible .rs-ask')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        heads = [x for x in items if x in ('좁게 — 질문', '넓게 쌓기 — 조사·분석', '정확하게 깎기 — 종합', '결과물')]
        check('단계 넷의 머리와 요청 열', heads == ['좁게 — 질문', '넓게 쌓기 — 조사·분석', '정확하게 깎기 — 종합', '결과물'] and sum(1 for x in items if '요청' in x or '맡기기' in x) >= 10, items)
        menu_click(page, '종합 요청')
        got = until(page, lambda: page.evaluate(PASTED) and page.evaluate(PASTED)[-1])
        check("종합: 작성 안내·지도·연결된 것 모두 (@경로 — 없는 발표는 빼고)", got and "'리서치 지도' 절" in got and '@리서치/수출.md' in got
              and all(f'@{x}' in got for x in ('data/반도체.csv', '.lectern/clips/반도체.md', '리서치/환율.md', 'reports/보고서.md')) and '@reports/발표.md' not in got, got)
        check('Enter 없이 — 줄바꿈으로 끝나지 않는다', got and not got.endswith('\n'))
        page.click('.rs-bar:visible .rs-ask')
        menu_click(page, '질문 바꾸기 요청…')
        got = page.evaluate(PASTED)[-1]
        check("질문 바꾸기: 날짜·까닭을 남기고 — '바꿀 질문: ' 으로 끝나 이어 적는다", '날짜와 까닭' in got and got.endswith('바꿀 질문: '), got)
        page.click('.rs-bar:visible .rs-ask')
        menu_click(page, '보고서 쓰기 요청…')
        got = page.evaluate(PASTED)[-1]
        check('보고서 쓰기: 함께 엮을 지도를 이어 적는다', got.endswith('함께 엮을 다른 리서치 지도가 있으면 여기에 더한다: ') and '산출물' in got, got)

        print('[탭 막대의 AI 요청 메뉴]')
        page.click('#lec-btn-ai')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        check('지도를 볼 때 — 리서치 요청과 새 리서치', items and '종합 요청' in items and '새 리서치 시작 요청…' in items, items)
        menu_click(page, '새 리서치 시작 요청…')
        got = page.evaluate(PASTED)[-1]
        check("새 리서치: lectern: research 와 question, '질문: ' 으로 끝난다", 'lectern: research' in got and got.endswith('질문: '), got)
        open_doc(page, '보통.md')
        page.click('#lec-btn-ai')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        check('보통 문서에는 리서치 요청이 없고 새 리서치만', items and '종합 요청' not in items and '새 리서치 시작 요청…' in items, items)
        page.keyboard.press('Escape')
        check('보통 문서에는 지도 막대가 없다', page.evaluate(BAR) is None)

        print('[거꾸로 연결 — 상태줄]')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'code', path: 'data/반도체.csv' }))")
        until(page, lambda: page.evaluate(VIEW) == 'code|data/반도체.csv', ms=10000)
        expect(page, '한 자료를 두 지도가 — 리서치 2', lambda: page.evaluate(ST) == '리서치 2')
        page.click('#lec-st-research')
        page.wait_for_selector('#lec-menu:not([hidden])')
        items = page.evaluate(MENU)
        check('메뉴 — 두 지도의 이름', items and 'AI 확산과 한국 수출' in ' '.join(items) and '반도체 가격' in ' '.join(items), items)
        menu_click(page, '반도체 가격')
        expect(page, '누르면 그 지도로', lambda: page.evaluate(VIEW) == 'doc|반도체 가격.md')
        open_doc(page, '보통.md')
        check('가리키는 지도가 없으면 상태줄에 없다', page.evaluate(ST) == '')

        print('[Claude 가 지도를 고치면]')
        open_doc(page, '리서치/수출.md')
        until(page, lambda: page.evaluate(BAR), ms=8000)
        time.sleep(1.1)
        write(proj / '리서치' / '수출.md', MAP.replace('## 답\n', '## 답\n\n- Q1 늘었다 ([근거](../data/반도체.csv))\n').replace('- Q2 다른 업종', '- Q2 다른 업종 — [무역](../data/반도체.csv)'))
        expect(page, '고친 지도를 다시 그리면 막대도 — 빈 곳은 없는 연결만', lambda: (page.evaluate(BAR) or {}).get('gaps') == ['없는 연결 1'], lambda: page.evaluate(BAR), ms=15000)

        print('[근거 — 담기가 리서치의 일부 (D220)]')
        GROUPS = "() => [...document.querySelectorAll('#lec-basket-list .row')].map((r) => (r.classList.contains('bk-group') ? 'G:' : r.classList.contains('bk-box') ? 'B:' : 'I:') + (r.querySelector('.label')?.textContent || '') + (r.classList.contains('cur') ? '*' : ''))"
        page.click('#lec-sidebar [data-tab="basket"]')
        check("사이드바 넷째 탭은 '리서치'", page.inner_text('#lec-sidebar [data-tab="basket"]').startswith('리서치'))
        rows = until(page, lambda: (g := page.evaluate(GROUPS)) and any(x.startswith('G:분류 전') for x in g) and g, ms=10000)
        plain = lambda r: [x.rstrip('*') for x in (r or [])]  # noqa: E731 — 지금 근거함·지금 리서치의 표시를 떼고
        check('리서치 지도 둘과 분류 전 — 예전 근거함(머리 줄 없음)은 분류 전에', rows and [x for x in plain(rows) if x.startswith('G:')] == ['G:AI 확산과 한국 수출', 'G:반도체 가격', 'G:분류 전']
              and plain(rows).index('B:반도체 담기') > plain(rows).index('G:분류 전'), rows)
        page.locator('#lec-basket-list .bk-box', has_text='반도체 담기').click(button='right')
        page.wait_for_selector('#lec-menu:not([hidden])')
        menu_click(page, '리서치에 붙이기…')
        page.wait_for_selector('#lec-menu:not([hidden])')
        menu_click(page, 'AI 확산과 한국 수출')
        expect(page, '붙이면 근거함 파일의 머리 줄 — 지도는 그대로', lambda: 'lectern-research path=' in (proj / '.lectern' / 'clips' / '반도체.md').read_text(encoding='utf-8'))
        rows = until(page, lambda: (g := page.evaluate(GROUPS)) and 'G:분류 전' not in g and g, ms=8000)
        check('그 리서치 아래로 — 분류 전은 비어 사라진다', rows and plain(rows).index('B:반도체 담기') == plain(rows).index('G:AI 확산과 한국 수출') + 1, rows)
        open_doc(page, '반도체 가격.md')
        until(page, lambda: page.evaluate(BAR), ms=8000)
        check("근거함이 없는 리서치의 막대 — '여기에 담기'", page.inner_text('.rs-bar:visible .rs-evidence') == '여기에 담기')
        page.click('.rs-bar:visible .rs-evidence')
        expect(page, '누르면 이 리서치의 근거함을 만들고 지금 리서치로', lambda: any(x == 'G:반도체 가격*' for x in page.evaluate(GROUPS)), lambda: page.evaluate(GROUPS))
        made = [f for f in (proj / '.lectern' / 'clips').glob('*.md') if f.name != '반도체.md']
        check('새 근거함 파일에 그 지도의 머리 줄', len(made) == 1 and 'lectern-research path=%EB%B0%98%EB%8F%84%EC%B2%B4%20%EA%B0%80%EA%B2%A9.md' in made[0].read_text(encoding='utf-8'), [f.name for f in made])
        open_doc(page, 'reports/보고서.md')
        page.locator('#lec-view p', has_text='본문').click()
        page.keyboard.press('Alt+c')
        expect(page, 'Alt+C 는 지금 리서치의 근거함에', lambda: '본문.' in made[0].read_text(encoding='utf-8'), lambda: made[0].read_text(encoding='utf-8'))
        open_doc(page, '반도체 가격.md')
        expect(page, '막대의 근거 1', lambda: page.inner_text('.rs-bar:visible .rs-evidence') == '근거 1')
        page.click('.rs-bar:visible .rs-ask')
        menu_click(page, '종합 요청')
        got = page.evaluate(PASTED)[-1]
        check('종합 요청에 근거함도 (@.lectern/clips/…)', f'@.lectern/clips/{made[0].name}' in got and '@data/반도체.csv' in got, got)
        page.click('.rs-bar:visible .rs-evidence')
        expect(page, '근거 n 을 누르면 그 근거함을 펼친다', lambda: page.evaluate(VIEW) == f'clips|{made[0].name}')
        page.click('#lec-sidebar [data-tab="files"]')

        print('[인쇄 · 쓰지 않음]')
        open_doc(page, '리서치/수출.md')
        until(page, lambda: page.evaluate(BAR), ms=8000)
        page.emulate_media(media='print')
        check('인쇄에는 막대가 없다', page.evaluate("() => getComputedStyle(window.__S.pane.scroller.querySelector('.rs-bar')).display") == 'none')
        page.emulate_media(media='screen')
        after = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in proj.rglob('*') if p.is_file()}
        changed = {k for k in set(after) | set(before) if after.get(k) != before.get(k)}
        mine = {k for k in changed if '.lectern' not in k}
        check('Lectern 이 바꾼 문서는 없다 — 지도는 점검이 Claude 처럼 고친 것뿐, 그 밖은 근거함(.lectern/clips)만', mine == {str(proj / '리서치' / '수출.md')}, changed)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
