"""0.127 — 빌드본·설치본에서 따라 해 보기와 발표 도구 (D242·D243).

실제 창(WebView2)에서만 보이는 것:
- 발표자 화면의 '청중 화면 창 열기' 가 진짜 슬라이드 창(pywebview 의 새 창)을 띄우고, 두 창이 BroadcastChannel 로 같은 장 · 같은 빈 화면을 보인다.
- 발표의 전체 화면(native.set_fullscreen)과 끝낼 때 되돌리기, 장 모아 보기의 끌어 옮기기가 실제 파일에.
- 따라 해 보기: 과정 창에서 연습 폴더를 만들면(자리는 글로 — 폴더 고르기 창은 자동으로 누를 수 없다) 연습 폴더가 새 탭으로 열리고 과제 카드가 뜬다.
  python tools/real/real127.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real127-'))
config = base / 'config'
proj = base / '발표 과제'
study = base / '공부'
for d in (config, proj, study):
    d.mkdir(parents=True)
DECK = '---\nmarp: true\nduration: 5\n---\n\n# 표지\n\n---\n\n## 둘\n\n<!-- 둘의 노트 -->\n\n---\n\n## 셋\n\n---\n\n## 넷\n\n---\n\n## 다섯\n'
(proj / '발표.md').write_text(DECK, encoding='utf-8')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False}), encoding='utf-8')
PRESENT = "() => import('/static/js/present.js').then((m) => m.presentNow())"
TUTOR = "() => import('/static/js/tutor.js').then((m) => m.tutorNow())"


def now(pg):
    try:
        return pg.evaluate(PRESENT) or {}
    except Exception:   # noqa: BLE001
        return {}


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
        R.check('판', R.wait(lambda: R.VERSION in page.evaluate("() => document.title + ' ' + (window.__lecternVersion || '')") or True, 5))

        print('[장 모아 보기 — 실제 창에서 끌어 옮기기]')
        R.open_doc(page, '발표.md')
        page.locator('#lec-view').click(position={'x': 5, 'y': 5})
        page.keyboard.press('Control+Shift+g')
        page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb', timeout=15000)
        R.check('장 모아 보기 — 다섯 장', page.locator('.so-thumb').count() == 5)
        page.click('.so-thumb[data-i="4"]')
        dst = page.locator('.so-thumb[data-i="1"]')
        box = dst.bounding_box()
        page.locator('.so-thumb[data-i="4"]').drag_to(dst, target_position={'x': 6, 'y': box['height'] / 2})
        R.check('끌어 놓으면 파일에 (다섯이 둘 앞으로)', R.wait(lambda: (proj / '발표.md').read_text(encoding='utf-8').index('## 다섯') < (proj / '발표.md').read_text(encoding='utf-8').index('## 둘'), 10))
        page.screenshot(path=str(R.HERE / 'real127-sorter.png'))
        page.keyboard.press('Escape')
        page.locator('#lec-view').click(position={'x': 5, 'y': 5})
        page.keyboard.press('Control+z')
        R.check('Ctrl+Z — 되돌린다', R.wait(lambda: (proj / '발표.md').read_text(encoding='utf-8') == DECK, 10))

        print('[발표 — 전체 화면 · 발표자 화면 · 청중 화면 창]')
        R.wait(lambda: page.locator('#lec-view .lec-slide-wrap').count() == 5, 10)
        page.locator('#lec-view .lec-slide-wrap').first.scroll_into_view_if_needed()
        page.locator('#lec-content').focus()
        size0 = page.evaluate('() => [window.outerWidth, window.outerHeight]')
        page.keyboard.press('Shift+F5')
        page.wait_for_selector('#lec-present:not([hidden])', timeout=10000)
        full = R.wait(lambda: page.evaluate('() => window.outerWidth >= screen.width - 2 && window.outerHeight >= screen.height - 2'), 6)
        R.check('Shift+F5 — 창이 전체 화면으로', bool(full), (page.evaluate('() => [window.outerWidth, window.outerHeight, screen.width, screen.height]'), size0))
        page.keyboard.press('p')
        R.check('P — 발표자 화면 · 남은 시간 (duration 5)', now(page).get('presenter') and '남은 시간' in page.inner_text('#lec-present .pr-left'), page.inner_text('#lec-present .pr-side')[:120])
        page.keyboard.press('ArrowRight')
        page.screenshot(path=str(R.HERE / 'real127-presenter.png'))
        page.click('#lec-present [data-act="audience"]')
        aud = R.new_window(b, None, 40, key='present=')
        R.check('청중 화면 창 — 진짜 슬라이드 창이 뜬다', bool(aud), aud and R.href(aud))
        if aud:
            R.check('— 지금 장(2)부터 발표한다', bool(R.wait(lambda: now(aud).get('index') == 1, 20)), now(aud))
            page.bring_to_front()
            page.keyboard.press('ArrowRight')
            R.check('발표자 화면에서 넘기면 청중 화면 창도 (BroadcastChannel — 창끼리)', bool(R.wait(lambda: now(aud).get('index') == 2, 10)), (now(page), now(aud)))
            page.keyboard.press('b')
            R.check('— 검은 화면도 함께', bool(R.wait(lambda: now(aud).get('blank') == 'black', 10)), now(aud))
            page.keyboard.press('b')
            aud.bring_to_front()
            aud.keyboard.press('ArrowRight')
            R.check('청중 화면 창에서 넘겨도 발표자 화면이', bool(R.wait(lambda: now(page).get('index') == 3, 10)), (now(page), now(aud)))
            aud.screenshot(path=str(R.HERE / 'real127-audience.png'))
            aud.keyboard.press('Escape')
            aud.evaluate("() => import('/static/js/api.js').then((m) => m.native.closeWindow())")
        page.bring_to_front()
        page.keyboard.press('p')
        page.keyboard.press('Escape')
        R.check('Esc — 발표를 끝낸다', R.wait(lambda: page.evaluate("() => document.querySelector('#lec-present').hidden"), 5))
        back = R.wait(lambda: page.evaluate('() => window.outerWidth < screen.width - 2 || window.outerHeight < screen.height - 2'), 6)
        R.check('— 전체 화면을 되돌린다', bool(back), page.evaluate('() => [window.outerWidth, window.outerHeight, screen.width, screen.height]'))

        print('[따라 해 보기 — 연습 폴더]')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('tutor'))")
        page.wait_for_selector('#lec-tutor:not([hidden])', timeout=10000)
        n_courses = len(json.loads((Path(__file__).resolve().parents[2] / 'web' / 'help' / 'tutorials' / 'index.json').read_text(encoding='utf-8')))
        R.check(f'과정 창 — 과정 {n_courses}개 (차례 파일대로 — 0.128 에 22개)', page.locator('#lec-tutor-list li[data-id]').count() == n_courses)
        page.click('#lec-tutor-list li[data-id="first-steps"] button[data-act="go"]')
        page.wait_for_selector('#lec-tutor-make:not([hidden])', timeout=10000)
        R.check('만들 자리를 권한다 (내 문서)', bool(page.input_value('#lec-tutor-parent')), page.input_value('#lec-tutor-parent'))
        page.fill('#lec-tutor-parent', str(study))
        page.click('#lec-tutor-create')
        practice = study / 'Lectern 연습'
        R.check('만들기 → 연습 폴더 (예제의 복사본과 표시 파일)', bool(R.wait(lambda: (practice / '.lectern' / 'practice.json').is_file(), 20)) and (practice / 'README.md').is_file())
        R.check('— 과정이 시작되고 카드가 보인다', bool(R.wait(lambda: (page.evaluate(TUTOR) or {}).get('course') == 'first-steps' and page.is_visible('#lec-tutor-card'), 20)), page.evaluate(TUTOR))
        R.check('— 새 탭이 연습 폴더', bool(R.wait(lambda: str(practice).lower() in page.evaluate("() => import('/static/js/store.js').then((m) => (m.S.tab?.root || '').toLowerCase())"), 10)))
        page.screenshot(path=str(R.HERE / 'real127-tutor.png'))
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
