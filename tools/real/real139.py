"""0.139 — Lectern Studio 가 표에 달아 둔 자료 줄을 Lectern 의 빌드본·설치본에서 열면 (D257): 글만 보이고 표시도 단추도 없다. Word 에도 주석이 나가지 않는다.
  python tools/real/real139.py [--exe <Lectern.exe>]"""
import base64
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real139-'))
config, home, proj = base / 'config', base / 'home', base / '보고서 폴더'
for d in (config, home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'work_alerts': False}), encoding='utf-8')
R.mark_seen(config)
os.environ['LECTERN_HOME'] = str(home)
DOC = ('# 소비 보고서\n\n표 1. 계수 추정값\n\n| 계수 | 추정값 |\n|---|---:|\n| c | 0.0012 |\n\n'
       '자료: 소비.equion · eq_c · 고친 차례 4 <!-- equion path="소비.equion" view="show eq_c" item=1 rev=4 sum=0123abcd-4567cdef -->\n')
(proj / '보고서.md').write_text(DOC, encoding='utf-8', newline='\n')
DOCX = """async (path) => {
  const { S } = await import('/static/js/store.js');
  const { postJSON, apiToken } = await import('/static/js/api.js');
  const r = await postJSON('/api/export/docx', { p: S.tab.id, path, style: '' });
  const buf = await (await fetch('/export-file/' + r.token + '.docx', { headers: { 'X-Token': apiToken() } })).arrayBuffer();
  let s = ''; new Uint8Array(buf).forEach((b) => { s += String.fromCharCode(b); });
  return btoa(s);
}"""
errors: list[str] = []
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
        page.set_default_timeout(12000)
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
        R.open_doc(page, '보고서.md')
        page.wait_for_timeout(1500)
        view = page.inner_text('#lec-view')
        R.check('자료 줄의 글만 보인다', '자료: 소비.equion · eq_c · 고친 차례 4' in view and 'path=' not in view, view[-200:])
        R.check('표시도 상태줄의 단추도 없다', page.locator('#lec-view .lec-ext-mark').count() == 0 and page.locator('#lec-st-sent').count() == 0)
        page.locator('#lec-view table').first.click(button='right')
        R.wait(lambda: page.locator('#lec-menu:not([hidden])').count() == 1, 10)
        menu = page.inner_text('#lec-menu')
        R.check('표의 우클릭 메뉴에 분석이 없다', menu and '분석' not in menu, menu)
        page.keyboard.press('Escape')
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(page.evaluate(DOCX, '보고서.md')))) as z:
            word = re.sub(r'<[^>]+>', '', z.read('word/document.xml').decode('utf-8'))
        R.check('Word — 자료 글은 있고 주석은 없다', '고친 차례 4' in word and 'path=' not in word and '&lt;!--' not in word, word[-200:])
        R.check('파일은 그대로', (proj / '보고서.md').read_text(encoding='utf-8') == DOC)
        R.check('화면 오류 없음', not errors, errors[:5])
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
