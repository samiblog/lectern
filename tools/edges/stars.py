"""별표 (D260): 우클릭해 달고 떼기(문서·폴더·자료·코드·최근 변경·검색·폴더 묶음의 여럿), 이름 옆의 ★, 맨 위 '별표' 묶음(별표가 있을 때만),
그 안의 펼치기·키·거르기·이름 바꾸기, 옮기거나 지운 것, 다른 프로젝트·다시 켜기, stars.md 를 밖에서 고친 때."""
import json
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import menu_items, menu_click, check, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-stars-'))
proj = base / 'proj'
other = base / 'other'
config = base / 'config'
for d in ('보고서', '조사/해외', '자료', '코드', 'node_modules/x'):
    (proj / d).mkdir(parents=True)
other.mkdir()


def put(rel, text='# 글\n\n본문.\n', root=proj):
    (root / rel).write_bytes(text.encode('utf-8'))


put('계획.md', '# 계획\n\n본문.\n')
put('보고서/최종-보고서.md', '# 최종 보고서\n\n본문.\n')
put('보고서/초안.md', '# 초안\n\n본문.\n')
put('조사/구리.md', '# 구리 시장\n\n본문.\n')
put('조사/해외/인도.md', '# 인도\n\n본문.\n')
put('자료/가격.csv', 'a,b\n1,2\n')
put('자료/수요.csv', 'a,b\n1,2\n')
put('코드/calc.py', 'x = 1\n')
put('node_modules/x/a.js', 'x\n')
put('.env', 'K=1\n')
put('다른 글.md', '# 다른 글\n', other)
put('둘째.md', '# 둘째\n', other)
config.mkdir()
(config / 'config.json').write_text(json.dumps({}), encoding='utf-8')
STARS = proj / '.lectern' / 'stars.md'
server, url, port = serve(proj, config)

SECS = "() => [...document.querySelectorAll('#lec-files > .side-sec')].filter((s) => !s.hidden).map((s) => s.id.slice(4) + (s.classList.contains('grow') ? ':open' : ''))"
MARKED = "(sel) => [...document.querySelectorAll(sel + ' .star-mark')].map((x) => { const r = x.closest('[data-doc],[data-dir],[data-path],[data-file]'); return r.dataset.doc ?? r.dataset.dir ?? r.dataset.path ?? r.dataset.file; })"
ROWS = "() => [...document.querySelectorAll('#lec-star-list .row')].map((r) => r.dataset.path + (r.classList.contains('gone') ? ' (없음)' : ''))"
COUNT = "() => document.querySelector('#lec-stars-count').textContent"
SEL = "() => { const r = document.querySelector('#lec-star-list .row.selected'); return r ? [r.dataset.path, r.dataset.at, document.querySelectorAll('#lec-star-list .row.selected').length, r === document.activeElement] : null; }"


def stars():
    for _ in range(40):
        try:
            return [x for x in STARS.read_text(encoding='utf-8').splitlines() if x.startswith('- ')] if STARS.exists() else []
        except OSError:
            time.sleep(0.05)
    return []


def saved():
    try:
        return json.loads((config / 'config.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        toast = lambda: page.text_content('#lec-toast') or ''
        head = lambda name: page.locator(f'#lec-{name}-head').click()

        def star(sel, label='별표 달기'):
            page.locator(sel).first.click(button='right')
            page.wait_for_selector('#lec-menu:not([hidden])')
            menu_click(page, label)

        print('[달기 — 문서와 폴더]')
        check('별표가 없으면 묶음이 없다', until(page, SECS)[0] == 'docs:open', page.evaluate(SECS))
        check('파일도 만들지 않는다', not STARS.exists())
        before = (proj / '계획.md').read_bytes()
        page.locator('#lec-tree .row[data-doc="계획.md"]').click(button='right')
        items = menu_items(page)
        check('메뉴 맨 위에 별표 달기', items[0].startswith('★ 별표 달기'), items[:3])
        menu_click(page, '별표 달기')
        check('이름 옆에 ★', until(page, lambda: page.evaluate(MARKED, '#lec-tree') == ['계획.md']), page.evaluate(MARKED, '#lec-tree'))
        check('맨 위에 별표 묶음 — 보던 문서 묶음은 그대로', page.evaluate(SECS)[:2] == ['stars', 'docs:open'], page.evaluate(SECS))
        check('첫 별표는 어디에 모이는지 알린다', '별표' in toast() and '묶음' in toast(), toast())
        check('stars.md 에 한 줄', stars() == ['- [계획.md](<계획.md>)'], stars())
        check('문서는 그대로', (proj / '계획.md').read_bytes() == before)
        star('#lec-tree .row[data-dir="조사"]')
        check('폴더도 — 머리줄의 개수 2', until(page, lambda: page.evaluate(COUNT) == '2'), page.evaluate(COUNT))
        check('폴더는 끝에 / 로 적는다', stars()[-1] == '- [조사/](<조사/>)', stars())
        page.locator('#lec-tree .row[data-doc="계획.md"]').click(button='right')
        check('달린 것은 별표 떼기', menu_items(page)[0].startswith('☆ 별표 떼기'), menu_items(page)[:2])
        page.keyboard.press('Escape')
        page.locator('#lec-tree .row[data-dir="보고서"]').click(button='right')
        names = menu_items(page)
        check('폴더 메뉴 — 별표·새 문서·경로 항목', names[0].startswith('★') and any('새 문서' in x for x in names) and any('위치 복사' in x for x in names), names)
        page.keyboard.press('Escape')

        print('[달기 — 자료·코드·최근 변경·검색]')
        head('others')
        page.wait_for_selector('#lec-others-list .row')
        page.locator('#lec-others-list .row[data-path="자료"] [data-toggle]').click()
        star('#lec-others-list .row[data-path="자료/가격.csv"]')
        check('자료에도 ★', until(page, lambda: '자료/가격.csv' in page.evaluate(MARKED, '#lec-others-list')))
        page.locator('#lec-others-list .row[data-path="node_modules"]').click(button='right')
        check('제외 폴더에는 별표가 없다', not any('별표' in x for x in menu_items(page)), menu_items(page))
        page.keyboard.press('Escape')
        head('code')
        page.locator('#lec-code-list .row[data-path="코드"] [data-toggle]').click()
        star('#lec-code-list .row[data-path="코드/calc.py"]')
        check('코드에도 ★', until(page, lambda: '코드/calc.py' in page.evaluate(MARKED, '#lec-code-list')))
        page.click('button[data-tab="recent"]')
        page.wait_for_selector('#lec-recent .row')
        star('#lec-recent .row[data-file="보고서/최종-보고서.md"]')
        check('최근 변경에서 달고, 거기에도 ★', until(page, lambda: '보고서/최종-보고서.md' in page.evaluate(MARKED, '#lec-recent')), page.evaluate(MARKED, '#lec-recent'))
        gap = page.evaluate("""() => { const r = document.querySelector('#lec-recent .row[data-file="보고서/최종-보고서.md"]'); const l = r.querySelector('.label').getBoundingClientRect(); const s = r.querySelector('.star-mark').getBoundingClientRect(); return [s.left - l.right, Math.abs((s.top + s.bottom) / 2 - (l.top + l.bottom) / 2)]; }""")
        check('별은 이름 바로 옆 같은 줄에', 0 <= gap[0] <= 12 and gap[1] < 4, gap)
        page.click('button[data-tab="search"]')
        page.fill('#lec-search-input', '구리')
        page.wait_for_selector('#lec-search-results .sr-name')
        star('#lec-search-results .sr-name[data-file="조사/구리.md"]')
        check('검색의 이름에서도', until(page, lambda: page.evaluate(MARKED, '#lec-search-results') == ['조사/구리.md']), page.evaluate(MARKED, '#lec-search-results'))
        page.click('button[data-tab="files"]')

        print('[별표 묶음]')
        head('stars')
        check('별표를 펼치면 나머지는 접힌다', until(page, lambda: page.evaluate(SECS)[:2] == ['stars:open', 'docs']), page.evaluate(SECS))
        want = ['조사', '가격.csv', '계획.md', '구리.md', '최종-보고서.md', 'calc.py']
        got = page.evaluate(ROWS)
        check('문서·자료·코드·폴더가 한 목록에 — 폴더 먼저', sorted(x.split('/')[-1] for x in got) == sorted(want) and got[0] == '조사', got)
        check('개수', page.evaluate(COUNT) == '6', page.evaluate(COUNT))
        check('상위 폴더를 흐리게 옆에', page.text_content('#lec-star-list .row[data-path="자료/가격.csv"] .sub') == '자료')
        sub = page.evaluate("""() => { const r = document.querySelector('#lec-star-list .row[data-path="자료/가격.csv"]'); const b = r.getBoundingClientRect(); return [b.right - r.querySelector('.sub').getBoundingClientRect().right, r.querySelector('.star-mark').getBoundingClientRect().left - r.querySelector('.label').getBoundingClientRect().right]; }""")
        check('별은 이름 옆, 폴더 이름은 오른쪽 끝', sub[0] < 14 and sub[1] < 12, sub)
        page.locator('#lec-star-list .row[data-path="계획.md"]').click()
        check('누르면 연다', until(page, lambda: page.evaluate("() => document.querySelector('.lec-pane:not([hidden]) .md-body h1')?.textContent") == '계획'))
        page.locator('#lec-star-list .row[data-path="조사"] [data-toggle]').first.click()
        got = page.evaluate(ROWS)
        check('폴더는 그 자리에서 펼친다', got[:3] == ['조사', '조사/해외', '조사/구리.md'] and got.count('조사/구리.md') == 2, got)

        print('[키 — 같은 파일이 두 줄이어도 끝까지]')
        page.locator('#lec-star-list .row').first.focus()
        page.keyboard.press('Home')
        seen = []
        for _ in range(len(got)):
            seen.append(page.evaluate(SEL))
            page.keyboard.press('ArrowDown')
        check('↓ 로 모든 줄을 한 번씩', [x[0] for x in seen] == got and all(x[2] == 1 and x[3] for x in seen), seen)
        page.keyboard.press('Home')
        page.keyboard.press('ArrowRight')
        page.keyboard.press('ArrowRight')
        check('→ 로 안쪽 폴더도 펼친다', page.evaluate(ROWS)[:3] == ['조사', '조사/해외', '조사/해외/인도.md'], page.evaluate(ROWS)[:4])
        page.keyboard.press('ArrowRight')
        page.keyboard.press('ArrowLeft')
        check('← 로 위 폴더', page.evaluate(SEL)[:2] == ['조사/해외', '조사'], page.evaluate(SEL))
        page.keyboard.press('Home')
        page.keyboard.press('ArrowLeft')
        page.keyboard.press('Control+Shift+E')
        check('Ctrl+Shift+E — 별표 다음은 문서', until(page, lambda: page.evaluate(SECS)[:2] == ['stars', 'docs:open']), page.evaluate(SECS))
        for _ in range(5):
            page.wait_for_timeout(120)
            page.keyboard.press('Control+Shift+E')
        check('한 바퀴 돌아 별표로', until(page, lambda: page.evaluate(SECS)[0] == 'stars:open'), page.evaluate(SECS))

        print('[거르기]')
        page.fill('#lec-filter', '구리')
        check('별표한 것과 별표한 폴더 안에서 — 같은 것은 한 번', until(page, lambda: page.evaluate(ROWS) == ['조사/구리.md']), page.evaluate(ROWS))
        check('머리줄의 개수도 맞는 수', page.evaluate(COUNT) == '1', page.evaluate(COUNT))
        page.fill('#lec-filter', '인도')
        check('폴더 안의 것도', until(page, lambda: page.evaluate(ROWS) == ['조사/해외/인도.md']), page.evaluate(ROWS))
        page.fill('#lec-filter', '초안')
        check('별표가 아닌 것은 나오지 않는다', until(page, lambda: '일치하는 것이 없습니다' in page.text_content('#lec-star-list')), page.text_content('#lec-star-list'))
        page.fill('#lec-filter', '')

        print('[떼기·이름 바꾸기·지운 것]')
        star('#lec-star-list .row[data-path="코드/calc.py"]', '별표 떼기')
        check('묶음에서 떼면 사라진다', until(page, lambda: '코드/calc.py' not in page.evaluate(ROWS)) and len(stars()) == 5, stars())
        check('파일은 그대로', (proj / '코드/calc.py').exists())
        page.locator('#lec-star-list .row[data-path="보고서/최종-보고서.md"]').click()
        page.keyboard.press('F2')
        page.wait_for_selector('#lec-rename:not([hidden])')
        page.fill('#lec-rename-input', '최종-보고서-2.md')
        page.keyboard.press('Enter')
        check('이름을 바꾸면 별표가 따라간다', until(page, lambda: '보고서/최종-보고서-2.md' in page.evaluate(ROWS)), page.evaluate(ROWS))
        page.wait_for_timeout(900)
        check('따라간 뒤에도 한 줄 — 흐린 줄이 남지 않는다', page.evaluate(ROWS).count('보고서/최종-보고서-2.md') == 1 and not any('(없음)' in x for x in page.evaluate(ROWS)), page.evaluate(ROWS))
        check('stars.md 도 새 이름', '- [보고서/최종-보고서-2.md](<보고서/최종-보고서-2.md>)' in stars() and not any('최종-보고서.md' in x for x in stars()), stars())
        (proj / '자료/가격.csv').unlink()
        check('밖에서 지우면 흐린 줄로 남는다', until(page, lambda: '자료/가격.csv (없음)' in page.evaluate(ROWS), 9000), page.evaluate(ROWS))
        page.locator('#lec-star-list .row.gone').click()
        check('누르면 까닭을 알린다', '이 자리에 없습니다' in toast(), toast())
        page.locator('#lec-star-list .row.gone').click(button='right')
        names = menu_items(page)
        check('흐린 줄의 메뉴는 별표 떼기부터', names[0].startswith('☆ 별표 떼기') and len(names) <= 3, names)
        menu_click(page, '별표 떼기')
        check('떼면 사라진다', until(page, lambda: not any('(없음)' in x for x in page.evaluate(ROWS))), page.evaluate(ROWS))

        print('[폴더 묶음 — 여럿 한꺼번에]')
        head('folder')
        page.wait_for_selector('#lec-folder-list .row[data-path="보고서"]')
        if page.get_attribute('#lec-folder-list .row[data-path="보고서"]', 'aria-expanded') != 'true':
            page.locator('#lec-folder-list .row[data-path="보고서"] [data-toggle]').click()
        page.wait_for_selector('#lec-folder-list .row[data-path=".env"]')
        page.locator('#lec-folder-list .row[data-path=".env"]').click(button='right')
        check('숨긴 파일에는 별표가 없다', not any('별표' in x for x in menu_items(page)), menu_items(page))
        page.keyboard.press('Escape')
        page.locator('#lec-folder-list .row[data-path="보고서"]').click(modifiers=['Control'])
        page.locator('#lec-folder-list .row[data-path="보고서/초안.md"]').click(modifiers=['Control'])
        page.locator('#lec-folder-list .row[data-path=".env"]').click(modifiers=['Control'])
        page.locator('#lec-folder-list .row[data-path="보고서/초안.md"]').click(button='right')
        names = menu_items(page)
        check('고른 것 가운데 달 수 있는 둘만', names[0].startswith('★ 별표 달기 (2개)'), names[0])
        menu_click(page, '별표 달기')
        check('둘 다 달린다', until(page, lambda: page.evaluate(COUNT) == '6') and '- [보고서/](<보고서/>)' in stars() and '- [보고서/초안.md](<보고서/초안.md>)' in stars(), stars())

        print('[밖에서 고친 stars.md · 다시 켜기]')
        STARS.write_bytes(STARS.read_bytes() + '메모: 아래는 먼저 볼 것\n- [자료/수요.csv](자료/수요.csv)\n'.encode('utf-8'))
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        check('AI 나 사람이 더한 줄도 — 창으로 돌아오면', until(page, lambda: page.evaluate(COUNT) == '7'), page.evaluate(COUNT))
        head('stars')
        check('설정에 남는다', until(page, lambda: saved().get('files_open') == 'star'), saved().get('files_open'))
        page.reload()
        check('다시 켜도 별표 묶음이 펼쳐져 있다', until(page, lambda: page.evaluate(SECS)[0] == 'stars:open' and len(page.evaluate(ROWS)) == 7, 12000), (page.evaluate(SECS), page.evaluate(ROWS)))
        star('#lec-star-list .row[data-path="자료/수요.csv"]', '별표 떼기')
        check('사람이 적은 글은 그대로', until(page, lambda: page.evaluate(COUNT) == '6') and '메모: 아래는 먼저 볼 것' in STARS.read_text(encoding='utf-8'))

        print('[목록에 없는 파일 — 파일이 많아 잘렸거나 아직 읽지 않은 것]')
        page.evaluate("""() => import('/static/js/store.js').then(({ S, emit }) => {   // 있는데 받은 목록에는 없는 것처럼
          const drop = (nodes) => nodes.filter((n) => n.path !== '자료/수요.csv').map((n) => (n.children ? { ...n, children: drop(n.children) } : n));
          S.tab.others.data = { ...S.tab.others.data, tree: drop(S.tab.others.data.tree) }; emit('doc-kinds');
          return import('/static/js/stars.js').then((m) => m.setStars(['자료/수요.csv'], true)); })""")
        check('없어진 것으로 보이지 않는다', until(page, lambda: '자료/수요.csv' in page.evaluate(ROWS)), page.evaluate(ROWS))
        page.locator('#lec-star-list .row[data-path="자료/수요.csv"]').click()
        check('눌러 연다', until(page, lambda: '수요.csv' in (page.text_content('.doc-tab.active, .doc-tab.on, .doc-tab[aria-selected="true"]') or '')), page.evaluate("() => [...document.querySelectorAll('.doc-tab')].map((x) => x.className + ':' + x.textContent)"))
        star('#lec-star-list .row[data-path="자료/수요.csv"]', '별표 떼기')
        until(page, lambda: page.evaluate(COUNT) == '6')

        print('[다른 프로젝트]')
        page.evaluate("(p) => import('/static/js/api.js').then((m) => m.postJSON('/api/open', { path: p }))", str(other))
        page.reload()
        page.wait_for_selector('.lec-tab', timeout=12000)
        tab = page.locator('.lec-tab', has_text='other')
        tab.first.click()
        page.wait_for_selector('#lec-tree .row[data-doc="둘째.md"]')
        check('별표가 없는 프로젝트에는 묶음이 없고 문서가 펼쳐져 있다', until(page, lambda: page.evaluate(SECS)[0] == 'docs:open'), page.evaluate(SECS))
        star('#lec-tree .row[data-doc="둘째.md"]')
        check('첫 별표를 달아도 보던 묶음 그대로', until(page, lambda: page.evaluate(SECS)[:2] == ['stars', 'docs:open']), page.evaluate(SECS))
        head('stars')
        star('#lec-star-list .row', '별표 떼기')
        check('마지막 별표를 떼면 문서 묶음으로', until(page, lambda: page.evaluate(SECS)[0] == 'docs:open'), page.evaluate(SECS))
        star('#lec-tree .row[data-doc="다른 글.md"]')
        page.wait_for_timeout(300)
        check('다시 달아도 저절로 넘어가지 않는다', page.evaluate(SECS)[:2] == ['stars', 'docs:open'], page.evaluate(SECS))
        page.locator('.lec-tab', has_text='proj').first.click()
        check('앞 프로젝트의 별표는 그대로', until(page, lambda: page.evaluate(COUNT) == '6'), page.evaluate(COUNT))
        page.wait_for_timeout(300)
        check('화면 오류가 없다', not errors, errors)
        b.close()
except Exception:   # noqa: BLE001
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
