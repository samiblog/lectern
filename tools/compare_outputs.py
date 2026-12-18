"""결과물 견주기 (D247) — Lectern 슬라이드를 화면·PDF·pptx·html 로 내어 장마다 나란히 견준다.

    python tools/compare_outputs.py [덱.md ...] [--out 폴더] [--only screen,pdf,pptx,html] [--style deck]

덱을 주지 않으면 Lectern 에 든 템플릿 묶음 둘(한국어·영어)을 본다 — 템플릿을 고치면 돌린다.
보는 것:
- 화면의 슬라이드 점검('점검 N장' 의 목록)
- 장 수가 넷 모두 같은지 (숨긴 장은 발표·PDF·html 에서 빠진다)
- 화면의 글(차트·도해·수식 안의 글은 빼고)이 PDF·html·pptx 에 빠지지 않았는지
- 화면과 PDF·html 의 그림 차이 — 같은 그리기 엔진이라 작아야 한다. pptx 는 스타일이 달라 그림을 보이기만 한다
- pptx 는 스킬의 check_pptx 가 본 것(글이 빠진 쪽·바탕과 비슷한 글자·PowerPoint 로 열리는지)도 함께
결과는 폴더의 index.html(스크립트 없는 표 — Lectern 이나 브라우저로 연다)과 report.json. 고칠 것이 있으면 끝 코드 1.
pptx 그림은 PowerPoint 가 있을 때만 그린다 (check_pptx --render — 복사본을 자식 프로세스에서 열고, 떠 있는 PowerPoint 는 건드리지 않는다).
점검용 서버는 덱마다 임시 설정 폴더로 띄운다 — 설치된 Lectern·사용자 설정과 섞이지 않는다.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'edges'))
from harness import serve, stop  # noqa: E402

KINDS = ('screen', 'pdf', 'pptx', 'html')
SKILL = ROOT / 'skills' / 'lectern-to-pptx' / 'scripts'
WIDTH, HEIGHT = 1280, 720
BIG_DIFF = 18          # 화면과 PDF·html 의 그림 차이(0~255, 작게 줄인 회색 그림의 평균)가 이보다 크면 '차이 큼'
NOT_TEXT = '.lec-chart, .lec-diagram, pre.mermaid, .mermaid, .lec-graphviz, svg, canvas, .katex, .lec-slide-notes, .lec-slide-tags, .lec-tag, img'

# 슬라이드마다 보이는 글 — 그림으로 들어가는 차트·도해·수식은 뺀다 (pptx 에서는 그림이나 차트 값이 된다)
SLIDE_TEXT = """(sel) => [...document.querySelectorAll(sel)].map((s) => {
  const c = s.cloneNode(true);
  c.querySelectorAll(%s).forEach((x) => x.remove());
  c.style.position = 'fixed'; c.style.left = '-99999px'; document.body.append(c);
  const text = c.innerText; c.remove(); return text; })""" % json.dumps(NOT_TEXT)


def builtin_decks() -> list[Path]:
    return [ROOT / 'web' / 'templates' / 'ko' / '기본.md', ROOT / 'web' / 'templates' / 'en' / 'Basic.md']


def tokens(text: str) -> list[str]:
    """견줄 낱말 — 빈칸으로 나누고 앞뒤의 문장 부호를 뗀다. 숫자 하나·글자 하나도 넣는다"""
    out = []
    for w in text.split():
        w = w.strip('.,;:!?()[]{}"\'“”‘’·…—–-•|*#>')
        if w:
            out.append(w)
    return out


def squeeze(text: str) -> str:
    return re.sub(r'\s+', '', text)


def missing(words: list[str], other: str) -> list[str]:
    """other(빈칸을 뺀 글)에 없는 낱말 — PDF 글 뽑기는 줄과 빈칸이 흐트러지므로 빈칸 없이 견준다"""
    flat = squeeze(other)
    return [w for w in dict.fromkeys(words) if squeeze(w) not in flat]


def diff(a: Path, b: Path) -> float | None:
    """두 그림의 차이 — 320×180 회색으로 줄여 픽셀마다 차이의 평균 (0 같음 ~ 255)"""
    try:
        from PIL import Image, ImageChops, ImageStat
        x = Image.open(a).convert('L').resize((320, 180))
        y = Image.open(b).convert('L').resize((320, 180))
        return round(ImageStat.Stat(ImageChops.difference(x, y)).mean[0], 1)
    except Exception:
        return None


def prepare(deck: Path, folder: Path) -> Path:
    """덱을 임시 프로젝트로 옮긴다. 옆의 그림 폴더도 (덱의 폴더가 작으면 통째로). 템플릿의 {{제목}} 은 글로"""
    proj = folder / 'proj'
    src = deck.parent
    files = [p for p in src.rglob('*') if p.is_file()][:201]
    if len(files) <= 200 and src != ROOT:
        shutil.copytree(src, proj, ignore=shutil.ignore_patterns('.git', '.lectern', '__pycache__', '*.pptx', '*.html'))
    else:
        proj.mkdir(parents=True)
    text = deck.read_text(encoding='utf-8-sig').replace('{{제목}}', '제목').replace('{{title}}', 'Title')
    out = proj / deck.name
    out.write_text(text, encoding='utf-8')
    return out


def shoot_screen(page, url, doc: Path, out: Path, kinds) -> dict:
    """화면: 점검, 장마다 글, 발표 화면의 그림. PDF·html 도 같은 페이지에서 낸다"""
    res: dict = {'lint': [], 'slides': [], 'hidden': []}
    page.set_viewport_size({'width': 1500, 'height': 950})
    page.goto(url)
    page.wait_for_selector('#lec-tree .row.file', timeout=20000)
    page.locator(f'#lec-tree .row.file[data-doc="{doc.name}"]').click()
    page.wait_for_selector('#lec-view .lec-slide-wrap', timeout=20000)
    page.wait_for_load_state('networkidle')
    page.wait_for_timeout(2500)   # 차트·도해를 그리고 점검이 돈다
    res['hidden'] = page.evaluate("[...document.querySelectorAll('#lec-view > .lec-slide-wrap')].map((w) => w.classList.contains('lec-hidden') || !!w.querySelector('.lec-hidden'))")
    res['slides'] = page.evaluate(SLIDE_TEXT, '#lec-view > .lec-slide-wrap .lec-slide')
    if page.locator('#lec-st-check').is_visible():
        page.locator('#lec-st-check').click()
        page.wait_for_timeout(300)
        res['lint'] = [x.strip() for x in page.locator('#lec-menu button').all_inner_texts() if x.strip() and '터미널' not in x and '복사' not in x and 'terminal' not in x.lower() and 'copy' not in x.lower()]
        page.keyboard.press('Escape')
    if 'screen' in kinds:
        (out / 'screen').mkdir(parents=True, exist_ok=True)
        page.set_viewport_size({'width': WIDTH, 'height': HEIGHT})
        page.locator('#lec-view .lec-slide-wrap').first.click(position={'x': 5, 'y': 5})
        page.keyboard.press('Home')
        page.wait_for_timeout(300)
        page.add_style_tag(content='#lec-present .pr-bar { display: none !important }')   # 발표의 안내 줄은 장 위에 뜬다
        page.keyboard.press('Shift+F5')
        page.wait_for_selector('#lec-present:not([hidden]) .pr-stage .lec-slide', timeout=8000)
        shown = res['hidden'].count(False)
        for i in range(shown):
            page.wait_for_timeout(500)
            page.locator('#lec-present .pr-stage .lec-slide').first.screenshot(path=str(out / 'screen' / f'{i + 1:03d}.png'))
            page.keyboard.press('ArrowRight')
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        page.set_viewport_size({'width': 1500, 'height': 950})
    return res


def shoot_pdf(page, out: Path) -> dict:
    """PDF: 창의 'PDF로 저장' 과 같은 인쇄 양식(Chromium printToPDF) — 쪽마다 그림과 글"""
    import pymupdf as fitz
    page.evaluate("() => dispatchEvent(new Event('beforeprint'))")
    page.emulate_media(media='print')
    data = page.pdf(prefer_css_page_size=True, print_background=True)
    page.emulate_media(media='screen')
    page.evaluate("() => dispatchEvent(new Event('afterprint'))")
    (out / 'pdf').mkdir(parents=True, exist_ok=True)
    (out / 'deck.pdf').write_bytes(data)
    texts = []
    with fitz.open(stream=data, filetype='pdf') as pdf:
        for i, pg in enumerate(pdf, 1):
            zoom = WIDTH / pg.rect.width
            pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom)).save(str(out / 'pdf' / f'{i:03d}.png'))
            texts.append(pg.get_text())
    return {'pages': len(texts), 'texts': texts}


def shoot_html(page, browser, doc: Path, out: Path) -> dict:
    """html 발표: 상태줄 'html 로 전환' 으로 만들고 그 파일을 브라우저로 열어 장마다"""
    before = set(doc.parent.glob('*.html'))
    page.click('#lec-st-html')
    page.wait_for_selector('#lec-html:not([hidden])', timeout=8000)
    page.click('#lec-html-go')
    page.wait_for_selector('#lec-html-done:not([hidden])', timeout=60000)
    page.click('#lec-html-close')
    made = sorted(set(doc.parent.glob('*.html')) - before)
    if not made:
        return {'error': 'html 파일을 만들지 못했습니다', 'steps': 0, 'texts': []}
    ctx = browser.new_context(viewport={'width': WIDTH, 'height': HEIGHT})
    ctx.route('**/*', lambda route: route.abort() if not route.request.url.startswith('file:') else route.continue_())
    show = ctx.new_page()
    show.goto(made[0].as_uri())
    show.wait_for_function("document.body.classList.contains('impress-enabled')", timeout=15000)
    show.add_style_tag(content='*, *::before, *::after { transition: none !important; animation: none !important }')   # 장 사이 옮김·흐림을 기다리지 않게
    ids = show.evaluate("[...document.querySelectorAll('.step')].map((s) => s.id).filter((id) => id !== 'lec-overview')")
    (out / 'html').mkdir(parents=True, exist_ok=True)
    texts = []
    for i, sid in enumerate(ids, 1):
        show.evaluate(f"impress().goto(document.getElementById('{sid}'), 0)")
        show.wait_for_timeout(250)
        el = show.locator(f'#{sid} .lec-slide').first
        el.screenshot(path=str(out / 'html' / f'{i:03d}.png'))
        texts.append(show.evaluate(SLIDE_TEXT, f'#{sid} .lec-slide')[0])
    ctx.close()
    return {'steps': len(ids), 'texts': texts, 'file': made[0].name}


def slide_order(z: zipfile.ZipFile) -> list[str]:
    rels = dict(re.findall(r'Id="(rId\d+)"[^>]*Target="([^"]+)"', z.read('ppt/_rels/presentation.xml.rels').decode('utf-8')))
    rels |= {k: v for v, k in re.findall(r'Target="([^"]+)"[^>]*Id="(rId\d+)"', z.read('ppt/_rels/presentation.xml.rels').decode('utf-8'))}
    ids = re.findall(r'<p:sldId [^>]*r:id="(rId\d+)"', z.read('ppt/presentation.xml').decode('utf-8'))
    return ['ppt/' + rels[r].lstrip('/').removeprefix('ppt/') for r in ids]


def pptx_texts(path: Path) -> list[str]:
    """쪽마다의 글 — 글 상자·표의 <a:t> 와 그 쪽의 차트 값(PowerPoint 차트)"""
    out = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        for slide in slide_order(z):
            xml = z.read(slide).decode('utf-8')
            text = ' '.join(html.unescape(x) for x in re.findall(r'<a:t>([^<]*)</a:t>', xml))
            rel = slide.replace('slides/', 'slides/_rels/') + '.rels'
            if rel in names:
                for target in re.findall(r'Target="\.\./charts/([^"]+)"', z.read(rel).decode('utf-8')):
                    chart = z.read('ppt/charts/' + target).decode('utf-8')
                    text += ' ' + ' '.join(html.unescape(x) for x in re.findall(r'<(?:a:t|c:v)>([^<]*)</(?:a:t|c:v)>', chart))
            out.append(text)
    return out


def shoot_pptx(doc: Path, out: Path, style: str, config: Path) -> dict:
    """pptx: 스킬 build_pptx 로 만들고, check_pptx 로 보고 PowerPoint 가 있으면 쪽 그림을 뽑는다"""
    target = out / 'deck.pptx'
    env = os.environ | {'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
    r = subprocess.run([sys.executable, '-I', str(SKILL / 'build_pptx.py'), str(doc), '--out', str(target), '--style', style, '--force'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=600)
    if r.returncode or not target.exists():
        return {'error': (r.stderr or r.stdout).strip().splitlines()[-1:] or ['build_pptx 실패'], 'slides': 0, 'texts': []}
    (out / 'pptx').mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, '-I', str(SKILL / 'check_pptx.py'), str(doc), str(target), '--render', str(out / 'pptx')],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=900)
    try:
        check = json.loads(r.stdout)
    except json.JSONDecodeError:
        check = {'error': (r.stderr or r.stdout).strip()[-300:]}
    texts = pptx_texts(target)
    return {'slides': len(texts), 'texts': texts, 'check': check}


def compare(deck: Path, out: Path, kinds, style: str, pw) -> dict:
    work = Path(tempfile.mkdtemp(prefix='lec-compare-'))
    config = work / 'config'
    doc = prepare(deck, work)
    server, url, _ = serve(doc.parent, config)
    res: dict = {'deck': str(deck), 'problems': []}
    try:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 1500, 'height': 950})
        errors: list[str] = []
        page.on('pageerror', lambda e: errors.append(str(e)[:200]))
        screen = shoot_screen(page, url, doc, out, kinds)
        res['lint'] = screen['lint']
        shown = [text for text, hid in zip(screen['slides'], screen['hidden']) if not hid]
        res['count'] = {'screen': len(shown)}
        res['words'] = [tokens(x) for x in shown]
        others: dict[str, list[str]] = {}
        if 'pdf' in kinds:
            pdf = shoot_pdf(page, out)
            res['count']['pdf'] = pdf['pages']
            others['pdf'] = pdf['texts']
        if 'html' in kinds:
            made = shoot_html(page, browser, doc, out)
            res['count']['html'] = made['steps']
            others['html'] = made['texts']
            if made.get('error'):
                res['problems'].append(made['error'])
        browser.close()
        if errors:
            res['problems'].append(f'화면 오류: {errors[0]}')
    finally:
        stop(server, work / 'none')   # 임시 프로젝트는 pptx 를 만든 뒤에 지운다
    if 'pptx' in kinds:
        made = shoot_pptx(doc, out, style, config)
        res['count']['pptx'] = made['slides']
        others['pptx'] = made['texts']
        res['pptx_check'] = made.get('check')
        if made.get('error'):
            res['problems'].append(f"pptx: {made['error']}")
        chk = made.get('check') or {}
        for s in chk.get('slides_missing_text') or []:
            res['problems'].append(f"pptx {s['slide']}쪽: 원문의 글 {s['words']}낱말이 없습니다 ({', '.join(s['sample'])})")
        for x in chk.get('low_contrast') or []:
            res['problems'].append(f'pptx {x}')
    shutil.rmtree(work, ignore_errors=True)
    if res['lint']:
        res['problems'].append(f"점검 {len(res['lint'])}곳: " + ' / '.join(res['lint'][:6]))
    counts = res['count']
    if len(set(counts.values())) > 1:
        res['problems'].append('장 수가 다릅니다: ' + ', '.join(f'{k} {v}' for k, v in counts.items()))
    res['missing'] = {}
    for kind, texts in others.items():
        for i, words in enumerate(res['words']):
            if i >= len(texts):
                break
            gone = missing(words, texts[i])
            if gone:
                res['missing'].setdefault(kind, {})[i + 1] = gone
                if kind != 'pptx':   # pptx 는 check_pptx 가 원문과 견줘 따로 알린다 (글자 단위로 나뉜 상자·차트 축 글은 여기서 거짓 경고가 난다)
                    res['problems'].append(f'{kind} {i + 1}장: 화면의 글이 없습니다 — {", ".join(gone[:6])}')
    res['diff'] = {}
    for kind in ('pdf', 'html', 'pptx'):
        for i in range(counts.get('screen', 0)):
            a, b = out / 'screen' / f'{i + 1:03d}.png', out / kind / f'{i + 1:03d}.png'
            if a.exists() and b.exists():
                d = diff(a, b)
                res['diff'].setdefault(kind, {})[i + 1] = d
                if kind != 'pptx' and d is not None and d > BIG_DIFF:
                    res['problems'].append(f'{kind} {i + 1}장: 화면과 그림 차이가 큽니다 ({d})')
    return res


CSS = """body{font:14px/1.5 'Malgun Gothic',sans-serif;margin:24px;color:#222}h1{font-size:22px}h2{font-size:18px;margin-top:32px}
table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px;vertical-align:top}th{background:#eee}
img{width:240px;display:block}.bad{color:#b00}.note{font-size:12px;color:#555;max-width:240px}"""


def write_index(results: list[dict], out: Path, kinds) -> None:
    rows = [f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>결과물 견주기</title><style>{CSS}</style></head><body>',
            '<h1>결과물 견주기</h1>',
            f'<p>화면·PDF·pptx·html 로 낸 장을 나란히 놓았습니다. 그림 아래 수는 화면과의 차이(0 같음 ~ 255)입니다. 차이가 {BIG_DIFF} 보다 크거나 글이 빠진 곳은 빨갛게 보입니다. pptx 는 pptx 스타일을 따르므로 모양이 달라도 됩니다.</p>']
    for n, res in enumerate(results, 1):
        sub = f'{n:02d}'
        rows.append(f'<h2>{html.escape(Path(res["deck"]).name)}</h2>')
        if res['problems']:
            rows.append('<ul>' + ''.join(f'<li class="bad">{html.escape(p)}</li>' for p in res['problems']) + '</ul>')
        else:
            rows.append('<p>고칠 것이 없습니다.</p>')
        rows.append('<p>장 수: ' + html.escape(', '.join(f'{k} {v}' for k, v in res['count'].items())) + '</p>')
        rows.append('<table><tr><th>장</th>' + ''.join(f'<th>{k}</th>' for k in kinds) + '</tr>')
        for i in range(1, max(res['count'].values() or [0]) + 1):
            cells = [f'<td>{i}</td>']
            for k in kinds:
                img = out / sub / k / f'{i:03d}.png'
                note = ''
                d = res['diff'].get(k, {}).get(i)
                if d is not None:
                    note += f'<div class="{"bad" if k != "pptx" and d > BIG_DIFF else "note"}">차이 {d}</div>'
                gone = res['missing'].get(k, {}).get(i)
                if gone:
                    note += f'<div class="{"note" if k == "pptx" else "bad"}">없는 글: {html.escape(", ".join(gone[:8]))}</div>'
                cells.append(f'<td><img src="{sub}/{k}/{i:03d}.png" alt="">{note}</td>' if img.exists() else f'<td>{note or "—"}</td>')
            rows.append('<tr>' + ''.join(cells) + '</tr>')
        rows.append('</table>')
    rows.append('</body></html>')
    (out / 'index.html').write_text('\n'.join(rows), encoding='utf-8')
    (out / 'report.json').write_text(json.dumps([{k: v for k, v in r.items() if k != 'words'} for r in results], ensure_ascii=False, indent=1), encoding='utf-8')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('decks', nargs='*', type=Path, help='Lectern 슬라이드 (없으면 기본 템플릿 묶음 둘)')
    ap.add_argument('--out', type=Path, help='결과 폴더 (없으면 임시 폴더)')
    ap.add_argument('--only', default=','.join(KINDS), help='screen,pdf,pptx,html 가운데')
    ap.add_argument('--style', default='deck', help='pptx 를 만들 Lectern 스타일 id (기본: 발표)')
    args = ap.parse_args(argv)
    kinds = [k for k in KINDS if k in args.only.split(',')]
    decks = [d.resolve() for d in args.decks] or builtin_decks()
    out = (args.out or Path(tempfile.mkdtemp(prefix='lec-outputs-'))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    results = []
    with sync_playwright() as pw:
        for n, deck in enumerate(decks, 1):
            print(f'[{n}/{len(decks)}] {deck.name}', flush=True)
            res = compare(deck, out / f'{n:02d}', kinds, args.style, pw)
            for p in res['problems']:
                print(f'  - {p}', flush=True)
            print(f"  장 수 {res['count']}, 고칠 것 {len(res['problems'])}", flush=True)
            results.append(res)
    write_index(results, out, kinds)
    print(f'결과: {out / "index.html"}', flush=True)
    return 1 if any(r['problems'] for r in results) else 0


if __name__ == '__main__':
    sys.exit(main())
