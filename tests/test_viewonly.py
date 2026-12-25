"""보기 전용 화면 (D269 — 원격 모드의 /view): 그 페이지의 토큰으로는 읽기만 된다. 화면이 아니라 서버가 막는다."""
from __future__ import annotations

import re

import pytest

from conftest import write
from lectern.server import VIEW_POSTS, VIEW_READS, create_app
from test_remote import TOKEN, client, hdr, rc, roots, rstate  # noqa: F401 — 원격 모드의 고정물을 함께 쓴다


def view(rstate, **kw):  # noqa: F811
    return hdr(token=rstate.view_token, **kw)


def fill(rule: str) -> str:
    """경로의 <자리> 를 아무 값으로"""
    return re.sub(r'<(?:\w+:)?\w+>', 'x', rule)


def test_page(rc, rstate):  # noqa: F811
    body = rc.get('/view', headers=hdr(token=None)).get_data(as_text=True)
    assert '<meta name="lec-view" content="1">' in body and f'content="{rstate.view_token}"' in body
    assert TOKEN not in body and rstate.term_secret not in body, '고칠 수 있는 토큰과 터미널의 비밀값은 싣지 않는다'
    assert '{{' not in body.split('</head>')[0]
    full = rc.get('/', headers=hdr(token=None)).get_data(as_text=True)
    assert '<meta name="lec-view" content="">' in full and TOKEN in full and rstate.view_token not in full


def test_page_headers(rc):  # noqa: F811
    r = rc.get('/view', headers=hdr(token=None))
    assert r.headers['Cache-Control'] == 'no-cache' and 'Content-Security-Policy' in r.headers
    assert r.headers['Content-Security-Policy'] == rc.get('/', headers=hdr(token=None)).headers['Content-Security-Policy']


def test_page_needs_access(rc):  # noqa: F811
    assert rc.get('/view', headers=hdr('other@example.com', token=None)).status_code == 403


def test_only_in_remote_mode(client):  # noqa: F811
    assert client.get('/view').status_code == 404
    assert '<meta name="lec-view" content="">' in client.get('/').get_data(as_text=True)


def test_every_other_route_is_refused(rstate):  # noqa: F811
    """모든 경로를 훑는다 — 새 경로를 만들어도 여기서 저절로 막히는지 본다"""
    app = create_app(rstate)
    c = app.test_client()
    seen = 0
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith('/api/'):
            continue
        for method in rule.methods - {'OPTIONS', 'HEAD'}:
            allowed = rule.rule in (VIEW_POSTS if method == 'POST' else VIEW_READS)
            if allowed:
                continue
            r = c.open(fill(rule.rule), method=method, headers=view(rstate), json={} if method != 'GET' else None)
            assert r.status_code == 403, f'{method} {rule.rule} 이 보기 전용 토큰으로 막히지 않는다 ({r.status_code})'
            assert '보기 전용' in r.get_json()['error'], rule.rule
            seen += 1
    assert seen > 60, seen


def test_reads_exist(rstate):  # noqa: F811
    """적어 둔 것이 있는 경로이고, 읽기는 GET 뿐인지"""
    rules = {(r.rule, m) for r in create_app(rstate).url_map.iter_rules() for m in r.methods}
    for path in VIEW_READS:
        assert (path, 'GET') in rules, path
    for path in VIEW_POSTS:
        assert (path, 'POST') in rules, path


@pytest.mark.parametrize('path', sorted(VIEW_READS))
def test_write_methods_on_read_paths(rc, rstate, path):  # noqa: F811
    for method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        assert rc.open(path, method=method, headers=view(rstate), json={}).status_code == 403, (method, path)


def test_reads_work(rc, rstate, roots):  # noqa: F811
    write(roots / 'one' / '자료.csv', 'a,b\n1,2\n')
    pid = next(iter(rstate.projects))
    h = view(rstate)
    for path in ('/api/state', '/api/config', f'/api/tree?p={pid}', f'/api/overview?p={pid}&path=', f'/api/others?p={pid}', '/api/changes', '/api/styles', '/api/diagram-styles'):
        assert rc.get(path, headers=h).status_code == 200, path
    assert rc.post('/api/exists', headers=h, json={'p': pid, 'paths': ['README.md']}).status_code == 200
    assert rc.get(f'/doc/{pid}/README.md', headers=hdr(token=None)).status_code == 200


def test_save_is_refused(rc, rstate, roots):  # noqa: F811
    pid = next(iter(rstate.projects))
    r = rc.post('/api/save', headers=view(rstate), json={'p': pid, 'path': 'README.md', 'text': '# 바뀜\n'})
    assert r.status_code == 403 and (roots / 'one' / 'README.md').read_text(encoding='utf-8') == '# 하나\n'


def test_terminal_is_refused_even_with_the_secret(rc, rstate):  # noqa: F811
    h = view(rstate) | {'X-Term': rstate.term_secret}
    assert rc.get('/api/term/list?p=x', headers=h).status_code == 403
    assert rc.post('/api/term/input', headers=h, json={'t': 'x', 'data': 'dir\r'}).status_code == 403


def test_hidden_files_stay_closed(rc, rstate, roots):  # noqa: F811
    """숨긴 파일은 앱의 토큰으로만 보인다 (D203) — 보기 전용 토큰은 앱의 토큰이 아니다"""
    write(roots / 'one' / '.lectern' / 'notes.md', '메모\n')
    pid = next(iter(rstate.projects))
    assert rc.get(f'/doc/{pid}/.lectern/notes.md?token={rstate.view_token}', headers=view(rstate)).status_code == 404


def test_other_site_is_refused(rc, rstate):  # noqa: F811
    assert rc.post('/api/exists', headers=view(rstate, origin='https://evil.example'), json={}).status_code == 403


def test_changes_leave_the_main_window_alone(rc, rstate, monkeypatch):  # noqa: F811
    """보기 전용 화면의 물음은 창 목록에 들지 않는다 — 다른 창이 메인 창에 보낸 문서를 대신 받아 가지 않게 (D95)"""
    asked = []
    monkeypatch.setattr(rstate.board, 'seen', lambda *a, **k: asked.append('seen'))
    monkeypatch.setattr(rstate.board, 'take', lambda *a, **k: asked.append('take') or [])
    d = rc.get('/api/changes?w=main', headers=view(rstate)).get_json()
    assert asked == [] and 'projects' in d and 'config' in d and 'tabs_seq' in d


def test_view_token_means_nothing_outside_remote_mode(client):  # noqa: F811
    """창과 개발용 브라우저에는 보기 전용이 없다 — 그 토큰을 붙여도 지금까지와 같다"""
    assert client.get('/api/state', headers={'X-Token': 'anything'}).status_code == 200


def test_unsaved_list_is_untouched(rc, rstate):  # noqa: F811
    """/view 를 열어도 원래 화면의 저장하지 않은 편집 목록을 비우지 않는다"""
    rstate.set_unsaved('', ['보고서.md'])
    assert rc.get('/view', headers=hdr(token=None)).status_code == 200
    assert rstate.unsaved == ['보고서.md']
