"""저장소의 Lectern 문서를 모두 마인드맵으로 (D262) — 예제·사용설명서(한·영)·설계 문서·표 말뭉치. 사람이 쓴 온갖 꼴의 글에서 화면이 성한지.

문서마다 나란히로 열어: 오류 없음, 문서의 제목이 모두 가지에, 가지의 줄이 문서 안이고 부모를 벗어나지 않음, 모두 펼쳤을 때 가지끼리 겹치지 않음, 빈 가지 없음, 읽히는 크기로 시작."""
import json
import shutil
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop, until

ROOT = Path(__file__).resolve().parents[2]
base = Path(tempfile.mkdtemp(prefix='lec-dmall-'))
proj = base / '모든 문서'
config = base / 'config'
config.mkdir()
for name, src in [('예제', 'samples'), ('설명서', 'web/help'), ('설계', 'docs'), ('말뭉치', 'tests/corpus'), ('점검', 'tests/fixture')]:
    for f in sorted((ROOT / src).rglob('*.md')):
        rel = f.relative_to(ROOT / src)
        if any(x.startswith('.') for x in rel.parts):
            continue
        to = proj / name / rel
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, to)
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'external_images': False, 'toc_visible': False}, ensure_ascii=False), encoding='utf-8')

LOOK = """async (path) => {
  const { emit, S } = await import('/static/js/store.js');
  const { setMode } = await import('/static/js/docmap.js');
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const until = async (f, ms = 8000, gap = 15) => { const end = performance.now() + ms; while (performance.now() < end) { if (f()) return true; await wait(gap); } return false; };
  emit('open', { type: 'doc', path });
  if (!await until(() => S.view?.path === path && S.pane.source?.path === path)) return { path, bad: '열리지 않음' };
  await until(() => !document.querySelector('#lec-docmap-mode').hidden, 400);
  if (document.querySelector('#lec-docmap-mode').hidden) return { path, skip: true };
  const t0 = performance.now();
  setMode(S.pane, 'split');
  const ready = () => { const m = S.pane.docmap?.box; return m?.isConnected && m.dataset.path === path && m.key && !m.settling && !m.classList.contains('dm-settling') && m.mm?.state?.data; };
  if (!await until(ready)) return { path, bad: '그려지지 않음' };
  let ms = Math.round(performance.now() - t0);
  if (ms > 900) {   // 처음 불러오는 것(마인드맵·다이어그램 도구)이 섞였으면 한 번 더 잰다
    setMode(S.pane, 'text');
    await wait(400);
    const t1 = performance.now();
    setMode(S.pane, 'split');
    if (!await until(ready)) return { path, bad: '다시 그려지지 않음' };
    ms = Math.round(performance.now() - t1);
  }
  const m = S.pane.docmap.box;
  const last = S.pane.source.lines.length;
  const bad = [];
  const heads = [...S.pane.view.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter((h) => !h.closest('.lec-docmap, blockquote, li, .textbox, .lec-textbox, [class*="box"]')).length;
  const mine = m.nodes.filter((n) => n.kind === 'head' || (n.kind === 'root' && n.a)).length;
  if (heads !== mine) bad.push(`제목 ${heads} ≠ 가지 ${mine}`);
  const step = (n, up) => { if (n.a && (n.a < 1 || n.b > last || n.a > n.b)) bad.push(`줄 ${n.a}~${n.b}`); if (up?.a && n.a && n.a < up.a) bad.push(`부모보다 앞 ${n.a}`); n.children.forEach((c) => step(c, n)); };
  step(m.tree, null);
  const k = m.querySelector('svg.dm-svg > g').getCTM().a;
  const shown = [...m.querySelectorAll('.dm-n')];
  const fits = shown.length <= 2 || k >= 0.6 || m.level === 1;
  if (!fits) bad.push(`배율 ${k.toFixed(2)}`);
  if (m.nodes.length <= 260) {
    m.querySelector('[data-dm-level="all"]')?.click();
    await until(ready);
    let was = '';   // 펼치는 움직임이 멎은 뒤에 잰다
    await until(() => { const now = [...m.querySelectorAll('.markmap-node')].map((g) => g.getAttribute('transform')).join(); const same = now === was; was = now; return same; }, 3000, 90);
  }
  const rects = [...m.querySelectorAll('.dm-n')].map((e) => ({ r: e.getBoundingClientRect(), s: e.textContent.trim(), k: e.className }));
  const blank = rects.filter((x) => !x.s && !/dm-part|dm-root/.test(x.k)).length;
  if (blank) bad.push(`빈 가지 ${blank}`);
  let over = 0;
  const by = rects.sort((a, b) => a.r.top - b.r.top);
  for (let i = 0; i < by.length; i += 1) for (let j = i + 1; j < by.length && by[j].r.top < by[i].r.bottom - 1; j += 1) if (by[i].r.left < by[j].r.right - 1 && by[j].r.left < by[i].r.right - 1) over += 1;
  if (over) bad.push(`겹친 가지 ${over}`);
  return { path, ms, n: m.nodes.length, k: Math.round(k * 100) / 100, bad: bad.join(', ') };
}"""

errors = []
server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        docs = sorted(f.relative_to(proj).as_posix() for f in proj.rglob('*.md'))
        t0 = time.monotonic()
        pages = []
        for k in range(4):   # 넷이 나누어 연다
            page = b.new_page(viewport={'width': 1500, 'height': 900})
            page.on('pageerror', lambda e: errors.append(str(e)[:300]))
            page.goto(url)
            page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
            page.evaluate('(docs) => { const look = ' + LOOK + '; window.__out = []; (async () => { for (const d of docs) window.__out.push(await look(d)); window.__done = true; })().catch((e) => { window.__done = String(e); }); }', docs[k::4])
            pages.append(page)
        out = []
        for page in pages:
            ok = until(page, '() => !!window.__done', 150000)
            out += page.evaluate('() => window.__out')
            if not ok or page.evaluate('() => window.__done') is not True:
                errors.append(f'끝나지 않음: {page.evaluate("() => window.__done")} — {out[-1:]}')
        seen = [r for r in out if not r.get('skip')]
        bad = [(r['path'], r['bad']) for r in seen if r.get('bad')]
        slow = sorted(((r.get('ms', 0), r.get('n'), r['path']) for r in seen), reverse=True)[:3]
        print(f'  문서 {len(docs)}개 가운데 {len(seen)}개를 그렸다 ({len(out) - len(seen)}개는 슬라이드·리서치 지도), 가지 {sum(r.get("n", 0) for r in seen)}개, {time.monotonic() - t0:.0f}초. 가장 오래 {slow}')
        check('거의 모든 문서를 그린다', len(seen) >= 150, len(seen))
        for name, bads in bad[:25]:
            print('    ', name, '—', bads)
        check('모두 성하다 — 제목이 빠지지 않고, 가지가 겹치거나 비지 않고, 읽히는 크기', not bad, len(bad))
        check('가장 큰 문서도 3초 안에', slow[0][0] < 3000, slow)
        check('화면 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
