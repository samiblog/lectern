"""0.135 — 빌드본·설치본에서 사용설명서의 8장 'Equion' 과 AI 도구의 'Equion 스킬' (D253).

실제 창(WebView2)과 설치한 equion(0.11.1 이상 — 쪽 묶음과 등록의 스킬 자리)으로만 보이는 것:
- F1 의 사용설명서 창(따로 창)에 8 Equion 과 그 아래 equion 이 낸 쪽 8.1~8.12, 장 번호 9 한 일 · 10 설정 · 11 참고.
- 8 의 첫 쪽에 설치한 equion 의 판, 8.2 새 파일을 누르면 그 쪽. 따라하기 1 의 문서 사이 링크는 창 안에서.
- Equion 화면의 '설명서' 는 같은 사용설명서 창의 8 (새 창을 더 띄우지 않는다 — 예전의 Equion 설명서 창 eqdocs 는 없다).
- 설정 › AI 도구의 한눈에 'Equion 스킬' (개인 폴더는 임시 폴더 — LECTERN_HOME).
(묶음 밖 문서의 GitHub 링크는 기본 브라우저를 띄우므로 누르지 않는다 — 화면 점검 scen_135 가 본다.)
  python tools/real/real135.py [--exe <Lectern.exe>] [--equion <equion.exe>]
  (--equion 이 없으면 EQUION_EXE → PATH 의 equion → 옆 저장소 equion 의 .venv 차례로 찾는다)"""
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
out = subprocess.run([EQ, '--version'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout
VER = re.search(r'\d+\.\d+\.\d+', out).group(0)
if tuple(map(int, VER.split('.'))) < (0, 11, 1):
    print(f'equion {VER} — 0.11.1 이상이어야 합니다 (쪽 묶음 · 스킬 자리)\n0개 중 실패 1개')
    sys.exit(1)

base = Path(tempfile.mkdtemp(prefix='lec-real135-'))
config = base / 'config'
home = base / 'home'
proj = base / '처음 과제'
for d in (config, home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False}), encoding='utf-8')
(proj / '할 일.md').write_text('# 할 일\n\n- Equion 따라하기 1\n', encoding='utf-8', newline='\n')
os.environ['LECTERN_HOME'] = str(home)   # 이 PC 의 실제 ~/.claude 를 읽지 않게 (launch 가 os.environ 을 넘긴다)
ENV = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
TOC = "() => [...document.querySelectorAll('#lec-help-toc li.doc a')].map((a) => a.textContent.trim())"
EQ_TOC = f"() => ({TOC})().filter((x) => /^8\\.\\d/.test(x))"
H1 = "() => document.querySelector('#lec-help-view h1')?.textContent || ''"
VIEW = "() => document.querySelector('#lec-help-view')?.innerText || ''"
OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => [r.className.replace('ai-ov-', ''), r.querySelector('th').textContent, r.querySelector('td').textContent])"
DOCS_BTN = '.eq-view:visible .eq-bar [data-act=docs]'


def windows(b, key) -> int:
    """주소에 key 가 든 창의 수 — 다시 붙어 센다 (붙어 있던 연결에는 새 창이 보이지 않는다)"""
    b2 = R.CONN['pw'].chromium.connect_over_cdp(f"http://127.0.0.1:{R.CONN['cdp']}")
    return sum(1 for ctx in b2.contexts for pg in ctx.pages if key in R.href(pg))


win = None
try:
    print(f'[equion {VER} 등록 — {EQ}]')
    p0 = subprocess.run([EQ, 'lectern', 'install'], cwd=proj, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
    reg = json.loads((config / 'addons' / 'equion.json').read_text(encoding='utf-8')) if (config / 'addons' / 'equion.json').is_file() else {}
    R.check('equion lectern install 이 등록을 씀 — 스킬 자리도', p0.returncode == 0 and Path(reg.get('skill', '')).joinpath('SKILL.md').is_file(), (p0.stdout + p0.stderr)[-300:])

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

        print('[F1 — 사용설명서 창의 8 Equion]')
        page.locator('#lec-content').focus()
        page.keyboard.press('F1')
        mw = R.new_window(b, None, 40, key='help=1')
        R.check('사용설명서 창이 따로 뜬다 (help=1)', mw is not None)
        if mw is not None:
            mw.on('pageerror', lambda e: errors.append('설명서 창: ' + str(e)[:300]))
            R.check('— 8.1~8.12 (16쪽)', R.wait(lambda: len(mw.evaluate(EQ_TOC)) == 16, 90), mw.evaluate(EQ_TOC))
            toc = mw.evaluate(TOC)
            R.check('— 장 번호 8 Equion · 9 한 일 · 10 설정 · 11 참고', all(x in toc for x in ('8 Equion', '9 한 일', '10 설정', '11 참고')), toc[-8:])
            mw.locator('#lec-help-toc li.doc a', has_text='8 Equion').click()
            R.check(f'— 8 의 첫 쪽에 equion {VER}', R.wait(lambda: f'설치한 equion {VER} 이 낸 쪽입니다' in mw.evaluate(VIEW), 20), mw.evaluate(VIEW)[:300])
            mw.locator('#lec-help-view table a', has_text='8.2 새 파일').click()
            R.check('— 8.2 새 파일', R.wait(lambda: mw.evaluate(H1) == '새 파일', 10), mw.evaluate(H1))
            mw.screenshot(path=str(R.HERE / 'real135-chapter.png'))
            mw.locator('#lec-help-toc li.doc a', has_text='8.11.1 따라하기 1.').click()
            R.check('— 8.11.1 따라하기 1', R.wait(lambda: mw.evaluate(H1).startswith('따라하기 1.'), 10), mw.evaluate(H1))
            mw.locator('#lec-help-view a[href="follow-02-monthly.md"]').first.click()
            R.check('— 문서 사이 링크는 창 안에서 (따라하기 2)', R.wait(lambda: mw.evaluate(H1).startswith('따라하기 2.'), 10), mw.evaluate(H1))

            print("[Equion 화면의 '설명서' — 같은 창의 8]")
            page.bring_to_front()
            tabbtn = page.locator('.side-tabs [data-tab="equion"]')
            R.check('사이드바 탭 줄에 Equion', R.wait(lambda: tabbtn.is_visible(), 20))
            tabbtn.click()
            page.click('#lec-equion-new')
            R.check("시작 화면에 '설명서' 단추", R.wait(lambda: page.locator(DOCS_BTN).is_visible(), 90))
            page.locator(DOCS_BTN).click()
            R.check('— 사용설명서 창이 8 Equion 으로 (새 창 없이)', R.wait(lambda: mw.evaluate(H1) == 'Equion', 20) and windows(b, 'help=1') == 1, [mw.evaluate(H1), windows(b, 'help=1')])
            R.check('— 예전의 Equion 설명서 창(eqdocs)은 없다', windows(b, 'eqdocs=1') == 0)
            mw.locator('#lec-help-scroll').focus()
            try:
                mw.keyboard.press('F1')
            except Exception:   # noqa: BLE001 — 키를 떼기 전에 창이 닫힌다
                pass
            R.check('설명서 창에서 F1 — 창이 닫힌다', R.wait(lambda: windows(b, 'help=1') == 0, 15))

        print('[설정 › AI 도구 — Equion 스킬]')
        page.bring_to_front()
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])', timeout=20000)
        page.click('#lec-settings .set-nav button[data-set="ai"]')
        R.wait(lambda: '확인 중…' not in page.inner_text('#lec-aiov'), 30)
        row = next((r for r in page.evaluate(OV) if r[1] == 'Equion 스킬'), None)
        R.check(f"한눈에 'Equion 스킬' — 없음, 설치한 Equion {VER}", row is not None and row[0] == 'none' and VER in row[2], row)
        page.screenshot(path=str(R.HERE / 'real135-ai.png'))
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
