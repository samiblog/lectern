"""우클릭 메뉴의 크기 (D248) — 노트북 창(1366×700)에서 메뉴마다 열두 줄 안쪽(슬라이드는 열셋)이고 내리지 않고 다 보이는지,
하위 메뉴(▸)도 창 안에 펼쳐지는지, 한 메뉴에 같은 이름이 두 번 나오지 않는지, 단축키가 이름과 같은 줄인지. 영어 화면도 같은 자리를 본다.

자리: 문서 정보 · 제목 · 문단 · 링크 · 목록 · 할 일 · 캡션 · 표 칸 · 자료 줄 · 강조글 · 박스글 · 인용 · 코드 블록 · 도해 · 차트 · 수식 · 각주 ·
문서 빈 곳 · 고른 글 · 절 하이라이트 안 · 고른 줄 안 · 슬라이드(제목 · 목록 · 칸 안 표 · 장 빈 곳 · 장 사이) · 슬라이드 목록 · 장 모아 보기(장 · 빈 곳) ·
코드 줄 · 사이드바 문서 행 · 프로젝트 탭."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-menusize-'))
proj = base / '연구'
proj.mkdir(parents=True)
(proj / '보고서.md').write_text('''---
title: 보고서
author: 연구원
---

# 보고서 제목

첫 문단입니다. [메모 링크](메모.md) 와 수식 $x^2$ 이 있습니다.

## 1. 개요

- 첫째 항목
- 둘째 항목

- [ ] 할 일 하나

표 1. 매출

| 연도 | 매출 |
|---|---:|
| 2024 | 10 |
| 2025 | 12 |

자료: 회사 (2025)

> [!NOTE]
> 참고 강조글입니다.

<!-- box -->
**박스 1. 제목**

박스 안 글입니다.
<!-- /box -->

> 인용문입니다.

```python
print(1)
```

그림 1. 흐름

```mermaid
flowchart LR
  A --> B
```

```vega-lite
{"data":{"values":[{"a":"x","b":1},{"a":"y","b":2}]},"mark":"bar","encoding":{"x":{"field":"a","type":"nominal"},"y":{"field":"b","type":"quantitative"}}}
```

$$
E = mc^2
$$

각주가 있는 문장입니다[^1].

[^1]: 각주 글.

## 2. 결론

끝 문단입니다. 마지막 낱말들.
''', encoding='utf-8', newline='\n')
(proj / '메모.md').write_text('# 메모\n\n글.\n', encoding='utf-8', newline='\n')
(proj / '발표.md').write_text('''---
marp: true
---

# 표지

부제

---

## 글 장

- 첫째 요점
- 둘째 요점

---

<!-- layout: two -->

## 표 장

| 가 | 나 |
|---|---|
| 1 | 2 |

글 칸
''', encoding='utf-8', newline='\n')
(proj / '분석.py').write_text('import os\n\nprint(os.getcwd())\n', encoding='utf-8', newline='\n')
OPEN = "([type, path]) => import('/static/js/store.js').then(({ emit }) => emit('open', { type, path, force: true }))"
READ = """(sel) => { const m = document.querySelector(sel); if (!m || m.hidden) return null; const r = m.getBoundingClientRect();
  const btns = [...m.querySelectorAll('button[data-i]:not(.menu-chip)')];
  const names = btns.map((b) => (b.querySelector('span') || b).textContent.trim()).concat([...m.querySelectorAll('.menu-chips-name')].map((x) => x.textContent.trim()));
  return { n: btns.length + m.querySelectorAll('.menu-chips').length, top: r.top, bottom: r.bottom, left: r.left, right: r.right, win: [innerWidth, innerHeight],
    scroll: m.scrollHeight > m.clientHeight + 2, head: m.querySelector('.menu-head')?.textContent.trim() ?? '', names,
    tall: btns.filter((b) => b.getBoundingClientRect().height > 36).map((b) => b.textContent.trim()),
    subs: btns.filter((b) => b.classList.contains('has-sub')).map((b) => b.dataset.i) }; }"""
problems = {}
extra = []
others = []
cfg_ko = base / 'config-ko'
cfg_ko.mkdir()
(cfg_ko / 'config.json').write_text(json.dumps({'language': 'ko'}), encoding='utf-8')
server, url_ko, _ = serve(proj, cfg_ko)


def hide(page):
    page.evaluate("() => import('/static/js/ui.js').then((m) => m.hideMenu())")
    page.wait_for_timeout(80)


def look(page, name, limit=12):
    """떠 있는 메뉴를 재고 하위 메뉴를 하나씩 펼쳐 잰다 — 문제를 problems[name] 에 모은다"""
    m = page.evaluate(READ, '#lec-menu')
    if not m:
        problems[name] = ['메뉴가 뜨지 않음']
        return None
    bad = []
    if m['n'] > limit:
        bad.append(f"{m['n']}줄 (>{limit})")
    if m['scroll'] or m['top'] < 0 or m['bottom'] > m['win'][1] + 0.5:
        bad.append(f"창 밖 또는 스크롤 (위 {m['top']:.0f} 아래 {m['bottom']:.0f})")
    if m['tall']:
        bad.append(f"두 줄 높이: {m['tall'][:3]}")
    names = list(m['names'])
    for i in m['subs']:
        page.locator(f"#lec-menu button[data-i='{i}']").hover()
        if not until(page, f"() => !document.querySelector('#lec-submenu').hidden && document.querySelector(\"#lec-menu button[data-i='{i}']\")?.getAttribute('aria-expanded') === 'true'", 2000):
            bad.append(f'하위 메뉴 {i} 가 열리지 않음')
            continue
        s = page.evaluate(READ, '#lec-submenu')
        if s['n'] > 12:
            bad.append(f"하위 메뉴 {s['n']}줄")
        if s['scroll'] or s['top'] < 0 or s['bottom'] > s['win'][1] + 0.5 or s['left'] < 0 or s['right'] > s['win'][0] + 0.5:
            bad.append(f"하위 메뉴가 창 밖 ({s['left']:.0f},{s['top']:.0f})~({s['right']:.0f},{s['bottom']:.0f})")
        if s['tall']:
            bad.append(f"하위 메뉴 두 줄 높이: {s['tall'][:3]}")
        names += s['names']
    dup = sorted({x for x in names if names.count(x) > 1})
    if dup:
        bad.append(f'같은 이름 두 번: {dup}')
    if bad:
        problems[name] = bad
    hide(page)
    return m


def at(page, name, loc, dx=None, dy=None, limit=12):
    loc = loc.first
    loc.scroll_into_view_if_needed(timeout=5000)
    bb = loc.bounding_box()
    page.mouse.click(bb['x'] + (dx if dx is not None else min(12, bb['width'] / 2)), bb['y'] + (dy if dy is not None else bb['height'] / 2), button='right')
    until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
    return look(page, name, limit)


def tour(page, lang):
    """한 화면 언어로 모든 자리를 돈다 — 머리말들을 돌려준다"""
    heads = {}
    page.evaluate(OPEN, ['doc', '보고서.md'])
    page.wait_for_selector('#lec-view h1', timeout=15000)
    page.wait_for_selector('#lec-view pre.lec-chart svg, #lec-view pre.lec-chart canvas', timeout=20000)
    page.wait_for_timeout(600)
    v = page.locator('#lec-view')
    places = [('문서 정보', v.locator('.front-matter'), None), ('제목', v.locator('h1'), None), ('문단', v.locator('p', has_text='첫 문단'), 200),
              ('링크', v.locator('a', has_text='메모 링크'), None), ('목록', v.locator('li', has_text='첫째 항목'), None), ('할 일', v.locator('li', has_text='할 일 하나'), 60),
              ('캡션', v.locator('p', has_text='표 1. 매출'), None), ('표 칸', v.locator('td', has_text='2024'), None), ('자료 줄', v.locator('p', has_text='자료: 회사'), None),
              ('강조글', v.locator('blockquote p', has_text='참고 강조글'), None), ('박스글', v.locator('aside.lec-textbox p', has_text='박스 안'), None),
              ('인용', v.locator('blockquote p', has_text='인용문'), None), ('코드 블록', v.locator('.code-block'), 40), ('도해', v.locator('pre.mermaid'), 40),
              ('차트', v.locator('pre.lec-chart'), 40), ('수식', v.locator('.math-block'), None), ('각주', v.locator('.footnotes li'), 40)]
    for name, loc, dx in places:
        m = at(page, f'{lang} {name}', loc, dx=dx)
        heads[name] = m and m['head']
    last = v.locator('p', has_text='끝 문단').first
    last.scroll_into_view_if_needed()
    page.mouse.click(v.bounding_box()['x'] + 6, last.bounding_box()['y'] + 8, button='right')
    until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
    m = look(page, f'{lang} 문서 빈 곳')
    heads['문서 빈 곳'] = m and m['head']
    bb = last.bounding_box()
    page.mouse.dblclick(bb['x'] + bb['width'] * 0.3, bb['y'] + bb['height'] / 2)
    page.wait_for_timeout(200)
    page.mouse.click(bb['x'] + bb['width'] * 0.3, bb['y'] + bb['height'] / 2, button='right')
    until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
    look(page, f'{lang} 고른 글')
    page.keyboard.press('Escape')
    v.locator('h2').first.click()
    page.keyboard.press('Alt+h')
    page.wait_for_timeout(400)
    at(page, f'{lang} 절 하이라이트 안', v.locator('li', has_text='둘째 항목'))
    page.keyboard.press('Escape')
    page.keyboard.press('Escape')
    page.wait_for_timeout(200)
    v.locator('li', has_text='첫째 항목').click()
    page.wait_for_timeout(150)
    page.keyboard.press('Shift+ArrowDown')
    page.wait_for_timeout(300)
    at(page, f'{lang} 고른 줄 안', v.locator('li', has_text='첫째 항목'))
    page.keyboard.press('Escape')
    page.wait_for_timeout(150)

    page.evaluate(OPEN, ['doc', '발표.md'])
    page.wait_for_selector('#lec-view .lec-slide-wrap', timeout=15000)
    page.wait_for_timeout(800)
    w = page.locator('#lec-view .lec-slide-wrap')
    for name, loc, dx, dy in [('슬라이드 제목', w.nth(0).locator('h1'), None, None), ('슬라이드 목록', w.nth(1).locator('li'), None, None),
                              ('슬라이드 칸 안 표', w.nth(2).locator('td'), None, None), ('슬라이드 장 빈 곳', w.nth(1).locator('section.lec-slide'), 500, 300)]:
        m = at(page, f'{lang} {name}', loc, dx=dx, dy=dy, limit=13)
        heads[name] = m and m['head']
    g = page.evaluate("() => { const a = document.querySelectorAll('#lec-view .lec-slide-wrap'); const r0 = a[0].getBoundingClientRect(), r1 = a[1].getBoundingClientRect(); return [r0.left + 30, (r0.bottom + r1.top) / 2]; }")
    page.mouse.click(g[0], g[1], button='right')
    until(page, "() => !document.querySelector('#lec-menu').hidden", 3000)
    look(page, f'{lang} 장 사이')
    if not page.locator('#lec-toc .toc-slides a').first.is_visible():
        page.click('#lec-btn-toc')
        page.wait_for_selector('#lec-toc .toc-slides a', state='visible', timeout=3000)
    at(page, f'{lang} 슬라이드 목록', page.locator('#lec-toc .toc-slides a').nth(1), limit=13)
    w.nth(0).locator('h1').click()
    page.keyboard.press('Escape')
    page.keyboard.press('Control+Shift+g')
    page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb', timeout=5000)
    at(page, f'{lang} 장 모아 보기 장', page.locator('.so-thumb').nth(1), dx=60, dy=40)
    page.locator('.so-thumb').first.focus()
    page.keyboard.press('Escape')
    page.wait_for_timeout(300)

    page.evaluate(OPEN, ['code', '분석.py'])
    page.wait_for_selector('#lec-view .cv-line', timeout=10000)
    page.wait_for_timeout(400)
    at(page, f'{lang} 코드 줄', page.locator('#lec-view .cv-line').nth(2), dx=60)
    at(page, f'{lang} 사이드바 문서 행', page.locator('#lec-tree .row', has_text='보고서'))
    at(page, f'{lang} 프로젝트 탭', page.locator('#lec-tablist .lec-tab'))
    return heads


def run():
    with sync_playwright() as p:
        b = p.chromium.launch()
        for lang in ('ko', 'en'):
            url = url_ko
            if lang == 'en':
                cfg = base / 'config-en'
                cfg.mkdir()
                (cfg / 'config.json').write_text(json.dumps({'language': 'en'}), encoding='utf-8')
                s, url, _ = serve(proj, cfg)
                others.append(s)
            page = b.new_page(viewport={'width': 1366, 'height': 700})
            page.on('pageerror', lambda e: extra.append(str(e)[:200]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row')
            print(f'[{lang} — 서른 곳]')
            heads = tour(page, lang)
            mine = {k: v for k, v in problems.items() if k.startswith(lang + ' ')}
            check(f'{lang}: 메뉴마다 열두 줄 안쪽(슬라이드 열셋) · 창 안 · 한 줄 높이 · 같은 이름 없음 · 하위 메뉴도 창 안', not mine, mine)
            if lang == 'ko':
                want = {'문서 정보': '문서 정보', '제목': '제목 (H1)', '문단': '문단', '목록': '목록 항목', '캡션': '캡션', '표 칸': '표 1. 매출 · 2행 2열',   # 표는 캡션과 크기 '자료 줄': '자료·주 줄',
                        '강조글': '강조글', '박스글': '박스글', '인용': '인용', '도해': '도해', '차트': '차트', '각주': '각주', '문서 빈 곳': '보고서.md',
                        '슬라이드 제목': '1장 · 표지', '슬라이드 목록': '2장 · 글 장', '슬라이드 칸 안 표': '3장 · 표 장'}
                got = {k: heads.get(k) for k in want}
                check('머리말이 제자리 이름 — 표는 캡션으로, 슬라이드는 N장 · 제목', got == want, {k: (got[k], want[k]) for k in want if got[k] != want[k]})
            page.close()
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
