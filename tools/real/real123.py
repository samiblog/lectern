"""0.123 — 빌드본·설치본에서 이해 따라잡기 (D235~D238): 창(WebView2)에서 낱말을 두 번 눌러 ? 로 물음을 달고, AI 가 풀이를 쓰면 ✓,
'확인함으로' 를 누르면 .lectern/checked.md 에 적히고 문서가 바뀌면 '확인 뒤 바뀜'. 주장-근거 표의 근거 점과 '근거 m/n',
표의 숫자를 '자료:' 줄의 csv 와 맞추는 숫자 대조. 앱에 든 Word 변환기(lectern-skill.exe)는 물음을 칠하지 않고 글만 옮긴다.
  python tools/real/real123.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import base64
import io
import json
import shutil
import subprocess
import tempfile
import time
import traceback
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
base = Path(tempfile.mkdtemp(prefix='lec-real123-'))
config = base / 'config'
proj = base / '구리 과제'
for d in (config, proj / 'data', proj / '조사'):
    d.mkdir(parents=True)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')
R.mark_seen(config)
(proj / 'data' / '가격.csv').write_text('월,가격\n1월,10593\n2월,10600\n3월,10587\n4월,9850\n5월,11220\n', encoding='utf-8')
(proj / '조사' / '수요-메모.md').write_text('# 수요 메모\n\n중국의 전력망 투자가 수요를 받칠 것이다.\n', encoding='utf-8')
rep = proj / '보고서.md'
REPORT = ('# 구리 보고서\n\n## 1. 시장\n\n콘탱고 구조가 이어졌다. 재고는 줄었다.\n\n표 1. 분기 가격\n\n'
          '| 분기 | 가격 (USD/t) |\n|---|---:|\n| 1분기 | 10,593 |\n| 2분기 | 9,999 |\n| 3분기 | 11,220 |\n\n자료: [월별 가격](data/가격.csv)\n\n'
          '## 2. 주장과 근거\n\n| 주장 | 구분 | 근거 |\n|---|---|---|\n'
          '| 2분기 가격이 내렸다 | 사실 | [가격 자료](data/가격.csv) |\n| 수요가 이어진다 | 가정 | [수요 메모](조사/수요-메모.md) |\n'
          '| 재고가 줄었다 | 사실 | (출처 필요) |\n')
rep.write_text(REPORT, encoding='utf-8')
record = proj / '.lectern' / 'checked.md'

WORD_AT = """([sel, word]) => { const el = [...document.querySelectorAll(sel)].find((x) => x.textContent.includes(word));
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const at = n.data.indexOf(word); if (at < 0) continue; const r = document.createRange(); r.setStart(n, at); r.setEnd(n, at + word.length);
    const b = r.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; } return null; }"""
MENU = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim().replace(/\\s+/g, ' ')) : null; }"
ST = "(sel) => { const b = document.querySelector(sel); return b && !b.hidden ? b.textContent.trim() : null; }"
SHOWN = "() => [...document.querySelectorAll('#lec-view mark.ask')].map((m) => (m.classList.contains('solved') ? '✓' : '?') + m.textContent)"
DOTS = "() => [...document.querySelectorAll('#lec-view .lec-claim')].map((d) => d.className.replace('lec-claim ', ''))"
DOCX = """async (path) => {
  const { S } = await import('/static/js/store.js');
  const { postJSON, apiToken } = await import('/static/js/api.js');
  const r = await postJSON('/api/export/docx', { p: S.tab.id, path, style: '' });
  const buf = await (await fetch('/export-file/' + r.token + '.docx', { headers: { 'X-Token': apiToken() } })).arrayBuffer();
  let s = ''; new Uint8Array(buf).forEach((b) => { s += String.fromCharCode(b); });
  return btoa(s);
}"""


def runs(data, word):
    """docx 에서 그 글이 든 run 마다 칠했는지(w:highlight·w:shd)"""
    root = ET.fromstring(zipfile.ZipFile(io.BytesIO(data)).read('word/document.xml'))
    out = []
    for r in root.iter(f'{W}r'):
        text = ''.join(x.text or '' for x in r.iter(f'{W}t'))
        if word in text:
            rpr = r.find(f'{W}rPr')
            out.append(rpr is not None and (rpr.find(f'{W}highlight') is not None or rpr.find(f'{W}shd') is not None))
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
        R.check('보고서를 연다', R.open_doc(page, '보고서.md'))

        def menu(sel):
            page.keyboard.press('Escape')
            page.locator(sel).first.click()
            page.wait_for_selector('#lec-menu:not([hidden])', timeout=5000)
            return page.evaluate(MENU)

        print('[근거 층 — D237]')
        R.check("주장 칸 끝의 점 — 근거 있음 둘 · 근거 없음 하나, 상태줄 '근거 2/3'",
                R.wait(lambda: page.evaluate(DOTS) == ['cl-ok', 'cl-ok', 'cl-none'] and page.evaluate(ST, '#lec-st-claims') == '근거 2/3', 20),
                (page.evaluate(DOTS), page.evaluate(ST, '#lec-st-claims')))
        items = menu('#lec-st-claims') or []
        R.check("— 누르면 상태마다 목록 (구분과 줄), 다시 볼 주장을 터미널에", '근거 없음 1' in items and any('재고가 줄었다' in x and '사실' in x for x in items)
                and '다시 볼 주장을 터미널에 붙여 넣기' in items, items)
        page.keyboard.press('Escape')

        print('[숫자 대조 — D238]')
        lint = R.wait(lambda: page.evaluate(ST, '#lec-st-lint'), 20)
        items = menu('#lec-st-lint') if lint else []
        R.check("문서 점검의 '숫자 대조' — 옮겨 적다 틀린 9,999", items and '숫자 대조' in items and any('9,999' in x and '가격.csv' in x for x in items), (lint, items))
        page.keyboard.press('Escape')

        print('[물음과 풀이 — D235]')
        page.keyboard.press('Escape')
        xy = page.evaluate(WORD_AT, ['#lec-view p', '콘탱고'])
        page.mouse.dblclick(*xy)
        page.wait_for_timeout(400)
        page.keyboard.press('Shift+Slash')   # 실제 키보드의 ? (Shift 와 함께 — 앱은 e.code 'Slash' 로 본다)
        R.check("낱말을 두 번 눌러 고르고 ? — 원문에 <mark class=\"ask\">, 상태줄 '물음 1'",
                R.wait(lambda: '<mark class="ask">콘탱고</mark>' in rep.read_text(encoding='utf-8') and page.evaluate(ST, '#lec-st-ask') == '물음 1', 10),
                (rep.read_text(encoding='utf-8')[:120], page.evaluate(ST, '#lec-st-ask')))
        (proj / '풀이.md').write_text('# 풀이\n\n## 콘탱고\n\n> 물음: 「콘탱고」 — [보고서.md 5행](보고서.md)\n\n먼 달 선물 가격이 가까운 달보다 높은 상태다.\n', encoding='utf-8')
        R.check('AI 가 풀이 문서를 쓰면 ? 가 ✓ 로', R.wait(lambda: page.evaluate(SHOWN) == ['✓콘탱고'], 15), page.evaluate(SHOWN))

        print('[확인 — D236]')
        R.check("상태줄 '확인 전'", R.wait(lambda: page.evaluate(ST, '#lec-st-checked') == '확인 전', 10), page.evaluate(ST, '#lec-st-checked'))
        menu('#lec-st-checked')
        page.locator('#lec-menu button[data-i]', has_text='확인함으로').first.click()
        R.check("'확인함으로' — .lectern/checked.md 에 한 줄, 상태줄 '✓ 확인함'",
                R.wait(lambda: record.is_file() and '(<보고서.md>)' in record.read_text(encoding='utf-8') and page.evaluate(ST, '#lec-st-checked') == '✓ 확인함', 10),
                (record.is_file() and record.read_text(encoding='utf-8'), page.evaluate(ST, '#lec-st-checked')))
        time.sleep(1.2)
        rep.write_text(rep.read_text(encoding='utf-8').replace('재고는 줄었다.', '재고는 크게 줄었다.'), encoding='utf-8')   # AI 가 고친다
        R.check("밖에서 내용이 바뀌면 '확인 뒤 바뀜'", R.wait(lambda: page.evaluate(ST, '#lec-st-checked') == '확인 뒤 바뀜', 15), page.evaluate(ST, '#lec-st-checked'))

        print('[Word로 저장 — 앱에 든 변환기]')
        data = base64.b64decode(page.evaluate(DOCX, '보고서.md'))
        got = runs(data, '콘탱고')
        R.check('docx 에 물음의 글은 있고 칠하지 않는다', data[:2] == b'PK' and got and not any(got), got)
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
