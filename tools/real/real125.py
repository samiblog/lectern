"""0.125 — 빌드본·설치본에서 슬라이드의 차트 자리와 화면 크기 (D240): 창(WebView2)에서 터미널을 오른쪽에 둔 채 슬라이드를 열면
상태줄의 '화면 N%' 가 강조되고, 메뉴의 터미널 감추기·사이드바 숨기기·문서 폭 가득으로 장이 커지는 것, 문서 폭이 설정에 남는 것,
칸의 차트가 200px 을 지키는 것, 네 칸의 납작한 차트가 점검에 나오는 것, Ctrl+M 의 '차트 한 장' 템플릿 (0.129 부터 차트 분류의 4).
  python tools/real/real125.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import re
import shutil
import subprocess
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real125-'))
config = base / 'config'
proj = base / '슬라이드 과제'
for d in (config, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'terminal_position': 'side'}), encoding='utf-8')
R.mark_seen(config)
F = '```'
BARS = json.dumps({'width': 'container', 'data': {'values': [{'월': f'{m}월', '매출': v} for m, v in zip(range(7, 10), (120, 131, 142))]}, 'mark': 'bar',
                   'encoding': {'x': {'field': '월', 'type': 'ordinal', 'title': None, 'sort': None, 'axis': {'labelAngle': 0}},
                                'y': {'field': '매출', 'type': 'quantitative', 'title': '억 원'}}}, ensure_ascii=False)
CHART = f'{F}vega-lite\n{BARS}\n{F}'
DECK = f"""---
marp: true
---

# 3분기 보고

---

<!-- layout: two -->

## 매출은 석 달 내리 늘었다

::: a
- 3분기 매출은 12% 늘었다
- 수출이 늘었다
- 국내는 그대로다
- 신규 고객이 1,200곳

{CHART}
:::

::: b
- 다음 분기 계획 하나
- 다음 분기 계획 둘
:::

---

<!-- layout: quad -->

## 네 칸에 다 넣었다

::: a
### 매출
- 늘었다
- 수출이 이끌었다
- 국내는 그대로

{CHART}
:::

::: b
수출 비중 38%
:::

::: c
신규 고객 1,200곳
:::

::: d
재고 회전 41일
:::
"""
(proj / '분기보고.md').write_text(DECK, encoding='utf-8', newline='\n')

CHIP = "() => { const b = document.querySelector('#lec-st-zoom'); return b.hidden ? null : { text: b.textContent, warn: b.classList.contains('warn') }; }"
PCT = "() => { const b = document.querySelector('#lec-st-zoom'); const m = !b.hidden && b.textContent.match(/(\\d+)%/); return m ? +m[1] : 0; }"
SLIDE = """(i) => { const s = document.querySelectorAll('#lec-view .lec-slide')[i]; const k = s.getBoundingClientRect().width / s.offsetWidth;
  const svg = s.querySelector('pre.lec-chart svg'); const wrap = s.closest('.lec-slide-wrap');
  return { chart: svg ? Math.round(svg.getBoundingClientRect().height / k) : 0, issues: JSON.parse(wrap.dataset.issues || '[]').map((x) => x.text) }; }"""


def saved(key):
    try:
        return json.loads((config / 'config.json').read_text(encoding='utf-8')).get(key)
    except (OSError, ValueError):
        return None


win = None
try:
    with sync_playwright() as p:
        win, cdp = R.launch(proj, config)
        R.CONN.update(pw=p, cdp=cdp)
        b = None
        for _ in range(120):
            try:
                b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.5)
        page = R.wait(lambda: R.app_page(b), 60)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)

        def menu(label=None):
            page.locator('#lec-st-zoom').click()
            page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
            text = page.locator('#lec-menu').inner_text()
            if label:
                page.locator('#lec-menu button', has_text=label).first.click()
                page.wait_for_timeout(800)
            else:
                page.keyboard.press('Escape')
            return text

        print('[터미널을 오른쪽에 둔 채 슬라이드를 연다]')
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+`')
        page.wait_for_selector('#lec-term .term-box:not([hidden]) .xterm', timeout=20000)
        R.check('슬라이드를 연다', R.open_doc(page, '분기보고.md'))
        R.check('상태줄에 화면 N% — 60% 아래면 강조', R.wait(lambda: (page.evaluate(CHIP) or {}).get('warn'), 10), page.evaluate(CHIP))
        n0 = page.evaluate(PCT)
        text = menu()
        R.check('메뉴 — 터미널 감추기 · 사이드바 숨기기 · 새 창 · 발표',
                all(x in text for x in ('터미널 감추기', '사이드바 숨기기', '새 창으로 옮기기', '발표')), text)
        page.screenshot(path=str(R.HERE / 'real125-1.png'))

        print('[메뉴로 크게]')
        menu('터미널 감추기')
        n1 = page.evaluate(PCT)
        R.check('터미널 감추기 — 장이 커진다', n1 > n0, (n0, n1))
        menu('사이드바 숨기기')
        n2 = page.evaluate(PCT)
        R.check('사이드바 숨기기 — 장이 더 커진다', n2 > n1, (n1, n2))
        text = menu()
        if '문서 폭 가득' in text:
            menu('문서 폭 가득')
            n3 = page.evaluate(PCT)
            R.check('문서 폭 가득 — 장이 칸 폭만큼, 툴바는 폭 가득, 설정에 남는다', n3 > n2 and page.locator('#lec-width-reset').inner_text() == '폭 가득' and R.wait(lambda: (saved('doc_width') or 0) >= 10, 5), (n2, n3, page.locator('#lec-width-reset').inner_text(), (config / 'config.json').read_text(encoding='utf-8')[:600]))
        else:
            R.check('(창이 좁아 문서 폭이 장을 막지 않음 — 문서 폭 가득은 없다)', True)
        page.screenshot(path=str(R.HERE / 'real125-2.png'))

        print('[차트 자리]')
        two, quad = page.evaluate(SLIDE, 1), page.evaluate(SLIDE, 2)
        R.check('two 칸의 차트는 200px 남짓을 지킨다', 190 <= two['chart'], two)
        R.check('— 점검 없음', not two['issues'], two['issues'])
        R.check('네 칸의 차트는 납작 점검', any('차트가 납작합니다' in x for x in quad['issues']), quad)
        R.check('상태줄의 점검', R.wait(lambda: '점검' in page.locator('#lec-st-check').inner_text(), 5), page.locator('#lec-st-check').inner_text())

        print('[Ctrl+M — 차트 한 장]')
        page.locator('#lec-view .lec-slide-wrap').nth(2).click(position={'x': 40, 'y': 40})
        page.keyboard.press('Control+m')
        page.wait_for_selector('.lec-tpl-view .lec-slide', timeout=15000)
        page.locator('#lec-gallery-groups li', has_text='차트').first.click()   # 분류 (D247 — 0.129)
        R.check('차트 분류의 템플릿 6개', R.wait(lambda: page.locator('.lec-tpl-view .lec-slide').count() == 6, 10), page.locator('.lec-tpl-view .lec-slide').count())
        page.locator('#lec-gallery-find').focus()
        page.keyboard.type('4')
        page.keyboard.press('Enter')
        src = lambda: (proj / '분기보고.md').read_text(encoding='utf-8')  # noqa: E731
        R.check('차트 한 장 장이 들어간다', R.wait(lambda: '<!-- grid: t / a / b -->' in src() and '한 줄 결론을 씁니다' in src(), 10), src()[-300:])
        page.keyboard.press('Escape')
        R.check('— 차트가 그려지고 장이 넷', R.wait(lambda: page.evaluate(
            "() => document.querySelectorAll('#lec-view .lec-slide').length === 4 && !!document.querySelectorAll('#lec-view .lec-slide')[3].querySelector('pre.lec-chart svg')"), 20))
        last = page.evaluate(SLIDE, 3)
        R.check('— 차트가 칸을 채운다 (300px 넘게, 점검 없음)', last['chart'] > 300 and not last['issues'], last)
        page.screenshot(path=str(R.HERE / 'real125-3.png'))
        R.check('원문의 장 구분이 넷', len(re.findall(r'^---$', src(), re.M)) == 5, src().count('\n---\n'))
        R.check('스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.fails.append('예외')
finally:
    if win:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(win.pid)], capture_output=True)
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개', R.fails)
