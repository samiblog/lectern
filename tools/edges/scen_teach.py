"""사람 시나리오 — 새 판을 설치한 연구원 (D221). 0.84 무렵에 글쓰기 스타일·스킬·Lectern 요약(판 표시 없음)을 넣어 두고 잊은 사람이
새 Lectern 을 켠다: 알림과 상태줄 단추로 무엇이 낡았는지 알고 → 한눈에서 확인하고 → 모두 맞추기 요청을 터미널에 넣고 (Claude 가 맞춘 것처럼 파일을 바꾼다)
→ 다시 연 설정 창에서 넷이 맞음 → 같은 판을 다시 켜면 조용하다. 사이에 만들게 하는 것의 입구로 지면 틀 요청을 보내고, F1 의 설명서 7.6 으로 세 갈래를 읽는다.
Lectern 은 넣어 둔 것을 쓰지 않는다 — 바꾸는 것은 시험이 Claude 대신 한다."""
import json
import shutil
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

VERSION = next(line.split("'")[1] for line in (ROOT / 'lectern' / '__init__.py').read_text(encoding='utf-8').splitlines() if line.startswith('__version__'))
base = Path(tempfile.mkdtemp(prefix='lec-scen-teach-'))
NOW = int(next(line.split('=')[1].split('#')[0] for line in (ROOT / 'lectern' / 'aistatus.py').read_text(encoding='utf-8').splitlines() if line.startswith('SUMMARY_NOW')))   # 작성 안내 요약의 지금 판
proj = base / '해운 보고서'
(proj / 'docs').mkdir(parents=True)
(proj / 'docs' / '전망.md').write_text('# 해운 시장 전망\n\n컨테이너 운임은 3분기에 내렸다.\n', encoding='utf-8')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'ai_seen': '0.84.0'}), encoding='utf-8')

home = base / 'home'
c = home / '.claude'
SUMMARY = (ROOT / 'web' / 'help' / 'writing.md').read_text(encoding='utf-8').rsplit('```markdown\n', 1)[1].split('\n```\n', 1)[0].strip('\n')
STYLE = (ROOT / 'web' / 'help' / 'research-writing.md').read_text(encoding='utf-8')
(c / 'rules').mkdir(parents=True)
(c / 'rules' / 'lectern.md').write_text('## 문서 (Lectern 으로 읽음)\n- 표의 칸에는 값만\n- 박스글은 > [!NOTE]\n', encoding='utf-8')   # 0.84 무렵의 요약 — 판 표시 없음
(c / 'rules' / '내-문체.md').write_text('# 내 문체\n\n## 지킬 것\n- 합니다체\n', encoding='utf-8')
(c / 'output-styles').mkdir()
(c / 'output-styles' / 'research-writing.md').write_text(STYLE.replace('정할 것', '결정할 것'), encoding='utf-8')   # 예전 판
for n in ('pptx-to-lectern', 'lectern-to-pptx', 'lectern-to-docx', 'lectern-guide'):
    shutil.copytree(ROOT / 'skills' / n, c / 'skills' / n, ignore=shutil.ignore_patterns('__pycache__'))
(c / 'skills' / 'lectern-to-pptx' / 'SKILL.md').write_text('옛 판\n', encoding='utf-8')
(c / 'settings.json').write_text(json.dumps({'outputStyle': '리서치 글쓰기'}), encoding='utf-8')

OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => [r.className.replace('ai-ov-', ''), r.querySelector('th').textContent, r.querySelector('td').textContent])"
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t.hidden ? '' : t.textContent; }"
STAI = "() => { const b = document.querySelector('#lec-st-ai'); return b.hidden ? null : { text: b.textContent.trim(), title: b.title }; }"
sent = []


def on_request(r):
    if r.url.endswith('/api/term/input') and r.method == 'POST':
        try:
            sent.append(json.loads(r.post_data or '{}').get('data', ''))
        except ValueError:
            sent.append(r.post_data or '')


def snapshot():
    return {str(p): p.read_bytes() for p in home.rglob('*') if p.is_file()}


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        errors = []

        print('[아침 — 새 Lectern 을 처음 켠다]')
        server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('request', on_request)
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=20000)
        before = snapshot()
        toast = until(page, lambda: page.evaluate(TOAST) or None, ms=8000)
        check('토스트 — 넣어 둔 것 3개를 맞출 때', toast and 'AI 에 넣어 둔 것 3개' in toast, toast)
        st = page.evaluate(STAI)
        check("상태줄 'AI 안내 맞추기 3' — 마우스를 올리면 문서 규칙·글쓰기 스타일·스킬", st and st['text'] == 'AI 안내 맞추기 3'
              and all(f'· {n} —' in st['title'] for n in ('문서 규칙', '글쓰기 스타일', 'Lectern 스킬')), st)
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: 'docs/전망.md' }))")
        page.wait_for_selector('#lec-view h1')
        check('알림이 있어도 문서는 평소대로', page.inner_text('#lec-view h1') == '해운 시장 전망')

        print('[상태줄 단추 → 한눈에]')
        page.click('#lec-st-ai')
        page.wait_for_selector('#lec-settings:not([hidden])')
        until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiov'))
        ov = page.evaluate(OV)
        check('넷 — 맞출 것 · 맞출 것 · 맞음 · 맞출 것', [r[0] for r in ov] == ['old', 'old', 'ok', 'old'], ov)
        check('문서 규칙 — 모든 폴더: 예전 판', ov and '모든 폴더: 예전 판' in ov[0][2], ov and ov[0])
        check('글쓰기 스타일 — 다름, 모든 폴더에서 켜 둠', ov and 'Lectern 의 것과 다름' in ov[1][2] and '켜진 곳: 모든 폴더 리서치 글쓰기' in ov[1][2], ov and ov[1])
        check('내 문체 — 있음 (지킬 것)', ov and ov[2][2].startswith('맞음 있음'), ov and ov[2])
        check('스킬 — 같음 3 · 다름 1 · 없음 1 (다섯 — 보고서 쓰기는 0.136 에 새로, D254)', ov and '같음 3 · 다름 1 · 없음 1' in ov[3][2], ov and ov[3])
        page.click('#lec-aiov button[data-go="lec-wstyle-title"]')
        expect(page, '글쓰기 스타일을 눌러 그 칸으로 — 바뀌는 파일이 바꿈', lambda: page.evaluate("() => [...document.querySelectorAll('#lec-wstyle-files li')].some((li) => li.textContent.startsWith('바꿈'))"))

        print('[모두 맞추기 — 터미널에]')
        sent.clear()
        page.click('#lec-aiall-term')
        expect(page, '설정 창이 닫히고 터미널에 요청 글 (Enter 없이)', lambda: page.evaluate("() => document.querySelector('#lec-settings').hidden") and any('한 번에 맞추려고 해' in x for x in sent), lambda: [x[:60] for x in sent])
        got = ''.join(sent)
        check('요청 글에 (1)~(4) — 개인 규칙 파일·output-styles·스킬 폴더·내 문체는 있는지만', all(x in got for x in ('(1) ', '(2) ', '(3) ', '(4) ', '~/.claude/rules/lectern.md', '~/.claude/output-styles/', '~/.claude/skills', '여기서는 하지 마')), got[:200])
        check('Enter 는 보내지 않는다', not any(x.endswith('\r') for x in sent), [x[-5:] for x in sent])
        check('Lectern 은 넣어 둔 것을 쓰지 않았다', snapshot() == before)

        print('[Claude 가 맞춘다 — 시험이 대신]')
        (c / 'rules' / 'lectern.md').write_text(SUMMARY + '\n', encoding='utf-8')
        (c / 'output-styles' / 'research-writing.md').write_text(STYLE, encoding='utf-8')
        shutil.rmtree(c / 'skills' / 'lectern-to-pptx')
        shutil.copytree(ROOT / 'skills' / 'lectern-to-pptx', c / 'skills' / 'lectern-to-pptx', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(ROOT / 'skills' / 'lectern-report', c / 'skills' / 'lectern-report', ignore=shutil.ignore_patterns('__pycache__'))   # 0.136 에 새로 (D254)
        page.click('#lec-btn-settings')   # 초점은 터미널에 있다 — 툴바의 톱니로
        page.wait_for_selector('#lec-settings:not([hidden])')
        page.click('#lec-settings .set-nav button[data-set="ai"]')
        until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiov') and page.evaluate(OV)[0][0] == 'ok', ms=8000)
        ov = page.evaluate(OV)
        check('다시 연 설정 창 — 넷 모두 맞음', [r[0] for r in ov] == ['ok', 'ok', 'ok', 'ok'], ov)
        check(f'문서 규칙 — 판 {NOW}', ov and f'모든 폴더: 판 {NOW}' in ov[0][2], ov and ov[0])
        check('상태줄 단추는 다시 나오지 않는다', page.evaluate(STAI) is None)

        print('[만들게 하는 것 — 지면 틀을 만들게]')
        page.click('.ai-makes button[data-go="lec-layouts-title"]')
        expect(page, "지면 틀 칸 ('인쇄·내보내기')", lambda: page.evaluate("() => document.querySelector('#lec-settings .set-nav button.on')?.dataset.set") == 'print')
        page.click('#lec-layouts-prompt')
        page.wait_for_timeout(400)
        req = page.evaluate('() => navigator.clipboard.readText()')
        check('지면 틀 요청 — layouts.md 를 읽고 틀 폴더에 html 하나', 'layouts.md' in req and 'html 파일 하나' in req, req[:160])
        page.keyboard.press('Escape')

        print('[F1 — 설명서 7.6]')
        page.keyboard.press('F1')
        page.wait_for_selector('#lec-help-toc a', timeout=10000)
        page.locator('#lec-help-toc li.doc a', has_text='AI 에게 알려 주는 것').first.click()
        expect(page, "설명서 'AI 에게 알려 주는 것'", lambda: page.evaluate("() => document.querySelector('#lec-help-scroll h1')?.textContent") == 'AI 에게 알려 주는 것')
        heads = page.evaluate("() => [...document.querySelectorAll('#lec-help-scroll h2')].map((h) => h.textContent)")
        check('세 갈래의 절', all(h in heads for h in ('세 갈래', '넣어 두는 것 — 설정 창 \'AI 도구\'', '만들게 하는 것', '그때 건네는 것')), heads)
        cols = page.evaluate("() => [...document.querySelectorAll('#lec-help-scroll table')].map((t) => [...t.querySelectorAll('thead th')].map((th) => th.textContent).join('|'))")
        check('갈래마다 표의 열 — 안내 파일 · 건네는 곳 · 하는 일', sum(1 for x in cols if x == '안내 파일|건네는 곳|하는 일') >= 2 and any(x.startswith('무엇|안내 파일|건네는 곳|하는 일') for x in cols), cols)
        check('흐름도가 그려진다', page.evaluate("() => !!document.querySelector('#lec-help-scroll svg')"))
        page.keyboard.press('F1')
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        page.close()
        stop(server, base / '_')

        print('[다음 날 — 같은 판을 다시 켠다]')
        server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=20000)
        page.wait_for_timeout(3500)
        check('조용하다 — 토스트·단추 없음', not page.evaluate(TOAST) and page.evaluate(STAI) is None, [page.evaluate(TOAST), page.evaluate(STAI)])
        check('본 판', json.loads((config / 'config.json').read_text(encoding='utf-8')).get('ai_seen') == VERSION)
        page.close()
        stop(server, base)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
report()
