"""{cli} 에 Lectern 알려 주기 (D221): 설정 창 'AI 도구' 의 넣어 두는 넷 — 한눈에(지금 상태), 모두 맞추기 요청, 이름을 누르면 그 칸으로,
만들게 하는 것의 입구(다른 분류·고르기 창으로), 새 판을 처음 켤 때 한 번의 알림(토스트와 상태줄 단추 — 맞출 것이 있을 때만, 판마다 한 번).
알림은 시험용 개인 폴더(LECTERN_HOME)와 열린 폴더의 정해진 파일만 읽는다 — 쓰는 것은 설정의 ai_seen 하나."""
import json
import shutil
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

VERSION = next(line.split("'")[1] for line in (ROOT / 'lectern' / '__init__.py').read_text(encoding='utf-8').splitlines() if line.startswith('__version__'))
base = Path(tempfile.mkdtemp(prefix='lec-aiteach-'))
NOW = int(next(line.split('=')[1].split('#')[0] for line in (ROOT / 'lectern' / 'aistatus.py').read_text(encoding='utf-8').splitlines() if line.startswith('SUMMARY_NOW')))   # 작성 안내 요약의 지금 판


def project(name, claude_md=None):
    proj = base / name
    (proj / 'docs').mkdir(parents=True)
    (proj / 'docs' / 'a.md').write_text('# 글\n\n첫째 문단입니다.\n', encoding='utf-8')
    if claude_md is not None:
        (proj / 'CLAUDE.md').write_text(claude_md, encoding='utf-8')
    return proj


def config_with(name, **values):
    config = base / name
    config.mkdir()
    (config / 'config.json').write_text(json.dumps({'language': 'ko', **values}), encoding='utf-8')
    return config


def saved(config):
    try:
        return json.loads((config / 'config.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


# 넣어 둔 것: 개인 규칙은 예전 판(판 표시 없음), 이 폴더의 CLAUDE.md 는 지금 판, 글쓰기 스타일은 Lectern 의 것과 다름(켜 둠), 스킬 하나는 다름, 내 문체는 없음
home = base / 'home'
c = home / '.claude'
(c / 'rules').mkdir(parents=True)
(c / 'rules' / 'lectern.md').write_text('## 문서 (Lectern 으로 읽음)\n- 예전 요약\n', encoding='utf-8')
(c / 'output-styles').mkdir()
style = (ROOT / 'web' / 'help' / 'research-writing.md').read_text(encoding='utf-8')
(c / 'output-styles' / 'research-writing.md').write_text(style + '\n손으로 더한 줄\n', encoding='utf-8')
(c / 'settings.json').write_text(json.dumps({'outputStyle': '리서치 글쓰기'}), encoding='utf-8')
for n in ('pptx-to-lectern', 'lectern-to-pptx'):
    shutil.copytree(ROOT / 'skills' / n, c / 'skills' / n, ignore=shutil.ignore_patterns('__pycache__'))
(c / 'skills' / 'lectern-to-pptx' / 'SKILL.md').write_text('옛 판\n', encoding='utf-8')
before = {p: p.read_bytes() for p in home.rglob('*') if p.is_file()}

proj = project('보고서', f'# 규칙\n\n## 문서 (Lectern 으로 읽음)\n<!-- lectern-summary: {NOW} -->\n- 새 요약\n')
config = config_with('config', ai_seen='0.0.1')   # 지난 판에 본 것 — 이번 판은 처음 켠다

OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => [r.className.replace('ai-ov-', ''), r.querySelector('th').textContent, r.querySelector('td').textContent])"
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t.hidden ? '' : t.textContent; }"
STAI = "() => { const b = document.querySelector('#lec-st-ai'); return b.hidden ? null : { text: b.textContent.trim(), title: b.title }; }"
NAV = "() => document.querySelector('#lec-settings .set-nav button.on')?.dataset.set"
FLASH = "() => document.querySelector('#lec-settings .ai-flash')?.querySelector('b[id], h3')?.id || ''"
SEEN_RECT = """(id) => { const el = document.getElementById(id); const c = document.querySelector('#lec-set-content');
  const r = el.getBoundingClientRect(), b = c.getBoundingClientRect(); return r.top >= b.top - 2 && r.top < b.bottom - 20; }"""


def page_of(ctx, url):
    page = ctx.new_page()
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=20000)
    return page


def open_ai(page):
    if page.evaluate("() => document.querySelector('#lec-settings').hidden"):
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
    page.click('#lec-settings .set-nav button[data-set="ai"]')
    until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiov'))


def all_prompt(page):
    page.click('#lec-aiall-prompt')
    page.wait_for_timeout(250)
    return page.evaluate('() => navigator.clipboard.readText()')


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        errors = []

        print('[새 판을 처음 켤 때 — 맞출 것이 셋]')
        server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = page_of(ctx, url)
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        toast = until(page, lambda: page.evaluate(TOAST) or None, ms=8000)
        check('토스트 — 넣어 둔 것 3개', toast == 'Lectern 의 안내가 바뀌었습니다 — AI 에 넣어 둔 것 3개를 맞출 때입니다 (상태줄 단추)', toast)
        st = page.evaluate(STAI)
        check('상태줄 단추 — AI 안내 맞추기 3', st and st['text'] == 'AI 안내 맞추기 3', st)
        check('단추의 설명에 맞출 것의 이름 — 문서 규칙·글쓰기 스타일·스킬 (내 문체는 없음이라 아님)',
              st and all(f'· {n} —' in st['title'] for n in ('문서 규칙', '글쓰기 스타일', 'Lectern 스킬')) and '내 문체' not in st['title'], st and st['title'])
        check('본 판을 적는다 (ai_seen)', saved(config).get('ai_seen') == VERSION, saved(config).get('ai_seen'))

        print('[상태줄 단추 → 설정의 AI 도구, 한눈에]')
        page.click('#lec-st-ai')
        page.wait_for_selector('#lec-settings:not([hidden])')
        until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiov'))
        check('AI 도구 분류에서 열린다', page.evaluate(NAV) == 'ai', page.evaluate(NAV))
        check('단추는 숨는다', page.evaluate(STAI) is None)
        ov = page.evaluate(OV)
        check('넷의 차례 — 문서 규칙·글쓰기 스타일·내 문체·스킬', [r[1] for r in ov] == ['문서 규칙', '글쓰기 스타일', '내 문체', 'Lectern 스킬'], ov)
        check('상태 — 맞출 것·맞출 것·없음·맞출 것', [r[0] for r in ov] == ['old', 'old', 'none', 'old'], ov)
        check(f'문서 규칙 — 모든 폴더는 예전 판, 이 폴더의 CLAUDE.md 는 판 {NOW}', ov and '모든 폴더: 예전 판' in ov[0][2] and f'보고서 폴더의 CLAUDE.md: 판 {NOW}' in ov[0][2], ov and ov[0])
        check('글쓰기 스타일 — 다름과 켜진 곳', ov and '리서치 글쓰기: Lectern 의 것과 다름' in ov[1][2] and '켜진 곳: 모든 폴더 리서치 글쓰기' in ov[1][2], ov and ov[1])
        check('내 문체 — 없음, 견본으로 만든다', ov and ov[2][2].startswith('없음') and '견본' in ov[2][2], ov and ov[2])
        check('스킬 — 같음 1 · 다름 1 · 없음 3 (다섯 — D241·D254)', ov and '모든 폴더: 같음 1 · 다름 1 · 없음 3' in ov[3][2], ov and ov[3])
        check('묶음 제목과 문서 규칙 칸의 이름', [page.inner_text('#lec-aiteach-title'), page.inner_text('#lec-aiguide-title')] == ['Claude Code 에 Lectern 알려 주기', '문서 규칙 (작성 안내 요약)'])
        blocks = page.evaluate("() => [...document.querySelectorAll('#lec-settings .set-sec[data-set=ai] .opt-block')].map((x) => x.getAttribute('aria-labelledby'))")
        check('칸의 차례 — 한눈에 → 문서 규칙 → 글쓰기 스타일 → 내 문체 → 스킬', blocks == ['lec-aiov-title', 'lec-aiguide-title', 'lec-wstyle-title', 'lec-voice-title', 'lec-skills-title'], blocks)

        print('[이름을 누르면 그 칸으로]')
        page.click('#lec-aiov button[data-go="lec-skills-title"]')
        expect(page, '스킬 칸이 빛나고 보인다', lambda: page.evaluate(FLASH) == 'lec-skills-title' and page.evaluate(SEEN_RECT, 'lec-skills-title'))
        page.click('#lec-aiov button[data-go="lec-voice-title"]')
        expect(page, '내 문체 칸', lambda: page.evaluate(FLASH) == 'lec-voice-title' and page.evaluate(SEEN_RECT, 'lec-voice-title'))

        print('[모두 맞추기 요청]')
        text = all_prompt(page)
        END = '하나하나는 아래대로.'   # 머리 — 그 뒤에 (1)~(4) 의 요청 글
        body = text.split(END, 1)[1] if END in text else ''
        heads = [body.find(f'({i}) ') for i in range(1, 5)]
        check('머리 — 넷의 상태를 한 표로, 맞출 것만 차례로 묻고', text.startswith('Claude Code 에 Lectern 을 알려 둔 것을 한 번에 맞추려고 해') and '한 표로' in text and '물은 뒤 해' in text and body, text[:120])
        check('(1)~(4) 가 차례로', all(h >= 0 for h in heads) and heads == sorted(heads), heads)
        part = lambda i: body[heads[i - 1]:heads[i] if i < 4 else None]   # noqa: E731
        check('(1) 문서 규칙 — 개인 규칙 파일·작성 안내 경로·예전 요약은 새 요약으로', '~/.claude/rules/lectern.md' in part(1) and 'writing.md' in part(1) and '숫자가 작은 예전 요약' in part(1), part(1)[:160])
        check('(2) 글쓰기 스타일 — 고른 스타일 파일과 output-styles', 'research-writing.md' in part(2) and '~/.claude/output-styles/' in part(2), part(2)[:160])
        check('(3) 스킬 — 다섯 스킬과 개인 스킬 폴더', all(n in part(3) for n in ('pptx-to-lectern', 'lectern-to-pptx', 'lectern-to-docx', 'lectern-guide', 'lectern-report', '~/.claude/skills')), part(3)[:160])
        check('(4) 내 문체 — 있는지만, 만들지 않는다', '내 문체 노트' in part(4) and '여기서는 하지 마' in part(4), part(4))
        page.click('#lec-settings input[name="ai_scope_guide"][value="folder"]')
        text2 = all_prompt(page)
        one = text2.split(END, 1)[-1].split('(2) ')[0]
        check("넣을 곳을 '이 폴더만' 으로 — (1) 이 이 프로젝트의 CLAUDE.md", '이 프로젝트의 CLAUDE.md' in one and '안내 끝의 요약을' not in one, one[-200:])
        page.click('#lec-settings input[name="ai_scope_guide"][value="all"]')
        check('Lectern 은 넣어 둔 것을 쓰지 않는다', {p: p.read_bytes() for p in home.rglob('*') if p.is_file()} == before)

        print('[만들게 하는 것 — 그 자리로]')
        subs = page.evaluate("() => [...document.querySelectorAll('#lec-settings .set-sec[data-set=ai] .set-sub')].map((h) => h.textContent)")
        check('작은 제목 — Lectern 설정·알려 주기·만들게 하는 것·읽는 기록', subs == ['Lectern 설정', 'Claude Code 에 Lectern 알려 주기', '만들게 하는 것', 'Lectern 이 읽는 AI 기록'], subs)
        makes = page.evaluate("() => [...document.querySelectorAll('.ai-makes li')].map((li) => li.firstElementChild.textContent)")
        check('입구 다섯', makes == ['내 스타일', '지면 틀', '내 도해 스타일 · 내 색 조합', '새 글쓰기 스타일', 'Lectern 문서 스타일 · 슬라이드 템플릿'], makes)
        page.click('.ai-makes button[data-go="lec-layouts-title"]')
        expect(page, "지면 틀 — '인쇄·내보내기' 분류의 그 칸", lambda: page.evaluate(FLASH) == 'lec-layouts-title' and page.evaluate(NAV) == 'print')
        open_ai(page)
        page.click('.ai-makes button[data-go="lec-mystyles-title"]')
        expect(page, "내 스타일 — '보기' 분류의 그 칸", lambda: page.evaluate(FLASH) == 'lec-mystyles-title' and page.evaluate(NAV) == 'view')
        open_ai(page)
        page.click('.ai-makes button[data-go="lec-dstyle-title"]')
        expect(page, '내 도해 스타일 — 도해 스타일 칸', lambda: page.evaluate(FLASH) == 'lec-dstyle-title')
        open_ai(page)
        page.click('#lec-aimake-wstyle')
        expect(page, '새 글쓰기 스타일 — 스타일 고르기 창', lambda: page.evaluate("() => !!document.querySelector('#lec-stylepick:not([hidden])')"))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)

        print('[다른 도구 — Codex]')
        open_ai(page)
        page.click('#lec-settings input[name="ai_tool"][value="codex"]')
        until(page, lambda: page.inner_text('#lec-aiteach-title') == 'Codex 에 Lectern 알려 주기' and '확인 중…' not in page.inner_text('#lec-aiov'))
        ov = page.evaluate(OV)
        check("Codex — 글쓰기 스타일·내 문체는 '확인하지 않음'", [r[0] for r in ov] == ['none', 'tool', 'tool', 'none'], ov)
        check('Codex — 문서 규칙은 ~/.codex/AGENTS.md (없음)', ov and ov[0][2].endswith('모든 폴더: 없음'), ov and ov[0])
        text = all_prompt(page)
        check("Codex 의 모두 맞추기 — 개인 지시 파일의 Lectern 절·'내 문체' 절", text.startswith('Codex 에 Lectern 을') and '~/.codex/AGENTS.md' in text and "'내 문체' 절" in text, text[:100])
        page.click('#lec-settings input[name="ai_tool"][value="claude"]')
        page.keyboard.press('Escape')
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        page.close()
        stop(server, base / '_')   # 설정 폴더는 남긴다 — 다음에 같은 판으로 다시 켠다

        print('[같은 판을 다시 켜면 알리지 않는다]')
        server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
        page = page_of(ctx, url)
        page.wait_for_timeout(3500)
        check('토스트·단추 없음', not page.evaluate(TOAST) and page.evaluate(STAI) is None, [page.evaluate(TOAST), page.evaluate(STAI)])
        page.close()
        stop(server, config)

        print('[이 폴더의 지시 파일만 예전 판]')
        empty = base / 'home-empty'
        empty.mkdir()
        proj2 = project('메모', '# 규칙\n\n## 문서 (Lectern 으로 읽음)\n- 예전 요약\n')
        config2 = config_with('config2', ai_seen='0.0.1')
        server, url, port = serve(proj2, config2, env={'LECTERN_HOME': str(empty)})
        page = page_of(ctx, url)
        st = until(page, lambda: page.evaluate(STAI), ms=8000)
        check('하나 — 문서 규칙 (메모 폴더의 CLAUDE.md)', st and st['text'] == 'AI 안내 맞추기 1' and '메모 폴더의 CLAUDE.md: 예전 판' in st['title'], st)
        page.close()
        stop(server, config2)

        print('[넣어 둔 것이 없으면 알리지 않고 본 판만 적는다]')
        proj3 = project('빈')
        config3 = config_with('config3', ai_seen='0.0.1')
        server, url, port = serve(proj3, config3, env={'LECTERN_HOME': str(empty)})
        page = page_of(ctx, url)
        until(page, lambda: saved(config3).get('ai_seen') == VERSION, ms=8000)
        page.wait_for_timeout(600)
        check('알림 없음', not page.evaluate(TOAST) and page.evaluate(STAI) is None)
        check('본 판은 적는다', saved(config3).get('ai_seen') == VERSION, saved(config3).get('ai_seen'))
        page.close()
        stop(server, config3)

        print('[영어 화면]')
        config4 = config_with('config4', language='en')
        server, url, port = serve(proj, config4, env={'LECTERN_HOME': str(home)})
        page = page_of(ctx, url)
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        page.click('#lec-settings .set-nav button[data-set="ai"]')
        until(page, lambda: 'Checking' not in page.inner_text('#lec-aiov') and '확인 중' not in page.inner_text('#lec-aiov'))
        hangul = page.evaluate("() => [...document.querySelectorAll('#lec-aiov td, #lec-aiov th, .ai-makes li, #lec-aiteach-title, #lec-aiteach-note, .ai-overview .opt-head')].map((x) => x.textContent).filter((t) => /[가-힣]/.test(t.replace(/보고서|리서치 글쓰기/g, '')))")
        check('한눈에·입구에 한글이 남지 않는다 (폴더 이름·설정 파일의 스타일 이름 빼고)', not hangul, hangul[:3])
        check('Teach Claude Code about Lectern', page.inner_text('#lec-aiteach-title') == 'Teach Claude Code about Lectern', page.inner_text('#lec-aiteach-title'))
        page.close()
        stop(server, base)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
