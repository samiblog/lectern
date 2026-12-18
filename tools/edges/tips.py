"""시작할 때 팁 (D245) — 켤 때마다 팁 하나, 다음 팁·설명서·따라 해 보기, 끄기와 다시 켜기, 명령 찾기, 영어 화면, 독립창·과제 카드와 함께."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-tips-'))
TIPS = json.loads((Path(__file__).resolve().parents[2] / 'web' / 'help' / 'tips.json').read_text(encoding='utf-8'))
NOW = "() => import('/static/js/tutor.js').then((m) => m.tutorNow())"


def cfg(config):
    return json.loads((config / 'config.json').read_text(encoding='utf-8'))


def card_text(page):
    return page.inner_text('#lec-tip') if page.is_visible('#lec-tip') else ''


def fresh(page, url):
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', timeout=20000)


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        proj = base / '내 일'
        proj.mkdir()
        (proj / '메모.md').write_text('# 메모\n\n내 프로젝트의 글.\n', encoding='utf-8')
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'language': 'ko', 'restore_last': False, 'startup_tips': True}), encoding='utf-8')
        server, url, port = serve(proj, config)
        try:
            ctx = b.new_context(viewport={'width': 1400, 'height': 900})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.on('dialog', lambda d: d.accept())
            fresh(page, url)

            print('[켜면 첫 팁]')
            expect(page, '켜고 조금 뒤 팁 카드', lambda: page.is_visible('#lec-tip'), ms=8000)
            text = card_text(page)
            check('— 첫 팁은 따라 해 보기', TIPS[0]['ko'][:12] in text and f'1/{len(TIPS)}' in text, text)
            check('— 설명서 · 따라 해 보기 · 다음 팁 단추', all(page.locator(f'#lec-tip button[data-act="{a}"]').count() == 1 for a in ('manual', 'course', 'next')))
            check('— 시작할 때 팁 보이기가 켜져 있다', page.is_checked('#lec-tip input[data-act="start"]'))
            check('— 카드가 초점을 가져가지 않는다 (키는 문서로)', page.evaluate("() => !document.querySelector('#lec-tip').contains(document.activeElement)"))
            box = page.locator('#lec-tip').bounding_box()
            panes = page.locator('#lec-panes').bounding_box()
            check('— 문서 칸 오른쪽 아래', box and panes and box['x'] + box['width'] <= panes['x'] + panes['width'] and box['y'] + box['height'] <= panes['y'] + panes['height'] + 1, (box, panes))
            page.screenshot(path=str(ROOT / 'ui-shots' / 'tip-card.png'))
            expect(page, '— 다음 차례를 설정에 적었다', lambda: cfg(config).get('tip_next') == 1, lambda: cfg(config))

            print('[다음 팁]')
            page.click('#lec-tip button[data-act="next"]')
            text = card_text(page)
            check('둘째 팁 (단축키가 kbd 로)', TIPS[1]['ko'][:10] in text and page.locator('#lec-tip kbd', has_text=TIPS[1]['keys']).count() == 1, text)
            expect(page, '— 다음 차례 2', lambda: cfg(config).get('tip_next') == 2)

            print('[다시 켜면 그다음 팁]')
            fresh(page, url)
            expect(page, '셋째 팁', lambda: TIPS[2]['ko'][:10] in card_text(page), lambda: card_text(page), ms=8000)

            print('[설명서에서 보기]')
            page.click('#lec-tip button[data-act="manual"]')
            expect(page, '사용설명서의 그 쪽 (단축키 10.1)', lambda: page.is_visible('#lec-help') and '단축키' in page.inner_text('#lec-help h1'), lambda: page.inner_text('#lec-help h1') if page.is_visible('#lec-help') else '-')
            page.keyboard.press('F1')
            until(page, lambda: not page.is_visible('#lec-help'))

            print('[Esc 로 닫기]')
            page.locator('#lec-tip button[data-act="next"]').focus()
            page.keyboard.press('Escape')
            check('카드 안에서 Esc 면 닫힌다', not page.is_visible('#lec-tip'))

            print('[명령 찾기의 팁 보기]')
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+Shift+p')
            page.wait_for_selector('#lec-palette:not([hidden])')
            page.keyboard.type('팁 보기')
            page.wait_for_timeout(300)
            page.keyboard.press('Enter')
            expect(page, '팁 카드가 다시 — 다음 차례의 팁', lambda: TIPS[3]['ko'][:10] in card_text(page), lambda: card_text(page))

            print('[따라 해 보기 단추]')
            while page.locator('#lec-tip button[data-act="course"]').count() == 0:
                page.click('#lec-tip button[data-act="next"]')
            page.click('#lec-tip button[data-act="course"]')
            expect(page, '팁이 닫히고 그 과정의 시작 — 연습 폴더가 없으니 만들 자리를 묻는다',
                   lambda: not page.is_visible('#lec-tip') and page.is_visible('#lec-tutor-make'), lambda: (card_text(page), page.is_visible('#lec-tutor')))
            page.keyboard.press('Escape')
            until(page, lambda: not page.is_visible('#lec-tutor'))

            print('[시작할 때 보이지 않게]')
            page.evaluate("() => import('/static/js/tips.js').then((m) => m.showTip(0))")
            page.uncheck('#lec-tip input[data-act="start"]')
            expect(page, '설정에 꺼짐 · 다시 켜는 곳을 알린다', lambda: cfg(config).get('startup_tips') is False and '설정 › 일반' in page.inner_text('#lec-toast'), lambda: (cfg(config), page.inner_text('#lec-toast')))
            check('— 지금 카드는 그대로 (닫는 것은 사람이)', page.is_visible('#lec-tip'))
            fresh(page, url)
            page.wait_for_timeout(3500)
            check('다시 켜도 팁이 없다', not page.is_visible('#lec-tip'))

            print('[설정 › 일반에서 다시 켜기]')
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+,')
            page.wait_for_selector('#lec-settings:not([hidden])')
            box = page.locator('#lec-settings input[data-key="startup_tips"]')
            check('설정 창의 칸이 꺼진 상태', box.count() == 1 and not box.is_checked())
            box.check()
            expect(page, '— 켜면 설정에', lambda: cfg(config).get('startup_tips') is True)
            page.keyboard.press('Escape')
            fresh(page, url)
            expect(page, '다시 켜면 팁', lambda: page.is_visible('#lec-tip'), ms=8000)

            print('[과제 카드가 떠 있으면 팁은 없다]')
            page.click('#lec-tip button[data-act="close"]')
            check('× 로 닫힌다', not page.is_visible('#lec-tip'))
            page.evaluate("() => { const c = document.querySelector('#lec-tutor-card'); c.hidden = false; c.textContent = '과제'; }")
            page.evaluate("() => import('/static/js/tips.js').then((m) => m.startupTip())")
            page.wait_for_timeout(600)
            check('시작할 때의 팁은 과제 카드가 있으면 쉰다', not page.is_visible('#lec-tip'))
            page.evaluate("() => { document.querySelector('#lec-tutor-card').hidden = true; }")

            print('[차례가 팁 수를 넘으면 처음부터]')
            page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ tip_next: 999 }))")
            page.evaluate("() => import('/static/js/tips.js').then((m) => m.startupTip())")
            expect(page, '— 나머지로 맞춘다', lambda: f'{999 % len(TIPS) + 1}/{len(TIPS)}' in card_text(page), lambda: card_text(page))

            print('[독립창에는 팁이 없다]')
            solo = ctx.new_page()
            solo.on('pageerror', lambda e: errors.append('solo: ' + str(e)[:300]))
            tab_id = page.evaluate("() => import('/static/js/store.js').then((m) => m.S.tab.id)")
            solo.goto(f'{url}?solo={tab_id}&w=0123456789abcdef&type=doc&path=%EB%A9%94%EB%AA%A8.md&top=0')
            solo.wait_for_timeout(4000)
            check('독립창은 팁 카드를 띄우지 않는다', not solo.is_visible('#lec-tip'))
            solo.close()
        finally:
            if errors:
                print('화면 오류:', errors[:5])
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base)

        print('[영어 화면]')
        base2 = Path(tempfile.mkdtemp(prefix='lec-tips-en-'))
        proj = base2 / 'work'
        proj.mkdir()
        (proj / 'notes.md').write_text('# Notes\n\nText.\n', encoding='utf-8')
        config = base2 / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'language': 'en', 'restore_last': False, 'startup_tips': True, 'tip_next': 4}), encoding='utf-8')
        server, url, port = serve(proj, config)
        try:
            page = b.new_page(viewport={'width': 1400, 'height': 900})
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            fresh(page, url)
            expect(page, '영어 팁 — 설정의 차례(5번째)부터', lambda: TIPS[4]['en'][:20] in card_text(page) and 'Next tip' in card_text(page) and 'Show a tip at startup' in card_text(page), lambda: card_text(page), ms=8000)
            page.click('#lec-tip button[data-act="manual"]')
            en_index = json.loads((Path(__file__).resolve().parents[2] / 'web' / 'help' / 'manual' / 'index.en.json').read_text(encoding='utf-8'))['docs']
            want = next(d['title'] for d in en_index if d['file'].startswith(TIPS[4]['manual'] + '-'))
            expect(page, f'— 영어 설명서의 그 쪽 ({want})', lambda: page.is_visible('#lec-help') and page.inner_text('#lec-help h1').strip() == want, lambda: page.inner_text('#lec-help h1') if page.is_visible('#lec-help') else '-')
        finally:
            check('화면 오류 없음 (영어)', not errors, errors[:3])
            stop(server, base2)
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
