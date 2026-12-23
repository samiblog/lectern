"""분석 화면의 모양 (S15) — 문서 스타일에서 떨어져 있고, 메뉴와 결과가 갈리고, 결과는 조각마다 틀에 든다.

문서 스타일을 바꿔도 분석 화면은 그대로 · 밝은지 어두운지만 따름 · 자리마다 다른 바탕 · 글자의 대비 · 붙어 있는 머리와 흐르는 결과 · 조각(이름과 값의 짝, 나란히, 한 장) ·
조각의 복사와 보내기 · 줄에 들지 않는 단추의 '더 보기' · 낮은 창."""
import re
import sys
import traceback

from kit import ACTIVE, MENU, OUT, PRESSED, example, load, make, open_file, open_obj, ready, row, typed, until, verb
from playwright.sync_api import sync_playwright

from harness import check, expect, fails, menu_items, menu_pick, report, serve, stop

base, proj, config = make('lec-look-', settings={'theme': 'default'})
A = example(proj, extra=[('est', 'eq_c', 'dlog(CP) c dlog(Y)'), ('graph', 'g1', 'Y', 'CP')])
(proj / '보고서.md').write_text('# 보고서\n\n첫 문단이다.\n\n| 해 | 값 |\n|---|---|\n| 2024 | 1.5 |\n', encoding='utf-8')
WIN = '.st-win:not([hidden])'
errors = []
server = None
LIGHT = ['default', 'consulting', 'deck', 'notion', 'paper', 'manuscript', 'github']
DARK = ['dark', 'nord', 'dracula', 'ink']
# 자리마다의 계산된 모양 — 문서 스타일이 새면 여기서 달라진다
LOOK = """() => {
  const w = document.querySelector('.st-win:not([hidden])');
  const at = { top: '.st-top', files: '.st-files', filter: '.st-filter input', tabs: '.st-tabs', head: '.eq-top', title: '.eq-title', on: '.eq-tab.on', tab: '.eq-tab:not(.on)', task: '.eq-task', panel: '.eq-panel',
    band: '.eq-panel-head', name: '.eq-panel-title', th: '.eq-out th', td: '.eq-out td.num', pair: '.eq-pairs dd', log: '.st-output', dock: '.st-dock:not([hidden])', input: '.st-dock:not([hidden]) .eq-input' };
  const out = { win: [getComputedStyle(w).backgroundColor] };
  for (const [k, sel] of Object.entries(at)) {
    const el = w.querySelector(sel) || document.querySelector('#lec-space ' + sel);
    if (!el) { out[k] = null; continue; }
    const c = getComputedStyle(el); const r = el.getBoundingClientRect();
    out[k] = [c.color, c.backgroundColor, c.fontFamily, c.fontSize, c.fontWeight, c.lineHeight, c.borderTopWidth, c.borderBottomColor, c.textAlign, c.letterSpacing, Math.round(r.width), Math.round(r.height)];
  }
  out.chart = [...new Set([...w.querySelectorAll('.eq-out pre.lec-chart svg :is(text, path)')].map((x) => `${x.tagName} ${x.getAttribute('fill')} ${x.getAttribute('stroke')}`))].sort();
  return out;
}"""
# 글자와 그 뒤에 실제로 깔린 바탕의 대비 (WCAG)
CONTRAST = """(sels) => {
  const rgb = (s) => { const m = s.match(/[\\d.]+/g).map(Number); return s.startsWith('color(') ? [m[0] * 255, m[1] * 255, m[2] * 255, m[3] ?? 1] : [m[0], m[1], m[2], m[3] ?? 1]; };
  const lum = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const back = (el) => { const list = []; for (let e = el; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c[3]) list.push(c); if (c[3] === 1) break; }
    return list.reverse().reduce((under, c) => under.map((v, i) => i < 3 ? c[i] * c[3] + v * (1 - c[3]) : 1), [255, 255, 255, 1]); };
  return Object.fromEntries(sels.map((s) => { const el = [...document.querySelectorAll(s)].find((x) => x.offsetWidth); if (!el) return [s, null];
    const a = lum(rgb(getComputedStyle(el).color)), b = lum(back(el)); return [s, Math.round((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) * 100) / 100]; }));
}"""
TEXTS = ['.st-files-head b, .st-files-head span', '.st-list .st-sec', '.st-list .row.picked', '.st-list .st-obj .st-info', '.st-tab.active [role=tab]', f'{WIN} .eq-kindof b, {WIN} .eq-kindof span', f'{WIN} .eq-title', f'{WIN} .eq-desc',
         f'{WIN} .eq-tab.on', f'{WIN} .eq-tab:not(.on)', f'{WIN} .eq-task', f'{WIN} .eq-panel-title', f'{WIN} .eq-panel-head small', f'{WIN} .eq-panel-acts button', f'{WIN} .eq-out th', f'{WIN} .eq-out td',
         f'{WIN} .eq-pairs dt', f'{WIN} .eq-pairs dd', '.st-log-row code', '.st-log-who', '.st-dock:not([hidden]) .eq-cmdmark', '.st-dock:not([hidden]) .eq-hint']
PANELS = f"() => [...document.querySelectorAll('{WIN} .eq-panel')].map((p) => {{ const r = p.getBoundingClientRect(); return {{ name: p.querySelector('.eq-panel-title').textContent, note: p.querySelector('.eq-panel-head small')?.textContent, kind: [...p.classList].find((c) => c.startsWith('is-')), top: Math.round(r.top), left: Math.round(r.left), right: Math.round(r.right), acts: p.querySelectorAll('.eq-panel-acts button').length }}; }})"
BARS = f"() => [...document.querySelectorAll('{WIN} .eq-verbs')].map((r) => {{ const m = r.querySelector('.eq-over-btn'); const b = [...r.querySelectorAll('button:not(.eq-over-btn)')]; return {{ all: b.length, seen: b.filter((x) => x.offsetWidth).length, more: m.hidden ? '' : m.textContent, on: b.find((x) => x.classList.contains('on'))?.offsetWidth > 0, fits: r.scrollWidth <= r.clientWidth + 1 }}; }})"


def drawn(page):
    return until(page, f"() => {{ const l = document.querySelectorAll('{WIN} .eq-out pre.lec-chart'); return [...l].every((x) => x.querySelector('svg')); }}", 20000)


def theme(page, name):
    page.select_option('#lec-theme', name)
    until(page, f"() => document.querySelector('#lec-theme-css').href.endsWith('/{name}.css') && !document.querySelector('#lec-theme-css').disabled", 8000)
    page.wait_for_timeout(250)
    ready(page)
    drawn(page)


try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1500, 'height': 900})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.rstrip('/'))
        page = load(ctx, url, errors)
        open_file(page, A)
        open_obj(page, 'CP')
        drawn(page)

        print('[1. 문서 스타일에서 떨어져 있다]')
        first = {}
        for dark, names in ((False, LIGHT), (True, DARK)):
            for n in names:
                theme(page, n)
                now = page.evaluate(LOOK)
                if n == names[0]:
                    first[dark] = now
                    check(f'볼 자리가 다 있다 ({n})', all(now.values()), [k for k, v in now.items() if not v])
                else:
                    diff = {k: (first[dark][k], v) for k, v in now.items() if v != first[dark][k]}
                    check(f"문서 스타일 '{n}' 에서도 분석 화면은 그대로", not diff, dict(list(diff.items())[:2]))
            check(f"결과의 바탕은 {'어둡다' if dark else '희다'}", (first[dark]['win'] == ['rgb(255, 255, 255)']) != dark, first[dark]['win'])
            low = {k: v for k, v in page.evaluate(CONTRAST, TEXTS).items() if v is None or v < 4.5}
            check(f"글자가 바탕에서 읽힌다 — 대비 4.5 이상 ({'어두운' if dark else '밝은'} 화면)", not low, low)
        check('밝은 것과 어두운 것은 다르다 — 차트의 글자까지', first[False]['head'][1] != first[True]['head'][1] and first[False]['chart'] != first[True]['chart'], first[True]['chart'][:4])
        for dark, look in first.items():
            grounds = [look[k][1] for k in ('files', 'band', 'log', 'dock')] + look['win']
            check(f"목록 · 조각의 띠 · 기록 · 명령 줄 · 결과의 바탕이 저마다 다르다 ({'어두운' if dark else '밝은'})", len(set(grounds)) == 5, grounds)
        theme(page, 'paper')
        doc = page.evaluate("() => { const v = document.querySelector('#lec-view'); return v ? getComputedStyle(v).getPropertyValue('--md-bg').trim() : null; }")
        space = page.evaluate("() => getComputedStyle(document.querySelector('#lec-space')).getPropertyValue('--md-bg').trim()")
        check('문서 쪽은 고른 스타일 그대로', doc != space and doc not in (None, ''), [doc, space])
        theme(page, 'default')

        print('[2. 붙어 있는 머리, 흐르는 결과]')
        page.set_viewport_size({'width': 1300, 'height': 620})
        page.wait_for_timeout(300)
        drawn(page)
        at = f"() => {{ const w = document.querySelector('{WIN}'); return [w.scrollTop, Math.round(w.querySelector('.eq-top').getBoundingClientRect().top - w.getBoundingClientRect().top), w.scrollHeight - w.clientHeight, w.querySelector('.eq-panel').getBoundingClientRect().top - w.querySelector('.eq-top').getBoundingClientRect().bottom]; }}"
        before = page.evaluate(at)
        page.evaluate(f"() => {{ document.querySelector('{WIN}').scrollTop = 160; }}")
        page.wait_for_timeout(150)
        after = page.evaluate(at)
        check('결과를 내려도 이름 · 보기 · 할 일은 제자리', before[2] > 160 and after[0] == 160 and after[1] == before[1] == 0 and after[3] < 0, [before, after])
        over = page.evaluate(f"() => {{ const t = document.querySelector('{WIN} .eq-top').getBoundingClientRect(); const e = document.elementFromPoint(t.left + 40, t.bottom - 6); return !!e?.closest('.eq-top'); }}")
        check('— 머리가 결과를 덮는다 (비치지 않는다)', over)
        page.set_viewport_size({'width': 1500, 'height': 900})
        page.wait_for_timeout(300)
        drawn(page)

        print('[3. 조각]')
        ps = page.evaluate(PANELS)
        check('시리즈의 개요는 조각 셋 — 요약 · 마지막 값 · 흐름', [x['name'] for x in ps] == ['요약', '마지막 값', '흐름'], ps)
        check('— 캡션은 띠에, 조각마다 복사와 보내기', all(re.match(r'(표|그림) \d+\. ', x['note'] or '') and x['acts'] == 2 for x in ps), ps)
        check('— 좁은 표와 차트는 나란히', len(ps) == 3 and ps[1]['top'] == ps[2]['top'] and ps[1]['right'] < ps[2]['left'], ps)
        pairs = page.evaluate(f"() => [...document.querySelectorAll('{WIN} .eq-panel')][0].querySelectorAll('.eq-pairs > div').length")
        check('— 한 줄짜리 요약은 이름과 값의 짝으로', pairs == 6, pairs)
        page.locator(f'{WIN} .eq-panel', has_text='마지막 값').locator('[data-act=panel-copy]').click()
        expect(page, "조각의 '복사' 는 그 표만 — 칸은 탭으로", lambda: page.evaluate('() => navigator.clipboard.readText()').replace('\r\n', '\n').split('\n')[0].split('\t')[0] == '기간', lambda: page.evaluate('() => navigator.clipboard.readText()')[:200])
        page.locator(f'{WIN} .eq-panel').first.locator('[data-act=panel-copy]').click()
        expect(page, '— 짝으로 보이는 것도 원래의 표로', lambda: page.evaluate('() => navigator.clipboard.readText()').replace('\r\n', '\n').count('\n') == 1 and page.evaluate('() => navigator.clipboard.readText()').count('\t') == 10, lambda: page.evaluate('() => navigator.clipboard.readText()')[:200])
        open_obj(page, 'eq_c')
        ps = page.evaluate(PANELS)
        check('추정 결과는 한 장 — 계수 아래에 통계', len(ps) == 1 and ps[0]['kind'] == 'is-sheet' and ps[0]['name'] == '계수 · 통계', ps)
        line = page.evaluate(f"() => {{ const j = document.querySelector('{WIN} .eq-join'); const c = getComputedStyle(j); return [c.borderTopStyle, c.borderTopWidth]; }}")
        check('— 사이는 겹줄', line[0] == 'double', line)
        sides = page.evaluate(f"() => [...document.querySelectorAll('{WIN} .eq-out table')][0].rows[1] && [...[...document.querySelectorAll('{WIN} .eq-out table')][0].rows[1].cells].map((c) => getComputedStyle(c).textAlign)")
        check('— 지수로 적힌 표준오차까지 수의 열은 모두 오른쪽', sides[0] != 'right' and set(sides[1:]) == {'right'}, sides)
        said = page.evaluate(f"() => ({{ pairs: [...document.querySelectorAll('{WIN} .is-sheet .eq-facts dt')].map((x) => x.textContent), lead: document.querySelector('{WIN} .eq-lead')?.innerText || '' }})")
        check('— 무엇을 어떻게 추정했는지는 그 장의 맨 위에 짝으로 (같은 말을 두 번 하지 않는다)', '표본' in said['pairs'] and not said['lead'], said)
        low = {k: v for k, v in page.evaluate(CONTRAST, [f'{WIN} .eq-facts dt', f'{WIN} .eq-facts dd']).items() if v is None or v < 4.5}
        check('— 읽힌다', not low, low)
        row(page, 'eq_c').focus()
        typed(page, 'an hist CP')
        page.keyboard.press('Enter')
        expect(page, '명령 줄로 본 결과도 조각으로', lambda: page.evaluate(ACTIVE) == '결과' and len(page.evaluate(PANELS)) >= 3, lambda: page.evaluate(PANELS), ms=20000)
        check('— 그 창에는 무엇의 결과인지 제목이 있다', '히스토그램' in page.evaluate(OUT)[:120], page.evaluate(OUT)[:120])

        print("[4. 줄에 들지 않으면 '더 보기']")
        open_obj(page, 'CP')
        wide = page.evaluate(BARS)
        page.set_viewport_size({'width': 780, 'height': 800})
        page.wait_for_timeout(300)
        bars = page.evaluate(BARS)
        check('좁아지면 넘치는 단추가 메뉴로 — 줄은 하나 그대로', all(x['fits'] for x in wide + bars) and all(x['seen'] < x['all'] and x['more'] == f"더 보기 {x['all'] - x['seen']} ▾" for x in bars), bars)
        page.locator(f'{WIN} .eq-verbs.views .eq-over-btn').click()
        until(page, MENU, 5000)
        items = menu_items(page, sub=False)
        check('— 메뉴에는 감춘 것만', len(items) == bars[0]['all'] - bars[0]['seen'] and any('자기상관' in x for x in items), items)
        menu_pick(page, '자기상관')
        expect(page, '— 고르면 그 보기로, 고른 탭은 늘 보인다', lambda: page.evaluate(PRESSED) == ['자기상관'] and page.evaluate(BARS)[0]['on'], lambda: [page.evaluate(PRESSED), page.evaluate(BARS)], ms=20000)
        ready(page)
        page.locator(WIN).focus()
        page.keyboard.press('1')
        expect(page, '— 감춘 것도 숫자 키로', lambda: page.evaluate(PRESSED) == ['개요'], lambda: page.evaluate(PRESSED), ms=20000)
        page.set_viewport_size({'width': 1500, 'height': 900})
        page.wait_for_timeout(300)
        check('넓어지면 다시 다 보인다', page.evaluate(BARS) == wide, page.evaluate(BARS))
        ready(page)
        verb(page, '이름 바꾸기')
        expect(page, '연 폼의 할 일이 눌린 모양으로', lambda: page.evaluate(f"() => [...document.querySelectorAll('{WIN} .eq-verbs .open')].map((x) => x.textContent)") == ['이름 바꾸기…'], lambda: page.evaluate(f"() => [...document.querySelectorAll('{WIN} .eq-task')].map((x) => x.className + x.textContent)"))
        page.keyboard.press('Escape')
        expect(page, '— 닫으면 풀린다', lambda: page.locator(f'{WIN} .eq-verbs .open').count() == 0)

        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
