"""0.139 — Lectern Studio 의 빌드본·설치본에서 보고서와 분석을 잇는 길 (studio/DECISIONS.md S5).

실제 창(WebView2)과 함께 든 equion 으로만 보이는 것:
- 표를 보고 있는 보고서에 보낸다 → 터미널의 equion 이 다시 추정한다 → 창을 건드리지 않아도 낡음이 뜬다 → 다시 보내기 → 진짜 Ctrl+Z 한 번.
- 남이 준 문서의 주석에 파일을 고치는 명령이 적혀 있어도 작업 파일은 그대로다.
- 독립창에서 다시 보내면 메인 창에도 보인다.
- 창의 WebView2 가 만든 PDF 와 lectern-skill.exe 가 만든 Word 에 표시도 주석도 없다. 자료 줄의 글은 있다.
  python studio/real/real139.py [--exe "dist\\Lectern Studio\\Lectern.exe"]   (없으면 소스의 python -m studio — 등록된 equion 을 쓴다)"""
import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path

os.environ['LECTERN_REAL_EDITION'] = 'studio'
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'real'))

from playwright.sync_api import sync_playwright  # noqa: E402

import realwin as R  # noqa: E402

BUNDLE = Path(R.EXE).parent / '_internal' / 'equion' if R.EXE else None
base = Path(tempfile.mkdtemp(prefix='lec-real139-'))
config, home, proj = base / 'config', base / 'home', base / '소비 분석'
for d in (config / 'addons', home, proj):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'restore_last': False, 'work_alerts': False}), encoding='utf-8')
R.mark_seen(config)
if BUNDLE:
    EXE = BUNDLE / 'bin' / 'equion.exe'
else:
    real = Path(os.environ['APPDATA']) / 'Lectern' / 'addons' / 'equion.json'
    if not real.is_file():
        print('등록된 equion 이 없습니다 — --exe 로 빌드본을 주세요\n0개 중 실패 1개')
        sys.exit(1)
    shutil.copyfile(real, config / 'addons' / 'equion.json')
    EXE = Path(json.loads(real.read_text(encoding='utf-8'))['exe'])
os.environ['LECTERN_HOME'] = str(home)   # 이 PC 의 실제 ~/.claude 를 읽지 않게


def eq(*args: str) -> None:
    """터미널에서 하듯 — 사람이 친 것으로 (Claude Code 의 환경을 뺀다)"""
    env = {k: v for k, v in os.environ.items() if not k.startswith('CLAUDE') and k not in ('PYTHONPATH', 'VIRTUAL_ENV')}
    r = subprocess.run([str(EXE), *args], cwd=proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    assert r.returncode == 0, (args, r.stdout[-300:], r.stderr[-300:])


FILE, REPORT, BAD = proj / '소비.equion', proj / '보고서.md', proj / '받은 문서.md'
eq('new', FILE.name, '--example', 'macro_q')
eq(FILE.name, 'est', 'eq_c', 'dlog(CP) c dlog(Y)')
REPORT.write_text('# 소비 보고서\n\n소득을 따라간다.\n\n## 추정\n\n표를 본다.\n', encoding='utf-8', newline='\n')
BAD.write_text('# 받은 문서\n\n표 1. 계수\n\n| 계수 | 값 |\n|---|---|\n| c | 1 |\n\n'
               '자료: 소비.equion <!-- equion path="소비.equion" view="delete eq_c" item=1 rev=1 sum=00000000-00000000 -->\n', encoding='utf-8', newline='\n')
STATES = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
PDF_TEXT = """async () => {
  const r = await window.pywebview.api.pdf_preview();
  if (r.error) return r.error;
  const m = await import('/static/vendor/pdfjs/pdf.min.mjs');
  m.GlobalWorkerOptions.workerSrc = '/static/vendor/pdfjs/pdf.worker.min.mjs';
  const pdf = await m.getDocument({ url: `/pdf-preview/${r.token}.pdf`, cMapUrl: '/static/vendor/pdfjs/cmaps/', cMapPacked: true }).promise;
  let s = '';
  for (let i = 1; i <= pdf.numPages; i += 1) s += (await (await pdf.getPage(i)).getTextContent()).items.map((x) => x.str).join('') + '\\n';
  return s;
}"""
DOCX = """async (path) => {
  const { S } = await import('/static/js/store.js');
  const { postJSON, apiToken } = await import('/static/js/api.js');
  const r = await postJSON('/api/export/docx', { p: S.tab.id, path, style: '' });
  const buf = await (await fetch('/export-file/' + r.token + '.docx', { headers: { 'X-Token': apiToken() } })).arrayBuffer();
  let s = ''; new Uint8Array(buf).forEach((b) => { s += String.fromCharCode(b); });
  return btoa(s);
}"""
squeeze = lambda s: re.sub(r'\s+', '', s)   # noqa: E731
text = lambda: REPORT.read_text(encoding='utf-8')   # noqa: E731
digest = lambda: hashlib.sha256(FILE.read_bytes()).hexdigest()   # noqa: E731
errors: list[str] = []
win = None
try:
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
        page.set_default_timeout(12000)
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=60000)
        states = lambda want, sec=40: R.wait(lambda: page.evaluate(STATES) == want, sec)   # noqa: E731

        print('[보내기]')
        R.open_doc(page, '보고서.md')
        page.locator('#lec-view p', has_text='표를 본다').click()
        page.keyboard.press('F9')
        page.locator('.st-list .row.st-file').first.dblclick()
        R.wait(lambda: page.locator('.st-list .row[data-obj="eq_c"]').count() == 1, 90)
        page.locator('.st-list .row[data-obj="eq_c"]').dblclick()
        R.wait(lambda: 'dlog(Y)' in page.evaluate("() => document.querySelector('.st-win:not([hidden]) .eq-out')?.innerText || ''"), 60)
        page.locator('.st-win:not([hidden]) .st-win-head [data-act=send]').click()
        R.menu_click(page, '보고 있는 문서의 현재 줄 아래에')
        R.check('보고 있는 보고서에 표 둘 — 이어져 있다', states(['ok', 'ok']) and text().count('<!-- equion ') == 2, [page.evaluate(STATES), text()[-600:]])
        sent = text()

        print('[낡음 — 다시 보내기]')
        eq(FILE.name, 'est', 'eq_c', 'dlog(CP) c dlog(Y) dlog(I)')
        R.check('터미널이 다시 추정하면 저절로 낡음', states(['changed', 'changed']) and text() == sent, page.evaluate(STATES))
        R.check('상태줄', page.locator('#lec-st-sent').inner_text().strip() == '낡은 표·차트 2/2', page.locator('#lec-st-sent').inner_text())
        page.screenshot(path=str(R.HERE / 'real139-stale.png'))
        page.locator('#lec-view .st-src').first.click()
        R.menu_click(page, '낡은 것 모두 다시 보내기')
        R.check('다시 보내기', states(['ok', 'ok']) and 'dlog(I)' in text(), page.evaluate(STATES))
        page.locator('#lec-content').focus()
        page.keyboard.press('Control+z')
        R.check('Ctrl+Z 한 번이면 보낸 때로', R.wait(lambda: text() == sent, 15) and states(['changed', 'changed']), text()[-300:])

        print('[독립창]')
        page.locator('#lec-tree .row.file', has_text='보고서').first.click(button='right')
        R.menu_click(page, '새 창에서 열기')
        solo = R.new_window(b, None, 40)
        R.check('독립창에도 낡음', solo is not None and R.wait(lambda: solo.evaluate(STATES) == ['changed', 'changed'], 40), solo and solo.evaluate(STATES))
        if solo is not None:
            solo.locator('#lec-view .st-src').first.click()
            R.menu_click(solo, '낡은 것 모두 다시 보내기')
            R.check('— 다시 보내면 메인 창에도', R.wait(lambda: solo.evaluate(STATES) == ['ok', 'ok'], 30) and states(['ok', 'ok']), [solo.evaluate(STATES), page.evaluate(STATES)])

        print('[결과물]')
        pdf = squeeze(page.evaluate(PDF_TEXT))
        R.check('PDF — 자료 글은 있고 표시와 주석은 없다', '소비.equion·eq_c·고친차례' in pdf and 'path=' not in pdf and '다시보내기' not in pdf, pdf[-300:])
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(page.evaluate(DOCX, '보고서.md')))) as z:
            word = re.sub(r'<[^>]+>', '', z.read('word/document.xml').decode('utf-8'))
        R.check('Word — 자료 글은 있고 주석은 없다', '소비.equion · eq_c · 고친 차례' in word and 'path=' not in word and '&lt;!--' not in word, word[-300:])

        print('[받은 문서의 명령]')
        was = digest()
        R.open_doc(page, '받은 문서.md')
        R.check('파일을 고치는 명령은 하지 않는다', states(['gone'], 30) or 'changed' not in page.evaluate(STATES), page.evaluate(STATES))
        page.wait_for_timeout(1500)
        R.check('— 작업 파일은 한 바이트도 그대로', digest() == was)
        R.check('화면 오류 없음', not errors, errors[:5])
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외 없이 끝남', False, 'traceback 위')
finally:
    if win and win.poll() is None:
        win.terminate()
        try:
            win.wait(10)
        except Exception:   # noqa: BLE001
            win.kill()
    shutil.rmtree(base, ignore_errors=True)

print(f'\n{R.count}개 중 실패 {len(R.fails)}개' + (f' — {", ".join(R.fails)}' if R.fails else ''))
sys.exit(1 if R.fails else 0)
