"""0.135.0 사람 시나리오 — equion 을 막 설치한 분석가가 Lectern 의 사용설명서 8장 'Equion' 과 예제 가이드로 배우고, AI 도구에 Equion 스킬을 맞춘다 (D253).

1. equion 을 아직 등록하지 않았을 때: F1 — 장 번호가 바뀌었다 (8 Equion · 9 한 일 · 10 설정 · 11 참고). 8 의 첫 쪽에 '설치하고 등록하면 이 아래에' 까닭.
   옛 판의 AI 답에 남은 lectern:10.3 · lectern:7.9 는 새 자리(11.3 · 8)로 열린다.
2. equion 을 등록하면: F1 의 8 아래에 equion 이 낸 쪽 — 8.1~8.10 Lectern 에서, 8.11 따라하기(그 아래 8.11.1~4), 8.12 사용설명서. 장의 첫 쪽에 그 목록과 equion 판.
   8.2 새 파일을 읽는다 — 경로에 8 Equion, Lectern 기능을 묻는 단추는 없다. 찾기는 Equion 쪽까지.
3. 8.2 에 적힌 대로 메인 창에서 '예제로 바로 시작' — 나라.equion. 알림 '따라하기 1 열기' 는 사용설명서 창의 8.11.1 로.
   따라하기 1 의 문서 사이 링크(따라하기 2)는 창 안에서, 묶음 밖 문서(GitHub)는 기본 브라우저로. Equion 화면의 '설명서' 는 8 의 첫 쪽.
4. 예제 가이드의 16 'Equion 따라하기' — 링크(lectern:8.11.1)를 누르면 사용설명서 창이 그 쪽으로.
5. 설정 › AI 도구 — 한눈에에 'Equion 스킬' (없음), 바뀌는 파일에 ~\\.claude\\skills\\equion, 스킬 요청 글에 그 폴더. AI 도구가 맞춘 뒤(폴더 복사) '맞음'.
6. equion 을 새 판으로 올리고 스킬이 바뀌면 — 다음에 켤 때 'Equion 스킬 이 바뀌었습니다' 알림과 상태줄 'AI 안내 맞추기 1'. 같은 판으로 다시 켜면 알리지 않는다.
7. 옛 equion(0.10.1~0.11.0 — 묶음 표시 없음)이면 8 아래에 따라하기와 사용설명서만, Equion 스킬 줄은 없다 (그 판이 있을 때만 — EQUION_OLD_EXE 나 설치본).

실제 equion 을 띄운다 (EQUION_EXE → 옆 저장소 .venv → PATH 차례로 0.11.1 이상을 찾고, 없으면 건너뛴다)."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until


def version_of(exe: str) -> tuple[int, ...]:
    try:
        out = subprocess.run([exe, '--version'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout
        return tuple(int(x) for x in re.search(r'(\d+)\.(\d+)\.(\d+)', out).groups())
    except Exception:  # noqa: BLE001 — 판을 모르면 쓰지 않는다
        return ()


def find_equion() -> str | None:
    for c in (os.environ.get('EQUION_EXE'), str(ROOT.parent / 'equion' / '.venv' / 'Scripts' / 'equion.exe'), shutil.which('equion')):
        if c and Path(c).is_file() and version_of(c) >= (0, 11, 1):
            return str(Path(c).resolve())
    return None


EXE = find_equion()
if EXE is None:
    print('Equion 장의 쪽을 내는 equion(0.11.1 이상)이 없어 건너뜁니다 (EQUION_EXE 로 알려 주면 돈다)')
    report()
    raise SystemExit(0)
VER = '.'.join(map(str, version_of(EXE)))
OLD = next((c for c in (os.environ.get('EQUION_OLD_EXE'), str(Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'equion' / 'bin' / 'equion.exe'))
            if c and Path(c).is_file() and (0, 10, 1) <= version_of(c) < (0, 11, 1)), None)

base = Path(tempfile.mkdtemp(prefix='lec-scen135-'))
proj = base / 'works' / '방정식 공부'
proj.mkdir(parents=True)
(proj / '메모.md').write_text('# 메모\n\n- equion 을 설치했다\n', encoding='utf-8')
config = base / 'config'
(config / 'addons').mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'ref_windows': 'on', 'work_alerts': False}), encoding='utf-8')
home = config / 'home'
# 스킬은 설치본을 본뜬 사본에서 — 6 에서 'equion 을 올려 스킬이 바뀐' 것을 만든다
skill_src = base / 'equion-skill'
real_skill = subprocess.run([EXE, 'guide', 'skill', '--path'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout.strip()
shutil.copytree(Path(real_skill).parent if Path(real_skill).is_file() else real_skill, skill_src)   # guide skill --path 는 SKILL.md 를 알린다


def register(exe: str, version: str, skill: Path | None = None) -> None:
    data = {'name': 'equion', 'tab': 'Equion', 'exe': exe, 'version': version, 'protocol': 2 if version_of(exe) >= (0, 11, 0) else 1}
    if skill:
        data['skill'] = str(skill)
    (config / 'addons' / 'equion.json').write_text(json.dumps(data), encoding='utf-8')


def unregister() -> None:
    (config / 'addons' / 'equion.json').unlink(missing_ok=True)


CUR = "(() => { const v = window.__S?.pane?.view; return v?.classList.contains('eq-view') ? v : null; })()"
NOTICE = f"() => {{ const n = {CUR}?.querySelector('.eq-notice'); return n && !n.hidden ? n.innerText : ''; }}"
OPEN = "() => !document.querySelector('#lec-help').hidden"
TOC = "() => [...document.querySelectorAll('#lec-help-toc li.doc a')].map((a) => a.textContent.trim())"
EQ_TOC = f"() => ({TOC})().filter((x) => /^8\\.\\d/.test(x))"
DEPTH = "(t) => [...document.querySelectorAll('#lec-help-toc li.doc')].find((li) => li.textContent.trim() === t)?.className || ''"
H1 = "() => document.querySelector('#lec-help-view h1')?.textContent || ''"
VIEW = "() => document.querySelector('#lec-help-view')?.innerText || ''"
OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => [r.className.replace('ai-ov-', ''), r.querySelector('th').textContent, r.querySelector('td').textContent])"
STAI = "() => { const b = document.querySelector('#lec-st-ai'); return b.hidden ? null : { text: b.textContent.trim(), title: b.title }; }"
TOASTS = "() => [...document.querySelectorAll('#lec-toasts .toast, .lec-toast, #lec-toast')].map((t) => t.textContent).join(' | ')"
DOCS_BTN = '.eq-view:visible .eq-bar [data-act=docs]'
FILE = '나라.equion'


def hook(page):
    page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")


def load(ctx, url):
    page = ctx.new_page()
    page.on('pageerror', lambda e: errors.append(str(e)[:300]))
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
    hook(page)
    return page


def manual(ctx, page, key='F1', emit=None):
    """사용설명서 창 (따로 창 — ref_windows on). emit: 그 이벤트로 연다 ('manual-page' 등)"""
    page.locator('#lec-content').focus()
    with ctx.expect_page(timeout=20000) as info:
        if emit:
            page.evaluate('(a) => window.__emit(a[0], a[1])', emit)
        else:
            page.keyboard.press(key)
    win = info.value
    win.on('pageerror', lambda e: errors.append('설명서 창: ' + str(e)[:300]))
    win.wait_for_selector('#lec-help-toc a', timeout=60000)
    return win


def open_ai(page):
    if page.evaluate("() => document.querySelector('#lec-settings').hidden"):
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
    page.click('#lec-settings .set-nav button[data-set="ai"]')
    until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiov'), 20000)


def close_settings(page):
    page.keyboard.press('Escape')
    until(page, lambda: page.evaluate("() => document.querySelector('#lec-settings').hidden"), 5000)


errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})

        print('[1. equion 을 아직 등록하지 않았을 때 — 8 Equion 과 바뀐 장 번호]')
        page = load(ctx, url)
        win = manual(ctx, page)
        toc = win.evaluate(TOC)
        check('장 번호: 7.8 다음 8 Equion · 9 한 일 · 10 설정 · 11 참고 · 11.5 원격', all(x in toc for x in ('8 Equion', '9 한 일', '10 설정', '11 참고', '11.1 단축키', '11.5 원격에서 쓰기'))
              and toc.index('8 Equion') == toc.index('7.8 AI 에게 사용법 묻기') + 1 and not any(x.startswith(('7.9 ', '8.')) for x in toc), toc[-12:])
        win.locator('#lec-help-toc li.doc a', has_text='8 Equion').click()
        expect(win, '8 의 첫 쪽 — 등록하면 이 아래에 (까닭)', lambda: win.evaluate(H1) == 'Equion' and 'Lectern 에 등록하면 이 아래에' in win.evaluate(VIEW), lambda: win.evaluate(VIEW)[:400], ms=20000)
        check('— 설치와 등록 · 판 맞추기 절', '설치와 등록' in win.evaluate(VIEW) and '판 맞추기' in win.evaluate(VIEW))
        win.close()
        win = manual(ctx, page, emit=['manual-page', '10.3'])
        expect(win, '옛 링크 lectern:10.3 — 11.3 문제 해결로', lambda: win.evaluate(H1) == '문제 해결', lambda: win.evaluate(H1), ms=20000)
        win.close()
        win = manual(ctx, page, emit=['manual-page', '7.9'])
        expect(win, '옛 링크 lectern:7.9 — 8 Equion 으로', lambda: win.evaluate(H1) == 'Equion', lambda: win.evaluate(H1), ms=20000)
        win.close()
        page.close()

        print('[2. equion 을 등록하면 — 8 아래에 equion 이 낸 쪽]')
        register(EXE, VER, skill_src)
        page = load(ctx, url)
        win = manual(ctx, page)
        expect(win, '8.1~8.10 Lectern 에서 · 8.11 따라하기 · 8.11.1~4 · 8.12 사용설명서', lambda: len(win.evaluate(EQ_TOC)) == 16, lambda: win.evaluate(EQ_TOC), ms=60000)
        eq = win.evaluate(EQ_TOC)
        check('— 차례와 제목', eq[0] == '8.1 탭과 화면' and eq[1] == '8.2 새 파일' and eq[9] == '8.10 문제가 생겼을 때' and eq[10].startswith('8.11 따라하기')
              and eq[11].startswith('8.11.1 따라하기 1.') and eq[14].startswith('8.11.4 따라하기 4.') and eq[15].startswith('8.12 Equion 사용설명서'), eq)
        check('— 따라하기 1~4 는 한 단계 더 들여 (d2)', ' d2' in win.evaluate(DEPTH, eq[11]) and ' d1' in win.evaluate(DEPTH, eq[0]), [win.evaluate(DEPTH, eq[11]), win.evaluate(DEPTH, eq[0])])
        toc = win.evaluate(TOC)
        check('— 8 Equion 바로 아래, 9 한 일 앞', toc.index('8.1 탭과 화면') == toc.index('8 Equion') + 1 and toc.index('9 한 일') == toc.index(eq[-1]) + 1)
        win.locator('#lec-help-toc li.doc a', has_text='8 Equion').click()
        expect(win, f'8 의 첫 쪽 — equion {VER} 이 낸 쪽의 목록', lambda: f'설치한 equion {VER} 이 낸 쪽입니다' in win.evaluate(VIEW)
               and win.locator('#lec-help-view table a', has_text='8.11 따라하기').count() == 1, lambda: win.evaluate(VIEW)[:500], ms=20000)
        win.locator('#lec-help-view table a', has_text='8.2 새 파일').click()
        expect(win, '8.2 새 파일 — 목록에서 누르면', lambda: win.evaluate(H1) == '새 파일', lambda: win.evaluate(H1))
        check('— 경로: 사용설명서 › 8 Equion › 8.2 새 파일', win.inner_text('#lec-help-view .help-path').replace('\n', ' ').strip() == '사용설명서 › 8 Equion › 8.2 새 파일',
              win.inner_text('#lec-help-view .help-path'))
        check("— Lectern 기능을 묻는 단추 · 'AI 와 해 보기' 는 없다 (equion 의 쪽)", not win.is_visible('#lec-help-ask') and win.locator('#lec-help-view .help-try').count() == 0)
        check("— '예제로 바로 시작' 을 설명한다", '예제로 바로 시작' in win.evaluate(VIEW))
        win.fill('#lec-help-find', '필립스 곡선')
        expect(win, '찾기 — Equion 쪽까지 (따라하기 2)', lambda: any(x.startswith('8.11.2 따라하기 2.') for x in win.evaluate(TOC)), lambda: win.evaluate(TOC))
        win.press('#lec-help-find', 'Escape')
        win.close()

        print('[3. 8.2 대로 — 예제로 바로 시작 · 따라하기 1 · 설명서 단추]')
        page.locator('.side-tabs [data-tab="equion"]').click()
        page.click('#lec-equion-new')
        expect(page, '시작 화면에 예제로 바로 시작', lambda: page.locator('.eq-view:visible .eq-before button', has_text='예제로 바로 시작').count() == 1, ms=60000)
        page.locator('.eq-view:visible .eq-before button', has_text='예제로 바로 시작').click()
        expect(page, '나라.equion 이 생기고 열린다', lambda: (proj / FILE).is_file() and page.evaluate("() => window.__S?.pane?.eqv?.path") == FILE, ms=60000)
        expect(page, "— 알림 '따라하기 1 열기'", lambda: '따라하기 1' in page.evaluate(NOTICE), lambda: page.evaluate(NOTICE), ms=20000)
        with ctx.expect_page(timeout=20000) as info:
            page.locator('.eq-view:visible .eq-notice button', has_text='따라하기 1 열기').click()
        win = info.value
        win.on('pageerror', lambda e: errors.append('설명서 창: ' + str(e)[:300]))
        win.wait_for_selector('#lec-help-toc a', timeout=60000)
        expect(win, '사용설명서 창의 8.11.1 따라하기 1', lambda: win.evaluate(H1).startswith('따라하기 1.') and 'help=1' in win.url, lambda: [win.evaluate(H1), win.url], ms=60000)
        check('— 경로: 8 Equion › 8.11 따라하기 › 8.11.1', '8 Equion' in win.inner_text('#lec-help-view .help-path') and '8.11 따라하기' in win.inner_text('#lec-help-view .help-path'),
              win.inner_text('#lec-help-view .help-path'))
        check('— 화면에서 · 터미널에서 둘이 함께', '화면에서' in win.evaluate(VIEW) and '터미널에서' in win.evaluate(VIEW))
        win.evaluate("() => { window.__opened = []; window.open = (u) => { window.__opened.push(u); return null; }; }")
        gh = win.locator('#lec-help-view a[href^="https://github.com/samiblog/equion/blob/"]').first
        if gh.count():
            gh.click()
            opened = win.evaluate('() => window.__opened')
            check('묶음 밖 문서(GitHub)는 기본 브라우저로 — 창은 그대로', bool(opened) and opened[0].startswith('https://github.com/samiblog/equion/') and win.evaluate(H1).startswith('따라하기 1.'), opened)
        else:
            check('따라하기 1 에 묶음 밖 문서 링크가 있다', False)
        win.locator('#lec-help-view a[href="follow-02-monthly.md"]').first.click()
        expect(win, '문서 사이 링크 — 따라하기 2 (창 안에서)', lambda: win.evaluate(H1).startswith('따라하기 2.'))
        win.locator('#lec-help-view .help-foot a.prev').click()
        expect(win, '맨 아래 이전 — 따라하기 1', lambda: win.evaluate(H1).startswith('따라하기 1.'))
        win.close()
        expect(page, "Equion 화면의 '설명서' 단추", lambda: page.locator(DOCS_BTN).is_visible(), ms=20000)
        check('— 이름표가 8장을 말한다', 'Equion 장(8장)' in (page.locator(DOCS_BTN).get_attribute('title') or ''), page.locator(DOCS_BTN).get_attribute('title'))
        with ctx.expect_page(timeout=20000) as info:
            page.locator(DOCS_BTN).click()
        win = info.value
        win.wait_for_selector('#lec-help-toc a', timeout=60000)
        expect(win, '— 사용설명서 창의 8 Equion', lambda: win.evaluate(H1) == 'Equion' and 'help=1' in win.url, lambda: [win.evaluate(H1), win.url], ms=30000)
        win.close()

        print('[4. 예제 가이드 16 — lectern: 링크]')
        with ctx.expect_page(timeout=20000) as info:   # 예제 가이드 창 (따로 창 — D181)
            page.evaluate("() => window.__emit('open-sample', 'guide/16-Equion-따라하기.md')")
        gwin = info.value
        gwin.on('pageerror', lambda e: errors.append('가이드 창: ' + str(e)[:300]))
        expect(gwin, '예제 가이드 창에 Equion 따라하기 문서', lambda: gwin.evaluate("() => document.querySelector('#lec-view h1')?.textContent || ''") == 'Equion 따라하기', ms=30000)
        link = gwin.locator('#lec-view a[href="lectern:8.11.1"]')
        check('— 링크가 살아 있다 (사용설명서 쪽)', link.count() == 1 and '사용설명서 8.11.1' in (link.get_attribute('title') or ''), link.get_attribute('title') if link.count() else None)
        with ctx.expect_page(timeout=20000) as info:
            link.click()
        win = info.value
        win.wait_for_selector('#lec-help-toc a', timeout=60000)
        expect(win, '— 누르면 사용설명서 창의 8.11.1', lambda: win.evaluate(H1).startswith('따라하기 1.'), lambda: win.evaluate(H1), ms=60000)
        win.close()
        gwin.close()
        page.close()

        print('[5. 설정 › AI 도구 — Equion 스킬]')
        page = load(ctx, url)
        open_ai(page)
        ov = page.evaluate(OV)
        row = next((r for r in ov if r[1] == 'Equion 스킬'), None)
        check("한눈에 — 'Equion 스킬' 한 줄 (없음, 설치한 Equion 판)", row is not None and row[0] == 'none' and f'설치한 Equion {VER}' in row[2], ov)
        files = page.inner_text('#lec-skills-files')
        check('바뀌는 파일 — 개인 스킬 폴더의 equion (새로 만듦)', re.search(r'새로 만듦\s*\S*\.claude\\skills\\equion', files) is not None and 'Equion 스킬' in files, files)
        prompt = page.evaluate("() => import('/static/js/aisetup.js').then((m) => [m.skillsPrompt(), m.allPrompt()])")
        check('스킬 요청 글에 Equion 스킬 폴더와 넣을 곳', str(skill_src) in prompt[0] and '등록된 Equion 의 스킬' in prompt[0], prompt[0][-400:])
        check('모두 맞추기에도', 'Equion 스킬' in prompt[1] and str(skill_src) in prompt[1])
        shutil.copytree(skill_src, home / '.claude' / 'skills' / 'equion')   # AI 도구가 맞춘 것
        close_settings(page)
        open_ai(page)
        row = next((r for r in page.evaluate(OV) if r[1] == 'Equion 스킬'), None)
        check("— AI 도구가 맞춘 뒤 '맞음'", row is not None and row[0] == 'ok', row)
        expect(page, '— 켤 때 판 표시를 적었다 (Lectern 판 + equion 판)', lambda: f'equion@{VER}' in json.loads((config / 'config.json').read_text(encoding='utf-8')).get('ai_seen', ''),
               lambda: json.loads((config / 'config.json').read_text(encoding='utf-8')).get('ai_seen'), ms=10000)
        check('— 알림은 없었다 (모두 맞음)', page.evaluate(STAI) is None, page.evaluate(STAI))
        page.close()

        print('[6. equion 을 올려 스킬이 바뀌면 — 알림]')
        (skill_src / 'SKILL.md').write_text((skill_src / 'SKILL.md').read_text(encoding='utf-8') + '\n- 새 판에서 더한 줄\n', encoding='utf-8')
        register(EXE, '9.9.9', skill_src)
        page = load(ctx, url)
        expect(page, "상태줄 'AI 안내 맞추기 1'", lambda: (page.evaluate(STAI) or {}).get('text') == 'AI 안내 맞추기 1', lambda: page.evaluate(STAI), ms=20000)
        check('— 무엇인지: Equion 스킬', 'Equion 스킬' in page.evaluate(STAI)['title'] and 'Equion 스킬 이 바뀌었습니다' in page.evaluate(STAI)['title'], page.evaluate(STAI))
        check('— 알림 글', 'Equion 스킬 이 바뀌었습니다' in page.inner_text('body'), page.evaluate(TOASTS))
        page.click('#lec-st-ai')
        page.wait_for_selector('#lec-settings:not([hidden])')
        until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiov'), 20000)
        row = next((r for r in page.evaluate(OV) if r[1] == 'Equion 스킬'), None)
        check("— 단추로 설정의 AI 도구 — 'Equion 스킬' 맞출 것", row is not None and row[0] == 'old' and '9.9.9' in row[2], row)
        page.close()
        page = load(ctx, url)
        page.wait_for_timeout(3000)
        check('같은 판으로 다시 켜면 알리지 않는다', page.evaluate(STAI) is None, page.evaluate(STAI))
        page.close()

        print('[7. 옛 equion — 따라하기와 사용설명서만, 스킬 줄 없음]')
        if OLD is None:
            print('  (건너뜀 — 0.10.1~0.11.0 equion 이 없다. EQUION_OLD_EXE 로 알려 주면 본다)')
        else:
            register(OLD, '.'.join(map(str, version_of(OLD))))
            stop(server, base / 'none')   # 작업 프로세스는 Lectern 을 다시 켜야 새 등록으로 (equion 을 바꿔 설치한 뒤처럼)
            server, url, port = serve(proj, config)
            page = load(ctx, url)
            win = manual(ctx, page)
            expect(win, f'옛 equion({".".join(map(str, version_of(OLD)))}) — 8.1 따라하기 · 8.1.1~4 · 8.2 사용설명서', lambda: len(win.evaluate(EQ_TOC)) == 6, lambda: win.evaluate(EQ_TOC), ms=60000)
            eq = win.evaluate(EQ_TOC)
            check('— Lectern 에서 쪽은 없다', eq[0].startswith('8.1 따라하기') and eq[1].startswith('8.1.1 따라하기 1.') and eq[5].startswith('8.2 Equion 사용설명서'), eq)
            win.close()
            open_ai(page)
            check('— Equion 스킬 줄이 없다 (등록에 스킬 자리가 없다)', not any(r[1] == 'Equion 스킬' for r in page.evaluate(OV)), page.evaluate(OV))
            page.close()
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
report()
