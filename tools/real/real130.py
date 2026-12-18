"""0.130 — 빌드본·설치본에서 우클릭 메뉴 정리와 우클릭으로 새 장 (D248).

실제 창(WebView2)에서만 보이는 것:
- 노트북 높이의 창에서 우클릭 메뉴가 내리지 않고 다 보이고, '더 보기 ▸' 가 마우스를 올리면 옆에 펼쳐진다 — 창 오른쪽 끝이면 왼쪽으로.
- '{AI}로 보내기' 한 줄이 실제 셸에 '@경로 N행' 을 넣고 Enter 는 누르지 않는다 (복사 옆 터미널 단추는 없다).
- Shift+F10 이 WebView2 의 메뉴가 아니라 Lectern 의 메뉴를 연다.
- 장 사이 우클릭 '여기에 새 장…' 이 그 자리에 장을 넣는다.
- 장 모아 보기 위에서 우클릭 메뉴와 템플릿 창이 모아 보기 위에 뜨고, Enter 로 골라도 모아 보기는 그대로 넣은 장이 골라진다.
  python tools/real/real130.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real130-'))
config = base / 'config'
proj = base / '연구'
for d in (config, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False}), encoding='utf-8')
R.mark_seen(config)
REPORT = proj / '보고서.md'
REPORT.write_text('# 보고서\n\n## 요약\n\n첫 문단입니다. 매출이 늘었습니다.\n\n## 본론\n\n둘째 문단입니다.\n\n셋째 문단입니다.\n', encoding='utf-8', newline='\n')
DECK = proj / '발표.md'
DECK.write_text('---\nmarp: true\n---\n\n# 표지\n\n---\n\n## 글 장\n\n- 첫째 요점\n\n---\n\n## 끝 장\n\n고맙습니다\n', encoding='utf-8', newline='\n')
deck = lambda: DECK.read_text(encoding='utf-8')  # noqa: E731
TEXT = """(n) => import('/static/js/store.js').then((m) => { const term = (m.S.tab.terms || []).find((x) => x.n === n); if (!term?.xterm) return '';
  const b = term.xterm.buffer.active; const out = []; for (let i = 0; i < b.length; i++) out.push(b.getLine(i).translateToString(true)); return out.join(''); })"""
BOX = "(sel) => { const m = document.querySelector(sel); if (!m || m.hidden) return null; const r = m.getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, w: innerWidth, h: innerHeight, scroll: m.scrollHeight > m.clientHeight + 2 }; }"
inside = lambda r: r and r['left'] >= 0 and r['top'] >= 0 and r['right'] <= r['w'] + 1 and r['bottom'] <= r['h'] + 1 and not r['scroll']  # noqa: E731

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
        R.check('보고서가 열린다', R.open_doc(page, '보고서.md'))
        text = lambda n: page.evaluate(TEXT, n)  # noqa: E731

        print('[문단 우클릭 — 창 안, 더 보기 ▸ 는 옆에]')
        para = page.locator('#lec-view p', has_text='셋째 문단')
        bb = para.bounding_box()
        size = page.evaluate('() => [innerWidth, innerHeight]')
        page.mouse.click(min(size[0] - 30, bb['x'] + bb['width'] - 10), bb['y'] + bb['height'] / 2, button='right')   # 창 오른쪽 가까이
        ok = R.wait(lambda: page.evaluate(BOX, '#lec-menu'), 5)
        R.check('메뉴가 창 안에 다 보인다 (내리지 않는다)', inside(ok), ok)
        first = page.evaluate("() => document.querySelector('#lec-menu button[data-i] > span')?.textContent.trim()")
        R.check("맨 위는 '여기서 편집'", first == '여기서 편집', first)
        R.check('터미널 곁단추가 없다', page.locator('#lec-menu .menu-term').count() == 0)
        page.locator('#lec-menu button.has-sub', has_text='더 보기').hover()
        sub = R.wait(lambda: page.evaluate(BOX, '#lec-submenu'), 5)
        menu = page.evaluate(BOX, '#lec-menu')
        R.check('더 보기 ▸ 가 마우스를 올리면 펼쳐지고 창 안에', inside(sub), sub)
        R.check('— 메뉴 옆에 (겹치지 않게)', sub and menu and (sub['left'] >= menu['right'] - 8 or sub['right'] <= menu['left'] + 8), (sub, menu))
        page.screenshot(path=str(R.HERE / 'real130-more.png'))
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')

        print('[Shift+F10 — Lectern 의 메뉴]')
        para.click()
        page.wait_for_timeout(200)
        page.keyboard.press('Shift+F10')
        R.check('Shift+F10 이 Lectern 의 메뉴를 연다', bool(R.wait(lambda: page.evaluate(BOX, '#lec-menu'), 5)))
        page.keyboard.press('Escape')

        print("[보내기 한 줄 — 실제 셸에]")
        page.click('#lec-btn-term')
        R.wait(lambda: 'PS ' in text(0), 40)
        R.check('터미널의 셸이 뜬다', 'PS ' in text(0), text(0)[-80:])
        para.click(button='right')
        R.wait(lambda: page.evaluate(BOX, '#lec-menu'), 5)
        R.menu_click(page, 'Claude로 보내기', exact=True)
        line = REPORT.read_text(encoding='utf-8').split('\n').index('셋째 문단입니다.') + 1
        got = R.wait(lambda: f'@보고서.md{line}행' in ''.join(text(0).split()), 20)
        R.check("'@보고서.md N행' 이 셸에 — Enter 없이 (새 프롬프트가 생기지 않는다)", bool(got) and text(0).count('PS ') == 1, text(0)[-160:])
        page.click('#lec-btn-term')   # 터미널을 닫아 문서를 넓게

        print('[장 사이 — 여기에 새 장]')
        R.check('발표 자료가 열린다', R.open_doc(page, '발표.md'))
        page.wait_for_selector('#lec-view .lec-slide-wrap', timeout=20000)
        page.wait_for_timeout(800)
        before = deck()
        g = page.evaluate("() => { const a = document.querySelectorAll('#lec-view .lec-slide-wrap'); const r0 = a[0].getBoundingClientRect(), r1 = a[1].getBoundingClientRect(); return [r0.left + 30, (r0.bottom + r1.top) / 2]; }")
        page.mouse.click(g[0], g[1], button='right')
        R.wait(lambda: page.evaluate(BOX, '#lec-menu'), 5)
        first = page.evaluate("() => document.querySelector('#lec-menu button[data-i] > span')?.textContent.trim()")
        R.check("장 사이 우클릭의 첫 줄 '여기에 새 장…'", first == '여기에 새 장…', first)
        R.menu_click(page, '여기에 새 장', exact=False)
        R.wait(lambda: page.is_visible('#lec-gallery-list .lec-tpl'), 10)
        page.keyboard.press('Enter')
        R.wait(lambda: deck().count('\n---\n') == before.count('\n---\n') + 1, 10)
        page.keyboard.press('Escape')
        page.keyboard.press('Escape')
        heads = R.wait(lambda: (lambda h: h if len(h) == 4 else None)(page.evaluate("() => [...document.querySelectorAll('#lec-view .lec-slide')].map((s) => (s.querySelector('h1,h2')?.textContent || '').trim())")), 10)
        R.check('표지와 글 장 사이에 들어간다', bool(heads) and heads[0] == '표지' and heads[2] == '글 장', heads)

        print('[장 모아 보기 — 메뉴와 템플릿 창이 위에]')
        page.locator('#lec-view .lec-slide-wrap').first.locator('h1').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+Shift+G')
        R.wait(lambda: page.is_visible('#lec-sorter .so-thumb'), 10)
        n0 = deck().count('\n---\n')
        page.locator('.so-thumb').nth(1).click(button='right', position={'x': 60, 'y': 40})
        m = R.wait(lambda: page.evaluate(BOX, '#lec-menu'), 5)
        top = m and page.evaluate("([x, y]) => !!document.elementFromPoint(x, y)?.closest('#lec-menu')", [(m['left'] + m['right']) / 2, m['top'] + 12])
        R.check('우클릭 메뉴가 모아 보기 위에 보인다', bool(top), m)
        R.menu_click(page, '새 장…', exact=True)
        R.wait(lambda: page.is_visible('#lec-gallery-list .lec-tpl'), 10)
        g = page.evaluate(BOX, '#lec-gallery-list')
        over = g and page.evaluate("([x, y]) => !!document.elementFromPoint(x, y)?.closest('#lec-gallery')", [(g['left'] + g['right']) / 2, g['top'] + 20])
        R.check('템플릿 창이 모아 보기 위에', bool(over), g)
        page.keyboard.press('Enter')
        R.wait(lambda: deck().count('\n---\n') == n0 + 1, 10)
        page.wait_for_timeout(800)
        sel = page.evaluate("() => [...document.querySelectorAll('.so-thumb.selected')].map((c) => +c.dataset.i)")
        R.check('Enter 로 골라도 모아 보기는 그대로 — 넣은 장이 골라진다', page.is_visible('#lec-sorter') and sel == [2], sel)
        page.screenshot(path=str(R.HERE / 'real130-sorter.png'))
        page.locator('.so-thumb').first.focus()
        page.keyboard.press('Escape')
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
print(f'\n{R.count}개 중 실패 {len(R.fails)}개 {R.fails}')
sys.exit(1 if R.fails else 0)
