"""0.147 — 누르면 바로 보이는 객체와 함께 든 equion 0.15.0 을 실제 창에서 (studio/DECISIONS.md S16).

- 진짜 누르기와 두 번 누르기가 WebView2 에서 미리보기와 남는 창으로 갈린다. 화살표로도.
- 함께 든 equion 이 0.15.0 이고, VAR 이 객체로 열린다.
  python studio/real/real147.py --exe "dist\\Lectern Studio\\Lectern.exe\""""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

os.environ['LECTERN_REAL_EDITION'] = 'studio'
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'real'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright  # noqa: E402

import realwin as R  # noqa: E402

BUNDLE = Path(R.EXE).parent / '_internal' / 'equion' / 'bin' / 'equion.exe' if R.EXE else None
EXE = BUNDLE if BUNDLE and BUNDLE.is_file() else Path(os.environ.get('EQUION_EXE', ''))
if not EXE.is_file():
    print('빌드본(--exe)이나 EQUION_EXE 가 있어야 합니다 — 건너뜁니다\n0개 중 실패 0개')
    sys.exit(0)
base = Path(tempfile.mkdtemp(prefix='lec-real147-'))
config, home, proj = base / 'config', base / 'home', base / '전망 연구'
for d in (config / 'addons', home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'theme': 'default'}), encoding='utf-8')
R.mark_seen(config)
os.environ['LECTERN_HOME'] = str(home)
os.environ['EQUION_UNDO_DIR'] = str(base / 'undo')
if EXE != BUNDLE:
    (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': str(EXE), 'version': '0.15.0', 'protocol': 3}), encoding='utf-8')


def eq(*args: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith('CLAUDE') and k not in ('PYTHONPATH', 'VIRTUAL_ENV', 'EQUION_WHO')}
    r = subprocess.run([str(EXE), *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    assert r.returncode == 0, (args, r.stdout[-300:], r.stderr[-300:])


eq('new', '소비.equion', '--example', 'macro_q')
eq('소비.equion', 'var', 'v1', 'dlog(Y)', 'R', '--lags', '2')
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
WIN = '.st-win:not([hidden])'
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
        page.set_default_timeout(15000)
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
        obj = lambda n: page.locator(f'.st-list .row.st-obj[data-obj="{n}"]')   # noqa: E731
        tabs = lambda: page.evaluate("() => [...document.querySelectorAll('.st-tab')].map((x) => [x.querySelector('[role=tab] span').firstChild.textContent, x.classList.contains('peek')])")   # noqa: E731
        drawn = lambda n: R.wait(lambda: page.evaluate("() => document.querySelector('.st-win:not([hidden]) .eq-title')?.textContent") == n and page.locator(f'{WIN} .eq-out table').count() > 0, 40)   # noqa: E731
        ver = subprocess.run([str(EXE), '--version'], capture_output=True, text=True).stdout
        R.check('함께 든 equion 은 0.15.0', '0.15.0' in ver, ver)
        page.locator('#lec-spaces button', has_text='분석').first.click()
        page.locator('.st-list .row.st-file').first.click()
        R.wait(lambda: obj('CP').count() == 1, 90)
        page.bring_to_front()
        obj('CP').click()
        R.check('한 번 누르면 미리보기로', drawn('CP') and tabs() == [['CP', True]], tabs())
        page.wait_for_timeout(700)
        obj('v1').click()
        R.check('VAR 도 — 그 자리에서 바뀐다', drawn('v1') and tabs() == [['v1', True]], tabs())
        page.screenshot(path=str(R.HERE / 'real147-var.png'))
        page.wait_for_timeout(700)
        obj('v1').dblclick()
        R.check('두 번 누르면 남는다', R.wait(lambda: tabs() == [['v1', False]], 10), tabs())
        page.wait_for_timeout(700)
        obj('CP').click()
        drawn('CP')
        page.keyboard.press('ArrowRight')
        R.check('화살표로 옮겨 멈추면 보인다', drawn('I') and tabs() == [['v1', False], ['I', True]], tabs())
        page.locator('.st-tab.peek [role=tab]').dblclick()
        R.check('탭을 두 번 눌러도 남는다', R.wait(lambda: not any(x[1] for x in tabs()), 10), tabs())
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
