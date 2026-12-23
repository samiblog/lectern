"""0.142.1 — 시계열 차트의 가로축 (D261) 을 실제 창(WebView2)에서: 분기 20년은 해만 눕혀서, 창을 좁히면 드문드문, Word 로 저장한 그림도 같은 자료로.
  python tools/real/real1421.py [--exe <Lectern.exe>]"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real1421-'))
config, home, proj = base / 'config', base / 'home', base / '분기 자료'
for d in (config, home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'show_titles': False}), encoding='utf-8')
R.mark_seen(config)
os.environ['LECTERN_HOME'] = str(home)
ROWS = [{'기간': f'{2006 + i // 4}Q{i % 4 + 1}', '값': round(100 + i + 6 * math.sin(i / 3), 1)} for i in range(80)]
SPEC = {'width': 'container', 'height': 220, 'data': {'values': ROWS}, 'mark': 'line',
        'encoding': {'x': {'field': '기간', 'type': 'ordinal', 'title': None, 'axis': {'labelOverlap': True}}, 'y': {'field': '값', 'type': 'quantitative', 'title': None}}}
DOC = proj / '생산.md'
DOC.write_text('# 생산\n\n그림 1. 분기 생산\n\n```vega-lite\n' + json.dumps(SPEC, ensure_ascii=False) + '\n```\n\n끝.\n', encoding='utf-8', newline='\n')
AXIS = """() => { const x = [...document.querySelectorAll('#lec-view pre.lec-chart .role-axis-label text')].filter((e) => /^20\\d\\d/.test(e.textContent) && e.getAttribute('opacity') !== '0');
  return { names: x.map((e) => e.textContent), turned: x.some((e) => /rotate\\((?!0\\))/.test(e.getAttribute('transform') || '')) }; }"""
errors: list[str] = []
win = None
try:
    with sync_playwright() as p:
        win, cdp = R.launch(proj, config)
        R.CONN.update(pw=p, cdp=cdp)
        for _ in range(120):
            try:
                b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.5)
        page = R.wait(lambda: R.app_page(b), 60)
        page.set_default_timeout(12000)
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
        page.locator('#lec-tree .row.file').first.click()
        R.wait(lambda: len(page.evaluate(AXIS)['names']) > 2, 40)
        wide = page.evaluate(AXIS)
        R.check('해만, 눕혀서', len(wide['names']) >= 5 and all(len(x) == 4 for x in wide['names']) and not wide['turned'], wide)
        page.screenshot(path=str(R.HERE / 'real1421.png'))
        page.set_viewport_size({'width': 620, 'height': 700})
        R.check('창을 좁히면 드문드문', R.wait(lambda: 2 <= len(page.evaluate(AXIS)['names']) < len(wide['names']) and not page.evaluate(AXIS)['turned'], 20), page.evaluate(AXIS))
        page.set_viewport_size({'width': 1400, 'height': 900})
        R.check('화면 오류 없음', not errors, errors[:5])
    skill = Path(R.EXE).parent / 'lectern-skill.exe' if R.EXE else None
    if skill and skill.is_file():
        out = base / '생산.docx'
        script = Path(R.EXE).parent / '_internal' / 'skills' / 'lectern-to-docx' / 'scripts' / 'build_docx.py'
        r = subprocess.run([str(skill), str(script), str(DOC), '--out', str(out)], capture_output=True, timeout=120)
        pics = [n for n in zipfile.ZipFile(out).namelist() if n.startswith('word/media/')] if out.exists() else []
        R.check('Word 에 차트가 그림으로', len(pics) == 1, (r.returncode, (r.stdout + r.stderr)[-300:]))
        if pics:
            (R.HERE / 'real1421-word.png').write_bytes(zipfile.ZipFile(out).read(pics[0]))
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    if win and win.poll() is None:
        win.terminate()
        try:
            win.wait(10)
        except Exception:   # noqa: BLE001
            win.kill()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
