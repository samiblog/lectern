"""0.115.0 — 실제 창(WebView2)에서: Claude Code 에 Lectern 알려 주기 (D221). 새 판을 처음 켜면(설정 ai_seen 이 지난 판) 넣어 둔 것 가운데
맞출 것(시험용 개인 폴더의 예전 요약·다른 스킬)을 토스트와 상태줄 'AI 안내 맞추기 2' 로 알리고, 단추를 누르면 설정 창의 AI 도구 — 한눈에의 넷,
'만들게 하는 것' 에서 지면 틀을 누르면 '인쇄·내보내기' 의 그 칸으로. 모두 맞추기 요청은 누르지 않는다 (글은 가장자리 점검 aiteach 가 본다).
시험용 개인 폴더의 파일은 하나도 바뀌지 않는다.
  python tools/real/real115t.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import os
import shutil
import subprocess
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real115t-'))
config = base / 'config'
config.mkdir()
home = base / 'home'
proj = base / '보고서'
proj.mkdir()
(proj / '전망.md').write_text('# 해운 시장 전망\n\n본문\n', encoding='utf-8')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'theme': 'notion', 'toc_visible': False, 'ai_seen': '0.0.1'}), encoding='utf-8')
c = home / '.claude'
(c / 'rules').mkdir(parents=True)
(c / 'rules' / 'lectern.md').write_text('## 문서 (Lectern 으로 읽음)\n- 판 표시가 없는 예전 요약\n', encoding='utf-8')
for n in ('pptx-to-lectern', 'lectern-to-pptx', 'lectern-to-docx'):
    shutil.copytree(R.REPO / 'skills' / n, c / 'skills' / n, ignore=shutil.ignore_patterns('__pycache__'))
(c / 'skills' / 'lectern-to-docx' / 'SKILL.md').write_text('옛 판\n', encoding='utf-8')
os.environ['LECTERN_HOME'] = str(home)   # 이 PC 의 실제 ~/.claude 를 읽지 않게 (aistatus.home_dir)
before = {str(p): p.read_bytes() for p in home.rglob('*') if p.is_file()}
OV = "() => [...document.querySelectorAll('#lec-aiov tr')].map((r) => r.className.replace('ai-ov-', '') + ' ' + r.querySelector('th').textContent)"
NAV = "() => document.querySelector('#lec-settings .set-nav button.on')?.dataset.set"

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
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))

        print('[새 판을 처음 켤 때]')
        st = R.wait(lambda: page.evaluate("() => { const b = document.querySelector('#lec-st-ai'); return b && !b.hidden && b.textContent.trim(); }"), 20)
        R.check("상태줄 'AI 안내 맞추기 2'", st == 'AI 안내 맞추기 2', st)
        seen = json.loads((config / 'config.json').read_text(encoding='utf-8')).get('ai_seen')
        R.check('본 판을 적는다', seen and seen != '0.0.1', seen)

        print('[단추 → 설정의 AI 도구]')
        page.click('#lec-st-ai')
        page.wait_for_selector('#lec-settings:not([hidden])', timeout=10000)
        R.wait(lambda: '확인 중…' not in page.inner_text('#lec-aiov'), 15)
        R.check('AI 도구 분류', page.evaluate(NAV) == 'ai', page.evaluate(NAV))
        ov = page.evaluate(OV)
        R.check('한눈에 — 문서 규칙·스킬은 맞출 것, 글쓰기 스타일·내 문체는 없음', ov == ['old 문서 규칙', 'none 글쓰기 스타일', 'none 내 문체', 'old PowerPoint·Word 스킬'], ov)
        R.check('묶음 제목', page.inner_text('#lec-aiteach-title') == 'Claude Code 에 Lectern 알려 주기', page.inner_text('#lec-aiteach-title'))

        print('[만들게 하는 것 — 지면 틀]')
        page.click('.ai-makes button[data-go="lec-layouts-title"]')
        R.wait(lambda: page.evaluate(NAV) == 'print', 10)
        R.check("'인쇄·내보내기' 의 지면 틀 칸이 빛난다", page.evaluate("() => document.querySelector('#lec-settings .ai-flash #lec-layouts-title') !== null"))
        page.keyboard.press('Escape')

        R.check('시험용 개인 폴더는 그대로 (Lectern 은 쓰지 않는다)', {str(p): p.read_bytes() for p in home.rglob('*') if p.is_file()} == before)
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
