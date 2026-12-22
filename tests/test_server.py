from __future__ import annotations

import os
import time
from pathlib import Path
from urllib.parse import quote

import pytest

from conftest import write

import app as lectern_app
from lectern import osutil, paths, state as state_module, styles, terminal
from lectern.config import MAX_DOC_TABS, Config
from lectern.scanner import is_code, iter_files
from lectern.server import create_app
from lectern.state import AppState


@pytest.fixture
def state(project):
    st = AppState(Config(), mode='browser')
    st.open(project)
    yield st
    st.close()


@pytest.fixture
def client(state):
    return create_app(state).test_client()


@pytest.fixture
def pid(state):
    """열린 프로젝트(탭)의 id"""
    return state.active


@pytest.fixture
def other(tmp_path):
    """두 번째 프로젝트 (탭 두 개)"""
    root = tmp_path / 'other'
    write(root / 'README.md', '# 다른 프로젝트\n')
    write(root / 'notes' / 'a.md', '# 메모\n')
    return root.resolve()


def test_index_injects_mode(client):
    html = client.get('/').get_data(as_text=True)
    assert '<meta name="lec-mode" content="browser">' in html
    assert '{{MODE}}' not in html


def test_state_without_folder():
    st = AppState(Config(), mode='browser')
    c = create_app(st).test_client()
    info = c.get('/api/state').get_json()
    assert info['projects'] == [] and info['active'] is None and info['max_tabs'] == 10
    assert c.get('/api/tree').status_code == 404
    assert c.get('/api/tree?p=nope').status_code == 404


def test_samples_and_writing_guide():
    """예제 프로젝트와 AI 용 작성 안내 (D57): 경로를 알려 주고, 예제를 탭으로 열 수 있다. 예제에는 점검용 함정(숨김·제외 폴더)이 없다"""
    st = AppState(Config(), mode='browser')
    c = create_app(st).test_client()
    info = c.get('/api/state').get_json()
    samples, guide = Path(info['samples']), Path(info['writing_guide'])
    assert samples.is_dir() and (samples / 'README.md').is_file() and (samples / 'CLAUDE.md').is_file()
    assert guide.name in ('writing.md', 'writing.en.md') and guide.is_file()
    assert (guide.parent / 'writing.md').is_file() and (guide.parent / 'writing.en.md').is_file()
    style = Path(info['writing_style'])   # 글쓰기 스타일 (D132 — 설정 창의 요청 글이 이 경로를 준다)
    assert style.name in ('research-writing.md', 'research-writing.en.md') and style.is_file()
    for key, stem in (('review_guide', 'review'), ('voice_guide', 'voice')):   # 다듬기 점검·내 문체 안내 (D148 — 문서 우클릭·설정 창의 요청 글)
        assert Path(info[key]).name in (f'{stem}.md', f'{stem}.en.md') and Path(info[key]).is_file()
    opened =c.post('/api/open', json={'path': info['samples']}).get_json()
    tree = c.get(f"/api/tree?p={opened['opened']}").get_json()['tree']
    names = {n['name'] for n in tree}
    assert {'guide', 'research', 'plans', 'reports', 'README.md', 'CLAUDE.md'} <= names
    assert not any(p.name.startswith('.') or p.name in ('node_modules', '__pycache__') for p in samples.rglob('*'))
    st.close()


def test_state_and_tree(client, project, pid):
    st = client.get('/api/state').get_json()
    assert st['active'] == pid and len(st['projects']) == 1
    p = st['projects'][0]
    assert p['id'] == pid and p['root'] == str(project) and p['name'] == 'proj' and p['seq'] >= 1
    assert st['config_error'] is None and st['notices'] == []
    tree = client.get(f'/api/tree?p={pid}').get_json()['tree']
    names = [n['name'] for n in tree]
    assert names == ['docs', 'CLAUDE.md', 'README.md']


def test_open_rejects_non_folder(client, project):
    r = client.post('/api/open', json={'path': str(project / 'README.md')})
    assert r.status_code == 400 and 'error' in r.get_json()
    assert client.post('/api/open', json={}).status_code == 400


def test_overview(client, pid):
    root = client.get(f'/api/overview?p={pid}').get_json()
    assert root['total'] == 5 and [d['name'] for d in root['dirs']] == ['docs']
    readme = next(f for f in root['files'] if f['name'] == 'README.md')
    assert readme['title'] == '프로젝트' and readme['summary'] == '설명 문단입니다.'
    assert len(root['recent']) == 5
    docs = client.get(f'/api/overview?p={pid}&path=docs').get_json()
    assert docs['name'] == 'docs' and docs['dirs'][0]['count'] == 1
    sub = client.get(f'/api/overview?p={pid}&path=docs/sub').get_json()
    assert sub['files'][0]['summary'] == 'frontmatter 설명'
    assert client.get(f'/api/overview?p={pid}&path=.claude').status_code == 404
    assert client.get(f'/api/overview?p={pid}&path=../').status_code == 404
    assert client.get('/api/overview?path=docs').status_code == 404   # 프로젝트 id 없이는


def test_overview_path_is_normalized(client, pid):
    d = client.get(f'/api/overview?p={pid}&path=docs/../docs').get_json()
    assert d['path'] == 'docs' and d['files'][0]['path'].startswith('docs/') and d['dirs'][0]['path'] == 'docs/sub'
    assert client.get(f'/api/overview?p={pid}&path=docs/sub/../..').get_json()['path'] == ''


def test_doc_serves_markdown_and_assets(client, pid):
    r = client.get(f'/doc/{pid}/README.md')
    assert r.status_code == 200 and r.mimetype == 'text/markdown'
    assert r.get_data(as_text=True).startswith('# 프로젝트')
    assert r.headers['Cache-Control'] == 'no-cache'
    svg = fetch(client, f'/doc/{pid}/docs/img.svg')
    assert svg.status_code == 200
    # 주소로 직접 열어도 앱 출처에서 스크립트가 돌지 않게
    assert svg.headers['Content-Security-Policy'] == 'sandbox' and svg.headers['X-Content-Type-Options'] == 'nosniff'
    assert client.get(f'/doc/{pid}/' + quote('docs/10-a.md')).status_code == 200


@pytest.mark.parametrize('bad', ['.hidden.md', '.claude/notes.md', '../x.md', 'docs/../../x.md', 'nope.md', 'docs', '%5C%5Cevil.example%5Cshare%5Cx.png'])
def test_doc_blocks_hidden_outside_missing(client, pid, bad):
    assert client.get(f'/doc/{pid}/{bad}').status_code == 404


def test_doc_needs_open_project(client, pid):
    assert client.get('/doc/README.md').status_code == 404              # 프로젝트 id 없는 옛 주소
    assert client.get('/doc/deadbeef/README.md').status_code == 404     # 열려 있지 않은 프로젝트


def test_fixed_types_win_over_windows_registry(state, pid, monkeypatch):
    import mimetypes

    # 레지스트리에 .js·.css·.svg 가 text/plain 으로 잡힌 Windows PC 흉내 (read_windows_registry 가 하는 일과 같음)
    db = mimetypes.MimeTypes()
    for ext in ('.js', '.css', '.svg'):
        db.add_type('text/plain', ext)
    monkeypatch.setattr(mimetypes, '_db', db)   # 테스트가 끝나면 원래 db 로 돌아간다
    c = create_app(state).test_client()
    assert fetch(c, '/static/js/main.js').mimetype == 'text/javascript'
    assert fetch(c, '/static/css/app.css').mimetype == 'text/css'
    assert fetch(c, f'/doc/{pid}/docs/img.svg').mimetype == 'image/svg+xml'


def test_manual_is_served(state):
    # 사용설명서(F1, D45)는 앱 UI 처럼 /static 에서 — 창 모드에서도 토큰 없이 (help.js 의 fetch 는 X-Token 을 붙이지 않는다).
    # 문서 트리(D182): 차례 index.json 과 한글 이름의 문서들
    state.token = 'secret'
    c = create_app(state).test_client()
    r = c.get('/static/help/manual/index.json')
    assert r.status_code == 200
    keys = next(d['file'] for d in r.get_json()['docs'] if d['file'].startswith('10.1-'))
    r = c.get('/static/help/manual/' + quote(keys))
    text = r.get_data(as_text=True)
    assert r.status_code == 200 and text.startswith('# 단축키')
    assert '<!-- 단축키 표 -->' in text   # help.js 가 이 자리에 단축키 표(SHORTCUTS)를 넣는다
    assert c.get('/static/help/manual/index.en.json').status_code == 200


def test_token_required_when_set(state, pid):
    state.token = 'secret'
    c = create_app(state).test_client()
    assert c.get('/api/state').status_code == 403
    assert c.get('/api/state', headers={'X-Token': 'secret'}).status_code == 200
    assert c.get(f'/doc/{pid}/README.md').status_code == 200   # 문서·이미지는 토큰 없이
    assert c.get('/').status_code == 200


def test_rejects_foreign_host_header(state, pid):
    c = create_app(state).test_client()
    assert c.get(f'/doc/{pid}/README.md', headers={'Host': 'evil.example:8765'}).status_code == 403
    assert c.get(f'/doc/{pid}/README.md', headers={'Host': '127.0.0.1:8765'}).status_code == 200
    assert c.get(f'/doc/{pid}/README.md', headers={'Host': 'localhost'}).status_code == 200


def test_state_reports_config_error(tmp_path):
    path = tmp_path / 'config.json'
    path.write_text('{ "theme": "dark", }', encoding='utf-8')
    c = create_app(AppState(Config(path), mode='browser')).test_client()
    assert '설정 파일을 읽지 못해' in c.get('/api/state').get_json()['config_error']


def fetch(client, url: str, **kw):
    """파일을 그대로 보내는 응답(send_file)은 닫아 둔다 (닫지 않으면 ResourceWarning)"""
    r = client.get(url, **kw)
    r.close()
    return r


def csp_of(client) -> dict[str, str]:
    header = client.get('/').headers['Content-Security-Policy']
    return dict(d.strip().split(' ', 1) for d in header.split(';'))


def test_index_csp_follows_external_images(client):
    assert client.get('/').headers['Referrer-Policy'] == 'no-referrer'
    csp = csp_of(client)
    # 스크립트는 앱 파일만 — 문서에 끼어든 인라인 스크립트가 터미널 API 에 닿지 않게 (D38). pywebview 때문에 eval 은 둔다 (D14)
    assert csp['script-src'] == "'self' 'unsafe-eval'" and 'default-src' not in csp
    assert 'https:' in csp['img-src'] and csp['connect-src'] == "'self'"
    assert csp['style-src'] == "'self' 'unsafe-inline'"   # 내 스타일이 인터넷의 css 를 @import 하지 못하게 (D53)
    client.post('/api/config', json={'external_images': False})
    assert 'http' not in csp_of(client)['img-src']


def test_external_images_default_on_and_client_can_toggle(client):
    assert client.get('/api/config').get_json()['external_images'] is True
    assert client.post('/api/config', json={'external_images': False}).get_json()['external_images'] is False


def test_config_only_client_keys(client, project):
    r = client.post('/api/config', json={'theme': 'report', 'editor': 'evil.exe', 'exclude_dirs': ['x'],
                                         'recent': ['C:\\elsewhere'], 'tabs': ['C:\\elsewhere']})
    data = r.get_json()
    assert data['theme'] == 'report'
    assert data['editor'] is None and data['exclude_dirs'] == []
    assert data['recent'] == [str(project)]          # 최근 폴더·탭은 폴더를 열 때 서버만 기록한다
    assert data['tabs'] == [str(project)]
    assert client.post('/api/config', json=['x']).status_code == 400


def test_open_records_recent_and_tabs(client, project):
    cfg = client.get('/api/config').get_json()
    assert cfg['recent'][0] == str(project) and cfg['last_folder'] == str(project)
    assert cfg['tabs'] == [str(project)] and cfg['active_tab'] == 0


def test_recent_follows_picked_tab(client, state, project, other, pid, tmp_path):
    """최근에 쓴 프로젝트 (D223): 탭을 고르면 그 폴더가 맨 앞 — 연 때만 적으면 열어 둔 채 쓰는 프로젝트가 처음 연 자리에 머문다.
    /api/recent 는 이 PC 의 드라이브에서 없어진 폴더를 빼고(설정에는 남김), 네트워크 경로는 있는지 묻지 않는다"""
    second = client.post('/api/open', json={'path': str(other)}).get_json()['opened']
    recent = lambda: client.get('/api/recent').get_json()['recent']
    assert recent()[:2] == [str(other), str(project)]
    client.post('/api/activate', json={'p': pid})
    assert recent()[:2] == [str(project), str(other)]
    client.post('/api/activate', json={'p': pid})         # 이미 고른 탭 — 차례 그대로, 설정도 쓰지 않는다
    assert recent()[:2] == [str(project), str(other)]
    client.post('/api/activate', json={'p': second})
    assert recent()[:2] == [str(other), str(project)]
    client.post('/api/close', json={'p': second})         # 고른 탭을 닫으면 옆 탭으로 — 그 프로젝트가 맨 앞
    assert recent()[:2] == [str(project), str(other)]
    second = client.post('/api/open', json={'path': str(other)}).get_json()['opened']
    gone = tmp_path / '지운 폴더'
    gone.mkdir()
    state.config.add_recent(str(gone))
    state.config.add_recent(r'\\server-that-does-not-exist\share\proj')
    gone.rmdir()
    assert recent()[:3] == [r'\\server-that-does-not-exist\share\proj', str(other), str(project)]
    assert str(gone) in state.config.get('recent')     # 설정에는 남는다 — 드라이브를 다시 꽂으면 다시 보인다
    for i in range(25):
        state.config.add_recent(str(tmp_path / f'p{i}'))
    assert len(state.config.get('recent')) == 20


def test_gone_local_never_touches_network_paths(monkeypatch):
    touched = []
    monkeypatch.setattr(paths.os.path, 'isdir', lambda p: touched.append(p) or False)
    assert paths.gone_local(r'\\srv\share\x') is False and paths.gone_local('//srv/share/x') is False
    assert touched == []
    assert paths.gone_local('') is False


def test_tabs_open_activate_close(client, state, project, other, pid):
    r = client.post('/api/open', json={'path': str(other)}).get_json()
    second = r['opened']
    assert second != pid and r['active'] == second
    assert [p['root'] for p in r['projects']] == [str(project), str(other)]
    assert client.get('/api/config').get_json()['tabs'] == [str(project), str(other)]
    # 이미 열린 폴더는 새 탭을 만들지 않고 그 탭을 고른다 (같은 폴더를 다른 표기로 열어도)
    again = client.post('/api/open', json={'path': str(project / 'docs' / '..')}).get_json()
    assert again['opened'] == pid and again['active'] == pid and len(again['projects']) == 2
    assert client.get('/api/config').get_json()['active_tab'] == 0
    assert client.post('/api/activate', json={'p': second}).get_json() == {'ok': True}
    assert state.active == second and client.get('/api/config').get_json()['active_tab'] == 1
    assert client.post('/api/activate', json={'p': 'nope'}).status_code == 404
    # 선택된 탭을 닫으면 그 오른쪽, 없으면 왼쪽 탭이 선택된다. 닫힌 탭의 문서·트리는 더 열리지 않는다
    seq = state.tabs_seq
    closed = client.post('/api/close', json={'p': second}).get_json()
    assert [p['id'] for p in closed['projects']] == [pid] and closed['active'] == pid and closed['tabs_seq'] == seq + 1
    assert client.get(f'/doc/{second}/README.md').status_code == 404
    assert client.get(f'/api/tree?p={second}').status_code == 404
    assert client.get('/api/config').get_json()['tabs'] == [str(project)]
    assert client.post('/api/close', json={'p': second}).status_code == 200   # 이미 닫힌 탭은 그대로
    assert client.post('/api/close', json={}).status_code == 400
    client.post('/api/close', json={'p': pid})
    assert client.get('/api/state').get_json()['active'] is None


def test_tab_move(client, state, project, other, tmp_path, pid):
    # 끌어 옮긴 프로젝트 탭 (D163): 차례가 바뀌고 다음 실행의 탭 목록·고른 탭 순번도 그 차례로. 끝을 넘는 자리는 끝으로
    write(tmp_path / 'third' / 'x.md')
    b = client.post('/api/open', json={'path': str(other)}).get_json()['opened']
    c = client.post('/api/open', json={'path': str(tmp_path / 'third')}).get_json()['opened']
    client.post('/api/activate', json={'p': c})
    seq = state.tabs_seq
    r = client.post('/api/tab-move', json={'p': c, 'to': 0}).get_json()
    assert [x['id'] for x in r['projects']] == [c, pid, b] and r['active'] == c and r['tabs_seq'] == seq + 1
    cfg = client.get('/api/config').get_json()
    assert cfg['tabs'] == [str(tmp_path / 'third'), str(project), str(other)] and cfg['active_tab'] == 0
    r = client.post('/api/tab-move', json={'p': c, 'to': 99}).get_json()
    assert [x['id'] for x in r['projects']] == [pid, b, c] and client.get('/api/config').get_json()['active_tab'] == 2
    assert client.post('/api/tab-move', json={'p': c, 'to': 2}).get_json()['tabs_seq'] == r['tabs_seq']   # 제자리면 그대로
    assert client.post('/api/tab-move', json={'p': 'nope', 'to': 0}).status_code == 404
    assert client.post('/api/tab-move', json={'p': c, 'to': '1'}).status_code == 400
    assert client.post('/api/tab-move', json={'p': c, 'to': True}).status_code == 400


def test_too_many_tabs(client, tmp_path, monkeypatch):
    monkeypatch.setattr(state_module, 'MAX_TABS', 2)
    write(tmp_path / 'b' / 'x.md')
    write(tmp_path / 'c' / 'x.md')
    assert client.post('/api/open', json={'path': str(tmp_path / 'b')}).status_code == 200
    r = client.post('/api/open', json={'path': str(tmp_path / 'c')})
    assert r.status_code == 400 and '2개까지' in r.get_json()['error']


def test_projects_stay_apart(client, state, pid, other):
    second = client.post('/api/open', json={'path': str(other)}).get_json()['opened']
    assert client.get(f'/doc/{second}/README.md').get_data(as_text=True).startswith('# 다른 프로젝트')
    assert client.get(f'/doc/{pid}/README.md').get_data(as_text=True).startswith('# 프로젝트')
    assert client.get(f'/doc/{pid}/notes/a.md').status_code == 404
    # 한 프로젝트의 문서가 상대경로로 다른 탭 프로젝트의 파일을 부르지 못한다
    assert client.get(f'/doc/{pid}/../{second}/README.md').status_code == 404
    assert client.get(f'/doc/{pid}/%2E%2E/{second}/README.md').status_code == 404
    tree = client.get(f'/api/tree?p={second}').get_json()
    assert tree['root'] == str(other) and [n['name'] for n in tree['tree']] == ['notes', 'README.md']
    assert client.post('/api/exists', json={'p': second, 'paths': ['README.md', 'docs/10-a.md']}).get_json()['found'] == {'README.md': 'README.md'}


def test_changes_endpoint(client, state, pid, other):
    seq = client.get('/api/state').get_json()['projects'][0]['seq']
    state.get(pid).log.push('README.md')
    second = state.open(other)
    r = client.get(f'/api/changes?since={pid}:{seq},{second.id}:0,nope:1,{pid}x:2,bad').get_json()
    assert set(r['projects']) == {pid, second.id} and r['tabs_seq'] == state.tabs_seq
    assert r['projects'][pid]['paths'] == ['README.md'] and r['projects'][pid]['seq'] == seq + 1
    assert r['projects'][second.id]['structure'] is True   # 처음 열 때 트리를 그리라는 기록
    assert client.get('/api/changes').get_json() == {'tabs_seq': state.tabs_seq, 'projects': {}, 'config': state.config.rev}   # config: 설정의 판 번호 (D159)


def test_reveal(client, monkeypatch, pid, project):
    calls = []
    monkeypatch.setattr(osutil, 'reveal', lambda p: calls.append(p))
    assert client.post('/api/reveal', json={'p': pid, 'path': 'README.md'}).get_json() == {'action': 'reveal'}
    assert client.post('/api/reveal', json={'p': pid, 'path': ''}).status_code == 200   # 탭 우클릭: 프로젝트 폴더
    assert [c.name for c in calls] == ['README.md', 'proj'] and calls[1] == project
    assert client.post('/api/reveal', json={'p': pid, 'path': '../x'}).status_code == 404
    assert client.post('/api/reveal', json={'p': pid}).status_code == 400
    assert client.post('/api/reveal', json={'path': 'README.md'}).status_code == 404


def test_api_errors_are_json(client):
    r = client.get('/api/open')          # 잘못된 메서드
    assert r.status_code == 405 and 'error' in r.get_json()


def test_open_external(client, monkeypatch, pid):
    calls = []
    monkeypatch.setattr(osutil, 'open_path', lambda p, line, editor, prefer=False: calls.append((p.name, line)) or 'editor')
    r = client.post('/api/open-external', json={'p': pid, 'path': 'src/app.py', 'line': 3})
    assert r.get_json() == {'action': 'editor'} and calls == [('app.py', 3)]
    assert client.post('/api/open-external', json={'p': pid, 'path': '../x'}).status_code == 404
    assert client.post('/api/open-external', json={'p': pid, 'path': '.claude/notes.md'}).status_code == 404


def test_search_endpoint(client, pid):
    r = client.get(f'/api/search?p={pid}&q=' + quote('설명 문단')).get_json()
    assert [x['path'] for x in r['results']] == ['README.md'] and r['results'][0]['hits'][0]['line'] == 3
    assert client.get(f'/api/search?p={pid}&q=' + quote('숨김')).get_json()['results'] == []   # 숨김 문서는 찾지 않는다
    assert client.get(f'/api/search?p={pid}&q=' + 'x' * 201).status_code == 400


def test_requests_wait_through_the_swap_moment(client, project, pid):
    """저장이 파일을 바꿔 끼우는 순간(ReplaceFileW — 원래 이름이 잠깐 빔)에 들어온 문서 읽기·원문·위치 기억·저장이 404 를 받지 않는다.
    경로 검사가 없는 파일을 숨김으로 보던 것 (2026-11-08 시나리오 시험에서 찾음)"""
    import threading
    doc = project / 'docs' / '10-a.md'
    gone = doc.with_name('.lectern-gap.tmp')

    def gap(call):
        doc.replace(gone)
        timer = threading.Timer(0.05, lambda: gone.replace(doc))
        timer.start()
        try:
            return call()
        finally:
            timer.join()

    r = gap(lambda: client.get(f'/doc/{pid}/docs/10-a.md'))
    assert r.status_code == 200 and '# 열' in r.get_data(as_text=True)
    r = gap(lambda: client.get('/api/source', query_string={'p': pid, 'path': 'docs/10-a.md'}))
    assert r.status_code == 200
    h = r.get_json()['hash']
    assert gap(lambda: client.post('/api/position', json={'p': pid, 'path': 'docs/10-a.md', 'scroll': 3})).status_code == 200
    r = gap(lambda: client.post('/api/save', json={'p': pid, 'path': 'docs/10-a.md', 'text': '# 열\n\n더\n', 'hash': h}))
    assert r.status_code == 200 and doc.read_text(encoding='utf-8') == '# 열\n\n더\n'
    # 정말 없는 파일은 그대로 404 — 만들지 않는다
    assert client.get(f'/doc/{pid}/docs/없음.md').status_code == 404
    assert client.get('/api/source', query_string={'p': pid, 'path': 'docs/없음.md'}).status_code == 404
    assert client.post('/api/save', json={'p': pid, 'path': 'docs/없음.md', 'text': 'x', 'hash': h}).status_code == 404
    assert not (project / 'docs' / '없음.md').exists()


def test_position_is_remembered(client, project, pid):
    post = lambda body: client.post('/api/position', json={'p': pid} | body)   # noqa: E731
    assert post({'path': 'docs/10-a.md', 'scroll': 420}).get_json() == {'ok': True}
    pos = client.get('/api/state').get_json()['projects'][0]['position']
    assert pos == {'doc': 'docs/10-a.md', 'scroll': {'docs/10-a.md': 420}, 'docs': ['docs/10-a.md']}
    assert post({'path': '../x.md', 'scroll': 1}).status_code == 404
    bad = [{'path': 'docs', 'scroll': 1}, {'path': 'README.md', 'scroll': -1}, {'path': 'README.md', 'scroll': '1'},
           {'panes': [{'path': 'README.md', 'scroll': 5}], 'active': 0}]   # 창을 나누던 때(v0.6)의 형식
    assert [post(b).status_code for b in bad] == [400] * len(bad)
    assert client.post('/api/position', json={'path': 'README.md', 'scroll': 1}).status_code == 404   # 프로젝트 id 없이는
    # 문서 탭 (D64·D67): 열어 둔 문서들을 탭 차례로 — 없어진 문서·밖·숨김은 빼고, 20개까지
    assert post({'path': 'README.md', 'scroll': 7, 'docs': ['docs/10-a.md', 'README.md', 'gone.md', '../x.md', '.claude/notes.md']}).status_code == 200
    pos = client.get('/api/state').get_json()['projects'][0]['position']
    assert pos['doc'] == 'README.md' and pos['docs'] == ['docs/10-a.md', 'README.md']
    assert post({'path': 'README.md', 'scroll': 7, 'docs': ['README.md'] * MAX_DOC_TABS}).status_code == 200
    assert post({'path': 'README.md', 'scroll': 7, 'docs': ['README.md'] * (MAX_DOC_TABS + 1)}).status_code == 400
    assert post({'path': 'README.md', 'scroll': 7, 'docs': 'README.md'}).status_code == 400
    post({'path': 'docs/10-a.md', 'scroll': 1})   # docs 없이 — 그 문서 하나
    assert client.get('/api/state').get_json()['projects'][0]['position']['docs'] == ['docs/10-a.md']
    # 문서 탭을 모두 닫아 폴더 개요만 남음 (D133): 마지막 문서와 문서 탭 목록을 비우고, 문서별 스크롤 위치는 둔다
    post({'path': 'README.md', 'scroll': 9, 'docs': ['docs/10-a.md', 'README.md']})
    assert post({'path': '', 'docs': ['README.md']}).status_code == 400
    assert post({'path': '', 'docs': []}).get_json() == {'ok': True}
    pos = client.get('/api/state').get_json()['projects'][0]['position']
    assert pos['doc'] is None and pos['docs'] == [] and pos['scroll']['README.md'] == 9
    post({'path': 'docs/10-a.md', 'scroll': 1})
    client.post('/api/config', json={'restore_last': False})
    post({'path': 'README.md', 'scroll': 5})
    assert client.get('/api/state').get_json()['projects'][0]['position']['doc'] == 'docs/10-a.md'   # 꺼 두면 기록하지 않음


def test_open_config(client, state, monkeypatch):
    calls = []
    monkeypatch.setattr(osutil, 'open_path', lambda p, line, editor: calls.append(p) or 'editor')
    r = client.post('/api/open-config', json={}).get_json()
    assert r['action'] == 'editor' and calls == [state.config.path] and state.config.path.exists()


@pytest.mark.parametrize('route', ['/api/open-config', '/api/open', '/api/close', '/api/activate', '/api/tab-move', '/api/config',
                                   '/api/position', '/api/open-external', '/api/reveal', '/api/exists'])
def test_post_requires_json(client, monkeypatch, pid, route):
    # 브라우저 모드(토큰 없음)에서 다른 사이트의 폼이 사전 확인(preflight) 없이 POST 하지 못하게 — JSON 본문만 받는다
    calls = []
    monkeypatch.setattr(osutil, 'open_path', lambda *a: calls.append(a) or 'editor')
    monkeypatch.setattr(osutil, 'reveal', lambda *a: calls.append(a))
    r = client.post(route, data={'p': pid, 'path': 'README.md'})
    assert r.status_code == 415 and 'error' in r.get_json()
    assert client.post(route, data=f'{{"p": "{pid}", "path": "README.md"}}', content_type='text/plain').status_code == 415
    assert calls == [] and client.get('/api/state').get_json()['active'] == pid


def test_html_doc_policy(client, project, pid):
    write(project / 'docs' / 'r.html', '<title>보고서</title><p>본문</p>')
    r = fetch(client, f'/doc/{pid}/docs/r.html')
    csp = r.headers['Content-Security-Policy']
    assert r.headers['Content-Type'] == 'text/html; charset=utf-8'
    # 같은 출처(앱이 목차·찾기·링크를 다룸)지만 스크립트·연결·폼은 막고, 인터넷 그림은 설정을 따른다
    assert csp.startswith('sandbox allow-same-origin allow-modals;') and "default-src 'none'" in csp and 'https:' in csp
    assert 'allow-scripts' not in csp and 'script-src' not in csp
    assert r.headers['Referrer-Policy'] == 'no-referrer'   # 문서 속 인터넷 그림이 앱 주소를 보내지 않게
    client.post('/api/config', json={'external_images': False})
    assert 'https:' not in fetch(client, f'/doc/{pid}/docs/r.html').headers['Content-Security-Policy']
    assert fetch(client, f'/doc/{pid}/docs/img.svg').headers['Content-Security-Policy'] == 'sandbox'
    assert csp_of(client)['frame-src'] == "'self'"
    tree = client.get(f'/api/tree?p={pid}').get_json()['tree']
    docs = next(n for n in tree if n['name'] == 'docs')
    assert {'path': 'docs/r.html', 'kind': 'html', 'title': '보고서'}.items() <= next(
        c for c in docs['children'] if c['name'] == 'r.html').items()


def test_exists_for_path_links(client, pid):
    r = client.post('/api/exists', json={'p': pid, 'paths': ['src/app.py', '../src/app.py', 'docs/10-a.md', 'nope.py',
                                                             '.hidden.md', '../../x.py', 'docs'], 'base': 'docs'}).get_json()
    # 프로젝트 기준, 그다음 문서 폴더 기준. 숨김·밖·폴더는 없는 것으로
    assert r['found'] == {'src/app.py': 'src/app.py', '../src/app.py': 'src/app.py', 'docs/10-a.md': 'docs/10-a.md'}
    # dirs: 폴더도 (끝에 /) — 모아 보기의 깨진 링크 (D62). 숨김·밖은 여전히 없는 것
    r = client.post('/api/exists', json={'p': pid, 'paths': ['src', 'docs/', 'src/app.py', '.hidden.md', '..', 'nope'], 'dirs': True}).get_json()
    assert r['found'] == {'src': 'src/', 'docs/': 'docs/', 'src/app.py': 'src/app.py'}
    assert client.post('/api/exists', json={'p': pid, 'paths': 'x'}).status_code == 400


def test_tree_scan_is_reused_until_something_changes(client, state, project, pid):
    state.close()   # 감시를 멈춰 변경 기록(seq)을 이 테스트가 정한다 (프로젝트를 만들며 쓴 파일의 늦은 알림이 끼어들지 않게)
    proj = state.get(pid)
    first = proj.scan()
    assert proj.scan() is first                        # 변경 기록이 그대로면 다시 훑지 않는다
    write(project / 'docs' / 'new.md', '# 새 문서\n')
    assert proj.scan() is first                        # 감시가 알리기 전에는 그대로
    proj.log.push('docs/new.md', True)
    second = proj.scan()
    assert second is not first and 'docs/new.md' in {n['path'] for n in iter_files(second)}
    assert proj.scan(fresh=True) is not second         # F5 는 늘 새로
    paths = {n['path'] for n in iter_files(client.get(f'/api/tree?p={pid}&fresh=1').get_json()['tree'])}
    assert 'docs/new.md' in paths


def test_startup_restores_tabs(project, other, tmp_path):
    cfg = Config()
    cfg.set_tabs([str(project), str(tmp_path / 'gone'), str(other)], 2)
    st = AppState(cfg, mode='browser')
    try:
        lectern_app.open_initial(st, None)
        # 없어진 폴더는 건너뛰고, 선택돼 있던 탭(순번 2 = other)을 고른다
        assert [p.root for p in st.projects.values()] == [project, other] and st.active_project.root == other
        assert cfg.get('recent') == [str(other)]          # 되살린 탭 가운데 고른 것만 최근에 쓴 차례의 맨 앞으로 (D223)
        lectern_app.open_folder(st, str(project))         # 이미 열린 폴더를 인자로 주면 그 탭을 고른다
        assert len(st.projects) == 2 and st.active_project.root == project
        lectern_app.open_folder(st, str(tmp_path / 'gone'))
        info = st.info()
        assert len(info['projects']) == 2 and '열 수 없습니다' in info['notices'][-1]['text']   # 창에 알린다
    finally:
        st.close()


def test_startup_reads_old_last_folder(project):
    cfg = Config()
    cfg.add_recent(str(project))       # 탭이 생기기 전(v0.6 이하)의 설정: last_folder 만 있음
    st = AppState(cfg, mode='browser')
    try:
        lectern_app.open_initial(st, None)
        assert st.active_project.root == project
    finally:
        st.close()


def test_others_endpoint(client, state, project, pid):
    write(project / 'data' / 'b.csv', 'x')
    state.get(pid).log.push(None, others=True)          # 감시가 알린 것처럼 (테스트가 기다리지 않게)
    r = client.get(f'/api/others?p={pid}').get_json()
    files = {n['path']: n for n in iter_files(r['tree'])}
    assert set(files) == {'data/b.csv', 'docs/img.svg', 'empty/note.txt', 'src/app.py'} and r['count'] == 4
    assert r['truncated'] is False and r['limit'] == 5000 and files['data/b.csv']['open'] == 'default'
    assert client.get('/api/others').status_code == 404


def test_others_dir_endpoint(client, state, project, pid):
    # 제외 폴더 안을 한 단계씩 (D49) — 자료 목록에서 펼칠 때
    write(project / 'node_modules' / 'lib' / 'sub' / 'a.js', 'x')
    r = client.get(f'/api/others/dir?p={pid}&path=node_modules').get_json()
    assert r['path'] == 'node_modules' and [n['name'] for n in r['nodes']] == ['lib'] and r['nodes'][0]['children'] is None
    assert r['truncated'] is False and r['limit'] == 5000
    r = client.get(f'/api/others/dir?p={pid}&path=node_modules/lib').get_json()
    assert [n['name'] for n in r['nodes']] == ['sub', 'README.md'] and r['nodes'][1]['open']
    assert client.get(f'/api/others/dir?p={pid}&path=docs').status_code == 400          # 제외 폴더 안이 아니다
    assert client.get(f'/api/others/dir?p={pid}&path=.claude').status_code == 404       # 숨김
    assert client.get(f'/api/others/dir?p={pid}&path=../x').status_code == 404          # 밖
    assert client.get(f'/api/others/dir?p={pid}&path=README.md').status_code == 404     # 폴더가 아님
    assert client.get(f'/api/others/dir?p={pid}&path=').status_code == 404
    assert client.get('/api/others/dir?path=node_modules').status_code == 404           # 탭 없음
    write(project / 'data' / 'x.csv', 'a')
    state.config._update(lambda c: c.__setitem__('exclude_dirs', ['data']))             # 설정의 제외 폴더도
    assert client.get(f'/api/others/dir?p={pid}&path=data').status_code == 200


def test_others_scan_is_reused_until_files_come_or_go(state, project, pid):
    state.close()   # 감시를 멈춰 기록(seq)을 이 테스트가 정한다
    proj = state.get(pid)
    first = proj.scan_others()
    proj.log.push('README.md')                           # 문서 내용만 바뀜 — 문서 외 목록은 다시 훑지 않는다
    assert proj.scan_others() is first
    write(project / 'new.txt', 'x')
    proj.log.push(None, others=True)
    assert proj.scan_others() is not first and 'new.txt' in {n['path'] for n in iter_files(proj.scan_others()[0])}


def test_recent_others_sees_edits_without_rescanning(client, state, project, pid):
    # 최근 변경의 코드·자료 (D50): 목록은 마지막 스캔을 쓰고, 그 뒤로 내용이 바뀐 파일(touch)만 수정 시각을 새로 읽는다
    state.close()   # 감시를 멈춰 기록(seq)을 이 테스트가 정한다
    proj = state.get(pid)
    write(project / 'src' / 'app.py', 'x')
    write(project / 'data' / 'old.csv', 'a')
    os.utime(project / 'src' / 'app.py', (1_000_000, 1_000_000))
    os.utime(project / 'data' / 'old.csv', (2_000_000, 2_000_000))
    proj.scan_others(fresh=True)
    first = proj.scan_others()
    r = client.get(f'/api/others/recent?p={pid}&code=1&others=1').get_json()
    names = [f['name'] for f in r['files']]
    assert r['limit'] == 50 and names.index('old.csv') < names.index('app.py')
    write(project / 'src' / 'app.py', 'y = 2')                # 고침 — 감시가 남기는 touch
    os.utime(project / 'src' / 'app.py', (3_000_000, 3_000_000))
    proj.log.touch('src/app.py')
    r = client.get(f'/api/others/recent?p={pid}&code=1&others=0').get_json()
    assert r['files'][0]['path'] == 'src/app.py' and r['files'][0]['mtime'] == 3_000_000 and r['files'][0]['size'] == 5
    assert all(is_code(f['name']) for f in r['files']) and proj.scan_others() is first   # 목록은 다시 훑지 않았다
    tree = proj.scan()
    proj.log.touch('src/app.py')
    assert proj.scan() is tree                                # 문서 트리도 다시 훑지 않는다
    r = client.get(f'/api/others/recent?p={pid}&code=0&others=1').get_json()
    assert r['files'] and not any(is_code(f['name']) for f in r['files'])
    assert client.get(f'/api/others/recent?p={pid}').get_json()['files'] == []
    assert client.get('/api/others/recent?code=1').status_code == 404


def test_open_external_can_prefer_editor(client, monkeypatch, pid, project):
    calls = []
    monkeypatch.setattr(osutil, 'open_path', lambda p, line, editor, prefer=False: calls.append((p.name, prefer)) or 'editor')
    write(project / 'data' / 'b.csv', 'x')
    client.post('/api/open-external', json={'p': pid, 'path': 'data/b.csv'})
    client.post('/api/open-external', json={'p': pid, 'path': 'data/b.csv', 'how': 'editor'})
    assert calls == [('b.csv', False), ('b.csv', True)]


# ---- 터미널 (D38) ----------------------------------------------------------------

def test_index_carries_term_secret(client, state):
    html = client.get('/').get_data(as_text=True)
    assert f'<meta name="lec-term" content="{state.term_secret}">' in html and '{{TERM}}' not in html
    assert len(state.term_secret) == 32


def test_term_api_needs_secret_and_same_origin(client, state, pid, monkeypatch):
    monkeypatch.setattr(terminal, 'AVAILABLE', True)   # 셸을 띄우지 않는 검사만 (Windows 가 아니어도)
    ok = {'X-Term': state.term_secret}
    calls = [
        lambda h: client.post('/api/term/open', json={'p': pid}, headers=h),
        lambda h: client.post('/api/term/read', json={'want': {'x': 0}}, headers=h),
        lambda h: client.post('/api/term/input', json={'t': 'x', 'data': 'dir\r'}, headers=h),
        lambda h: client.post('/api/term/resize', json={'t': 'x', 'cols': 80, 'rows': 24}, headers=h),
        lambda h: client.get('/api/term/info?t=x', headers=h),
        lambda h: client.post('/api/term/close', json={'t': 'x'}, headers=h),
    ]
    for call in calls:
        assert call({}).status_code == 403                                   # 비밀값 없이
        assert call({'X-Term': 'wrong'}).status_code == 403
        assert call({**ok, 'Origin': 'http://evil.example'}).status_code == 403   # 다른 사이트의 요청
    # 비밀값이 맞으면 통과 — 없는 셸은 404 (출력 읽기는 그 셸이 null)
    for call in calls[2:5]:
        assert call(ok).status_code == 404
    assert calls[2]({**ok, 'Origin': 'http://localhost'}).status_code == 404   # 같은 출처의 Origin 은 된다
    assert calls[1](ok).get_json() == {'terms': {'x': None}}
    for want in (None, {}, {'x': -1}, {'x': True}, {'x': '0'}, ['x'], {f's{i}': 0 for i in range(257)}):
        assert client.post('/api/term/read', json={'want': want}, headers=ok).status_code == 400
    assert client.post('/api/term/close', json={'t': 'x'}, headers=ok).get_json() == {'ok': True}
    # 입력 크기·형식, 화면 크기
    assert client.post('/api/term/input', json={'t': 'x', 'data': 'a' * 65537}, headers=ok).status_code == 413
    assert client.post('/api/term/input', json={'t': 'x', 'data': 1}, headers=ok).status_code == 400
    assert client.post('/api/term/open', json={'p': pid, 'cols': 0}, headers=ok).status_code == 400
    assert client.post('/api/term/open', json={'p': pid, 'rows': True}, headers=ok).status_code == 400
    assert client.post('/api/term/open', json={'p': 'nope'}, headers=ok).status_code == 404
    assert client.post('/api/term/open', data='{}', content_type='text/plain', headers=ok).status_code == 415


def test_term_api_unavailable(client, state, pid, monkeypatch):
    monkeypatch.setattr(terminal, 'AVAILABLE', False)
    r = client.post('/api/term/open', json={'p': pid}, headers={'X-Term': state.term_secret})
    assert r.status_code == 501 and 'Windows' in r.get_json()['error']


@pytest.mark.skipif(not terminal.AVAILABLE, reason='Windows 의사 콘솔(ConPTY)이 있어야 한다')
def test_term_flow(client, state, project, pid):
    h = {'X-Term': state.term_secret}
    d = client.post('/api/term/open', json={'p': pid, 'cols': 100, 'rows': 30}, headers=h).get_json()
    assert d['shell'] == 'PowerShell' and d['cwd'] == str(project)
    assert client.post('/api/term/open', json={'p': pid}, headers=h).get_json()['id'] == d['id']   # 번호마다 하나
    assert d['n'] == 0 and client.post('/api/term/open', json={'p': pid, 'n': 5}, headers=h).status_code == 400   # 5개까지 (D69)
    assert client.post('/api/term/open', json={'p': pid, 'n': True}, headers=h).status_code == 400
    d2 = client.post('/api/term/open', json={'p': pid, 'n': 1}, headers=h).get_json()
    assert d2['id'] != d['id'] and d2['n'] == 1
    listed = client.get(f'/api/term/list?p={pid}', headers=h).get_json()['terms']
    assert [(x['id'], x['n']) for x in listed] == [(d['id'], 0), (d2['id'], 1)]
    assert client.get(f'/api/term/list?p={pid}').status_code == 403   # 비밀값 없이는 안 된다
    client.post('/api/term/close', json={'t': d2['id']}, headers=h)

    def read_until(want: str) -> str:
        out, pos = '', 0
        for _ in range(40):
            r = client.post('/api/term/read', json={'want': {d['id']: pos}}, headers=h).get_json()['terms'][d['id']]
            out, pos = out + r['data'], r['next']
            if want in out or not r['alive']:
                break
        return out

    assert '>' in read_until('>')
    assert client.post('/api/term/input', json={'t': d['id'], 'data': 'Write-Output ("a" + "b" + "한글")\r'}, headers=h).status_code == 200
    assert 'ab한글' in read_until('ab한글')
    assert client.post('/api/term/resize', json={'t': d['id'], 'cols': 120, 'rows': 40}, headers=h).status_code == 200
    assert client.get(f'/api/term/info?t={d["id"]}', headers=h).get_json() == {'alive': True, 'busy': False, 'stuck': []}
    session = state.terminals.get(d['id'])
    client.post('/api/close', json={'p': pid})   # 탭을 닫으면 셸도 끝난다
    assert state.terminals.get(d['id']) is None
    for _ in range(100):
        if not session.alive:
            break
        time.sleep(0.1)
    assert not session.alive


def test_search_endpoint_code(client, project, pid):
    write(project / 'src' / 'tool.py', 'def 찾을함수():\n    pass\n')
    write(project / 'docs' / 'call.md', '# 호출\n\n찾을함수 를 부른다\n')
    q = quote('찾을함수')
    default = client.get(f'/api/search?p={pid}&q={q}').get_json()
    assert [r['kind'] for r in default['results']] == ['doc']                     # 예전처럼 문서만
    both = client.get(f'/api/search?p={pid}&q={q}&docs=1&code=1').get_json()
    assert [(r['kind'], r['path']) for r in both['results']] == [('doc', 'docs/call.md'), ('code', 'src/tool.py')]
    assert both['docs'] == 1 and both['code'] == 1
    code = client.get(f'/api/search?p={pid}&q={q}&docs=0&code=1').get_json()
    assert [r['path'] for r in code['results']] == ['src/tool.py'] and code['results'][0]['hits'][0]['line'] == 1


# ---- 내 스타일 (D53) ----------------------------------------------------------------

def test_styles_endpoints(client, tmp_path, monkeypatch):
    folder = tmp_path / 'cfg' / 'styles'
    monkeypatch.setattr(styles, 'styles_dir', lambda: folder)
    r = client.get('/api/styles').get_json()
    assert r['styles'] == [] and r['dir'] == str(folder) and r['guide'].endswith('styles.md') and 'default' in r['builtin']
    opened = []
    monkeypatch.setattr(osutil, 'open_default', lambda p: opened.append(p))
    r = client.post('/api/styles/folder', json={}).get_json()
    assert folder.is_dir() and opened == [folder] and r['path'] == str(folder)   # 없으면 만들고 탐색기로
    write(folder / '내 스타일.css', '/* lectern-style\nname: 내 것\n*/\n@import "https://x/y.css";\n:root { --md-bg: #fafafa; }')
    r = client.get('/api/styles').get_json()
    assert [(s['id'], s['name']) for s in r['styles']] == [('user:내 스타일', '내 것')]
    resp = client.get('/userstyle/' + '내 스타일.css')
    assert resp.status_code == 200 and resp.mimetype == 'text/css' and 'https://' not in resp.get_data(as_text=True)
    assert resp.headers['Cache-Control'] == 'no-cache'
    assert client.get('/userstyle/nope.css').status_code == 404
    assert client.get('/userstyle/..%2Fconfig.json').status_code == 404


# ---- 편집 모드 (D54) ----------------------------------------------------------------

def test_source_and_save_endpoints(client, state, project, pid):
    (project / 'docs' / 'e.md').write_bytes('# 편집\r\n본문\r\n'.encode())
    r = client.get(f'/api/source?p={pid}&path=docs/e.md').get_json()
    assert r['text'] == '# 편집\n본문\n' and r['newline'] == '\r\n' and r['path'] == 'docs/e.md'
    ok = client.post('/api/save', json={'p': pid, 'path': 'docs/e.md', 'text': '# 편집\n고침\n', 'hash': r['hash']})
    assert ok.status_code == 200 and (project / 'docs' / 'e.md').read_bytes() == '# 편집\r\n고침\r\n'.encode()
    stale = client.post('/api/save', json={'p': pid, 'path': 'docs/e.md', 'text': 'x', 'hash': r['hash']})
    assert stale.status_code == 409 and stale.get_json()['error']                       # 그사이 바뀜 (방금 저장한 것 — 크기가 같아도)
    assert ok.get_json()['hash'] != r['hash']
    assert client.get(f'/api/source?p={pid}&path=.claude/notes.md').status_code == 404   # 숨김
    assert client.get(f'/api/source?p={pid}&path=../x.md').status_code == 404
    assert client.get(f'/api/source?p={pid}&path=docs/img.svg').status_code == 400     # 문서·코드가 아님
    assert client.post('/api/save', json={'p': pid, 'path': 'docs/e.md', 'text': 5}).status_code == 400
    assert client.post('/api/save', data='x', content_type='text/plain').status_code == 415
    missing = client.post('/api/save', json={'p': pid, 'path': 'docs/new.md', 'text': 'x', 'force': True})
    assert missing.status_code == 404 and '없습니다' in missing.get_json()['error'] and not (project / 'docs' / 'new.md').exists()   # 새로 만들지 않는다



def test_sheet_endpoint(client, project, pid):
    """엑셀 보기 (D77): GET /api/sheet — .xlsx 의 시트 목록과 한 시트의 값. 없는·밖·숨김은 404, 다른 형식은 415"""
    from test_sheet import make_xlsx
    make_xlsx(project / 'docs' / '표.xlsx', [('가', '<row r="1"><c r="A1"><v>1</v></c></row>', None),
                                            ('나', '<row r="2"><c r="B2"><v>2</v></c></row>', None)])
    r = client.get(f'/api/sheet?p={pid}&path=docs/표.xlsx&sheet=1').get_json()
    assert [s['name'] for s in r['sheets']] == ['가', '나'] and r['index'] == 1 and r['sheet']['rows'] == [[2, ['2']]] and r['sheet']['first_col'] == 1
    assert client.get(f'/api/sheet?p={pid}&path=docs/표.xlsx&sheet=x').get_json()['index'] == 0
    assert client.get(f'/api/sheet?p={pid}&path=docs/없음.xlsx').status_code == 404
    assert client.get(f'/api/sheet?p={pid}&path=../표.xlsx').status_code == 404
    (project / 'docs' / '옛.xls').write_bytes(b'\xd0\xcf\x11\xe0')
    assert client.get(f'/api/sheet?p={pid}&path=docs/옛.xls').status_code == 415


def test_new_doc_endpoints(client, project, pid):
    """새 문서 (D63): 고를 때 확인(GET /api/new-doc — 만들지 않음), 저장할 때 만듦(POST /api/save create)"""
    assert client.get(f'/api/new-doc?p={pid}&path=docs/모음.md').get_json() == {'path': 'docs/모음.md'}
    assert not (project / 'docs' / '모음.md').exists()
    answer = lambda rel: client.get(f'/api/new-doc?p={pid}&path={rel}').get_json().get('status')   # 물음의 답 — 늘 200
    assert answer('docs/10-a.md') == 409       # 이미 있음
    assert answer('nope/a.md') == 404          # 없는 폴더
    assert answer('.claude/a.md') == 404       # 숨김
    assert answer('docs/a.txt') == 400
    r = client.post('/api/save', json={'p': pid, 'path': '/docs/모음.md', 'text': '# 모음\n', 'create': True})   # 만든 경로를 알려 준다 (앞의 / 는 뗀다)
    assert r.status_code == 200 and r.get_json()['path'] == 'docs/모음.md' and (project / 'docs' / '모음.md').read_text(encoding='utf-8') == '# 모음\n'
    again = client.post('/api/save', json={'p': pid, 'path': 'docs/모음.md', 'text': 'x', 'create': True})
    assert again.status_code == 409 and (project / 'docs' / '모음.md').read_text(encoding='utf-8') == '# 모음\n'
    ok = client.post('/api/save', json={'p': pid, 'path': 'docs/모음.md', 'text': '# 모음\n더\n', 'hash': r.get_json()['hash']})
    assert ok.status_code == 200
    assert client.post('/api/save', json={'p': pid, 'path': '../x.md', 'text': 'x', 'create': True}).status_code == 400
    assert client.post('/api/save', json={'p': pid, 'path': 'docs/n.md', 'text': 'x', 'create': 'yes'}).status_code == 404   # create 는 true 만


def test_rename_endpoint(client, project, pid):
    """이름 바꾸기 (D66): POST /api/rename — 바뀐 경로를 알려 주고, 안 되면 까닭"""
    r = client.post('/api/rename', json={'p': pid, 'path': 'docs/10-a.md', 'name': '11-가.md'})
    assert r.status_code == 200 and r.get_json() == {'path': 'docs/11-가.md'}
    assert (project / 'docs' / '11-가.md').exists() and not (project / 'docs' / '10-a.md').exists()
    taken = client.post('/api/rename', json={'p': pid, 'path': 'docs/11-가.md', 'name': '11-가.md'.upper()})
    assert taken.status_code == 200 and taken.get_json() == {'path': 'docs/11-가.MD'}   # 대소문자만 바꾸기 (확장자 .MD)
    bad = client.post('/api/rename', json={'p': pid, 'path': 'docs/11-가.md', 'name': '../x.md'})
    assert bad.status_code == 400 and bad.get_json()['error']
    assert client.post('/api/rename', json={'p': pid, 'path': '../x.md', 'name': 'y.md'}).status_code == 400
    assert client.post('/api/rename', json={'p': pid, 'path': 'docs/none.md', 'name': 'y.md'}).status_code == 404
    assert client.post('/api/rename', json={'p': pid, 'path': 'docs/11-가.md', 'name': 5}).status_code == 400
    assert client.post('/api/rename', data='x', content_type='text/plain').status_code == 415


def test_program_folder_is_view_only(tmp_path, monkeypatch):
    """Lectern 프로그램 폴더 안(설치된 예제 등 — D71)은 보기만: 그 안을 프로젝트로 열면 터미널을 열지 않고,
    그 안의 파일은 편집·새 문서·이름 바꾸기로 고치지 않는다 (위 폴더를 프로젝트로 열어도)"""
    prog = tmp_path / 'prog'
    sample = prog / 'samples'
    write(sample / 'README.md', '# 예제\n')
    write(sample / 'guide' / 'a.md', '# 가\n')
    monkeypatch.setattr(paths, 'protected_dirs', lambda: [prog.resolve()])
    st = AppState(Config(), mode='browser')
    try:
        pid = st.open(sample.resolve()).id
        c = create_app(st).test_client()
        assert st.get(pid).info()['readonly'] is True
        term = c.post('/api/term/open', json={'p': pid}, headers={'X-Term': st.term_secret})
        assert term.status_code == 403 and '터미널' in term.get_json()['error'] and not st.terminals.of_project(pid)
        src = c.get(f'/api/source?p={pid}&path=README.md')
        assert src.status_code == 403 and '프로그램 폴더' in src.get_json()['error']
        assert c.post('/api/save', json={'p': pid, 'path': 'README.md', 'text': 'x', 'hash': 'h', 'force': True}).status_code == 403
        assert c.get(f'/api/new-doc?p={pid}&path=guide/b.md').get_json()['status'] == 403
        assert c.post('/api/save', json={'p': pid, 'path': 'guide/b.md', 'text': '# b\n', 'create': True}).status_code == 403
        assert c.post('/api/rename', json={'p': pid, 'path': 'guide/a.md', 'name': 'c.md'}).status_code == 403
        assert (sample / 'README.md').read_text(encoding='utf-8') == '# 예제\n'
        assert sorted(x.name for x in (sample / 'guide').iterdir()) == ['a.md']
        # 위 폴더를 프로젝트로 열면 그 프로젝트는 보통이지만, 프로그램 폴더 안의 파일은 여전히 고치지 않는다
        up = st.open(tmp_path.resolve()).id
        assert st.get(up).info()['readonly'] is False
        assert c.post('/api/save', json={'p': up, 'path': 'prog/samples/README.md', 'text': 'x', 'hash': 'h', 'force': True}).status_code == 403
        assert c.post('/api/rename', json={'p': up, 'path': 'prog/samples/guide/a.md', 'name': 'c.md'}).status_code == 403
        assert c.get(f'/api/new-doc?p={up}&path=prog/samples/b.md').get_json()['status'] == 403
        assert c.get(f'/api/new-doc?p={up}&path=b.md').get_json() == {'path': 'b.md'}   # 프로그램 폴더 밖은 그대로
    finally:
        st.close()
    # 프로그램 폴더 이름으로 시작하는 옆 폴더('prog2')는 안이 아니다
    assert paths.is_protected(prog.resolve()) and paths.is_protected((sample / 'README.md').resolve())
    assert not paths.is_protected((tmp_path / 'prog2').resolve()) and not paths.is_protected(tmp_path.resolve())


def test_editing_reports_unsaved_files(client, state):
    assert state.unsaved == []
    assert client.post('/api/editing', json={'dirty': ['samples: docs/a.md', 3]}).status_code == 200
    assert state.unsaved == ['samples: docs/a.md']
    client.post('/api/editing', json={'dirty': []})
    assert state.unsaved == [] and client.post('/api/editing', json={'dirty': 'x'}).status_code == 400
    client.post('/api/editing', json={'dirty': ['a.md']})
    client.get('/')   # 화면을 다시 불러오면 편집 상자도 없다 — 창을 닫을 때 옛 목록으로 묻지 않게
    assert state.unsaved == []
