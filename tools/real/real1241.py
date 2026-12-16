"""0.124.1 — 빌드본·설치본의 사용설명서 7.7 리서치 흐름 (2026-12-17 사용자 요청): F1 의 사용설명서 창(실제 독립창)에서
트리의 '7.7 리서치 흐름' 을 열면 제목·흐름 그림(mermaid — 질문 바꾸기 화살표)·표가 그려지고, '질문 바꾸기' 절이 있고,
관련 표의 링크로 7.5 리서치 지도에 간다. 7.5 의 관련 표에서도 이 쪽으로 온다.
  python tools/real/real1241.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import shutil
import subprocess
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real1241-'))
config = base / 'config'
proj = base / '리서치'
proj.mkdir(parents=True)
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
(proj / '글.md').write_text('# 글\n\n본문\n', encoding='utf-8')

TITLE = "() => document.querySelector('#lec-help h1')?.textContent.trim() || ''"
VIEW = """() => { const v = document.querySelector('#lec-help-view');
  return { svgFlow: [...v.querySelectorAll('svg')].some((s) => s.textContent.includes('질문 바꾸기') && s.textContent.includes('결과물')),
           tables: v.querySelectorAll('table').length,
           heads: [...v.querySelectorAll('h2')].map((h) => h.textContent.trim()) }; }"""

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
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)

        print('[F1 — 사용설명서 창에서 7.7 리서치 흐름]')
        page.locator('#lec-content').focus()
        page.keyboard.press('F1')
        hw = R.new_window(b, None, 30, key='help=1')
        R.check('F1 — 사용설명서 창', hw is not None)
        if hw:
            errors = []
            hw.on('pageerror', lambda e: errors.append(str(e)[:300]))
            R.check('— 트리가 그려진다', R.wait(lambda: hw.evaluate("document.querySelectorAll('#lec-help-toc a').length > 50"), 20))
            hw.locator('#lec-help-toc a', has_text='리서치 흐름').first.click()
            R.check('트리의 7.7 리서치 흐름 — 그 쪽이 열린다', R.wait(lambda: hw.evaluate(TITLE) == '리서치 흐름', 15), hw.evaluate(TITLE))
            R.check('— 흐름 그림 (질문 바꾸기 화살표까지)', R.wait(lambda: hw.evaluate(VIEW)['svgFlow'], 15), hw.evaluate(VIEW))
            v = hw.evaluate(VIEW)
            R.check('— 표 열하나 · 질문 바꾸기 절', v['tables'] == 11 and '질문 바꾸기' in v['heads'], v)
            hw.screenshot(path=str(R.HERE / 'real1241.png'))
            hw.locator('#lec-help-view').get_by_role('link', name='리서치 지도', exact=True).last.click()
            R.check('관련 표의 링크 — 7.5 리서치 지도로', R.wait(lambda: hw.evaluate(TITLE) == '리서치 지도', 15), hw.evaluate(TITLE))
            hw.locator('#lec-help-view').get_by_role('link', name='리서치 흐름', exact=True).last.click()
            R.check('7.5 의 관련 표에서 다시 7.7 로', R.wait(lambda: hw.evaluate(TITLE) == '리서치 흐름', 15), hw.evaluate(TITLE))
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
