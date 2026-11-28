"""0.114.0 — 실제 창(WebView2)에서: 한 일 (D218 — 업무 관리를 걷고). 옛 설정 값(work_*)으로 켜도 오류가 없고, 탭 막대·툴바·Alt+W 로 한 일이 열리고,
시험용 개인 폴더(LECTERN_HOME)의 Claude Code 기록에서 세션 제목·요청·쓴 파일이 날마다 보이고, 날 고르기 달력, 파일을 누르면 그 문서, 설정 창의
'한 일에 Claude 기록 쓰기', 업무 현황·알림·업무 카드가 없음, 파일은 하나도 바뀌지 않음. [이어 하기]·[정리 요청] 은 누르지 않는다 (실제 터미널에 들어간다 —
요청 글은 가장자리 점검 activity·scen_114 가 본다).
  python tools/real/real114.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import os
import shutil
import subprocess
import tempfile
import time
import traceback
from datetime import date, datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real114-'))
config = base / 'config'
config.mkdir()
home = base / 'home'
proj = base / '과제'
proj.mkdir()
(proj / '보고서.md').write_text('# 해운 시장 전망\n\n본문\n', encoding='utf-8')
(proj / 'WORK.md').write_text('---\nstatus: 진행\n---\n\n# 옛 업무 카드\n\n## 할 일\n\n- [ ] 남은 일\n', encoding='utf-8')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'theme': 'notion', 'toc_visible': False, 'work_alerts': True, 'work_kind': 'work',
                                                'settings_section': 'work', 'work_folders': [str(proj)]}), encoding='utf-8')
TODAY = date.today()
iso_z = lambda dt: dt.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')   # noqa: E731
enc = ''.join(ch if ch.isascii() and ch.isalnum() else '-' for ch in str(proj))
SID = 'real0000-0000-0000-0000-000000000114'
d = home / '.claude' / 'projects' / enc
d.mkdir(parents=True)
rows = [{'type': 'user', 'cwd': str(proj), 'sessionId': SID, 'timestamp': iso_z(datetime(TODAY.year, TODAY.month, TODAY.day, 0, 5)), 'origin': {'kind': 'human'},
         'message': {'role': 'user', 'content': '해운 보고서 초안을 써 줘'}},
        {'type': 'user', 'cwd': str(proj), 'sessionId': SID, 'timestamp': iso_z(datetime(TODAY.year, TODAY.month, TODAY.day, 0, 7)),
         'message': {'role': 'user', 'content': [{'type': 'tool_result', 'content': 'ok'}]}, 'toolUseResult': {'type': 'create', 'filePath': str(proj / '보고서.md'), 'content': '', 'structuredPatch': []}},
        {'type': 'ai-title', 'aiTitle': '해운 보고서 쓰기', 'sessionId': SID}]
(d / f'{SID}.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
os.environ['LECTERN_HOME'] = str(home)   # 이 PC 의 실제 ~/.claude 를 읽지 않게 (aistatus.home_dir)
before = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in proj.rglob('*') if p.is_file()}
S = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
READY = "() => { const v = window.__S?.pane?.view; return !!v?.classList.contains('act-view') && v.dataset.state === 'ready'; }"

proc = None
try:
    with sync_playwright() as p:
        proc, cdp = R.launch(proj, config)
        R.CONN.update(pw=p, cdp=cdp)
        b = None
        for _ in range(120):
            try:
                b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.5)
        page = R.wait(lambda: R.app_page(b), 60)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        page.wait_for_timeout(1200)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[옛 설정 값 · 업무 관리가 남긴 것]')
        err = page.evaluate("() => import('/static/js/api.js').then((m) => m.getJSON('/api/state')).then((d) => d.config_error || '')")
        R.check('옛 work_* 값으로 켜도 설정 오류 없음', not err, err)
        R.check('업무 현황·업무 카드·알림 칸이 없다', page.locator('#lec-btn-work, #lec-btn-card, #lec-work-notes').count() == 0)
        R.check('WORK.md 는 보통 문서', page.locator('#lec-tree .row[data-doc="WORK.md"]').count() == 1)

        print('[탭 막대의 한 일]')
        page.click('#lec-btn-activity')
        R.wait(lambda: page.evaluate(READY), 20)
        page.click('.act-view:visible .act-range button[data-range="today"]')
        page.wait_for_timeout(200)
        R.wait(lambda: page.evaluate(READY), 20)
        title = page.locator('.act-view:visible .act-stitle').first.inner_text() if page.locator('.act-view:visible .act-stitle').count() else ''
        R.check('오늘의 Claude 세션 — 제목', title == '해운 보고서 쓰기', title)
        files = page.evaluate("() => [...window.__S.pane.view.querySelectorAll('.act-sess .act-file')].map((f) => f.querySelector('.act-op').textContent + ' ' + f.dataset.path)")
        R.check('그 세션이 만든 문서', files == ['만듦 보고서.md'], files)
        R.check('[이어 하기] 단추가 있다 (누르지 않음)', page.locator('.act-view:visible .act-resume').count() == 1)
        page.locator('.act-view:visible .act-sess .act-toggle').click()
        prompts = page.evaluate("() => [...window.__S.pane.view.querySelectorAll('.act-prompts .act-ptext')].map((x) => x.textContent)")
        R.check('요청 보기', prompts == ['해운 보고서 초안을 써 줘'], prompts)

        print('[날 고르기 · 파일 열기]')
        page.click('.act-view:visible .act-range button[data-range="day"]')
        page.wait_for_selector('#lec-datepick:not([hidden])', timeout=8000)
        R.check('달력이 뜬다', page.locator('#lec-datepick:not([hidden])').count() == 1)
        page.keyboard.press('Escape')
        page.locator('.act-view:visible .act-sess .act-go').first.click()
        R.wait(lambda: page.evaluate(S) == 'doc|보고서.md', 15)
        R.check('누르면 그 문서', page.evaluate(S) == 'doc|보고서.md', page.evaluate(S))
        page.keyboard.press('Alt+ArrowLeft')
        R.wait(lambda: page.evaluate(S).startswith('activity|'), 15)
        R.check('Alt+← 로 한 일로', page.evaluate(S).startswith('activity|'), page.evaluate(S))

        print('[툴바 · Alt+W — 모든 프로젝트]')
        page.keyboard.press('Alt+w')
        R.wait(lambda: page.evaluate(S) == 'activity|*', 15)
        R.check('Alt+W', page.evaluate(S) == 'activity|*', page.evaluate(S))
        page.click('#lec-btn-overview')
        R.wait(lambda: page.evaluate(S).startswith('overview|') or page.evaluate(S).startswith('doc|'), 10)
        page.click('#lec-btn-done')
        R.wait(lambda: page.evaluate(S) == 'activity|*', 15)
        R.check('툴바의 한 일', page.evaluate(S) == 'activity|*', page.evaluate(S))

        print("[설정 창 — 'AI 도구' 의 한 일에 Claude 기록 쓰기]")
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])', timeout=10000)
        nav = page.evaluate("() => [...document.querySelectorAll('#lec-settings .set-nav button')].map((b) => b.dataset.set)")
        R.check("설정 분류에 '업무' 가 없고 일반에서 열린다", 'work' not in nav and page.evaluate("() => document.querySelector('#lec-settings .set-nav button.on')?.dataset.set") == 'general', nav)
        box = page.locator('#lec-settings input[data-key="activity_claude"]')
        R.check('한 일에 Claude 기록 쓰기 — 켜짐', box.count() == 1 and box.is_checked())
        page.keyboard.press('Escape')

        after = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in proj.rglob('*') if p.is_file()}
        R.check('프로젝트의 파일은 그대로 (읽기만)', after == before, set(after) ^ set(before))
        R.check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.fails.append('예외')
finally:
    if proc:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개', R.fails)
