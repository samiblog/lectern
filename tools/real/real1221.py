"""0.122.1 — 빌드본·설치본에서 'Word로 저장' 의 표 (D147, 2026-12-10): 앱에 든 스킬(lectern-skill.exe)이 만든 docx 의 표는
'다음 단락과 함께' 를 행마다 첫 칸에만 — 짧은 표(15행까지)는 마지막 행 말고 모든 행, 긴 표는 머리행만. 기본 양식과 2단 양식(학술 논문).
칸마다 걸면 단락 기호를 보이는 Word 에서 칸마다 ▪ 가 붙었다.
  python tools/real/real1221.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import base64
import io
import json
import shutil
import subprocess
import tempfile
import time
import traceback
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
base = Path(tempfile.mkdtemp(prefix='lec-real1221-'))
config = base / 'config'
proj = base / '표 보고서'
proj.mkdir(parents=True)
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
short = '| 항목 | 1분기 | 2분기 | 3분기 |\n|---|---:|---:|---:|\n' + ''.join(f'| 행 {i} | {i}0 | {i}1 | {i}2 |\n' for i in range(1, 6))
long_ = '| 항목 | 값 | 비고 |\n|---|---:|---|\n' + ''.join(f'| 행 {i} | {i} | 비고 {i} |\n' for i in range(1, 21))
(proj / '보고서.md').write_text(f'---\ntitle: 표 보고서\nauthor: 시험\n---\n\n# 표 보고서\n\n## 1. 짧은 표\n\n표 1. 짧은 표\n\n{short}\n자료: 예제\n\n'
                                f'## 2. 긴 표\n\n표 2. 긴 표\n\n{long_}\n끝.\n', encoding='utf-8')

DOCX = """async ([path, style]) => {
  const { S } = await import('/static/js/store.js');
  const { postJSON, apiToken } = await import('/static/js/api.js');
  const r = await postJSON('/api/export/docx', { p: S.tab.id, path, style });
  const buf = await (await fetch('/export-file/' + r.token + '.docx', { headers: { 'X-Token': apiToken() } })).arrayBuffer();
  let s = ''; new Uint8Array(buf).forEach((b) => { s += String.fromCharCode(b); });
  return { b64: btoa(s), notes: r.notes };
}"""


def tables(data):
    root = ET.fromstring(zipfile.ZipFile(io.BytesIO(data)).read('word/document.xml'))
    out = []
    for tbl in root.iter(f'{W}tbl'):
        trs = tbl.findall(f'{W}tr')
        if trs and trs[0].find(f'{W}trPr/{W}tblHeader') is not None:
            rows = []
            for tr in trs:
                rows.append([any(p.find(f'{W}pPr/{W}keepNext') is not None for p in tc.findall(f'{W}p')) for tc in tr.findall(f'{W}tc')])
            out.append(rows)
    return out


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
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        for style, label in (('', '기본 양식'), ('lectern:paper-2col', '학술 논문 (2단)')):
            r = page.evaluate(DOCX, ['보고서.md', style])
            data = base64.b64decode(r['b64'])
            ts = tables(data)
            R.check(f'[{label}] Word로 저장 — docx 와 데이터 표 둘', data[:2] == b'PK' and len(ts) == 2, (len(data), len(ts), r['notes']))
            if len(ts) == 2:
                sh, lo = ts
                R.check(f'— 짧은 표(6행): 마지막 행 말고 모든 행의 첫 칸에만', [row[0] for row in sh] == [True] * 5 + [False] and not any(any(row[1:]) for row in sh),
                        sh)
                R.check(f'— 긴 표(21행): 머리행의 첫 칸에만', [row[0] for row in lo] == [True] + [False] * 20 and not any(any(row[1:]) for row in lo), lo[:2])
        R.check('스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.fails.append('예외')
finally:
    if win:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(win.pid)], capture_output=True)
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개', R.fails)
