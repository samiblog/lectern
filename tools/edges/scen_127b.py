"""0.127.0 사람 시나리오 — 경영 회의 발표를 고치고 리허설하는 하루 (D243). AI 도구는 흉내(mini_ai), AI 가 고치는 파일은 시험이 쓴다.

기획팀 담당자가 40장 남짓한 분기 보고 발표(차트 · 도해 · 표 · 간지 셋)를 다듬는다.
1. 장 모아 보기로 연다 — 간지(1부 · 2부 · 부록)마다 묶음을 접어 구조를 본다. 부록 묶음은 접힌 채로 둔다.
2. 2부의 '경쟁사 동향' 두 장을 Ctrl+누르기로 골라 1부 끝(2부 간지 앞)으로 끈다 — 한 번에 저장, 파일의 차례가 바뀐다.
3. 겹치는 장 둘을 골라 지운다 (묻는다) — 다시 생각하니 필요하다. 장 모아 보기를 닫고 Ctrl+Z 한 번에 둘 다 돌아온다.
4. 리허설에서 뺄 장 하나를 숨긴다 (H).
5. 한 장을 우클릭 — '제목을 결론으로'. 요청 글이 터미널에 들어가고 사람이 Enter. AI 가 그 장의 제목만 고친다 —
   화면이 다시 그려지고 바뀌지 않은 차트 · 도해는 다시 그리지 않고 쓴다.
6. 리허설 — Shift+F5, P 발표자 화면 (남은 시간 — duration 10분), 숫자로 그 장, 숨긴 장은 넘길 때 건너뛴다, B 검은 화면, 펜으로 긋고 E.
7. 회의실 — '청중 화면 창 열기'. 발표자 화면에서 넘기면 청중 화면도. 그 사이 AI 가 다른 장의 오타를 고쳐 파일이 바뀌어도 두 창은 같은 장에 머문다.
8. 발표를 끝내면 칸이 마지막으로 본 장에. 파일에는 펜 · 빈 화면 흔적이 없다.
9. 예제(프로그램 폴더 — 보기만)의 슬라이드를 장 모아 보기로 보다가 지우기를 누르면 보기만이라고 알리고 파일은 그대로.
10. 영어 화면의 동료 — 장 모아 보기 · 우클릭 AI 요청이 영어로 (줄 자리는 'lines a-b')."""
import json
import re
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, ai_events, check, expect, fails, mini_ai, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen127b-'))
SORTER = "() => import('/static/js/sorter.js').then((m) => m.sorterNow())"
PRESENT = "() => import('/static/js/present.js').then((m) => m.presentNow())"
CAPTURE = "() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })"
LAST = "() => (window.__pasted || []).slice(-1)[0] || ''"
MARK = "() => { for (const el of document.querySelectorAll('#lec-view pre.mermaid > svg, #lec-view pre.lec-chart > svg')) el.dataset.old = '1'; }"
FIGS = "() => { const all = [...document.querySelectorAll('#lec-view pre.mermaid > svg, #lec-view pre.lec-chart > svg')]; return [all.length, all.filter((el) => el.dataset.old).length]; }"
CHART = {"$schema": "https://vega.github.io/schema/vega-lite/v5.json",
         "data": {"values": [{"분기": q, "매출": v} for q, v in zip(['1Q', '2Q', '3Q', '4Q'], [120, 135, 128, 150])]},
         "mark": "bar", "encoding": {"x": {"field": "분기", "type": "ordinal"}, "y": {"field": "매출", "type": "quantitative"}}}


def deck():
    out = ['---', 'marp: true', 'title: 분기 보고', 'duration: 10', '---', '', '<!-- _class: lead -->', '', '# 분기 보고', '', '기획팀']
    parts = [('1부 실적', [f'실적 {i}' for i in range(1, 11)]), ('2부 시장', ['시장 개요', '경쟁사 동향 가', '경쟁사 동향 나'] + [f'시장 {i}' for i in range(1, 10)]),
             ('부록', [f'부록 {i}' for i in range(1, 13)])]
    n = 1
    for part, titles in parts:
        out += ['', '---', '', '<!-- _class: lead -->', '', f'# {part}']
        for title in titles:
            n += 1
            out += ['', '---', '', f'## {title}', '']
            if n % 5 == 0:
                out += ['```vega-lite', json.dumps(CHART, ensure_ascii=False), '```']
            elif n % 7 == 0:
                out += ['```mermaid', 'flowchart LR', f'  A["검토 {n}"] --> B["결정"]', '```']
            else:
                out += [f'- {title} 요점 하나', '- 요점 둘']
            out += ['', f'<!-- {title} 노트 -->']
    return '\n'.join(out) + '\n'


def titles(path):
    return re.findall(r'^#{1,2} (.+)$', path.read_text(encoding='utf-8'), re.M)


def sorter(page):
    return page.evaluate(SORTER) or {}


def pres(page):
    return page.evaluate(PRESENT) or {}


def thumb(page, title):
    return page.locator('.so-thumb', has=page.locator('.so-name', has_text=re.compile(f'^{re.escape(title)}$')))


def index_of(page, title):
    return int(thumb(page, title).get_attribute('data-i'))


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        errors = []
        proj = base / '경영 회의'
        proj.mkdir()
        doc = proj / '분기-보고.md'
        doc.write_text(deck(), encoding='utf-8')
        config = base / 'config'
        config.mkdir()
        (config / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'ko'}), encoding='utf-8')
        fake = mini_ai(base)
        server, url, port = serve(proj, config)
        try:
            ctx = b.new_context(viewport={'width': 1500, 'height': 950})
            page = ctx.new_page()
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            asked = []
            page.on('dialog', lambda d: (asked.append(d.message), d.accept()))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            page.evaluate(CAPTURE)
            page.locator('#lec-tree .row.file', has_text='분기').first.click()
            page.wait_for_selector('#lec-view.lec-deck .lec-slide-wrap')
            n = page.locator('#lec-view > .lec-slide-wrap').count()

            print(f'[1. 장 모아 보기 — {n}장, 간지로 접기]')
            page.click('#lec-st-sorter')
            page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb')
            check(f'{n}장의 작은 그림', sorter(page).get('count') == n and page.locator('.so-thumb').count() == n)
            folds = page.locator('.so-fold')
            check('간지 셋에 접기 단추 (표지 간지는 뒤따르는 장이 없어 없다)', folds.count() == 3, folds.all_inner_texts())
            thumb(page, '부록').locator('.so-fold').click()
            check('부록 묶음을 접었다 — 12장이 화면에서 빠진다', sorter(page).get('shown') == n - 12, sorter(page))

            print('[2. 경쟁사 동향 두 장을 1부 끝으로]')
            thumb(page, '경쟁사 동향 가').click()
            thumb(page, '경쟁사 동향 나').click(modifiers=['Control'])
            target = thumb(page, '2부 시장')
            box = target.bounding_box()
            thumb(page, '경쟁사 동향 나').drag_to(target, target_position={'x': 6, 'y': box['height'] / 2})
            def moved():
                tl = titles(doc)
                k = tl.index('2부 시장')
                return tl[k - 3:k + 2] == ['실적 10', '경쟁사 동향 가', '경쟁사 동향 나', '2부 시장', '시장 개요']
            expect(page, '끌어 놓으면 파일의 차례가 바뀐다', moved, lambda: titles(doc)[9:16])
            expect(page, '— 옮긴 두 장이 골라진 채', lambda: sorter(page).get('selected') == [index_of(page, '경쟁사 동향 가'), index_of(page, '경쟁사 동향 나')], lambda: sorter(page))
            check('— 부록 묶음은 접힌 채로 남는다', sorter(page).get('shown') == n - 12, sorter(page))
            check('— 노트는 장과 함께 옮겨졌다', '## 경쟁사 동향 가\n\n- 경쟁사 동향 가 요점 하나\n- 요점 둘\n\n<!-- 경쟁사 동향 가 노트 -->' in doc.read_text(encoding='utf-8'))

            print('[3. 둘을 지웠다가 되돌리기]')
            before = doc.read_text(encoding='utf-8')
            thumb(page, '실적 3').click()
            thumb(page, '실적 4').click(modifiers=['Control'])
            asked.clear()
            page.keyboard.press('Delete')
            expect(page, '묻고 지운다', lambda: '실적 3' not in titles(doc) and '실적 4' not in titles(doc), lambda: titles(doc)[:8])
            check('— 두 장이라고 묻는다', asked and '2개 장' in asked[0], asked)
            page.keyboard.press('Escape')
            page.locator('#lec-view').click(position={'x': 5, 'y': 5})
            page.keyboard.press('Control+z')
            expect(page, '닫고 Ctrl+Z 한 번 — 두 장이 모두 돌아온다', lambda: doc.read_text(encoding='utf-8') == before, lambda: titles(doc)[:8])

            print('[4. 리허설에서 뺄 장]')
            page.keyboard.press('Control+Shift+g')
            page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb')
            thumb(page, '실적 7').click()
            page.keyboard.press('h')
            expect(page, 'H — 숨긴다', lambda: '<!-- hidden: true -->\n\n## 실적 7' in doc.read_text(encoding='utf-8'))
            page.keyboard.press('Escape')

            print("[5. 우클릭 '제목을 결론으로' — AI 가 그 장의 제목만]")
            page.locator('#lec-content').focus()
            page.keyboard.press('Control+`')
            page.wait_for_selector('#lec-term .term-box:not([hidden])', timeout=15000)
            page.wait_for_timeout(1500)
            page.locator('#lec-term .term-box:not([hidden])').first.click()
            page.keyboard.type(f'& "{sys.executable}" "{fake}"')
            page.keyboard.press('Enter')
            page.wait_for_timeout(2500)
            wrap = page.locator('#lec-view > .lec-slide-wrap', has=page.locator('h2', has_text='실적 5')).first
            wrap.scroll_into_view_if_needed()
            wrap.locator('.lec-slide').click(button='right')
            page.locator('#lec-menu:not([hidden]) button[data-i]', has_text='제목을 결론으로').click()
            a, z = wrap.get_attribute('data-lines').split('-')
            text = until(page, lambda: page.evaluate(LAST))
            check('요청 글 — 그 장의 줄 자리', f'@분기-보고.md {a}~{z}행' in text and '제목만 고쳐' in text, text[:120])
            page.wait_for_timeout(600)
            check('— AI 도구는 아직 받지 않았다', not [e for e in ai_events(page) if e[0].startswith('ASK')], ai_events(page))
            page.locator('#lec-term .term-box:not([hidden])').first.click()
            page.keyboard.press('Enter')
            expect(page, '사람이 Enter — AI 도구가 받는다', lambda: any(e[0].startswith('ASK') for e in ai_events(page)), lambda: ai_events(page))
            page.evaluate(MARK)
            figs_before = page.evaluate(FIGS)[0]
            doc.write_text(doc.read_text(encoding='utf-8').replace('## 실적 5\n', '## 5월 실적이 목표를 넘었다\n'), encoding='utf-8', newline='\n')
            expect(page, 'AI 가 제목을 고치면 화면이 다시 그려진다', lambda: page.locator('#lec-view h2', has_text='5월 실적이 목표를 넘었다').count() == 1)
            page.wait_for_timeout(800)
            total, old = page.evaluate(FIGS)
            check(f'— 바뀌지 않은 차트 · 도해 {total}개는 다시 그리지 않고 썼다', total == figs_before and old == total, (total, old, figs_before))

            print('[6. 리허설]')
            first = page.locator('#lec-view > .lec-slide-wrap').first
            first.scroll_into_view_if_needed()
            page.locator('#lec-content').focus()
            page.keyboard.press('Shift+F5')
            page.wait_for_selector('#lec-present:not([hidden])')
            page.keyboard.press('p')
            check('P — 발표자 화면, 남은 시간 (duration 10분)', pres(page).get('presenter') and '남은 시간 10:00' in page.inner_text('#lec-present .pr-left') or '남은 시간 9:5' in page.inner_text('#lec-present .pr-left'),
                  page.inner_text('#lec-present .pr-left'))
            k7 = titles(doc).index('실적 7')   # 장마다 제목이 하나 — 표지('분기 보고')가 장 0, 간지 제목도 장이다
            for ch in str(k7 + 1):
                page.keyboard.press(ch)
            page.keyboard.press('Enter')
            check(f'{k7 + 1} Enter — 숨긴 장이어도 번호로 고르면 그 장', pres(page).get('index') == k7, (pres(page), k7))
            page.keyboard.press('ArrowLeft')
            check('← 앞 장', pres(page).get('index') == k7 - 1, pres(page))
            page.keyboard.press('ArrowRight')
            check('→ 넘길 때는 숨긴 장을 건너뛴다', pres(page).get('index') == k7 + 1, (pres(page), k7))
            page.keyboard.press('b')
            check('B — 검은 화면', pres(page).get('blank') == 'black')
            page.keyboard.press('b')
            page.keyboard.press('Control+p')
            page.mouse.move(300, 300)
            page.mouse.down()
            page.mouse.move(500, 360, steps=4)
            page.mouse.up()
            check('펜으로 긋는다', pres(page).get('ink') == 1)
            page.keyboard.press('e')
            page.keyboard.press('Control+p')
            check('E 로 지우고 펜을 끈다', pres(page).get('ink') == 0 and pres(page).get('tool') == '')

            print('[7. 회의실 — 청중 화면 창]')
            with ctx.expect_page() as pop:
                page.click('#lec-present [data-act="audience"]')
            aud = pop.value
            aud.on('pageerror', lambda e: errors.append('audience: ' + str(e)[:300]))
            here = pres(page).get('index')
            expect(aud, '청중 화면 창이 지금 장부터', lambda: pres(aud).get('index') == here, lambda: (pres(aud), here), ms=20000)
            page.keyboard.press('ArrowRight')
            expect(aud, '발표자 화면에서 넘기면 청중 화면도', lambda: pres(aud).get('index') == pres(page).get('index'), lambda: (pres(aud), pres(page)))
            here = pres(page).get('index')
            doc.write_text(doc.read_text(encoding='utf-8').replace('- 부록 3 요점 하나', '- 부록 3 요점 하나 (오타 고침)'), encoding='utf-8', newline='\n')
            page.wait_for_timeout(2500)
            check('AI 가 다른 장을 고쳐 파일이 바뀌어도 두 창은 같은 장에', pres(page).get('index') == here and pres(aud).get('index') == here, (pres(page), pres(aud), here))
            page.keyboard.press('w')
            expect(aud, '흰 화면도 함께', lambda: pres(aud).get('blank') == 'white', lambda: pres(aud))
            page.keyboard.press('w')
            aud.close()

            print('[8. 발표를 끝낸다]')
            last = pres(page).get('index')
            page.keyboard.press('p')
            page.keyboard.press('Escape')
            check('Esc — 끝', not page.is_visible('#lec-present'))
            top = page.evaluate("() => import('/static/js/slides.js').then((m) => import('/static/js/store.js').then((s) => m.slideAtTop(s.S.pane)))")
            check('칸이 마지막으로 본 장에', top == last, (top, last))
            text = doc.read_text(encoding='utf-8')
            check('파일에는 발표의 흔적이 없다', '5월 실적이 목표를 넘었다' in text and 'pen' not in text and 'blank' not in text)

            print('[9. 예제의 슬라이드는 보기만]')
            sample = ROOT / 'samples' / 'slides' / '기초' / '02-칸과-배치.md'
            kept = sample.read_bytes()
            page.evaluate("() => import('/static/js/tabs.js').then((m) => m.openSamples('slides/기초/02-칸과-배치.md'))")
            page.wait_for_selector('#lec-view.lec-deck .lec-slide-wrap', timeout=20000)
            page.keyboard.press('Control+Shift+g')
            page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb')
            check('예제도 장 모아 보기로 본다', sorter(page).get('count', 0) > 1, sorter(page))
            page.keyboard.press('Delete')
            expect(page, '지우기 — 보기만이라고 알린다', lambda: page.is_visible('#lec-toast.error') and '보기만' in page.inner_text('#lec-toast'), lambda: page.inner_text('#lec-toast'))
            check('— 예제 파일은 그대로', sample.read_bytes() == kept)
            page.keyboard.press('Escape')
        finally:
            check('화면 오류 없음', not errors, errors[:3])
            stop(server, base / 'gone')

        print('[10. 영어 화면의 동료]')
        config2 = base / 'config-en'
        config2.mkdir()
        (config2 / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'en'}), encoding='utf-8')
        server, url, port = serve(proj, config2)
        try:
            page = b.new_page(viewport={'width': 1400, 'height': 900})
            page.on('pageerror', lambda e: errors.append('en: ' + str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', timeout=20000)
            page.evaluate(CAPTURE)
            page.locator('#lec-tree .row.file', has_text='분기').first.click()
            page.wait_for_selector('#lec-view.lec-deck .lec-slide-wrap')
            check('상태줄 단추가 영어', page.inner_text('#lec-st-sorter').strip() == 'Slide overview', page.inner_text('#lec-st-sorter'))
            page.click('#lec-st-sorter')
            page.wait_for_selector('#lec-sorter:not([hidden]) .so-thumb')
            head = page.inner_text('#lec-sorter .so-head')
            check('장 모아 보기 머리가 영어', 'Slide overview' in head and 'Duplicate' in head and 'Hide' in head and 'Delete' in head, head)
            check('숨긴 장 표시가 영어', 'hidden' in page.inner_text('.so-thumb.hidden-slide'))
            page.keyboard.press('Escape')
            wrap = page.locator('#lec-view > .lec-slide-wrap').nth(3)
            wrap.scroll_into_view_if_needed()
            wrap.locator('.lec-slide').click(button='right')
            page.locator('#lec-menu:not([hidden]) button[data-i]', has_text='Title as the conclusion').click()
            a, z = wrap.get_attribute('data-lines').split('-')
            text = until(page, lambda: page.evaluate(LAST))
            check("영어 요청 글 — 'lines a-b' 와 'Change only the title'", f'@분기-보고.md lines {a}-{z}' in text and 'Change only the title' in text, text[:160])
        finally:
            check('화면 오류 없음 (영어)', not errors, errors[:3])
            stop(server, base)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
