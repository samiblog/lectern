"""0.142.0 사람 시나리오 — 마감 주, 문서가 70개 넘는 프로젝트에서 이번 주에 볼 것만 별표로 두고 일하는 연구원의 하루 (별표 D260).

1. 아침. 문서가 많아 검색으로 찾은 보고서에 별표, 문서 목록의 '조사' 폴더와 자료의 csv 에도. 다섯을 잇달아 빨리 달아도 빠지지 않는다.
2. '별표' 를 펼쳐 두고 일한다 — 보고서를 열어 고쳐 저장해도 별표와 자리는 그대로. 시간순이면 방금 고친 것이 위로. '제목' 으로 보면 제목으로.
3. 별표 줄에서 Shift+→ — 터미널에 그 위치만 간다 (Enter 는 누르지 않는다).
4. Claude 가 stars.md 를 읽고 (별표한 문서만) 요약을 쓰고, 그 요약에 별표를 더해 둔다 — 창으로 돌아오면 묶음에 있다. 그사이 내가 단 것도 남는다.
5. 보고서의 이름을 바꾼다 — 문서 탭도 별표도 새 이름. 새 창에서 열기.
6. 동료가 탐색기에서 '조사' 폴더 이름을 바꿨다 — 흐린 줄로 남고, 새 폴더에 달고 옛 것은 뗀다.
7. 별표한 문서를 Lectern 에서 지운다 — 흐린 줄로 남아 뗄 수 있다.
8. 꼬인 때 — stars.md 가 읽기 전용이면 왜 안 됐는지 말하고 별은 달리지 않는다. 글이 깨진 stars.md 여도 목록은 뜬다.
9. Lectern 을 껐다 켠다 — 별표와 펼친 묶음이 그대로.
10. 영어 화면.
11. 저녁, 노트북에서 원격으로 — 같은 별표가 보이고 달고 뗄 수 있다."""
import json
import os
import re
import stat
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import TERM_TEXT, access_jwt, check, expect, fails, menu_items, menu_click, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen142b-'))
proj = base / '원자재 연구'
config = base / 'config'
config.mkdir()


def put(rel, text):
    p = proj / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode('utf-8'))


for i in range(1, 61):
    put(f'지난 자료/{2020 + i % 6}/메모-{i:02}.md', f'# 지난 메모 {i}\n\n글 {i}.\n')
put('보고서/3분기-전망-초안.md', '# 3분기 원자재 전망\n\n구리 수요가 늘었다.\n\n둘째 문단.\n')
put('보고서/회의-정리.md', '# 회의 정리\n\n정한 것.\n')
put('조사/구리.md', '# 구리 시장\n\n공급이 모자란다.\n')
put('조사/철강.md', '# 철강 수요\n\n중국 수요.\n')
put('자료/가격.csv', '월,가격\n1,10\n2,12\n')
put('CLAUDE.md', '# 지침\n')
STARS = proj / '.lectern' / 'stars.md'
old = time.time() - 86400 * 3
for f in proj.rglob('*.*'):
    os.utime(f, (old, old))
(config / 'config.json').write_text(json.dumps({'ai_tool': 'claude'}), encoding='utf-8')

ROWS = "() => [...document.querySelectorAll('#lec-star-list .row')].map((r) => r.dataset.path + (r.classList.contains('gone') ? ' (없음)' : ''))"
LABELS = "() => [...document.querySelectorAll('#lec-star-list .row .label')].map((r) => r.textContent)"
COUNT = "() => document.querySelector('#lec-stars-count').textContent"
OPEN = "() => [...document.querySelectorAll('#lec-files > .side-sec.grow')].map((s) => s.id.slice(4)).join()"


def stars():
    for _ in range(40):
        try:
            return re.findall(r'\(<([^>]+)>\)', STARS.read_text(encoding='utf-8')) if STARS.exists() else []
        except OSError:
            time.sleep(0.05)
    return []


def star(page, sel, label='별표 달기'):
    page.locator(sel).first.click(button='right')
    page.wait_for_selector('#lec-menu:not([hidden])')
    menu_click(page, label)


extra = []
servers = []
server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1366, 'height': 820})
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('dialog', lambda d: d.accept())
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', timeout=20000)
        toast = lambda: page.text_content('#lec-toast') or ''

        print('[1. 아침 — 이번 주에 볼 것에 별표]')
        page.click('button[data-tab="search"]')
        page.fill('#lec-search-input', '전망')
        page.wait_for_selector('#lec-search-results .sr-name', timeout=10000)
        star(page, '#lec-search-results .sr-name[data-file="보고서/3분기-전망-초안.md"]')
        page.click('button[data-tab="files"]')
        star(page, '#lec-tree .row[data-dir="조사"]')
        page.click('#lec-others-head')
        page.wait_for_selector('#lec-others-list .row')
        page.locator('#lec-others-list .row[data-path="자료"] [data-toggle]').click()
        star(page, '#lec-others-list .row[data-path="자료/가격.csv"]')
        expect(page, '검색·문서·자료에서 단 셋이 모인다', lambda: page.evaluate(COUNT) == '3', lambda: page.evaluate(COUNT))
        fast = [f'지난 자료/2021/메모-{i:02}.md' for i in (1, 7, 13, 19, 25)]
        page.evaluate("(list) => import('/static/js/stars.js').then((m) => list.forEach((x) => m.setStars([x], true)))", fast)
        expect(page, '잇달아 빨리 달아도 빠지지 않는다', lambda: len(stars()) == 8 and page.evaluate(COUNT) == '8', stars)
        page.evaluate("(list) => import('/static/js/stars.js').then((m) => m.setStars(list, false))", fast)
        expect(page, '한꺼번에 떼기', lambda: stars() == ['보고서/3분기-전망-초안.md', '조사/', '자료/가격.csv'], stars)

        print('[2. 별표를 펼쳐 두고 일한다]')
        page.click('#lec-stars-head')
        page.locator('#lec-star-list .row[data-path="보고서/3분기-전망-초안.md"]').click()
        page.wait_for_selector('.lec-pane:not([hidden]) .md-body h1', timeout=10000)
        page.locator('#lec-view p', has_text='구리 수요').click(button='right')
        menu_click(page, '여기서 편집')
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=6000)
        page.keyboard.press('End')
        page.keyboard.type(' 가격도 올랐다.')
        page.keyboard.press('Enter')
        report_file = proj / '보고서/3분기-전망-초안.md'
        expect(page, '한 줄 편집으로 저장한다', lambda: '가격도 올랐다' in report_file.read_text(encoding='utf-8'))
        check('별표도 펼친 묶음도 그대로', page.evaluate(OPEN) == 'stars' and page.evaluate(COUNT) == '3', page.evaluate(OPEN))
        check('이름순 — 폴더 먼저', page.evaluate(ROWS) == ['조사', '보고서/3분기-전망-초안.md', '자료/가격.csv'], page.evaluate(ROWS))
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ side_sort: 'time' })).then(() => import('/static/js/store.js')).then((m) => m.emit('side-sort'))")
        put('자료/가격.csv', '월,가격\n1,10\n2,12\n3,15\n')
        expect(page, '시간순이면 방금 바뀐 것이 위로', lambda: page.evaluate(ROWS) == ['조사', '자료/가격.csv', '보고서/3분기-전망-초안.md'], lambda: page.evaluate(ROWS), ms=9000)
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ side_sort: 'name' })).then(() => import('/static/js/store.js')).then((m) => m.emit('side-sort'))")
        page.click('#lec-btn-titles')
        flipped = page.evaluate(LABELS)
        page.click('#lec-btn-titles')
        both = [flipped, page.evaluate(LABELS)]
        check("'제목' 을 누르면 제목으로, 다시 누르면 파일 이름으로", any('3분기 원자재 전망' in x for x in both) and any('3분기-전망-초안.md' in x for x in both), both)

        print('[3. 별표 줄에서 터미널로]')
        page.keyboard.press('Control+`')
        page.wait_for_selector('.xterm', timeout=15000)
        expect(page, '터미널이 뜬다', lambda: 'PS ' in page.evaluate(TERM_TEXT, 0) or '>' in page.evaluate(TERM_TEXT, 0), ms=20000)
        page.locator('#lec-star-list .row[data-path="자료/가격.csv"]').click()
        page.locator('#lec-star-list .row[data-path="자료/가격.csv"]').focus()
        page.keyboard.press('Shift+ArrowRight')
        expect(page, '위치만 간다', lambda: '@자료/가격.csv' in page.evaluate(TERM_TEXT, 0).replace(' ', ''), lambda: page.evaluate(TERM_TEXT, 0)[-300:], ms=10000)
        page.keyboard.press('Escape')

        print('[4. Claude 가 별표한 것을 읽고 요약에 별표를 더한다]')
        listed = stars()   # Claude 가 읽는 것
        check('stars.md 만 보고 읽을 것을 안다', all((proj / x).exists() for x in listed) and listed[1].endswith('/'), listed)
        text = STARS.read_text(encoding='utf-8')
        put('보고서/이번-주-요약.md', '# 이번 주 요약\n\n구리와 철강.\n')
        star_cmd = "() => import('/static/js/stars.js').then((m) => m.setStars(['CLAUDE.md'], true))"
        page.evaluate(star_cmd)   # 그사이 사람이 하나 더
        until(page, lambda: 'CLAUDE.md' in stars())
        now = STARS.read_text(encoding='utf-8')
        STARS.write_text(now.rstrip('\n') + '\n- [보고서/이번-주-요약.md](보고서/이번-주-요약.md)\n', encoding='utf-8', newline='\n')
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        expect(page, 'Claude 가 더한 것과 내가 단 것이 모두', lambda: {'보고서/이번-주-요약.md', 'CLAUDE.md'} <= set(page.evaluate(ROWS)), lambda: page.evaluate(ROWS), ms=9000)
        check('머리말은 그대로', now.split('\n- ')[0] == text.split('\n- ')[0])

        print('[5. 이름 바꾸기 · 새 창]')
        page.locator('#lec-star-list .row[data-path="보고서/3분기-전망-초안.md"]').click(button='right')
        menu_click(page, '이름 바꾸기')
        page.fill('#lec-rename-input', '3분기-전망.md')
        page.keyboard.press('Enter')
        expect(page, '별표가 새 이름으로', lambda: '보고서/3분기-전망.md' in page.evaluate(ROWS) and '보고서/3분기-전망.md' in stars() and '보고서/3분기-전망-초안.md' not in stars(), stars)
        expect(page, '열어 둔 문서 탭도 새 이름', lambda: page.locator('.doc-tab', has_text='3분기-전망').count() >= 1)
        page.wait_for_timeout(700)
        check('흐린 줄이 끼지 않는다', not any('(없음)' in x for x in page.evaluate(ROWS)), page.evaluate(ROWS))
        with ctx.expect_page(timeout=10000) as win:
            page.locator('#lec-star-list .row[data-path="보고서/3분기-전망.md"]').click(button='right')
            menu_click(page, '새 창에서 열기')
        win.value.wait_for_selector('.md-body h1', timeout=15000)
        check('새 창에 그 문서', '3분기 원자재 전망' in (win.value.text_content('.md-body h1') or ''))
        win.value.close()

        print('[6. 동료가 폴더 이름을 바꿨다]')
        for _ in range(40):
            try:
                (proj / '조사').rename(proj / '조사-1차')
                break
            except OSError:   # 읽는 중이면 잠깐 뒤
                time.sleep(0.1)
        expect(page, '옛 폴더는 흐린 줄로', lambda: '조사 (없음)' in page.evaluate(ROWS), lambda: page.evaluate(ROWS), ms=12000)
        page.click('#lec-docs-head')
        page.wait_for_selector('#lec-tree .row[data-dir="조사-1차"]', timeout=9000)
        star(page, '#lec-tree .row[data-dir="조사-1차"]')
        page.click('#lec-stars-head')
        star(page, '#lec-star-list .row[data-path="조사"]', '별표 떼기')
        expect(page, '새 폴더로 바꿔 달았다', lambda: '조사-1차' in page.evaluate(ROWS) and not any(x.startswith('조사 ') or x == '조사' for x in page.evaluate(ROWS)), lambda: page.evaluate(ROWS))
        page.locator('#lec-star-list .row[data-path="조사-1차"]').click()
        expect(page, '폴더를 누르면 그 개요', lambda: page.evaluate("() => (document.querySelector('.lec-pane:not([hidden]) .overview, .lec-pane:not([hidden]) .ov')?.textContent ?? document.querySelector('#lec-view').textContent).includes('철강')"), ms=8000)

        print('[7. 별표한 문서를 지운다]')
        page.click('#lec-docs-head')
        page.locator('#lec-tree .row[data-doc="CLAUDE.md"]').click(button='right')
        menu_click(page, '문서 삭제')
        page.wait_for_selector('#lec-delete:not([hidden])')
        page.click('#lec-delete-yes')
        page.click('#lec-stars-head')
        expect(page, '흐린 줄로 남는다', lambda: 'CLAUDE.md (없음)' in page.evaluate(ROWS), lambda: page.evaluate(ROWS), ms=9000)
        star(page, '#lec-star-list .row.gone', '별표 떼기')
        expect(page, '떼면 끝', lambda: 'CLAUDE.md' not in stars() and not any('(없음)' in x for x in page.evaluate(ROWS)), stars)

        print('[8. 꼬인 때]')
        before = page.evaluate(ROWS)
        os.chmod(STARS, stat.S_IREAD)
        page.click('#lec-docs-head')
        page.locator('#lec-tree .row[data-dir="보고서"] [data-toggle]').click()
        if not page.locator('#lec-tree .row[data-doc="보고서/회의-정리.md"]').count():
            page.locator('#lec-tree .row[data-dir="보고서"] [data-toggle]').click()
        star(page, '#lec-tree .row[data-doc="보고서/회의-정리.md"]')
        expect(page, '읽기 전용이면 까닭을 말한다', lambda: '읽기 전용' in toast(), toast)
        check('별은 달리지 않는다', page.locator('#lec-tree .row[data-doc="보고서/회의-정리.md"] .star-mark').count() == 0)
        os.chmod(STARS, stat.S_IREAD | stat.S_IWRITE)
        keep = STARS.read_bytes()
        STARS.write_bytes(b'\xff\xfe\x00\x01 broken \x80\x81\n' * 5)
        page.keyboard.press('F5')
        expect(page, '깨진 stars.md 면 별표 없이 뜬다', lambda: page.evaluate(OPEN) == 'docs' and page.locator('#lec-stars').is_hidden() and page.locator('#lec-tree .row').count() > 0, lambda: page.evaluate(OPEN), ms=12000)
        STARS.write_bytes(keep)
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        expect(page, '되돌리면 다시 보인다', lambda: page.evaluate(COUNT) == str(len(before)), lambda: page.evaluate(COUNT))

        print('[9. 껐다 켠다]')
        page.click('#lec-stars-head')
        page.wait_for_timeout(500)
        page.close()
        server.terminate()
        server.wait(15)
        server, url, port = serve(proj, config)
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        expect(page, '별표도 펼친 묶음도 그대로', lambda: page.evaluate(OPEN) == 'stars' and sorted(page.evaluate(ROWS)) == sorted(before), lambda: (page.evaluate(OPEN), page.evaluate(ROWS)), ms=15000)
        check('화면 오류가 없다', not errors, errors)
        page.close()

        print('[10. 영어 화면]')
        cfg_en = base / 'config-en'
        cfg_en.mkdir()
        (cfg_en / 'config.json').write_text(json.dumps({'language': 'en', 'files_open': 'star'}), encoding='utf-8')
        s_en, url_en, _ = serve(proj, cfg_en)
        servers.append(s_en)
        pe = ctx.new_page()
        pe.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pe.goto(url_en)
        pe.wait_for_selector('#lec-star-list .row', timeout=15000)
        check("영어 — 'Starred'", 'Starred' in pe.text_content('#lec-stars-head'))
        pe.locator('#lec-star-list .row').first.click(button='right')
        check("영어 — 'Remove star'", 'Remove star' in menu_items(pe)[0], menu_items(pe)[:2])
        pe.keyboard.press('Escape')
        korean = pe.evaluate("() => [...document.querySelectorAll('#lec-stars [title], #lec-stars [aria-label]')].map((x) => (x.title + ' ' + (x.ariaLabel ?? ''))).filter((x) => /별표|묶음|우클릭/.test(x))")
        check('한국어 도움말이 남지 않는다', not korean, korean)
        pe.close()

        print('[11. 저녁 — 노트북에서 원격으로]')
        user = 'me@example.com'
        s_re, url_re, _ = serve_remote(proj, base / 'config-remote', {'remote_users': [user], 'remote_roots': [str(proj)], 'remote_host': '', 'remote_terminal': False})
        servers.append(s_re)
        rc = b.new_context(viewport={'width': 1200, 'height': 780}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(user)})
        pr = rc.new_page()
        pr.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pr.goto(url_re)
        expect(pr, '집에서 단 별표가 보인다', lambda: pr.evaluate(COUNT) == str(len(before)), lambda: pr.evaluate(COUNT), ms=15000)
        star(pr, '#lec-tree .row[data-dir="보고서"]')
        expect(pr, '원격에서도 단다', lambda: '보고서/' in stars(), stars)
        pr.click('#lec-stars-head')
        star(pr, '#lec-star-list .row[data-path="보고서"]', '별표 떼기')
        expect(pr, '원격에서도 뗀다', lambda: '보고서/' not in stars(), stars)
        check('영어·원격의 화면 오류가 없다', not extra, extra)
        rc.close()
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    for s in servers:
        s.terminate()
    stop(server, base)
report()
