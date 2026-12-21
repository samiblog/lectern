"""0.131 — 빌드본·설치본에서 Equion 추가 기능 (D249).

실제 창(WebView2)과 실제로 설치한 equion 으로만 보이는 것:
- equion 의 `lectern install` 이 쓴 등록으로 사이드바 탭 줄에 Equion 탭이 생긴다 (빌드본의 Python 설정이 작업 프로세스에 새지 않는다).
- 예제 자료로 새 .equion 파일을 만들고, 폼으로 식을 추정하면 결과 표가 화면에 나오고 파일에 식이 든다.
- 터미널 쪽 equion 이 같은 파일을 고치면 화면이 알아챈다 (보던 실행 결과는 그대로 두고 알림, 사이드바는 새 내용).
  python tools/real/real131.py [--exe <Lectern.exe>] [--equion <equion.exe>]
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

base = Path(tempfile.mkdtemp(prefix='lec-real131-'))
config = base / 'config'
proj = base / '연구'
for d in (config, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False}), encoding='utf-8')
(proj / '메모.md').write_text('# 메모\n\n연습 폴더입니다.\n', encoding='utf-8', newline='\n')
FILE = '소비.equion'
ENV = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"   # 지금 문서 탭의 Equion 화면
OUT = f"() => {CUR}?.querySelector('.eq-out')?.innerText || ''"
NOTICE = f"() => {{ const n = {CUR}?.querySelector('.eq-notice'); return n && !n.hidden ? n.innerText : ''; }}"
SIDE = "() => [...document.querySelectorAll('#lec-equion-list .row')].map((r) => r.innerText.replace(/\\s+/g, ' ').trim())"


def term(*a):
    """터미널의 Claude 처럼 equion 을 친다 — (종료 코드, 출력)"""
    p = subprocess.run([EQ, *a], cwd=proj, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
    return p.returncode, p.stdout + p.stderr


win = None
try:
    print(f'[equion 등록 — {EQ}]')
    rc, out = term('lectern', 'install')
    R.check('equion lectern install 이 등록을 씀', rc == 0 and (config / 'addons' / 'equion.json').is_file(), out[-300:])
    reg = json.loads((config / 'addons' / 'equion.json').read_text(encoding='utf-8'))
    R.check('등록의 실행 파일이 그 equion', Path(reg['exe']).resolve() == Path(EQ).resolve() or reg.get('args'), reg)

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

        print('[Equion 탭]')
        tabbtn = page.locator('.side-tabs [data-tab="equion"]')
        R.check('사이드바 탭 줄에 Equion', R.wait(lambda: tabbtn.is_visible(), 20))
        tabbtn.click()
        R.check('아직 파일이 없다고', R.wait(lambda: '없습니다' in page.inner_text('#lec-equion-info'), 30), page.inner_text('#lec-equion-info'))

        print('[새 파일 — 예제 자료]')
        page.click('#lec-equion-new')
        V1 = f"() => [...({CUR}?.querySelectorAll('[name=example] option') || [])].some((o) => o.value === 'macro_q')"
        V2 = f"() => !!{CUR}?.querySelector('.eq-form [data-pick=source]')"   # 규약 판 2 (Lectern 0.134 · equion 0.11 — D252): equion 이 보낸 새 파일 폼
        R.check('새 파일 폼 (예전 폼 또는 판 2 의 카드)', R.wait(lambda: page.evaluate(V1) or page.evaluate(V2), 90))
        view = page.locator('.eq-view:visible')
        if page.evaluate(V2):
            view.locator('[data-pick=source][data-value=example]').click()
            R.check('— 예제 카드에 가상 나라 분기', R.wait(lambda: view.locator('[data-pick=example][data-value=macro_q]').count() == 1, 30))
            view.locator('[data-pick=example][data-value=macro_q]').click()
            R.wait(lambda: page.evaluate(f"() => {CUR}?.querySelector('.eq-form [name=name]')?.value === '나라'"), 30)
            view.locator('.eq-form [name=name]').fill(FILE.removesuffix('.equion'))
            view.locator('.eq-form details.eq-more summary').first.click()
            view.locator('.eq-form [name=title]').fill('소비 연습')
            R.check('— 단추에 만들 파일 이름', R.wait(lambda: view.locator('.eq-form [type=submit]').inner_text() == f'{FILE} 만들기', 30),
                    view.locator('.eq-form [type=submit]').inner_text())
        else:
            view.locator('[name=path]').fill(FILE)
            view.locator('[name=title]').fill('소비 연습')
            view.locator('[name=example]').select_option('macro_q')
        view.locator('.eq-form [type=submit]').click()
        R.check('파일이 생김', R.wait(lambda: (proj / FILE).is_file(), 60))
        R.check('개요에 시리즈 표', R.wait(lambda: 'CP' in page.evaluate(OUT), 30), page.evaluate(OUT)[:300])
        R.check('사이드바에 파일 행', R.wait(lambda: any(FILE in r for r in page.evaluate(SIDE)), 20), page.evaluate(SIDE))

        print('[폼으로 식 추정]')
        view.locator('.eq-group[data-group="추정"]').click()
        R.menu_click(page, '식 추정')
        R.check('폼이 열림', R.wait(lambda: page.evaluate(f"() => !!{CUR}?.querySelector('.eq-form [name=\"a:spec\"]')"), 10))
        view.locator('[name="a:name"]').fill('cons')
        view.locator('[name="a:spec"]').fill('dlog(CP) c dlog(Y) dlog(CP(-1))')
        view.locator('.eq-form [type=submit]').click()
        R.check('추정 결과 표', R.wait(lambda: 'dlog(Y)' in page.evaluate(OUT) and page.evaluate(f"() => !!{CUR}?.querySelector('.eq-out table')"), 90),
                page.evaluate(OUT)[:300] + ' / ' + page.evaluate(NOTICE))
        doc = json.loads((proj / FILE).read_text(encoding='utf-8'))
        R.check('파일에 식이 들어감', 'cons' in json.dumps(doc.get('objects', {}), ensure_ascii=False).lower(), list(doc))
        page.screenshot(path=str(R.HERE / 'real131-estimate.png'))

        print('[터미널 쪽 equion 이 같은 파일을 고침]')
        rev0 = page.evaluate("() => window.__S?.pane?.eqv?.revision ?? 0")
        rc, out = term(FILE, 'memo', 'judge', '소비는 소득에 따라 움직인다')
        R.check('명령줄로 메모를 더함', rc == 0, out[-300:])
        # 실행 결과를 보던 중이라 결과는 지우지 않고 바뀌었다고만 알린다 (보기를 보던 중이면 다시 읽는다 — edges/equion.py)
        R.check('결과는 두고 파일이 바뀌었다고 알림', R.wait(lambda: '바뀌었습니다' in page.evaluate(NOTICE) and 'dlog(Y)' in page.evaluate(OUT), 30), page.evaluate(NOTICE))
        R.check('고친 차례가 올라감', page.evaluate("() => window.__S?.pane?.eqv?.revision ?? 0") > rev0)
        R.check('사이드바에 메모 judge', R.wait(lambda: any('judge' in r for r in page.evaluate(SIDE)), 20), page.evaluate(SIDE))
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
