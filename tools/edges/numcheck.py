"""숫자 대조 (D238): 표 아래 '자료:' 줄의 csv 와 표의 숫자 — 상태줄 점검 수와 '숫자 대조' 묶음의 글(옮겨 적다 틀린 값·자료에 없는 열·없는 파일),
고치기 없음, 자료를 고치면 다시, 자료를 가리키지 않는 문서는 서버에 묻지 않는다. 문서도 자료도 고치지 않는다."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-numcheck-'))
proj = base / 'proj'
config = base / 'config'
DOC = """# 구리 보고서

| 분기 | 가격 (USD/t) | 재고 (천 t) |
|---|---:|---:|
| 1분기 | 10,593 | 268 |
| 2분기 | 11,070 | 241 |

자료: [분기 값](data/값.csv)

| 분기 | 차이 |
|---|---:|
| 2분기 | 414 |

자료: data/값.csv, data/없는.xlsx
"""
CSV = '분기,가격,재고\n1분기,10593.4,268\n2분기,11007,241\n'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


doc = write(proj / '보고서.md', DOC)
data = write(proj / 'data' / '값.csv', CSV)
write(proj / '메모.md', '# 메모\n\n| 가 | 나 |\n|---|---|\n| 1 | 2 |\n\n자료: 어딘가\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

ST = "() => { const b = document.querySelector('#lec-st-lint'); return b && !b.hidden ? b.textContent.trim() : null; }"
LIST = "() => { const m = document.querySelector('#lec-menu'); return m && !m.hidden ? [...m.querySelectorAll('button[data-i], .menu-head')].map((b) => b.textContent.trim().replace(/\\s+/g, ' ')) : null; }"

server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 900})
        errors = []
        calls = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.on('request', lambda r: calls.append(r.url) if '/api/numcheck' in r.url else None)
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        def open_doc(path):
            page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
            until(page, lambda: page.evaluate(f"() => window.__S.pane?.view?.dataset.docPath === {json.dumps(path)}"), 10000)
            page.wait_for_timeout(400)

        def items():
            page.click('#lec-st-lint')
            page.wait_for_selector('#lec-menu:not([hidden])')
            out = page.evaluate(LIST)
            page.keyboard.press('Escape')
            return out

        print('[자료를 가리키지 않으면 묻지 않는다]')
        open_doc('메모.md')
        page.wait_for_timeout(800)
        check('자료 파일이 없는 출처 줄 — 서버에 묻지 않는다', not calls, calls)

        print('[어긋남 셋]')
        open_doc('보고서.md')
        check("상태줄 '점검 3곳'", until(page, lambda: page.evaluate(ST) == '점검 3곳', 10000), page.evaluate(ST))
        got = items()
        check("'숫자 대조' 묶음", got and '숫자 대조' in got, got)
        check('옮겨 적다 틀린 값 — 그 줄', any(x.startswith('6') and "'가격 (USD/t)' 열의 11,070 가 자료(data/값.csv)에 없습니다" in x for x in got), got)
        check('자료에 없는 열 — 표의 머리 줄에 한 번', any(x.startswith('10') and "'차이' 열의 값이 자료(data/값.csv)에 하나도 없습니다" in x for x in got), got)
        check('없는 자료 파일', any('자료 파일을 찾지 못해' in x and 'data/없는.xlsx' in x for x in got), got)
        check('고치기 단추가 없다', page.evaluate("() => [...document.querySelectorAll('#lec-menu .menu-side')].length") == 0)

        print('[자료를 고치면 다시]')
        write(data, CSV.replace('11007', '11070'))
        check("'점검 2곳' — 틀린 값이 맞아졌다", until(page, lambda: page.evaluate(ST) == '점검 2곳', 10000), page.evaluate(ST))
        check('문서는 그대로', doc.read_text(encoding='utf-8') == DOC)
        check('스크립트 오류 없음', not errors, errors)
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
