"""0.129.0 사람 시나리오 — 사업 계획 발표를 템플릿 60개로 짜는 오전 (템플릿 분류·앞에 새 장·장 모양 D247).

1. Ctrl+N 으로 Lectern 슬라이드 '사업 계획' — 갤러리가 '표지·구분' 분류에서 열린다. 왼쪽은 기본 ▾ 아래 분류 12가지와 수. 표지를 고른다.
2. Ctrl+M — 새 장은 둘째 분류(요약·메시지)에서 열린다 (새 문서의 표지는 기억하지 않는다). 왼쪽에서 '차트' 를 눌러 번호로 '차트 둘 나란히'.
3. Ctrl+M 한 번 더 — 지난번 분류(차트)에서 열린다. 찾기 칸에 '간트' — 묶음 · 분류가 함께 나오고 Enter 로 넣는다.
4. 결론을 앞에 두기로 — 둘째 장(차트)에서 Ctrl+Shift+M 으로 '한 문장 결론' 을 그 앞에. 제목이 바로 열려 쓴다.
5. 표지 앞에 '차례' 를 넣어 보다가 (우클릭 '앞에 새 장…' — 맨 앞) Ctrl+Z 로 되돌린다.
6. 차트 장을 우클릭 '템플릿 바꾸기…' — 갤러리는 지금 장과 짜임이 같은 '차트 둘 나란히' 를 고른 채 '차트' 에서 열린다. Esc.
   손으로 짠 장(템플릿에 없는 짜임)은 지난번 분류에서 열린다.
7. 결론 장을 '장 모양…' 으로 장 구분 → 어두운 장도 (둘 다) → 다시 장 구분을 끈다 → 보통. 메뉴에 지금 모양이 강조된다.
   맨 앞 설정의 class 가 이어진 장은 '보통' 으로 못 바꾸고 알린다.
8. 묶음 전체를 둘러본다 — '기본' 을 누르면 분류 제목 사이에 60개, 보이는 칸만 그리고 끝까지 내리면 끝 장도 그린다.
   PageDown 은 묶음 → 분류를 차례로.
9. 결론 장을 '이 장을 템플릿으로 저장…' — 분류 칸에 있는 분류가 목록으로 나온다. '우리 회사' 분류로 저장, 다음 것은 분류 없이.
   갤러리의 '내 템플릿' 이 분류를 펼친다 (우리 회사 1 · 분류 없음 1).
10. F5 로 다시 불러온다 — 지난번 분류의 기억은 이번 실행만이라 새 장은 다시 둘째 분류에서. 갤러리가 그대로 뜬다.
11. 영어 화면 — 분류 'Title and sections', 메뉴 'New slide before…' · 'Slide look…', 'No category'.
12. 원격 모드 — 갤러리의 분류와 앞에 새 장이 그대로 된다."""
import json
import tempfile
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

from harness import access_jwt, check, fails, report, serve, serve_remote, stop, until

base = Path(tempfile.mkdtemp(prefix='lec-scen129-'))
proj = base / '사업 계획'
proj.mkdir(parents=True)
(proj / '메모.md').write_text('# 메모\n\n발표 준비.\n', encoding='utf-8', newline='\n')
INHERIT = proj / '어두운발표.md'
INHERIT.write_text('---\nmarp: true\nclass: invert\n---\n\n# 표지\n\n---\n\n## 둘째\n\n글\n', encoding='utf-8', newline='\n')
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko'}), encoding='utf-8')
server, url, port = serve(proj, config)
others = []
extra = []
DECK = proj / '사업 계획.md'
CATS = ['표지·구분', '요약·메시지', '글', '비교·판단', '숫자·지표', '차트', '표', '흐름·과정', '일정·계획', '구조·분석 틀', '그림·사진', '마무리·부록']
GALLERY = '#lec-gallery-list .lec-tpl'
OPEN = "(path) => import('/static/js/store.js').then(({ emit }) => emit('open', { type: 'doc', path, force: true }))"


def names(page):
    return [x.strip() for x in page.locator('.lec-tpl-name').all_inner_texts()]


def rows(page):
    return [x.strip() for x in page.locator('#lec-gallery-groups li').all_inner_texts()]


def selected_row(page):
    return page.locator('#lec-gallery-groups li.sel').inner_text().strip()


def selected(page):
    return page.locator('.lec-tpl.sel .lec-tpl-name').inner_text().strip()


def number_of(page, name):
    """보이는 목록에서 이름으로 번호를 찾는다"""
    for x in names(page):
        n, _, rest = x.partition(' ')
        if rest.split(' ')[0:len(name.split(' '))] == name.split(' ') or rest.startswith(name):
            return n
    return None


def type_number(page, n):
    for k in n:
        page.keyboard.press(k)


def run():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={'width': 1400, 'height': 900})
        page.on('pageerror', lambda e: extra.append(str(e)[:200]))
        page.goto(url)
        page.wait_for_selector('#lec-tree .row')
        src = lambda: DECK.read_text(encoding='utf-8')
        slide = lambda n: page.locator('#lec-view .lec-slide-wrap').nth(n - 1)
        titles = lambda: page.evaluate("[...document.querySelectorAll('#lec-view .lec-slide')].map((s) => (s.querySelector('h1,h2')?.textContent || '').trim())")
        open_text = lambda: page.evaluate("[...document.querySelectorAll('#lec-view .lec-line-edit')].map((e) => e.textContent)")

        def menu(n, name):
            slide(n).scroll_into_view_if_needed()
            slide(n).click(button='right', position={'x': 60, 'y': 60})
            page.wait_for_timeout(200)
            page.locator('#lec-menu button', has_text=name).first.click()
            page.wait_for_timeout(250)

        def write_title(text):
            page.wait_for_selector('#lec-view .lec-line-edit', timeout=5000)
            page.keyboard.press('Control+a')
            page.keyboard.type(text)
            page.keyboard.press('Enter')
            page.wait_for_timeout(900)
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)

        print('[1. 새 Lectern 슬라이드 — 표지·구분에서 열린다]')
        page.keyboard.press('Control+n')
        page.wait_for_selector('#lec-newdoc:not([hidden])', timeout=4000)
        page.fill('#lec-newdoc-title', '사업 계획')
        page.click('#lec-newdoc-deck')
        page.click('#lec-newdoc-go')
        page.wait_for_selector(GALLERY, timeout=6000)
        r = rows(page)
        check('왼쪽에 기본 ▾ 와 분류 12가지', r[0].startswith('▾') and '기본' in r[0] and [x.rstrip('0123456789').strip() for x in r[1:13]] == CATS, r)
        counts = [int(x.split()[-1]) for x in r[1:13]]
        check('분류 옆의 수 — 모두 60, 분류마다 7 이하', sum(counts) == 60 and max(counts) <= 7, counts)
        check('새 문서는 표지·구분에서', selected_row(page).startswith('표지·구분') and len(names(page)) == counts[0], (selected_row(page), names(page)))
        check('번호는 분류 안에서 1부터, 첫 장이 골라져 있다', names(page)[0].startswith('1 표지') and selected(page).startswith('1 '), names(page))
        until(page, "() => document.querySelectorAll('.lec-tpl-view .lec-slide').length === document.querySelectorAll('#lec-gallery-list .lec-tpl').length", 15000)
        check('분류의 미리보기가 모두 그려진다', page.locator('.lec-tpl-view .lec-slide').count() == counts[0])
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view.lec-deck', timeout=8000)
        check('표지로 만든다', src().startswith('---\nmarp: true\n') and '# 사업 계획' in src() and '<!-- category:' not in src() and '<!-- template:' not in src(), src()[:120])
        page.wait_for_timeout(800)

        print('[2. Ctrl+M — 둘째 분류에서, 차트 분류로 옮겨 고른다]')
        slide(1).locator('h1').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+m')
        page.wait_for_selector(GALLERY, timeout=6000)
        check('새 장은 둘째 분류(요약·메시지)에서 — 표지는 기억하지 않는다', selected_row(page).startswith('요약·메시지'), selected_row(page))
        page.locator('#lec-gallery-groups li', has_text='차트').first.click()
        page.wait_for_timeout(400)
        check('차트 분류가 고른 줄', selected_row(page).startswith('차트') and any('차트 둘 나란히' in x for x in names(page)), (selected_row(page), names(page)))
        n = number_of(page, '차트 둘 나란히')
        type_number(page, n)
        page.keyboard.press('Enter')
        page.wait_for_timeout(1200)
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        check('둘째 장이 차트 둘', page.locator('#lec-view .lec-slide').count() == 2 and src().count('vega-lite') >= 2, src()[-400:])

        print('[3. Ctrl+M — 지난번 분류에서, 찾기로 간트]')
        slide(2).locator('h2').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+m')
        page.wait_for_selector(GALLERY, timeout=6000)
        check('지난번 분류(차트)에서 열린다', selected_row(page).startswith('차트'), selected_row(page))
        page.keyboard.type('간트')
        page.wait_for_timeout(500)
        found = names(page)
        check('찾으면 묶음 · 분류가 함께 나온다', any('간트' in x and '기본 · 일정·계획' in x for x in found), found)
        check('찾는 동안 왼쪽은 고른 줄이 없다', page.locator('#lec-gallery-groups li.sel').count() == 0)
        page.keyboard.press('Enter')
        page.wait_for_timeout(1200)
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        check('셋째 장이 간트', page.locator('#lec-view .lec-slide').count() == 3, titles())
        slide(3).locator('h2').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+m')
        page.wait_for_selector(GALLERY, timeout=6000)
        check('찾아서 고른 것은 지난번 분류를 바꾸지 않는다', selected_row(page).startswith('차트'), selected_row(page))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)

        print('[4. Ctrl+Shift+M — 결론을 차트 장 앞에]')
        before = src()
        slide(2).locator('h2').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+Shift+m')
        page.wait_for_selector(GALLERY, timeout=6000)
        check('앞에 새 장의 갤러리', '앞에 새 장' in page.text_content('#lec-gallery-title'), page.text_content('#lec-gallery-title'))
        page.locator('#lec-gallery-groups li', has_text='요약·메시지').first.click()
        page.wait_for_timeout(300)
        type_number(page, number_of(page, '한 문장 결론'))
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=5000)
        check('새 장은 둘째 자리, 제목이 바로 열린다', page.locator('#lec-view .lec-slide').count() == 4 and len(open_text()) == 1, (titles(), open_text()))
        write_title('올해 매출을 두 배로')
        t = titles()
        check('차트 장 앞에 들어갔다', t[1] == '올해 매출을 두 배로' and len(t) == 4, t)
        check('표지와 머리 설정은 그대로', src().split('\n---\n')[0] == before.split('\n---\n')[0] and src().count('\n---\n') == before.count('\n---\n') + 1)

        print('[5. 맨 앞에 차례 — 되돌린다]')
        before = src()
        menu(1, '앞에 새 장')
        page.wait_for_selector(GALLERY, timeout=6000)
        check('앞에 새 장도 지난번 분류(요약·메시지)에서', selected_row(page).startswith('요약·메시지'), selected_row(page))
        page.locator('#lec-gallery-groups li', has_text='표지·구분').first.click()
        page.wait_for_timeout(300)
        page.locator('#lec-gallery-find').focus()
        type_number(page, number_of(page, '차례'))
        page.keyboard.press('Enter')
        page.wait_for_selector('#lec-view .lec-line-edit', timeout=5000)
        page.keyboard.press('Escape')
        page.wait_for_timeout(500)
        after = src()
        check('맨 앞 설정 바로 뒤에 들어간다', after.startswith('---\nmarp: true\n') and titles()[1] == '사업 계획' and len(titles()) == 5, titles())
        page.keyboard.press('Escape')
        page.keyboard.press('Control+z')
        page.wait_for_timeout(900)
        check('Ctrl+Z 로 되돌린다', src() == before, src()[:200])

        print('[6. 템플릿 바꾸기 — 같은 짜임의 분류에서]')
        menu(3, '템플릿 바꾸기')
        page.wait_for_selector(GALLERY, timeout=6000)
        check('차트 분류에서, 지금 템플릿이 골라진 채', selected_row(page).startswith('차트') and '차트 둘 나란히' in selected(page), (selected_row(page), selected(page)))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        DECK.write_text(src() + '\n---\n\n<!-- layout: sidebar -->\n\n## 손으로 짠 장\n\n::: a\n글\n:::\n\n::: b\n옆\n:::\n', encoding='utf-8', newline='\n')
        until(page, "() => document.querySelectorAll('#lec-view .lec-slide').length === 5", 6000)
        page.wait_for_timeout(500)
        menu(5, '템플릿 바꾸기')
        page.wait_for_selector(GALLERY, timeout=6000)
        check('짜임이 없는 장은 지난번 분류에서 (5 에서 차례를 고른 표지·구분 — 되돌려도 기억은 남는다)', selected_row(page).startswith('표지·구분'), selected_row(page))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        DECK.write_text(src().rsplit('\n---\n', 1)[0] + '\n', encoding='utf-8', newline='\n')
        until(page, "() => document.querySelectorAll('#lec-view .lec-slide').length === 4", 6000)
        page.wait_for_timeout(500)

        print('[7. 장 모양 — 장 구분, 어두운 장, 보통]')
        look = lambda: page.evaluate("[...document.querySelectorAll('#lec-view .lec-slide')][1].className")
        section = lambda: src().split('\n---\n')[2]

        def look_menu(n):
            menu(n, '장 모양')
            page.wait_for_selector('#lec-menu .menu-head', timeout=3000)
            return {x.inner_text().split('\n')[0].strip(): x.get_attribute('aria-current') == 'true' for x in page.locator('#lec-menu button').all()}

        m = look_menu(2)
        check('메뉴에 보통 · 장 구분 · 어두운 장, 지금은 보통', list(m) == ['보통', '장 구분', '어두운 장'] and m['보통'] and not m['장 구분'], m)
        page.locator('#lec-menu button', has_text='장 구분').click()
        page.wait_for_timeout(900)
        check('장 구분 — 그 장에 class 줄 하나', '<!-- _class: lead -->' in section() and 'lead' in look(), section()[:120])
        look_menu(2)
        page.locator('#lec-menu button', has_text='어두운 장').click()
        page.wait_for_timeout(900)
        check('어두운 장도 — 둘을 함께', '<!-- _class: lead invert -->' in section() and 'invert' in look(), section()[:120])
        m = look_menu(2)
        check('메뉴가 둘 다 켜졌다고 보인다', m['장 구분'] and m['어두운 장'] and not m['보통'], m)
        page.locator('#lec-menu button', has_text='장 구분').click()
        page.wait_for_timeout(900)
        check('장 구분만 끈다', '<!-- _class: invert -->' in section(), section()[:120])
        look_menu(2)
        page.locator('#lec-menu button', has_text='보통').click()
        page.wait_for_timeout(900)
        check('보통 — class 줄을 걷는다', '_class' not in section() and 'invert' not in look() and 'lead' not in look(), section()[:120])
        check('다른 장은 그대로 — 표지의 장 구분도', src().count('\n---\n') == 4 and titles()[1] == '올해 매출을 두 배로' and src().split('\n---\n')[1].lstrip().startswith('<!-- _class: lead -->'), titles())
        page.evaluate(OPEN, '어두운발표.md')
        page.wait_for_function("() => document.querySelector('#lec-st-path')?.textContent.includes('어두운발표') && document.querySelectorAll('#lec-view .lec-slide').length === 2", timeout=10000)
        page.wait_for_timeout(500)
        dark = INHERIT.read_text(encoding='utf-8')
        m = look_menu(2)
        check('이어진 class 도 메뉴에 보인다', m['어두운 장'] and not m['보통'], m)
        page.locator('#lec-menu button', has_text='보통').click()
        page.wait_for_timeout(700)
        check("이어진 class 는 '보통' 으로 못 바꾸고 알린다", INHERIT.read_text(encoding='utf-8') == dark and 'class' in (page.text_content('#lec-toast') or ''), page.text_content('#lec-toast'))
        page.evaluate(OPEN, '사업 계획.md')
        page.wait_for_function("() => document.querySelector('#lec-st-path')?.textContent.includes('사업 계획') && document.querySelectorAll('#lec-view .lec-slide').length === 4", timeout=10000)
        page.wait_for_timeout(600)

        print('[8. 묶음 전체 — 분류 제목, 보이는 칸만 그린다]')
        slide(4).locator('h2').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+m')
        page.wait_for_selector(GALLERY, timeout=6000)
        page.locator('#lec-gallery-groups li', has_text='기본').first.click()
        page.wait_for_timeout(1500)
        heads = [x.strip() for x in page.locator('#lec-gallery-list .lec-tpl-cat').all_inner_texts()]
        check('60개와 분류 제목 12', page.locator(GALLERY).count() == 60 and heads == CATS, heads)
        check('번호는 묶음 안의 차례', names(page)[-1].startswith('60 '), names(page)[-1:])
        drawn = page.locator('.lec-tpl-view .lec-slide').count()
        check('보이는 칸만 그린다', 0 < drawn < 60, drawn)
        page.evaluate("document.querySelector('#lec-gallery-list').scrollTop = 1e6")
        until(page, "() => document.querySelector('#lec-gallery-list .lec-tpl:last-of-type .lec-tpl-view .lec-slide')", 15000)
        check('끝까지 내리면 끝 장도 그린다', page.locator('#lec-gallery-list .lec-tpl').last.locator('.lec-tpl-view .lec-slide').count() == 1)
        page.locator('#lec-gallery-find').focus()
        page.keyboard.press('PageDown')
        page.wait_for_timeout(300)
        check('PageDown — 묶음 다음은 첫 분류', selected_row(page).startswith('표지·구분'), selected_row(page))
        page.keyboard.press('PageDown')
        page.wait_for_timeout(300)
        check('PageDown — 다음 분류', selected_row(page).startswith('요약·메시지'), selected_row(page))
        page.keyboard.press('PageUp')
        page.keyboard.press('PageUp')
        page.keyboard.press('PageUp')
        page.wait_for_timeout(300)
        check('PageUp 은 거꾸로 — 분류 · 묶음 · 최근 쓴 것', selected_row(page) == '최근 쓴 것', selected_row(page))
        page.keyboard.press('PageUp')
        page.wait_for_timeout(300)
        check('— 맨 위에서 돌아 맨 아래 줄 (최근 쓴 것을 볼 때는 분류가 접힌다)', selected_row(page) == '▾기본' or selected_row(page) == '▸기본', rows(page))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)

        print('[9. 이 장을 템플릿으로 저장 — 분류와 함께]')
        menu(2, '이 장을 템플릿으로 저장')
        page.wait_for_selector('#lec-tplname-input', state='visible', timeout=3000)
        check('분류 칸이 보인다', page.locator('#lec-tplname-category').is_visible())
        until(page, "() => document.querySelectorAll('#lec-tplname-cats option').length >= 12", 4000)
        opts = page.evaluate("[...document.querySelectorAll('#lec-tplname-cats option')].map((o) => o.value)")
        check('고를 수 있는 분류에 기본의 분류', all(c in opts for c in CATS), opts)
        page.keyboard.type('결론 먼저')
        page.locator('#lec-tplname-category').fill('우리 회사')
        page.locator('#lec-tplname-category').press('Enter')
        page.wait_for_timeout(700)
        saved = config / 'templates' / '내 템플릿.md'
        text = saved.read_text(encoding='utf-8') if saved.exists() else ''
        check('이름과 분류 줄로 저장', '<!-- template: 결론 먼저 -->\n<!-- category: 우리 회사 -->' in text, text[:200])
        menu(3, '이 장을 템플릿으로 저장')
        page.wait_for_selector('#lec-tplname-input', state='visible', timeout=3000)
        check('다시 열면 분류 칸은 비어 있다', page.input_value('#lec-tplname-category') == '')
        page.keyboard.type('차트 둘')
        page.keyboard.press('Enter')
        page.wait_for_timeout(700)
        text = saved.read_text(encoding='utf-8')
        check('분류 없이 저장 — 분류 줄 없음', text.count('<!-- category:') == 1 and '<!-- template: 차트 둘 -->' in text, text[-300:])
        slide(4).locator('h2').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+m')
        page.wait_for_selector(GALLERY, timeout=6000)
        page.locator('#lec-gallery-groups li', has_text='내 템플릿').first.click()
        page.wait_for_timeout(500)
        r = rows(page)
        mine = r[r.index(next(x for x in r if '내 템플릿' in x)):]
        flat = lambda xs: [' '.join(x.split()) for x in xs]  # noqa: E731
        check('내 템플릿이 펼쳐지고 기본은 접힌다', '▸기본' in r and flat(mine[1:]) in (['우리 회사 1', '분류 없음 1'], ['우리 회사1', '분류 없음1']), r)
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)

        print('[10. F5 — 다시 불러온다]')
        page.reload()
        page.wait_for_selector('#lec-view .lec-slide', timeout=20000)
        page.wait_for_timeout(1200)
        slide(4).locator('h2').click()
        page.keyboard.press('Escape')
        page.keyboard.press('Control+m')
        page.wait_for_selector(GALLERY, timeout=6000)
        check('지난번 분류는 이번 실행만 — 다시 둘째 분류', selected_row(page).startswith('요약·메시지'), selected_row(page))
        check('최근 쓴 것은 남는다', rows(page)[0] == '최근 쓴 것', rows(page)[:2])
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)

        print('[11. 영어 화면]')
        cfg_en = base / 'config-en'
        cfg_en.mkdir()
        (cfg_en / 'config.json').write_text(json.dumps({'language': 'en'}), encoding='utf-8')
        (cfg_en / 'templates').mkdir()
        (cfg_en / 'templates' / 'Mine.md').write_text('---\nmarp: true\n---\n\n<!-- template: Plain -->\n<!-- category: Ours -->\n\n## Title\n\n---\n\n<!-- template: Other -->\n\n## Other\n', encoding='utf-8')
        s_en, url_en, _ = serve(proj, cfg_en)
        others.append(s_en)
        pe = b.new_page(viewport={'width': 1300, 'height': 860})
        pe.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pe.goto(url_en)
        pe.wait_for_selector('#lec-tree .row')
        pe.evaluate(OPEN, '사업 계획.md')
        pe.wait_for_selector('#lec-view .lec-slide', timeout=20000)
        pe.wait_for_timeout(800)
        w = pe.locator('#lec-view .lec-slide-wrap').nth(1)
        w.click(button='right', position={'x': 60, 'y': 60})
        pe.wait_for_timeout(200)
        m = pe.locator('#lec-menu').inner_text()
        check("메뉴 'New slide before…' · 'Slide look…'", 'New slide before…' in m and 'Slide look…' in m, m)
        pe.locator('#lec-menu button', has_text='Slide look').click()
        pe.wait_for_timeout(200)
        m = pe.locator('#lec-menu').inner_text()
        check("장 모양도 영어 — 'Normal' · 'Section' · 'Dark slide'", all(x in m for x in ('Look of this slide', 'Normal', 'Section', 'Dark slide')), m)
        pe.keyboard.press('Escape')
        pe.locator('#lec-view .lec-slide-wrap').nth(1).locator('h2').click()
        pe.keyboard.press('Escape')
        pe.keyboard.press('Control+Shift+m')
        pe.wait_for_selector(GALLERY, timeout=6000)
        r = rows(pe)
        check("분류 'Title and sections' … 와 'No category'", any(x.startswith('Title and sections') for x in r) and any('Summary and message' in x for x in r), r)
        pe.locator('#lec-gallery-groups li', has_text='Mine').first.click()
        pe.wait_for_timeout(300)
        r = rows(pe)
        check("사용자 묶음의 분류 없는 장은 'No category'", any(x.startswith('No category') for x in r) and any(x.startswith('Ours') for x in r), r)
        check('PageUp·PageDown 안내도 영어', 'categories' in pe.text_content('#lec-gallery .gallery-keys'))
        pe.keyboard.press('Escape')
        pe.close()

        print('[12. 원격 모드]')
        cfg_r = base / 'config-remote'
        user = 'me@example.com'
        s_r, url_r, _ = serve_remote(proj, cfg_r, {'remote_users': [user], 'remote_roots': [str(base)], 'restore_last': False})
        others.append(s_r)
        ctx = b.new_context(viewport={'width': 1300, 'height': 860}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(user)})
        pr = ctx.new_page()
        pr.on('pageerror', lambda e: extra.append(str(e)[:200]))
        pr.goto(url_r)
        pr.wait_for_selector('#lec-tree .row')
        pr.evaluate(OPEN, '사업 계획.md')
        pr.wait_for_selector('#lec-view .lec-slide', timeout=20000)
        pr.wait_for_timeout(800)
        before = src()
        pr.locator('#lec-view .lec-slide-wrap').nth(0).locator('h1').click()
        pr.keyboard.press('Escape')
        pr.keyboard.press('Control+Shift+m')
        pr.wait_for_selector(GALLERY, timeout=6000)
        check('원격에서도 분류로 열린다', any(x.startswith('표지·구분') for x in rows(pr)) and selected_row(pr).startswith('요약·메시지'), rows(pr)[:4])
        pr.keyboard.press('Enter')
        pr.wait_for_timeout(1500)
        pr.keyboard.press('Escape')
        pr.keyboard.press('Escape')
        check('원격에서도 맨 앞에 새 장', src().count('\n---\n') == before.count('\n---\n') + 1 and src().startswith('---\nmarp: true\n'), src()[:200])
        ctx.close()

        check('화면 오류 없음', not extra, extra[:3])
        b.close()


try:
    run()
except Exception:
    traceback.print_exc()
    fails.append('예외')
finally:
    for s in others:
        try:
            s.terminate()
            s.wait(10)
        except Exception:
            pass
    stop(server, base)
report()
