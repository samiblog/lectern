"""0.128 — 빌드본·설치본에서 시작할 때 팁과 따라 해 보기의 입구 (D244 · D245).

실제 창(WebView2)에서만 보이는 것:
- 켜면 팁 카드 (startup_tips) — '설명서에서 보기' 가 진짜 사용설명서 창(pywebview 의 새 창)을 그 쪽으로 띄운다 (브라우저 점검은 덮는 보기).
- 사용설명서 창의 쪽 끝 '따라 해 보기: 과정' 이 창끼리 보내기(/api/window-send 의 tutor)로 메인 창의 과정을 연다.
- 예제 가이드 창의 상태줄 '따라 해 보기: 과정' 도 메인 창에 맡긴다.
  python tools/real/real128.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real128-'))
config = base / 'config'
proj = base / '내 일'
study = base / '공부'
for d in (config, proj, study):
    d.mkdir(parents=True)
(proj / '주간.md').write_text('# 주간\n\n이번 주.\n', encoding='utf-8')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'startup_tips': True}), encoding='utf-8')
TUTOR = "() => import('/static/js/tutor.js').then((m) => m.tutorNow())"
TIPS = json.loads((Path(__file__).resolve().parents[2] / 'web' / 'help' / 'tips.json').read_text(encoding='utf-8'))


def tutor(pg):
    try:
        return pg.evaluate(TUTOR) or {}
    except Exception:   # noqa: BLE001
        return {}


def tip(pg):
    try:
        return pg.inner_text('#lec-tip') if pg.is_visible('#lec-tip') else ''
    except Exception:   # noqa: BLE001
        return ''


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
        errors = []
        page.on('pageerror', lambda x: errors.append(str(x)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)

        print('[켜면 팁]')
        R.check('팁 카드 — 첫 팁은 따라 해 보기', bool(R.wait(lambda: TIPS[0]['ko'][:10] in tip(page), 15)), tip(page))
        page.click('#lec-tip button[data-act="next"]')
        page.click('#lec-tip button[data-act="next"]')
        R.check('— 다음 팁 두 번이면 단축키 표', TIPS[2]['ko'][:10] in tip(page), tip(page))
        page.screenshot(path=str(R.HERE / 'real128-tip.png'))
        page.click('#lec-tip button[data-act="manual"]')
        win = R.new_window(b, key='help=1')
        R.check('설명서에서 보기 — 사용설명서 창이 뜬다', bool(win), win and R.href(win))
        if win:
            win.on('pageerror', lambda x: errors.append('설명서 창: ' + str(x)[:300]))
            R.check('— 그 쪽 (단축키)', bool(R.wait(lambda: win.inner_text('#lec-help h1').strip() == '단축키', 20)), win.inner_text('#lec-help h1') if win.is_visible('#lec-help h1') else '-')
            R.check('— 설명서 창에는 팁이 없다', not win.is_visible('#lec-tip'))

            print('[설명서 창의 쪽 끝 → 메인 창의 과정]')
            win.evaluate("() => import('/static/js/store.js').then((m) => m.emit('manual-page', '4.9'))")
            win.wait_for_selector('.help-try button[data-tutor="doc-check"]', timeout=20000)
            win.locator('.help-try button[data-tutor="doc-check"]').scroll_into_view_if_needed()
            win.click('.help-try button[data-tutor="doc-check"]')
            R.check('— 메인 창이 연습 폴더를 만들 자리를 묻는다', bool(R.wait(lambda: page.is_visible('#lec-tutor-make'), 20)))
            R.check('— 팁은 걷혔다', not page.is_visible('#lec-tip'))
            page.fill('#lec-tutor-parent', str(study))
            page.click('#lec-tutor-create')
            practice = study / 'Lectern 연습'
            R.check('— 만들면 문서 점검이 시작된다', bool(R.wait(lambda: tutor(page).get('course') == 'doc-check' and page.is_visible('#lec-tutor-card'), 30)), tutor(page))
            R.check('— 연습 파일', (practice / '따라-해-보기' / '문서-점검-연습.md').is_file())
            page.screenshot(path=str(R.HERE / 'real128-doccheck.png'))

        print('[예제 가이드 창의 상태줄 → 메인 창의 과정]')
        page.evaluate("() => import('/static/js/tabs.js').then((m) => m.openSamples('guide/09-Lectern-슬라이드.md'))")
        guide = R.new_window(b, key='guide=1')
        R.check('예제 가이드 창이 뜬다', bool(guide), guide and R.href(guide))
        if guide:
            guide.on('pageerror', lambda x: errors.append('가이드 창: ' + str(x)[:300]))
            ok = R.wait(lambda: guide.is_visible('#lec-st-tutor') and '슬라이드' in guide.inner_text('#lec-st-tutor'), 30)
            R.check('— 상태줄에 따라 해 보기: 슬라이드', bool(ok), guide.inner_text('#lec-st-tutor') if guide.is_visible('#lec-st-tutor') else '-')
            if ok:
                guide.click('#lec-st-tutor')
                R.check('— 메인 창이 슬라이드 과정을 연다', bool(R.wait(lambda: tutor(page).get('course') == 'slides', 20)), tutor(page))

        print('[다시 켜면 다음 팁]')
        nxt = json.loads((config / 'config.json').read_text(encoding='utf-8')).get('tip_next')
        R.check('설정에 다음 팁의 차례 (셋째 다음)', nxt == 3, nxt)
        R.check('화면 오류 없음', not errors, errors[:3])
except Exception:
    traceback.print_exc()
    R.fails.append('예외')
finally:
    if proc:
        proc.terminate()
        try:
            proc.wait(15)
        except Exception:   # noqa: BLE001
            proc.kill()
    import shutil
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개 {R.fails}')
sys.exit(1 if R.fails else 0)
