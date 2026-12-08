"""폴더 개요의 종류 (D233) — 문서·자료·코드·작업·모두.

- 개요 머리의 단추 다섯: 고른 종류로 머리의 수·최근 변경·하위 폴더·이 폴더의 파일·마인드맵이 바뀐다. 종류를 바꿔도 뒤로 기록은 한 칸.
- 자료는 사이드바 '자료' 와 같게 (켜지 않은 PDF·오피스·그림·csv, 코드는 빼고), 코드는 코드만, 모두는 문서와 파일 모두. 숨김·제외 폴더는 없다.
- 파일을 누르면 사이드바처럼 — csv·코드는 읽기 화면, 오피스는 기본 앱(서버에 열기 요청 — 실행하지 않는다), PDF 는 PDF 보기. 우클릭은 사이드바와 같은 메뉴.
- 작업: 그 폴더 아래 문서마다 형광펜·열린 할 일 줄 — 누르면 그 문서의 그 줄. 마인드맵은 문서와 그 수까지.
- 하위 폴더·위 폴더·마인드맵의 폴더로 옮겨도 종류는 그대로. 뒤로 가면 그때의 종류.
- 처음 종류는 사이드바에서 펼친 묶음. 사이드바 자료·코드·폴더·작업·문서 목록의 폴더를 한 번 누르면 그 종류의 개요 (두 번 누르면 펼치고 접기는 그대로).
  제외 폴더·숨긴 폴더는 개요를 열지 않는다. ('문서' 의 '전체' 가 문서 개요인 것은 foldermap.py — D232)
- 밖에서 파일을 더하면 자료 개요가, 할 일을 더하면 작업 개요가 바로 바뀐다. 영어 화면, 화면 오류·바깥 요청 없음."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-ovkinds-'))
proj = base / '구리 과제'
config = base / 'config'


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    return path


write(proj / '개요.md', '# 프로젝트 개요\n\n- [ ] 자료 모으기\n- [x] 끝난 일\n\n<mark>중요한 결론</mark>\n')
write(proj / 'README.txt', 'hello')
write(proj / '분석' / '재고.md', '# 재고 분석\n\n<mark>재고가 줄었다</mark> 그리고 <mark class="pink">가격</mark>.\n\n- [ ] 표 다시 그리기\n')
write(proj / '분석' / '가격.csv', 'a,b\n1,2\n')
write(proj / '분석' / 'run.py', 'print(1)\n')
write(proj / '분석' / '세부' / '칠레.md', '# 칠레\n\n- [ ] 광산 자료 확인\n')
write(proj / '분석' / '세부' / '그림.png', 'png')
write(proj / '자료' / '보고서.docx', 'x')
write(proj / '자료' / '통계.xlsx', 'x')
write(proj / '자료' / '원문.pdf', '%PDF-1.4\n')
write(proj / '코드' / 'main.js', 'console.log(1)\n')
write(proj / '코드' / 'lib' / 'util.js', 'export {}\n')
write(proj / 'node_modules' / 'x' / 'a.js', 'x')       # 제외 폴더
write(proj / '.숨김' / '비밀.csv', 'a\n')              # 숨김 폴더
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}), encoding='utf-8')

VIEW = "() => window.__S ? [window.__S.view?.type || '', window.__S.view?.path ?? '', window.__S.view?.kind || ''].join('|') : ''"
OV = """() => { const v = window.__S?.pane?.view; if (!v?.classList.contains('overview')) return null;
  const q = (s) => [...v.querySelectorAll(s)];
  return { kind: q('.ov-kinds button[aria-pressed="true"]').map((b) => b.dataset.kind).join(','), sub: v.querySelector('.ov-sub')?.textContent,
    h2: q('.ov-sec h2').map((h) => h.textContent), dirs: q('.ov-dirs button').map((b) => [b.dataset.dir, b.querySelector('.meta').textContent.split(',')[0]]),
    files: q('.ov-files button').map((b) => b.dataset.file ?? b.dataset.doc), recent: q('.ov-rail button').map((b) => b.dataset.file ?? b.dataset.doc),
    work: q('.ov-wdoc').map((d) => [d.querySelector('.ov-wtitle').dataset.doc, ...[...d.querySelectorAll('.ov-witems button')].map((b) => b.textContent.trim())]),
    empty: v.querySelector('.ov-empty')?.textContent || '', status: document.querySelector('#lec-status')?.textContent || '' }; }"""
MM = """() => { const m = window.__S?.pane?.view?.querySelector('.ov-mm'); if (!m) return null;
  return { kind: m.dataset.kind, nodes: m.querySelectorAll('g.markmap-node').length, dirs: [...m.querySelectorAll('.mm-dir')].map((x) => x.dataset.dir),
    files: [...m.querySelectorAll('.mm-file')].map((x) => x.dataset.file), docs: [...m.querySelectorAll('.mm-doc')].map((x) => x.dataset.doc),
    counts: [...m.querySelectorAll('.mm-count')].map((x) => x.textContent) }; }"""
HIST = "() => window.__S.pane.history.length"


def go(page, path, kind=None):
    arg = {'type': 'overview', 'path': path} | ({'kind': kind} if kind else {})
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {json.dumps(arg, ensure_ascii=False)}))")
    until(page, lambda: page.evaluate(VIEW).startswith(f'overview|{path}|') and page.evaluate(OV), ms=10000)
    page.wait_for_timeout(250)


def pick(page, kind):
    page.click(f'#lec-view .ov-kinds button[data-kind="{kind}"]')
    until(page, lambda: (page.evaluate(OV) or {}).get('kind') == kind, ms=10000)
    page.wait_for_timeout(250)
    return page.evaluate(OV)


def mm_ready(page, kind):
    return until(page, lambda: (m := page.evaluate(MM)) and m['kind'] == kind and m['nodes'] > 2 and m, ms=15000)


server, url, port = serve(proj, config)
outside = []
opened = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1300, 'height': 950})
        page.on('request', lambda r: outside.append(r.url) if not r.url.startswith(url) and not r.url.startswith('data:') else None)
        page.on('request', lambda r: opened.append(json.loads(r.post_data or '{}').get('path')) if r.url.endswith('/api/open-external') else None)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; })")
        until(page, lambda: page.evaluate(VIEW).startswith('overview||'), ms=10000)

        print('[처음 — 사이드바의 문서 묶음이면 문서]')
        ov = until(page, lambda: page.evaluate(OV), ms=10000)
        check('단추 다섯 — 문서가 골라져 있다', page.evaluate("() => [...document.querySelectorAll('#lec-view .ov-kinds button')].map((b) => b.textContent)") == ['문서', '자료', '코드', '작업', '모두'] and ov['kind'] == 'docs', ov)
        check('— 화면에 종류가 적힌다 (뒤로 가면 그 종류로)', page.evaluate(VIEW) == 'overview||docs', page.evaluate(VIEW))
        hist = page.evaluate(HIST)

        print('[자료]')
        ov = pick(page, 'files')
        check("머리 — '자료 6개, 폴더 2개'", ov['sub'] == '자료 6개, 폴더 2개', ov['sub'])
        check('폴더 — 자료가 든 것만, 그 수 (코드만 든 폴더·숨김·제외 폴더는 없다)', ov['dirs'] == [['분석', '자료 2개'], ['자료', '자료 3개']], ov['dirs'])
        check("이 폴더의 자료 — README.txt 만 (문서·코드는 없다)", ov['files'] == ['README.txt'] and '이 폴더의 자료' in ov['h2'], ov)
        check('최근 변경 — 하위 폴더의 자료까지, 문서·코드 없이', set(ov['recent']) <= {'README.txt', '분석/가격.csv', '분석/세부/그림.png', '자료/보고서.docx', '자료/통계.xlsx', '자료/원문.pdf'} and len(ov['recent']) == 6, ov['recent'])
        check('— 상태 막대에도 그 수', '자료 6개' in ov['status'], ov['status'])
        check('종류를 바꿔도 뒤로 기록은 한 칸', page.evaluate(HIST) == hist and page.evaluate(VIEW) == 'overview||files', (hist, page.evaluate(HIST)))
        mm = mm_ready(page, 'files')
        check('마인드맵 — 자료 파일이 잎, 켜지 않은 PDF 는 문서로 (PDF 보기), 문서·코드는 없다', mm and '분석/세부/그림.png' in mm['files'] and mm['docs'] == ['자료/원문.pdf']
              and not any(f.endswith(('.py', '.js', '.md')) for f in mm['files']), mm)

        print('[누르기 — 사이드바처럼]')
        page.click('#lec-view .ov-dirs button[data-dir="자료"]')
        until(page, lambda: page.evaluate(VIEW) == 'overview|자료|files', ms=8000)
        ov = until(page, lambda: (o := page.evaluate(OV)) and o['files'] and o, ms=8000)
        check('폴더 카드 — 그 폴더의 자료 개요 (종류 그대로)', ov['kind'] == 'files' and sorted(ov['files']) == ['자료/보고서.docx', '자료/원문.pdf', '자료/통계.xlsx'], ov)
        opened.clear()
        page.click('#lec-view .ov-files button[data-file="자료/보고서.docx"]')
        expect(page, 'Word 파일 — 기본 앱으로 (서버에 열기 요청, 화면은 그대로)', lambda: opened == ['자료/보고서.docx'] and page.evaluate(VIEW) == 'overview|자료|files', lambda: (opened, page.evaluate(VIEW)))
        page.click('#lec-view .ov-files button[data-doc="자료/원문.pdf"]')
        expect(page, 'PDF — PDF 보기로', lambda: page.evaluate(VIEW) == 'doc|자료/원문.pdf|', lambda: page.evaluate(VIEW), ms=10000)
        page.keyboard.press('Alt+ArrowLeft')
        expect(page, '뒤로 — 자료 개요로 (그때의 종류)', lambda: page.evaluate(VIEW) == 'overview|자료|files' and (page.evaluate(OV) or {}).get('kind') == 'files', lambda: page.evaluate(VIEW), ms=8000)
        page.click('#lec-view .crumbs button[data-dir=""]')
        expect(page, '위 폴더 — 종류 그대로', lambda: page.evaluate(VIEW) == 'overview||files', lambda: page.evaluate(VIEW), ms=8000)
        go(page, '분석', 'files')
        page.click('#lec-view .ov-files button[data-file="분석/가격.csv"]')
        expect(page, 'csv — 읽기 화면', lambda: page.evaluate(VIEW) == 'code|분석/가격.csv|', lambda: page.evaluate(VIEW), ms=8000)
        go(page, '분석', 'files')
        page.click('#lec-view .ov-files button[data-file="분석/가격.csv"]', button='right')
        menu = until(page, "() => [...document.querySelectorAll('.lec-menu button, #lec-menu button')].map((b) => b.textContent)", ms=4000)
        check('우클릭 — 사이드바와 같은 메뉴 (탐색기에서 보기·경로 복사)', menu and any('탐색기' in m for m in menu) and any('경로' in m for m in menu), menu)
        page.keyboard.press('Escape')

        print('[코드]')
        go(page, '', 'code')
        ov = page.evaluate(OV)
        check("코드 — '코드 3개, 폴더 2개', 폴더는 코드가 든 것만", ov['sub'] == '코드 3개, 폴더 2개' and [d[0] for d in ov['dirs']] == ['분석', '코드'], ov)
        check('— 이 폴더에는 코드가 없다 (목록 절 없음)', ov['files'] == [], ov['files'])
        mm = mm_ready(page, 'code')
        check('— 마인드맵: 코드 파일만, 숨김·제외 폴더 없음', mm and sorted(mm['files']) == ['분석/run.py', '코드/lib/util.js', '코드/main.js'] and 'node_modules' not in mm['dirs'], mm)
        page.click('#lec-view .ov-mm .mm-file[data-file="코드/main.js"]')
        expect(page, '— 마인드맵의 파일을 누르면 읽기 화면', lambda: page.evaluate(VIEW) == 'code|코드/main.js|', lambda: page.evaluate(VIEW), ms=8000)
        go(page, '', 'code')
        mm_ready(page, 'code')
        page.click('#lec-view .ov-mm .mm-dir[data-dir="코드"]')
        expect(page, '— 마인드맵의 폴더를 누르면 그 폴더의 코드 개요', lambda: page.evaluate(VIEW) == 'overview|코드|code', lambda: page.evaluate(VIEW), ms=8000)

        print('[작업]')
        go(page, '', 'work')
        ov = until(page, lambda: (o := page.evaluate(OV)) and o['work'] and o, ms=10000)
        check("작업 — '형광펜·할 일 6개 · 문서 3개, 폴더 1개'", ov['sub'] == '형광펜·할 일 6개 · 문서 3개, 폴더 1개', ov['sub'])
        check('— 문서마다 그 줄 (형광펜과 열린 할 일, 끝난 할 일은 없다)', ov['work'] == [['분석/세부/칠레.md', '광산 자료 확인'], ['분석/재고.md', '재고가 줄었다', '가격', '표 다시 그리기'], ['개요.md', '자료 모으기', '중요한 결론']], ov['work'])
        check('— 폴더 카드의 수는 형광펜·할 일', ov['dirs'] == [['분석', '형광펜·할 일 4개']], ov['dirs'])
        mm = mm_ready(page, 'work')
        check('— 마인드맵: 문서와 그 수', mm and sorted(mm['docs']) == ['개요.md', '분석/세부/칠레.md', '분석/재고.md'] and '3' in mm['counts'] and not mm['files'], mm)
        page.click('#lec-view .ov-witems button[data-doc="분석/재고.md"]:has-text("표 다시 그리기")')
        expect(page, '줄을 누르면 그 문서의 그 줄', lambda: page.evaluate(VIEW) == 'doc|분석/재고.md|' and page.evaluate("() => window.__S.pane.here?.line") == 5,
               lambda: (page.evaluate(VIEW), page.evaluate("() => window.__S.pane.here?.line")), ms=10000)
        go(page, '', 'work')
        (proj / '개요.md').write_text('# 프로젝트 개요\n\n- [ ] 자료 모으기\n- [ ] 새 할 일\n\n<mark>중요한 결론</mark>\n', encoding='utf-8')
        expect(page, '밖에서 할 일을 더하면 작업 개요가 바로', lambda: any('새 할 일' in w for d in (page.evaluate(OV) or {}).get('work', []) for w in d), lambda: page.evaluate(OV), ms=15000)

        print('[모두]')
        go(page, '', 'all')
        ov = page.evaluate(OV)
        check("모두 — 문서와 파일 ('파일 12개, 폴더 3개')", ov['sub'] == '파일 12개, 폴더 3개', ov['sub'])
        check('— 이 폴더의 파일: 문서와 자료 함께', sorted(ov['files']) == ['README.txt', '개요.md'], ov['files'])
        page.click('#lec-view .ov-files button[data-doc="개요.md"]')
        expect(page, '— 문서를 누르면 그 문서', lambda: page.evaluate(VIEW) == 'doc|개요.md|', lambda: page.evaluate(VIEW), ms=8000)

        print('[밖에서 파일을 더함]')
        go(page, '', 'files')
        write(proj / '새 자료.csv', 'x\n1\n')
        expect(page, '자료 개요가 바로 — 이 폴더의 자료에', lambda: '새 자료.csv' in (page.evaluate(OV) or {}).get('files', []), lambda: page.evaluate(OV), ms=15000)

        print('[사이드바의 폴더를 누르면 그 종류]')
        page.click('#lec-code-head')
        page.wait_for_selector('#lec-code-list .row[data-path="코드"]', timeout=8000)
        page.click('#lec-code-list .row[data-path="코드"]')
        expect(page, "'코드' 의 폴더 — 코드 개요", lambda: page.evaluate(VIEW) == 'overview|코드|code', lambda: page.evaluate(VIEW), ms=8000)
        inner = lambda: page.locator('#lec-code-list .row[data-path="코드/main.js"]').count()   # noqa: E731
        shown = inner()
        page.click('#lec-code-list .row[data-path="코드"]')
        page.wait_for_timeout(400)
        check('— 한 번 누르기는 펼치거나 접지 않는다', inner() == shown, (shown, inner()))
        page.dblclick('#lec-code-list .row[data-path="코드"]')
        expect(page, '— 두 번 누르면 펼치고 접는다 (그대로)', lambda: inner() != shown, ms=5000)
        go(page, '', None)
        check('종류를 주지 않고 열면 사이드바에서 펼친 묶음의 종류 (코드)', page.evaluate(VIEW) == 'overview||code', page.evaluate(VIEW))
        page.click('#lec-others-head')
        page.wait_for_selector('#lec-others-list .row[data-path="분석"]', timeout=8000)
        page.click('#lec-others-list .row[data-path="분석"]')
        expect(page, "'자료' 의 폴더 — 자료 개요", lambda: page.evaluate(VIEW) == 'overview|분석|files', lambda: page.evaluate(VIEW), ms=8000)
        before = page.evaluate(VIEW)
        page.click('#lec-others-list .row[data-path="node_modules"]')
        page.wait_for_timeout(600)
        check('— 제외 폴더는 개요를 열지 않는다', page.evaluate(VIEW) == before, page.evaluate(VIEW))
        page.click('#lec-folder-head')
        page.wait_for_selector('#lec-folder-list .row[data-path="자료"]', timeout=8000)
        page.click('#lec-folder-list .row[data-path="자료"]')
        expect(page, "'폴더' 의 폴더 — 모두 개요", lambda: page.evaluate(VIEW) == 'overview|자료|all', lambda: page.evaluate(VIEW), ms=8000)
        hidden = page.locator('#lec-folder-list .row[data-path=".숨김"]')
        if hidden.count():
            hidden.click()
            page.wait_for_timeout(600)
            check('— 숨긴 폴더는 개요를 열지 않는다', page.evaluate(VIEW) == 'overview|자료|all', page.evaluate(VIEW))
        else:
            check('— 숨긴 폴더가 목록에 있다', False, 'no .숨김 row')
        page.click('#lec-work-head')
        page.wait_for_selector('#lec-work-list .row[data-dir="분석"]', timeout=8000)
        page.click('#lec-work-list .row[data-dir="분석"]')
        expect(page, "'작업' 의 폴더 — 작업 개요", lambda: page.evaluate(VIEW) == 'overview|분석|work', lambda: page.evaluate(VIEW), ms=8000)
        page.click('#lec-docs-head')
        page.wait_for_selector('#lec-tree .row[data-dir="분석"]', timeout=8000)
        page.click('#lec-tree .row[data-dir="분석"]')
        expect(page, "'문서' 의 폴더 — 문서 개요", lambda: page.evaluate(VIEW) == 'overview|분석|docs', lambda: page.evaluate(VIEW), ms=8000)
        print('[빈 것]')
        go(page, '코드', 'files')
        ov = page.evaluate(OV)
        check('자료가 없는 폴더 — 알림, 마인드맵 없음', '자료가 없습니다' in ov['empty'] and page.evaluate(MM) is None, ov)

        print('[인쇄 · 오류 · 바깥 요청]')
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        check('바깥 요청 없음', not outside, outside[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)

# 영어 화면
base2 = Path(tempfile.mkdtemp(prefix='lec-ovkinds-en-'))
eng = base2 / 'copper'
cfg2 = base2 / 'config'
write(eng / 'notes.md', '# Notes\n\n- [ ] collect data\n')
write(eng / 'data' / 'prices.csv', 'a\n1\n')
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
        until(page, lambda: page.evaluate(OV), ms=10000)
        names = page.evaluate("() => [...document.querySelectorAll('#lec-view .ov-kinds button')].map((b) => b.textContent)")
        check('영어 — 단추 다섯', names == ['Documents', 'Other files', 'Code', 'Tasks', 'All'], names)
        ov = pick(page, 'files')
        check("— 'N other file', 폴더", ov['sub'] == '1 other file, 1 folder', ov['sub'])
        ov = pick(page, 'work')
        check("— 작업 'N highlight or task'", ov['sub'].startswith('1 highlight or task'), ov['sub'])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외 (영어)')
finally:
    stop(server, base2)
report()
