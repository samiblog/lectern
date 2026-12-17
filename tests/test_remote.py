"""원격 모드 (D229 — lectern/remote.py, app.py --remote): Access 토큰 머리·이메일·Host·Origin, 열 수 있는 폴더, 집 PC 에 닿는 API"""
from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from conftest import write
import app as lectern_app
from lectern import remote
from lectern.config import Config
from lectern.paths import config_dir
from lectern.server import create_app
from lectern.state import AppState

HOST = 'lectern.example.com'
USER = 'me@example.com'
TOKEN = 'page-token'


def jwt(payload: object) -> str:
    def enc(d: object) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b'=').decode()
    return f"{enc({'alg': 'RS256', 'kid': 'x'})}.{enc(payload)}.signature"


def remote_config(**values: object) -> Config:
    path = config_dir() / 'remote' / 'config.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(values), encoding='utf-8')
    return Config(path)


@pytest.fixture
def roots(tmp_path: Path) -> Path:
    """원격에서 열 수 있는 곳 — 그 안에 프로젝트 둘"""
    base = tmp_path / 'allowed'
    write(base / 'one' / 'README.md', '# 하나\n')
    write(base / 'two' / 'README.md', '# 둘\n')
    write(tmp_path / 'outside' / 'README.md', '# 밖\n')
    return base.resolve()


@pytest.fixture
def rstate(roots: Path):
    st = AppState(remote_config(remote_host=HOST, remote_users=[USER], remote_roots=[str(roots)]), mode='remote')
    st.token = TOKEN
    st.open(roots / 'one')
    yield st
    st.close()


@pytest.fixture
def rc(rstate):
    return create_app(rstate).test_client()


@pytest.fixture
def client(roots: Path):
    """브라우저 개발 모드 — 견주기"""
    st = AppState(Config(), mode='browser')
    st.open(roots / 'one')
    yield create_app(st).test_client()
    st.close()


def hdr(email: str = USER, origin: str | None = f'https://{HOST}', token: str | None = TOKEN) -> dict[str, str]:
    h = {'Host': HOST, remote.HEADER: jwt({'email': email, 'aud': ['x']})}
    if origin:
        h['Origin'] = origin
    if token:
        h['X-Token'] = token
    return h


# ---- 토큰과 폴더 판정 (remote.py) ----

def test_email_of():
    assert remote.email_of(jwt({'email': 'Me@Example.com '})) == 'me@example.com'
    assert remote.email_of(jwt({'sub': 'x'})) is None
    assert remote.email_of(jwt(['email'])) is None
    assert remote.email_of(jwt({'email': 'no-at'})) is None
    for bad in (None, '', 'a.b', 'a.b.c.d', 'a.!!!.c', 'x' * 20000, f"a.{base64.urlsafe_b64encode(b'not json').decode()}.c"):
        assert remote.email_of(bad) is None


def test_users():
    assert remote.users([' Me@Example.com', 'nope', 3]) == {'me@example.com'}
    assert remote.users('me@example.com') == set() and remote.users(None) == set()


def test_allowed(roots: Path, tmp_path: Path):
    settings = tmp_path / 'settings'
    settings.mkdir()
    assert remote.allowed(str(roots / 'one'), [str(roots)], settings) == (roots / 'one').resolve()
    assert remote.allowed(str(roots), [str(roots)], settings) == roots
    assert remote.allowed(str(tmp_path / 'outside'), [str(roots)], settings) is None
    assert remote.allowed(str(roots / '..' / 'outside'), [str(roots)], settings) is None
    assert remote.allowed(str(roots) + '-other', [str(roots)], settings) is None   # 이름만 앞이 같은 폴더
    assert remote.allowed('\\\\server\\share\\x', ['\\\\server\\share'], settings) is None   # 네트워크 경로는 글자로 먼저 막는다 (D29)
    assert remote.allowed(str(roots / 'one'), [], settings) is None
    # Lectern 설정 폴더를 품거나 그 안이면 열지 않는다 — 원격에서 remote_* 를 고치지 못하게
    assert remote.allowed(str(tmp_path), [str(tmp_path)], settings) is None
    assert remote.allowed(str(settings), [str(tmp_path)], settings) is None
    assert remote.allowed(str(roots), [str(tmp_path)], settings) == roots


def test_listed(roots: Path):
    assert remote.listed(str(roots / 'one'), [str(roots)])
    assert not remote.listed(str(roots.parent / 'outside'), [str(roots)])
    assert not remote.listed('\\\\server\\share', ['\\\\server\\share'])


# ---- 요청 검사 ----

def test_index_carries_token_only_in_remote(rc, client):
    page = rc.get('/', headers=hdr(token=None)).get_data(as_text=True)
    assert f'<meta name="lec-token" content="{TOKEN}">' in page and '<meta name="lec-mode" content="remote">' in page
    assert '<meta name="lec-token" content="">' in client.get('/').get_data(as_text=True)   # 브라우저 개발 모드는 비어 있다


def test_manifest_only_in_remote(rc, client):
    """앱 설치 (D230): 원격 모드의 페이지만 웹 앱 매니페스트를 건넨다 — Access 의 로그인 쿠키와 함께 받게 use-credentials"""
    page = rc.get('/', headers=hdr(token=None)).get_data(as_text=True)
    assert '<link rel="manifest" href="/static/manifest.json" crossorigin="use-credentials">' in page
    other = client.get('/').get_data(as_text=True)
    assert 'rel="manifest"' not in other and '{{MANIFEST}}' not in other
    r = rc.get('/static/manifest.json', headers=hdr(token=None))
    assert r.status_code == 200
    man = r.get_json()
    assert man['start_url'] == '/' and man['scope'] == '/' and man['display'] == 'standalone' and man['name'] == 'Lectern'
    sizes = {i['sizes'] for i in man['icons'] if i.get('purpose', 'any') == 'any'}
    assert {'192x192', '512x512'} <= sizes and any(i.get('purpose') == 'maskable' for i in man['icons'])
    for icon in man['icons']:   # 아이콘도 같은 길로 — 바깥 주소는 쓰지 않는다 (원칙 2)
        assert icon['src'].startswith('/static/icons/')
        got = rc.get(icon['src'], headers=hdr(token=None))
        assert got.status_code == 200 and got.data[:8] == b'\x89PNG\r\n\x1a\n'
        w, h = int.from_bytes(got.data[16:20], 'big'), int.from_bytes(got.data[20:24], 'big')
        assert f'{w}x{h}' == icon['sizes']
    h = hdr(token=None)
    del h[remote.HEADER]
    assert rc.get('/static/manifest.json', headers=h).status_code == 403   # Access 를 거치지 않으면 매니페스트도 없다


def test_access_header_required(rc):
    h = hdr()
    del h[remote.HEADER]
    r = rc.get('/api/state', headers=h)
    assert r.status_code == 403 and 'Cloudflare Access' in r.get_json()['error']
    assert rc.get('/', headers=h).status_code == 403
    assert rc.get('/static/js/main.js', headers=h).status_code == 403


def test_email_must_be_listed(rc):
    r = rc.get('/api/state', headers=hdr(email='someone@else.com'))
    assert r.status_code == 403 and 'remote_users' in r.get_json()['error']


def test_host_must_match(rc):
    h = hdr()
    h['Host'] = 'evil.example.net'
    r = rc.get('/api/state', headers=h)
    assert r.status_code == 403 and 'remote_host' in r.get_json()['error']
    h['Host'] = '127.0.0.1:8770'   # 같은 PC 에서 바로 (cloudflared 가 Host 를 바꿔 넘겨도)
    assert rc.get('/api/state', headers=h).status_code == 200


def test_api_token_required(rc):
    assert rc.get('/api/state', headers=hdr(token=None)).status_code == 403
    assert 'code' not in (rc.get('/api/state', headers=hdr(token=None)).get_json() or {})   # 토큰이 없으면 Lectern 화면이 보낸 것이 아니다
    r = rc.get('/api/state', headers=hdr(token='wrong'))   # 서버를 다시 띄운 뒤의 옛 페이지 — 화면이 F5 를 알리게
    assert r.status_code == 403 and r.get_json()['code'] == 'restarted' and 'F5' in r.get_json()['error']
    info = rc.get('/api/state', headers=hdr()).get_json()
    assert info['mode'] == 'remote' and info['remote']['host'] == HOST and info['remote']['terminal'] is False


def test_post_origin(rc, rstate):
    body = {'theme': 'github'}
    assert rc.post('/api/config', json=body, headers=hdr(origin=None)).status_code == 403
    assert rc.post('/api/config', json=body, headers=hdr(origin='https://evil.example.net')).status_code == 403
    assert rc.post('/api/config', json=body, headers=hdr()).status_code == 200
    # 원격 설정은 화면에서 바꾸지 못한다 (CLIENT_KEYS 에 없다)
    rc.post('/api/config', json={'remote_terminal': True, 'remote_roots': ['C:\\'], 'remote_users': ['x@y.z']}, headers=hdr())
    assert rstate.config.get('remote_terminal') is False and rstate.config.get('remote_users') == [USER]


def test_open_only_inside_roots(rc, roots: Path):
    ok = rc.post('/api/open', json={'path': str(roots / 'two')}, headers=hdr())
    assert ok.status_code == 200
    bad = rc.post('/api/open', json={'path': str(roots.parent / 'outside')}, headers=hdr())
    assert bad.status_code == 400 and 'remote_roots' in bad.get_json()['error']
    assert rc.post('/api/open', json={'path': str(config_dir())}, headers=hdr()).status_code == 400


def test_recent_lists_only_allowed(rc, rstate, roots: Path):
    rstate.config.add_recent(str(roots.parent / 'outside'))
    rstate.config.add_recent(str(roots / 'one'))
    got = rc.get('/api/recent', headers=hdr()).get_json()['recent']
    assert str(roots / 'one') in got and str(roots.parent / 'outside') not in got


@pytest.mark.parametrize('method,url,body', [
    ('post', '/api/reveal', {'path': 'README.md'}),
    ('post', '/api/open-external', {'path': 'README.md'}),
    ('post', '/api/open-config', {}),
    ('post', '/api/files/copy', {'paths': ['README.md']}),
    ('post', '/api/files/paste', {'dir': ''}),
    ('post', '/api/styles/folder', {}),
    ('post', '/api/layouts/folder', {}),
    ('post', '/api/html-export/open', {'path': 'x.html'}),
    ('get', '/api/ai-status', None),
    ('get', '/api/raw/list', None),
    ('get', '/api/raw?id=config', None),
])
def test_pc_only(rc, rstate, method, url, body):
    """집 PC 의 화면·클립보드·개인 폴더에 닿는 일은 원격 모드에서 하지 않는다"""
    if body is not None:
        body = {'p': rstate.active, **body}
        r = rc.post(url, json=body, headers=hdr())
    else:
        r = rc.get(url, headers=hdr())
    assert r.status_code == 403, url
    assert '원격 모드' in r.get_json()['error']


def test_terminal_off_by_default(rc, rstate):
    h = hdr() | {'X-Term': rstate.term_secret}
    r = rc.post('/api/term/open', json={'p': rstate.active}, headers=h)
    assert r.status_code == 403 and 'remote_terminal' in r.get_json()['error']


def test_terminal_origin_when_on(roots: Path):
    """remote_terminal 을 켜면 X-Term 과 Origin(https://공개 이름) 검사는 그대로"""
    st = AppState(remote_config(remote_host=HOST, remote_users=[USER], remote_roots=[str(roots)], remote_terminal=True), mode='remote')
    st.token = TOKEN
    c = create_app(st).test_client()
    try:
        r = c.get('/api/term/info?t=none', headers=hdr())
        assert r.status_code in (403, 501)   # X-Term 없음 (Windows 가 아니면 501)
        if st.terminals.available:
            r = c.get('/api/term/info?t=none', headers=hdr(origin='https://evil.example.net') | {'X-Term': st.term_secret})
            assert r.status_code == 403
            r = c.get('/api/term/info?t=none', headers=hdr() | {'X-Term': st.term_secret})
            assert r.status_code == 404   # 검사는 지나고 그런 세션이 없다
    finally:
        st.close()


def test_activity_skips_claude(rc, rstate):
    """한 일은 파일 날짜만 — Claude Code 의 기록(개인 폴더)은 읽지 않는다"""
    got = rc.get(f'/api/activity?from=2026-12-01&to=2026-12-06&p={rstate.active}', headers=hdr()).get_json()
    assert got['claude'] is False


def test_other_modes_unchanged(client):
    """창·브라우저 모드는 그대로: 다른 Host 는 막고, Access 머리는 보지 않는다"""
    assert client.get('/api/state', headers={'Host': HOST}).status_code == 403
    assert client.get('/api/state').status_code == 200
    assert client.get('/api/state').get_json()['remote'] is None


def test_remote_home_opens_at_start(tmp_path: Path, roots: Path):
    """메인 폴더 remote_home (D229): 시작할 때 열어 고른다 — remote_roots 밖이어도, 그 안의 폴더도. 지난 탭은 그대로 되살린다.
    폴더 열기 입력의 처음 값(roots 의 맨 앞)도 메인 폴더. 그 밖은 여전히 막는다"""
    home = tmp_path / 'Lectern'
    write(home / '첫.md', '# 첫\n')
    write(home / '하위' / 'README.md', '# 하위\n')
    st = AppState(remote_config(remote_host=HOST, remote_users=[USER], remote_roots=[str(roots)], remote_home=str(home),
                                tabs=[str(roots / 'one')]), mode='remote')
    try:
        start = lectern_app.remote_start(st, None)
        assert start == str(home)
        lectern_app.open_initial(st, start)
        assert [p.root for p in st.projects.values()] == [(roots / 'one').resolve(), home.resolve()]
        assert st.active_project.root == home.resolve()
        assert st.remote_roots() == [str(home), str(roots)]
        st.open(home / '하위')
        with pytest.raises(PermissionError):
            st.open(tmp_path / 'outside')
    finally:
        st.close()


def test_remote_start_folder_wins_over_home(tmp_path: Path, roots: Path):
    """실행할 때 준 폴더가 메인 폴더보다 먼저 — 둘 다 열 수 있다. 메인 폴더가 비었으면 시작 폴더 없음 (지난 탭만)"""
    home = tmp_path / 'Lectern'
    given = tmp_path / '준 폴더'
    write(home / '첫.md', '# 첫\n')
    write(given / '첫.md', '# 준\n')
    st = AppState(remote_config(remote_users=[USER], remote_roots=[str(roots)], remote_home=str(home)), mode='remote')
    try:
        assert lectern_app.remote_start(st, str(given)) == str(given)
        assert st.remote_roots()[:2] == [str(given), str(home)]
        st.open(given)
        st.open(home)
    finally:
        st.close()
    empty = AppState(remote_config(remote_users=[USER], remote_roots=[str(roots)], remote_home='  '), mode='remote')
    try:
        assert lectern_app.remote_start(empty, None) is None and empty.remote_roots() == [str(roots)]
    finally:
        empty.close()


def test_remote_home_cannot_hold_settings(tmp_path: Path, roots: Path):
    """메인 폴더라도 Lectern 설정 폴더를 품으면 열지 않는다 — 원격에서 remote_* 를 고치지 못하게"""
    st = AppState(remote_config(remote_users=[USER], remote_roots=[str(roots)], remote_home=str(config_dir().parent)), mode='remote')
    try:
        lectern_app.remote_start(st, None)
        with pytest.raises(PermissionError):
            st.open(config_dir().parent)
    finally:
        st.close()


def test_parse_remote_args():
    args = lectern_app.parse_args(['--remote', 'C:\\x'])
    assert args.remote and args.port == 0 and args.folder == 'C:\\x'


def test_window_config_has_no_remote_keys(tmp_path: Path):
    """창의 config.json 에는 기본값인 원격 열쇠를 적지 않는다 — 원격 설정은 remote 폴더의 config.json 에만 (잘못 적지 않게). 원격 파일에는 그대로.
    화면에 주는 설정에도 원격 열쇠(이메일)는 없다"""
    win = Config(tmp_path / 'config.json')
    win.save()
    assert 'remote_users' not in (tmp_path / 'config.json').read_text(encoding='utf-8')
    rem = Config(tmp_path / 'remote' / 'config.json')
    rem.save()
    text = (tmp_path / 'remote' / 'config.json').read_text(encoding='utf-8')
    assert '"remote_users"' in text and '"remote_terminal"' in text
    assert 'remote_users' not in rem.public()


# ---- 폴더 열기 창 (D234 — /api/remote/folders) ----

def test_browse_lists_like_tree(roots: Path, tmp_path: Path):
    """열 수 있는 곳 안의 하위 폴더 — 트리처럼 숨김·제외 폴더는 빼고 (문서가 없는 폴더는 넣는다), 이름은 2 < 10 차례"""
    for name in ('.git', 'node_modules', '빈 폴더', '2장', '10장'):
        (roots / name).mkdir()
    got = remote.browse(str(roots), [str(roots)], config_dir(), {'node_modules'})
    assert [d['name'] for d in got['dirs']] == ['2장', '10장', 'one', 'two', '빈 폴더']
    assert got['path'] == str(roots) and got['parent'] == ''   # 위는 열 수 있는 곳들
    assert remote.browse(str(roots / 'one'), [str(roots)], config_dir(), set())['parent'] == str(roots)


def test_browse_places_and_refusals(roots: Path, tmp_path: Path):
    top = remote.browse('', [str(roots), str(roots), str(tmp_path / 'none'), '\\\\server\\share'], config_dir(), set())
    assert top['path'] == '' and top['parent'] is None and [d['path'] for d in top['dirs']] == [str(roots)]   # 있는 폴더만, 한 번, 네트워크 경로 없이
    assert remote.browse(str(tmp_path / 'outside'), [str(roots)], config_dir(), set()) is None
    assert remote.browse(str(roots / '..' / 'outside'), [str(roots)], config_dir(), set()) is None
    assert remote.browse('\\\\server\\share\\x', [str(roots), '\\\\server\\share'], config_dir(), set()) is None
    with pytest.raises(NotADirectoryError):
        remote.browse(str(roots / 'none'), [str(roots)], config_dir(), set())


def test_browse_hides_settings_folder(tmp_path: Path):
    """Lectern 설정 폴더를 품는 폴더는 보이지 않는다 (열지 못하니)"""
    conf = config_dir()
    base = conf.parent.parent
    got = remote.browse(str(base), [str(base)], conf, set())
    assert got is None or all(not str(conf).lower().startswith(d['path'].lower()) for d in got['dirs'])


def test_remote_folders_api(rc, roots: Path, tmp_path: Path):
    r = rc.get('/api/remote/folders', headers=hdr())
    assert r.status_code == 200 and str(roots) in [d['path'] for d in r.json['dirs']]
    r = rc.get('/api/remote/folders', query_string={'path': str(roots)}, headers=hdr())
    assert r.status_code == 200
    assert {d['name']: d['open'] for d in r.json['dirs']} == {'one': True, 'two': False}   # 이미 탭으로 연 폴더
    r = rc.get('/api/remote/folders', query_string={'path': str(tmp_path / 'outside')}, headers=hdr())
    assert r.status_code == 403 and 'remote_roots' in r.json['error']
    r = rc.get('/api/remote/folders', query_string={'path': str(roots / 'none')}, headers=hdr())
    assert r.status_code == 404


def test_remote_folder_new(rc, roots: Path, tmp_path: Path):
    r = rc.post('/api/remote/folders/new', json={'parent': str(roots), 'name': '새 과제'}, headers=hdr())
    assert r.status_code == 200 and Path(r.json['path']) == roots / '새 과제' and (roots / '새 과제').is_dir()
    assert rc.post('/api/remote/folders/new', json={'parent': str(roots), 'name': '새 과제'}, headers=hdr()).status_code == 409   # 덮어쓰지 않는다
    for bad in ('a/b', '..', '.숨김', 'con', 'node_modules', ' '):
        assert rc.post('/api/remote/folders/new', json={'parent': str(roots), 'name': bad}, headers=hdr()).status_code == 400, bad
    r = rc.post('/api/remote/folders/new', json={'parent': str(tmp_path / 'outside'), 'name': 'x'}, headers=hdr())
    assert r.status_code == 403 and not (tmp_path / 'outside' / 'x').exists()
    assert rc.post('/api/remote/folders/new', json={'parent': str(roots), 'name': 'y'}, headers=hdr(origin='https://evil.example')).status_code == 403
    assert not (roots / 'y').exists()


def test_remote_folders_only_in_remote(client, roots: Path):
    """창·브라우저 개발 모드는 Windows 의 폴더 대화상자·입력을 쓴다 — 이 API 는 없다"""
    assert client.get('/api/remote/folders', query_string={'path': str(roots)}).status_code == 404
    assert client.post('/api/remote/folders/new', json={'parent': str(roots), 'name': 'z'}).status_code == 404
    assert not (roots / 'z').exists()


@pytest.mark.skipif(not hasattr(__import__('os'), 'add_dll_directory'), reason='Windows 만')
def test_browse_skips_hidden_attr_and_junction(roots: Path, tmp_path: Path):
    """Windows 숨김 속성 폴더와 정션은 보이지 않는다 — 정션으로 열 수 있는 곳 밖을 둘러보지 못하게"""
    import ctypes
    import _winapi
    (roots / '숨긴').mkdir()
    ctypes.windll.kernel32.SetFileAttributesW(str(roots / '숨긴'), 0x2)
    _winapi.CreateJunction(str(tmp_path / 'outside'), str(roots / '밖으로'))
    try:
        names = [d['name'] for d in remote.browse(str(roots), [str(roots)], config_dir(), set())['dirs']]
        assert names == ['one', 'two']
        assert remote.browse(str(roots / '밖으로'), [str(roots)], config_dir(), set()) is None   # 적어 넣어도 밖이다
    finally:
        ctypes.windll.kernel32.SetFileAttributesW(str(roots / '숨긴'), 0x80)
        (roots / '밖으로').rmdir()


def test_practice_folder_only_inside_roots(rc, roots, tmp_path):
    """따라 해 보기 (D242): 원격에서는 열 수 있는 폴더 안에만 연습 폴더를 만든다. 권하는 자리는 그 폴더"""
    got = rc.get('/api/practice', headers=hdr()).get_json()
    assert got['parent'] == str(roots)
    out = tmp_path / 'outside'
    r = rc.post('/api/practice/create', json={'parent': str(out), 'name': '연습'}, headers=hdr())
    assert r.status_code == 403 and not (out / '연습').exists()
    r = rc.post('/api/practice/create', json={'parent': str(roots), 'name': '연습'}, headers=hdr())
    assert r.status_code == 200, r.get_json()
    assert (roots / '연습' / '.lectern' / 'practice.json').is_file()
