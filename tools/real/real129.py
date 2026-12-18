"""0.129 — 빌드본·설치본에서 템플릿 분류·앞에 새 장·장 모양 (D247).

실제 창(WebView2)에서만 보이는 것:
- Ctrl+Shift+M 이 WebView2 의 브라우저 키(프로필 메뉴 등)에 먹히지 않고 '앞에 새 장' 이 된다.
- 갤러리의 분류 목록과 수, 묶음 전체에서 보이는 칸만 그리기(IntersectionObserver)가 창에서도 된다.
- 우클릭 '장 모양…' 의 둘째 메뉴가 창 안에 뜨고, 고르면 원문의 class 줄 하나만 바뀐다.
- '이 장을 템플릿으로 저장…' 의 분류 칸(datalist)에 있는 분류가 나온다.
  python tools/real/real129.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real129-'))
config = base / 'config'
proj = base / '발표 준비'
for d in (config, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False}), encoding='utf-8')
R.mark_seen(config)
DECK = proj / '사업계획.md'
DECK.write_text('---\nmarp: true\n---\n\n# 사업 계획\n\n---\n\n## 매출은 늘었다\n\n- 수출이 늘었다\n- 국내는 그대로다\n', encoding='utf-8', newline='\n')
src = lambda: DECK.read_text(encoding='utf-8')  # noqa: E731
CATS = ['표지·구분', '요약·메시지', '글', '비교·판단', '숫자·지표', '차트', '표', '흐름·과정', '일정·계획', '구조·분석 틀', '그림·사진', '마무리·부록']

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
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        R.check('슬라이드가 열린다', R.open_doc(page, '사업계획.md'))
        rows = lambda: [x.strip() for x in page.locator('#lec-gallery-groups li').all_inner_texts()]  # noqa: E731
        sel_row = lambda: page.locator('#lec-gallery-groups li.sel').inner_text().strip() if page.locator('#lec-gallery-groups li.sel').count() else ''  # noqa: E731
        slide = lambda n: page.locator('#lec-view .lec-slide-wrap').nth(n - 1)  # noqa: E731

        print('[Ctrl+Shift+M — 첫 장 앞에]')
        slide(1).locator('h1').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+Shift+M')
        ok = R.wait(lambda: page.is_visible('#lec-gallery') and '앞에 새 장' in page.inner_text('#lec-gallery-title'), 10)
        R.check('Ctrl+Shift+M 이 앞에 새 장의 갤러리를 연다 (브라우저 키에 먹히지 않는다)', bool(ok), page.inner_text('#lec-gallery-title') if page.is_visible('#lec-gallery-title') else '-')
        if ok:
            r = rows()
            R.check('왼쪽에 분류 12가지와 수', [x.rstrip('0123456789').strip() for x in r[1:13]] == CATS, r[:14])
            R.check('— 둘째 분류에서 열린다', sel_row().startswith('요약·메시지'), sel_row())
            R.check('— 분류의 미리보기가 그려진다', R.wait(lambda: page.locator('.lec-tpl-view .lec-slide').count() == page.locator('#lec-gallery-list .lec-tpl').count() > 0, 15))
            page.locator('#lec-gallery-groups li', has_text='기본').first.click()
            R.check('묶음 전체 — 60개와 분류 제목', R.wait(lambda: page.locator('#lec-gallery-list .lec-tpl').count() == 60 and page.locator('#lec-gallery-list .lec-tpl-cat').count() == 12, 10))
            time.sleep(1.5)
            drawn = page.locator('.lec-tpl-view .lec-slide').count()
            R.check('— 보이는 칸만 그린다', 0 < drawn < 60, drawn)
            page.evaluate("document.querySelector('#lec-gallery-list').scrollTop = 1e6")
            R.check('— 끝까지 내리면 끝 장도', R.wait(lambda: page.locator('#lec-gallery-list .lec-tpl').last.locator('.lec-tpl-view .lec-slide').count() == 1, 15))
            page.screenshot(path=str(R.HERE / 'real129-gallery.png'))
            page.locator('#lec-gallery-groups li', has_text='요약·메시지').first.click()
            page.wait_for_timeout(400)
            page.keyboard.press('2')
            page.keyboard.press('Enter')
            R.check('맨 앞 설정 바로 뒤에 새 장', R.wait(lambda: src().count('\n---\n') == 3 and src().split('\n---\n')[1].strip() and '# 사업 계획' in src().split('\n---\n')[2], 10), src()[:260])
            page.keyboard.press('Escape')
            page.keyboard.press('Escape')
            R.check('— 화면에도 장이 셋, 표지는 둘째', R.wait(lambda: page.evaluate("() => { const s = document.querySelectorAll('#lec-view .lec-slide'); return s.length === 3 && !!s[1].querySelector('h1'); }"), 10))

        print('[장 모양 — 장 구분]')
        slide(3).click(button='right', position={'x': 60, 'y': 60})
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        page.locator('#lec-menu button', has_text='장 모양').first.click()
        ok = R.wait(lambda: page.is_visible('#lec-menu .menu-head') and '이 장의 모양' in page.inner_text('#lec-menu'), 5)
        R.check('둘째 메뉴가 창 안에 뜬다', bool(ok), page.inner_text('#lec-menu') if page.is_visible('#lec-menu') else '-')
        if ok:
            box = page.locator('#lec-menu').bounding_box()
            size = page.viewport_size or page.evaluate('() => ({ width: innerWidth, height: innerHeight })')
            R.check('— 화면 밖으로 나가지 않는다', box and box['x'] >= 0 and box['y'] >= 0 and box['x'] + box['width'] <= size['width'] + 1 and box['y'] + box['height'] <= size['height'] + 1, (box, size))
            page.locator('#lec-menu button', has_text='장 구분').click()
            R.check('그 장에 class 줄 하나', R.wait(lambda: src().split('\n---\n')[3].lstrip().startswith('<!-- _class: lead -->'), 10), src()[-200:])
            R.check('— 화면의 장이 가운데로', R.wait(lambda: page.evaluate("() => document.querySelectorAll('#lec-view .lec-slide')[2].classList.contains('lead')"), 10))

        print('[이 장을 템플릿으로 저장 — 분류 칸]')
        slide(3).click(button='right', position={'x': 60, 'y': 60})
        page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
        page.locator('#lec-menu button', has_text='이 장을 템플릿으로 저장').first.click()
        ok = R.wait(lambda: page.is_visible('#lec-tplname-category'), 5)
        R.check('분류 칸이 보인다', bool(ok))
        if ok:
            R.check('— 있는 분류가 목록에', R.wait(lambda: page.locator('#lec-tplname-cats option').count() >= 12, 5), page.locator('#lec-tplname-cats option').count())
            page.keyboard.type('매출 요약')
            page.locator('#lec-tplname-category').fill('우리 회사')
            page.locator('#lec-tplname-category').press('Enter')
            saved = config / 'templates' / '내 템플릿.md'
            R.check('— 이름과 분류 줄로 저장', R.wait(lambda: saved.exists() and '<!-- category: 우리 회사 -->' in saved.read_text(encoding='utf-8'), 10))
        R.check('스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.fails.append('예외')
finally:
    if win:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(win.pid)], capture_output=True)
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개 {R.fails}')
sys.exit(1 if R.fails else 0)
