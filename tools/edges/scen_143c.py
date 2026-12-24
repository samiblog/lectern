"""0.143.0 사람 시나리오 셋 — 온갖 표시가 든 글과 엇갈리는 때 (마인드맵 보기 D262). 연구원이 Claude 와 한 문서를 함께 만지는 낮.

1. 받은 글에 Lectern 의 표시가 다 들어 있다 — 박스글·강조글 다섯·인용·각주·물음·형광펜·수식·할 일·숨은 주석·글 아래의 '---'. 저마다 무엇인지 알아보이고, 누르면 문서의 그 모양이 뜬다.
2. 글에서 한 줄을 고치는 사이 Claude 가 다른 절을 더한다 — 치던 글은 그대로, 마인드맵에는 새 절. 저장하면 둘 다 남는다.
3. 보고 있던 절을 Claude 가 지웠다 — 고른 가지가 남은 가지로 옮는다.
4. 문서에 'marp: true' 를 넣어 슬라이드로 만들었다가 되돌린다 — 모양 단추가 사라졌다 돌아온다.
5. 손이 빠른 사람 — 문서 열기·모양·펼치기·스타일·접기·창 크기·터미널 자리·파일이 바뀌는 일을 무작위로 90걸음. 늘 그 문서의 글과 같은 가지, 화면 오류 없음, 파일은 그대로."""
import json
import random
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, expect, fails, report, serve, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen143c-'))
proj = base / '함께 쓰기'
config = base / 'config'
proj.mkdir()
config.mkdir()


def put(rel, text):
    p = proj / rel
    p.write_text(text, encoding='utf-8', newline='\n')
    return p


MARKS = '''# 표시가 많은 글

<!-- 숨은 주석: 검토 의견은 메일로 -->

첫 문장에 각주가 있다[^나]. 둘째 문장이다.

## 상자

> [!NOTE]
> 참고할 글이다. 둘째 문장.

> [!TIP]
> 요령이다.

> [!IMPORTANT]
> 중요하다.

> [!WARNING] 값의 기준
> 종가 기준이다.

> [!CAUTION]
> 조심할 것.

> 누군가의 말이다.

<!-- box -->
**박스 1. 재고란 무엇인가**
거래소가 창고에 쥔 물량이다.

- 줄면 값이 오르기 쉽다

표 1. 거래소 재고

| 거래소 | 만 톤 |
|---|---:|
| 런던 | 24 |
<!-- /box -->

## 글 속의 표시

- <mark>노란 글</mark>과 <mark class="green">초록 글</mark>, <mark class="ask">모르는 말</mark>
- <span style="color:red">빨간 글</span>과 <span style="color:#c00000;font-weight:bold">붙여 온 글</span>
- [ ] 할 일
- [x] 끝난 일
- 근거가 있다[^가]

$$P_t = P_{t-1}(1 + g_t)$$

띄우지 않은 가로줄 위의 글
---

이 아래 글은 그 제목의 것이다.

[^가]: 가 각주의 글.
[^나]: 나 각주의 글.
'''
marks = put('표시.md', MARKS)
DRAFT = '# 초안\n\n## 배경\n\n- 값이 올랐다\n- 재고가 줄었다\n\n## 결론\n\n- 나눠서 산다\n'
draft = put('초안.md', DRAFT)
put('긴 글.md', '# 긴 글\n\n' + '\n'.join(f'## 절 {i}\n\n첫 문장 {i}이다. 둘째 문장이다.\n\n' + '\n'.join(f'- 항목 {i}-{j}\n  - 세부 {i}-{j}' for j in range(1, 7)) + '\n' for i in range(1, 11)))
put('발표.md', '---\nmarp: true\n---\n\n# 발표\n\n---\n\n## 둘째 장\n')
put('빈 글.md', '')
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'toc_visible': False}, ensure_ascii=False), encoding='utf-8')

ROWS = """() => { const m = window.__S.pane.docmap?.box; if (!m?.isConnected || m.classList.contains('dm-settling') || !m.mm?.state?.data) return null;
  const of = (e) => { if (!e) return ''; const c = e.cloneNode(true); c.querySelectorAll('.dm-count, .katex-mathml').forEach((x) => x.remove()); return c.textContent.replace(/\\u00a0/g, ' ').trim(); };
  return m.nodes.map((n) => [n.kind, of(m.querySelector(`.dm-n[data-i="${n.i}"]`)), n.a, n.b]); }"""
SEL = "() => { const m = window.__S.pane.docmap?.box; const e = m?.querySelector('.dm-n.sel'); return e ? e.textContent : ''; }"
CARD = "() => { const c = window.__S.pane.docmap.box.querySelector('.dm-card'); return c.hidden ? null : { where: c.querySelector('.dm-card-where').textContent, text: c.querySelector('.dm-card-body').textContent, cls: [...c.querySelectorAll('.dm-card-body > *')].map((x) => x.className).join(' ') }; }"
MODE = "() => { const el = document.querySelector('#lec-docmap-mode'); return el.hidden ? '' : el.querySelector('[aria-pressed=\"true\"]').dataset.mode; }"
# 가지가 지금 글에서 읽은 것과 같은지 — 그 문서의 줄에서 다시 읽어 견준다
SAME = """async () => { const { docTree } = await import('/static/js/doctree.js'); const p = window.__S.pane; const m = p?.docmap?.box; if (!m?.isConnected || document.querySelector('#lec-docmap-mode').hidden) return 'none';
  if (m.settling || m.classList.contains('dm-settling') || !m.mm?.state?.data) return 'wait';
  if (m.dataset.path !== window.__S.view.path) return `다른 문서의 가지 ${m.dataset.path}`;
  const flat = (n) => [`${n.kind}:${n.a}:${n.b}`, ...n.children.flatMap(flat)]; const want = flat(docTree(p.source.lines, { name: 'x' })).join(' '); const got = flat(m.tree).join(' ');
  if (want !== got) return `글과 다름 ${want.length} ${got.length}`; if (m.sel != null && !m.nodes[m.sel]) return '고른 가지가 없음'; return 'ok'; }"""

errors = []
server, url, port = serve(proj, config)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1500, 'height': 900})
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row', state='attached', timeout=30000)
        page.evaluate("() => import('/static/js/store.js').then((m) => { window.__S = m.S; window.__emit = m.emit; })")

        def go(path):
            page.evaluate("(p) => window.__emit('open', { type: 'doc', path: p })", path)
            until(page, f"() => window.__S.view?.path === {json.dumps(path)} && window.__S.pane.source?.path === {json.dumps(path)}", ms=15000)
            page.wait_for_timeout(150)

        def shape(mode):
            page.click(f'#lec-docmap-mode [data-mode="{mode}"]')
            if mode != 'text':
                until(page, lambda: page.evaluate(SAME) == 'ok', ms=10000)

        def pick(text):
            page.evaluate("(t) => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n')].find((e) => e.textContent.replace(/\\u00a0/g, ' ').trim().startsWith(t)).click()", text)
            page.wait_for_timeout(200)
            return page.evaluate(CARD)

        print('[1. 표시마다의 모양]')
        go('표시.md')
        shape('map')
        page.click('[data-dm-level="all"]')
        page.wait_for_timeout(500)
        rows = page.evaluate(ROWS)
        by = {}
        for kind, text, a, c in rows:
            by.setdefault(kind, []).append(text)
        check('숨은 주석은 나오지 않는다', not any('숨은 주석' in r[1] or '메일' in r[1] for r in rows), rows)
        check('박스글은 상자 하나, 안의 글과 표는 그 가지', by['textbox'][0].startswith('박스 1. 재고란 무엇인가') and '표 1. 거래소 재고' in by['table'], by)
        check('강조글 다섯과 인용', [x.split(' …')[0] for x in by['box']] == ['참고할 글이다.', '요령이다.', '중요하다.', '값의 기준 — 종가 기준이다.', '조심할 것.'] and by['quote'] == ['누군가의 말이다.'], (by['box'], by['quote']))
        cols = page.evaluate("""() => { const m = window.__S.pane.docmap.box; const v = window.__S.pane.view; const doc = [...v.querySelectorAll('blockquote.alert')].map((e) => getComputedStyle(e).borderLeftColor);
          const probe = (name) => { const e = document.createElement('i'); e.style.color = `var(--md-alert-${name})`; m.append(e); const c = getComputedStyle(e).color; e.remove(); return c; };
          return { map: [...m.querySelectorAll('.dm-n.dm-box')].map((e) => getComputedStyle(e).borderLeftColor), want: ['note', 'tip', 'important', 'warning', 'caution'].map(probe), doc }; }""")
        check('강조글은 문서와 같은 종류의 색으로', cols['map'] == cols['want'] and len(set(cols['map'])) == 5, cols)
        refs = page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-ref')].map((e) => [e.textContent, e.closest('.dm-n').textContent.slice(0, 6)])")
        docref = page.evaluate("() => [...window.__S.pane.view.querySelectorAll('.footnote-ref')].map((e) => e.textContent.replace(/[^0-9]/g, ''))")
        check('각주 번호는 문서와 같게 — 나온 차례', [r[0] for r in refs] == docref == ['1', '2'], (refs, docref))
        check('각주는 맨 끝에 가지 하나', by['notes'] == ['각주 2개'] and rows[-1][0] == 'notes', by['notes'])
        inline = page.evaluate("""() => { const m = window.__S.pane.docmap.box; const q = (s) => m.querySelector(s)?.textContent ?? ''; return { yellow: q('.dm-n mark:not([class]), .dm-n mark[class="yellow"]'), green: q('.dm-n mark.green'), ask: q('.dm-n mark.ask'), raw: [...m.querySelectorAll('.dm-n')].filter((e) => /<\\/?(span|mark)|\\$\\$/.test([...e.childNodes].map((c) => c.nodeType === 3 ? c.nodeValue : '').join(''))).map((e) => e.textContent), math: !!m.querySelector('.dm-math .katex') }; }""")
        check('형광펜·물음은 그 모양, 원문의 태그가 글자로 보이지 않는다', inline['yellow'] == '노란 글' and inline['green'] == '초록 글' and inline['ask'] == '모르는 말' and not inline['raw'], inline)
        check('수식은 수식으로', inline['math'], inline)
        items = by['item']
        check('할 일의 표시', '☐ 할 일' in items and '☑ 끝난 일' in items, items)
        check('색 글자는 글만이라도 온전히', '빨간 글과 붙여 온 글' in items, items)
        heads = page.evaluate("() => [...window.__S.pane.view.querySelectorAll('h2')].map((h) => h.textContent.trim())")
        check("글 바로 아래의 '---' 는 문서처럼 제목으로", [h.rstrip('0123456789') for h in by['head']] == heads and heads[-1] == '띄우지 않은 가로줄 위의 글', (by['head'], heads))
        card = pick('박스 1.')
        check('박스글을 누르면 상자 전체가 그 모양으로', card and 'lec-textbox' in card['cls'] and '런던' in card['text'] and card['where'] == '박스글 · {}~{}행'.format(*[MARKS.split('\n').index(x) + 1 for x in ('<!-- box -->', '<!-- /box -->')]), card)
        card = pick('값의 기준')
        check('강조글을 누르면 그 색 상자로', card and 'alert-warning' in card['cls'] and '종가' in card['text'], card)
        card = pick('각주 2개')
        check('각주를 누르면 각주의 글이, 되돌아가는 화살표 없이', card and '나 각주의 글.' in card['text'] and '↩' not in card['text'], card)
        page.evaluate("() => window.__S.pane.view.querySelector('.lec-textbox-fold')?.click()")
        card = pick('박스 1.')
        check('글에서 접어 둔 박스글도 카드에서는 다 보인다', card and '런던' in card['text'] and 'lec-textbox-folded' not in card['cls'], card)
        page.keyboard.press('Escape')

        print('[2. 함께 고치기]')
        go('초안.md')
        shape('split')
        page.evaluate("() => import('/static/js/store.js').then(() => window.__S.pane.docmap.box.focus())")
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n')].find((e) => e.textContent.startsWith('재고가')).click()")
        page.keyboard.press('Enter')
        until(page, "() => !!document.activeElement?.closest('.lec-line-edit')")
        page.keyboard.press('End')
        page.keyboard.type(' (6월')
        draft.write_text(DRAFT + '\n## 남은 일\n\n- 물류비를 본다\n', encoding='utf-8', newline='\n')
        page.wait_for_timeout(1800)
        still = page.evaluate("() => document.activeElement?.closest('.lec-line-edit')?.textContent ?? document.activeElement?.value ?? ''")
        check('치던 칸은 열린 채', page.evaluate("() => !!document.activeElement?.closest('.lec-line-edit')"), still)
        page.keyboard.type(' 말)')
        page.keyboard.press('Control+s')
        page.wait_for_timeout(1200)
        ask = page.evaluate("() => [...document.querySelectorAll('dialog[open], .lec-dialog:not([hidden]), [role=alertdialog]')].map((e) => e.textContent.slice(0, 120))")
        text = draft.read_text(encoding='utf-8')
        check('저장하면 둘 다 남는다', '재고가 줄었다 (6월 말)' in text and '물류비를 본다' in text, (text, ask))
        expect(page, '마인드맵에도 둘 다', lambda: all(any(w in r[1] for r in page.evaluate(ROWS) or []) for w in ('6월 말', '남은 일', '물류비')), lambda: page.evaluate(ROWS), ms=8000)

        print('[3. 보던 절이 지워진다]')
        page.keyboard.press('Escape')
        page.evaluate("() => [...window.__S.pane.docmap.box.querySelectorAll('.dm-n')].find((e) => e.textContent.startsWith('물류비')).click()")
        page.wait_for_timeout(200)
        draft.write_text(DRAFT, encoding='utf-8', newline='\n')
        expect(page, '그 절의 가지가 사라지고 고른 것은 남은 가지로', lambda: page.evaluate(SAME) == 'ok' and not any('물류비' in r[1] for r in page.evaluate(ROWS) or [['', '물류비']]) and page.evaluate(SEL) != '', lambda: (page.evaluate(SAME), page.evaluate(SEL)), ms=8000)
        page.evaluate("() => window.__S.pane.docmap.box.focus()")
        page.keyboard.press('ArrowUp')
        page.wait_for_timeout(150)
        check('화살표가 이어서 듣는다', page.evaluate(SEL) != '' and page.evaluate(SAME) == 'ok', page.evaluate(SEL))

        print('[4. 슬라이드로 바뀌었다가]')
        draft.write_text('---\nmarp: true\n---\n\n' + DRAFT, encoding='utf-8', newline='\n')
        expect(page, '슬라이드가 되면 모양 단추와 마인드맵이 없다', lambda: page.evaluate(MODE) == '' and page.evaluate("() => { const m = window.__S.pane.docmap?.box; return !m?.isConnected || !m.offsetParent; }"), lambda: page.evaluate(MODE), ms=10000)
        check('글은 칸 전체에', page.evaluate("() => { const s = window.__S.pane.scroller.getBoundingClientRect(), e = window.__S.pane.el.getBoundingClientRect(); return s.width > e.width * 0.9; }"))
        draft.write_text(DRAFT, encoding='utf-8', newline='\n')
        expect(page, '되돌리면 단추가 돌아온다', lambda: page.evaluate(MODE) != '', lambda: page.evaluate(MODE), ms=10000)
        shape('split')
        expect(page, '마인드맵도 다시', lambda: page.evaluate(SAME) == 'ok', lambda: page.evaluate(SAME), ms=8000)

        print('[5. 무작위로 90걸음]')
        rnd = random.Random(143)
        want = {f.name: f.read_text(encoding='utf-8') for f in proj.glob('*.md')}
        names = [n for n in want]
        trail = []
        bad = []

        def outside():
            name = rnd.choice(['초안.md', '긴 글.md', '빈 글.md'])
            text = want[name]
            how = rnd.choice(['add', 'cut', 'same', 'head'])
            if how == 'add':
                text += f'\n## 새 절 {rnd.randrange(999)}\n\n- 새 항목\n'
            elif how == 'cut':
                text = text[:max(0, len(text) - rnd.randrange(5, 200))]
            elif how == 'head':
                text = text.replace('## ', '### ', 1) if '## ' in text else '# 제목\n\n- 하나\n'
            want[name] = text
            (proj / name).write_text(text, encoding='utf-8', newline='\n')
            return f'파일 {name} {how}'

        def step():
            k = rnd.randrange(12)
            if k <= 2:
                name = rnd.choice(names)
                page.evaluate("(p) => window.__emit('open', { type: 'doc', path: p })", name)
                return f'열기 {name}'
            if k <= 4:
                mode = rnd.choice(['text', 'split', 'map'])
                page.evaluate("(m) => { const e = document.querySelector('#lec-docmap-mode'); if (!e.hidden) e.querySelector(`[data-mode=\"${m}\"]`).click(); }", mode)
                return f'모양 {mode}'
            if k == 5:
                page.evaluate("(n) => { const a = [...document.querySelectorAll('.dm-lv')]; a[n % (a.length || 1)]?.click(); }", rnd.randrange(5))
                return '펼치기'
            if k == 6:
                w, h = rnd.choice([(1500, 900), (900, 700), (700, 1100), (1900, 1000)])
                page.set_viewport_size({'width': w, 'height': h})
                return f'창 {w}x{h}'
            if k == 7:
                return outside()
            if k == 8:
                page.evaluate("(n) => { const a = [...document.querySelectorAll('.lec-docmap .dm-n')].filter((e) => e.offsetParent !== null || true); a[n % (a.length || 1)]?.click(); }", rnd.randrange(60))
                return '가지 누르기'
            if k == 9:
                key = rnd.choice(['ArrowDown', 'ArrowRight', 'ArrowLeft', ' ', 'Home', '+', '-', '0', 'Escape'])
                page.evaluate("() => { const m = window.__S.pane.docmap?.box; if (m?.isConnected && m.offsetParent) m.focus(); else window.__noMap = true; }")
                if page.evaluate("() => !!document.activeElement?.closest('.lec-docmap')"):
                    page.keyboard.press(key)
                return f'키 {key}'
            if k == 10:
                page.keyboard.press('Alt+g')
                return 'Alt+G'
            page.wait_for_timeout(rnd.choice([0, 60, 400]))
            return '쉼'

        for i in range(90):
            trail.append(step())
            page.wait_for_timeout(rnd.choice([0, 0, 15, 40]))
            if i % 6 == 5:   # 가끔 멈추어 맞는지 본다
                name = page.evaluate("() => window.__S.view?.path ?? ''")
                ok = until(page, lambda: page.evaluate(SAME) in ('ok', 'none') and page.evaluate("(t) => (window.__S.pane.source?.lines ?? []).join('\\n').trimEnd() === t", want.get(page.evaluate("() => window.__S.view?.path ?? ''"), '').rstrip()), ms=9000)
                if not ok:
                    bad.append((i, name, page.evaluate(SAME), trail[-10:]))
                    break
        check('걸음마다 가지는 그 문서의 글과 같다', not bad, bad)
        check('마인드맵이 파일을 고치지 않았다', all((proj / n).read_text(encoding='utf-8') == t for n, t in want.items()))
        page.set_viewport_size({'width': 1500, 'height': 900})
        go('긴 글.md')
        shape('split')
        check('끝나고도 성하다', page.evaluate(SAME) == 'ok' and page.evaluate("() => document.querySelectorAll('.lec-docmap').length") <= 2, page.evaluate(SAME))
        check('화면 오류 없음', not errors, errors[:4])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
