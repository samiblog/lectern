"""폴더 개요의 마인드맵 (D231).

- 하위 폴더가 있는 폴더의 개요 맨 아래에 — 가운데는 그 폴더, 가지는 하위 폴더(문서 수), 잎은 문서. 숨김·제외 폴더와 문서가 아닌 파일은 없다.
- 문서를 누르면 그 문서 (Ctrl+누르기는 새 문서 탭), 폴더를 누르면 그 폴더의 개요. 하위 폴더가 없는 폴더는 그리지 않는다.
- 사이드바 '문서' 의 '전체' 를 누르면 전체 개요 (D232 — 이미 펼쳐 있어도·문서를 읽는 중에도), 다른 하위 묶음은 목록만.
- 큰 폴더는 깊은 폴더부터 접어 둔다 — 글이 읽히는 크기, 동그라미로 펼치면 길어진다. 작은 나무를 키우지 않는다.
- 밖에서 문서를 더하면 같은 마인드맵에 (접고 펼친 것 그대로), 열어 보기 전에 바뀐 문서는 호박색, '제목' 표시를 따른다.
- 휠은 개요를 스크롤하고 Ctrl+휠은 확대, 맞추기. ✕ 는 모든 폴더에서 끄고 설정에, '마인드맵으로 보기' 로 다시 켠다.
- 선과 동그라미는 회색 한 가지, 폴더 이름은 둥근 테두리. 그리는 중에 다른 화면으로 가도 오류 없음. 좁은 창·영어 화면·바깥 요청 없음."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-fmap-'))
proj = base / '구리 과제'
config = base / 'config'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


write(proj / '개요.md', '# 프로젝트 개요\n\n구리 과제.\n')
write(proj / '메모.md', '# 메모\n')
write(proj / '분석' / '재고.md', '# 재고 분석\n')
write(proj / '분석' / '가격.md', '# 가격 분석\n')
write(proj / '분석' / '세부' / '칠레.md', '# 칠레 광산\n')
write(proj / '분석' / '세부' / '페루.md', '# 페루 광산\n')
write(proj / '자료집' / '발표.html', '<!doctype html><title>발표 자료</title><h1>발표</h1>')
write(proj / '자료집' / '표.csv', 'a,b\n1,2\n')            # 문서가 아니다
write(proj / '.숨김' / '비밀.md', '# 비밀\n')               # 숨김 폴더
write(proj / 'node_modules' / 'x' / 'readme.md', '# x\n')   # 제외 폴더
write(proj / '그림만' / 'a.png', 'png')                      # 문서가 없는 폴더
# 큰 폴더: 하위 폴더 여덟 × (문서 다섯 + 그 아래 폴더 둘 × 문서 넷) = 문서 백넷
for i in range(8):
    for j in range(5):
        write(proj / '큰 폴더' / f'장{i + 1}' / f'문서{j + 1}.md', f'# 장{i + 1}의 문서 {j + 1}\n')
    for k in range(2):
        for j in range(4):
            write(proj / '큰 폴더' / f'장{i + 1}' / f'절{k + 1}' / f'글{j + 1}.md', f'# 글 {j + 1}\n')
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? ''].join('|') : ''"
MM = """() => { const m = window.__S?.pane?.view?.querySelector('.ov-mm'); if (!m) return null; const svg = m.querySelector('svg.ov-mm-svg');
  return { nodes: m.querySelectorAll('g.markmap-node').length, root: m.querySelector('.mm-root')?.textContent,
    dirs: [...m.querySelectorAll('.mm-dir')].map((x) => x.dataset.dir), docs: [...m.querySelectorAll('.mm-doc')].map((x) => x.dataset.doc),
    labels: [...m.querySelectorAll('.mm-doc')].map((x) => x.textContent), fresh: [...m.querySelectorAll('.mm-fresh')].map((x) => x.dataset.doc),
    counts: [...m.querySelectorAll('.mm-dir')].map((x) => x.nextElementSibling?.textContent), folded: m.querySelectorAll('g.markmap-fold').length,
    h: svg.getBoundingClientRect().height, w: svg.getBoundingClientRect().width, t: svg.querySelector(':scope > g')?.getAttribute('transform'),
    last: m.closest('section')?.nextElementSibling === null && m.closest('section') === m.closest('.overview').lastElementChild }; }"""
CONFIG = "() => import('/static/js/api.js').then((m) => m.getJSON('/api/config')).then((c) => c.overview_mindmap)"


def go(page, kind, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: {json.dumps(kind)}, path: {json.dumps(path)} }}))")
    until(page, lambda: page.evaluate(VIEW) == f'{kind}|{path}', ms=10000)
    page.wait_for_timeout(200)


def steady(page):
    """Markmap 의 전환이 멈출 때까지 — 그때의 값"""
    last = None
    for _ in range(40):
        page.wait_for_timeout(150)
        now = page.evaluate(MM)
        if now and last and now['t'] == last['t'] and now['h'] == last['h'] and now['nodes'] == last['nodes']:
            return now
        last = now
    return last


def scale(t):
    return round(float(t.split('scale(')[1].rstrip(')')), 3) if t and 'scale(' in t else None


def node_box(page, sel):
    return page.locator(f'.ov-mm:visible {sel}').first.bounding_box()


server, url, port = serve(proj, config)
outside = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 900})
        page.on('request', lambda r: outside.append(r.url) if not r.url.startswith(url) and not r.url.startswith('data:') else None)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        until(page, lambda: page.evaluate(VIEW) == 'overview|', ms=10000)

        print('[프로젝트 개요 — 맨 아래 마인드맵]')
        mm = until(page, lambda: (page.evaluate(MM) or {}).get('nodes', 0) > 3 and page.evaluate(MM), ms=20000)
        mm = steady(page)
        check('개요 맨 아래의 절', mm and mm['last'], mm)
        check('가운데는 프로젝트 이름', mm and mm['root'] == '구리 과제', mm and mm['root'])
        check('가지는 문서가 든 폴더 — 숨김·제외·문서 없는 폴더는 없다', mm and set(mm['dirs']) >= {'분석', '분석/세부', '자료집', '큰 폴더'} and not any(d.startswith(('.숨김', 'node_modules', '그림만')) for d in mm['dirs']), mm and mm['dirs'])
        check('잎은 문서 — html 도, csv 는 아니다', mm and {'개요.md', '메모.md', '분석/재고.md', '분석/세부/칠레.md', '자료집/발표.html'} <= set(mm['docs']) and not any(d.endswith('.csv') for d in mm['docs']), mm and mm['docs'])
        check('폴더 옆은 그 안의 문서 수', mm and mm['counts'][mm['dirs'].index('분석')] == '4' and mm['counts'][mm['dirs'].index('큰 폴더')] == '104', mm and list(zip(mm['dirs'], mm['counts'])))
        check('작은 폴더는 깊이까지 펼치고 큰 폴더의 장은 접어 둔다 — 그 안의 글은 처음에 그리지 않는다', mm and not any(d.startswith('큰 폴더/') for d in mm['docs']) and mm['folded'] >= 1, mm and (mm['folded'], len(mm['docs'])))
        check('작은 나무를 키우지 않는다 — 배율 1 이하, 글이 읽히는 크기', mm and 0.75 <= (scale(mm['t']) or 0) <= 1, mm and mm['t'])
        check('높이는 나무에 맞춘다 (140~900px)', mm and 140 <= mm['h'] <= 900, mm and mm['h'])
        check('개요의 폭 안', mm and mm['w'] <= 900, mm and mm['w'])
        strokes = page.evaluate("() => [...new Set([...document.querySelectorAll('.ov-mm path.markmap-link, .ov-mm g.markmap-node > line, .ov-mm g.markmap-node > circle')].map((e) => getComputedStyle(e).stroke))]")
        fills = page.evaluate("() => [...new Set([...document.querySelectorAll('.ov-mm g.markmap-fold > circle')].map((e) => getComputedStyle(e).fill))]")
        check('선·동그라미는 회색 한 가지 (접힌 동그라미의 채움도)', strokes == ['rgb(154, 154, 154)'] and fills == ['rgb(154, 154, 154)'], (strokes, fills))
        boxes = page.evaluate("() => [...document.querySelectorAll('.ov-mm .mm-dir, .ov-mm .mm-root')].map((e) => { const c = getComputedStyle(e); return [c.borderTopStyle, c.borderTopColor, c.borderTopLeftRadius, c.borderBottomRightRadius].join(' '); })")
        check('폴더 이름(가운데도)은 둥근 회색 테두리', boxes and set(boxes) == {'solid rgb(154, 154, 154) 4px 4px'}, sorted(set(boxes)))
        docbox = page.evaluate("() => getComputedStyle(document.querySelector('.ov-mm .mm-doc')).borderTopStyle")
        check('문서 이름에는 테두리가 없다', docbox == 'none', docbox)
        fs = page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.ov-mm .mm-doc')).fontSize) * (new DOMMatrix(getComputedStyle(document.querySelector('.ov-mm svg > g')).transform).a || 1)")
        check('보이는 글자 크기 10px 이상', fs >= 10, fs)

        print('[누르기]')
        page.locator('.ov-mm:visible .mm-doc[data-doc="분석/재고.md"]').click()
        expect(page, '문서를 누르면 그 문서', lambda: page.evaluate(VIEW) == 'doc|분석/재고.md', ms=8000)
        go(page, 'overview', '')
        until(page, lambda: page.evaluate(MM), ms=8000)
        steady(page)
        tabs_before = page.evaluate("() => window.__S.tab.panes.length")
        page.locator('.ov-mm:visible .mm-doc[data-doc="메모.md"]').click(modifiers=['Control'])
        expect(page, 'Ctrl+누르기는 새 문서 탭', lambda: page.evaluate("() => window.__S.tab.panes.length") == tabs_before + 1, ms=8000)
        go(page, 'overview', '')
        steady(page)
        page.locator('.ov-mm:visible .mm-dir[data-dir="분석"]').click()
        expect(page, '폴더를 누르면 그 폴더의 개요', lambda: page.evaluate(VIEW) == 'overview|분석', ms=8000)
        sub = until(page, lambda: (page.evaluate(MM) or {}).get('root') == '분석' and page.evaluate(MM), ms=10000)
        check('하위 폴더의 개요 — 가운데는 그 폴더, 문서 경로는 프로젝트에서', sub and sub['dirs'] == ['분석/세부'] and {'분석/재고.md', '분석/세부/칠레.md'} <= set(sub['docs']), sub)
        check('사이드바 트리도 그 폴더를 펼친다', page.evaluate("() => window.__S.open.has('분석')"))
        go(page, 'overview', '자료집')
        page.wait_for_timeout(600)
        check('하위 폴더가 없는 폴더는 그리지 않는다 — 문서 목록과 같다', page.evaluate(MM) is None and page.evaluate("() => !document.querySelector('.ov-mm-off')"))

        print("[사이드바 '문서' 의 '전체' — 전체 개요로 (D232)]")
        go(page, 'overview', '분석')
        heads = page.evaluate("() => [...document.querySelectorAll('#lec-docs .kind-head')].map((b) => b.dataset.kind + (b.classList.contains('open') ? '*' : ''))")
        check("하위 묶음 머리줄 — '전체' 가 펼쳐 있다", heads[:1] == ['all*'] and 'html' in heads and 'md' in heads, heads)
        page.locator('#lec-docs .kind-head[data-kind="all"]').click()
        expect(page, "하위 폴더 개요에서 이미 펼친 '전체' 를 누르면 프로젝트 전체 개요와 그 마인드맵", lambda: page.evaluate(VIEW) == 'overview|' and (page.evaluate(MM) or {}).get('root') == '구리 과제', ms=8000,
               detail=lambda: page.evaluate(VIEW))
        go(page, 'overview', '분석')
        page.locator('#lec-docs .kind-head[data-kind="md"]').click()
        page.wait_for_timeout(400)
        check("'문서' 는 사이드바 목록만 — 가운데는 그대로", page.evaluate(VIEW) == 'overview|분석' and page.evaluate("() => document.querySelector('#lec-docs .kind-head.open')?.dataset.kind") == 'md', page.evaluate(VIEW))
        go(page, 'doc', '분석/재고.md')
        page.locator('#lec-docs .kind-head[data-kind="html"]').click()
        page.wait_for_timeout(400)
        check("문서를 읽다가 'HTML' — 문서 그대로", page.evaluate(VIEW) == 'doc|분석/재고.md', page.evaluate(VIEW))
        page.locator('#lec-docs .kind-head[data-kind="all"]').click()
        expect(page, "문서를 읽다가 '전체' — 전체 개요, 목록도 '전체'", lambda: page.evaluate(VIEW) == 'overview|' and page.evaluate("() => document.querySelector('#lec-docs .kind-head.open')?.dataset.kind") == 'all', ms=8000,
               detail=lambda: page.evaluate(VIEW))

        print('[큰 폴더 — 접힌 것을 펼치기]')
        go(page, 'overview', '큰 폴더')
        big = until(page, lambda: (page.evaluate(MM) or {}).get('root') == '큰 폴더' and page.evaluate(MM), ms=10000)
        big = steady(page)
        check('장 여덟이 보이고 그 아래 절은 접는다', big and len([d for d in big['dirs'] if d.count('/') == 1]) == 8 and big['folded'] >= 8, big and (big['dirs'], big['folded']))
        check('큰 폴더도 글이 읽힌다 (배율 0.75 이상)', big and (scale(big['t']) or 0) >= 0.75, big and big['t'])
        h0 = big['h'] if big else 0
        circle = page.locator('.ov-mm:visible g.markmap-node.markmap-fold circle').first
        circle.click()
        opened = steady(page)
        check('동그라미로 펼치면 길어지고 그 안이 보인다', opened and opened['h'] > h0 and opened['nodes'] > big['nodes'], opened and (h0, opened['h'], big['nodes'], opened['nodes']))

        print('[밖에서 문서를 더함 — 같은 마인드맵에]')
        page.evaluate("() => { document.querySelector('.ov-mm').__mark = 1; }")
        n_folded = opened['folded'] if opened else 0
        write(proj / '큰 폴더' / '장1' / '새 문서.md', '# 새로 쓴 문서\n')
        got = expect(page, '새 문서가 마인드맵에 (호박색 — 열어 보기 전에 바뀜)', lambda: '큰 폴더/장1/새 문서.md' in ((page.evaluate(MM) or {}).get('fresh') or []) and page.evaluate(MM), ms=15000,
                     detail=lambda: page.evaluate(MM))
        steady(page)
        check('같은 마인드맵 — 다시 만들지 않는다', page.evaluate("() => document.querySelector('.ov-mm')?.__mark === 1"))
        check('펼친 것은 그대로', got and page.evaluate(MM)['folded'] == n_folded, got and (n_folded, page.evaluate(MM)['folded']))

        print('[제목 표시]')
        go(page, 'overview', '')
        steady(page)
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ show_titles: true })).then(() => import('/static/js/store.js')).then((m) => m.emit('titles'))")
        expect(page, "'제목' 표시면 문서의 제목", lambda: '재고 분석' in ((page.evaluate(MM) or {}).get('labels') or []) or '프로젝트 개요' in ((page.evaluate(MM) or {}).get('labels') or []), ms=8000,
               detail=lambda: page.evaluate(MM)['labels'])
        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ show_titles: false })).then(() => import('/static/js/store.js')).then((m) => m.emit('titles'))")
        expect(page, '끄면 파일 이름', lambda: '메모.md' in ((page.evaluate(MM) or {}).get('labels') or []), ms=8000)

        print('[휠·확대·맞추기]')
        page.locator('.ov-mm:visible').scroll_into_view_if_needed()
        before = steady(page)
        top0 = page.evaluate("() => window.__S.pane.scroller.scrollTop")
        page.evaluate("() => { window.__S.pane.scroller.scrollTop = Math.max(0, window.__S.pane.scroller.scrollTop - 200); }")
        page.wait_for_timeout(200)
        top1 = page.evaluate("() => window.__S.pane.scroller.scrollTop")
        bx = page.locator('.ov-mm:visible svg.ov-mm-svg').bounding_box()
        page.mouse.move(bx['x'] + bx['width'] / 2, bx['y'] + min(60, bx['height'] / 2))
        page.mouse.wheel(0, 300)
        page.wait_for_timeout(400)
        check('휠만 굴리면 개요가 스크롤된다 — 마인드맵은 그대로', page.evaluate("() => window.__S.pane.scroller.scrollTop") > top1 and page.evaluate(MM)['t'] == before['t'],
              (top0, top1, page.evaluate("() => window.__S.pane.scroller.scrollTop")))
        bx = page.locator('.ov-mm:visible svg.ov-mm-svg').bounding_box()
        page.mouse.move(bx['x'] + bx['width'] / 2, bx['y'] + bx['height'] / 2)
        page.keyboard.down('Control')
        page.mouse.wheel(0, -300)
        page.keyboard.up('Control')
        zoomed = steady(page)
        check('Ctrl+휠은 마인드맵 확대', zoomed and (scale(zoomed['t']) or 0) > (scale(before['t']) or 0), zoomed and (before['t'], zoomed['t']))
        check('창 확대는 아니다', page.evaluate("() => window.__S.pane.view.style.zoom || ''") == '')
        page.locator('.ov-mm:visible [data-mm="fit"]').click()
        fit = steady(page)
        check('맞추기 — 처음 크기로', fit and scale(fit['t']) == scale(before['t']), fit and (before['t'], fit['t']))

        print('[좁은 창]')
        page.set_viewport_size({'width': 760, 'height': 800})
        narrow = until(page, lambda: (m := page.evaluate(MM)) and m['w'] < 700 and m, ms=6000)
        narrow = steady(page)
        over = page.evaluate("() => { const v = window.__S.pane.scroller; return v.scrollWidth - v.clientWidth; }")
        check('좁은 창 — 마인드맵이 칸 안에, 옆으로 넘치지 않는다', narrow and over <= 1, (narrow and narrow['w'], over))
        page.set_viewport_size({'width': 1300, 'height': 900})

        print('[닫기 · 다시 켜기]')
        go(page, 'overview', '')
        steady(page)
        page.locator('.ov-mm:visible [data-mm="off"]').click()
        expect(page, '✕ — 마인드맵을 걷고 설정에 끔', lambda: page.evaluate(MM) is None and page.evaluate(CONFIG) is False, ms=8000)
        expect(page, "그 자리에 '마인드맵으로 보기'", lambda: page.evaluate("() => document.querySelector('.ov-mm-off [data-mm=\"on\"]')?.textContent") == '마인드맵으로 보기')
        go(page, 'overview', '분석')
        page.wait_for_timeout(500)
        check('다른 폴더에서도 꺼져 있다', page.evaluate(MM) is None)
        page.locator('.ov-mm-off [data-mm="on"]').click()
        expect(page, '다시 켜면 바로 그 폴더의 마인드맵', lambda: (page.evaluate(MM) or {}).get('root') == '분석' and page.evaluate(CONFIG) is True, ms=10000)

        print('[개요를 그리자마자 다른 화면으로]')
        for i in range(6):   # 맞추기 전환이 시작되기 전에 마인드맵이 떨어진다 (scen_103b 가 찾음 — SVGLength 오류)
            page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'overview', path: '' }))")
            page.wait_for_timeout(40 * i)
            page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'doc', path: '메모.md' }))")
            page.wait_for_timeout(60)
        page.wait_for_timeout(800)
        go(page, 'overview', '')
        until(page, lambda: page.evaluate(MM), ms=8000)
        steady(page)
        for _ in range(3):   # 맞추기 전환을 시작한 같은 프레임에 마인드맵이 칸에서 떨어진다 — 전환은 다음 프레임에 svg 의 크기를 읽는다 (scen_103b 가 찾음 — 첫 개요를 그리자마자 문서를 열었다)
            page.evaluate("() => { const b = document.querySelector('#lec-view .ov-mm'); b.querySelector('[data-mm=\"fit\"]').click(); b.remove(); }")
            page.wait_for_timeout(500)
            go(page, 'doc', '메모.md')
            go(page, 'overview', '')
            until(page, lambda: page.evaluate(MM), ms=8000)
            steady(page)
        check('마인드맵이 맞추는 중에 떨어져도 화면 오류 없음', not errors, errors[:3])

        print('[인쇄 · 바깥 요청]')
        page.emulate_media(media='print')
        check('인쇄에는 없다', page.evaluate("() => getComputedStyle(document.querySelector('.ov-mm')).display") == 'none')
        page.emulate_media(media='screen')
        check('바깥 요청 없음', not outside, outside[:5])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)

# 영어 화면
base2 = Path(tempfile.mkdtemp(prefix='lec-fmap-en-'))
eng = base2 / 'copper'
cfg2 = base2 / 'config'
write(eng / 'notes.md', '# Notes\n')
write(eng / 'analysis' / 'stock.md', '# Stock\n')
cfg2.mkdir()
(cfg2 / 'config.json').write_text(json.dumps({'language': 'en', 'toc_visible': False}), encoding='utf-8')
server, url, port = serve(eng, cfg2)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 900})
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        print('[영어]')
        mm = until(page, lambda: (page.evaluate(MM) or {}).get('root') == 'copper' and page.evaluate(MM), ms=20000)
        texts = page.evaluate("() => [document.querySelector('.ov-mm-sec h2')?.textContent, document.querySelector('.ov-mm .rs-mm-hint')?.textContent, document.querySelector('.ov-mm .mm-dir')?.title]")
        check('영어 — Mind map, 안내, 폴더의 문서 수', texts[0] == 'Mind map' and texts[1].endswith('click a folder for its overview') and texts[2] == 'analysis — 1 document', texts)
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외 (영어)')
finally:
    stop(server, base2)
report()
