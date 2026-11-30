"""0.116 — 실제 창(WebView2)에서: 최근에 쓴 프로젝트 (D223 — 탭을 고른 차례, 열린 탭은 빼고), 리서치 탭의 새 리서치 칸 (D224 — 세 단계, 빈 지도로 시작,
막대의 빈 곳, 최근 순), 리서치 지도의 마인드맵 (D225 — Markmap 이 WebView2 에서 그려지는지: 노드의 글 폭, 연결을 누르면 그 문서, 인쇄 매체에 없음).
'Claude 에 시작 요청' 은 누르지 않는다 (실제 터미널에 들어간다 — 글은 가장자리 점검 research_start·scen_research_start 가 본다).
  python tools/real/real116.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import shutil
import subprocess
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real116-'))
config = base / 'config'
config.mkdir()
proj = base / '해운'
other = base / '참고'


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


write(proj / '시장-동향.md', '# 시장 동향\n\n운임이 오른다.\n')
(proj / 'research').mkdir()
write(other / '용어.md', '# 용어\n')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'theme': 'notion', 'toc_visible': False}), encoding='utf-8')
S = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
BAR = "() => { const v = window.__S?.pane?.scroller?.querySelector(':scope > .rs-bar'); return v ? { q: v.querySelector('.rs-q').textContent, gaps: [...v.querySelectorAll('.rs-gap')].map((g) => g.textContent) } : null; }"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.querySelector('.label, span')?.textContent.trim() || b.textContent.trim()) : null; }"
MM = """() => { const m = window.__S?.pane?.scroller?.querySelector(':scope > .rs-mm'); if (!m) return null;
  const fo = [...m.querySelectorAll('foreignObject')].map((f) => +f.getAttribute('width'));
  return { nodes: m.querySelectorAll('g.markmap-node').length, links: [...m.querySelectorAll('a.mm-link')].map((a) => a.dataset.path), root: m.querySelector('.mm-root')?.textContent,
    minW: fo.length ? Math.min(...fo) : 0, svgW: m.querySelector('svg.rs-mm-svg').getBoundingClientRect().width }; }"""

proc = None
try:
    with sync_playwright() as p:
        proc, cdp = R.launch(proj, config)
        R.CONN.update(pw=p, cdp=cdp)
        b = None
        for _ in range(120):
            try:
                b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.5)
        page = R.wait(lambda: R.app_page(b), 60)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        page.wait_for_timeout(1200)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[최근에 쓴 프로젝트 (D223)]')
        page.evaluate("(p) => import('/static/js/tabs.js').then((m) => m.openFolder(p))", str(other))
        R.wait(lambda: page.locator('#lec-tablist .lec-tab').count() == 2, 20)
        page.locator('#lec-tablist .lec-tab').nth(0).click()
        page.wait_for_timeout(500)
        page.locator('#lec-tablist .lec-tab', has_text='참고').click(button='middle')
        R.wait(lambda: page.locator('#lec-tablist .lec-tab').count() == 1, 15)
        page.click('#lec-btn-recent')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=8000)
        items = page.evaluate(MENU) or []
        page.keyboard.press('Escape')
        R.check('∨ — 최근에 쓴 프로젝트, 닫은 참고만 (열린 해운은 없다)', items[:2] == ['최근에 쓴 프로젝트', '참고'] and '해운' not in items, items)

        print('[리서치 탭의 새 리서치 칸 (D224)]')
        page.click('#lec-sidebar [data-tab="basket"]')
        page.wait_for_timeout(500)
        st = page.evaluate("() => ({ start: !document.querySelector('#lec-rs-start').hidden, steps: document.querySelectorAll('#lec-rs-steps li').length, ask: document.querySelector('#lec-rs-ask').textContent })")
        R.check('새 리서치 칸·세 단계·Claude 에 시작 요청', st['start'] and st['steps'] == 3 and st['ask'] == 'Claude 에 시작 요청', st)
        page.fill('#lec-rs-q', '다음 달 운임은 오르나?')
        page.click('#lec-rs-blank')
        page.wait_for_selector('#lec-newdoc:not([hidden])', timeout=8000)
        R.check('창 — 제목은 질문, 자리는 research', page.input_value('#lec-newdoc-title') == '다음 달 운임은 오르나' and page.input_value('#lec-newdoc-folder') == 'research',
                [page.input_value('#lec-newdoc-title'), page.input_value('#lec-newdoc-folder')])
        page.click('#lec-newdoc-go')
        made = proj / 'research' / '다음 달 운임은 오르나.md'
        R.wait(lambda: page.evaluate(S) == 'doc|research/다음 달 운임은 오르나.md', 20)
        bar = R.wait(lambda: page.evaluate(BAR), 20)
        R.check('지도 하나를 만들고 막대에 할 일 넷', made.exists() and bar and bar['gaps'] == ['평가 기준이 없습니다', '하위 질문이 없습니다', '연결이 없습니다', '답이 비었습니다'], bar)

        print('[마인드맵 (D225) — WebView2]')
        time.sleep(1.1)
        text = made.read_text(encoding='utf-8').replace('## 하위 질문\n', '## 하위 질문\n\n- Q1 수요 — [시장 동향](../시장-동향.md)\n- Q2 선복\n')
        made.write_text(text, encoding='utf-8', newline='\n')
        R.wait(lambda: (page.evaluate(BAR) or {}).get('gaps') == ['평가 기준이 없습니다', '연결 없는 하위 질문 1', '답이 비었습니다'], 20)
        page.locator('.rs-bar:visible .rs-mm-btn').click()
        mm = R.wait(lambda: (m := page.evaluate(MM)) and m['links'] == ['시장-동향.md'] and m, 30)
        R.check('Markmap 이 그린다 — 가운데 질문, 연결 하나, 노드 글에 폭이 있다', mm and mm['root'] == '다음 달 운임은 오르나?' and mm['minW'] > 10 and mm['svgW'] > 300, mm)
        page.wait_for_timeout(800)
        page.locator('.rs-mm:visible a.mm-link').first.click()
        R.wait(lambda: page.evaluate(S) == 'doc|시장-동향.md', 15)
        R.check('마인드맵의 연결을 누르면 그 문서', page.evaluate(S) == 'doc|시장-동향.md', page.evaluate(S))
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: 'research/다음 달 운임은 오르나.md' }))")
        R.wait(lambda: page.evaluate(MM), 15)
        page.emulate_media(media='print')
        hidden = page.evaluate("() => { const v = window.__S.pane.scroller.querySelector(':scope > .rs-mm'); return !v || getComputedStyle(v).display === 'none'; }")
        page.emulate_media(media='screen')
        R.check('인쇄에는 마인드맵이 없다', hidden)
        R.check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.fails.append('예외')
finally:
    if proc:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개', R.fails)
