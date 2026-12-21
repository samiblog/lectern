"""0.134 — 빌드본·설치본에서 Equion 화면을 자료로 (규약 판 2, D252).

실제 창(WebView2)과 실제로 설치한 equion(0.11 이상)으로만 보이는 것:
- `equion lectern install` 이 등록에 판 2 를 적고, Lectern 이 판 2 로 인사한다 — 시작 화면은 equion 이 보낸 것 ('처음이라면' · 카드 셋).
- '예제로 바로 시작' 한 번으로 나라.equion 이 생기고 열린다. 알림의 '따라하기 1 열기' 는 Equion 설명서 창(따로 창)을 따라하기 1 로.
- 내 자료 파일로: 읽지 못하는 표는 미리보기에 까닭과 'Claude 에게 맡기기', 읽히는 표는 빈 폴더 '분석' 에 만든다.
  python tools/real/real134.py [--exe <Lectern.exe>] [--equion <equion.exe>]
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

base = Path(tempfile.mkdtemp(prefix='lec-real134-'))
config = base / 'config'
proj = base / '첫 분석'
for d in (config, proj / '자료', proj / '분석'):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False}), encoding='utf-8')
(proj / '할 일.md').write_text('# 할 일\n\n- Equion 파일 만들기\n', encoding='utf-8', newline='\n')
rows = ['date,GDP,CONS'] + [f'{2010 + i // 4}Q{i % 4 + 1},{100 + i * 1.5:.1f},{60 + i:.1f}' for i in range(40)]
(proj / '자료' / '분기 자료.csv').write_text('\n'.join(rows) + '\n', encoding='utf-8')
(proj / '자료' / '통계표.csv').write_text('국민계정 주요 지표\n단위: 십억원\n,GDP,CONS\n2010Q1,100,60\n2010Q2,101,61\n', encoding='utf-8')
ENV = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
BEFORE = f"() => {{ const n = {CUR}?.querySelector('.eq-before'); return n && !n.hidden ? n.innerText : ''; }}"
NOTICE = f"() => {{ const n = {CUR}?.querySelector('.eq-notice'); return n && !n.hidden ? n.innerText : ''; }}"
PREVIEW = f"() => {CUR}?.querySelector('.eq-form .eq-preview')?.innerText || ''"
PATH = "() => window.__S?.pane?.eqv?.path"

win = None
try:
    print(f'[equion 등록 — {EQ}]')
    p0 = subprocess.run([EQ, 'lectern', 'install'], cwd=proj, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
    reg = json.loads((config / 'addons' / 'equion.json').read_text(encoding='utf-8')) if (config / 'addons' / 'equion.json').is_file() else {}
    R.check('equion lectern install — 등록에 규약 판 2', p0.returncode == 0 and reg.get('protocol') == 2, (p0.stdout + p0.stderr)[-300:] + str(reg))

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
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")

        print('[시작 화면 — equion 이 보낸 화면]')
        tabbtn = page.locator('.side-tabs [data-tab="equion"]')
        R.check('사이드바 탭 줄에 Equion', R.wait(lambda: tabbtn.is_visible(), 20))
        tabbtn.click()
        page.click('#lec-equion-new')
        R.check("'처음이라면 — 예제로 바로 시작'", R.wait(lambda: '예제로 바로 시작' in page.evaluate(BEFORE), 90), page.evaluate(BEFORE))
        view = page.locator('.eq-view:visible')
        R.check('— 새 파일은 카드 셋부터 (경로 칸 없음)', view.locator('.eq-cards .eq-pick').count() == 3 and view.locator('[name=path]').count() == 0)
        page.screenshot(path=str(R.HERE / 'real134-start.png'))

        print('[예제로 바로 시작 → 따라하기 1]')
        view.locator('.eq-before button', has_text='예제로 바로 시작').click()
        R.check('나라.equion 이 생기고 열린다', R.wait(lambda: (proj / '나라.equion').is_file() and page.evaluate(PATH) == '나라.equion', 90))
        R.check('— 알림: 따라하기 1 열기', R.wait(lambda: '따라하기 1' in page.evaluate(NOTICE), 30), page.evaluate(NOTICE))
        page.locator('.eq-view:visible .eq-notice button', has_text='따라하기 1 열기').click()
        dw = R.new_window(b, None, 40, key='help=1')   # 0.135 부터 사용설명서 창의 8.11.1 (D253 — 그 전은 Equion 설명서 창 eqdocs)
        R.check('— 사용설명서 창 (따로 창)', dw is not None)
        if dw is not None:
            R.check('— 따라하기 1 이 열린다', R.wait(lambda: dw.inner_text('#lec-help-view h1').startswith('따라하기 1.'), 60), dw.inner_text('#lec-help-view h1'))
            dw.locator('#lec-help-scroll').focus()
            try:
                dw.keyboard.press('F1')   # 설명서 창의 F1 은 창을 닫는다 (CDP 로 닫으면 연결이 끊긴다)
            except Exception:   # noqa: BLE001 — 키를 떼기 전에 창이 닫힌다
                pass
        page.bring_to_front()

        print('[내 자료 파일로]')
        page.click('#lec-equion-new')
        R.wait(lambda: page.evaluate(PATH) == '' and view.locator('.eq-cards .eq-pick').count() == 3, 60)
        view = page.locator('.eq-view:visible')
        view.locator('[data-pick=source][data-value=data]').click()
        R.check('프로젝트의 CSV 둘이 목록에', R.wait(lambda: view.locator('.eq-files .eq-pick').count() == 2, 30), view.locator('.eq-files .eq-pick').all_inner_texts())
        view.locator('[data-pick=data][data-value="자료/통계표.csv"]').click()
        R.check('읽지 못하는 표 — 미리보기에 까닭과 Claude 에게 맡기기', R.wait(lambda: view.locator('.eq-preview.bad button', has_text='맡기기').count() == 1, 60), page.evaluate(PREVIEW))
        page.screenshot(path=str(R.HERE / 'real134-bad.png'))
        view.locator('.eq-preview button', has_text='맡기기').click()
        pasted = page.evaluate('() => window.__pasted')
        R.check('— 맡기기는 그 파일의 요청 글을 터미널에', bool(pasted) and '@자료/통계표.csv' in pasted[-1], pasted)
        view.locator('[data-pick=data][data-value="자료/분기 자료.csv"]').click()
        R.check('읽히는 표 — 미리보기 · 이름 분기 자료', R.wait(lambda: '분기 2010Q1~2019Q4' in page.evaluate(PREVIEW)
                                                       and page.evaluate(f"() => {CUR}?.querySelector('.eq-form [name=name]')?.value") == '분기 자료', 60), page.evaluate(PREVIEW))
        R.check("— 빈 폴더 '분석' 도 둘 곳에", '분석' in view.locator('.eq-form select[name=folder] option').all_inner_texts(),
                view.locator('.eq-form select[name=folder] option').all_inner_texts())
        view.locator('.eq-form select[name=folder]').select_option('분석')
        R.wait(lambda: not view.locator('.eq-form [type=submit]').is_disabled() and view.locator('.eq-form [type=submit]').inner_text() == '분기 자료.equion 만들기', 30)
        view.locator('.eq-form [type=submit]').click()
        R.check('분석/분기 자료.equion 이 생기고 열린다', R.wait(lambda: (proj / '분석' / '분기 자료.equion').is_file() and page.evaluate(PATH) == '분석/분기 자료.equion', 90))
        page.screenshot(path=str(R.HERE / 'real134-made.png'))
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
