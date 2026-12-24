"""0.144.0 사람 시나리오 둘 — 여러 사람이 여러 방식으로 쓴 글을 마인드맵에서 손보는 팀장의 오후 (마인드맵에서 고치기 D264).

1. 워드에서 온 글 — 줄바꿈이 CRLF 이고 맨 앞에 BOM. 항목을 옮기고 고쳐도 줄바꿈과 BOM 은 그대로, 고친 줄만 바뀐다.
2. □·○·-·· 보고 — 레벨을 바꾸면 글머리 글자가 따라가고, 다른 절의 - 목록으로 끌면 그 목록의 모양이 된다.
3. 회의록 — 할 일(체크가 따라간다)·번호 목록(번호가 다시)·강조글·박스글. 강조글은 옮기기만, 글은 글에서.
4. 각주와 주석 — 각주가 있는 항목을 지우면 남은 각주를 알린다. 각주는 문서 끝을 지킨다. 항목 위에 남긴 주석은 제자리에 남는다 (어느 항목의 것인지 알 수 없다).
5. 이상한 글 — 밑줄로 만든 제목, 제목 없는 글, 제목뿐인 글, 빈 글, 같은 이름의 가지가 여럿, 머리 설정만 있는 글. 고치거나, 까닭을 말하고 그대로 둔다.
6. 넣는 글이 이상할 때 — 여러 줄을 붙여 넣는다, '- '·'# ' 로 시작하는 글, 아주 긴 글, 이모지, 태그 조각. 문서가 깨지지 않는다.
7. 2,400줄 문서 — 옮기기·고치기가 굼뜨지 않다. 화면이 뛰지 않는다.
8. 아무거나 막 누른다 — 키 200번. 문서가 성하고 되돌리면 처음으로."""
import json
import random
import re
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen144b-'))
proj = base / '회의 자료'
config = base / 'config'
proj.mkdir()
config.mkdir()
DOCS = {}


def put(rel, text, enc='utf-8', nl='\n'):
    (proj / rel).write_bytes(text.replace('\n', nl).encode(enc))
    DOCS[rel] = text


put('워드.md', '# 워드에서 온 글\n\n## 하나\n\n- 가\n- 나\n- 다\n\n## 둘\n\n글이다.\n', 'utf-8-sig', '\r\n')
put('네모.md', '# 주간 보고\n\n## 실적\n\n□ 매출이 늘었음\n○ 국내가 이끎\n- 서울 12%\n- 부산 8%\n○ 해외는 그대로\n\n## 계획\n\n- 신규 거래처\n  - 두 곳\n- 단가 협의\n')
put('회의록.md', '# 회의록\n\n## 할 일\n\n- [x] 견적 받기\n- [ ] 계약서 보기\n- [ ] 일정 잡기\n\n## 차례\n\n1. 여는 말\n2. 보고\n   - 재고\n3. 토론\n\n> [!NOTE]\n> 다음 회의는 화요일이다.\n\n## 붙임\n\n<!-- box -->\n**박스 1. 용어**\n\n- 톤\n- 온스\n<!-- /box -->\n')
put('각주.md', '# 각주 있는 글\n\n## 본문\n\n- 값이 올랐음[^1]\n<!-- 확인: 이 숫자 다시 볼 것 -->\n- 재고가 줄었음[^2]\n- 끝말임\n\n## 뒤\n\n글이다.\n\n[^1]: 거래소 자료.\n[^2]: 월보.\n')
put('밑줄.md', '밑줄 제목\n===\n\n둘째\n---\n\n- 가\n- 나\n')
put('제목없음.md', '첫 문단이다. 이어진다.\n\n- 하나\n- 둘\n')
put('제목뿐.md', '# 제목뿐\n')
put('빈글.md', '')
put('같은이름.md', '# 같은 이름\n\n## 절\n\n- 항목\n- 항목\n- 항목\n\n## 절\n\n- 항목\n')
put('설정만.md', '---\ntitle: 설정\n---\n')
put('긴글.md', '# 긴 글\n\n' + '\n'.join(f'## {i}. 절 {i}\n\n' + '\n'.join(f'- 항목 {i}-{j}' for j in range(1, 28)) + '\n' for i in range(1, 81)))
put('막.md', '# 막 누르기\n\n머리말이다.\n\n## 1. 가\n\n- 하나\n  - 하나의 하나\n- 둘\n- 셋\n\n표 1. 값\n\n| a | b |\n|---|---:|\n| x | 1 |\n\n자료: 곳\n\n## 2. 나\n\n1. 첫째\n2. 둘째\n\n### 2.1 다\n\n□ 큰\n○ 작은\n\n> 인용이다.\n\n## 3. 라\n\n끝이다.\n')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'docmap': 'map', 'toc_visible': False}, ensure_ascii=False), encoding='utf-8')

NOW = """() => { const p = window.__S?.pane; const m = p?.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling') || !m.mm?.state?.data || m.querySelector('.dm-gone')) return null;
  const of = (e) => { const c = e.cloneNode(true); c.querySelectorAll('.dm-count').forEach((x) => x.remove()); return c.textContent.trim(); };
  return { nodes: [...m.querySelectorAll('.dm-n[data-i]')].sort((a, b) => a.dataset.i - b.dataset.i).map(of), sel: of(m.querySelector('.dm-n.sel') ?? document.createElement('i')), i: m.sel, edit: m.querySelector('.dm-edit textarea')?.value ?? null,
    t: m.querySelector('svg.dm-svg > g').getAttribute('transform') }; }"""
AT = "([text, n]) => { const e = [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].filter((x) => [x.textContent.replace(/^[^0-9A-Za-z가-힣]+/, ''), x.textContent.replace(/^\\d+[.)]\\s*/, '')].some((y) => y.startsWith(text)))[n]; const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }"
TOAST = "() => { const x = document.querySelector('#lec-toast'); return x && !x.hidden ? x.textContent : ''; }"
extra = []


def raw(rel):
    return (proj / rel).read_bytes()


def text(rel):
    return raw(rel).decode('utf-8-sig').replace('\r\n', '\n')


def steady(page):
    last = None
    for _ in range(60):
        page.wait_for_timeout(80)
        now = page.evaluate(NOW)
        if now and now == last:
            return now
        last = now
    return last


def go(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    until(page, f"() => window.__S.view?.path === {json.dumps(path)} && window.__S.pane.source?.path === {json.dumps(path)}", ms=15000)
    page.wait_for_timeout(150)
    page.click('#lec-docmap-mode [data-mode="map"]')
    steady(page)
    if page.locator('.lec-docmap:visible [data-dm-level="all"]').count():   # 한 수준뿐이면 단추가 없다
        page.click('.lec-docmap:visible [data-dm-level="all"]')
    return steady(page)


def pick(page, start, n=0):
    page.evaluate("() => window.__S.pane.docmap.box.focus()")
    page.evaluate("([t, n]) => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n:not(.dm-gone)')].filter((e) => [e.textContent.replace(/^[^0-9A-Za-z가-힣]+/, ''), e.textContent.replace(/^\\d+[.)]\\s*/, '')].some((x) => x.startsWith(t)))[n].click()", [start, n])
    return steady(page)


def drag(page, what, to, fy, n=0):
    a, b = page.evaluate(AT, [what, 0]), page.evaluate(AT, [to, n])
    page.mouse.move(a[0] + 10, a[1] + a[3] / 2)
    page.mouse.down()
    page.mouse.move(b[0] + b[2] / 2, b[1] - 20, steps=4)
    page.mouse.move(b[0] + b[2] / 2, b[1] + b[3] * fy, steps=4)
    page.wait_for_timeout(80)
    page.mouse.up()


def write(page, words, key='Enter', end='Enter'):
    page.keyboard.press(key)
    until(page, lambda: (page.evaluate(NOW) or {}).get('edit') is not None)
    if key == 'Enter':
        page.keyboard.press('Control+a')
    page.keyboard.insert_text(words)
    page.keyboard.press(end)


def same(page, name, rel, want):
    ok = until(page, lambda: text(rel) == want, ms=5000)
    check(name, ok, '\n'.join(f'{a!r}  <- {b!r}' for a, b in zip(want.split('\n'), text(rel).split('\n')) if a != b)[:600] or text(rel)[-200:])
    return steady(page)


server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url)
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.on('pageerror', lambda e: extra.append(str(e)[:300]))
        page.on('console', lambda m: extra.append(m.text[:200]) if m.type == 'error' and 'attribute' in m.text else None)   # 그림의 자리가 NaN 이면
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")

        print('[1. 워드에서 온 글]')
        D = DOCS['워드.md']
        go(page, '워드.md')
        pick(page, '다')
        page.keyboard.press('Alt+ArrowUp')
        same(page, '항목을 올린다', '워드.md', D.replace('- 나\n- 다', '- 다\n- 나'))
        write(page, '다 — 고침')
        same(page, '글을 고친다', '워드.md', D.replace('- 나\n- 다', '- 다 — 고침\n- 나'))
        r = raw('워드.md')
        check('BOM 과 CRLF 가 그대로', r.startswith(b'\xef\xbb\xbf') and r.count(b'\n') == r.count(b'\r\n') == D.count('\n'), r[:60])

        print('[2. 네모 보고]')
        D = DOCS['네모.md']
        go(page, '네모.md')
        pick(page, '부산')
        page.keyboard.press('Shift+Tab')
        same(page, '밖으로 — - 가 ○ 로', '네모.md', D.replace('- 부산 8%', '○ 부산 8%'))
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '네모.md', D)
        drag(page, '국내가', '단가 협의', 0.9)
        same(page, '- 목록으로 끌면 그 모양으로 (하위도)', '네모.md', D.replace('○ 국내가 이끎\n- 서울 12%\n- 부산 8%\n', '').rstrip('\n') + '\n- 국내가 이끎\n  - 서울 12%\n  - 부산 8%\n')
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '네모.md', D)
        drag(page, '신규', '해외는', 0.9)
        same(page, '□·○ 목록으로 끌면 글머리 글자로', '네모.md', D.replace('- 신규 거래처\n  - 두 곳\n', '').replace('○ 해외는 그대로\n', '○ 해외는 그대로\n○ 신규 거래처\n- 두 곳\n'))
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '네모.md', D)

        print('[3. 회의록]')
        D = DOCS['회의록.md']
        go(page, '회의록.md')
        pick(page, '견적')
        page.keyboard.press('Alt+ArrowDown')
        page.keyboard.press('Alt+ArrowDown')
        same(page, '체크한 할 일이 체크째 맨 아래로', '회의록.md', D.replace('- [x] 견적 받기\n', '').replace('- [ ] 일정 잡기\n', '- [ ] 일정 잡기\n- [x] 견적 받기\n'))
        write(page, '초대장', 'Shift+Enter')
        same(page, '새 할 일은 빈 칸', '회의록.md', D.replace('- [x] 견적 받기\n', '').replace('- [ ] 일정 잡기\n', '- [ ] 일정 잡기\n- [x] 견적 받기\n- [ ] 초대장\n'))
        for _ in range(3):
            page.keyboard.press('Control+z')
        same(page, '되돌리기 셋', '회의록.md', D)
        pick(page, '토론')
        page.keyboard.press('Alt+ArrowUp')
        same(page, '번호 목록 — 번호가 다시', '회의록.md', D.replace('2. 보고\n   - 재고\n3. 토론', '2. 토론\n3. 보고\n   - 재고'))
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '회의록.md', D)
        pick(page, '다음 회의는')
        page.keyboard.press('Enter')
        page.wait_for_timeout(500)
        check('강조글에서 Enter 는 글로 데려간다', page.evaluate(NOW)['edit'] is None and page.evaluate("() => document.querySelector('#lec-docmap-mode [aria-pressed=\"true\"]').dataset.mode") == 'split')
        page.keyboard.press('Escape')
        page.click('#lec-docmap-mode [data-mode="map"]')
        steady(page)
        drag(page, '다음 회의는', '할 일', 0.5)
        note = '> [!NOTE]\n> 다음 회의는 화요일이다.\n'
        same(page, '강조글을 다른 절로', '회의록.md', D.replace('\n' + note, '').replace('- [ ] 일정 잡기\n', '- [ ] 일정 잡기\n\n' + note))
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '회의록.md', D)
        pick(page, '톤')
        write(page, '파운드', 'Shift+Enter')
        same(page, '박스글 안에 새 항목', '회의록.md', D.replace('- 톤\n', '- 톤\n- 파운드\n'))
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '회의록.md', D)
        drag(page, '박스 1.', '차례', 0.5)
        ok = until(page, lambda: text('회의록.md').index('<!-- box -->') < text('회의록.md').index('## 붙임'), ms=4000)
        t = text('회의록.md')
        check('박스글을 통째로 — 여는 줄과 닫는 줄까지', ok and '<!-- box -->\n**박스 1. 용어**\n\n- 톤\n- 온스\n<!-- /box -->' in t, t[-260:])
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '회의록.md', D)

        print('[4. 각주와 주석]')
        D = DOCS['각주.md']
        go(page, '각주.md')
        pick(page, '재고가')
        page.keyboard.press('Alt+ArrowDown')
        same(page, '주석 아래의 항목을 옮긴다 — 주석은 제자리에', '각주.md', D.replace('- 재고가 줄었음[^2]\n- 끝말임\n', '- 끝말임\n- 재고가 줄었음[^2]\n'))
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '각주.md', D)
        pick(page, '값이')
        page.keyboard.press('Delete')
        expect(page, '남은 각주를 알린다', lambda: '각주 1개' in page.evaluate(TOAST), lambda: page.evaluate(TOAST))
        check('각주의 글은 문서 끝에 그대로', text('각주.md').endswith('[^1]: 거래소 자료.\n[^2]: 월보.\n') and '값이 올랐음' not in text('각주.md'), text('각주.md')[-80:])
        steady(page)
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '각주.md', D)
        pick(page, '본문')
        page.keyboard.press('Alt+ArrowDown')
        ok = until(page, lambda: text('각주.md').index('## 뒤') < text('각주.md').index('## 본문'), ms=4000)
        check('절을 맨 뒤로 보내도 각주가 끝', ok and text('각주.md').endswith('[^1]: 거래소 자료.\n[^2]: 월보.\n'), text('각주.md')[-160:])
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '각주.md', D)

        print('[5. 이상한 글]')
        D = DOCS['밑줄.md']
        go(page, '밑줄.md')
        pick(page, '가')
        page.keyboard.press('Alt+ArrowDown')
        same(page, '밑줄 제목 아래의 항목은 옮긴다', '밑줄.md', D.replace('- 가\n- 나', '- 나\n- 가'))
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '밑줄.md', D)
        pick(page, '둘째')
        page.keyboard.press('Alt+Shift+ArrowRight')
        page.wait_for_timeout(500)
        check('밑줄 제목은 까닭을 말하고 그대로', text('밑줄.md') == D and page.evaluate(TOAST) != '', page.evaluate(TOAST))
        D = DOCS['제목없음.md']
        go(page, '제목없음.md')
        pick(page, '제목없음')
        write(page, '이제 제목이 있는 글')
        same(page, '파일 이름이 가운데인 글 — 가운데를 고치면 제목이 생긴다', '제목없음.md', '# 이제 제목이 있는 글\n\n' + D)
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '제목없음.md', D)
        pick(page, '둘')
        write(page, '셋', 'Shift+Enter')
        same(page, '항목은 더한다', '제목없음.md', D + '- 셋\n')
        go(page, '제목뿐.md')
        pick(page, '제목뿐')
        write(page, '첫 항목', 'Shift+Enter')
        ok = until(page, lambda: '첫 항목' in text('제목뿐.md'), ms=4000)
        steady(page)
        check('제목뿐인 글에 첫 가지', ok and text('제목뿐.md').startswith('# 제목뿐\n\n'), text('제목뿐.md'))
        go(page, '빈글.md')
        pick(page, '빈글')
        write(page, '빈 글의 제목')
        same(page, '빈 글에 제목', '빈글.md', '# 빈 글의 제목\n')
        write(page, '첫 절', 'Shift+Enter')
        same(page, '빈 글에 첫 가지', '빈글.md', '# 빈 글의 제목\n\n## 첫 절\n')
        go(page, '설정만.md')
        pick(page, '설정만')
        write(page, '첫 줄', 'Shift+Enter')
        until(page, lambda: '첫 줄' in text('설정만.md'), ms=4000)
        steady(page)
        check('머리 설정은 맨 앞에 그대로', text('설정만.md').startswith('---\ntitle: 설정\n---\n') and '\n## 첫 줄' in text('설정만.md'), repr(text('설정만.md')))
        D = DOCS['같은이름.md']
        go(page, '같은이름.md')
        pick(page, '항목', 1)
        write(page, '가운데')
        now = same(page, '같은 이름 셋 가운데 둘째만', '같은이름.md', D.replace('- 항목\n- 항목\n- 항목', '- 항목\n- 가운데\n- 항목'))
        check('그것을 고른 채', now['sel'] == '가운데' and now['i'] == 3, (now['sel'], now['i']))
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '같은이름.md', D)
        pick(page, '항목', 0)
        page.keyboard.press('Alt+ArrowDown')
        page.wait_for_timeout(500)
        check('같은 이름끼리 자리를 바꾸면 글은 같다', text('같은이름.md') == D)

        print('[6. 넣는 글이 이상할 때]')
        D = DOCS['네모.md']
        go(page, '네모.md')
        pick(page, '단가')
        page.evaluate("() => navigator.clipboard.writeText('첫 줄\\r\\n  둘째 줄\\n\\n셋째 줄 ')")
        page.keyboard.press('Shift+Enter')
        until(page, lambda: page.evaluate(NOW)['edit'] is not None)
        page.keyboard.press('Control+v')
        page.wait_for_timeout(150)
        check('여러 줄을 붙이면 한 줄로 잇는다', page.evaluate(NOW)['edit'] == '첫 줄 둘째 줄 셋째 줄', page.evaluate(NOW)['edit'])
        page.keyboard.press('Enter')
        same(page, '한 항목으로 들어간다', '네모.md', D + '- 첫 줄 둘째 줄 셋째 줄\n')
        page.keyboard.press('Control+z')
        same(page, '되돌리기', '네모.md', D)
        for words in ['- 목록처럼', '# 제목처럼', '1. 번호처럼', '| 표 | 처럼 |', '<b>태그</b> <script>window.__hit=1</script>', '👨‍👩‍👧 가족 ==강조== `코드`', '```', '> 인용처럼', '$$', '가' * 3000]:
            pick(page, '단가')
            page.keyboard.press('Shift+Enter')
            until(page, lambda: page.evaluate(NOW)['edit'] is not None)
            page.keyboard.insert_text(words)
            page.keyboard.press('Enter')
            page.wait_for_timeout(450)
            t = text('네모.md')
            kept = (page.evaluate(NOW) or steady(page))['edit']
            fine = (t.startswith(D.rstrip('\n')) and words in t and kept is None) or (t == D and kept == words)
            check(f'{words[:14]!r} — 넣거나, 칸에 남기고 까닭을 말한다', fine, (t[len(D) - 10:][:120], kept and kept[:40], page.evaluate(TOAST)))
            if kept is not None:
                page.keyboard.press('Escape')
            if t != D:
                page.evaluate("() => window.__S.pane.docmap.box.focus()")
                page.keyboard.press('Control+z')
                until(page, lambda: text('네모.md') == D, ms=4000)
            steady(page)
        check('조각이 돌지 않는다', page.evaluate('() => window.__hit') is None)

        print('[7. 2,400줄]')
        go(page, '긴글.md')
        page.click('.lec-docmap:visible [data-dm-level="1"]')
        steady(page)
        pick(page, '40. 절')
        page.keyboard.press('Space')
        now = steady(page)
        pick(page, '항목 40-3')
        at = page.evaluate(AT, ['항목 40-3', 0])
        begin = time.monotonic()
        page.keyboard.press('Alt+ArrowUp')
        ok = until(page, lambda: '- 항목 40-1\n- 항목 40-3\n- 항목 40-2' in text('긴글.md'), ms=8000)
        spent = time.monotonic() - begin
        steady(page)
        to = page.evaluate(AT, ['항목 40-3', 0])
        check('옮기고 저장하기까지 2초 안', ok and spent < 2, round(spent, 2))
        check('화면이 뛰지 않는다', abs(to[0] - at[0]) < 60 and abs(to[1] - at[1]) < 120, (at, to))
        begin = time.monotonic()
        pick(page, '40. 절')
        page.keyboard.press('Alt+ArrowUp')
        ok = until(page, lambda: re.search(r'## 39\. 절 40\n', text('긴글.md')) and re.search(r'## 40\. 절 39\n', text('긴글.md')), ms=8000)
        check('절을 옮기면 번호 둘만 바뀐다', bool(ok) and len(re.findall(r'^## ', text('긴글.md'), re.M)) == 80, round(time.monotonic() - begin, 2))
        steady(page)

        print('[8. 막 누르기]')
        D = DOCS['막.md']
        rng = random.Random(144)
        go(page, '막.md')
        keys = ['ArrowDown', 'ArrowUp', 'ArrowRight', 'ArrowLeft', 'Alt+ArrowUp', 'Alt+ArrowDown', 'Tab', 'Shift+Tab', 'Alt+Shift+ArrowLeft', 'Alt+Shift+ArrowRight', 'Space', 'Home', 'End']
        words = lambda t: sorted(re.findall(r'[가-힣]+', re.sub(r'\d', '', t)))  # noqa: E731
        for k in range(160):
            page.keyboard.press(rng.choice(keys))
            if k % 9 == 0:
                page.wait_for_timeout(120)
        page.wait_for_timeout(1200)
        steady(page)
        t = text('막.md')
        check('160번 눌러도 글이 하나도 사라지거나 늘지 않았다', words(t) == words(D), (len(t), len(D)))
        check('마인드맵과 문서가 같다', page.evaluate("() => { const m = window.__S.pane.docmap.box; return m.lines.join('\\n') === window.__S.pane.source.lines.join('\\n'); }") and page.evaluate("() => window.__S.pane.source.lines.join('\\n')").rstrip('\n') == t.rstrip('\n'))
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        for _ in range(90):
            page.keyboard.press('Control+z')
        check('되돌리면 처음으로', until(page, lambda: text('막.md') == D, ms=20000), text('막.md')[:700])
        check('화면 오류가 없다', not extra, extra)
        b.close()
except Exception:
    traceback.print_exc()
    check('끝까지 돌았다', False)
finally:
    stop(server, base)
report()
