"""사람 시나리오 — 보고서를 쓰는 연구원의 하루 (D254, 0.136). 0.135 까지 스킬 넷과 판 6 의 요약을 넣어 두었고, 분석 폴더의 지시 파일은
Claude Code 의 /init 이 만든 코드 저장소용 틀 그대로다. 그 폴더의 보고서가 설계 문서처럼 나와서 새 판을 켠다.

1. 새 판을 켠다 — 상태줄의 'AI 안내 맞추기' 가 문서 규칙(예전 판)과 스킬(보고서 쓰기가 없음)을 알린다.
2. 설정 창 AI 도구 — 한눈에서 둘이 맞출 것, 스킬 칸의 바뀌는 파일에 lectern-report 가 새로 만듦, 요청 글이 스킬 다섯을 말한다.
3. 문서 규칙을 '이 폴더만' 으로 — 요청 글이 '이 폴더의 글' 절(읽는 사람·글 종류·말투·문체 견본)을 맨 앞에 두게 하고,
   /init 틀이면 바꿀지 묻게, 폴더의 글을 누가 썼는지 짐작하지 않게 한다. 개인 요약이 예전 판이라는 것도 새 판의 까닭으로 말한다.
4. 모두 맞추기를 터미널에 (Enter 없이) — Lectern 은 넣어 둔 것을 쓰지 않는다.
5. Claude 가 맞춘다 (시험이 대신) — 요약 7·보고서 쓰기 스킬·이 폴더의 글 절. 다시 연 설정 창에서 모두 맞음, 판 7.
6. 보고서를 쓴다 (시험이 AI 대신) — 설계도 꼴 초안을 스킬의 글버릇 셈으로 세면 개발자 글버릇이 나오고, 고친 글은 0.
   Lectern 에서 두 글을 연다 — 고친 글은 표·캡션·자료 줄이 그대로 보이고, 부록의 코드 이야기는 부록에만.
7. 원문 보기 — 설치한 보고서 쓰기 스킬의 SKILL.md 와 셈 스크립트를 원문으로 본다 (읽기만).
8. F1 — 설명서 7.3 '보고서 쓰기 스킬' 절, 표의 링크로 그 절에 간다. 7.4 의 '내 문체를 계속 배우게 하기'.
9. 영어 화면으로 다시 켠다 — 한 폴더 요청 글이 'Writing in this folder' 와 style samples, 스킬 요청이 다섯.
10. 다음 날 같은 판 — 조용하다."""
import json
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import ROOT, check, expect, fails, report, serve, stop, until

VERSION = next(line.split("'")[1] for line in (ROOT / 'lectern' / '__init__.py').read_text(encoding='utf-8').splitlines() if line.startswith('__version__'))
NOW = int(next(line.split('=')[1].split('#')[0] for line in (ROOT / 'lectern' / 'aistatus.py').read_text(encoding='utf-8').splitlines() if line.startswith('SUMMARY_NOW')))
HABITS = ROOT / 'skills' / 'lectern-report' / 'scripts' / 'habits.py'
base = Path(tempfile.mkdtemp(prefix='lec-scen136-'))
proj = base / '변동성 분석'
(proj / 'reports').mkdir(parents=True)
(proj / 'src').mkdir()
(proj / 'src' / 'measure.py').write_text('print(1)\n', encoding='utf-8')
INIT = ('# CLAUDE.md\n\nThis file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.\n\n'
        '## Commands\n\n- `python src/measure.py`\n\n## Architecture\n\n- `src/` holds the measurement code.\n')
(proj / 'CLAUDE.md').write_text(INIT, encoding='utf-8')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'ai_seen': '0.134.0'}), encoding='utf-8')
home = base / 'home'
c = home / '.claude'
SUMMARY = (ROOT / 'web' / 'help' / 'writing.md').read_text(encoding='utf-8').rsplit('```markdown\n', 1)[1].split('\n```\n', 1)[0].strip('\n')
OLD6 = SUMMARY.replace(f'<!-- lectern-summary: {NOW} -->', '<!-- lectern-summary: 6 -->')
STYLE = (ROOT / 'web' / 'help' / 'research-writing.md').read_text(encoding='utf-8')
(c / 'rules').mkdir(parents=True)
(c / 'rules' / 'lectern.md').write_text(OLD6 + '\n', encoding='utf-8')
(c / 'rules' / '내-문체.md').write_text('# 내 문체\n\n## 지킬 것\n- 의견서는 합니다체\n', encoding='utf-8')
(c / 'output-styles').mkdir()
(c / 'output-styles' / 'research-writing.md').write_text(STYLE, encoding='utf-8')
for n in ('pptx-to-lectern', 'lectern-to-pptx', 'lectern-to-docx', 'lectern-guide'):   # 0.135 까지의 넷
    shutil.copytree(ROOT / 'skills' / n, c / 'skills' / n, ignore=shutil.ignore_patterns('__pycache__'))
(c / 'settings.json').write_text(json.dumps({'outputStyle': '리서치 글쓰기'}), encoding='utf-8')

OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => [r.className.replace('ai-ov-', ''), r.querySelector('th').textContent, r.querySelector('td').textContent])"
STAI = "() => { const b = document.querySelector('#lec-st-ai'); return b.hidden ? null : { text: b.textContent.trim(), title: b.title }; }"
TOAST = "() => { const t = document.querySelector('#lec-toast'); return t.hidden ? '' : t.textContent; }"
ROWS = "(id) => [...document.querySelectorAll(id + ' li')].map((li) => [li.querySelector('.ai-act').textContent, li.querySelector('.ai-path').textContent, li.querySelector('small')?.textContent || ''])"
sent = []

DRAFT = """# 변동성 측정 결과

결과를 정리한다.

## 분석 설정
- **대상**: 원/달러 환율 일별 수익률
- **방법**: 수익률 → EWMA → 국면 구분
- **코드**: `src/measure.py`

확인한 결과 변동성이 커졌다.

## 결과
- 2025/2026 비교 ✅
"""
FIXED = """# 원/달러 환율 변동성은 올해 들어 두 배가 되었다

올해 원/달러 환율의 하루 변동 폭은 지난해의 두 배다. 수출 대금의 환전 시점을 나누는 지금의 방식을 넓혀야 한다.

## 변동성은 3월 이후 높은 국면에 머문다

지난해 하루 변동 폭은 평균 0.4%였고 올해는 0.8%다. 높은 국면은 3월에 시작해 여섯 달째 이어지고 있다. 지난 10년 동안 높은 국면이 넉 달을 넘긴 해는 두 번뿐이었다.

표 1. 하루 변동 폭

| 연도 | 평균 (%) | 높은 국면 (달) |
|---|---:|---:|
| 2025 | 0.4 | 1 |
| 2026 | 0.8 | 6 |

자료: 한국은행 경제통계시스템 (2026)

## 부록: 재현 정보

측정 코드는 `src/measure.py` 에 있다.
"""


def on_request(r):
    if r.url.endswith('/api/term/input') and r.method == 'POST':
        try:
            sent.append(json.loads(r.post_data or '{}').get('data', ''))
        except ValueError:
            sent.append(r.post_data or '')


def snapshot():
    return {str(p): p.read_bytes() for p in home.rglob('*') if p.is_file()}


def habits(path: Path) -> dict:
    r = subprocess.run([sys.executable, '-I', str(HABITS), str(path), '--kind', 'narrative'], capture_output=True, text=True, encoding='utf-8', timeout=60)
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {'error': r.stderr}


def open_ai_settings(page):
    page.click('#lec-btn-settings')
    page.wait_for_selector('#lec-settings:not([hidden])')
    page.click('#lec-settings .set-nav button[data-set="ai"]')
    until(page, lambda: '확인 중…' not in page.inner_text('#lec-aiov') and 'Checking…' not in page.inner_text('#lec-aiov'), ms=8000)


def copied(page, button):
    page.click(button)
    page.wait_for_timeout(300)
    return page.evaluate('() => navigator.clipboard.readText()')


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        errors = []

        print('[1. 새 판을 켠다]')
        server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('request', on_request)
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=20000)
        before = snapshot()
        st = until(page, lambda: page.evaluate(STAI), ms=8000)
        check("상태줄 'AI 안내 맞추기 2' — 문서 규칙과 스킬", st and st['text'] == 'AI 안내 맞추기 2' and '문서 규칙' in st['title'] and 'Lectern 스킬' in st['title'], st)

        print('[2. 설정 창 — 한눈에와 스킬 칸]')
        open_ai_settings(page)
        ov = page.evaluate(OV)
        check('한눈에 — 문서 규칙 맞출 것(판 6), 스킬 맞출 것(없음 1)', ov[0][0] == 'old' and '예전 판' in ov[0][2] and ov[3][0] == 'old' and '같음 4 · 없음 1' in ov[3][2], ov)
        check('글쓰기 스타일·내 문체는 맞음', ov[1][0] == 'ok' and ov[2][0] == 'ok', ov)
        sk = page.evaluate(ROWS, '#lec-skills-files')
        rep = [r for r in sk if r[1].endswith('lectern-report')]
        check('바뀌는 파일 — lectern-report 를 새로 만듦, 나머지 넷은 그대로', len(sk) == 5 and rep and rep[0][0] == '새로 만듦' and sum(r[0] == '그대로' for r in sk) == 4, sk)
        s = copied(page, '#lec-skills-prompt')
        check('스킬 요청 — 다섯, 보고서 쓰기 포함, 없는 것과 다른 것만', '스킬 다섯 개' in s and 'lectern-report(보고서 쓰기)' in s and '없는 것과 다른 것만' in s, s[:200])

        print('[3. 문서 규칙 — 이 폴더만]')
        page.check('#lec-settings input[name="ai_scope_guide"][value="folder"]')
        until(page, lambda: page.evaluate(ROWS, '#lec-aiguide-files') and page.evaluate(ROWS, '#lec-aiguide-files')[0][0] == '바꿈', ms=4000)
        g = copied(page, '#lec-aiguide-prompt')
        check("요청 — 맨 앞에 '이 폴더의 글' 절, 글 종류·말투·문체 견본", "맨 앞에 '이 폴더의 글' 절" in g and '글 종류' in g and "'문체 견본'" in g, g[:300])
        check('요청 — 누가 썼는지 짐작하지 않고 묻는다', '짐작하지 마' in g and '모르면 나에게 물어보고' in g, g)
        check('요청 — /init 같은 코드 저장소용 틀이면 바꿀지 묻는다', '/init' in g and '바꿀지 물어봐' in g, g)
        check('요청 — 개인 요약이 예전 판, 새 판의 까닭(보고서 글이 형식보다 먼저)', '예전 판' in g and '보고서 글이 형식보다 먼저' in g, g)
        check('지시 파일은 그대로 — 요청 글은 묻고 쓰게 할 뿐', (proj / 'CLAUDE.md').read_text(encoding='utf-8') == INIT)

        print('[4. 모두 맞추기를 터미널에]')
        sent.clear()
        page.click('#lec-aiall-term')
        expect(page, '터미널에 요청 글 (Enter 없이)', lambda: any('한 번에 맞추려고 해' in x for x in sent), ms=15000)
        got = ''.join(sent)
        check('(3) 스킬에 lectern-report', 'lectern-report' in got, got[-300:])
        check('Enter 는 보내지 않는다', not any(x.endswith('\r') for x in sent), [x[-5:] for x in sent])
        check('Lectern 은 넣어 둔 것을 쓰지 않았다', snapshot() == before)

        print('[5. Claude 가 맞춘다 — 시험이 대신]')
        (c / 'rules' / 'lectern.md').write_text(SUMMARY + '\n', encoding='utf-8')
        shutil.copytree(ROOT / 'skills' / 'lectern-report', c / 'skills' / 'lectern-report', ignore=shutil.ignore_patterns('__pycache__'))
        (proj / 'CLAUDE.md').write_text('# 변동성 분석\n\n## 이 폴더의 글\n\n- 읽는 사람: 자금팀장 — 환전 시점을 정한다.\n- 글 종류: 분석 결과 보고서 (서술식).\n'
                                        '- 말투: 해라체.\n- 문체 견본: 지난글/2025-환율-메모.md (메모 — 내가 직접 쓴 글)\n\n## 코드\n\n- 측정 코드는 src.\n', encoding='utf-8')
        open_ai_settings(page)
        page.check('#lec-settings input[name="ai_scope_guide"][value="all"]')
        until(page, lambda: page.evaluate(OV)[0][0] == 'ok' and f'판 {NOW}' in page.evaluate(OV)[0][2], ms=4000)
        ov = page.evaluate(OV)
        check('다시 연 설정 창 — 넷 모두 맞음', [r[0] for r in ov] == ['ok', 'ok', 'ok', 'ok'], ov)
        check(f'문서 규칙 — 판 {NOW}', f'판 {NOW}' in page.evaluate(OV)[0][2], page.evaluate(OV)[0])
        check('상태줄 단추는 사라진다', page.evaluate(STAI) is None)
        page.keyboard.press('Escape')

        print('[6. 보고서를 쓴다 — 셈으로 고치고 Lectern 에서 읽는다]')
        (proj / 'reports' / '초안.md').write_text(DRAFT, encoding='utf-8')
        h1 = habits(proj / 'reports' / '초안.md')
        check('설계도 꼴 초안 — 개발자 글버릇이 나온다 (굵은 이름·화살표·코드·작업 이야기)', h1.get('dev_total', 0) >= 8
              and all(h1['counts'].get(k) for k in ('bold-label', 'arrow', 'code', 'work-talk')), h1)
        (proj / 'reports' / '변동성-결과.md').write_text(FIXED, encoding='utf-8')
        h2 = habits(proj / 'reports' / '변동성-결과.md')
        check('고친 글 — 개발자 글버릇 0 (부록의 코드 이야기는 세지 않는다)', h2.get('dev_total') == 0, h2)
        page.locator('#lec-tree .row[data-dir="reports"]').wait_for(state='attached', timeout=15000)   # 문서가 생기면 트리에 폴더가 나온다
        if not page.locator('#lec-tree .row.file[data-doc="reports/변동성-결과.md"]').count():
            page.locator('#lec-tree .row[data-dir="reports"]').click()
        page.locator('#lec-tree .row.file[data-doc="reports/변동성-결과.md"]').wait_for(timeout=10000)
        page.locator('#lec-tree .row.file[data-doc="reports/변동성-결과.md"]').click()
        expect(page, '고친 글이 열린다', lambda: page.evaluate("() => document.querySelector('#lec-view h1')?.textContent || ''").startswith('원/달러 환율 변동성은'))
        check('표 캡션과 자료 줄', page.evaluate("() => !!document.querySelector('#lec-view table') && [...document.querySelectorAll('#lec-view p, #lec-view figcaption, #lec-view .caption')].some((e) => e.textContent.startsWith('자료:'))"))
        heads = page.evaluate("() => [...document.querySelectorAll('#lec-view h2')].map((h) => h.textContent)")
        check('소제목이 주장, 코드는 부록 절에만', heads == ['변동성은 3월 이후 높은 국면에 머문다', '부록: 재현 정보'], heads)
        page.locator('#lec-tree .row.file[data-doc="reports/초안.md"]').click()
        expect(page, '초안도 열린다 (사람이 견준다)', lambda: page.evaluate("() => document.querySelector('#lec-view h1')?.textContent") == '변동성 측정 결과')

        print('[7. 원문 보기 — 설치한 보고서 쓰기 스킬]')
        pid = page.evaluate("() => import('/static/js/store.js').then((m) => m.S.tab.id)")
        groups = page.evaluate("(p) => fetch('/api/raw/list?p=' + p).then((r) => r.json())", pid)['groups']
        items = {i['id']: i for g in groups for i in g['items']}
        check('목록에 스킬: lectern-report (개인 폴더·Lectern 의 것)', items.get('skill:lectern-report', {}).get('exists') and 'lskill:lectern-report' in items, sorted(k for k in items if 'report' in k))
        raw = page.evaluate("(p) => fetch('/api/raw?id=skill:lectern-report&p=' + p).then((r) => r.json())", pid)
        check('SKILL.md 원문 — name: lectern-report', 'name: lectern-report' in json.dumps(raw, ensure_ascii=False), str(raw)[:200])
        raw2 = page.evaluate("(p) => fetch('/api/raw?id=skill:lectern-report&f=scripts/habits.py&p=' + p).then((r) => r.json())", pid)
        check('셈 스크립트도 원문으로 — 읽기만', 'def scan' in json.dumps(raw2, ensure_ascii=False), str(raw2)[:200])

        print('[8. F1 — 설명서 7.3]')
        page.keyboard.press('F1')
        page.wait_for_selector('#lec-help-toc a', timeout=10000)
        page.locator('#lec-help-toc li.doc a', has_text='스킬').first.click()
        expect(page, "설명서 '스킬'", lambda: page.evaluate("() => document.querySelector('#lec-help-scroll h1')?.textContent") == '스킬')
        heads = page.evaluate("() => [...document.querySelectorAll('#lec-help-scroll h2')].map((h) => h.textContent)")
        check("'보고서 쓰기 스킬' 절", '보고서 쓰기 스킬' in heads, heads)
        page.locator('#lec-help-scroll td a', has_text='보고서 쓰기 스킬').first.click()
        expect(page, '표의 링크로 그 절에 간다', lambda: page.evaluate("() => { const h = [...document.querySelectorAll('#lec-help-scroll h2')].find((x) => x.textContent === '보고서 쓰기 스킬'); const s = document.querySelector('#lec-help-scroll'); return h && Math.abs(h.getBoundingClientRect().top - s.getBoundingClientRect().top) < 120; }"))
        page.locator('#lec-help-toc li.doc a', has_text='글쓰기 스타일과 다듬기').first.click()
        expect(page, "설명서 '글쓰기 스타일과 다듬기'", lambda: page.evaluate("() => document.querySelector('#lec-help-scroll h1')?.textContent") == '글쓰기 스타일과 다듬기')
        heads = page.evaluate("() => [...document.querySelectorAll('#lec-help-scroll h2')].map((h) => h.textContent)")
        check("'내 문체를 계속 배우게 하기' 절 — 세 갈래의 표", '내 문체를 계속 배우게 하기' in heads
              and page.evaluate("() => [...document.querySelectorAll('#lec-help-scroll table')].some((t) => t.textContent.includes('고친 글에서 배우기') && t.textContent.includes('폴더의 문체 견본'))"), heads)
        page.keyboard.press('F1')
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        page.close()
        stop(server, base / '_')

        print('[9. 영어 화면]')
        cfg = json.loads((config / 'config.json').read_text(encoding='utf-8'))
        cfg['language'] = 'en'
        cfg['ai_scope_guide'] = 'folder'
        (config / 'config.json').write_text(json.dumps(cfg), encoding='utf-8')
        server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=20000)
        open_ai_settings(page)
        g = copied(page, '#lec-aiguide-prompt')
        check("영어 — 'Writing in this folder' 와 style samples, 짐작하지 않게", "'Writing in this folder' section at the top" in g and "'style samples'" in g and 'do not guess' in g, g[:300])
        s = copied(page, '#lec-skills-prompt')
        check('영어 — 스킬 다섯, lectern-report (report writing)', 'five' in s and 'lectern-report (report writing)' in s, s[:200])
        check('영어 화면 스크립트 오류 없음', not errors, errors[:3])
        page.close()
        stop(server, base / '_')

        print('[10. 다음 날 — 같은 판]')
        cfg['language'] = 'ko'
        (config / 'config.json').write_text(json.dumps(cfg), encoding='utf-8')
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
