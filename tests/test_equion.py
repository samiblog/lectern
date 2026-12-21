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
        if op == 'hello' and mode == 'v3':   # 객체 중심 (D255 — equion 0.12): 요청 다섯과 명령 줄의 안내 글
            say({'id': rid, 'ok': True, 'result': {'equion': '9.9.9', 'protocol': 2, 'compatible': True, 'ui': args.get('ui'),
                 'ops': ['hello', 'list', 'outline', 'run', 'screen', 'form', 'objects', 'verbs', 'line', 'complete', 'history'],
                 'quick': {'placeholder': '빠른 실행', 'help': '?', 'complete': True, 'history': True}, 'prompts': {'objects': '@{path} 의 {names}'}}})
        elif op == 'run' and mode == 'v3':
            time.sleep(1.5)
            say({'id': rid, 'ok': True, 'result': {'md': '# 오래', 'changed': False}})
        elif op == 'hello' and mode == 'v2':   # 판 2 (D252 — equion 0.11): 화면 낱말을 받고 쓸 것·요청 글을 알린다
            two = args.get('protocol') == 2
            say({'id': rid, 'ok': True, 'result': {'equion': '9.9.9', 'protocol': 2 if two else 1, 'compatible': True, 'supported': [1, 2],
                 'ops': ['hello', 'list', 'outline', 'catalog', 'view', 'run', 'new', 'check', 'docs', 'screen', 'form'],
                 **({'ui': args.get('ui'), 'prompts': {'file': '파일 @{path} 로', 'object': '@{path} 의 {name}', 'start': '시작'}} if two else {})}})
        elif op == 'hello' and mode == 'v1only':   # equion 0.10.x: ui 는 모르는 인자(input), 판 2 는 맞지 않음
            if 'ui' in args:
                say({'id': rid, 'ok': False, 'error': '모르는 인자: ui', 'kind': 'input'})
            else:
                one = args.get('protocol') == 1
                say({'id': rid, 'ok': True, 'result': {'equion': '0.10.1', 'protocol': 1, 'compatible': one, 'supported': [1],
                     'message': '' if one else 'Lectern 을 올리세요', 'hellos': n}})
        elif op == 'hello':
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


def test_worker_speaks_protocol_2_with_new_equion(tmp_path, fake):
    """판 2 (D252): hello 에 판 2 와 화면 낱말 — equion 이 맞다고 하면 판 2, 요청 글·받는 요청을 기억한다"""
    w = fake(tmp_path, 'v2')
    w.call('list', {})
    assert w.info['protocol'] == 2 and w.info['ui'] == equion.UI and w.info['prompts']['file'] == '파일 @{path} 로'
    assert {'screen', 'form'} <= set(w.info['ops'])


@pytest.mark.parametrize('mode', ['v1only', ''])
def test_worker_falls_back_to_protocol_1_with_old_equion(tmp_path, fake, mode):
    """equion 0.10.x 는 ui 를 모르는 인자로 거절한다 — 판 1 로 다시 인사해 예전처럼 쓴다 (화면은 판 1 화면)"""
    w = fake(tmp_path, mode)
    assert w.call('list', {})['files'] and w.info['protocol'] == 1 and w.info['compatible'] is True and w.alive
    assert 'prompts' not in w.info


@pytest.mark.parametrize('reg,want', [(None, 2), ({'protocol': 1}, 1), ({'protocol': 2}, 2), ({'protocol': 7}, 2),
                                      ({'protocol': 0}, 2), ({'protocol': True}, 2), ({'protocol': '1'}, 2), ({'protocol': None}, 2)])
def test_wanted_protocol_follows_registration(reg, want):
    """먼저 청할 판 — 등록에 적힌 판이 더 낮으면 그것 (옛 equion 을 등록했으면 첫 인사부터 판 1)"""
    assert equion.wanted_protocol(reg) == want


def test_ui_vocabulary_matches_the_screen():
    """화면 낱말은 둘이 같아야 한다 — Lectern 이 equion 에 알리는 것(equion.UI)과 화면이 그리는 것(equiondata.js 의 V2_UI)"""
    text = (Path(__file__).resolve().parents[1] / 'web' / 'js' / 'equiondata.js').read_text(encoding='utf-8')
    line = next(x for x in text.splitlines() if x.startswith('export const V2_UI = '))
    assert json.loads(line.split('=', 1)[1].strip().rstrip(';')) == equion.UI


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
    # 판 2 (D252) — 파일 없는 화면·폼·프로젝트 동작, 폼의 값
    ('screen', {}), ('screen', {'name': 'start', 'context': {'folder': '분석'}}), ('form', {'action': 'new', 'values': {'source': 'example'}}),
    ('form', {'action': 'est', 'path': '분석/소비.equion', 'values': {'a:name': 'eq1', 'o:lags': 4}, 'changed': 'a:name', 'context': {'name': ''}}),
    ('run', {'action': 'new', 'values': {'source': 'data', 'data': '자료/a.csv', 'x': None, 'y': True, 'z': ['a', 'b']}}),
    ('run', {'path': '분석/소비.equion', 'action': 'est', 'values': {'a:name': 'eq1'}, 'revision': 3}),
    # 객체 중심 (D255) — 객체 목록, 고른 것으로 할 일, 객체 화면, 명령 줄, 제안, 한 일
    ('objects', {'path': '분석/소비.equion'}), ('verbs', {'path': '분석\\소비.equion', 'names': ['Y', 'nara:s1']}), ('verbs', {'path': '분석/소비.equion', 'names': []}),
    ('screen', {'name': 'object', 'context': {'path': '분석\\소비.equion', 'names': ['Y', 'CP']}}), ('screen', {'name': 'object', 'context': {'path': '분석/소비.equion', 'names': []}}),
    ('line', {'path': '분석/소비.equion', 'text': 'ls CP c Y', 'revision': 3}), ('line', {'path': '분석/소비.equion', 'text': '? est', 'dry': True}),
    ('line', {'path': '분석/소비.equion', 'text': 'x = 1', 'revision': None}),
    ('complete', {'path': '분석/소비.equion', 'text': 'ls C', 'cursor': 4, 'history': ['ls CP c Y']}), ('complete', {'path': '분석/소비.equion', 'text': ''}),
    ('history', {'path': '분석/소비.equion'}), ('history', {'path': '분석/소비.equion', 'limit': 200}),
])
def test_check_args_passes_good_requests(root, op, args):
    got = equion.check_args(root, op, args)
    assert '\\' not in got.get('path', '') and '\\' not in got.get('context', {}).get('path', '')


@pytest.mark.parametrize('op,args,kind', [
    ('hello', {}, 'denied'), ('bye', {}, 'denied'), ('exec', {}, 'denied'), ('', {}, 'denied'),
    ('outline', [], 'input'), ('outline', {}, 'input'), ('outline', {'path': '  '}, 'input'), ('outline', {'path': 3}, 'input'),
    ('outline', {'path': 'a.md'}, 'denied'), ('outline', {'path': '../밖.equion'}, 'denied'), ('outline', {'path': 'C:/x.equion'}, 'denied'),
    ('outline', {'path': '\\\\server\\s\\x.equion'}, 'denied'), ('outline', {'path': '.숨김/x.equion'}, 'denied'),
    ('run', {'path': '../../x.equion', 'action': 'est'}, 'denied'), ('new', {'path': '없는폴더/x.equion'}, 'denied'),
    ('new', {'path': '.x.equion'}, 'denied'), ('new', {'path': '../x.equion'}, 'denied'), ('list', {'folder': '../'}, 'denied'),
    ('docs', {'name': 'manual'}, 'input'), ('docs', [], 'input'),
    ('form', {'action': 'est', 'path': '../x.equion'}, 'denied'), ('form', {'action': 'est', 'path': 'a.md'}, 'denied'),
    ('form', {'action': 'new', 'values': '글'}, 'input'), ('form', {'action': 'new', 'values': {'a': {'b': 1}}}, 'input'),
    ('form', {'action': 'new', 'values': {'a': [1, 2]}}, 'input'), ('form', {'action': 'new', 'context': {'f': ['x']}}, 'input'),
    ('run', {'action': 'new', 'values': {'t': 'x' * 300_000}}, 'input'), ('screen', {'path': '../x.equion'}, 'input'),
    # 객체 중심 (D255) — 정한 칸과 꼴만, 화면의 문맥 속 경로도 본다
    ('objects', {}, 'input'), ('objects', {'path': '../x.equion'}, 'denied'), ('objects', {'path': '분석/소비.equion', 'x': 1}, 'input'),
    ('verbs', {'path': '분석/소비.equion'}, 'input'), ('verbs', {'path': '분석/소비.equion', 'names': 'Y'}, 'input'), ('verbs', {'path': '분석/소비.equion', 'names': ['']}, 'input'),
    ('verbs', {'path': '분석/소비.equion', 'names': [1]}, 'input'), ('verbs', {'path': '분석/소비.equion', 'names': ['x'] * 501}, 'input'),
    ('screen', {'name': 'object', 'context': {'path': '../x.equion', 'names': []}}, 'denied'), ('screen', {'name': 'object', 'context': {'path': 'a.md'}}, 'denied'),
    ('screen', {'name': 'object', 'context': {'path': '분석/소비.equion', 'names': [['Y']]}}, 'input'), ('screen', {'context': ['x']}, 'input'),
    ('form', {'action': 'est', 'path': '분석/소비.equion', 'context': {'names': ['Y']}}, 'input'),
    ('line', {'path': '../x.equion', 'text': 'ls'}, 'denied'), ('line', {'text': 'ls'}, 'input'), ('line', {'path': '분석/소비.equion'}, 'input'),
    ('line', {'path': '분석/소비.equion', 'text': 'a\nb'}, 'input'), ('line', {'path': '분석/소비.equion', 'text': 'x' * 4001}, 'input'),
    ('line', {'path': '분석/소비.equion', 'text': 'ls', 'dry': 'yes'}, 'input'), ('line', {'path': '분석/소비.equion', 'text': 'ls', 'revision': '3'}, 'input'),
    ('line', {'path': '분석/소비.equion', 'text': 'ls', 'who': 'claude'}, 'input'),
    ('complete', {'path': '분석/소비.equion', 'text': 'ls', 'cursor': -1}, 'input'), ('complete', {'path': '분석/소비.equion', 'text': 'ls', 'cursor': True}, 'input'),
    ('complete', {'path': '분석/소비.equion', 'text': 'ls', 'history': 'ls'}, 'input'), ('complete', {'path': '분석/소비.equion', 'text': 'ls', 'history': ['x'] * 201}, 'input'),
    ('history', {'path': '분석/소비.equion', 'limit': 0}, 'input'), ('history', {'path': '분석/소비.equion', 'limit': 'all'}, 'input'),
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


def test_api_protocol_2_screen_and_form(root, fake):
    """판 2 (D252): 답에 정한 규약 판과 요청 글 — 시작 화면·새 파일 폼은 경로 없이, 보기만 하는 프로젝트는 새 파일도 만들지 않는다"""
    st = AppState(Config(), mode='browser')
    st.open(root)
    st.equion = equion.Workers(factory=lambda r: fake(r, 'v2'))
    try:
        client = create_app(st).test_client()
        r = client.post('/api/equion/call', json={'p': st.active, 'op': 'screen', 'args': {'name': 'start'}})
        body = r.get_json()
        assert r.status_code == 200 and body['protocol'] == 2 and body['prompts']['object'] == '@{path} 의 {name}'
        assert body['result'] == {'op': 'screen', 'args': {'name': 'start'}}
        r = client.post('/api/equion/call', json={'p': st.active, 'op': 'form', 'args': {'action': 'new', 'values': {'source': 'empty'}}})
        assert r.status_code == 200 and r.get_json()['result']['args'] == {'action': 'new', 'values': {'source': 'empty'}}
        st.projects[st.active].readonly = True
        r = client.post('/api/equion/call', json={'p': st.active, 'op': 'run', 'args': {'action': 'new', 'values': {}}})
        assert r.status_code == 403 and r.get_json()['code'] == 'equion_denied'
    finally:
        st.close()


def test_quick_and_changing_requests():
    """치는 동안의 짧은 요청(제안·미리보기)과 파일을 고칠 수 있는 요청 (D255)"""
    assert equion.quick('complete', {}) and equion.quick('line', {'dry': True})
    assert not equion.quick('line', {}) and not equion.quick('history', {}) and not equion.quick('run', {})
    assert equion.changes_file('run', {}) and equion.changes_file('new', {}) and equion.changes_file('line', {'text': 'x = 1'})
    assert not equion.changes_file('line', {'dry': True}) and not equion.changes_file('complete', {}) and not equion.changes_file('objects', {})


def test_api_line_in_a_readonly_project_and_quick(root, fake):
    """명령 줄 (D255): 답에 안내 글(quick), 보기만 하는 프로젝트에서는 미리보기만"""
    st = AppState(Config(), mode='browser')
    st.open(root)
    st.equion = equion.Workers(factory=lambda r: fake(r, 'v3'))
    try:
        client = create_app(st).test_client()

        def call(op, **args):
            return client.post('/api/equion/call', json={'p': st.active, 'op': op, 'args': {'path': '분석/소비.equion', **args}})
        r = call('objects')
        assert r.status_code == 200 and r.get_json()['quick']['placeholder'] == '빠른 실행' and 'line' in r.get_json()['ops']
        assert call('line', text='ls CP c Y', revision=3).get_json()['result']['args'] == {'path': '분석/소비.equion', 'text': 'ls CP c Y', 'revision': 3}
        st.projects[st.active].readonly = True
        assert call('line', text='ls CP c Y').status_code == 403 and call('line', text='ls CP c Y', dry=True).status_code == 200
    finally:
        st.close()


def test_typing_does_not_wait_for_a_long_run(root, fake):
    """계산이 도는 동안 제안은 곧 busy — 줄 서서 기다리지 않는다. 계산은 그대로 끝난다 (D255)"""
    import threading
    import time
    w = fake(root, 'v3')
    w.call('objects', {'path': '분석/소비.equion'})
    done = []
    t = threading.Thread(target=lambda: done.append(w.call('run', {'action': 'est'})))
    t.start()
    time.sleep(0.2)
    began = time.monotonic()
    with pytest.raises(equion.EquionError) as err:
        w.call('complete', {'path': '분석/소비.equion', 'text': 'ls'}, wait=0.1)
    assert err.value.kind == 'busy' and time.monotonic() - began < 1
    t.join()
    assert done == [{'md': '# 오래', 'changed': False}]
    assert w.call('complete', {'path': '분석/소비.equion', 'text': 'ls'}, wait=0.1)['op'] == 'complete'


def test_api_lines_are_kept_per_project(app_state, tmp_path):
    """명령 줄에서 친 줄 (D255): 새것 먼저 50줄, 같은 줄은 하나로, 틀린 줄은 표시. 스크롤을 기억해도 남는다"""
    client = create_app(app_state).test_client()
    pid = app_state.active
    lines = lambda: client.get(f'/api/equion/lines?p={pid}').get_json()['lines']
    add = lambda line, **more: client.post('/api/equion/lines', json={'p': pid, 'line': line, **more})
    assert lines() == []
    add('ls CP c Y')
    add('lss CP', bad=True)
    assert add('  ls CP c Y ').get_json()['lines'] == [{'line': 'ls CP c Y'}, {'line': 'lss CP', 'bad': True}] == lines()
    for i in range(60):
        add(f'x{i} = Y')
    assert len(lines()) == 50 and lines()[0] == {'line': 'x59 = Y'}
    root = str(app_state.get(pid).root)
    app_state.config.remember_position(root, 'a.md', 3, ['a.md'])
    assert len(lines()) == 50 and Config().equion_lines(root) == lines()
    for bad in ('', '   ', 'a\nb', 'x' * 4001, None, 3):
        assert add(bad).status_code == 400
    assert client.get('/api/equion/lines?p=nope').status_code == 404
    other = write(tmp_path / 'other' / 'a.md').parent
    app_state.open(other)
    assert app_state.config.equion_lines(str(other)) == []


def test_broken_lines_in_the_config_are_dropped(tmp_path):
    root = os.path.normcase(str(tmp_path))
    path = tmp_path / 'config.json'
    path.write_text(json.dumps({'projects': {root: {'doc': None, 'equion_lines': ['x', {'line': ''}, {'line': 3}, {'line': 'ls', 'bad': 'no'}]}}}), encoding='utf-8')
    assert Config(path).equion_lines(str(tmp_path)) == [{'line': 'ls'}]


def test_api_status_and_call(app_state):
    client = create_app(app_state).test_client()
    pid = app_state.active
    assert client.get('/api/equion/status').get_json() == {'registered': False}
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'outline', 'args': {'path': '분석/소비.equion'}})
    assert r.status_code == 200 and r.get_json() == {'result': {'op': 'outline', 'args': {'path': '분석/소비.equion'}}, 'equion': '9.9.9', 'ops': [],
                                                     'protocol': 1, 'prompts': {}, 'quick': {}}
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


# ---- 스킬 (D253 — 설정 'AI 도구' 의 'Equion 스킬') ---------------------------------------------

def _skill(tmp_path: Path, name: str = 'equion', body: str = '본문') -> Path:
    d = tmp_path / 'skill'
    d.mkdir(exist_ok=True)
    (d / 'SKILL.md').write_text(f'---\nname: {name}\ndescription: 시험\n---\n\n# {name}\n\n{body}\n', encoding='utf-8')
    return d


def test_registration_skill_dir(tmp_path):
    src = _skill(tmp_path)
    register(skill=str(src), version='0.11.1')
    assert equion.registration()['skill'] == str(src)
    assert equion.addon_skills() == [{'name': 'equion', 'tab': 'Equion', 'version': '0.11.1', 'src': str(src)}]


@pytest.mark.parametrize('skill', [None, 3, 'skill', '\\\\server\\share\\skill', 'missing'])
def test_registration_without_a_good_skill_has_none(tmp_path, skill):
    """옛 equion(스킬 자리 없음) · 상대 경로 · UNC · SKILL.md 없는 폴더 — 스킬 줄이 없다 (탭은 그대로)"""
    over = {} if skill is None else {'skill': str(tmp_path / 'nothing') if skill == 'missing' else skill}
    register(**over)
    assert equion.registration()['skill'] is None
    assert equion.addon_skills() == []
    assert equion.status()['ok'] is True


def test_skill_name_from_its_front_matter(tmp_path):
    register(skill=str(_skill(tmp_path, name='equion-tools')))
    assert equion.addon_skills()[0]['name'] == 'equion-tools'
    register(skill=str(_skill(tmp_path, name='../밖')))   # 폴더 이름이 될 수 없는 이름 — 등록 이름으로
    assert equion.addon_skills()[0]['name'] == 'equion'


def test_broken_registration_has_no_skill(tmp_path):
    register(skill=str(_skill(tmp_path)), exe='equion.exe')
    assert equion.addon_skills() == []
