"""시나리오 — 연구원의 사흘: 한 일(D218) · 리서치 지도(D219) · 근거(D220)를 함께. Claude Code 의 기록과 근거함은 점검이 파일로 흉내 낸다.
그제: 새 리서치(지도를 만듦)·자료 조사(시장 동향 문서). 어제: Q1 조사(분석 문서, 지도를 고침), 사람이 담기(근거함 — 그 리서치에). 오늘: 종합(지도의 답), 보고서.
1. 한 일로 사흘을 되짚는다 — 날마다 세션과 그 세션이 만들고 고친 문서, 거르기로 '보고서' 를 찾아 연다.
2. 한 일에서 지도를 열면 막대 — 연결·근거 n, 종합 요청에 연결과 근거함이 함께.
3. 근거로 쓴 분석 문서를 열면 상태줄 '리서치 1' 로 지도에 돌아온다.
4. 사이드바 리서치 탭 — 리서치 줄 아래 근거함, 담기(Alt+C)는 지금 리서치의 근거함에.
5. 지도의 이름을 Lectern 에서 바꾸면 근거함의 짝이 따라간다 (분류 전으로 떨어지지 않는다).
6. 지도가 없어지면(밖에서 지움) 그 근거함은 분류 전 — 리서치에 다시 붙인다."""
import ctypes
import json
import os
import tempfile
import traceback
from ctypes import wintypes
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen116-'))
proj = base / '원자재'
home = base / 'home'
config = base / 'config'
TODAY = date.today()
D2, D1 = TODAY - timedelta(days=2), TODAY - timedelta(days=1)


def at(d: date, h: int, m: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, h, m)


def write(path: Path, text: str, made: datetime | None = None, mod: datetime | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    if mod:
        os.utime(path, (mod.timestamp(), mod.timestamp()))
    if (made or mod) and os.name == 'nt':
        k = ctypes.windll.kernel32
        k.CreateFileW.restype = wintypes.HANDLE
        h = k.CreateFileW(str(path), 0x100, 0x7, None, 3, 0x80, None)
        ft = int(((made or mod).timestamp() + 11644473600) * 10_000_000)
        c = wintypes.FILETIME(ft & 0xFFFFFFFF, ft >> 32)
        k.SetFileTime(wintypes.HANDLE(h), ctypes.byref(c), None, None)
        k.CloseHandle(wintypes.HANDLE(h))
    return path


MAP = """---
lectern: research
question: 3분기 구리 구매를 앞당겨야 하나?
---

# 구리 구매 시점

## 평가 기준
- 재고와 가격 전망 범위로

## 하위 질문
- Q1 가격 흐름 — [분석](분석/q1.md), [시장 동향](시장-동향.md)
- Q2 공급 — [시장 동향](시장-동향.md)

## 답
- Q1 오름세가 둔해진다 ([분석](분석/q1.md))

## 산출물
- [보고서](보고서.md)
"""
write(proj / '시장-동향.md', '# 구리 시장 동향\n\n재고가 줄었다.\n\n공급 차질은 7월에 풀렸다.\n', made=at(D2, 10, 30), mod=at(D2, 10, 40))
write(proj / '구리-구매.md', MAP, made=at(D2, 10, 5), mod=at(TODAY, 0, 45))
write(proj / '분석' / 'q1.md', '# Q1 가격 분석\n\n6월 고점 뒤 둔화.\n', made=at(D1, 14, 10), mod=at(D1, 14, 30))
write(proj / '보고서.md', '# 3분기 구리 구매 보고서\n\n앞당기기를 권한다.\n', made=at(TODAY, 0, 30), mod=at(TODAY, 0, 40))
write(proj / '회의메모.md', '# 회의 메모\n\n팀장 의견.\n', made=at(D2, 9), mod=at(D1, 17))
box = proj / '.lectern' / 'clips' / '구리-근거.md'
write(box, '<!-- lectern-clips: read and written by Lectern, safe to edit by hand. Relative paths in a piece are relative to its source document (path=) -->\n'
      f'<!-- lectern-research path={quote("구리-구매.md", safe="")} -->\n# 구리 구매 근거\n\n'
      f'<!-- lectern-clip id=c1 path={quote("시장-동향.md", safe="")} line=3 end=3 kind=block at={D1.isoformat()} -->\n## 재고 감소\n<!-- lectern-clip-text -->\n재고가 줄었다.\n<!-- /lectern-clip -->\n')

enc = ''.join(ch if ch.isascii() and ch.isalnum() else '-' for ch in str(proj))
iso_z = lambda dt: dt.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')   # noqa: E731


def human(text, when, sid):
    return {'type': 'user', 'cwd': str(proj), 'sessionId': sid, 'timestamp': iso_z(when), 'origin': {'kind': 'human'}, 'message': {'role': 'user', 'content': text}}


def wrote(rel, when, sid, kind='create'):
    return {'type': 'user', 'cwd': str(proj), 'sessionId': sid, 'timestamp': iso_z(when), 'message': {'role': 'user', 'content': [{'type': 'tool_result', 'content': 'ok'}]},
            'toolUseResult': {'type': kind, 'filePath': str(proj / rel), 'content': '', 'structuredPatch': []}}


S = {
    's-d2': ('새 리서치와 시장 조사', [human('새 리서치 시작 — 3분기 구리 구매를 앞당겨야 하나?', at(D2, 10), 's-d2'), wrote('구리-구매.md', at(D2, 10, 5), 's-d2'),
                               human('시장 동향을 정리해 줘', at(D2, 10, 20), 's-d2'), wrote('시장-동향.md', at(D2, 10, 30), 's-d2')]),
    's-d1': ('Q1 가격 조사', [human('구리-구매.md 의 Q1 을 조사해 줘', at(D1, 14), 's-d1'), wrote('분석/q1.md', at(D1, 14, 10), 's-d1'), wrote('구리-구매.md', at(D1, 14, 20), 's-d1', 'update')]),
    's-d0': ('종합과 보고서', [human('구리-구매.md 의 질문에 답해 줘', at(TODAY, 0, 10), 's-d0'), wrote('구리-구매.md', at(TODAY, 0, 20), 's-d0', 'update'),
                          human('보고서를 써 줘', at(TODAY, 0, 25), 's-d0'), wrote('보고서.md', at(TODAY, 0, 30), 's-d0')]),
}
d = home / '.claude' / 'projects' / enc
d.mkdir(parents=True)
for sid, (title, rows) in S.items():
    (d / f'{sid}.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows + [{'type': 'ai-title', 'aiTitle': title, 'sessionId': sid}]), encoding='utf-8')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

READY = "() => { const v = window.__S?.pane?.view; return !!v?.classList.contains('act-view') && v.dataset.state === 'ready'; }"
V = "const V = () => (window.__S?.pane?.view?.classList.contains('act-view') ? window.__S.pane.view : document.createElement('div'));"
DAYS = "() => { " + V + " return [...V().querySelectorAll('.act-day')].map((d) => [d.dataset.day, [...d.querySelectorAll('.act-sess')].map((s) => s.querySelector('.act-stitle').textContent + ': ' + [...s.querySelectorAll('.act-file')].map((f) => f.querySelector('.act-op').textContent + ' ' + f.dataset.path).join(', '))]); }"
BAR = "() => { const v = window.__S?.pane?.scroller?.querySelector(':scope > .rs-bar'); return v ? { links: v.querySelector('.rs-links').textContent, ev: v.querySelector('.rs-evidence').textContent, gaps: [...v.querySelectorAll('.rs-gap')].map((g) => g.textContent) } : null; }"
GROUPS = "() => [...document.querySelectorAll('#lec-basket-list .row')].map((r) => (r.classList.contains('bk-group') ? 'G:' : r.classList.contains('bk-box') ? 'B:' : 'I:') + (r.querySelector('.label')?.textContent || ''))"
VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
ST = "() => { const b = document.querySelector('#lec-st-research'); return b && !b.hidden ? b.textContent.trim() : ''; }"


def loaded(page):
    page.wait_for_timeout(150)
    return until(page, lambda: page.evaluate(READY), ms=15000)


def open_doc(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'doc|{path}', ms=10000)
    page.wait_for_timeout(300)


server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")

        print('[1. 한 일로 사흘을 되짚는다]')
        page.click('#lec-btn-activity')
        loaded(page)
        page.click('.act-view:visible .act-range button[data-range="month"]')
        loaded(page)
        days = dict(page.evaluate(DAYS))
        if TODAY.day < 3:
            print('  (달 초 — 그제가 이번 달 밖이라 오늘만 본다)')
        else:
            check('그제: 새 리서치 — 지도와 시장 동향을 만듦', days.get(D2.isoformat()) == ['새 리서치와 시장 조사: 만듦 구리-구매.md, 만듦 시장-동향.md'], days.get(D2.isoformat()))
            check('어제: Q1 조사 — 분석을 만들고 지도를 고침', days.get(D1.isoformat()) == ['Q1 가격 조사: 만듦 분석/q1.md, 고침 구리-구매.md'], days.get(D1.isoformat()))
        check('오늘: 종합과 보고서', days.get(TODAY.isoformat()) == ['종합과 보고서: 고침 구리-구매.md, 만듦 보고서.md'], days.get(TODAY.isoformat()))
        page.fill('.act-view:visible .act-filter', '보고서')
        expect(page, "거르기 '보고서' — 오늘의 세션만", lambda: [k for k, v in page.evaluate(DAYS) if v] == [TODAY.isoformat()], lambda: page.evaluate(DAYS))
        page.locator('.act-view:visible .act-file[data-path="보고서.md"] .act-go').first.click()
        expect(page, '찾은 보고서를 연다', lambda: page.evaluate(VIEW) == 'doc|보고서.md')
        page.keyboard.press('Alt+ArrowLeft')
        loaded(page)
        page.fill('.act-view:visible .act-filter', '')

        print('[2. 한 일에서 지도로 — 막대와 종합 요청]')
        page.locator('.act-view:visible .act-file[data-path="구리-구매.md"] .act-go').first.click()
        bar = until(page, lambda: page.evaluate(BAR), ms=10000)
        check('지도 막대 — 연결 3·근거 1·빈 곳 없음', bar == {'links': '연결 3', 'ev': '근거 1', 'gaps': []}, bar)
        page.click('.rs-bar:visible .rs-ask')
        page.locator('#lec-menu button[data-i]', has_text='종합 요청').click()
        got = page.evaluate('() => window.__pasted')[-1]
        check('종합 요청 — 연결 셋과 근거함', all(x in got for x in ('@분석/q1.md', '@시장-동향.md', '@보고서.md', '@.lectern/clips/구리-근거.md')), got)

        print("[3. 근거로 쓴 문서에서 지도로 — 상태줄 '리서치 1']")
        open_doc(page, '분석/q1.md')
        expect(page, '분석 문서 — 리서치 1', lambda: page.evaluate(ST) == '리서치 1')
        page.click('#lec-st-research')
        page.locator('#lec-menu button[data-i]', has_text='구리 구매 시점').click()
        expect(page, '누르면 그 지도의 그 줄로', lambda: page.evaluate(VIEW) == 'doc|구리-구매.md' and page.evaluate('() => window.__S.pane?.here?.line') == 12, lambda: [page.evaluate(VIEW), page.evaluate('() => window.__S.pane?.here?.line')])

        print('[4. 사이드바 리서치 탭 — 담기는 지금 리서치의 근거함에]')
        page.click('#lec-sidebar [data-tab="basket"]')
        rows = until(page, lambda: page.evaluate(GROUPS) or None, ms=10000)
        check('리서치 줄 아래 근거함 — 분류 전은 없다', rows and rows[:2] == ['G:구리 구매 시점', 'B:구리 구매 근거'] and not any(r == 'G:분류 전' for r in rows), rows)
        page.locator('#lec-basket-list .bk-group', has_text='구리 구매 시점').locator('.bk-here').click()
        open_doc(page, '시장-동향.md')
        page.locator('#lec-view p', has_text='공급 차질').click()
        page.keyboard.press('Alt+c')
        expect(page, 'Alt+C — 지금 리서치의 근거함에', lambda: '공급 차질은 7월에 풀렸다.' in box.read_text(encoding='utf-8'))
        open_doc(page, '구리-구매.md')
        expect(page, '막대의 근거 2', lambda: (page.evaluate(BAR) or {}).get('ev') == '근거 2', lambda: page.evaluate(BAR))

        print('[5. 지도의 이름을 바꾸면 근거함이 따라간다]')
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('rename', { path: '구리-구매.md' }))")
        page.wait_for_selector('#lec-rename:not([hidden])')
        page.fill('#lec-rename-input', '구리-구매-시점.md')
        page.keyboard.press('Enter')
        expect(page, '근거함 파일의 머리 줄이 새 이름으로', lambda: quote('구리-구매-시점.md', safe='') in box.read_text(encoding='utf-8'), lambda: box.read_text(encoding='utf-8')[:300], ms=10000)
        expect(page, '리서치 탭 — 분류 전으로 떨어지지 않는다', lambda: (g := page.evaluate(GROUPS)) and g[:2] == ['G:구리 구매 시점', 'B:구리 구매 근거'] and 'G:분류 전' not in g, lambda: page.evaluate(GROUPS), ms=15000)

        print('[6. 지도가 없어지면 분류 전 — 다시 붙인다]')
        (proj / '구리-구매-시점.md').unlink()
        expect(page, '지도를 밖에서 지우면 근거함은 분류 전', lambda: (g := page.evaluate(GROUPS)) and g[:2] == ['G:분류 전', 'B:구리 구매 근거'], lambda: page.evaluate(GROUPS), ms=15000)
        write(proj / '새-지도.md', '---\nlectern: research\nquestion: 다시 세운 질문\n---\n\n# 새 지도\n')
        until(page, lambda: any(r == 'G:새 지도' for r in page.evaluate(GROUPS)), ms=15000)
        page.locator('#lec-basket-list .bk-box', has_text='구리 구매 근거').click(button='right')
        page.locator('#lec-menu button[data-i]', has_text='리서치에 붙이기…').click()
        page.locator('#lec-menu button[data-i]', has_text='새 지도').click()
        expect(page, '다시 붙이면 그 리서치 아래로', lambda: (g := page.evaluate(GROUPS)) and g[:2] == ['G:새 지도', 'B:구리 구매 근거'], lambda: page.evaluate(GROUPS), ms=10000)
        check('조각은 그대로 둘', box.read_text(encoding='utf-8').count('<!-- lectern-clip ') == 2)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
