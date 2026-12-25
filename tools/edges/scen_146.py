"""0.146.0 사람 시나리오 하나 — 출장 가는 연구원이 휴대폰으로 보고서를 읽는다 (보기 전용 화면 D269, 원격 모드).
집 PC 의 화면은 켜 둔 채이고, 그 화면에서는 Claude 가 보고서를 고치고 있다.

1. 집의 화면: 보고서와 부록을 문서 탭으로 열어 두고 나선다.
2. 기차: 휴대폰으로 열어 '원격' 표시에서 보기 전용을 고른다.
3. 읽는다: 목록에서 고르고, 링크로 부록에 가고, 휴대폰의 뒤로 단추로 돌아온다.
4. 읽는 동안 집의 Claude 가 보고서를 고친다 — 읽던 자리는 그대로, 새 글이 보인다.
5. 읽던 부록이 지워진다 — 무엇을 하면 되는지 보이고, 다른 문서로 간다.
6. 다른 프로젝트를 본다. 집의 화면은 그대로다. 집의 화면이 문서를 바꿔도 휴대폰은 그대로다.
7. 집의 화면이 보던 프로젝트를 닫는다.
8. 집 PC 의 Lectern 이 다시 시작된다 — 저절로 다시 불러와 읽던 자리에서 잇는다.
9. 로그인 시간이 지난다 — 휴대폰에서 할 수 있는 말로 알린다.
10. 저녁, 호텔의 노트북: 이 브라우저는 모든 기능으로 열리고, 휴대폰은 여전히 보기 전용이다."""
import json
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, check, expect, fails, report, serve_remote, stop

USER = 'me@example.com'
base = Path(tempfile.mkdtemp(prefix='lec-s146-'))
roots, config = base / 'roots', base / 'config'
proj, other = roots / '해운 전망', roots / '지난 과제'
proj.mkdir(parents=True)
other.mkdir()


def body(tag, n=40):
    return '\n\n'.join(f'{tag} {i}. 물동량은 지난해보다 늘었고, 까닭은 원자재 값과 항로의 변화다.' for i in range(n))


REPORT = f"""---
부제: 2026년 하반기
---
# 해운 수요 전망

하반기 수요는 3% 늘어난다. 근거는 [부록의 자료](부록.md#자료와-방법) 와 [표 1](#표-1) 에 있다.[^1]

## 수요가 늘어나는 까닭

{body('까닭')}

표 1. 항로별 수요

| 항로 | 2025 | 2026 |
|---|---:|---:|
| 원양 | 100 | 103 |
| 근해 | 80 | 82 |

자료: 연구진 정리 (2026)

## 남은 위험

{body('위험', 30)}

[^1]: 전망은 분기 자료로 했다.
"""
(proj / '보고서.md').write_text(REPORT, encoding='utf-8')
(proj / '부록.md').write_text(f'# 부록\n\n{body("머리", 20)}\n\n## 자료와 방법\n\n방법의 글. [보고서로 돌아가기](보고서.md)\n\n{body("방법", 20)}\n', encoding='utf-8')
(proj / '메모.md').write_text('# 회의 메모\n\n짧은 글.\n', encoding='utf-8')
(other / '결론.md').write_text('# 지난 결론\n\n끝난 과제의 글.\n', encoding='utf-8')
settings = {'remote_host': 'lectern.example.com', 'remote_users': [USER], 'remote_roots': [str(roots)], 'remote_terminal': True,
            'startup_tips': False, 'ai_setup_seen': True}
server, url, port = serve_remote(proj, config, settings)

TITLE = "() => document.querySelector('#lec-viewbar .vb-title')?.textContent"
TOP = "() => document.querySelector('#lec-content').scrollTop"
SHOWN = "(sel) => { const el = document.querySelector(sel); return !!el && el.getClientRects().length > 0; }"
ST = "import('/static/js/store.js')"
VIEW = f"async () => {{ const s = (await {ST}).S; return [s.tab?.name, s.view?.path, s.tab?.panes.length]; }}"
SEEN = """() => { const top = document.querySelector('#lec-content').getBoundingClientRect().top;
  return [...document.querySelectorAll('#lec-view p, #lec-view h2')].find((p) => p.getBoundingClientRect().bottom > top + 4)?.textContent.slice(0, 8); }"""


def browser(b, bad, **kw):
    ctx = b.new_context(**kw, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
    page = ctx.new_page()
    page.set_default_timeout(9000)
    page.on('pageerror', lambda e: bad.append(str(e)))
    page.on('response', lambda r: bad.append(f'{r.request.method} {r.url.replace(url, "/")} {r.status}') if r.status in (403, 500) else None)
    return ctx, page


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        home_bad, bad = [], []
        hctx, home = browser(b, home_bad, viewport={'width': 1400, 'height': 900})
        print('[1. 집의 화면]')
        home.goto(url)
        home.click('#lec-tree [data-doc="보고서.md"]')
        home.wait_for_selector('#lec-view h1')
        home.click('#lec-tree [data-doc="부록.md"]', modifiers=['Control'])
        expect(home, '문서 탭 둘', lambda: home.evaluate(VIEW)[2] == 2, lambda: home.evaluate(VIEW))
        home_was = home.evaluate(VIEW)

        print('[2. 휴대폰에서 보기 전용으로]')
        ctx, phone = browser(b, bad, viewport={'width': 390, 'height': 780}, has_touch=True, is_mobile=True)
        phone.goto(url)
        phone.wait_for_selector('#lec-toolbar')
        r = phone.evaluate("() => { const r = document.querySelector('#lec-btn-remote').getBoundingClientRect(); return [r.left, r.right, r.top, innerWidth]; }")
        check("휴대폰 폭에서도 '원격' 표시가 눌린다", r[1] > r[0] >= 0 and r[1] <= r[3], r)
        phone.tap('#lec-btn-remote')
        phone.locator('#lec-menu button', has_text='보기 전용으로').tap()
        phone.wait_for_selector('#lec-viewbar', timeout=15000)
        expect(phone, '열리자마자 읽을 것이 보인다', lambda: phone.evaluate(TITLE) not in ('', 'Lectern', None), lambda: phone.evaluate(TITLE))

        print('[3. 읽는다]')
        phone.tap('[data-act="list"]')
        phone.tap('#lec-tree [data-doc="보고서.md"]')
        expect(phone, '보고서', lambda: phone.evaluate(TITLE) == '해운 수요 전망')
        phone.tap('#lec-view a:has-text("표 1")')
        expect(phone, '표로 간다', lambda: phone.evaluate("() => { const t = [...document.querySelectorAll('#lec-view table')].find((x) => x.offsetParent).getBoundingClientRect(); return t.top > 0 && t.top < innerHeight; }"))
        phone.go_back()
        expect(phone, '뒤로 — 링크를 누른 자리', lambda: phone.evaluate(TOP) < 100, lambda: phone.evaluate(TOP))
        phone.tap('#lec-view a:has-text("부록의 자료")')
        expect(phone, '부록의 그 절', lambda: phone.evaluate(TITLE) == '부록' and phone.evaluate(SEEN) in ('자료와 방법', '방법의 글.'), lambda: [phone.evaluate(TITLE), phone.evaluate(SEEN)])
        phone.evaluate("() => { document.querySelector('#lec-content').scrollTop += 500; }")
        time.sleep(0.3)
        phone.go_back()
        expect(phone, '보고서로', lambda: phone.evaluate(TITLE) == '해운 수요 전망')
        phone.go_forward()
        expect(phone, '앞으로 — 부록의 읽던 자리', lambda: phone.evaluate(TITLE) == '부록' and phone.evaluate(SEEN).startswith('방법'), lambda: phone.evaluate(SEEN))
        phone.go_back()
        phone.tap('#lec-view .footnote-ref a')
        expect(phone, '각주로', lambda: phone.evaluate(TOP) > 1000, lambda: phone.evaluate(TOP))
        phone.go_back()
        expect(phone, '각주에서 뒤로', lambda: phone.evaluate(TOP) < 100, lambda: phone.evaluate(TOP))

        print('[4. 읽는 동안 고쳐진다]')
        phone.evaluate("() => { const h = [...document.querySelectorAll('#lec-view h2')].find((x) => x.textContent.includes('남은 위험')); h.scrollIntoView(); }")
        phone.evaluate("() => { document.querySelector('#lec-content').scrollTop += 120; }")
        time.sleep(0.3)
        LINE = "() => { const r = [...document.querySelectorAll('#lec-view p')].find((x) => x.textContent.startsWith('위험 3.')).getBoundingClientRect(); return Math.round(r.top); }"
        at = phone.evaluate(LINE)
        (proj / '보고서.md').write_text(REPORT.replace('## 수요가 늘어나는 까닭', '## 수요가 늘어나는 까닭\n\nClaude 가 새로 쓴 문단이다.\n\nClaude 가 새로 쓴 둘째 문단이다.'), encoding='utf-8')
        expect(phone, '새 글이 보인다', lambda: '새로 쓴 둘째 문단' in phone.inner_text('#lec-view'), ms=12000)
        time.sleep(0.4)
        check('읽던 줄은 그 높이 그대로', abs(phone.evaluate(LINE) - at) <= 2, [at, phone.evaluate(LINE)])
        (proj / '보고서.md').write_text(REPORT, encoding='utf-8')
        expect(phone, '도로 줄어도 읽던 줄은 그대로', lambda: '새로 쓴 둘째 문단' not in phone.inner_text('#lec-view') and abs(phone.evaluate(LINE) - at) <= 2, lambda: [at, phone.evaluate(LINE)], ms=12000)

        print('[5. 읽던 문서가 지워진다]')
        phone.tap('[data-act="list"]')
        phone.tap('#lec-tree [data-doc="부록.md"]')
        expect(phone, '부록', lambda: phone.evaluate(TITLE) == '부록')
        (proj / '부록.md').rename(base / '부록.md')
        expect(phone, '없어졌다고 알린다', lambda: '부록' in phone.inner_text('#lec-view') and phone.locator('#lec-view h2:has-text("자료와 방법")').count() == 0, lambda: phone.inner_text('#lec-view')[:200], ms=12000)
        print('  보이는 글:', phone.inner_text('#lec-view')[:200].replace('\n', ' / '))
        phone.tap('[data-act="list"]')
        check('목록에서도 빠졌다', phone.locator('#lec-tree [data-doc="부록.md"]').count() == 0)
        phone.tap('#lec-tree [data-doc="메모.md"]')
        expect(phone, '다른 문서로', lambda: phone.evaluate(TITLE) == '회의 메모')

        print('[6. 다른 프로젝트]')
        home.evaluate(f"async () => {{ await (await import('/static/js/tabs.js')).openFolder({json.dumps(str(other))}); }}")
        expect(home, '집의 화면이 지난 과제를 연다', lambda: home.evaluate(VIEW)[0] == '지난 과제', lambda: home.evaluate(VIEW))
        time.sleep(3)
        check('휴대폰은 읽던 문서 그대로', phone.evaluate(VIEW)[:2] == ['해운 전망', '메모.md'], phone.evaluate(VIEW))
        phone.tap('[data-act="more"]')
        phone.locator('#lec-menu button', has_text='지난 과제').tap()
        expect(phone, '휴대폰도 지난 과제로', lambda: phone.evaluate(VIEW)[0] == '지난 과제', lambda: phone.evaluate(VIEW))
        phone.tap('[data-act="list"]')
        phone.tap('#lec-tree [data-doc="결론.md"]')
        expect(phone, '지난 결론', lambda: phone.evaluate(TITLE) == '지난 결론')
        phone.go_back()
        phone.go_back()
        expect(phone, '뒤로 두 번이면 먼저 보던 프로젝트의 문서', lambda: phone.evaluate(VIEW)[:2] == ['해운 전망', '메모.md'], lambda: phone.evaluate(VIEW))
        phone.go_forward()
        phone.go_forward()
        expect(phone, '앞으로 두 번이면 다시 지난 결론', lambda: phone.evaluate(VIEW)[:2] == ['지난 과제', '결론.md'], lambda: phone.evaluate(VIEW))

        print('[7. 보던 프로젝트가 닫힌다]')
        home.evaluate(f"async () => {{ const t = await import('/static/js/tabs.js'); await t.closeCurrentTab(); }}")
        expect(phone, '휴대폰은 남은 프로젝트로', lambda: phone.evaluate(VIEW)[0] == '해운 전망', lambda: phone.evaluate(VIEW), ms=12000)
        expect(phone, '거기서 읽던 문서로', lambda: phone.evaluate(TITLE) == '회의 메모', lambda: phone.evaluate(TITLE))
        phone.go_back()
        time.sleep(0.5)
        check('닫힌 프로젝트로 뒤로 가도 멈추지 않는다', phone.evaluate(VIEW)[0] == '해운 전망', phone.evaluate(VIEW))
        phone.tap('[data-act="list"]')
        phone.tap('#lec-tree [data-doc="보고서.md"]')
        expect(phone, '그 뒤에도 문서를 고른다', lambda: phone.evaluate(TITLE) == '해운 수요 전망')
        check('집의 문서 탭은 그대로', home.evaluate(VIEW)[2] == home_was[2], [home_was, home.evaluate(VIEW)])

        print('[8. 집 PC 의 Lectern 이 다시 시작된다]')
        phone.evaluate("() => { document.querySelector('#lec-content').scrollTop = 1500; }")
        time.sleep(0.8)
        at = phone.evaluate(SEEN)
        phone.evaluate("() => { window.oldPage = true; }")
        server.terminate()
        server.wait(timeout=10)
        time.sleep(1)
        bad_before = len(bad)
        server, _, _ = serve_remote(proj, config, port=port)
        expect(phone, '저절로 다시 불러와 읽던 문서로', lambda: phone.evaluate(TITLE) == '해운 수요 전망' and not phone.evaluate("() => !!window.oldPage") and abs(phone.evaluate(TOP) - 1500) < 80,
               lambda: [phone.evaluate(TITLE), phone.evaluate(TOP)], ms=20000)
        check('읽던 줄도', phone.evaluate(SEEN) == at, [at, phone.evaluate(SEEN)])
        del bad[bad_before:]   # 옛 토큰의 403 — 다시 불러오게 한 바로 그것

        print('[9. 로그인 시간이 지난다]')
        ctx.route('**/api/**', lambda route: route.abort())
        phone.evaluate("async () => { try { await (await import('/static/js/api.js')).getJSON('/api/state'); } catch { /* 알림을 본다 */ } }")
        expect(phone, '휴대폰에서 할 수 있는 말로', lambda: '새로 고' in phone.inner_text('#lec-toast') and 'F5' not in phone.inner_text('#lec-toast'), lambda: phone.inner_text('#lec-toast'))
        ctx.unroute('**/api/**')
        check('읽던 글은 화면에 남아 있다', '남은 위험' in phone.inner_text('#lec-view'))

        print('[10. 저녁, 호텔의 노트북]')
        lbad = []
        lctx, laptop = browser(b, lbad, viewport={'width': 1366, 'height': 768})
        laptop.goto(url)
        laptop.wait_for_selector('#lec-tree .row')
        check('노트북은 모든 기능으로', laptop.evaluate(SHOWN, '#lec-toolbar') and laptop.url == url, laptop.url)
        phone.goto(url)
        phone.wait_for_selector('#lec-viewbar', timeout=15000)
        expect(phone, '휴대폰은 여전히 보기 전용, 읽던 문서', lambda: phone.evaluate(TITLE) == '해운 수요 전망', lambda: phone.evaluate(TITLE))

        check('막힌 요청·화면 오류 없음 (휴대폰)', not bad, bad[:6])
        b.close()
    texts = {q.name: q.read_text(encoding='utf-8') for q in proj.glob('*.md')}
    check('프로젝트에 새 파일이 생기지 않았다', set(texts) == {'보고서.md', '메모.md'} and not (proj / '.lectern').exists(), list(texts))
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    stop(server, base)
report()
