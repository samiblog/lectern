"""0.134.0 사람 시나리오 — 화면을 자료로 (규약 판 2, D252 · equion D74): 처음 쓰는 사람이 Equion 파일을 만든다.

Lectern 은 화면 낱말만 알고, 시작 화면·새 파일 폼·미리보기·이름·알림은 모두 equion 이 보낸다.

1. 파일이 하나도 없는 프로젝트의 Equion 시작 화면 — '처음이라면: 예제로 바로 시작', 새 파일 폼은 '무엇으로 시작할까요' 카드 셋.
2. '예제로 바로 시작' — 아무것도 묻지 않고 나라.equion 을 만들어 연다. 머리 한 줄(equion 이 쓴 것), '따라하기 1 열기' 알림 →
   설명서 창이 따라하기 1 로 열린다.
3. 다시 시작 화면 — '바로 시작'은 없고 목록에 나라.equion. '예제로 연습' → 예제 카드 · 미리보기 · 이름이 '나라-2'(같은 이름이 있어서).
   이름을 '나라'로 고치면 그 칸에 '이미 있습니다' · 만들기 단추가 꺼진다.
4. '내 자료 파일로' — 프로젝트의 엑셀·CSV 만 목록에 (문서는 없다). 통계 사이트에서 받은 표(첫 열이 시점이 아님)를 고르면
   미리보기에 까닭과 'Claude 에게 맡기기' — 누르면 그 파일의 요청 글이 터미널에 (Enter 없이). 만들 수 없음.
5. 읽히는 표를 고르면 미리보기(분기 · 기간 · 시리즈)와 이름(그 파일 이름), 둘 곳을 '분석' 폴더로 골라 만든다 — 분석/분기 자료.equion.
6. '빈 파일로' — 주기 단추 '월'을 누르면 처음·끝이 2000M1~2030M12, 미리보기 372개월.
7. 만든 파일에서 기능 폼(equion 이 보낸 칸) — 식 추정을 값 그대로 실행하면 결과와 같은 일의 명령, 사이드바의 식 아이콘.
8. 시작 화면을 열어 둔 채 터미널의 Claude 가 이름 없이 `equion new --example macro_a` — 목록에 연.equion 이 저절로 (적던 폼은 그대로).
9. 원격 모드(원격 터미널 켬) — 같은 시작 화면과 폼.
10. 판 1 화면도 그대로: 등록이 판 1 이면(옛 equion 을 등록한 Lectern) 예전 시작 폼(경로 칸). 등록은 판 2 인데 실제 equion 이
    0.10.x 면(설치본이 옛 판일 때) 판 1 로 다시 인사해 예전 폼.

실제 equion 0.11 이상을 띄운다 — EQUION_EXE, 옆 저장소(../equion/.venv), PATH 차례로 찾고 없으면 건너뛴다."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, access_jwt, check, expect, fails, menu_click, report, serve, serve_remote, stop, until


def version_of(exe: str) -> tuple[int, ...]:
    try:
        out = subprocess.run([exe, '--version'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout
        return tuple(int(x) for x in re.search(r'(\d+)\.(\d+)\.(\d+)', out).groups())
    except Exception:  # noqa: BLE001
        return ()


def find_equion() -> str | None:
    for c in (os.environ.get('EQUION_EXE'), str(ROOT.parent / 'equion' / '.venv' / 'Scripts' / 'equion.exe'), shutil.which('equion')):
        if c and Path(c).is_file() and version_of(c) >= (0, 11, 0):
            return str(Path(c).resolve())
    return None


EXE = find_equion()
if EXE is None:
    print('화면 자료를 보내는 equion(0.11 이상)이 없어 건너뜁니다 (EQUION_EXE 로 알려 주면 돈다)')
    report()
    raise SystemExit(0)
OLD = next((c for c in (os.environ.get('EQUION_OLD_EXE'), str(Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'equion' / 'bin' / 'equion.exe'))
            if c and Path(c).is_file() and (0, 10, 0) <= version_of(c) < (0, 11, 0)), None)

base = Path(tempfile.mkdtemp(prefix='lec-scen134-'))
roots = base / 'works'
proj = roots / '첫 분석'
(proj / '자료').mkdir(parents=True)
(proj / '분석').mkdir()
(proj / '할 일.md').write_text('# 할 일\n\n- Equion 파일 만들기\n', encoding='utf-8')
rows = ['date,GDP,CONS'] + [f'{2010 + i // 4}Q{i % 4 + 1},{100 + i * 1.5:.1f},{60 + i:.1f}' for i in range(40)]
(proj / '자료' / '분기 자료.csv').write_text('\n'.join(rows) + '\n', encoding='utf-8')
(proj / '자료' / '통계표.csv').write_text('국민계정 주요 지표\n단위: 십억원\n,GDP,CONS\n2010Q1,100,60\n2010Q2,101,61\n', encoding='utf-8')
config = base / 'config'
(config / 'addons').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'ref_windows': 'on', 'work_alerts': False}), encoding='utf-8')


def register(exe: str, protocol: int) -> None:
    (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': exe, 'version': 'test', 'protocol': protocol}), encoding='utf-8')


def term(*args):
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'VIRTUAL_ENV')} | {'EQUION_WHO': 'claude', 'PYTHONIOENCODING': 'utf-8'}
    r = subprocess.run([EXE, *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    return r.returncode, r.stdout + r.stderr


register(EXE, 2)
CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
OUT = f"() => {CUR}?.querySelector('.eq-out')?.innerText || ''"
INFO = f"() => {CUR}?.querySelector('.eq-run-info')?.textContent || ''"
NOTICE = f"() => {{ const n = {CUR}?.querySelector('.eq-notice'); return n && !n.hidden ? n.innerText : ''; }}"
BEFORE = f"() => {{ const n = {CUR}?.querySelector('.eq-before'); return n && !n.hidden ? n.innerText : ''; }}"
AFTER = f"() => {{ const n = {CUR}?.querySelector('.eq-after'); return n && !n.hidden ? n.innerText : ''; }}"
FIELDS = f"() => [...({CUR}?.querySelectorAll('.eq-form [data-field]') || [])].map((f) => f.dataset.field)"
VALUE = f"(n) => {CUR}?.querySelector(`.eq-form [name=\"${{n}}\"]`)?.value ?? null"
PREVIEW = f"() => {CUR}?.querySelector('.eq-form .eq-preview')?.innerText || ''"
SUBMIT = '.eq-view:visible .eq-form [type=submit]'
OPEN = "() => !document.querySelector('#lec-help').hidden"
USER = 'me@example.com'


def hook(page):
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); window.__S = m.S; })")


def open_tab(page):
    tabbtn = page.locator('.side-tabs [data-tab="equion"]')
    expect(page, '사이드바에 Equion 탭', lambda: tabbtn.is_visible(), ms=20000)
    tabbtn.click()


def pick(page, field, value):
    page.locator(f'.eq-view:visible .eq-form [data-pick="{field}"][data-value="{value}"]').click()


def value(page, name):
    return page.evaluate(VALUE, name)


def start(page):
    page.click('#lec-equion-new')
    expect(page, '— 시작 화면', f"() => !!{CUR}?.querySelector('.eq-form [data-field=source]') && window.__S?.pane?.eqv?.path === ''", ms=60000)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        hook(page)

        print('[1. 파일이 없는 프로젝트의 시작 화면 — equion 이 보낸 화면]')
        open_tab(page)
        page.click('#lec-equion-new')
        expect(page, "'처음이라면' — 예제로 바로 시작", lambda: '예제로 바로 시작' in page.evaluate(BEFORE), lambda: page.evaluate(BEFORE), ms=60000)
        check('새 파일 폼은 첫 걸음 하나 — 무엇으로 시작할까요 (카드 셋)', page.evaluate(FIELDS) == ['source']
              and page.locator('.eq-view:visible .eq-cards .eq-pick').count() == 3, page.evaluate(FIELDS))
        check('— 고르기 전엔 만들 수 없고 까닭', page.locator(SUBMIT).is_disabled() and '고르세요' in page.evaluate(INFO), page.evaluate(INFO))
        check('— 경로 칸은 없다', page.locator('.eq-view:visible .eq-form [name=path]').count() == 0)
        check('아래 목록 — 아직 파일이 없다고', '아직 Equion 파일이 없습니다' in page.evaluate(AFTER), page.evaluate(AFTER))
        check('머리 — equion 판', page.inner_text('.eq-view:visible .eq-where').startswith('equion 0.1'), page.inner_text('.eq-view:visible .eq-where'))

        print('[2. 예제로 바로 시작]')
        page.locator('.eq-view:visible .eq-before button', has_text='예제로 바로 시작').click()
        expect(page, '나라.equion 이 생기고 열린다', lambda: (proj / '나라.equion').is_file() and page.evaluate("() => window.__S?.pane?.eqv?.path") == '나라.equion', ms=60000)
        expect(page, '— 머리 한 줄은 equion 이 (파일 · 분기 · 기간 · 표본 · 고친 차례)', lambda: page.inner_text('.eq-view:visible .eq-where').startswith('나라.equion · 분기'),
               lambda: page.inner_text('.eq-view:visible .eq-where'), ms=30000)
        expect(page, "— 알림: 따라하기 1 열기", lambda: '따라하기 1' in page.evaluate(NOTICE), lambda: page.evaluate(NOTICE), ms=20000)
        with ctx.expect_page(timeout=20000) as info:
            page.locator('.eq-view:visible .eq-notice button', has_text='따라하기 1 열기').click()
        win = info.value
        win.wait_for_selector('#lec-help-toc a', timeout=60000)
        expect(win, '— 설명서 창이 따라하기 1 로', lambda: win.inner_text('#lec-help-view h1').startswith('따라하기 1.'), lambda: win.inner_text('#lec-help-view h1'), ms=30000)
        win.close()
        check('사이드바 목록에 나라.equion', until(page, lambda: page.locator('#lec-equion-list .row.eq-file').count() == 1, 20000))

        print('[3. 예제로 연습 — 이름은 저절로 · 같은 이름]')
        start(page)
        check("'바로 시작'은 이제 없다", '예제로 바로 시작' not in page.evaluate(BEFORE))
        check('목록에 나라.equion (누르면 연다)', '나라.equion' in page.evaluate(AFTER), page.evaluate(AFTER))
        pick(page, 'source', 'example')
        expect(page, '예제 카드 · 이름 · 둘 곳 · 제목', lambda: page.evaluate(FIELDS) == ['source', 'example', 'name', 'folder', 'title'], lambda: page.evaluate(FIELDS), ms=20000)
        expect(page, '— 미리보기 (기간 · 시리즈)', lambda: '시리즈 15개' in page.evaluate(PREVIEW), lambda: page.evaluate(PREVIEW))
        check("— 이름은 '나라-2' (나라.equion 이 있어서) · 단추 '나라-2.equion 만들기'", value(page, 'name') == '나라-2'
              and page.inner_text(SUBMIT) == '나라-2.equion 만들기', [value(page, 'name'), page.inner_text(SUBMIT)])
        check('— .equion 은 칸 옆에 고정 · 제목은 더 보기에 접혀 있다', page.locator('.eq-view:visible .eq-suffix').inner_text() == '.equion'
              and not page.locator('.eq-view:visible .eq-form [name=title]').is_visible())
        pick(page, 'example', 'macro_m')
        expect(page, "월 예제 — 이름이 '월'로", lambda: value(page, 'name') == '월', lambda: value(page, 'name'), ms=20000)
        name = page.locator('.eq-view:visible .eq-form [name=name]')
        name.fill('나라')
        expect(page, "'나라'로 고치면 — 그 칸에 '이미 있습니다' · 단추가 꺼진다", lambda: '이미 있습니다' in page.inner_text('.eq-view:visible [data-field=name]')
               and page.locator(SUBMIT).is_disabled(), lambda: page.inner_text('.eq-view:visible [data-field=name]'), ms=20000)
        check('— 적던 칸에 커서가 그대로', page.evaluate("() => document.activeElement?.name") == 'name')
        name.fill('월 연습')
        expect(page, '— 다른 이름이면 다시 만들 수 있다', lambda: not page.locator(SUBMIT).is_disabled() and page.inner_text(SUBMIT) == '월 연습.equion 만들기', ms=20000)

        print('[4. 내 자료 파일로 — 읽지 못하는 표 → Claude 에게 맡기기]')
        pick(page, 'source', 'data')
        expect(page, '프로젝트의 엑셀·CSV 만 목록에', lambda: sorted(page.locator('.eq-view:visible .eq-files .eq-pick').all_inner_texts()) == ['자료/분기 자료.csv', '자료/통계표.csv'],
               lambda: page.locator('.eq-view:visible .eq-files .eq-pick').all_inner_texts(), ms=20000)
        check('— 고르기 전엔 만들 수 없다', page.locator(SUBMIT).is_disabled())
        pick(page, 'data', '자료/통계표.csv')
        expect(page, '통계 사이트의 표 — 미리보기에 까닭 · Claude 에게 맡기기', lambda: page.locator('.eq-view:visible .eq-preview.bad button', has_text='맡기기').count() == 1,
               lambda: page.evaluate(PREVIEW), ms=30000)
        check('— 만들 수 없다', page.locator(SUBMIT).is_disabled())
        page.locator('.eq-view:visible .eq-preview button', has_text='맡기기').click()
        pasted = page.evaluate('() => window.__pasted')
        check('— 누르면 그 파일의 요청 글이 터미널에 (Enter 없이)', pasted and '@자료/통계표.csv' in pasted[-1] and 'equion guide' in pasted[-1] and not pasted[-1].endswith('\n'), pasted)

        print('[5. 읽히는 표 — 미리보기 · 이름 · 둘 곳]')
        pick(page, 'data', '자료/분기 자료.csv')
        expect(page, '미리보기: 분기 2010Q1~2019Q4 · 시리즈 2개', lambda: '분기 2010Q1~2019Q4' in page.evaluate(PREVIEW) and '시리즈 2개' in page.evaluate(PREVIEW),
               lambda: page.evaluate(PREVIEW), ms=30000)
        check("— 이름은 그 파일 이름 ('분기 자료')", value(page, 'name') == '분기 자료', value(page, 'name'))
        folder = page.locator('.eq-view:visible .eq-form select[name=folder]')
        check("— 둘 곳은 프로젝트의 폴더에서 고른다 (맨 위 · 분석 · 자료)", folder.locator('option').all_inner_texts()[1:] == ['분석', '자료'],
              folder.locator('option').all_inner_texts())
        folder.select_option('분석')
        expect(page, "— 단추 '분기 자료.equion 만들기'", lambda: page.inner_text(SUBMIT) == '분기 자료.equion 만들기' and not page.locator(SUBMIT).is_disabled(), ms=20000)
        page.locator(SUBMIT).click()
        expect(page, '분석/분기 자료.equion 이 생기고 열린다', lambda: (proj / '분석' / '분기 자료.equion').is_file()
               and page.evaluate("() => window.__S?.pane?.eqv?.path") == '분석/분기 자료.equion', ms=60000)
        check('— 알림은 짧게 (따라하기 단추 없이)', page.locator('.eq-view:visible .eq-notice button').count() == 0)

        print('[6. 빈 파일로 — 주기 단추]')
        start(page)
        pick(page, 'source', 'empty')
        expect(page, '분기가 처음 값 — 2000Q1~2030Q4', lambda: value(page, 'start') == '2000Q1' and value(page, 'end') == '2030Q4', lambda: [value(page, 'start'), value(page, 'end')], ms=20000)
        pick(page, 'freq', 'M')
        expect(page, "'월'을 누르면 2000M1~2030M12 · 미리보기 372개월", lambda: value(page, 'start') == '2000M1' and value(page, 'end') == '2030M12' and '372개월' in page.evaluate(PREVIEW),
               lambda: [value(page, 'start'), page.evaluate(PREVIEW)], ms=20000)
        check("— 이름은 '모형'", value(page, 'name') == '모형', value(page, 'name'))

        print('[7. 만든 파일의 기능 폼 — equion 이 보낸 칸]')
        page.locator('#lec-equion-list .row.eq-file', has_text='나라.equion').click()
        expect(page, '나라.equion 화면', lambda: page.evaluate("() => window.__S?.pane?.eqv?.path") == '나라.equion' and 'CP' in page.evaluate(OUT), ms=60000)
        page.locator('.eq-view:visible .eq-group[data-group="추정"]').click()
        menu_click(page, '식 추정')
        expect(page, '추정 폼 — 칸은 equion 이 (이름 · 식 · 방법 …)', lambda: page.evaluate(FIELDS)[:2] == ['a:name', 'a:spec'], lambda: page.evaluate(FIELDS), ms=30000)
        check("— 고치는 동작이라 단추는 '실행 — 파일을 고칩니다'", page.inner_text(SUBMIT) == '실행 — 파일을 고칩니다', page.inner_text(SUBMIT))
        page.fill('.eq-view:visible [name="a:name"]', 'eq_cp')
        page.fill('.eq-view:visible [name="a:spec"]', 'dlog(CP) c dlog(Y) dlog(CP(-1))')
        page.locator(SUBMIT).click()
        expect(page, '고쳤다고 · 결과 표', lambda: '고쳤습니다' in page.evaluate(INFO) and page.evaluate(f"() => !!{CUR}?.querySelector('.eq-out table')"),
               lambda: page.evaluate(INFO), ms=90000)
        cmd = page.evaluate(f"() => {CUR}?.querySelector('.eq-cmd')?.innerText || ''")
        check('— 같은 일의 명령 한 줄', "est eq_cp 'dlog(CP) c dlog(Y) dlog(CP(-1))'" in cmd, cmd)
        page.locator('#lec-equion-list .row.eq-file', has_text='나라.equion').first.click()
        expect(page, '사이드바의 eq_cp — 식 아이콘', lambda: page.evaluate("() => [...document.querySelectorAll('#lec-equion-list .row')].some((r) => r.innerText.includes('eq_cp') && r.querySelector('use')?.getAttribute('href') === '#i-text')"), ms=20000)

        print('[8. 시작 화면을 연 채 터미널의 Claude 가 이름 없이 만들면]')
        start(page)
        pick(page, 'source', 'example')
        expect(page, '— 적던 폼 (예제)', lambda: value(page, 'name') == '나라-2', ms=20000)
        code, out = term('new', '--example', 'macro_a')
        check('equion new --example macro_a (이름 없이) → 연.equion', code == 0 and (proj / '연.equion').is_file(), out[-300:])
        expect(page, '— 목록에 연.equion 이 저절로', lambda: '연.equion' in page.evaluate(AFTER), lambda: page.evaluate(AFTER), ms=30000)
        check('— 적던 폼은 그대로', value(page, 'name') == '나라-2' and page.evaluate(FIELDS)[:2] == ['source', 'example'])
        check('화면 오류 없음', not errors, errors)
        b.close()
    stop(server, base / 'none')

    print('[9. 원격 모드 (원격 터미널 켬)]')
    server, url, port = serve_remote(proj, config, {'remote_users': [USER], 'remote_roots': [str(roots)], 'restore_last': False, 'remote_terminal': True})
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1280, 'height': 860}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        hook(page)
        open_tab(page)
        start(page)
        pick(page, 'source', 'empty')
        expect(page, '같은 폼 — 빈 파일의 처음 값', lambda: value(page, 'start') == '2000Q1', ms=30000)
        check('— 목록에 파일 넷', all(x in page.evaluate(AFTER) for x in ('나라.equion', '연.equion', '분석/분기 자료.equion')), page.evaluate(AFTER))
        check('화면 오류 없음', not errors, errors)
        b.close()
    stop(server, base / 'none')

    print('[10. 판 1 화면 — 등록이 판 1 이거나 실제 equion 이 옛 판일 때]')
    cases = [('등록이 판 1 (equion 0.11 이어도)', EXE, 1)]
    if OLD:
        cases.append((f'등록은 판 2, 실제는 옛 equion {".".join(map(str, version_of(OLD)))}', OLD, 2))
    else:
        print('  (옛 equion 은 건너뜀 — 0.10.x 가 없다. EQUION_OLD_EXE 로 알려 주면 본다)')
    for label, exe, proto in cases:
        register(exe, proto)
        server, url, port = serve(proj, config)
        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={'width': 1280, 'height': 860})
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
            hook(page)
            open_tab(page)
            page.click('#lec-equion-new')
            expect(page, f'{label} — 예전 시작 폼 (경로 칸)', f"() => !!{CUR}?.querySelector('.eq-form [name=path]')", ms=60000)
            page.locator('#lec-equion-list .row.eq-file', has_text='나라.equion').first.click()
            expect(page, '— 파일 화면 · 머리 한 줄은 Lectern 이', lambda: 'CP' in page.evaluate(OUT) and '나라.equion' in page.inner_text('.eq-view:visible .eq-where'), ms=60000)
            check('— 화면 오류 없음', not errors, errors)
            b.close()
        stop(server, base / 'none')
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
