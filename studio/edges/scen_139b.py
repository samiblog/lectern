"""0.139.0 사람 시나리오 둘째 — 보낸 표가 화면 밖으로 나가는 길 (S5). 발표 자료 · 결과물 · 다른 창 · 다른 판 · 다른 말.

1. 발표 준비 — Lectern 슬라이드의 장에도 표를 보낸다. 발표 노트에 주석이 섞이지 않고, 낡으면 그 장에서 다시 보낸다.
2. 제출 — Word · pptx 로 낸다. 자료 줄의 글만 남고 이어진 주석은 어디에도 없다.
3. 창을 따로 — 독립창에서도 낡음이 보이고 다시 보낸다. 분석에서 열기는 메인 창의 일이라 없다.
4. 영어 화면 — 자료 줄도 표시도 영어로.
5. 동료의 PC 에는 Lectern 만 있다 — 같은 폴더를 열면 표와 자료 줄의 글만 보이고 단추도 알림도 없다.

실제 equion(0.12 이상)을 띄운다 — 없으면 건너뛴다."""
import json
import re
import subprocess
import sys
import traceback
import zipfile
from urllib.parse import quote

from kit import SPACE, eq, example, load, make, open_obj, ready
from playwright.sync_api import sync_playwright

from harness import ROOT, check, fails, menu_click, menu_items, report, serve, stop, until

base, proj, config = make('lec-scen139b-', '소비 연구')
A = '소비.equion'
example(proj, A, (['est', 'eq_c', 'dlog(CP) c dlog(Y)'],))
REPORT, DECK = proj / '보고서.md', proj / '발표.md'
REPORT.write_text('# 소비 보고서\n\n소비를 본다.\n\n## 추정\n\n여기에 표를 넣는다.\n', encoding='utf-8')
DECK.write_text('---\nmarp: true\n---\n\n# 소비 발표\n\n---\n\n## 추정 결과\n\n소득을 따라간다.\n\n<!-- 천천히 말한다 -->\n\n---\n\n## 맺음\n\n끝.\n', encoding='utf-8')
CONF = config / 'config.json'
VIEW = '.st-win:not([hidden])'
MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
errors = []
server = None


def marks(page, want: list, ms: int = 20000) -> bool:
    return until(page, lambda: page.evaluate(MARKS) == want, ms)


def show(page, name: str, text: str) -> None:
    page.locator('#lec-tree .row', has_text=name).first.click()
    until(page, lambda: text in page.evaluate("() => document.querySelector('#lec-view')?.innerText || ''"), 15000)


def send_one(page, title: str, where: str) -> None:
    page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
    until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
    page.locator('#lec-menu button', has_text=title).first.hover()
    page.locator('#lec-submenu button', has_text=where).first.click()


def texts(path) -> str:
    with zipfile.ZipFile(path) as z:
        return '\n'.join(re.sub(r'<[^>]+>', '', z.read(n).decode('utf-8', 'replace')) for n in z.namelist() if n.endswith('.xml'))


def skill(name: str, script: str, src, out) -> None:
    r = subprocess.run([sys.executable, '-I', str(ROOT / 'skills' / name / 'scripts' / script), str(src), '--out', str(out)], capture_output=True, text=True, encoding='utf-8', timeout=100)
    assert r.returncode == 0, (r.stdout + r.stderr)[-500:]


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = load(ctx, url, errors, analysis=False)

        print('[1. 발표 준비]')
        show(page, '보고서', '여기에 표를')
        page.locator('#lec-view p', has_text='여기에 표를').click()
        page.keyboard.press('F9')
        page.locator('.st-list .row.st-file').first.dblclick()
        ready(page, '소비')
        open_obj(page, 'eq_c')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        menu_click(page, '보고 있는 문서의 현재 줄 아래에')
        check('보고서에 표 둘', marks(page, ['ok', 'ok']), page.evaluate(MARKS))
        show(page, '발표', '소득을 따라간다')
        page.locator('#lec-view p', has_text='소득을 따라간다').click()
        page.keyboard.press('F9')
        send_one(page, '표 2. 적합 통계', '보고 있는 문서의 현재 줄 아래에')
        check('슬라이드의 그 장에 표 하나 — 이어진다', until(page, lambda: 'item=2' in DECK.read_text(encoding='utf-8'), 10000) and marks(page, ['ok']), [page.evaluate(MARKS), DECK.read_text(encoding='utf-8')])
        d = DECK.read_text(encoding='utf-8')
        check('— 노트 앞에, 같은 장에', d.index('## 추정 결과') < d.index('<!-- equion ') < d.index('<!-- 천천히') < d.index('## 맺음'), d)
        check('— 노트에 주석이 섞이지 않는다', page.evaluate("async () => { const v = document.querySelector('#lec-view'); return !v.innerHTML.includes('equion path') && !v.innerText.includes('equion path'); }"))
        eq(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y) dlog(I)')
        check('낡음도 장에서', marks(page, ['changed']), page.evaluate(MARKS))
        page.locator('#lec-view .st-src').first.click()
        menu_click(page, '다시 보내기 — 지금 값으로')
        check('다시 보내기', marks(page, ['ok']) and '<!-- 천천히 말한다 -->' in DECK.read_text(encoding='utf-8'), page.evaluate(MARKS))

        print('[2. 제출]')
        skill('lectern-to-docx', 'build_docx.py', REPORT, base / '보고서.docx')
        skill('lectern-to-pptx', 'build_pptx.py', DECK, base / '발표.pptx')
        for f in ('보고서.docx', '발표.pptx'):
            x = texts(base / f)
            check(f'{f} — 자료 글은 있고 주석은 없다', '소비.equion · eq_c' in x and 'path=' not in x and '&lt;!--' not in x and 'sum=' not in x, re.findall(r'.{0,60}(?:path=|sum=).{0,60}', x)[:3])

        print('[3. 창을 따로]')
        pid = page.evaluate('() => window.__S.tab.id')
        solo = ctx.new_page()
        solo.on('pageerror', lambda e: errors.append(str(e)[:300]))
        solo.goto(f"{url}?solo={quote(pid)}&w=abcdef0139&type=doc&path={quote('보고서.md')}")
        check('독립창에서도 낡음', until(solo, lambda: solo.evaluate(MARKS) == ['changed', 'changed'], 30000), solo.evaluate(MARKS))
        solo.locator('#lec-view .st-src').first.click()
        items = menu_items(solo, sub=False)
        check('— 다시 보내기는 있고 분석에서 열기는 없다', any('다시 보내기 —' in x for x in items) and not any('분석에서 열기' in x for x in items), items)
        menu_click(solo, '낡은 것 모두 다시 보내기 (2)')
        check('— 다시 보낸다', until(solo, lambda: solo.evaluate(MARKS) == ['ok', 'ok'], 15000) and 'dlog(I)' in REPORT.read_text(encoding='utf-8'), solo.evaluate(MARKS))
        solo.close()
        page.close()

        print('[4. 영어 화면]')
        stop(server, base / 'none')
        server = None
        c = json.loads(CONF.read_text(encoding='utf-8'))
        c['language'] = 'en'
        CONF.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors, analysis=False)
        show(page, '보고서', '여기에 표를')
        check('이어진 것이 그대로', marks(page, ['ok', 'ok'], 40000), page.evaluate(MARKS))
        check('상태줄', page.locator('#lec-st-sent').inner_text().strip() == 'From analysis 2', page.locator('#lec-st-sent').inner_text())
        page.locator('#lec-view p', has_text='소비를 본다').click()
        page.keyboard.press('F9')
        until(page, lambda: page.evaluate(SPACE)[0], 5000)
        open_obj(page, 'eq_c')
        send_one(page, '적합 통계', 'Below the current line')
        t = lambda: REPORT.read_text(encoding='utf-8')   # noqa: E731
        check('자료 줄도 영어로', until(page, lambda: re.search(r'^Source: 소비\.equion · eq_c · revision \d+ <!-- equion ', t(), re.M), 10000) and marks(page, ['ok'] * 3), re.findall(r'^(?:Source|자료):.*$', t(), re.M))
        eq(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y)')
        marks(page, ['changed'] * 3)
        page.locator('#lec-view .st-src').first.click()
        items = menu_items(page, sub=False)
        check('표시와 메뉴에 한국어가 없다', not any(re.search('[가-힣]', x.replace('소비.equion', '')) for x in items) and page.locator('#lec-view .st-src').first.get_attribute('data-label').startswith('Stale'), items)
        menu_click(page, 'Resend everything stale (3)')
        check("다시 보내면 'revision' 도 새 번호", marks(page, ['ok'] * 3) and len(set(re.findall(r'(?:revision|고친 차례) (\d+)', t()))) == 1, re.findall(r'(?:revision|고친 차례) (\d+)', t()))
        page.close()

        print('[5. 동료의 Lectern]')
        stop(server, base / 'none')
        server = None
        eq(proj, A, 'est', 'eq_c', 'dlog(CP) c dlog(Y) dlog(I)')
        server, url, port = serve(proj, config, {'LECTERN_TEST_EDITION': 'lectern'})
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_function("() => document.querySelectorAll('#lec-tree .row').length > 0", timeout=30000)
        show(page, '보고서', '여기에 표를')
        page.wait_for_timeout(1200)
        seen = page.evaluate("() => { const v = document.querySelector('#lec-view'); return [v.innerText.includes('소비.equion · eq_c'), v.innerText.includes('path='), document.querySelectorAll('.lec-ext-mark, #lec-st-sent').length]; }")
        check('자료 줄의 글만 — 단추도 알림도 주석도 없다', seen == [True, False, 0], seen)
        page.locator('#lec-view table').first.click(button='right')
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        items = menu_items(page, sub=False)
        check('— 우클릭 메뉴도 그대로', items and not any('Resend' in x or 'analysis' in x for x in items), items)
        check('화면의 오류 없음', not errors, errors)
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
report()
