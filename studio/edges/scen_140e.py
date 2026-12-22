"""0.140 사람 시나리오 다섯째 — Claude 가 보고서를 쓴 날 (S5 · S10). 표를 화면에서 보내지 않고, Claude 가 터미널의 결과를 `--cite` 로 받아 문서에 옮겼다.

1. 받은 초안 — Claude 가 표와 차트를 옮겨 적은 보고서를 연다. 모두 분석과 이어져 있고 낡지 않았다고 보인다. 글에는 주석이 보이지 않는다.
2. 화면에서 보낸 것과 같은가 — 같은 표를 화면에서 보내면 자료 줄의 지문이 같다.
3. 자료가 바뀌었다 — Claude 가 값을 고치고 다시 추정한다. 이어진 것마다 낡았다고 알리고, 한 번에 다시 보내면 지금 값이 된다.
4. 추정하면서 받은 결과 — `est … --cite` 의 표도 보기에 이어진다.
5. 하위 폴더에서 친 결과 — 경로가 프로젝트에서 본 것이 아니어도 그 이름의 작업 파일이 하나뿐이면 이어진다. 그 파일이 없어지면 출처 없음이라고만 한다.
6. Claude 가 다듬은 초안 — 캡션과 자료 글을 고쳐 쓰고 표 사이에 글을 넣어도 이어져 있다.

실제 equion(0.13 — --cite)을 띄운다 — 없으면 건너뛴다. Claude 가 하는 일은 equion 명령과 파일 쓰기로 흉내 낸다."""
import os
import re
import shutil
import subprocess
import traceback

from kit import EXE, eq, example, load, make, open_obj, ready
from playwright.sync_api import sync_playwright

from harness import check, fails, menu_click, report, serve, stop, until

base, proj, config = make('lec-scen140e-', '소비 연구')
A = '분석/소비.equion'
(proj / '분석').mkdir()
example(proj, A, extra=(['est', 'eq_c', 'dlog(CP) c dlog(Y)'], ['graph', 'g1', 'CP', 'Y']))
(proj / '읽어 주세요.md').write_text('# 읽어 주세요\n\n자료는 분석 폴더에.\n', encoding='utf-8')
REPORT = proj / '보고서.md'
errors = []
server = None

MARKS = "() => [...document.querySelectorAll('#lec-view .st-src')].map((m) => [...m.classList].find((c) => c.startsWith('src-')).slice(4))"
STATUS = "() => { const b = document.querySelector('#lec-st-sent'); return b && !b.hidden ? b.textContent.trim() : ''; }"
VIEW = '.st-win:not([hidden])'
SUM = re.compile(r'view="([^"]*)" item=(\d+) rev=(\d+) sum=([0-9a-f]{8}-[0-9a-f]{8})')


def cite(*args: str, cwd=None) -> str:
    """Claude 가 터미널에서 받은 글 — 제목 줄은 빼고 옮긴다"""
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'VIRTUAL_ENV')} | {'EQUION_WHO': 'claude', 'PYTHONIOENCODING': 'utf-8'}
    r = subprocess.run([EXE, *args, '--cite'], cwd=cwd or proj, capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)
    assert r.returncode == 0, (args, r.stdout[-300:], r.stderr[-300:])
    return re.sub(r'^# .*\n', '', r.stdout).strip()


def write(path, text: str) -> None:
    path.write_text(text, encoding='utf-8', newline='\n')


def marks(page, want, ms: int = 30000) -> bool:
    return until(page, lambda: page.evaluate(MARKS) == want if isinstance(want, list) else want(page.evaluate(MARKS)), ms)


def show(page, name: str) -> None:
    page.locator('#lec-tree .row', has_text=name).first.click()
    until(page, lambda: page.evaluate("() => document.querySelector('#lec-view h1')?.textContent || ''") == name, 10000)


try:
    if '--cite' not in eq(proj, A, 'show', '--help'):
        print('이 equion 에는 --cite 가 없어 건너뜁니다')
        report()
        raise SystemExit(0)
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 950})
        page = load(ctx, url, errors, analysis=False)
        page.set_default_timeout(8000)

        print('[1. 받은 초안]')
        table, chart, values = cite(A, 'show', 'eq_c'), cite(A, 'show', 'g1'), cite(A, 'series', 'CP', '--last', '4')
        write(REPORT, f'# 보고서\n\n소비는 소득과 함께 움직인다.\n\n## 추정\n\n{table}\n\n## 흐름\n\n{chart}\n\n## 값\n\n{values}\n')
        n = REPORT.read_text(encoding='utf-8').count('<!-- equion ')
        until(page, lambda: page.locator('#lec-tree .row', has_text='보고서').count() > 0, 15000)
        show(page, '보고서')
        check('옮긴 표와 차트마다 자료 줄이 있다', n >= 4 and table.count('<!-- equion ') >= 2 and chart.count('<!-- equion ') == 1 and values.count('<!-- equion ') == 1, [n, chart[-300:], values[-300:]])
        check('모두 분석과 같다', marks(page, ['ok'] * n), page.evaluate(MARKS))
        check('— 주석은 글에 보이지 않는다', 'path=' not in page.evaluate("() => document.querySelector('#lec-view').innerText"))

        print('[2. 화면에서 보낸 것과 같은가]')
        page.keyboard.press('F9')
        page.locator('.st-list .row.st-file').first.dblclick()
        ready(page, '소비')
        open_obj(page, 'eq_c')
        page.keyboard.press('F9')
        write(proj / '견줌.md', '# 견줌\n\n여기에.\n')
        until(page, lambda: page.locator('#lec-tree .row', has_text='견줌').count() > 0, 15000)
        show(page, '견줌')
        page.locator('#lec-view p', has_text='여기에').first.click()
        page.keyboard.press('F9')
        page.locator(f'{VIEW} .st-win-head [data-act=send]').click()
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        menu_click(page, '보고 있는 문서의 현재 줄 아래에')
        until(page, lambda: '<!-- equion ' in (proj / '견줌.md').read_text(encoding='utf-8'), 10000)
        sent = SUM.findall((proj / '견줌.md').read_text(encoding='utf-8'))
        check('터미널의 줄과 화면이 보낸 줄이 같다', sent == SUM.findall(table) and len(sent) >= 2, [sent, SUM.findall(table)])

        print('[3. 자료가 바뀌었다]')
        show(page, '보고서')
        marks(page, ['ok'] * n)
        cite(A, 'edit', 'CP=900@2024Q4')
        check('값을 고치면 그 값의 표와 차트가 먼저 낡는다', marks(page, lambda m: len(m) == n and m[-2:] == ['changed', 'changed']), page.evaluate(MARKS))
        cite(A, 'est', 'eq_c', 'dlog(CP) c dlog(Y)')
        check('다시 추정하면 추정 표도', marks(page, ['changed'] * n), page.evaluate(MARKS))
        page.locator('#lec-st-sent').click()
        until(page, "() => !document.querySelector('#lec-menu').hidden", 5000)
        menu_click(page, '낡은 것 모두 다시 보내기')
        check('— 한 번에 다시 보내면 지금 값', marks(page, ['ok'] * n) and '900' in REPORT.read_text(encoding='utf-8'), page.evaluate(MARKS))
        now = SUM.findall(cite(A, 'show', 'eq_c'))
        check('— 터미널이 지금 내는 줄과도 같다', SUM.findall(REPORT.read_text(encoding='utf-8'))[:len(now)] == now, now)

        print('[4. 추정하면서 받은 결과]')
        est = cite(A, 'est', 'eq_i', 'dlog(I) c dlog(Y)')
        write(proj / '투자.md', f'# 투자\n\n{est}\n')
        until(page, lambda: page.locator('#lec-tree .row', has_text='투자').count() > 0, 15000)
        show(page, '투자')
        k = est.count('<!-- equion ')
        check('추정 결과의 표도 보기에 이어진다', k >= 1 and 'view="show eq_i"' in est and marks(page, ['ok'] * k), [k, page.evaluate(MARKS), est[-300:]])

        print('[5. 하위 폴더에서 친 결과]')
        sub = cite('소비.equion', 'show', 'eq_c', cwd=proj / '분석')
        write(proj / '분석' / '메모.md', f'# 메모\n\n{sub}\n')
        write(proj / '밖.md', f'# 밖\n\n{sub}\n')
        until(page, lambda: page.locator('#lec-tree .row', has_text='밖').count() > 0, 15000)
        k = sub.count('<!-- equion ')
        show(page, '밖')
        check('이름으로 찾아 이어진다', 'path="소비.equion"' in sub and marks(page, ['ok'] * k), page.evaluate(MARKS))
        page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: '분석/메모.md' }))")
        until(page, lambda: page.evaluate("() => document.querySelector('#lec-view h1')?.textContent") == '메모', 8000)
        check('— 같은 폴더의 문서도', marks(page, ['ok'] * k), page.evaluate(MARKS))
        (proj / A).rename(base / '치운 파일.equion')
        check('— 파일을 치우면 출처 없음', marks(page, ['gone'] * k), page.evaluate(MARKS))
        (base / '치운 파일.equion').rename(proj / A)
        check('— 돌려놓으면 다시 이어진다', marks(page, ['ok'] * k), page.evaluate(MARKS))

        print('[6. 다듬은 초안]')
        text = REPORT.read_text(encoding='utf-8')
        text = re.sub(r'^표 1\. .*$', '표 1. 소비 식의 계수', text, count=1, flags=re.M)
        text = re.sub(r'^자료: [^<]*<!--', '자료: 저자 추정 <!--', text, count=1, flags=re.M)
        text = text.replace('## 흐름\n', '## 흐름\n\n소득이 오르면 소비가 따라 오른다. 그림에서 두 선이 함께 움직인다.\n')
        write(REPORT, text)
        show(page, '보고서')
        check('고쳐 쓴 뒤에도 모두 이어져 있다', marks(page, ['ok'] * n), page.evaluate(MARKS))
        check('화면 오류 없음', not errors, errors)
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    if server:
        stop(server, base)
    shutil.rmtree(base, ignore_errors=True)
report()
