"""원격 모드의 폴더 열기 창 (D234 — folderpick.js, /api/remote/folders): 집 PC 에서 열 수 있는 폴더를 둘러보고, 새 폴더를 만들고,
▾ 로 최근에 연 폴더를 고른다. 처음 자리는 지금 프로젝트의 위 폴더 (그 프로젝트에 초점), 트리처럼 숨김·제외 폴더는 없다,
폴더를 누르면 그 안으로·열기는 지금 폴더를 프로젝트 탭으로, 경로 칸에 적어 가기, 밖은 까닭을 알림, 키보드, 덱스·좁은 창, 영어"""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, check, expect, fails, report, serve_remote, stop, until

HOST = 'lectern.example.com'
USER = 'me@example.com'

base = Path(tempfile.mkdtemp(prefix='lec-rfold-'))
roots = base / 'Works'
proj = roots / '구리 과제'
other = roots / '다른 과제'
home = base / '메인'
config = base / 'config'
for d in (proj / '분석', other, roots / '2장', roots / '10장', roots / '.git', roots / 'node_modules', home / '메모장'):
    d.mkdir(parents=True)
(proj / 'README.md').write_text('# 구리 과제\n\n본문\n', encoding='utf-8')
(other / '개요.md').write_text('# 다른 과제\n', encoding='utf-8')
(base / '밖').mkdir()
SETTINGS = {'remote_host': HOST, 'remote_users': [USER], 'remote_roots': [str(roots)], 'remote_home': str(home),
            'language': 'ko', 'toc_visible': False, 'restore_last': False}
server, url, port = serve_remote(proj, config, SETTINGS)

BOX = '#lec-fpick'
STATE = """() => { const b = document.querySelector('#lec-fpick'); if (!b || b.hidden) return null;
  const q = (s) => [...b.querySelectorAll(s)];
  return { path: b.querySelector('#lec-fpick-input').value, rows: q('#lec-fpick-list button[data-path]').map((x) => x.querySelector('.fpick-name').textContent),
    open: q('#lec-fpick-list button[data-path]').filter((x) => x.querySelector('.fpick-tag')).map((x) => x.querySelector('.fpick-name').textContent),
    focus: document.activeElement?.closest?.('button[data-path]')?.querySelector('.fpick-name')?.textContent || document.activeElement?.id || '',
    msg: b.querySelector('#lec-fpick-msg').hidden ? '' : b.querySelector('#lec-fpick-msg').textContent,
    notes: q('#lec-fpick-list .fpick-note').map((x) => x.textContent),
    up: !b.querySelector('#lec-fpick-up').disabled, canOpen: !b.querySelector('#lec-fpick-open').disabled, canNew: !b.querySelector('#lec-fpick-newbtn').disabled,
    drop: b.querySelector('#lec-fpick-drop').hidden ? null : q('#lec-fpick-drop button[data-path]').map((x) => x.dataset.path) }; }"""
TABS = "() => [...document.querySelectorAll('.lec-tab .lec-tab-name, .lec-tab .label')].map((x) => x.textContent.trim())"
CHOOSE = "() => { window.__picked = 'wait'; import('/static/js/tabs.js').then((m) => m.chooseAndOpen()).then(() => { window.__picked = 'done'; }); }"


def row(path, where='#lec-fpick-list'):
    """그 경로의 줄 — CSS 속성 값 안의 \\ 는 두 번 적는다"""
    return f'{where} button[data-path="{str(path).replace(chr(92), chr(92) * 2)}"]'


def st(page):
    return page.evaluate(STATE)


def ready(page, path, ms=6000):
    """창이 path 를 보일 때까지"""
    return until(page, lambda: (s := st(page)) and s['path'] == str(path) and s['rows'] is not None and s, ms)


def tab_names(page):
    return page.evaluate("() => [...document.querySelectorAll('.lec-tab')].map((t) => t.getAttribute('title') || t.textContent.trim())")


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1400, 'height': 900}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
        page = ctx.new_page()
        outside, dialogs = [], []
        page.on('request', lambda r: outside.append(r.url) if not r.url.startswith(url) and not r.url.startswith('data:') else None)
        page.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', timeout=20000)

        print('[처음 자리 — 지금 프로젝트의 위 폴더]')
        page.click('#lec-btn-open')
        s = ready(page, roots)
        check("툴바의 '폴더 열기' 는 브라우저의 입력 창이 아니라 폴더 열기 창", s and not dialogs, (s, dialogs))
        check('— 지금 프로젝트의 위 폴더(열 수 있는 곳)에서, 그 프로젝트에 초점', s and s['focus'] == '구리 과제', s)
        check('— 하위 폴더는 2 < 10 차례, 숨김·제외 폴더(.git·node_modules)는 없다', s and s['rows'] == ['2장', '10장', '구리 과제', '다른 과제'], s)
        check("— 이미 연 프로젝트에는 '열림'", s and s['open'] == ['구리 과제'], s)
        check('— 위 폴더·열기·새 폴더 단추가 켜져 있다', s and s['up'] and s['canOpen'] and s['canNew'], s)

        print('[누르면 그 안으로, 열기는 지금 폴더를]')
        page.click(row(other))
        s = ready(page, other)
        check("폴더를 누르면 그 안으로 — 하위 폴더가 없다는 안내", s and s['rows'] == [] and any('하위 폴더가 없습니다' in n for n in s['notes']), s)
        page.click('#lec-fpick-open')
        expect(page, "열기 — '다른 과제' 가 새 프로젝트 탭으로, 창은 닫힌다", lambda: page.is_hidden(BOX) and page.locator('.lec-tab', has_text='다른 과제').count() == 1,
               lambda: (st(page), tab_names(page)), ms=10000)

        print('[위로 — 열 수 있는 곳들]')
        page.click('#lec-btn-open')
        s = ready(page, roots)
        check("다시 열면 '다른 과제' 의 위 폴더에서 그 폴더에 초점", s and s['focus'] == '다른 과제', s)
        page.click('#lec-fpick-up')
        s = ready(page, '')
        check('위로 가면 열 수 있는 곳들 — 실행할 때 준 폴더·메인 폴더·remote_roots', s and s['rows'] == [str(proj), str(home), str(roots)], s)
        check('— 거기서는 열기·새 폴더·위가 꺼진다, 무엇인지 안내', s and not s['canOpen'] and not s['canNew'] and not s['up'] and any('열 수 있는 곳' in n for n in s['notes']), s)
        check('— 처음 줄에 초점 (Works 로 돌아온 자리가 아니면)', s and s['focus'] in (str(roots), str(proj)), s)
        page.click(row(home))
        s = ready(page, home)
        check('메인 폴더(remote_roots 밖)도 그 안까지 — 위는 열 수 있는 곳들', s and s['rows'] == ['메모장'], s)
        page.click('#lec-fpick-up')
        s = ready(page, '')
        check('— 위로 돌아오면 메인 폴더에 초점', s and s['focus'] == str(home), s)

        print('[▾ — 최근에 연 폴더]')
        page.click(row(roots))
        ready(page, roots)
        page.click('#lec-fpick-recent')
        s = until(page, lambda: (x := st(page)) and x['drop'] is not None and x, 5000)
        check("▾ 를 누르면 최근에 연 폴더 — 다른 과제·구리 과제", s and s['drop'][:2] == [str(other), str(proj)], s)
        page.click(row(proj, '#lec-fpick-drop'))
        s = ready(page, proj)
        check('— 고르면 그 폴더로 (목록은 접힌다)', s and s['drop'] is None and s['rows'] == ['분석'], s)
        page.focus('#lec-fpick-input')
        page.keyboard.press('ArrowDown')
        s = until(page, lambda: (x := st(page)) and x['drop'] and x, 5000)
        check('경로 칸에서 ↓ 도 최근 폴더 목록, 첫 줄에 초점', s and s['focus'] == '다른 과제', s)
        page.keyboard.press('ArrowUp')
        s = st(page)
        check('— 첫 줄에서 ↑ 는 목록을 접고 경로 칸으로', s and s['drop'] is None and s['focus'] == 'lec-fpick-input', s)
        page.keyboard.press('ArrowDown')
        until(page, lambda: (x := st(page)) and x['drop'], 5000)
        page.keyboard.press('Escape')
        s = st(page)
        check('— Esc 는 목록만 접는다 (창은 그대로)', s and s['drop'] is None, s)

        print('[경로 칸에 적어 가기]')
        page.fill('#lec-fpick-input', str(roots / '2장'))
        page.keyboard.press('Enter')
        s = until(page, lambda: (x := st(page)) and x['path'] == str(roots / '2장') and x['rows'] == [] and x, 6000)   # 칸의 글은 적은 순간 같다 — 목록(빈 폴더)까지 바뀐 뒤에
        check('경로를 적고 Enter — 그 폴더로', bool(s), st(page))
        page.fill('#lec-fpick-input', str(base / '밖'))
        page.keyboard.press('Enter')
        s = until(page, lambda: (x := st(page)) and x['msg'] and x, 5000)
        check('— 열 수 있는 곳 밖은 까닭을 알리고 그 자리에 (remote_roots)', s and 'remote_roots' in s['msg'] and s['path'] == str(roots / '2장'), s)
        page.fill('#lec-fpick-input', str(roots / '2장' / '..' / '..' / '밖'))
        page.click('#lec-fpick-open')
        s = until(page, lambda: (x := st(page)) and 'remote_roots' in x['msg'] and x, 5000)
        check('— .. 로 빠져나가는 경로도 열기 전에 막는다', s and not list((base / '밖').iterdir()) and page.is_visible(BOX), s)
        page.fill('#lec-fpick-input', str(roots / '없는 폴더'))
        page.keyboard.press('Enter')
        s = until(page, lambda: (x := st(page)) and '없는 폴더' in x['msg'] and x, 5000)
        check('— 없는 폴더는 없다고', bool(s), st(page))

        print('[새 폴더 — 지금 폴더 안에]')
        page.fill('#lec-fpick-input', str(roots))
        page.keyboard.press('Enter')
        ready(page, roots)
        page.click('#lec-fpick-newbtn')
        check("'새 폴더' 를 누르면 이름 칸에 초점", until(page, lambda: page.evaluate("() => document.activeElement?.id") == 'lec-fpick-name', 3000))
        page.keyboard.type('구리 과제')
        page.keyboard.press('Enter')
        s = until(page, lambda: (x := st(page)) and x['msg'] and x, 5000)
        check('같은 이름이 있으면 만들지 않고 까닭을 알린다', s and '같은 이름' in s['msg'] and (proj / 'README.md').exists(), s)
        page.fill('#lec-fpick-name', 'a/b')
        page.keyboard.press('Enter')
        s = until(page, lambda: (x := st(page)) and '쓸 수 없는 이름' in x['msg'] and x, 5000)
        check('— 쓸 수 없는 이름', bool(s), st(page))
        page.fill('#lec-fpick-name', '새 리서치')
        page.keyboard.press('Enter')
        s = ready(page, roots / '새 리서치')
        check('만들면 그 폴더로 가서 고른 채 — 디스크에도 빈 폴더 하나', s and (roots / '새 리서치').is_dir() and not list((roots / '새 리서치').iterdir()), s)
        check("— '열기를 누르면' 안내, 열기 단추에 초점", s and '열기' in s['msg'] and s['focus'] == 'lec-fpick-open', s)
        page.keyboard.press('Enter')
        expect(page, "Enter(열기) — '새 리서치' 가 프로젝트 탭으로", lambda: page.is_hidden(BOX) and page.locator('.lec-tab', has_text='새 리서치').count() == 1,
               lambda: tab_names(page), ms=10000)

        print('[키보드 — ↑↓·Enter·Backspace·Esc]')
        page.click('#lec-btn-open')
        s = ready(page, roots)
        check("처음 초점은 '새 리서치' (지금 프로젝트)", s and s['focus'] == '새 리서치', s)
        page.keyboard.press('Home')
        page.keyboard.press('ArrowDown')
        check('↓ 는 다음 줄로', st(page)['focus'] == '10장', st(page))
        page.keyboard.press('Enter')
        s = ready(page, roots / '10장')
        check('Enter 는 그 안으로', bool(s), st(page))
        check('— 빈 폴더면 열기 단추에 초점', st(page)['focus'] == 'lec-fpick-open', st(page))
        page.keyboard.press('Backspace')
        s = ready(page, roots)
        check('Backspace 는 위 폴더로 — 나온 폴더에 초점', s and s['focus'] == '10장', s)
        page.keyboard.press('ArrowRight')
        ready(page, roots / '10장')
        page.focus('#lec-fpick-input')
        page.keyboard.press('End')
        page.keyboard.press('Backspace')
        s = st(page)
        check('— 경로 칸의 Backspace 는 글만 지운다', s and s['path'] == str(roots / '10장')[:-1], s)
        page.keyboard.press('Alt+ArrowUp')
        s = ready(page, roots)
        check('— Alt+↑ 는 어디서나 위 폴더', bool(s), st(page))
        n = len(tab_names(page))
        page.keyboard.press('Escape')
        check('Esc 는 창을 닫고 아무것도 열지 않는다', until(page, lambda: page.is_hidden(BOX), 3000) and len(tab_names(page)) == n)
        page.evaluate(CHOOSE)
        ready(page, roots)
        page.mouse.click(5, 5)
        check('창 밖을 누르면 닫히고 고르기는 끝난다 (취소)', until(page, lambda: page.is_hidden(BOX) and page.evaluate('() => window.__picked') == 'done', 3000))
        page.evaluate(CHOOSE)
        ready(page, roots)
        page.click('#lec-fpick-cancel')
        check('취소 단추도', until(page, lambda: page.is_hidden(BOX) and page.evaluate('() => window.__picked') == 'done', 3000))

        print('[예제 탭에서 — 열 수 있는 곳들에서 시작]')
        r = page.evaluate("() => import('/static/js/tabs.js').then((m) => m.openSamples()).then((x) => x, (e) => String(e))")
        if r is True:
            page.click('#lec-btn-open')
            s = until(page, lambda: (x := st(page)) and x['path'] == '' and x, 6000)
            check('예제 탭이면 열 수 있는 곳들에서', bool(s), st(page))
            page.keyboard.press('Escape')
            page.locator('.lec-tab', has_text='구리 과제').click()   # 덱스에서는 이 프로젝트를 고른 채로 시작
            until(page, lambda: page.evaluate("() => import('/static/js/store.js').then((m) => m.S.tab?.root || '')") == str(proj), 5000)
        else:
            print('  (예제 폴더가 없어 건너뜀)', r)

        check('바깥 요청 없음', not outside, outside[:3])
        page.screenshot(path=str(base / 'x.png'))

        print('[덱스 Chrome — 1600×772·배율 1.2, 모바일]')
        mctx = b.new_context(viewport={'width': 1600, 'height': 772}, device_scale_factor=1.2, is_mobile=True, has_touch=True,
                             user_agent='Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36',
                             extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
        mp = mctx.new_page()
        mp.goto(url)
        mp.wait_for_selector('#lec-tree .row', timeout=20000)
        mp.tap('#lec-btn-open')
        s = ready(mp, roots)
        box = mp.evaluate("() => { const r = document.querySelector('#lec-fpick .dialog-box').getBoundingClientRect(); return [r.left, r.right, r.bottom, innerWidth, innerHeight, document.documentElement.scrollWidth]; }")
        check('덱스: 창이 화면 안에 — 넘치지 않는다', s and box[0] >= 0 and box[1] <= box[3] and box[2] <= box[4] and box[5] <= box[3], box)
        mp.tap(row(other))
        check('— 눌러서(터치) 그 안으로', bool(ready(mp, other)), st(mp))
        mp.tap('#lec-fpick-recent')
        check('— ▾ 도 터치로', bool(until(mp, lambda: (x := st(mp)) and x['drop'], 5000)), st(mp))
        mp.set_viewport_size({'width': 390, 'height': 760})
        mp.wait_for_timeout(200)
        box = mp.evaluate("() => { const r = document.querySelector('#lec-fpick .dialog-box').getBoundingClientRect(); return [r.left, r.right, innerWidth]; }")
        check('좁은 창(390px)에서도 창이 화면 안에', box[0] >= 0 and box[1] <= box[2], box)
        mctx.close()

        print('[영어]')
        page.evaluate("() => import('/static/js/api.js').then((m) => m.postJSON('/api/config', { language: 'en' }))")
        page.reload()
        page.wait_for_selector('#lec-tree .row', timeout=20000)
        page.click('#lec-btn-open')
        ready(page, roots)
        words = page.evaluate("() => [document.querySelector('#lec-fpick-title').textContent, document.querySelector('#lec-fpick-newbtn').textContent, document.querySelector('#lec-fpick-open').textContent, document.querySelector('#lec-fpick-recent').getAttribute('aria-label'), document.querySelector('#lec-fpick-list .fpick-tag')?.textContent]")
        check('영어: 제목·새 폴더·열기·▾·열림', words == ['Open folder', 'New folder', 'Open', 'Recently opened folders', 'Open'], words)
        page.keyboard.press('Escape')
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)

report()
