"""0.138 — Lectern 의 빌드본·설치본에는 분석의 흔적이 없다 (D256).

0.137 까지 Equion 탭을 쓰던 PC 를 흉내 낸다 — equion 이 등록되어 있고 설정에 친 줄이 남아 있다.
- 창 이름 Lectern, 사이드바 탭 넷, 공간 스위치 없음, F9·Shift+F9 는 아무 일도 하지 않는다.
- 사용설명서 창의 차례는 10장까지. 프로그램 폴더에 Studio 의 파일이 없다.
- 설정 파일에 남은 옛 값은 지우지 않는다 (Studio 로 올리면 이어 쓴다).
  python tools/real/real138.py [--exe <Lectern.exe>]"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real138-'))
config, home, proj = base / 'config', base / 'home', base / '보고서 폴더'
for d in (config / 'addons', home, proj):
    d.mkdir(parents=True)
KEY = os.path.normcase(str(proj))
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'work_alerts': False, 'ref_windows': 'on',
                                                'projects': {KEY: {'doc': None, 'scroll': {}, 'docs': [], 'equion_lines': [{'line': 'an adf Y'}]}}}), encoding='utf-8')
(config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': str(base / 'equion.exe'), 'version': '0.12.0', 'protocol': 2}), encoding='utf-8')
(proj / '보고서.md').write_text('# 보고서\n\n소비를 본다.\n', encoding='utf-8', newline='\n')
(proj / '모형.equion').write_text('{}', encoding='utf-8')
os.environ['LECTERN_HOME'] = str(home)
WORDS = re.compile(r'equion|분석 공간|작업 파일 창|Studio', re.I)
errors: list[str] = []
win = None
try:
    if R.EXE:
        names = [str(x.relative_to(Path(R.EXE).parent)) for x in Path(R.EXE).parent.rglob('*')]
        R.check('프로그램 폴더에 Studio 의 파일이 없다', len(names) > 100 and not [x for x in names if WORDS.search(x)], [x for x in names if WORDS.search(x)][:5])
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
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
        title = subprocess.run(['powershell', '-NoProfile', '-Command', f'[Console]::OutputEncoding=[Text.Encoding]::UTF8; (Get-Process -Id {win.pid}).MainWindowTitle'],
                               capture_output=True, text=True, encoding='utf-8', timeout=60).stdout.strip()
        R.check('창 이름은 Lectern', 'Lectern' in title and 'Studio' not in title, title)
        R.check('사이드바 탭 넷, 공간 스위치 없음', page.evaluate("() => [document.querySelectorAll('.side-tabs button:not([hidden])').length, document.querySelectorAll('#lec-spaces, #lec-space').length]") == [4, 0])
        R.open_doc(page, '보고서.md')
        page.locator('#lec-content').focus()
        page.keyboard.press('F9')
        page.keyboard.press('Shift+F9')
        page.wait_for_timeout(400)
        R.check('F9 · Shift+F9 — 아무 일도 없다', page.evaluate("() => !/space-/.test(document.documentElement.className) && document.querySelector('#lec-view').innerText.includes('소비를 본다')"))
        R.check('화면 어디에도 분석의 말이 없다', not WORDS.search(page.evaluate("() => document.body.textContent").replace('모형.equion', '')), WORDS.findall(page.evaluate("() => document.body.textContent").replace('모형.equion', ''))[:5])
        page.keyboard.press('F1')
        mw = R.new_window(b, None, 40, key='help=1')
        R.check('F1 — 사용설명서 창', mw is not None)
        if mw is not None:
            toc = "() => [...document.querySelectorAll('#lec-help-toc li.doc a')].map((a) => a.textContent.trim())"
            R.wait(lambda: len(mw.evaluate(toc)) > 40, 60)
            rows = mw.evaluate(toc)
            R.check('차례는 10장까지', any(x.startswith('10') for x in rows) and not [x for x in rows if x.startswith('11') or WORDS.search(x)], rows[-5:])
        entry = lambda: json.loads((config / 'config.json').read_text(encoding='utf-8'))['projects'][KEY]   # noqa: E731
        page.evaluate("() => { const el = document.querySelector('#lec-content'); el.scrollTop = 1; el.dispatchEvent(new Event('scroll')); }")
        page.evaluate("() => window.dispatchEvent(new Event('pagehide'))")
        R.wait(lambda: entry().get('doc') == '보고서.md', 15)
        R.check('읽던 자리를 적어도 옛 설정 값은 그대로 둔다', entry().get('equion_lines') == [{'line': 'an adf Y'}] and entry().get('doc') == '보고서.md', entry())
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
