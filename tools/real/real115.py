"""리서치 지도 (D219) — 실제 창(WebView2)에서: 지도 문서의 글 위 막대(질문·연결·빈 곳), [Claude 에 요청 ▾] 의 단계 넷, 연결을 눌러 그 문서로,
자료를 열면 상태줄 '리서치 2'(두 지도가 한 자료를 — 소유하지 않음), 사이드바 리서치 탭(D220 — '작업' › 리서치는 걷었다), 인쇄 미리보기에 막대가 없음(화면의 print 매체), 파일은 그대로.
요청 글은 누르지 않는다 (실제 터미널에 들어간다 — 글은 가장자리 점검 research·scen_115 가 본다).
  python tools/real/real115.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import shutil
import subprocess
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real115-'))
config = base / 'config'
config.mkdir()
proj = base / '과제'


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


write(proj / '리서치' / '수출.md', '---\nlectern: research\nquestion: AI 확산이 한국 수출에 주는 영향은?\n---\n\n# AI 확산과 한국 수출\n\n## 평가 기준\n- 코드로 재계산\n\n'
      '## 하위 질문\n- Q1 반도체 — [자료](../data/반도체.csv)\n- Q2 다른 업종\n\n## 답\n\n## 산출물\n- [보고서](../reports/보고서.md)\n')
write(proj / '반도체-가격.md', '---\nlectern: research\nquestion: 반도체 가격\n---\n\n# 반도체 가격\n\n- [같은 자료](data/반도체.csv)\n')
write(proj / 'data' / '반도체.csv', '월,수출\n1,10\n')
write(proj / 'reports' / '보고서.md', '# 보고서\n\n본문.\n')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'theme': 'notion', 'toc_visible': False}), encoding='utf-8')
before = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in proj.rglob('*') if p.is_file()}
S = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
BAR = "() => { const v = window.__S?.pane?.scroller?.querySelector(':scope > .rs-bar'); return v ? { q: v.querySelector('.rs-q').textContent, links: v.querySelector('.rs-links').textContent, gaps: [...v.querySelectorAll('.rs-gap')].map((g) => g.textContent) } : null; }"
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim()) : null; }"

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

        print('[사이드바 리서치 탭 (D220)]')
        R.check("'작업' 묶음에 리서치가 없다", page.evaluate("() => !document.querySelector('#lec-work .kind-head[data-kind=\"research\"]')"))
        page.click('#lec-sidebar [data-tab="basket"]')
        rows = R.wait(lambda: (r := page.evaluate("() => [...document.querySelectorAll('#lec-basket-list .bk-group')].map((x) => x.querySelector('.label').textContent)")) and len(r) >= 2 and r, 15)
        R.check('리서치 둘 — 근거함 없이도 묶음 줄', rows == ['AI 확산과 한국 수출', '반도체 가격'], rows)
        page.click('#lec-sidebar [data-tab="files"]')

        print('[지도 막대]')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: '리서치/수출.md' }))")
        bar = R.wait(lambda: page.evaluate(BAR), 20)
        R.check('질문·연결 2·연결 없는 하위 질문 1·답이 비었다', bar and bar['q'] == 'AI 확산이 한국 수출에 주는 영향은?' and bar['links'] == '연결 2'
                and bar['gaps'] == ['연결 없는 하위 질문 1', '답이 비었습니다'], bar)
        page.click('.rs-bar:visible .rs-ask')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=8000)
        items = page.evaluate(MENU) or []
        R.check('요청 메뉴 — 단계 넷 (누르지 않음)', all(h in items for h in ('좁게 — 질문', '넓게 쌓기 — 조사·분석', '정확하게 깎기 — 종합', '결과물')) and '종합 요청' in items, items)
        page.keyboard.press('Escape')
        page.click('.rs-bar:visible .rs-links')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=8000)
        page.locator('#lec-menu button[data-i]', has_text='reports/보고서.md').first.click()
        R.wait(lambda: page.evaluate(S) == 'doc|reports/보고서.md', 15)
        R.check('연결을 누르면 그 문서', page.evaluate(S) == 'doc|reports/보고서.md', page.evaluate(S))
        R.check('보통 문서에는 막대가 없다', page.evaluate(BAR) is None)

        print('[거꾸로 연결 — 상태줄]')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'code', path: 'data/반도체.csv' }))")
        R.wait(lambda: page.evaluate("() => { const b = document.querySelector('#lec-st-research'); return b && !b.hidden && b.textContent.trim(); }") == '리서치 2', 15)
        st = page.evaluate("() => document.querySelector('#lec-st-research').textContent.trim()")
        R.check('한 자료를 두 지도가 — 리서치 2', st == '리서치 2', st)
        page.click('#lec-st-research')
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=8000)
        page.locator('#lec-menu button[data-i]', has_text='반도체 가격').first.click()
        R.wait(lambda: page.evaluate(S) == 'doc|반도체-가격.md', 15)
        R.check('누르면 그 지도로', page.evaluate(S) == 'doc|반도체-가격.md', page.evaluate(S))

        print('[인쇄 매체]')
        page.emulate_media(media='print')
        hidden = page.evaluate("() => { const v = window.__S.pane.scroller.querySelector(':scope > .rs-bar'); return !v || getComputedStyle(v).display === 'none'; }")
        page.emulate_media(media='screen')
        R.check('인쇄에는 막대가 없다', hidden)
        after = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in proj.rglob('*') if p.is_file()}
        R.check('파일은 그대로 (읽기만)', after == before, set(after) ^ set(before))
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
