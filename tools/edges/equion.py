"""Equion 추가 기능 (D249): 등록이 있으면 사이드바에 'Equion' 탭, 새 파일 만들기(예제 자료), 파일·객체 목록, 메인 화면의 기능 폼으로 추정,
결과 md(표)와 같은 일의 명령, 터미널이 같은 파일을 고치면 다시 그림, 그사이 바뀐 파일에 실행하면 알림(conflict), Claude 에게 맡기기(Enter 없이),
프로젝트 밖 경로 거절, 등록이 없으면 탭도 없음·틀린 등록은 까닭을 보임.

실제 equion 을 띄운다 — EQUION_EXE, PATH 의 equion, 옆 저장소(../equion/.venv) 차례로 찾고, 없으면 건너뛴다."""
import json
import os
import shutil
import subprocess
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, menu_click, report, serve, stop, until


def find_equion() -> str | None:
    for c in (os.environ.get('EQUION_EXE'), shutil.which('equion'), str(ROOT.parent / 'equion' / '.venv' / 'Scripts' / 'equion.exe')):
        if c and Path(c).is_file():
            return str(Path(c).resolve())
    return None


EXE = find_equion()
if EXE is None:
    print('equion 이 없어 건너뜁니다 (EQUION_EXE 로 실행 파일을 알려 주면 돈다)')
    report()
    raise SystemExit(0)

base = Path(tempfile.mkdtemp(prefix='lec-equion-'))
proj = base / '과제'
(proj / '분석').mkdir(parents=True)
(proj / '보고서.md').write_text('# 보고서\n\n본문\n', encoding='utf-8')
config = base / 'config'
(config / 'addons').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
(config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': EXE, 'version': 'test', 'protocol': 1}), encoding='utf-8')
FILE = '분석/연습.equion'


def term(*args):
    """터미널의 Claude 가 치는 것처럼 — 같은 파일을 명령줄로 고친다"""
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'VIRTUAL_ENV')} | {'EQUION_WHO': 'claude', 'PYTHONIOENCODING': 'utf-8'}
    r = subprocess.run([EXE, *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    return r.returncode, r.stdout + r.stderr


CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
OUT = f"() => {CUR}?.querySelector('.eq-out')?.innerText || ''"
NOTICE = f"() => {{ const n = {CUR}?.querySelector('.eq-notice'); return n && !n.hidden ? n.innerText : ''; }}"
INFO = f"() => {CUR}?.querySelector('.eq-run-info')?.textContent || ''"
SIDE = "() => [...document.querySelectorAll('#lec-equion-list .row')].map((r) => r.innerText.replace(/\\s+/g, ' ').trim())"

server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 950})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); window.__S = m.S; })")

        print('[등록이 있으면 Equion 탭]')
        tabbtn = page.locator('.side-tabs [data-tab="equion"]')
        expect(page, '사이드바 탭 줄에 Equion', lambda: tabbtn.is_visible())
        check('탭은 파일·리서치 뒤에', page.evaluate("() => [...document.querySelectorAll('.side-tabs [role=tab]')].map((b) => b.dataset.tab).at(-1)") == 'equion')
        tabbtn.click()
        expect(page, '아직 파일이 없다고', lambda: '없습니다' in page.inner_text('#lec-equion-info'), lambda: page.inner_text('#lec-equion-info'))
        check('파일 트리는 숨음', not page.locator('#lec-tree').is_visible())

        print('[새 파일 — 예제 자료]')
        page.click('#lec-equion-new')
        expect(page, '시작 화면에 새 파일 폼', f"() => !!{CUR}?.querySelector('.eq-form [name=path]')")
        expect(page, '예제 자료 고르기에 가상 나라', f"() => [...({CUR}?.querySelectorAll('[name=example] option') || [])].some((o) => o.value === 'macro_q')", ms=60000)
        check('문서 탭 이름 Equion', 'Equion' in page.inner_text('#lec-doctab-list .doc-tab.active'))
        view = page.locator('.eq-view:visible')
        view.locator('[name=path]').fill('../밖.equion')
        view.locator('.eq-form [type=submit]').click()
        expect(page, '프로젝트 밖 경로는 만들지 않는다', lambda: page.evaluate(INFO) and '만드는 중' not in page.evaluate(INFO), lambda: page.evaluate(INFO), ms=20000)
        check('밖에 파일이 생기지 않음', not (base / '밖.equion').exists())
        view.locator('[name=path]').fill(FILE)
        view.locator('[name=title]').fill('소비 연습')
        view.locator('[name=example]').select_option('macro_q')
        view.locator('.eq-form [type=submit]').click()
        expect(page, '파일이 생김', lambda: (proj / FILE).is_file(), ms=30000)
        expect(page, '만든 파일의 화면으로', f"() => window.__S?.pane?.eqv?.path === '{FILE}'", ms=20000)
        expect(page, '머리에 제목·분기·고친 차례', f"() => {{ const v = {CUR}; return v && v.querySelector('.eq-title').textContent === '소비 연습' && /분기/.test(v.querySelector('.eq-where').textContent) && /고친 차례/.test(v.querySelector('.eq-where').textContent); }}",
               lambda: page.evaluate(f"() => {CUR}?.querySelector('.eq-head')?.innerText"), ms=20000)
        expect(page, '개요에 시리즈 표', lambda: 'CP' in page.evaluate(OUT) and page.evaluate(f"() => !!{CUR}?.querySelector('.eq-out table')"), lambda: page.evaluate(OUT)[:300], ms=20000)
        expect(page, '사이드바에 파일 행', lambda: any(FILE in r for r in page.evaluate(SIDE)), lambda: page.evaluate(SIDE))

        print('[기능 폼 — 식 추정]')
        groups = page.evaluate(f"() => [...{CUR}.querySelectorAll('.eq-group')].map((b) => b.dataset.group)")
        check('묶음 단추 (equion 이 준 그대로)', groups[:4] == ['보기', '자료', '추정', '모형'], groups)
        view.locator('.eq-group[data-group="추정"]').click()
        menu_click(page, '식 추정')
        expect(page, '폼이 열림', f"() => !!{CUR}?.querySelector('.eq-form [name=\"a:spec\"]')")
        check('파일을 고치는 실행이라고', '파일을 고칩니다' in view.locator('.eq-form [type=submit]').inner_text())
        check('추정법은 고르기', view.locator('.eq-form select[name="o:method"]').count() == 1)
        view.locator('.eq-form [type=submit]').click()
        expect(page, '빈 칸을 알림', lambda: '꼭 적을 칸' in page.evaluate(INFO), lambda: page.evaluate(INFO))
        view.locator('[name="a:name"]').fill('cons')
        view.locator('[name="a:spec"]').fill('dlog(CP) c dlog(Y) dlog(CP(-1))')
        view.locator('.eq-form [type=submit]').click()
        expect(page, '추정 결과 표', lambda: 'dlog(Y)' in page.evaluate(OUT) and page.evaluate(f"() => !!{CUR}?.querySelector('.eq-out table')"), lambda: page.evaluate(OUT)[:400] + ' / ' + page.evaluate(NOTICE), ms=60000)
        expect(page, '고쳤다고', lambda: '고쳤습니다' in page.evaluate(INFO), lambda: page.evaluate(INFO))
        cmd = page.evaluate(f"() => {CUR}?.querySelector('.eq-cmd')?.innerText || ''")
        check('터미널에서 같은 일을 할 명령', f'equion {FILE} est cons' in cmd, cmd)
        doc = json.loads((proj / FILE).read_text(encoding='utf-8'))
        check('파일에 식이 들어감', 'cons' in json.dumps(doc.get('objects', {}), ensure_ascii=False).lower(), list(doc))
        expect(page, '사이드바에 식 cons', lambda: any('cons' in r for r in page.evaluate(SIDE)), lambda: page.evaluate(SIDE))

        print('[사이드바의 객체 → 그 객체 보기]')
        page.locator('#lec-equion-list .row.eq-obj', has_text='cons').click()
        expect(page, '식 cons 를 보여 줌', lambda: page.evaluate("() => window.__S?.pane?.eqv?.shown") == 'view:cons' and 'dlog(Y)' in page.evaluate(OUT), ms=20000)
        check('채우던 폼은 그대로', view.locator('.eq-form [name="a:name"]').input_value() == 'cons')
        check('같은 파일은 탭 하나', page.locator('#lec-doctab-list .doc-tab').count() == 2, page.inner_text('#lec-doctab-list'))
        expect(page, '보는 행이 강조', lambda: page.locator('#lec-equion-list .row.eq-obj.active', has_text='cons').count() == 1)

        print('[터미널의 Claude 가 같은 파일을 고침]')
        rev0 = page.evaluate("() => window.__S.pane.eqv.revision")
        rc, out = term(FILE, 'memo', 'judge', '소비는 소득에 따라 움직인다')
        check('명령줄로 메모를 더함', rc == 0, out[-300:])
        expect(page, '화면이 다시 읽었다고', lambda: '다시 읽었습니다' in page.evaluate(NOTICE), lambda: page.evaluate(NOTICE), ms=20000)
        check('고친 차례가 올라감', page.evaluate("() => window.__S.pane.eqv.revision") > rev0)
        expect(page, '사이드바에 메모 judge', lambda: any('judge' in r for r in page.evaluate(SIDE)), lambda: page.evaluate(SIDE), ms=10000)

        print('[그사이 바뀐 파일에 실행 — 아무것도 하지 않고 알림]')
        view.locator('.eq-group[data-group="자료"]').click()
        menu_click(page, '시리즈 만들기')
        view.locator('[name="a:expr"]').fill('SR = CP / Y')
        page.evaluate("() => { window.__S.pane.eqv.revision = window.__S.pane.eqv.revision - 1; }")   # 폼을 채운 뒤 터미널이 고친 것처럼
        before = (proj / FILE).read_bytes()
        view.locator('.eq-form [type=submit]').click()
        expect(page, '바뀌었다는 알림과 다시 읽기', lambda: page.evaluate(NOTICE) and page.evaluate(f"() => !!{CUR}?.querySelector('.eq-notice [data-act=reload]')"), lambda: page.evaluate(NOTICE), ms=20000)
        check('파일은 그대로', (proj / FILE).read_bytes() == before)
        view.locator('.eq-notice [data-act=reload]').click()
        expect(page, '다시 읽으면 고친 차례가 맞음', lambda: page.evaluate("() => window.__S.pane.eqv.revision") == json.loads((proj / FILE).read_text(encoding='utf-8')).get('revision'), ms=10000)
        view.locator('.eq-form [type=submit]').click()
        expect(page, '이번에는 만들어짐', lambda: 'SR' in json.dumps(json.loads((proj / FILE).read_text(encoding='utf-8')).get('series', {})), ms=30000)

        print('[Claude 에게 맡기기 · 복사]')
        view.locator('.eq-bar [data-act=ai]').click()
        pasted = page.evaluate('() => window.__pasted')
        check('요청 글이 터미널로 (Enter 없이)', bool(pasted) and f'@{FILE}' in pasted[-1] and 'equion guide' in pasted[-1] and not pasted[-1].endswith('\n'), pasted)

        print('[요청 거르기]')
        r = page.evaluate("""(f) => fetch('/api/equion/call', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ p: window.__S.tab.id, op: 'outline', args: { path: '../밖.equion' } }) }).then((r) => r.status)""", FILE)
        check('프로젝트 밖 경로는 403', r == 403, r)
        r = page.evaluate("""() => fetch('/api/equion/call', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ p: window.__S.tab.id, op: 'outline', args: { path: '보고서.md' } }) }).then((r) => r.status)""")
        check('.equion 이 아니면 403', r == 403, r)

        print('[목록 거르기]')
        page.fill('#lec-equion-filter', '없는이름')
        expect(page, '맞는 파일이 없다고', lambda: '맞는 파일이 없습니다' in page.inner_text('#lec-equion-info'))
        page.fill('#lec-equion-filter', '')
        expect(page, '지우면 다시', lambda: any(FILE in r for r in page.evaluate(SIDE)))

        check('화면 오류 없음', not errors, errors)
        b.close()

    print('[등록이 없으면 탭도 없음 · 틀린 등록은 까닭]')
    stop(server, base / 'none')
    (config / 'addons' / 'equion.json').unlink()
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.wait_for_timeout(500)
        check('등록이 없으면 탭이 안 보임', not page.locator('.side-tabs [data-tab="equion"]').is_visible())
        b.close()
    stop(server, base / 'none')
    (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'exe': str(base / '없는' / 'equion.exe')}), encoding='utf-8')
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        tabbtn = page.locator('.side-tabs [data-tab="equion"]')
        expect(page, '틀린 등록이면 탭은 보이고', lambda: tabbtn.is_visible())
        tabbtn.click()
        expect(page, '까닭(다시 설치)을 보임', lambda: 'equion' in page.inner_text('#lec-equion-info') and '다시' in page.inner_text('#lec-equion-info'), lambda: page.inner_text('#lec-equion-info'))
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
