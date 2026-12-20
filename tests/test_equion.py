"""Equion 추가 기능 (D249): 등록 읽기, 작업 프로세스(가짜 equion 으로), 요청 거르기, API.

실제 equion 은 점검 묶음 tools/edges/equion.py 가 띄운다 — 여기서는 규약만 흉내 내는 가짜 작업 프로세스로
뜨기·판 맞추기·시간 초과·끊김·이상한 답을 본다."""
from __future__ import annotations

import json
import os
import sys
import textwrap
from pathlib import Path

import pytest

from conftest import write
from lectern import equion
from lectern import remote
from lectern.config import Config
from lectern.paths import config_dir
from lectern.server import create_app
from lectern.state import AppState

FAKE = textwrap.dedent('''
    import json, os, sys, time
    mode = os.environ.get('FAKE_MODE', '')
    root = sys.argv[-1]
    def say(d):
        sys.stdout.write(json.dumps(d, ensure_ascii=False) + '\\n'); sys.stdout.flush()
    if mode == 'die':
        sys.exit(0)
    if mode == 'noready':
        say({'ready': False, 'error': '폴더가 없습니다', 'kind': 'input'}); sys.exit(3)
    say({'ready': True, 'protocol': 1, 'equion': '9.9.9', 'root': root, 'pid': os.getpid()})
    n = 0
    for line in sys.stdin:
        req = json.loads(line)
        op, args, rid = req['op'], req.get('args') or {}, req['id']
        n += op != 'hello'
        if op == 'hello':
            ok = mode != 'old'
            say({'id': rid, 'ok': True, 'result': {'equion': '9.9.9', 'protocol': 1, 'compatible': ok,
                 'message': '' if ok else 'equion 을 새 판으로 올리세요', 'who': os.environ.get('EQUION_WHO'),
                 **({'ops': ['hello', 'list', 'outline', 'catalog', 'view', 'run', 'new', 'check', 'docs']} if mode == 'docs' else {})}})
        elif mode == 'silent':
            time.sleep(60)
        elif mode == 'garbage':
            sys.stdout.write('not json\\n'); sys.stdout.flush()
        elif op == 'list':
            say({'id': rid, 'ok': True, 'result': {'files': [{'path': 'a.equion', 'revision': 3}], 'root': root, 'n': n,
                 'env': {k: os.environ.get(k) for k in ('PYTHONPATH', 'VIRTUAL_ENV', 'EQUION_WHO')}}})
        elif op == 'docs':   # 설명서 (D251 — equion 0.10.1)
            say({'id': rid, 'ok': True, 'result': {'equion': '9.9.9', 'docs': [
                {'file': 'manual.md', 'title': 'Equion 사용설명서', 'text': '# Equion 사용설명서\\n\\n[따라하기](follow.md)'},
                {'file': 'follow.md', 'title': '따라하기', 'text': '# 따라하기\\n\\n[설치](https://github.com/samiblog/equion/blob/v9.9.9/docs/start/install.md)'}]}})
        elif op == 'run' and args.get('action') == 'boom':
            say({'id': rid, 'ok': False, 'error': '파일이 그사이 바뀌었습니다', 'kind': 'conflict', 'detail': 'x' * 9000})
        else:
            say({'id': 999, 'ok': True, 'result': 'stray'})   # 다른 id 는 건너뛴다
            say({'id': rid, 'ok': True, 'result': {'op': op, 'args': args}})
''')


@pytest.fixture
def fake(tmp_path, monkeypatch):
    script = tmp_path / 'fake_equion.py'
    script.write_text(FAKE, encoding='utf-8')
    made = []

    def make(root: Path, mode: str = '') -> equion.Worker:
        monkeypatch.setenv('FAKE_MODE', mode)
        w = equion.Worker(root, command=[sys.executable, '-I', str(script)])
        made.append(w)
        return w
    yield make
    for w in made:
        w.stop()


def register(**over) -> Path:
    path = equion.addon_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {'name': 'equion', 'tab': 'Equion', 'exe': sys.executable, 'version': '0.10.0', 'protocol': 1} | over
    path.write_text(json.dumps(data), encoding='utf-8')
    return path


# ---- 등록 -----------------------------------------------------------------------------

def test_no_registration_means_no_tab():
    assert equion.registration() is None
    assert equion.status() == {'registered': False}


def test_good_registration():
    register(tab='이콴')
    st = equion.status()
    assert st == {'registered': True, 'ok': True, 'tab': '이콴', 'version': '0.10.0', 'protocol': 1}


@pytest.mark.parametrize('over', [
    {'name': 'other'}, {'exe': 'equion'}, {'exe': 'equion.exe'}, {'exe': '\\\\server\\share\\equion.exe'}, {'exe': None}, {'exe': 3},
    {'exe': str(Path(sys.executable).with_name('없는-equion.exe'))},
])
def test_bad_registration_is_a_problem_not_a_crash(over):
    register(**over)
    st = equion.status()
    assert st['registered'] and st['ok'] is False and 'equion lectern install' in st['problem'] or '다시 설치' in st['problem']


def test_broken_registration_file():
    path = equion.addon_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{ 깨짐', encoding='utf-8')
    assert equion.status()['ok'] is False
    path.write_text('[1, 2]', encoding='utf-8')
    assert equion.status()['ok'] is False


@pytest.mark.skipif(os.name != 'nt', reason='Windows 에서만 .exe 를 요구한다')
def test_registration_wants_an_exe(tmp_path):
    script = write(tmp_path / 'equion.cmd', '@echo off\n')
    register(exe=str(script))
    assert '.exe' in equion.status()['problem']


@pytest.mark.parametrize('args,ok', [
    (['-I', '-m', 'equion'], True), (['-m', 'equion'], False), (['-I', '-m', 'equion', '-c'], False), (['-c', 'print(1)'], False),
    ('-I -m equion', False), ([], False),
])
def test_module_args_only_the_one_form(tmp_path, args, ok):
    py = tmp_path / 'runtime' / ('python.exe' if os.name == 'nt' else 'python')
    write(py, '')
    register(exe=str(py), args=args)
    st = equion.status()
    assert st['ok'] is ok, st
    if ok:
        assert equion.Worker(tmp_path)._cmd() == [str(py), '-I', '-m', 'equion', 'serve', '--stdio', str(tmp_path)]


def test_module_args_need_python(tmp_path):
    other = write(tmp_path / ('equion.exe' if os.name == 'nt' else 'equion'), '')
    register(exe=str(other), args=['-I', '-m', 'equion'])
    assert equion.status()['ok'] is False


def test_plain_registration_has_no_args(tmp_path):
    register()
    assert equion.Worker(tmp_path)._cmd() == [sys.executable, 'serve', '--stdio', str(tmp_path)]


def test_long_tab_name_falls_back():
    register(tab='x' * 50)
    assert equion.status()['tab'] == 'Equion'


def test_unregistered_worker_says_how_to_register(tmp_path):
    w = equion.Worker(tmp_path)
    with pytest.raises(equion.EquionError) as err:
        w.call('list', {})
    assert err.value.kind == 'missing' and 'equion lectern install' in err.value.message


# ---- 작업 프로세스 ---------------------------------------------------------------------

def test_worker_starts_once_and_answers(tmp_path, fake, monkeypatch):
    monkeypatch.setenv('PYTHONPATH', 'C:/lectern-build')
    monkeypatch.setenv('VIRTUAL_ENV', 'C:/venv')
    w = fake(tmp_path)
    a = w.call('list', {})
    b = w.call('list', {})
    assert a['files'] == [{'path': 'a.equion', 'revision': 3}] and a['root'] == str(tmp_path)
    assert (a['n'], b['n']) == (1, 2)   # 같은 프로세스 (hello 는 세지 않는다)
    assert a['env'] == {'PYTHONPATH': None, 'VIRTUAL_ENV': None, 'EQUION_WHO': 'lectern'}   # Lectern 의 Python 설정이 새지 않는다
    assert w.info['equion'] == '9.9.9' and w.info['compatible'] is True and w.info['who'] == 'lectern'


def test_worker_skips_stray_ids(tmp_path, fake):
    w = fake(tmp_path)
    assert w.call('outline', {'path': 'a.equion'}) == {'op': 'outline', 'args': {'path': 'a.equion'}}


def test_worker_error_keeps_kind_and_process(tmp_path, fake):
    w = fake(tmp_path)
    with pytest.raises(equion.EquionError) as err:
        w.call('run', {'action': 'boom'})
    assert err.value.kind == 'conflict' and w.alive
    assert w.call('list', {})['n'] == 2


def test_incompatible_equion_is_refused(tmp_path, fake):
    w = fake(tmp_path, 'old')
    with pytest.raises(equion.EquionError) as err:
        w.call('list', {})
    assert err.value.kind == 'old' and '새 판' in err.value.message and not w.alive


@pytest.mark.parametrize('mode,kind', [('die', 'gone'), ('garbage', 'gone'), ('noready', 'input')])
def test_broken_worker_is_reported(tmp_path, fake, mode, kind):
    w = fake(tmp_path, mode)
    with pytest.raises(equion.EquionError) as err:
        w.call('list', {})
    assert err.value.kind == kind and not w.alive


def test_silent_worker_times_out_and_restarts(tmp_path, fake, monkeypatch):
    w = fake(tmp_path, 'silent')
    with pytest.raises(equion.EquionError) as err:
        w.call('list', {}, timeout=1.5)
    assert err.value.kind == 'gone' and '초 안에' in err.value.message and not w.alive
    monkeypatch.setenv('FAKE_MODE', '')
    assert w.call('list', {})['n'] == 1   # 다음 요청 때 새로 뜬다


def test_workers_one_per_project(tmp_path, fake):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    ws = equion.Workers(factory=fake)
    wa = ws.get('p1', a)
    assert ws.get('p1', a) is wa and ws.get('p2', b) is not wa
    wa.call('list', {})
    assert wa.alive
    assert ws.stop('p1') and not wa.alive and not ws.stop('p1')
    wb = ws.get('p2', b)
    wb.call('list', {})
    ws.stop_all()
    assert not wb.alive


# ---- 요청 거르기 -----------------------------------------------------------------------

@pytest.fixture
def root(tmp_path) -> Path:
    r = (tmp_path / 'proj').resolve()
    write(r / '분석' / '소비.equion', '{}')
    write(r / '.숨김' / 'x.equion', '{}')
    write(r / 'a.md')
    return r


@pytest.mark.parametrize('op,args', [
    ('outline', {'path': '분석/소비.equion'}), ('view', {'path': '분석\\소비.equion', 'name': 'eq1'}), ('list', {}),
    ('list', {'folder': '분석'}), ('catalog', {}), ('new', {'path': '분석/새.equion'}), ('new', {'path': '새.equion'}), ('docs', {}),
])
def test_check_args_passes_good_requests(root, op, args):
    got = equion.check_args(root, op, args)
    assert '\\' not in got.get('path', '')


@pytest.mark.parametrize('op,args,kind', [
    ('hello', {}, 'denied'), ('bye', {}, 'denied'), ('exec', {}, 'denied'), ('', {}, 'denied'),
    ('outline', [], 'input'), ('outline', {}, 'input'), ('outline', {'path': '  '}, 'input'), ('outline', {'path': 3}, 'input'),
    ('outline', {'path': 'a.md'}, 'denied'), ('outline', {'path': '../밖.equion'}, 'denied'), ('outline', {'path': 'C:/x.equion'}, 'denied'),
    ('outline', {'path': '\\\\server\\s\\x.equion'}, 'denied'), ('outline', {'path': '.숨김/x.equion'}, 'denied'),
    ('run', {'path': '../../x.equion', 'action': 'est'}, 'denied'), ('new', {'path': '없는폴더/x.equion'}, 'denied'),
    ('new', {'path': '.x.equion'}, 'denied'), ('new', {'path': '../x.equion'}, 'denied'), ('list', {'folder': '../'}, 'denied'),
    ('docs', {'name': 'manual'}, 'input'), ('docs', [], 'input'),
])
def test_check_args_refuses(root, op, args, kind):
    with pytest.raises(equion.EquionError) as err:
        equion.check_args(root, op, args)
    assert err.value.kind == kind


# ---- API ------------------------------------------------------------------------------

@pytest.fixture
def app_state(root, fake):
    st = AppState(Config(), mode='browser')
    st.open(root)
    st.equion = equion.Workers(factory=fake)
    yield st
    st.close()


def test_api_docs_and_ops(root, fake):
    """설명서 (D251): 답의 ops 가 그 equion 이 받는 요청 — docs 가 있을 때만 화면이 '설명서' 단추를 보인다. docs 는 인자 없이만"""
    st = AppState(Config(), mode='browser')
    st.open(root)
    st.equion = equion.Workers(factory=lambda r: fake(r, 'docs'))
    try:
        client = create_app(st).test_client()
        r = client.post('/api/equion/call', json={'p': st.active, 'op': 'docs', 'args': {}})
        body = r.get_json()
        assert r.status_code == 200 and 'docs' in body['ops'] and [d['file'] for d in body['result']['docs']] == ['manual.md', 'follow.md']
        r = client.post('/api/equion/call', json={'p': st.active, 'op': 'docs', 'args': {'name': 'manual'}})
        assert r.status_code == 400 and r.get_json()['code'] == 'equion_input'
    finally:
        st.close()


def test_api_status_and_call(app_state):
    client = create_app(app_state).test_client()
    pid = app_state.active
    assert client.get('/api/equion/status').get_json() == {'registered': False}
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'outline', 'args': {'path': '분석/소비.equion'}})
    assert r.status_code == 200 and r.get_json() == {'result': {'op': 'outline', 'args': {'path': '분석/소비.equion'}}, 'equion': '9.9.9', 'ops': []}
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'run', 'args': {'path': '분석/소비.equion', 'action': 'boom'}})
    body = r.get_json()
    assert r.status_code == 409 and body['kind'] == 'conflict' and body['code'] == 'equion_conflict' and len(body['detail']) == 4000
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'outline', 'args': {'path': '../x.equion'}})
    assert r.status_code == 403 and r.get_json()['code'] == 'equion_denied'
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'hello', 'args': {}})
    assert r.status_code == 403
    assert client.post('/api/equion/stop', json={'p': pid}).get_json() == {'stopped': True}
    assert client.post('/api/equion/stop', json={'p': pid}).get_json() == {'stopped': False}
    assert client.post('/api/equion/call', json={'p': 'nope', 'op': 'list', 'args': {}}).status_code == 404


def test_api_readonly_project_does_not_change_files(app_state):
    client = create_app(app_state).test_client()
    project = app_state.get(app_state.active)
    project.readonly = True
    for op, args in (('run', {'path': '분석/소비.equion', 'action': 'est'}), ('new', {'path': '새.equion'})):
        r = client.post('/api/equion/call', json={'p': project.id, 'op': op, 'args': args})
        assert r.status_code == 403 and r.get_json()['kind'] == 'denied'
    assert client.post('/api/equion/call', json={'p': project.id, 'op': 'outline', 'args': {'path': '분석/소비.equion'}}).status_code == 200


def test_closing_the_tab_stops_the_worker(app_state):
    client = create_app(app_state).test_client()
    pid = app_state.active
    client.post('/api/equion/call', json={'p': pid, 'op': 'list', 'args': {}})
    w = app_state.equion.get(pid, app_state.get(pid).root)
    assert w.alive
    app_state.close_tab(pid)
    assert not w.alive


# ---- 원격 모드 (D250 — remote_terminal 을 켠 때만) --------------------------------------

RHOST, RUSER, RTOKEN = 'lectern.example.com', 'me@example.com', 'page-token'


def remote_headers() -> dict[str, str]:
    import base64

    def enc(d: object) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b'=').decode()
    return {'Host': RHOST, remote.HEADER: f"{enc({'alg': 'RS256'})}.{enc({'email': RUSER})}.sig",
            'Origin': f'https://{RHOST}', 'X-Token': RTOKEN}


@pytest.mark.parametrize('terminal', [False, True])
def test_remote_mode_follows_remote_terminal(root, fake, terminal):
    """원격 모드: remote_terminal 이 꺼져 있으면 탭(등록 없음)도 요청도 없고, 켜면 집 PC 에서와 같다 — 요청 거르기는 그대로"""
    register()
    path = config_dir() / 'remote' / 'config.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'remote_host': RHOST, 'remote_users': [RUSER], 'remote_roots': [str(root)], 'remote_terminal': terminal}), encoding='utf-8')
    st = AppState(Config(path), mode='remote')
    st.token = RTOKEN
    st.open(root)
    st.equion = equion.Workers(factory=fake)
    try:
        c = create_app(st).test_client()
        h = remote_headers()
        got = c.get('/api/equion/status', headers=h).get_json()
        r = c.post('/api/equion/call', json={'p': st.active, 'op': 'outline', 'args': {'path': '분석/소비.equion'}}, headers=h)
        if terminal:
            assert got['registered'] is True
            assert r.status_code == 200 and r.get_json()['result'] == {'op': 'outline', 'args': {'path': '분석/소비.equion'}}
            bad = c.post('/api/equion/call', json={'p': st.active, 'op': 'outline', 'args': {'path': '../x.equion'}}, headers=h)
            assert bad.status_code == 403 and bad.get_json()['code'] == 'equion_denied'
        else:
            assert got == {'registered': False}
            assert r.status_code == 403 and 'remote_terminal' in r.get_json()['error']
            assert not st.equion.get(st.active, st.get(st.active).root).alive   # 작업 프로세스를 띄우지 않았다
    finally:
        st.close()
