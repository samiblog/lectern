"""0.133.0 사람 시나리오 — 처음 쓰는 분석가가 Equion 설명서를 옆에 두고 따라하기 1 을 Equion 탭에서 해 본다 (Equion 설명서 D251).
0.135.0 부터 '설명서' 는 사용설명서 창의 8장 'Equion' 을 연다 (D253 — 8.1… 은 equion 이 낸 쪽). 이야기는 같고 창만 사용설명서다.

1. 빈 프로젝트에서 Equion 탭을 연다 — 아직 파일이 없는 시작 화면에도 '설명서' 단추.
2. '설명서' — 따로 창(사용설명서 창과 같은 모양)에 Equion 설명서: 사용설명서와 따라하기, 창 이름 · equion 판. 메인 창은 Equion 화면 그대로.
3. 설명서 창에서 '국민소득 항등식' 으로 찾아 따라하기 1 을 연다 — 첫 명령(새 파일)과 소비함수 추정 명령을 읽는다.
4. 메인 창에서 읽은 대로: 예제 자료 macro_q 로 나라.equion 을 만들고 소비함수(eq_cp)를 폼으로 추정 — 폼 아래 명령 한 줄이 설명서의 명령과 같다.
   그동안 설명서 창은 열린 채 같은 쪽.
5. 설명서의 문서 사이 링크(따라하기 2)는 창 안에서, 묶음 밖 문서(예제 자료 설명 — GitHub)는 기본 브라우저로 — 창은 그대로.
6. 설명서 창에서 F1 — 창을 닫는다. 메인 창의 F1 은 여전히 Lectern 사용설명서 (창).
7. 원격 모드(원격 터미널 켬)에서는 따로 창 대신 덮어서 — Esc 로 닫으면 Equion 화면 그대로, 다시 F1 은 Lectern 사용설명서.
8. 옛 equion(0.10.0 — 설명서 요청을 모른다)이면 단추가 없다 (그 판이 있을 때만 — EQUION_OLD_EXE 나 설치본이 0.10.0 일 때).

실제 equion 을 띄운다 (tools/edges/equion.py 와 같이 찾고, 없거나 설명서를 모르는 옛 판이면 건너뛴다)."""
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


def find_equion() -> str | None:
    for c in (os.environ.get('EQUION_EXE'), shutil.which('equion'), str(ROOT.parent / 'equion' / '.venv' / 'Scripts' / 'equion.exe')):
        if c and Path(c).is_file():
            return str(Path(c).resolve())
    return None


def version_of(exe: str) -> tuple[int, ...]:
    try:
        out = subprocess.run([exe, '--version'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout
        return tuple(int(x) for x in re.search(r'(\d+)\.(\d+)\.(\d+)', out).groups())
    except Exception:  # noqa: BLE001 — 판을 모르면 옛 판으로 치지 않는다
        return ()


EXE = find_equion()
if EXE is None or version_of(EXE) < (0, 10, 1):
    print(f'설명서를 내는 equion(0.10.1 이상)이 없어 건너뜁니다 — {EXE or "없음"} (EQUION_EXE 로 알려 주면 돈다)')
    report()
    raise SystemExit(0)
OLD = next((c for c in (os.environ.get('EQUION_OLD_EXE'), str(Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'equion' / 'bin' / 'equion.exe'))
            if c and Path(c).is_file() and (0, 0, 0) < version_of(c) < (0, 10, 1)), None)

base = Path(tempfile.mkdtemp(prefix='lec-scen133-'))
roots = base / 'works'
proj = roots / '처음 과제'
proj.mkdir(parents=True)
(proj / '할 일.md').write_text('# 할 일\n\n- Equion 따라하기 1\n', encoding='utf-8')
config = base / 'config'
(config / 'addons').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'ref_windows': 'on', 'work_alerts': False}), encoding='utf-8')


def register(exe: str) -> None:
    (config / 'addons' / 'equion.json').write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': exe, 'version': 'test', 'protocol': 1}), encoding='utf-8')


register(EXE)
FILE = '나라.equion'
CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
OUT = f"() => {CUR}?.querySelector('.eq-out')?.innerText || ''"
INFO = f"() => {CUR}?.querySelector('.eq-run-info')?.textContent || ''"
OPEN = "() => !document.querySelector('#lec-help').hidden"
TOC = "() => [...document.querySelectorAll('#lec-help-toc li.doc a')].map((a) => a.textContent.trim())"
EQ_TOC = f"() => ({TOC})().filter((x) => /^8\\.\\d/.test(x))"   # Equion 장 아래 (D253)
DOCS_BTN = '.eq-view:visible .eq-bar [data-act=docs]'
USER = 'me@example.com'


def hook(page):
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")


def open_tab(page):
    tabbtn = page.locator('.side-tabs [data-tab="equion"]')
    expect(page, '사이드바에 Equion 탭', lambda: tabbtn.is_visible(), ms=20000)
    tabbtn.click()


def flat(s: str) -> str:
    return re.sub(r"[\"']", '', re.sub(r'\s+', ' ', s)).strip()


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        hook(page)

        print('[1. 빈 프로젝트의 Equion 탭 — 시작 화면에도 설명서]')
        open_tab(page)
        page.click('#lec-equion-new')
        expect(page, '시작 화면 (새 파일 폼)', f"() => !!{CUR}?.querySelector('.eq-form [name=path]')", ms=60000)
        expect(page, "시작 화면에 '설명서' 단추", lambda: page.locator(DOCS_BTN).is_visible(), ms=60000)
        check('— 맡기기 단추와 나란히', page.locator('.eq-view:visible .eq-bar [data-act=ai]').is_visible())

        print('[2. 설명서 — 따로 창]')
        with ctx.expect_page(timeout=20000) as info:
            page.locator(DOCS_BTN).click()
        win = info.value
        win.on('pageerror', lambda e: errors.append('설명서 창: ' + str(e)[:300]))
        win.wait_for_selector('#lec-help-toc a', timeout=60000)
        check('사용설명서 창 (help=1 — 0.135 부터 Equion 장으로, D253)', 'help=1' in win.url and win.evaluate(OPEN), win.url)
        expect(win, '— 8 Equion 이 열린다', lambda: win.inner_text('#lec-help-view h1') == 'Equion', lambda: win.inner_text('#lec-help-view h1'), ms=30000)
        expect(win, '— 그 아래에 equion 이 낸 쪽 (따라하기 1~4 는 8.11.1~)', lambda: any(x.startswith('8.11.1 따라하기 1.') for x in win.evaluate(EQ_TOC))
               and any(x.startswith('8.11.4 따라하기 4.') for x in win.evaluate(EQ_TOC)), lambda: win.evaluate(EQ_TOC), ms=60000)
        expect(win, '— equion 판이 보인다 (장의 첫 쪽)', lambda: re.search(r'설치한 equion 0\.\d+\.\d+ 이 낸 쪽', win.inner_text('#lec-help-view')),
               lambda: win.inner_text('#lec-help-view')[:300])
        check('메인 창은 Equion 시작 화면 그대로 (설명서를 덮지 않는다)', not page.evaluate(OPEN) and page.evaluate(f"() => !!{CUR}"))

        print("[3. '국민소득 항등식' 으로 찾아 따라하기 1]")
        n_all = len(win.evaluate(TOC))
        win.fill('#lec-help-find', '국민소득 항등식')
        expect(win, '찾기 — 낱말이 모두 든 문서만 (따라하기 1 이 있고, 2 · 4 는 없다)', lambda: any(x.startswith('8.11.1 따라하기 1.') for x in win.evaluate(TOC))
               and not any(x.startswith(('8.11.2 따라하기 2.', '8.11.4 따라하기 4.')) for x in win.evaluate(TOC)), lambda: win.evaluate(TOC))
        win.press('#lec-help-find', 'Escape')
        expect(win, '— Esc 로 지우면 모두', lambda: len(win.evaluate(TOC)) == n_all)
        win.locator('#lec-help-toc li.doc a', has_text='따라하기 1.').click()
        expect(win, '따라하기 1 이 열림', lambda: win.inner_text('#lec-help-view h1').startswith('따라하기 1.'))
        text = win.inner_text('#lec-help-view')
        new_cmd = re.search(r'equion new 나라\.equion --example (\w+)', text)
        est = re.search(r'equion 나라\.equion est eq_cp "([^"]+)"', text)
        check('— 첫 명령(새 파일, 예제 자료)과 소비함수 추정 명령이 보인다', bool(new_cmd and est), text[:300])

        print('[4. 메인 창에서 읽은 대로 — 새 파일 · 소비함수 추정]')
        view = page.locator('.eq-view:visible')
        view.locator('[name=path]').fill(FILE)
        view.locator('[name=title]').fill('가상 나라 분기 모형')
        expect(page, '예제 자료 고르기에 macro_q', f"() => [...({CUR}?.querySelectorAll('[name=example] option') || [])].some((o) => o.value === 'macro_q')", ms=60000)
        view.locator('[name=example]').select_option(new_cmd[1] if new_cmd else 'macro_q')
        view.locator('.eq-form [type=submit]').click()
        expect(page, '파일이 생김', lambda: (proj / FILE).is_file(), ms=60000)
        expect(page, '만든 파일의 화면으로', f"() => window.__S?.pane?.eqv?.path === '{FILE}'", ms=30000)
        expect(page, '— 파일 화면에도 설명서 단추', lambda: page.locator(DOCS_BTN).is_visible(), ms=20000)
        page.locator('.eq-view:visible .eq-group[data-group="추정"]').click()
        menu_click(page, '식 추정')
        expect(page, '추정 폼', f"() => !!{CUR}?.querySelector('.eq-form [name=\"a:spec\"]')")
        page.fill('.eq-view:visible [name="a:name"]', 'eq_cp')
        page.fill('.eq-view:visible [name="a:spec"]', est[1] if est else 'dlog(CP) c dlog(Y) dlog(CP(-1))')
        page.locator('.eq-view:visible .eq-form [type=submit]').click()
        expect(page, '고쳤다고', lambda: '고쳤습니다' in page.evaluate(INFO), lambda: page.evaluate(INFO), ms=90000)
        expect(page, '추정 결과 표', lambda: 'dlog(Y)' in page.evaluate(OUT) and page.evaluate(f"() => !!{CUR}?.querySelector('.eq-out table')"), ms=20000)
        cmd = page.evaluate(f"() => {CUR}?.querySelector('.eq-cmd')?.innerText || ''")
        check('폼 아래 명령 한 줄이 설명서의 명령과 같다 (따옴표만 다름)', bool(est) and flat(f'equion {FILE} est eq_cp "{est[1]}"') in flat(cmd), [cmd, est and est[0]])
        check('그동안 설명서 창은 열린 채 따라하기 1', not win.is_closed() and win.inner_text('#lec-help-view h1').startswith('따라하기 1.'))

        print('[5. 문서 사이 링크 · 묶음 밖 문서]')
        win.evaluate("() => { window.__opened = []; window.open = (u) => { window.__opened.push(u); return null; }; }")
        gh = win.locator('#lec-help-view a[href^="https://github.com/samiblog/equion/blob/"]').first
        check('묶음 밖 문서는 GitHub 의 같은 판 주소', gh.count() == 1 and '/docs/' in (gh.get_attribute('href') or ''), gh.get_attribute('href') if gh.count() else None)
        gh.click()
        opened = win.evaluate('() => window.__opened')
        check('— 누르면 기본 브라우저로 (창은 그대로 설명서)', bool(opened) and opened[0].startswith('https://github.com/samiblog/equion/') and win.evaluate(OPEN)
              and win.inner_text('#lec-help-view h1').startswith('따라하기 1.'), opened)
        win.locator('#lec-help-view a[href="follow-02-monthly.md"]').first.click()
        expect(win, '따라하기 2 로 (창 안에서)', lambda: win.inner_text('#lec-help-view h1').startswith('따라하기 2.'))
        win.locator('#lec-help-view .help-foot a.prev').click()
        expect(win, '맨 아래 이전 — 따라하기 1', lambda: win.inner_text('#lec-help-view h1').startswith('따라하기 1.'))

        print('[6. F1]')
        win.locator('#lec-help-scroll').focus()
        try:
            win.keyboard.press('F1')
        except Exception:   # 키를 떼기 전에 창이 닫힌다 — 닫힌 것이 맞는 동작
            pass
        check('설명서 창에서 F1 — 창을 닫는다', until(page, lambda: win.is_closed(), 5000))
        page.locator('#lec-content').focus()
        with ctx.expect_page(timeout=20000) as info:
            page.keyboard.press('F1')
        lw = info.value
        lw.wait_for_selector('#lec-help-toc a', timeout=30000)
        check('메인 창의 F1 은 Lectern 사용설명서 (help=1)', 'help=1' in lw.url and lw.inner_text('#lec-help-name') == '사용설명서'
              and lw.evaluate(TOC)[0].startswith('1 '), [lw.url, lw.evaluate(TOC)[:2]])
        lw.close()
        check('화면 오류 없음', not errors, errors)
        b.close()
    stop(server, base / 'none')

    print('[7. 원격 모드 (원격 터미널 켬) — 덮어서]')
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
        expect(page, '파일 목록에 나라.equion', lambda: page.locator('#lec-equion-list .row.eq-file').count() == 1, ms=60000)
        page.locator('#lec-equion-list .row.eq-file').click()
        expect(page, '파일 화면에 설명서 단추', lambda: page.locator(DOCS_BTN).is_visible(), ms=60000)
        pages0 = len(ctx.pages)
        page.locator(DOCS_BTN).click()
        expect(page, '— 새 창 없이 덮어서 사용설명서의 Equion 장', lambda: page.evaluate(OPEN) and page.inner_text('#lec-help-view h1') == 'Equion'
               and any(x.startswith('8.11.4 따라하기 4.') for x in page.evaluate(EQ_TOC)),
               lambda: [page.evaluate(OPEN), page.inner_text('#lec-help-name'), page.evaluate(EQ_TOC)], ms=60000)
        check('— 새 창은 열리지 않음', len(ctx.pages) == pages0, len(ctx.pages))
        page.locator('#lec-help-toc li.doc a', has_text='따라하기 4.').click()
        expect(page, '— 따라하기 4 (Claude 와 대화하며)', lambda: page.inner_text('#lec-help-view h1').startswith('따라하기 4.'))
        page.locator('#lec-help-scroll').focus()
        page.keyboard.press('Escape')
        expect(page, 'Esc — 닫으면 Equion 화면 그대로', lambda: not page.evaluate(OPEN) and page.evaluate(f"() => window.__S?.pane?.eqv?.path === '{FILE}'"))
        page.locator('#lec-content').focus()
        page.keyboard.press('F1')
        expect(page, '다시 F1 — Lectern 사용설명서 (덮어서 — 읽던 곳에서)', lambda: page.evaluate(OPEN) and page.inner_text('#lec-help-name') == '사용설명서'
               and (page.evaluate(TOC) or [''])[0].startswith('1 '), lambda: [page.inner_text('#lec-help-name'), page.evaluate(TOC)[:2]], ms=20000)
        check('화면 오류 없음', not errors, errors)
        b.close()
    stop(server, base / 'none')

    print('[8. 옛 equion — 설명서 단추가 없다]')
    if OLD is None:
        print('  (건너뜀 — 0.10.0 equion 이 없다. EQUION_OLD_EXE 로 알려 주면 본다)')
    else:
        register(OLD)
        server, url, port = serve(proj, config)
        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={'width': 1280, 'height': 860})
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
            hook(page)
            open_tab(page)
            expect(page, '파일 목록', lambda: page.locator('#lec-equion-list .row.eq-file').count() == 1, ms=60000)
            page.locator('#lec-equion-list .row.eq-file').click()
            expect(page, '파일 화면 (개요)', lambda: 'CP' in page.evaluate(OUT), ms=60000)
            check(f'옛 equion({".".join(map(str, version_of(OLD)))}) — 설명서 단추가 없다', not page.locator(DOCS_BTN).is_visible())
            check('— 맡기기 단추는 그대로', page.locator('.eq-view:visible .eq-bar [data-act=ai]').is_visible())
            b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
