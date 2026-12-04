"""0.117 — 실제 창(WebView2)에서: 표에 붙여 쓴 주·자료 줄은 표 아래의 글 (D227 — 배경 없음, 첫 열이 넓어지지 않음, F2 로 그 줄만 고치고 실제 파일에 쓴다,
Alt+↑ 는 주·자료 줄끼리만), 캡션은 본문보다 조금 작고 굵게·좁은 표보다 길어도 한 줄·인쇄 10pt (D228), 모아 보기의 슬라이드 칸 표 (칸 표시가 섞이지 않는다).
  python tools/real/real117.py [--exe <Lectern.exe>]   (없으면 소스의 app.py)"""
import json
import shutil
import subprocess
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

base = Path(tempfile.mkdtemp(prefix='lec-real117-'))
config = base / 'config'
config.mkdir()
proj = base / '통화정책'
DOC = """# 주요국 통화정책

본문 문단이다. 정책금리는 2026년에 더 내린다.

표 1. 주요국 정책금리 (연말 기준, %)

| 구분 | 2024 | 2025 |
|---|---:|---:|
| 미국 | 4.50 | 3.75 |
| 한국 | 3.00 | 2.50 |
주: 2026년은 각 기관 전망의 중간값이며, 미국은 연방기금금리 목표 범위의 상단이다
자료: 각국 중앙은행 (2025.11)

표 2. 주요 통화의 달러 대비 변동률 (2025년 말 대비, %)

| 통화 | 변동률 |
|---|---:|
| 엔 | -3.1 |

자료: 국제금융센터 (2025.12)
"""
DECK = """---
marp: true
---

# 발표

---

## 금리

::: a
**정책금리 (%)**

| 구분 | 2025 |
|---|---:|
| 미국 | 3.75 |
자료: 각국 중앙은행
:::
"""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


def read(path: Path) -> str:
    for _ in range(50):
        try:
            return path.read_text(encoding='utf-8')
        except OSError:   # 앱이 파일을 바꿔 끼우는 순간
            time.sleep(0.05)
    return path.read_text(encoding='utf-8')


write(proj / '보고서.md', DOC)
write(proj / '발표.md', DECK)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'theme': 'default', 'toc_visible': False, 'work_alerts': False}), encoding='utf-8')
R.mark_seen(config)
BOXES = """() => [...document.querySelectorAll('#lec-view .lec-exhibit.lec-ex-table')].map((box) => { const t = box.querySelector('table'); const cap = box.querySelector('.lec-caption');
  const cs = getComputedStyle(cap); const g = document.createRange(); g.selectNodeContents(cap);
  return { rows: [...t.tBodies[0].rows].map((r) => r.cells[0].textContent.trim()), col0: Math.round(t.tHead.rows[0].cells[0].getBoundingClientRect().width),
    srcs: [...box.querySelectorAll(':scope > p.lec-source')].map((p) => [p.textContent.trim().slice(0, 3), getComputedStyle(p).backgroundColor]),
    cap: parseFloat(cs.fontSize), weight: +cs.fontWeight, lines: Math.round(cap.getBoundingClientRect().height / parseFloat(cs.lineHeight)),
    capW: Math.round(g.getBoundingClientRect().width), tableW: Math.round(t.getBoundingClientRect().width) }; })"""
BODY = "() => parseFloat(getComputedStyle(document.querySelector('#lec-view > p')).fontSize)"
EDITING = "() => [...document.querySelectorAll('#lec-view .lec-line-edit')].map((e) => e.textContent)"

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

        print('[표에 붙여 쓴 주·자료 (D227)·캡션 (D228)]')
        R.open_doc(page, '보고서.md')
        R.wait(lambda: len(page.evaluate(BOXES)) == 2, 20)
        t1, t2 = page.evaluate(BOXES)
        body = page.evaluate(BODY)
        R.check('주·자료는 표의 행이 아니다 — 본문 행 둘, 표 아래의 글 둘, 배경 없음', t1['rows'] == ['미국', '한국'] and t1['srcs'] == [['주: ', 'rgba(0, 0, 0, 0)'], ['자료:', 'rgba(0, 0, 0, 0)']], t1)
        R.check('— 첫 열이 긴 주 때문에 넓어지지 않는다', t1['col0'] < 140, t1['col0'])
        R.check('캡션은 본문보다 조금 작고 굵게', all(body * 0.9 < x['cap'] < body and x['weight'] >= 600 for x in (t1, t2)), (body, t1['cap'], t2['cap']))
        R.check('— 좁은 표보다 긴 캡션도 한 줄', t2['lines'] == 1 and t2['capW'] > t2['tableW'] + 40, t2)
        page.emulate_media(media='print')
        page.wait_for_timeout(300)
        pr = page.evaluate(BOXES)
        page.emulate_media(media='screen')
        R.check('인쇄 — 캡션 10pt, 주·자료는 표 밖', abs(pr[0]['cap'] - 10 * 4 / 3) < 0.6 and pr[0]['rows'] == ['미국', '한국'] and len(pr[0]['srcs']) == 2, pr[0])

        page.locator('#lec-view p.lec-source', has_text='각국 중앙은행').click()
        page.keyboard.press('F2')
        R.wait(lambda: page.evaluate(EDITING) == ['자료: 각국 중앙은행 (2025.11)'], 10)
        R.check('자료 줄을 F2 — 글 줄 하나로 열린다', page.evaluate(EDITING) == ['자료: 각국 중앙은행 (2025.11)'], page.evaluate(EDITING))
        page.keyboard.press('End')
        page.keyboard.type(', 3쪽')
        page.keyboard.press('Enter')
        want = DOC.replace('(2025.11)\n', '(2025.11), 3쪽\n')
        R.check('— Enter: 실제 파일의 그 줄만 바뀐다', R.wait(lambda: read(proj / '보고서.md') == want, 10), read(proj / '보고서.md')[:600])
        page.wait_for_timeout(600)
        page.locator('#lec-view p.lec-source', has_text='각국 중앙은행').click()
        page.keyboard.press('Alt+ArrowUp')
        page.keyboard.press('Alt+ArrowUp')
        note = '주: 2026년은 각 기관 전망의 중간값이며, 미국은 연방기금금리 목표 범위의 상단이다'
        moved = want.replace(f'{note}\n자료: 각국 중앙은행 (2025.11), 3쪽\n', f'자료: 각국 중앙은행 (2025.11), 3쪽\n{note}\n')
        R.check('자료 줄에서 Alt+↑ 두 번 — 주 줄과 차례만 바뀐다 (표·캡션은 그대로)', R.wait(lambda: read(proj / '보고서.md') == moved, 10), read(proj / '보고서.md')[:600])
        R.wait(lambda: page.evaluate(BOXES) and page.evaluate(BOXES)[0]['srcs'][0][0] == '자료:', 10)
        R.check('— 화면도 자료 줄이 먼저, 표는 그대로', page.evaluate(BOXES)[0]['srcs'][0][0] == '자료:' and page.evaluate(BOXES)[0]['rows'] == ['미국', '한국'], page.evaluate(BOXES)[0])

        print('[모아 보기의 슬라이드 칸 표]')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('parts', { path: '', kind: 'table' }))")
        got = R.wait(lambda: page.evaluate("""() => { const c = [...document.querySelectorAll('#lec-view .pv-chunk')].find((e) => e.dataset.doc === '발표.md');
          const t = c?.querySelector('.pv-body table'); return t ? { cap: c.querySelector('.pv-body .lec-caption')?.textContent.trim() || '', rows: [...t.tBodies[0].rows].map((r) => r.cells[0].textContent.trim()),
          src: [...c.querySelectorAll('.pv-body .lec-source')].map((p) => p.textContent.trim()).join(' / ') } : null; }"""), 30)
        R.check('굵은 한 줄 캡션과 표, 자료 줄 — 칸 표시(:::)가 섞이지 않는다', got == {'cap': '정책금리 (%)', 'rows': ['미국'], 'src': '자료: 각국 중앙은행'}, got)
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
