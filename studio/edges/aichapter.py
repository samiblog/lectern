"""설명서의 분석 장(11장)과 AI 도구의 equion 스킬 (S2 · 옛 D253) — 장의 쪽은 equion 이 내고, 스킬은 함께 든(여기서는 등록된) equion 의 것이다."""
import json
import re
import shutil
import subprocess
import traceback
from pathlib import Path

from kit import EXE, SPACE, eq, load, make, open_file, version_of
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

VER = '.'.join(map(str, version_of(EXE)))
base, proj, config = make('lec-stmanual-', '방정식 공부', {'ref_windows': 'on', 'work_alerts': False}, register=False)
(proj / '메모.md').write_text('# 메모\n\n글\n', encoding='utf-8')
home = config / 'home'
skill_src = base / 'equion-skill'   # 스킬은 사본에서 — 4 에서 'equion 을 올려 스킬이 바뀐' 것을 만든다
real = Path(subprocess.run([EXE, 'guide', 'skill', '--path'], capture_output=True, text=True, encoding='utf-8', timeout=60).stdout.strip())
shutil.copytree(real.parent if real.is_file() else real, skill_src)
REG = config / 'addons' / 'equion.json'


def register(version: str) -> None:
    REG.write_text(json.dumps({'name': 'equion', 'tab': 'Equion', 'exe': EXE, 'version': version, 'protocol': 2, 'skill': str(skill_src)}), encoding='utf-8')


TOC = "() => [...document.querySelectorAll('#lec-help-toc li.doc a')].map((a) => a.textContent.trim())"
H1 = "() => document.querySelector('#lec-help-view h1')?.textContent || ''"
VIEW = "() => document.querySelector('#lec-help-view')?.innerText || ''"
OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => [r.className.replace('ai-ov-', ''), r.querySelector('th').textContent, r.querySelector('td').textContent])"
STAI = "() => { const b = document.querySelector('#lec-st-ai'); return b.hidden ? null : { text: b.textContent.trim(), title: b.title }; }"
errors = []


def manual(ctx, act):
    with ctx.expect_page(timeout=20000) as info:
        act()
    win = info.value
    win.on('pageerror', lambda e: errors.append('설명서 창: ' + str(e)[:300]))
    win.wait_for_selector('#lec-help-toc a', timeout=60000)
    return win


def ai_rows(page):
    if page.evaluate("() => document.querySelector('#lec-settings').hidden"):
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
    page.click('#lec-settings .set-nav button[data-set="ai"]')
    until(page, lambda: page.evaluate(OV) and '확인 중…' not in page.inner_text('#lec-aiov'), 20000)
    return next((r for r in page.evaluate(OV) if 'equion' in r[1].lower()), None)


server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900})

        print('[1. equion 이 없을 때 — 분석 공간은 까닭을, 설명서는 첫 쪽만]')
        page = load(ctx, url, errors, analysis=False)
        page.locator('#lec-content').focus()
        page.keyboard.press('F9')
        check('분석 공간에 까닭', until(page, "() => document.querySelector('.st-windows').innerText.includes('equion') || document.querySelector('.st-files-info').textContent.includes('equion')", 20000), page.inner_text('#lec-space')[:300])
        page.keyboard.press('F9')
        win = manual(ctx, lambda: page.keyboard.press('F1'))
        toc = win.evaluate(TOC)
        check('차례 끝에 11 분석 — 10장까지는 그대로', toc[-1] == '11 분석' and any(x.startswith('10.') for x in toc) and any(x.startswith('8 ') for x in toc), toc[-6:])
        win.locator('#lec-help-toc li.doc a', has_text='11 분석').click()
        expect(win, '— 첫 쪽: 분석 공간과 명령 줄 · 쪽이 없는 까닭', lambda: win.evaluate(H1) == '분석' and '명령 줄' in win.evaluate(VIEW), lambda: win.evaluate(VIEW)[:300], ms=20000)
        win.close()
        page.close()
        stop(server, base / 'none')

        print('[2. equion 이 있으면 — 11 아래에 그 판이 낸 쪽]')
        register(VER)
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors)
        win = manual(ctx, lambda: page.click('.st-top [data-act=docs]'))
        expect(win, "'설명서' 단추 — 분석 장의 첫 쪽", lambda: win.evaluate(H1) == '분석', lambda: win.evaluate(H1), ms=30000)
        CH = lambda: [x for x in win.evaluate(TOC) if re.match(r'11\.\d', x)]
        expect(win, '11.1~11.10 화면에서 · 11.11 따라하기와 그 아래 넷 · 11.12 사용설명서', lambda: len(CH()) == 16, CH, ms=60000)
        rows = CH()
        check('— 차례와 번호', rows[0].startswith('11.1 ') and rows[10].startswith('11.11 따라하기') and rows[11].startswith('11.11.1 따라하기 1.') and rows[15].startswith('11.12 '), rows)
        expect(win, f'— 첫 쪽에 equion {VER} 이 낸 쪽의 목록', lambda: f'equion {VER} 이 낸 쪽입니다' in win.evaluate(VIEW), lambda: win.evaluate(VIEW)[-400:], ms=20000)
        win.locator('#lec-help-toc li.doc a', has_text='11.2 ').first.click()
        expect(win, '쪽을 누르면 — 경로에 11 분석', lambda: '11 분석' in win.inner_text('#lec-help-view .help-path'), lambda: win.inner_text('#lec-help-view .help-path'))
        if version_of(EXE) < (0, 13, 0):
            check('— Studio 가 나오기 전의 글이면 그렇다고 알린다', 'Studio 가 나오기 전의 화면' in win.evaluate(VIEW) and win.locator('#lec-help-view a', has_text='분석').count() > 0, win.evaluate(VIEW)[:300])
        win.fill('#lec-help-find', '필립스 곡선')
        expect(win, '찾기 — equion 이 낸 쪽까지', lambda: any('따라하기 2.' in x for x in win.evaluate(TOC)), lambda: win.evaluate(TOC))
        win.press('#lec-help-find', 'Escape')
        win.locator('#lec-help-toc li.doc a', has_text='11.11.1 ').click()
        expect(win, '따라하기 1', lambda: win.evaluate(H1).startswith('따라하기 1.'), ms=20000)
        win.locator('#lec-help-view a[href="follow-02-monthly.md"]').first.click()
        expect(win, '— 문서 사이 링크', lambda: win.evaluate(H1).startswith('따라하기 2.'))
        win.evaluate("() => { window.__opened = []; window.open = (u) => { window.__opened.push(u); return null; }; }")
        gh = win.locator('#lec-help-view a[href^="https://github.com/samiblog/equion/blob/"]').first
        if gh.count():
            gh.click()
            check('— 묶음 밖 문서(GitHub)는 기본 브라우저로', win.evaluate('() => window.__opened')[:1] and win.evaluate(H1).startswith('따라하기 2.'), win.evaluate('() => window.__opened'))
        win.close()

        print('[3. 설정 › AI 도구 — equion 스킬]')
        row = ai_rows(page)
        check('한눈에 — equion 스킬 한 줄 (없음, 그 판)', row is not None and row[0] == 'none' and VER in row[2], row or page.evaluate(OV))
        files = page.inner_text('#lec-skills-files')
        check('바뀌는 파일 — 개인 스킬 폴더의 equion', re.search(r'\.claude\\skills\\equion', files) is not None, files)
        prompt = page.evaluate("() => import('/static/js/aisetup.js').then((m) => [m.skillsPrompt(), m.allPrompt()])")
        check('스킬 요청 글과 모두 맞추기에 그 스킬 폴더', str(skill_src) in prompt[0] and str(skill_src) in prompt[1], prompt[0][-400:])
        shutil.copytree(skill_src, home / '.claude' / 'skills' / 'equion')   # AI 도구가 맞춘 것
        page.keyboard.press('Escape')
        until(page, "() => document.querySelector('#lec-settings').hidden", 5000)
        row = ai_rows(page)
        check("— AI 도구가 맞춘 뒤 '맞음'", row is not None and row[0] == 'ok', row)
        expect(page, '— 켤 때 본 판을 적었다', lambda: f'equion@{VER}' in json.loads((config / 'config.json').read_text(encoding='utf-8')).get('ai_seen', ''),
               lambda: json.loads((config / 'config.json').read_text(encoding='utf-8')).get('ai_seen'), ms=10000)
        page.close()
        stop(server, base / 'none')

        print('[4. 판을 올려 스킬이 바뀌면 — 알림]')
        (skill_src / 'SKILL.md').write_text((skill_src / 'SKILL.md').read_text(encoding='utf-8') + '\n- 새 판에서 더한 줄\n', encoding='utf-8')
        register('9.9.9')
        server, url, port = serve(proj, config)
        page = load(ctx, url, errors, analysis=False)
        expect(page, "상태줄 'AI 안내 맞추기 1'", lambda: (page.evaluate(STAI) or {}).get('text') == 'AI 안내 맞추기 1', lambda: page.evaluate(STAI), ms=20000)
        check('— 무엇인지: equion 스킬', 'equion' in page.evaluate(STAI)['title'].lower(), page.evaluate(STAI))
        page.click('#lec-st-ai')
        page.wait_for_selector('#lec-settings:not([hidden])')
        row = ai_rows(page)
        check('— 단추로 설정의 AI 도구, 맞출 것', row is not None and row[0] == 'old', row)
        page.close()
        b.close()
except Exception:
    fails.append('예외')
    traceback.print_exc()
finally:
    if server:
        stop(server, base)
check('화면 오류 없음', not errors, errors[:5])
report()
