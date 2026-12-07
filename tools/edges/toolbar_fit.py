"""툴바·탭 막대가 창 폭마다 한 줄에 (2026-11-19 사용자 보고): 창 폭 900~1100px 에서 사이드바·뒤로·앞으로 단추가 '문서 열기'·글자 크기 단추
밑으로 깔렸다 — 묶음이 내용보다 좁아졌다. 한국어·영어로 720~1440px 를 20px 마다 재어 단추끼리 겹치지 않고 막대가 넘치지 않는다"""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import check, fails, report, serve, stop

base = Path(tempfile.mkdtemp(prefix='lec-toolbar-'))
proj = base / 'proj'
proj.mkdir(parents=True)
(proj / '문서.md').write_text('# 문서\n\n## 절\n\n본문입니다.\n', encoding='utf-8')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'work_alerts': False}), encoding='utf-8')
server, url, port = serve(proj, config)

# 보이는 단추·묶음끼리 겹친 쌍과 막대의 넘침 (한쪽이 다른 쪽을 품은 것은 빼고)
MEASURE = """() => { const out = {};
  for (const sel of ['#lec-toolbar', '#lec-tabbar']) {
    const bar = document.querySelector(sel); if (!bar || !bar.offsetParent) continue;
    const items = [...bar.querySelectorAll(':scope > *, :scope > * > button, :scope > * > select, :scope > * > div')]
      .filter((e) => e.offsetParent && e.getBoundingClientRect().width > 0);
    const hits = [];
    for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
      if (items[i].contains(items[j]) || items[j].contains(items[i])) continue;
      const a = items[i].getBoundingClientRect(), b = items[j].getBoundingClientRect();
      if (a.right - 1 > b.left && b.right - 1 > a.left && a.bottom - 1 > b.top && b.bottom - 1 > a.top)
        hits.push((items[i].id || items[i].className) + ' × ' + (items[j].id || items[j].className));
    }
    out[sel] = { over: bar.scrollWidth - bar.clientWidth, scroll: getComputedStyle(bar).overflowX !== 'visible', hits: hits.slice(0, 3),
                 fit: [...bar.classList].filter((c) => c.startsWith('fit-')).join(' ') };
  }
  return out; }"""


def sweep(page, lang, scroll_ok=False):
    """scroll_ok: 넘쳐도 옆으로 넘겨 볼 수 있으면 (툴바 맞추기의 마지막 단계 fit-3 — D230) 잘린 것이 아니다"""
    bad = {}
    for w in range(1440, 700, -20):
        page.set_viewport_size({'width': w, 'height': 760})
        page.wait_for_timeout(80)
        got = page.evaluate(MEASURE)
        worse = {k: v for k, v in got.items() if (v['over'] > 0 and not (scroll_ok and v['scroll'])) or v['hits']}
        if worse:
            bad[w] = worse
    check(f'{lang}: 720~1440px 의 어느 폭에서도 툴바·탭 막대의 단추가 겹치지 않고 {"잘리지" if scroll_ok else "넘치지"} 않는다', not bad, dict(list(bad.items())[:4]))


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1440, 'height': 760})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:300]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        page.locator('#lec-tree .row.file[data-doc="문서.md"]').click()
        page.wait_for_selector('#lec-view h1')
        sweep(page, '한국어')
        page.set_viewport_size({'width': 1440, 'height': 760})
        lb = page.evaluate("() => getComputedStyle(document.querySelector('#lec-btn-done .lb')).display")
        check('넓은 창에서는 \'업무\' 같은 단추 이름이 보인다', lb != 'none', lb)

        page.evaluate("() => import('/static/js/api.js').then((m) => m.saveConfig({ language: 'en' }))")
        page.reload()
        page.wait_for_function("document.documentElement.lang === 'en'", timeout=15000)
        page.wait_for_selector('#lec-tree .row.file', timeout=20000)
        page.locator('#lec-tree .row.file[data-doc="문서.md"]').click()
        page.wait_for_selector('#lec-view h1')
        sweep(page, '영어')

        # 더 넓은 글꼴 (D230 — 삼성 덱스의 크롬에서 툴바 끝이 잘렸다): 폭 기준(@media)이 맞춘 Windows 글꼴보다 넓어도
        # toolbarfit.js 가 넘치는 만큼 줄인다 — 이름을 빼고, 묶음 사이를 좁히고, 마지막에는 옆으로 넘겨 본다
        page.add_style_tag(content='#lec-toolbar, #lec-toolbar button, #lec-toolbar select { letter-spacing: .12em; }')
        sweep(page, '넓은 글꼴', scroll_ok=True)
        page.set_viewport_size({'width': 1440, 'height': 760})
        page.wait_for_timeout(150)
        got = page.evaluate(MEASURE)['#lec-toolbar']
        check('넓은 글꼴: 1440px 에서는 옆으로 넘기지 않고 줄여서 들어간다', got['over'] <= 0 and 'fit-3' not in got['fit'], got)
        page.set_viewport_size({'width': 720, 'height': 760})
        page.wait_for_timeout(150)
        page.set_viewport_size({'width': 1440, 'height': 760})
        page.wait_for_timeout(150)
        check('넓어지면 줄인 것이 그만큼 돌아온다 (좁혔다가 다시 넓혀도 1440px 의 단계)', page.evaluate(MEASURE)['#lec-toolbar']['fit'] == got['fit'],
              page.evaluate(MEASURE)['#lec-toolbar'])
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
