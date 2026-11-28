"""한 일 (D218): 탭 막대의 [한 일]·툴바의 [한 일]·Alt+W, 날마다 Claude 세션과 바뀐 파일, 기간(오늘·어제·이번 주·날 고르기),
요청 보기·이어 하기(터미널에 Enter 없이)·거르기·Markdown 복사·AI 정리 요청, 모든 프로젝트(닫힌 프로젝트의 문서를 누르면 그 탭으로),
Claude 기록 읽기 끄기, 업무 관리가 남긴 것이 없음, 파일은 하나도 바뀌지 않음. 개인 폴더는 시험용(LECTERN_HOME)."""
import ctypes
import json
import os
import tempfile
import traceback
from ctypes import wintypes
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-activity-'))
proj = base / '과제'
closed = base / '닫힌 과제'
home = base / 'home'
config = base / 'config'
TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)


def at(d: date, h: int, m: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, h, m)


def set_times(path: Path, created: datetime | None = None, modified: datetime | None = None) -> None:
    """만든 시각은 Windows 의 SetFileTime 으로 (os.utime 은 고친 시각만)"""
    if modified:
        os.utime(path, (modified.timestamp(), modified.timestamp()))
    if created and os.name == 'nt':
        k = ctypes.windll.kernel32
        k.CreateFileW.restype = wintypes.HANDLE
        h = k.CreateFileW(str(path), 0x100, 0x7, None, 3, 0x80, None)   # FILE_WRITE_ATTRIBUTES, 모두 나눠 씀, OPEN_EXISTING
        ft = int((created.timestamp() + 11644473600) * 10_000_000)
        c = wintypes.FILETIME(ft & 0xFFFFFFFF, ft >> 32)
        k.SetFileTime(wintypes.HANDLE(h), ctypes.byref(c), None, None)
        k.CloseHandle(wintypes.HANDLE(h))


def write(path: Path, text: str, created=None, modified=None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    set_times(path, created, modified)
    return path


write(proj / '보고서.md', '# 해운 시장 전망\n\n본문\n')
write(proj / '그림' / 'a.png', 'x')
write(proj / '메모.md', '# 11월 회의\n\n메모\n', created=at(TODAY - timedelta(days=20), 9), modified=at(YESTERDAY, 15))
write(proj / '받은.md', '# 받은 자료\n', modified=at(TODAY - timedelta(days=30), 9))   # 만든 날은 오늘, 고친 시각은 그 전 — 복사해 온 파일
write(proj / '옛.md', '# 옛 문서\n', created=at(TODAY - timedelta(days=40), 9), modified=at(TODAY - timedelta(days=40), 9))
write(proj / 'sub' / '하위.md', '# 하위\n')
write(proj / '.hidden.md', '# 숨김\n')
write(closed / '닫힌 문서.md', '# 닫힌 쪽 문서\n')

enc = lambda p: ''.join(ch if ch.isascii() and ch.isalnum() else '-' for ch in str(p))   # noqa: E731
iso_z = lambda dt: dt.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')   # noqa: E731
S1, S2 = 'aaaa1111-0000-0000-0000-00000000000a', 'bbbb2222-0000-0000-0000-00000000000b'


def human(text, when, cwd, sid):
    return {'type': 'user', 'cwd': str(cwd), 'sessionId': sid, 'timestamp': iso_z(when), 'origin': {'kind': 'human'}, 'message': {'role': 'user', 'content': text}}


def wrote(path, when, cwd, sid, kind='create'):
    return {'type': 'user', 'cwd': str(cwd), 'sessionId': sid, 'timestamp': iso_z(when), 'message': {'role': 'user', 'content': [{'type': 'tool_result', 'content': '결과 비밀'}]},
            'toolUseResult': {'type': kind, 'filePath': str(path), 'content': '본문 비밀', 'structuredPatch': []}}


d = home / '.claude' / 'projects' / enc(proj)
d.mkdir(parents=True)
rows = [human('해운 보고서 초안을 써 줘', at(TODAY, 0, 5), proj, S1), wrote(proj / '보고서.md', at(TODAY, 0, 7), proj, S1),
        human('그림도 넣어 줘', at(TODAY, 0, 9), proj, S1), wrote(proj / '그림' / 'a.png', at(TODAY, 0, 10), proj, S1),
        {'type': 'ai-title', 'aiTitle': '해운 보고서 쓰기', 'sessionId': S1}]
(d / f'{S1}.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
(home / '.claude' / 'projects' / f'{enc(proj)}-sub').mkdir()
(home / '.claude' / 'projects' / f'{enc(proj)}-sub' / f'{S2}.jsonl').write_text(json.dumps(human('하위 폴더에서 정리', at(TODAY, 0, 20), proj / 'sub', S2), ensure_ascii=False) + '\n', encoding='utf-8')
hist = [{'display': '어제 시킨 일 — 대화 기록은 지워짐', 'pastedContents': {}, 'timestamp': int(at(YESTERDAY, 10).timestamp() * 1000), 'project': str(proj), 'sessionId': 'old-1'}]
(home / '.claude' / 'history.jsonl').write_text(''.join(json.dumps(h, ensure_ascii=False) + '\n' for h in hist), encoding='utf-8')

config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'recent': [str(closed)], 'toc_visible': False}), encoding='utf-8')
before = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in list(proj.rglob('*')) + list(closed.rglob('*')) if p.is_file()}

ACT = "() => !!window.__S?.pane?.view?.classList.contains('act-view')"
VIEW = "const V = () => (window.__S?.pane?.view?.classList.contains('act-view') ? window.__S.pane.view : document.createElement('div'));"   # 지금 고른 칸 (숨은 프로젝트 탭의 칸도 offsetParent 가 있다)
DAYS = "() => { " + VIEW + " return [...V().querySelectorAll('.act-day')].map((d) => d.dataset.day); }"
SESS = "(day) => { " + VIEW + " return [...V().querySelectorAll(`.act-day[data-day='${day}'] .act-sess`)].map((s) => ({ title: s.querySelector('.act-stitle').textContent, toggle: s.querySelector('.act-toggle')?.textContent || '', resume: !!s.querySelector('.act-resume'), older: !!s.querySelector('.act-older'), sub: s.querySelector('.act-sub')?.textContent || '', files: [...s.querySelectorAll('.act-file')].map((f) => f.querySelector('.act-op').textContent + ' ' + f.dataset.path), more: s.querySelector('.act-more')?.textContent || '' })); }"
LOOSE = "(day) => { " + VIEW + " return [...V().querySelectorAll(`.act-day[data-day='${day}'] .act-loose .act-file`)].map((f) => f.querySelector('.act-op').textContent + ' ' + f.dataset.path + (f.querySelector('.act-title') ? ' — ' + f.querySelector('.act-title').textContent : '')); }"
INFO = "() => { " + VIEW + " return V().querySelector('.act-info')?.textContent || ''; }"
PASTED = '() => window.__pasted'


READY = "() => { const v = window.__S?.pane?.view; return !!v?.classList.contains('act-view') && v.dataset.state === 'ready'; }"


def loaded(page):
    page.wait_for_timeout(150)   # 누른 뒤의 화면 열기·읽기가 시작되게
    return until(page, lambda: page.evaluate(READY), ms=15000)


def preset(page, name):
    page.click(f'.act-view:visible .act-range button[data-range="{name}"]')
    loaded(page)


server, url, port = serve(proj, config, env={'LECTERN_HOME': str(home)})
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 950})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__pasted = []; m.on('term-paste', (d) => window.__pasted.push(typeof d === 'string' ? d : d.text)); window.__S = m.S; })")

        print('[업무 관리가 남긴 것이 없다]')
        bar = page.evaluate("() => [...document.querySelectorAll('#lec-tabbar .tabbar-btn span:first-of-type')].map((x) => x.textContent)")
        check('탭 막대: 업무 카드 자리에 한 일', '한 일' in bar and '업무 카드' not in bar, bar)
        check('툴바: 한 일 (업무 단추 없음)', page.locator('#lec-btn-done').count() == 1 and page.locator('#lec-btn-work, #lec-btn-card').count() == 0)
        check('업무 알림 칸·설정 분류가 없다', page.locator('#lec-work-notes, #lec-settings .set-nav button[data-set="work"], #lec-settings [data-key="work_alerts"]').count() == 0)

        print('[탭 막대의 한 일 — 이 프로젝트, 오늘]')
        page.click('#lec-btn-activity')
        loaded(page)
        check('문서 탭 이름 한 일', '한 일' in page.inner_text('#lec-doctab-list .doc-tab.active'))
        check('범위: 이 프로젝트가 눌림', page.get_attribute('.act-view:visible .act-scope button[data-scope=""]', 'aria-selected') == 'true')
        check('탭 막대 단추가 눌린 모양', page.get_attribute('#lec-btn-activity', 'aria-pressed') == 'true')
        preset(page, 'today')
        days = page.evaluate(DAYS)
        check('오늘 하루만', days == [TODAY.isoformat()], days)
        ss = page.evaluate(SESS, TODAY.isoformat())
        s1 = next((s for s in ss if s['title'] == '해운 보고서 쓰기'), None)
        check('세션 제목은 Claude Code 가 붙인 것', s1 is not None, ss)
        if s1:
            check('요청 2개 단추와 이어 하기', s1['toggle'] == '요청 2개' and s1['resume'], s1)
            check('세션이 만든 문서, 그림은 개수로', s1['files'] == ['만듦 보고서.md'] and s1['more'] == '그 밖의 파일 1개', s1)
        s2 = next((s for s in ss if s['sub'] == 'sub'), None)
        check('하위 폴더에서 띄운 세션 — 하위 폴더 이름, 이어 하기는 없음', s2 is not None and not s2['resume'] and s2['title'] == '하위 폴더에서 정리', ss)
        loose = page.evaluate(LOOSE, TODAY.isoformat())
        check('그 밖에 바뀐 파일: 가져옴·만듦 (세션이 쓴 것·숨김은 빼고)', '가져옴 받은.md — 받은 자료' in loose and '만듦 sub/하위.md — 하위' in loose
              and not any('보고서.md' in x or 'hidden' in x for x in loose), loose)
        check('옛 문서는 없다', not any('옛.md' in x for x in loose))
        info = page.evaluate(INFO)
        check('머리의 요약 — Claude 세션 2개', 'Claude 세션 2개' in info, info)

        print('[요청 보기 · 그 밖의 파일 · 이어 하기]')
        page.locator('.act-view:visible .act-sess', has_text='해운 보고서 쓰기').locator('.act-toggle').click()
        prompts = page.evaluate("() => { " + VIEW + " return [...V().querySelectorAll('.act-sess .act-prompts li')].map((li) => li.querySelector('time').textContent + ' ' + li.querySelector('.act-ptext').textContent); }")
        check('요청 둘이 시각과 함께', prompts == ['00:05 해운 보고서 초안을 써 줘', '00:09 그림도 넣어 줘'], prompts)
        check('단추가 요청 접기로', page.locator('.act-view:visible .act-sess', has_text='해운 보고서 쓰기').locator('.act-toggle').inner_text() == '요청 접기')
        page.locator('.act-view:visible .act-sess', has_text='해운 보고서 쓰기').locator('.act-more').click()
        files = page.evaluate(SESS, TODAY.isoformat())[0]['files'] if page.evaluate(SESS, TODAY.isoformat()) else []
        check('그 밖의 파일을 펼친다', '만듦 그림/a.png' in files, files)
        page.locator('.act-view:visible .act-sess', has_text='해운 보고서 쓰기').locator('.act-resume').click()
        pasted = page.evaluate(PASTED)
        check('이어 하기는 터미널에 그 세션의 명령 (Enter 없이)', pasted and pasted[-1] == f'claude --resume {S1}', pasted)

        print('[거르기]')
        until(page, lambda: page.evaluate("() => !!document.activeElement?.closest('#lec-term')"), ms=5000)   # 이어 하기가 초점을 터미널로 옮긴 뒤에 (늦게 오면 친 글이 터미널로 갔다)
        page.wait_for_timeout(300)
        page.click('.act-view:visible .act-filter')
        page.fill('.act-view:visible .act-filter', '그림도')
        prompts = page.evaluate("() => { " + VIEW + " return V().querySelectorAll('.act-sess .act-prompts li.hit').length; }")
        check('요청 글로 거르면 그 세션만, 맞은 요청이 보인다', len(page.evaluate(SESS, TODAY.isoformat())) == 1 and prompts == 1)
        page.fill('.act-view:visible .act-filter', '받은 자료')
        expect(page, '문서 제목으로', lambda: page.evaluate(LOOSE, TODAY.isoformat()) == ['가져옴 받은.md — 받은 자료'] and not page.evaluate(SESS, TODAY.isoformat()))
        page.fill('.act-view:visible .act-filter', '없는낱말')
        expect(page, '맞는 것이 없으면 알림', lambda: '거르기에 맞는 것이 없습니다' in page.inner_text('.act-view:visible .act-list'))
        page.fill('.act-view:visible .act-filter', '')

        print('[Markdown 복사 · AI 정리 요청]')
        page.click('.act-view:visible .parts-send[data-act="copy"]')
        page.wait_for_timeout(300)
        md = page.evaluate('() => navigator.clipboard.readText()')
        check('복사: 머리와 세션·문서', md.startswith(f'# 한 일 — {TODAY.isoformat()} (과제)') and '- Claude 「해운 보고서 쓰기」' in md and '  - 만듦: 보고서.md' in md and '- 가져옴: 받은.md — 받은 자료' in md, md[:400])
        check('복사에 요청 글의 첫 줄', '  - 요청 00:05: 해운 보고서 초안을 써 줘' in md, md[:500])
        page.click('.act-view:visible .parts-send[data-act="ai"]')
        ask = page.evaluate(PASTED)[-1]
        check("AI 정리 요청: 요청 글과 기록, 전체 경로", ask.startswith("아래는 Lectern 의 '한 일' 기록입니다") and str(proj / '보고서.md') in ask, ask[:300])
        check('비밀(답·도구 결과·쓴 내용)은 어디에도 없다', '비밀' not in md and '비밀' not in ask and '비밀' not in page.inner_text('.act-view:visible'))

        print('[어제 · 날 고르기]')
        preset(page, 'yesterday')
        loose = page.evaluate(LOOSE, YESTERDAY.isoformat())
        check('어제 고친 메모 — 고침, 제목', loose == ['고침 메모.md — 11월 회의'], loose)
        ss = page.evaluate(SESS, YESTERDAY.isoformat())
        check('대화 기록이 지워진 세션 — 요청 기록만, 이어 하기 없음', len(ss) == 1 and ss[0]['older'] and not ss[0]['resume'] and ss[0]['title'].startswith('어제 시킨 일'), ss)
        preset(page, 'today')
        page.click('.act-view:visible .act-range button[data-range="day"]')
        page.wait_for_selector('#lec-datepick:not([hidden])')
        page.keyboard.press('ArrowLeft')
        page.keyboard.press('Enter')
        loaded(page)
        check('날 고르기 — 어제 하루', page.evaluate(DAYS) == [YESTERDAY.isoformat()] and page.get_attribute('.act-view:visible .act-range button[data-range="day"]', 'aria-selected') == 'true', page.evaluate(DAYS))
        preset(page, 'today')

        print('[파일 열기와 돌아오기]')
        page.locator('.act-view:visible .act-sess', has_text='해운 보고서 쓰기').locator('.act-go').first.click()
        expect(page, '누르면 그 문서', lambda: page.evaluate("() => import('/static/js/store.js').then((m) => m.S.view?.path)") == '보고서.md')
        page.keyboard.press('Alt+ArrowLeft')
        expect(page, 'Alt+← 로 한 일로 돌아온다', lambda: page.evaluate(ACT))

        print('[모든 프로젝트 — 닫힌 프로젝트까지]')
        page.click('.act-view:visible .act-scope button[data-scope="*"]')
        loaded(page)
        names = page.evaluate("() => { " + VIEW + " return [...V().querySelectorAll('.act-day:first-child .act-pname')].map((x) => x.textContent); }")
        check('프로젝트 이름마다 — 과제와 닫힌 과제', names == ['과제', '닫힌 과제'], names)
        check('문서 탭 이름', '한 일 — 모든 프로젝트' in page.inner_text('#lec-doctab-list .doc-tab.active'))
        page.locator('.act-view:visible .act-file[data-path="닫힌 문서.md"] .act-go').click()
        expect(page, '닫힌 프로젝트의 문서를 누르면 그 프로젝트를 탭으로 열고 그 문서', lambda: page.evaluate("() => import('/static/js/store.js').then((m) => [m.S.tab?.name, m.S.view?.path].join('|'))") == '닫힌 과제|닫힌 문서.md', ms=15000)

        print('[툴바·Alt+W — 모든 프로젝트]')
        page.keyboard.press('Alt+w')
        expect(page, 'Alt+W 는 모든 프로젝트', lambda: page.evaluate("() => import('/static/js/store.js').then((m) => m.S.view?.type === 'activity' && m.S.view.path === '*')"))
        page.click('#lec-btn-done')
        expect(page, '툴바의 한 일도', lambda: page.evaluate("() => import('/static/js/store.js').then((m) => m.S.view?.type === 'activity' && m.S.view.path === '*')"))

        print("[설정 — Claude 기록 읽기 끄기]")
        page.keyboard.press('Control+,')
        page.wait_for_selector('#lec-settings:not([hidden])')
        page.click('#lec-settings .set-nav button[data-set="ai"]')
        box = page.locator('#lec-settings input[data-key="activity_claude"]')
        check('AI 도구 분류에 한 일의 Claude 기록 쓰기 (기본 켜짐)', box.count() == 1 and box.is_checked())
        box.uncheck()
        page.wait_for_timeout(300)
        page.keyboard.press('Escape')
        page.click('#lec-btn-done')
        loaded(page)
        preset(page, 'week')
        page.click('.act-view:visible .act-range button[data-range="today"]')
        loaded(page)
        info = page.evaluate(INFO)
        api = page.evaluate(f"() => import('/static/js/api.js').then((m) => m.getJSON('/api/activity?from={TODAY.isoformat()}&to={TODAY.isoformat()}')).then((d) => [d.claude, d.projects.map((p) => (p.sessions || []).length)])")
        check('끄면 파일 날짜만 — 알림, 세션 없음', 'Claude 기록 읽기가 꺼져' in info and page.locator('.act-view:visible .act-sess').count() == 0, (info, api))
        saved = json.loads((config / 'config.json').read_text(encoding='utf-8'))
        check('설정 파일에 activity_claude: false, 업무 값은 없다', saved.get('activity_claude') is False and not any(k.startswith('work_') and k != 'work_kind' for k in saved), sorted(saved))

        after = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in list(proj.rglob('*')) + list(closed.rglob('*')) if p.is_file()}
        check('프로젝트의 파일은 하나도 바뀌지 않았다 (읽기만)', after == before, set(after) ^ set(before))
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
