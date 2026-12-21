"""0.133 — 빌드본·설치본에서 Equion 설명서 (D251). Lectern 0.133~0.134 의 것 — 0.135 부터 설명서는 사용설명서의 8장이라 real135 가 본다 (D253).

실제 창(WebView2)과 설명서를 함께 설치한 equion(0.10.1 이상)으로만 보이는 것:
- Equion 시작 화면의 '설명서' 가 따로 창(사용설명서 창과 같은 종류의 독립창)을 띄우고, 그 창에 equion 의 사용설명서·따라하기가 뜬다.
- 창 이름이 'Equion 설명서 - Lectern', 옆에 equion 판. 문서 사이 링크는 창 안에서.
- 다시 누르면 새 창을 더 띄우지 않고 그 창이 받는다. 그 창에서 F1 은 창을 닫는다.
(묶음 밖 문서의 GitHub 링크는 기본 브라우저를 띄우므로 누르지 않는다 — 화면 점검 scen_133 이 본다.)
  python tools/real/real133.py [--exe <Lectern.exe>] [--equion <equion.exe>]
  (--equion 이 없으면 EQUION_EXE → PATH 의 equion → 옆 저장소 equion 의 .venv 차례로 찾는다)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

if tuple(map(int, R.VERSION.split('.'))) >= (0, 135, 0):   # 0.135 부터 Equion 설명서는 사용설명서의 8장 — real135 가 본다 (D253)
    print(f'Lectern {R.VERSION}: Equion 설명서 창은 0.135 에서 사용설명서의 8장이 되어 real135 가 본다 — 건너뜀\n0개 중 실패 0개')
    sys.exit(0)

args = R.args
EQ = None
if '--equion' in args:
    i = args.index('--equion')
    EQ = str(Path(args[i + 1]).resolve())
    del args[i:i + 2]
if not EQ:
    dev = R.REPO.parent / 'equion' / '.venv' / 'Scripts' / 'equion.exe'
    EQ = os.environ.get('EQUION_EXE') or shutil.which('equion') or (str(dev) if dev.is_file() else None)
if not EQ:
    print('equion 을 찾지 못했습니다 — --equion 으로 주세요\n0개 중 실패 1개')
    sys.exit(1)

base = Path(tempfile.mkdtemp(prefix='lec-real133-'))
config = base / 'config'
proj = base / '처음 과제'
for d in (config, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False}), encoding='utf-8')
(proj / '할 일.md').write_text('# 할 일\n\n- Equion 따라하기 1\n', encoding='utf-8', newline='\n')
ENV = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
OPEN = "() => !document.querySelector('#lec-help').hidden"
TOC = "() => [...document.querySelectorAll('#lec-help-toc li.doc a')].map((a) => a.textContent.trim())"
DOCS_BTN = '.eq-view:visible .eq-bar [data-act=docs]'


def open_count(b) -> int:
    """떠 있는 Equion 설명서 창의 수 — 다시 붙어 센다 (붙어 있던 연결에는 새 창이 보이지 않는다)"""
    b2 = R.CONN['pw'].chromium.connect_over_cdp(f"http://127.0.0.1:{R.CONN['cdp']}")
    return sum(1 for ctx in b2.contexts for pg in ctx.pages if 'eqdocs=1' in R.href(pg))


win = None
try:
    print(f'[equion 등록 — {EQ}]')
    p0 = subprocess.run([EQ, 'lectern', 'install'], cwd=proj, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
    R.check('equion lectern install 이 등록을 씀', p0.returncode == 0 and (config / 'addons' / 'equion.json').is_file(), (p0.stdout + p0.stderr)[-300:])
    p1 = subprocess.run([EQ, 'guide', 'docs'], cwd=proj, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    R.check('이 equion 은 설명서를 함께 설치했다 (equion guide docs)', p1.returncode == 0 and '| manual |' in p1.stdout, (p1.stdout + p1.stderr)[-300:])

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
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[Equion 시작 화면의 설명서]')
        tabbtn = page.locator('.side-tabs [data-tab="equion"]')
        R.check('사이드바 탭 줄에 Equion', R.wait(lambda: tabbtn.is_visible(), 20))
        tabbtn.click()
        page.click('#lec-equion-new')
        R.check("시작 화면에 '설명서' 단추", R.wait(lambda: page.locator(DOCS_BTN).is_visible(), 90))
        page.locator(DOCS_BTN).click()
        dw = R.new_window(b, None, 40, key='eqdocs=1')
        R.check('따로 창이 뜬다 (eqdocs=1)', dw is not None)
        if dw is not None:
            R.check('— 창에 Equion 설명서가 뜬다', R.wait(lambda: dw.evaluate(OPEN) and len(dw.evaluate(TOC)) == 6, 60), dw.evaluate(TOC) if dw else None)
            R.check("— 이름 'Equion 설명서', 창 제목도", dw.inner_text('#lec-help-name') == 'Equion 설명서' and dw.evaluate('document.title').startswith('Equion 설명서 - Lectern'),
                    [dw.inner_text('#lec-help-name'), dw.evaluate('document.title')])
            R.check('— 옆에 equion 판', dw.inner_text('#lec-help-ver').startswith('equion 0.'), dw.inner_text('#lec-help-ver'))
            dw.locator('#lec-help-toc li.doc a', has_text='따라하기 1.').click()
            R.check('따라하기 1 을 연다', R.wait(lambda: dw.inner_text('#lec-help-view h1').startswith('따라하기 1.'), 10))
            dw.locator('#lec-help-view a[href="follow-02-monthly.md"]').first.click()
            R.check('— 문서 사이 링크는 창 안에서 (따라하기 2)', R.wait(lambda: dw.inner_text('#lec-help-view h1').startswith('따라하기 2.'), 10))
            dw.screenshot(path=str(R.HERE / 'real133-docs.png'))
            R.check('메인 창은 Equion 시작 화면 그대로', not page.evaluate(OPEN) and page.evaluate(f"() => !!{CUR}"))

            print('[다시 누르면 그 창이 받는다 · F1 은 창을 닫는다]')
            page.locator(DOCS_BTN).click()
            time.sleep(3)
            R.check('Equion 설명서 창은 하나', open_count(b) == 1, open_count(b))
            dw.locator('#lec-help-scroll').focus()
            try:
                dw.keyboard.press('F1')
            except Exception:   # noqa: BLE001 — 키를 떼기 전에 창이 닫힌다
                pass
            R.check('설명서 창에서 F1 — 창이 닫힌다', R.wait(lambda: open_count(b) == 0, 15))
        R.check('창의 스크립트 오류 없음', not errors, errors)
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    if win:
        win.terminate()
        try:
            win.wait(10)
        except Exception:   # noqa: BLE001
            win.kill()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
