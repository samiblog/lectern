"""0.136 — 빌드본·설치본에서 보고서 쓰기 스킬과 작성 안내 요약 7판 (D254).

실제 창(WebView2)과 빌드에 든 스킬 실행기로만 보이는 것:
- 새 판을 켜면 상태줄 'AI 안내 맞추기 2' (문서 규칙이 예전 판 6, 스킬에 보고서 쓰기가 없음) — 개인 폴더는 임시 폴더 (LECTERN_HOME).
- 설정 › AI 도구의 '모두 맞추기를 터미널에' 가 실제 셸에 요청 글을 넣고 Enter 는 누르지 않는다 ('이 폴더의 글' 의 따옴표·한글 그대로).
- 맞춘 뒤 다시 연 설정 창은 넷 모두 맞음, 상태줄 단추는 사라진다.
- lectern-skill.exe 가 설치 폴더의 보고서 쓰기 스킬의 셈(habits.py)을 돌린다 — 한국어 출력과 JSON, 설계도 꼴은 개발자 글버릇, 고친 글은 0.
- F1 사용설명서 창의 7.3 '보고서에 적용하는 차례' 와 그 표의 링크로 7.4 '내 문체를 계속 배우게 하기' (창 안에서).
- 예제 가이드 14 가 그림(세로 흐름도)·표 17개로 그려진다.
  python tools/real/real136.py [--exe <Lectern.exe>]   (없으면 소스의 app.py 와 skillrun.py)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

NOW = int(next(line.split('=')[1].split('#')[0] for line in (R.REPO / 'lectern' / 'aistatus.py').read_text(encoding='utf-8').splitlines() if line.startswith('SUMMARY_NOW')))
base = Path(tempfile.mkdtemp(prefix='lec-real136-'))
config = base / 'config'
home = base / 'home'
proj = base / '변동성 분석'
for d in (config, home, proj / 'reports'):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False, 'ai_seen': '0.100.0'}), encoding='utf-8')
INIT = '# CLAUDE.md\n\nThis file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.\n'
(proj / 'CLAUDE.md').write_text(INIT, encoding='utf-8')
(proj / '읽을거리.md').write_text('# 읽을거리\n\n보고서를 쓰기 전에 읽는다.\n', encoding='utf-8', newline='\n')
shutil.copy(R.REPO / 'samples' / 'guide' / '14-보고서-글쓰기.md', proj / '14-보고서-글쓰기.md')
DRAFT = proj / 'reports' / '초안.md'
DRAFT.write_text('# 변동성 측정 결과\n\n결과는 다음과 같습니다.\n\n## 분석 설정\n- **대상**: 원/달러 환율 일별 수익률\n- **방법**: 수익률 → EWMA → 국면 구분\n'
                 '- **코드**: `src/measure.py`\n\n## 결과\n- 2025/2026 비교 ✅\n', encoding='utf-8', newline='\n')
FIXED = proj / 'reports' / '변동성-결과.md'
FIXED.write_text('# 원/달러 환율 변동성은 올해 들어 두 배가 되었다\n\n올해 원/달러 환율의 하루 변동 폭은 지난해의 두 배다. 환전 시점을 나누는 지금의 방식을 넓혀야 한다. '
                 '높은 국면은 3월에 시작해 여섯 달째 이어지고 있고, 지난 10년 동안 높은 국면이 넉 달을 넘긴 해는 두 번뿐이었다.\n\n'
                 '## 부록: 재현 정보\n\n측정 코드는 `src/measure.py` 에 있다.\n', encoding='utf-8', newline='\n')
c = home / '.claude'
SUMMARY = (R.REPO / 'web' / 'help' / 'writing.md').read_text(encoding='utf-8').rsplit('```markdown\n', 1)[1].split('\n```\n', 1)[0].strip('\n')
(c / 'rules').mkdir(parents=True)
(c / 'rules' / 'lectern.md').write_text(SUMMARY.replace(f'<!-- lectern-summary: {NOW} -->', '<!-- lectern-summary: 6 -->') + '\n', encoding='utf-8')
(c / 'rules' / '내-문체.md').write_text('# 내 문체\n\n## 지킬 것\n- 의견서는 합니다체\n', encoding='utf-8')
(c / 'output-styles').mkdir()
shutil.copy(R.REPO / 'web' / 'help' / 'research-writing.md', c / 'output-styles' / 'research-writing.md')
(c / 'settings.json').write_text(json.dumps({'outputStyle': '리서치 글쓰기'}), encoding='utf-8')
SKILLS = (Path(R.EXE).parent / '_internal' / 'skills') if R.EXE else (R.REPO / 'skills')   # 앱이 비교하는 Lectern 의 스킬
for n in ('pptx-to-lectern', 'lectern-to-pptx', 'lectern-to-docx', 'lectern-guide'):   # 0.135 까지의 넷
    shutil.copytree(SKILLS / n, c / 'skills' / n, ignore=shutil.ignore_patterns('__pycache__'))
os.environ['LECTERN_HOME'] = str(home)   # 이 PC 의 실제 ~/.claude 를 읽지 않게 (launch 가 os.environ 을 넘긴다)

OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => [r.className.replace('ai-ov-', ''), r.querySelector('th').textContent, r.querySelector('td').textContent])"
STAI = "() => { const b = document.querySelector('#lec-st-ai'); return !b || b.hidden ? null : b.textContent.trim(); }"
TEXT = """() => import('/static/js/store.js').then((m) => { const term = (m.S.tab.terms || []).find((x) => x.xterm);
  if (!term) return ''; const b = term.xterm.buffer.active; const out = []; for (let i = 0; i < b.length; i++) out.push(b.getLine(i).translateToString(true)); return out.join(''); })"""
H1 = "() => document.querySelector('#lec-help-view h1')?.textContent || ''"
HEADS = "() => [...document.querySelectorAll('#lec-help-view h2, #lec-help-view h3')].map((h) => h.textContent)"


def snapshot():
    return {str(p): p.read_bytes() for p in home.rglob('*') if p.is_file()}


def habits(path: Path) -> tuple[int, str, dict]:
    """스킬 실행기로 셈을 돌린다 — 빌드본이면 lectern-skill.exe 와 설치 폴더의 스크립트"""
    if R.EXE:
        cmd = [str(Path(R.EXE).parent / 'lectern-skill.exe'), str(SKILLS / 'lectern-report' / 'scripts' / 'habits.py')]
    else:
        cmd = [sys.executable, str(R.REPO / 'skillrun.py'), str(SKILLS / 'lectern-report' / 'scripts' / 'habits.py')]
    r = subprocess.run(cmd + [str(path), '--kind', 'narrative'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''
    try:
        j = json.loads(last)
    except ValueError:
        j = {}
    return r.returncode, r.stdout + r.stderr, j


def open_ai(page):
    page.locator('#lec-content').focus()
    page.keyboard.press('Control+,')
    page.wait_for_selector('#lec-settings:not([hidden])', timeout=20000)
    page.click('#lec-settings .set-nav button[data-set="ai"]')
    R.wait(lambda: '확인 중…' not in page.inner_text('#lec-aiov'), 30)


win = None
try:
    print('[스킬 실행기 — 보고서 쓰기 스킬의 글버릇 셈]')
    R.check('Lectern 의 스킬에 lectern-report (SKILL.md · 셈 스크립트)', (SKILLS / 'lectern-report' / 'SKILL.md').is_file() and (SKILLS / 'lectern-report' / 'scripts' / 'habits.py').is_file(), SKILLS)
    R.check('— 시험이 남긴 바이트코드는 들어 있지 않다', not any((SKILLS / 'lectern-report').rglob('*.pyc')) if R.EXE else True)
    code, out, j = habits(DRAFT)
    R.check('설계도 꼴 초안 — 개발자 글버릇 (한국어 출력, 끝 줄 JSON)', code == 0 and '개발자 글버릇' in out and j.get('dev_total', 0) >= 8
            and all(j['counts'].get(k) for k in ('bold-label', 'arrow', 'code', 'work-talk', 'emoji')), out[-600:])
    code, out, j = habits(FIXED)
    R.check('고친 글 — 개발자 글버릇 0 (부록의 코드 이야기는 세지 않는다)', code == 0 and j.get('dev_total') == 0, out[-600:])

    with sync_playwright() as p:
        win, cdp = R.launch(proj, config)
        R.CONN.update(pw=p, cdp=cdp)
        b = None
        for _ in range(120):
            try:
                b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.5)
        page = R.wait(lambda: R.app_page(b), 60)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        before = snapshot()

        print('[새 판을 켠다 — 상태줄 AI 안내 맞추기]')
        st = R.wait(lambda: page.evaluate(STAI), 30)
        R.check("상태줄 'AI 안내 맞추기 2'", st == 'AI 안내 맞추기 2', st)

        print('[설정 › AI 도구 — 모두 맞추기를 실제 셸에]')
        open_ai(page)
        ov = page.evaluate(OV)
        R.check('한눈에 — 문서 규칙(예전 판)과 스킬(같음 4 · 없음 1)이 맞출 것', ov[0][0] == 'old' and '예전 판' in ov[0][2] and ov[3][0] == 'old' and '같음 4 · 없음 1' in ov[3][2], ov)
        page.screenshot(path=str(R.HERE / 'real136-ai.png'))
        page.click('#lec-aiall-term')
        flat = lambda: page.evaluate(TEXT).replace(' ', '')  # noqa: E731 — 줄이 꺾이는 자리에 넓은 글자가 안 들어가면 빈칸이 끼어든다
        got = R.wait(lambda: '한번에맞추려고해' in flat() and 'lectern-report' in flat(), 40)
        R.check('실제 셸에 요청 글 — 스킬 다섯(lectern-report)', bool(got), page.evaluate(TEXT)[-400:])
        page.wait_for_timeout(2500)
        t = page.evaluate(TEXT)
        R.check('Enter 는 누르지 않았다 — 셸이 명령으로 돌리지 않음', not any(x in t for x in ('인식되지 않습니다', 'not recognized', 'CommandNotFound')), t[-400:])
        R.check('Lectern 은 넣어 둔 것을 쓰지 않았다', snapshot() == before)
        page.screenshot(path=str(R.HERE / 'real136-term.png'))

        print('[Claude 가 맞춘다 (시험이 대신) — 다시 연 설정 창]')
        (c / 'rules' / 'lectern.md').write_text(SUMMARY + '\n', encoding='utf-8')
        shutil.copytree(SKILLS / 'lectern-report', c / 'skills' / 'lectern-report', ignore=shutil.ignore_patterns('__pycache__'))
        page.keyboard.press('Escape')
        page.wait_for_timeout(400)
        open_ai(page)
        R.wait(lambda: [r[0] for r in page.evaluate(OV)] == ['ok', 'ok', 'ok', 'ok'], 20)
        ov = page.evaluate(OV)
        R.check(f'넷 모두 맞음 — 문서 규칙 판 {NOW}', [r[0] for r in ov] == ['ok', 'ok', 'ok', 'ok'] and f'판 {NOW}' in ov[0][2], ov)
        R.check('상태줄 단추는 사라진다', R.wait(lambda: page.evaluate(STAI) is None, 10), page.evaluate(STAI))
        page.keyboard.press('Escape')

        print('[F1 — 사용설명서 창의 7.3 · 7.4]')
        page.locator('#lec-content').focus()
        page.keyboard.press('F1')
        mw = R.new_window(b, None, 40, key='help=1')
        R.check('사용설명서 창이 따로 뜬다 (help=1)', mw is not None)
        if mw is not None:
            mw.on('pageerror', lambda e: errors.append('설명서 창: ' + str(e)[:300]))
            R.wait(lambda: mw.locator('#lec-help-toc li.doc a').count() > 40, 60)
            mw.locator('#lec-help-toc li.doc a', has_text='스킬').filter(has_not_text='Equion').first.click()
            R.check('7.3 스킬 — 보고서 쓰기 스킬 · 보고서에 적용하는 차례', R.wait(lambda: '보고서에 적용하는 차례' in mw.evaluate(HEADS), 20) and '보고서 쓰기 스킬' in mw.evaluate(HEADS), mw.evaluate(HEADS))
            mw.locator('#lec-help-scroll td a', has_text='내 문체를 계속 배우게 하기').first.click()
            R.check("표의 링크 — 같은 창의 7.4 '내 문체를 계속 배우게 하기'", R.wait(lambda: mw.evaluate(H1) == '글쓰기 스타일과 다듬기', 20)
                    and '내 문체를 계속 배우게 하기' in mw.evaluate(HEADS), [mw.evaluate(H1), mw.evaluate(HEADS)[-6:]])
            box = mw.evaluate("() => { const h = [...document.querySelectorAll('#lec-help-view h2')].find((x) => x.textContent === '내 문체를 계속 배우게 하기'); const s = document.querySelector('#lec-help-scroll'); if (!h || !s) return null; const a = h.getBoundingClientRect(), r = s.getBoundingClientRect(); return [Math.round(a.top - r.top), Math.round(r.height)]; }")
            R.check('— 그 절로 내려가 있다', box is not None and 0 <= box[0] < box[1], box)
            mw.screenshot(path=str(R.HERE / 'real136-help.png'))
            mw.locator('#lec-help-scroll').focus()
            try:
                mw.keyboard.press('F1')
            except Exception:   # noqa: BLE001 — 키를 떼기 전에 창이 닫힌다
                pass

        print('[예제 가이드 14 — 그림과 표]')
        page.bring_to_front()
        R.check('가이드 14 가 그려진다 (그림까지)', R.open_doc(page, '14-보고서-글쓰기.md'))
        n = page.evaluate("() => ({ tables: document.querySelectorAll('#lec-view table').length, svg: !!document.querySelector('#lec-view pre.mermaid svg'), err: !!document.querySelector('#lec-view .diagram-error') })")
        R.check('표 17개 · 흐름도 그림, 그림 오류 없음', n['tables'] == 17 and n['svg'] and not n['err'], n)
        page.screenshot(path=str(R.HERE / 'real136-guide.png'))
        R.check('창의 스크립트 오류 없음', not errors, errors)
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    if win:
        win.terminate()
        try:
            win.wait(10)
        except Exception:   # noqa: BLE001
            win.kill()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
