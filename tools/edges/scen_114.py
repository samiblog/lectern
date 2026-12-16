"""시나리오 — 0.114 한 일 (D218), 사람의 쓰임대로:
1. 업무 관리를 쓰던 사람이 새 판으로 — 설정 파일의 옛 값(work_kind·settings_section·doc_kinds 의 work, work_folders…)으로 켜도 오류 없이, 저장이 멈추지 않는다.
   있던 WORK.md 는 보통 문서, 그 안의 할 일은 '작업' › '할 일' 에. 설정 창은 '업무' 분류 없이 열린다.
2. 지난주에 한 일을 떠올리기 — 지난 주의 세션 둘(월·수), 낱말로 찾아 그 문서를 열고, Markdown 으로 복사해 주간 보고의 재료로.
3. 자정을 넘긴 세션 — 어제 밤의 요청, 오늘 새벽의 쓰기가 두 날에 나뉜다.
4. 큰 기록 — 대화 기록 25MB·파일 3000개의 프로젝트도 몇 초 안에, 두 번째는 기억으로 더 빨리.
5. 키보드만으로 — Tab 으로 파일 단추, Enter 로 연다. 좁은 창에서도 옆으로 넘치지 않는다.
6. 영어 화면 — Activity, 날짜·개수의 영어."""
import ctypes
import json
import os
import tempfile
import time
import traceback
from ctypes import wintypes
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen114-'))
proj = base / '원자재 리서치'
big = base / '큰 과제'
home = base / 'home'
config = base / 'config'
TODAY = date.today()
MON = TODAY - timedelta(days=TODAY.weekday() + 7)   # 지난 주 월요일
WED = MON + timedelta(days=2)
YESTERDAY = TODAY - timedelta(days=1)


def at(d: date, h: int, m: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, h, m)


def write(path: Path, text: str, mtime: datetime | None = None, created: datetime | None = None) -> Path:
    """만든 시각은 Windows 의 SetFileTime 으로 (실제로 그날 만든 파일처럼 — 주지 않으면 고친 시각과 같게)"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    if mtime:
        os.utime(path, (mtime.timestamp(), mtime.timestamp()))
        created = created or mtime
    if created and os.name == 'nt':
        k = ctypes.windll.kernel32
        k.CreateFileW.restype = wintypes.HANDLE
        h = k.CreateFileW(str(path), 0x100, 0x7, None, 3, 0x80, None)
        ft = int((created.timestamp() + 11644473600) * 10_000_000)
        c = wintypes.FILETIME(ft & 0xFFFFFFFF, ft >> 32)
        k.SetFileTime(wintypes.HANDLE(h), ctypes.byref(c), None, None)
        k.CloseHandle(wintypes.HANDLE(h))
    return path


enc = lambda p: ''.join(ch if ch.isascii() and ch.isalnum() else '-' for ch in str(p))   # noqa: E731
iso_z = lambda dt: dt.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')   # noqa: E731


def human(text, when, cwd, sid):
    return {'type': 'user', 'cwd': str(cwd), 'sessionId': sid, 'timestamp': iso_z(when), 'origin': {'kind': 'human'}, 'message': {'role': 'user', 'content': text}}


def wrote(path, when, cwd, sid, kind='create', body=''):
    return {'type': 'user', 'cwd': str(cwd), 'sessionId': sid, 'timestamp': iso_z(when), 'message': {'role': 'user', 'content': [{'type': 'tool_result', 'content': 'ok'}]},
            'toolUseResult': {'type': kind, 'filePath': str(path), 'content': body, 'structuredPatch': []}}


def session(folder: Path, sid: str, rows: list, title: str | None = None) -> None:
    d = home / '.claude' / 'projects' / enc(folder)
    d.mkdir(parents=True, exist_ok=True)
    if title:
        rows = rows + [{'type': 'ai-title', 'aiTitle': title, 'sessionId': sid}]
    with open(d / f'{sid}.jsonl', 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + '\n')


# 1. 업무 관리를 쓰던 프로젝트
write(proj / 'WORK.md', '---\nstatus: 진행\ndue: 2026-12-15\n---\n\n# 원자재 리서치\n\n## 할 일\n\n- [ ] 구리 초안 마감 정리\n\n## 일정\n\n- 2026-12-03 14:00 팀장 보고\n', at(MON, 8))
# 2. 지난 주 — 월: 구리 보고서를 만듦, 수: 리튬 메모를 만들고 구리 보고서를 고침
write(proj / '구리-관세.md', '# 구리 관세 영향\n\n본문\n', at(WED, 16), at(MON, 10, 20))
write(proj / '리튬-메모.md', '# 리튬 공급 메모\n', at(WED, 15), at(WED, 14, 10))
S_MON, S_WED, S_NIGHT = 'mon00000-0000-0000-0000-000000000001', 'wed00000-0000-0000-0000-000000000002', 'nit00000-0000-0000-0000-000000000003'
session(proj, S_MON, [human('구리 관세가 국내 제련에 주는 영향을 정리해 줘', at(MON, 10), proj, S_MON),
                      wrote(proj / '구리-관세.md', at(MON, 10, 20), proj, S_MON, 'create')], '구리 관세 보고서')
session(proj, S_WED, [human('리튬 공급 메모를 만들어 줘', at(WED, 14), proj, S_WED), wrote(proj / '리튬-메모.md', at(WED, 14, 10), proj, S_WED, 'create'),
                      human('구리 보고서에 리튬과 비교하는 절을 더해 줘', at(WED, 15, 50), proj, S_WED), wrote(proj / '구리-관세.md', at(WED, 16), proj, S_WED, 'update')], '리튬 메모와 비교')
# 3. 자정을 넘긴 세션
write(proj / '밤샘.md', '# 밤샘 정리\n', at(TODAY, 0, 10))
session(proj, S_NIGHT, [human('밤에 시킨 정리', at(YESTERDAY, 23, 50), proj, S_NIGHT), wrote(proj / '밤샘.md', at(TODAY, 0, 10), proj, S_NIGHT, 'create')])
# 4. 큰 과제 — 파일 3000개, 대화 기록 25MB (큰 도구 결과 줄)
for i in range(3000):
    write(big / f'자료{i // 100:02d}' / f'f{i:04d}.csv', 'a,b\n1,2\n', at(TODAY - timedelta(days=40), 9))
write(big / '요약.md', '# 큰 과제 요약\n')
S_BIG = 'big00000-0000-0000-0000-000000000004'
pad = 'x' * 50_000
rows = [human('큰 자료를 정리해 줘', at(TODAY, 1), big, S_BIG)]
rows += [wrote(big / '요약.md', at(TODAY, 1, 5), big, S_BIG, 'update', pad) for _ in range(500)]
session(big, S_BIG, rows, '큰 자료 정리')
big_mb = sum(f.stat().st_size for f in (home / '.claude' / 'projects' / enc(big)).glob('*.jsonl')) / 1e6

config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False, 'recent': [str(big)],
                                                'work_kind': 'work', 'docs_kind': 'work', 'settings_section': 'work', 'doc_kinds': ['work'],
                                                'work_folders': [str(proj)], 'work_home': str(base), 'work_alerts': True}), encoding='utf-8')

VIEW = "const V = () => (window.__S?.pane?.view?.classList.contains('act-view') ? window.__S.pane.view : document.createElement('div'));"
READY = "() => { const v = window.__S?.pane?.view; return !!v?.classList.contains('act-view') && v.dataset.state === 'ready'; }"
DAYS = "() => { " + VIEW + " return [...V().querySelectorAll('.act-day')].map((d) => d.dataset.day); }"
SESS = "(day) => { " + VIEW + " return [...V().querySelectorAll(`.act-day[data-day='${day}'] .act-sess`)].map((s) => [s.querySelector('.act-stitle').textContent, [...s.querySelectorAll('.act-file')].map((f) => f.querySelector('.act-op').textContent + ' ' + f.dataset.path).join(', ')]); }"
INFO = "() => { " + VIEW + " return V().querySelector('.act-info')?.textContent || ''; }"
VIEWPATH = "() => window.__S?.view?.path"


def loaded(page, ms=20000):
    page.wait_for_timeout(150)
    return until(page, lambda: page.evaluate(READY), ms=ms)


server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))

        def boot():
            page.goto(url)
            page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
            page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); })")

        boot()
        print('[1. 업무 관리를 쓰던 사람이 새 판으로]')
        state = page.evaluate("() => import('/static/js/api.js').then((m) => m.getJSON('/api/state')).then((d) => d.config_error || '')")
        check('옛 설정 값으로 켜도 설정 오류가 없다', not state, state)
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ theme: 'notion' }))")
        page.wait_for_timeout(300)
        saved = json.loads((config / 'config.json').read_text(encoding='utf-8'))
        check('저장이 멈추지 않고, 옛 값은 지금 값으로·옛 키는 빠진다', saved.get('theme') == 'notion' and saved.get('work_kind') == 'tasks' and saved.get('docs_kind') == 'all'
              and saved.get('doc_kinds') == [] and 'work_folders' not in saved and 'work_home' not in saved, {k: saved.get(k) for k in ('theme', 'work_kind', 'docs_kind', 'doc_kinds', 'work_folders')})
        check('WORK.md 는 문서 트리의 보통 문서', page.locator('#lec-tree .row[data-doc="WORK.md"]').count() == 1)
        page.click('#lec-work-head')
        kinds = page.evaluate("() => [...document.querySelectorAll('#lec-work .kind-head')].map((b) => b.dataset.kind)")
        check("'작업' 묶음은 형광펜·물음·할 일 셋 (D235)", kinds == ['marks', 'asks', 'tasks'], kinds)
        page.click('#lec-work .kind-head[data-kind="tasks"]')
        expect(page, "WORK.md 의 할 일은 '할 일' 에", lambda: '구리 초안 마감 정리' in page.inner_text('#lec-work-list'))
        page.click('#lec-work-head')
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        on = page.evaluate("() => document.querySelector('#lec-settings .set-nav button.on')?.dataset.set")
        check("설정 창은 '업무' 가 아니라 일반에서", on == 'general', on)
        page.keyboard.press('Escape')

        print('[2. 지난주에 한 일을 떠올리기]')
        page.click('#lec-btn-activity')
        loaded(page)
        page.click('.act-view:visible .act-range button[data-range="lastweek"]')
        loaded(page)
        days = page.evaluate(DAYS)
        # 월요일에 돌리면 어제(일요일) 밤의 요청도 지난 주다 — 그날도 든다 (2026-11-30 월요일에 찾음)
        want = sorted({WED, MON} | ({YESTERDAY} if MON <= YESTERDAY <= MON + timedelta(days=6) else set()), reverse=True)
        check('지난 주의 날 — 새 날이 위', days == [d.isoformat() for d in want], days)
        loose = page.evaluate("(day) => { " + VIEW + " return [...V().querySelectorAll(`.act-day[data-day='${day}'] .act-loose .act-file`)].map((f) => f.querySelector('.act-op').textContent + ' ' + f.dataset.path); }", MON.isoformat())
        check('월요일에 만든 WORK.md 는 그 밖에 바뀐 파일 (보통 문서)', loose == ['만듦 WORK.md'], loose)
        mon = page.evaluate(SESS, MON.isoformat())
        wed = page.evaluate(SESS, WED.isoformat())
        check('월요일: 구리 관세 보고서 — 구리-관세.md 를 만듦', mon == [['구리 관세 보고서', '만듦 구리-관세.md']], mon)
        check('수요일: 리튬 메모를 만들고 구리 보고서를 고침', wed == [['리튬 메모와 비교', '만듦 리튬-메모.md, 고침 구리-관세.md']], wed)
        page.fill('.act-view:visible .act-filter', '제련')
        check("요청 글의 낱말 '제련' 으로 월요일 세션만", page.evaluate(DAYS) == [MON.isoformat()] and page.locator('.act-view:visible .act-prompts li.hit').count() == 1)
        page.locator('.act-view:visible .act-file[data-path="구리-관세.md"] .act-go').click()
        expect(page, '찾은 문서를 연다', lambda: page.evaluate(VIEWPATH) == '구리-관세.md')
        page.keyboard.press('Alt+ArrowLeft')
        loaded(page)
        check('돌아오면 거르기 그대로', page.input_value('.act-view:visible .act-filter') == '제련')
        page.fill('.act-view:visible .act-filter', '')
        page.click('.act-view:visible .parts-send[data-act="copy"]')
        page.wait_for_timeout(300)
        md = page.evaluate('() => navigator.clipboard.readText()')
        first = md.find('구리 관세 보고서')
        second = md.find('리튬 메모와 비교')
        check('주간 보고의 재료 — 두 세션과 요청·만든 문서', 0 < second < first and '  - 요청 10:00: 구리 관세가 국내 제련에 주는 영향을 정리해 줘' in md and '  - 만듦: 리튬-메모.md — 리튬 공급 메모' in md, md[:600])

        print('[3. 자정을 넘긴 세션]')
        page.click('.act-view:visible .act-range button[data-range="week"]')
        loaded(page)
        if TODAY.weekday() == 0:
            page.click('.act-view:visible .act-range button[data-range="month"]')   # 월요일이면 이번 주에 어제가 없다
            loaded(page)
        y = page.evaluate(SESS, YESTERDAY.isoformat())
        tdy = page.evaluate(SESS, TODAY.isoformat())
        if TODAY.day == 1 and TODAY.weekday() != 0:
            print('  (1일 — 어제가 이번 달 밖이라 건너뜀)')
        else:
            check('어제: 밤에 시킨 정리 (요청만)', y == [['밤에 시킨 정리', '']], y)
            check('오늘: 같은 세션이 새벽에 만든 밤샘.md', ['밤에 시킨 정리', '만듦 밤샘.md'] in tdy, tdy)

        print(f'[4. 큰 기록 — 대화 기록 {big_mb:.0f}MB·파일 3000개]')
        page.click('.act-view:visible .act-scope button[data-scope="*"]')
        started = time.monotonic()
        loaded(page, ms=60000)
        page.click('.act-view:visible .act-range button[data-range="today"]')
        loaded(page, ms=60000)
        first_s = time.monotonic() - started
        names = page.evaluate("() => { " + VIEW + " return [...V().querySelectorAll('.act-pname')].map((x) => x.textContent); }")
        check(f'모든 프로젝트 — 큰 과제까지 ({first_s:.1f}초)', '큰 과제' in names and first_s < 20, (names, first_s))
        big_s = page.evaluate("() => { " + VIEW + " return [...V().querySelectorAll('.act-proj')].find((x) => x.querySelector('.act-pname')?.textContent === '큰 과제')?.querySelector('.act-stitle')?.textContent || ''; }")
        check('큰 기록의 세션 제목', big_s == '큰 자료 정리', big_s)
        started = time.monotonic()
        page.click('.act-view:visible .act-range button[data-range="yesterday"]')
        loaded(page)
        page.click('.act-view:visible .act-range button[data-range="today"]')
        loaded(page)
        again = time.monotonic() - started
        check(f'두 번째는 기억으로 ({again:.1f}초 — 두 번 읽음)', again < 6, again)
        csvs = page.evaluate("() => { " + VIEW + " return V().textContent.includes('f0001.csv'); }")
        check('40일 전의 자료 3000개는 오늘에 없다', not csvs)

        print('[5. 키보드만으로 · 좁은 창]')
        page.click('.act-view:visible .act-scope button[data-scope=""]')
        loaded(page)
        page.focus('.act-view:visible .act-filter')
        target = None
        for _ in range(40):
            page.keyboard.press('Tab')
            target = page.evaluate("() => document.activeElement?.closest('.act-file')?.dataset.path || ''")
            if target:
                break
        check('Tab 으로 파일 단추에 닿는다', bool(target), target)
        page.keyboard.press('Enter')
        expect(page, 'Enter 로 그 파일을 연다', lambda: page.evaluate(VIEWPATH) == target)
        page.keyboard.press('Alt+ArrowLeft')
        loaded(page)
        page.set_viewport_size({'width': 760, 'height': 900})
        page.wait_for_timeout(400)
        over = page.evaluate("() => { " + VIEW + " const v = V(); return [v.scrollWidth, v.clientWidth]; }")
        check('좁은 창에서도 옆으로 넘치지 않는다', over[0] <= over[1] + 1, over)
        page.set_viewport_size({'width': 1400, 'height': 950})

        print('[6. 영어 화면]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en' }))")
        boot()
        page.click('#lec-btn-activity')
        loaded(page)
        page.click('.act-view:visible .act-range button[data-range="lastweek"]')
        loaded(page)
        h1 = page.inner_text('.act-view:visible h1')
        info = page.evaluate(INFO)
        check('Activity · 영어 날짜·개수', h1 == 'Activity' and 'Claude sessions' in info and any(w in info for w in ('Mon', 'Wed')), (h1, info))
        bar = page.get_attribute('#lec-btn-activity', 'data-tip') or page.get_attribute('#lec-btn-activity', 'aria-label') or ''
        check('탭 막대 단추의 영어 설명', bar.startswith('Activity'), bar)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
