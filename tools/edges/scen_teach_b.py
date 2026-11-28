"""사람 시나리오 — 새 판을 설치한 Codex 사용자, 영어 화면 (D221). 개인 지시 파일 ~/.codex/AGENTS.md 의 Lectern 절이 예전 판이고
스킬(~/.agents/skills) 하나가 다르다: 알림(영어) → 한눈에 — 글쓰기 스타일·내 문체는 'Not checked'(Codex 는 지시 파일의 절) →
모두 맞추기 요청이 Codex 의 자리를 말한다 → 설명서 7.6 영어판."""
import json
import shutil
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen-teachb-'))
proj = base / 'shipping'
(proj / 'docs').mkdir(parents=True)
(proj / 'docs' / 'outlook.md').write_text('# Shipping outlook\n\nRates fell in Q3.\n', encoding='utf-8')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'en', 'ai_tool': 'codex', 'toc_visible': False, 'ai_seen': '0.110.0'}), encoding='utf-8')
home = base / 'home'
(home / '.codex').mkdir(parents=True)
(home / '.codex' / 'AGENTS.md').write_text('# My rules\n\n## Documents (read in Lectern)\n- values only in table cells\n', encoding='utf-8')
skills = home / '.agents' / 'skills'
for n in ('pptx-to-lectern', 'lectern-to-pptx', 'lectern-to-docx'):
    shutil.copytree(ROOT / 'skills' / n, skills / n, ignore=shutil.ignore_patterns('__pycache__'))
(skills / 'lectern-to-docx' / 'SKILL.md').write_text('old\n', encoding='utf-8')

OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => [r.className.replace('ai-ov-', ''), r.querySelector('th').textContent, r.querySelector('td').textContent])"
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t.hidden ? '' : t.textContent; }"
STAI = "() => { const b = document.querySelector('#lec-st-ai'); return b.hidden ? null : { text: b.textContent.trim(), title: b.title }; }"

try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        errors = []
        server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=20000)

        print('[First start of the new version — English, Codex]')
        toast = until(page, lambda: page.evaluate(TOAST) or None, ms=8000)
        check('Toast in English — 2 things', toast == "Lectern's guides changed — 2 things kept in your AI need updating (status bar button)", toast)
        st = page.evaluate(STAI)
        check('Status bar button — Update AI guides (2)', st and st['text'] == 'Update AI guides (2)', st)
        page.click('#lec-st-ai')
        page.wait_for_selector('#lec-settings:not([hidden])')
        until(page, lambda: 'Checking' not in page.inner_text('#lec-aiov'))
        ov = page.evaluate(OV)
        check('Codex — document rules and skills to update, writing style and voice not checked', [r[0] for r in ov] == ['old', 'tool', 'tool', 'old'], ov)
        check('Names in English', [r[1] for r in ov] == ['Document rules', 'Writing style', 'My voice', 'PowerPoint and Word skills'], ov)
        check('Document rules — All folders: older version', ov and 'All folders: older version' in ov[0][2], ov and ov[0])
        check('Heading — Teach Codex about Lectern', page.inner_text('#lec-aiteach-title') == 'Teach Codex about Lectern')
        page.click('#lec-aiall-prompt')
        page.wait_for_timeout(300)
        text = page.evaluate('() => navigator.clipboard.readText()')
        check("Update-all request — Codex's personal file and skills folder", text.startswith("I want to bring everything I've taught Codex about Lectern up to date")
              and '~/.codex/AGENTS.md' in text and '~/.agents/skills' in text and "'My style' section" in text, text[:200])
        page.keyboard.press('Escape')

        print('[F1 — manual 7.6 in English]')
        page.keyboard.press('F1')
        page.wait_for_selector('#lec-help-toc a', timeout=10000)
        page.locator('#lec-help-toc li.doc a', has_text='Teaching your AI about Lectern').first.click()
        expect(page, "Manual 'Teaching your AI about Lectern'", lambda: page.evaluate("() => document.querySelector('#lec-help-scroll h1')?.textContent") == 'Teaching your AI about Lectern')
        cols = page.evaluate("() => [...document.querySelectorAll('#lec-help-scroll table')].map((t) => [...t.querySelectorAll('thead th')].map((th) => th.textContent).join('|'))")
        check('Columns — Guide · Where it is handed over · What it does', sum(1 for x in cols if x == 'Guide|Where it is handed over|What it does') >= 2, cols)
        page.keyboard.press('F1')
        check('No script errors', not errors, errors[:3])
        page.close()
        stop(server, base)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
