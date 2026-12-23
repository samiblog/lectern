"""equion 과 잇는 곳 (S1·S2): 쓸 equion 고르기(함께 든 것·등록), 작업 프로세스(가짜 equion 으로), 요청 거르기, API.

실제 equion 은 점검 묶음 studio/edges/ 가 띄운다 — 여기서는 규약만 흉내 내는 가짜 작업 프로세스로
뜨기·판 맞추기·시간 초과·끊김·이상한 답을 본다."""
from __future__ import annotations

import json
import os
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

from conftest import write
from lectern import extension, remote
from lectern.config import Config
from lectern.paths import config_dir
from lectern.server import create_app
from lectern.state import AppState
from studio import engine, routes
from studio.extension import Studio

FAKE = textwrap.dedent('''
    import json, os, queue, sys, threading, time
    mode = os.environ.get('FAKE_MODE', '')
    root = sys.argv[-1]
    def say(d):
        sys.stdout.write(json.dumps(d, ensure_ascii=False) + '\\n'); sys.stdout.flush()
    if mode == 'die':
        sys.exit(0)
    if mode == 'noready':
        say({'ready': False, 'error': '폴더가 없습니다', 'kind': 'input'}); sys.exit(3)
    say({'ready': True, 'protocol': 3, 'equion': '9.9.9', 'root': root, 'pid': os.getpid()})
    n = 0
    box = queue.Queue()
    threading.Thread(target=lambda: ([box.put(json.loads(x)) for x in sys.stdin], box.put(None)), daemon=True).start()
    while (req := box.get()) is not None:
        op, args, rid = req['op'], req.get('args') or {}, req['id']
        n += op != 'hello'
        if op == 'hello' and mode == 'v1only' and 'ui' in args:   # equion 0.10.x: ui 는 모르는 인자
            say({'id': rid, 'ok': False, 'error': '모르는 인자: ui', 'kind': 'input'})
        elif op == 'hello':
            ops = ['hello', 'list', 'outline', 'catalog', 'view', 'run', 'new', 'check', 'docs', 'screen', 'form']
            if mode != 'noobjects':   # equion 0.12 부터 — 객체 목록과 명령 줄
                ops += ['objects', 'verbs', 'line', 'complete', 'history']
                ops += ['values', 'undo', 'redo'] if mode != 'novalues' else []   # 0.13 부터 — 값 격자와 되돌리기
            ok = mode != 'old'
            say({'id': rid, 'ok': True, 'result': {'equion': '9.9.9', 'protocol': 3, 'compatible': ok, 'supported': [1, 2, 3], 'ops': ops, 'ui': args.get('ui'),
                 'message': '' if ok else 'equion 을 새 판으로 올리세요', 'who': os.environ.get('EQUION_WHO'),
                 'quick': {'placeholder': '빠른 실행', 'help': '?'}, 'prompts': {'file': '파일 @{path} 로', 'objects': '@{path} 의 {names}'}}})
        elif op == 'run' and mode == 'steps':   # 진행 줄과 멈춤 (S9 — 규약 판 3)
            for i in range(40):
                time.sleep(0.05)
                try:
                    c = box.get_nowait()
                except queue.Empty:
                    c = None
                if c and c['op'] == 'cancel' and c['args'] == {'id': rid}:
                    say({'id': c['id'], 'ok': True, 'result': {'id': rid, 'state': 'stopping'}})
                    say({'id': rid, 'ok': False, 'error': '멈췄습니다', 'kind': 'cancelled'})
                    break
                elif c:
                    box.put(c)
                say({'id': rid, 'progress': {'text': f'모형 풀이 — {i}', 'done': i, 'total': 40 if args.get('action') != 'open' else None, 'junk': 'x'}})
            else:
                say({'id': rid, 'ok': True, 'result': {'md': '# 끝', 'changed': False}})
        elif op == 'cancel':   # 이미 끝난 일
            say({'id': rid, 'ok': True, 'result': {'id': args.get('id'), 'state': 'none'}})
        elif op == 'run' and mode == 'stuck':   # 안에서 끊을 자리가 없는 계산
            time.sleep(60)
        elif op == 'run' and mode == 'slow':
            time.sleep(1.5)
            say({'id': rid, 'ok': True, 'result': {'md': '# 오래', 'changed': False}})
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
        elif op == 'line' and args.get('readonly') and args['text'].startswith('delete'):   # 보기만 하는 줄 (S6)
            say({'id': rid, 'ok': False, 'error': '파일을 고치는 줄입니다', 'kind': 'denied'})
        elif op == 'line' and args.get('readonly'):
            say({'id': rid, 'ok': True, 'result': {'args': args, 'changed': False}})
        elif op == 'run' and args.get('action') == 'edit':   # 틀린 칸 (S6)
            say({'id': rid, 'ok': False, 'error': '고치지 못한 칸 1개', 'kind': 'input', 'cells': [{'index': 1, 'name': 'CP', 'period': '2024Q4', 'why': '수가 아닙니다'}]})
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

    def make(root: Path, mode: str = '') -> engine.Worker:
        monkeypatch.setenv('FAKE_MODE', mode)
        w = engine.Worker(root, command=[sys.executable, '-I', str(script)])
        made.append(w)
        return w
    yield make
    for w in made:
        w.stop()


def register(**over) -> Path:
    path = engine.addon_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {'name': 'equion', 'tab': 'Equion', 'exe': sys.executable, 'version': '0.12.0', 'protocol': 2} | over
    path.write_text(json.dumps(data), encoding='utf-8')
    return path


# ---- 쓸 equion --------------------------------------------------------------------------

def test_no_equion_says_how_to_get_one():
    assert engine.registration() is None and engine.current() is None
    st = engine.status()
    assert st['ready'] is False and 'equion lectern install' in st['problem']


def test_good_registration():
    register()
    assert engine.status() == {'ready': True, 'version': '0.12.0', 'bundled': False}


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """설치 파일에 함께 든 equion 의 모양 (S4)"""
    base = tmp_path / 'res' / 'equion'
    write(base / 'runtime' / 'python.exe', '')
    write(base / 'bin' / 'equion.exe', '')
    write(base / 'skill' / 'SKILL.md', '---\nname: equion\n---\n\n# equion\n')
    write(base / 'bundle.json', json.dumps({'version': '0.12.0', 'protocol': 2, 'skill': 'skill'}))
    monkeypatch.setattr(engine, 'resource_dir', lambda: tmp_path / 'res')
    return base


def test_the_bundled_equion_comes_first(bundle, tmp_path):
    """함께 든 것을 쓴다 — 더 새 equion 이 따로 등록되어 있으면 알리기만 (S4)"""
    assert engine.status() == {'ready': True, 'version': '0.12.0', 'bundled': True}
    assert engine.Worker(tmp_path)._cmd() == [str(bundle / 'runtime' / 'python.exe'), '-I', '-m', 'equion', 'serve', '--stdio', str(tmp_path)]
    assert engine.skills() == [{'name': 'equion', 'tab': 'Equion', 'version': '0.12.0', 'src': str(bundle / 'skill')}]
    assert engine.path_dirs() == [str(bundle / 'bin')]
    register(version='0.11.1')
    assert 'newer' not in engine.status()
    register(version='0.12.10')
    assert engine.status() == {'ready': True, 'version': '0.12.0', 'bundled': True, 'newer': '0.12.10'}
    register(exe='equion.exe')   # 틀린 등록 — 함께 든 것을 쓰므로 상관없다
    assert engine.status()['ready'] is True


@pytest.mark.parametrize('broken', ['json', 'runtime'])
def test_a_broken_bundle_falls_back_to_the_registration(bundle, broken):
    (bundle / ('bundle.json' if broken == 'json' else 'runtime/python.exe')).unlink()
    assert engine.status()['ready'] is False
    register()
    assert engine.status() == {'ready': True, 'version': '0.12.0', 'bundled': False}


@pytest.mark.parametrize('over', [
    {'name': 'other'}, {'exe': 'equion'}, {'exe': 'equion.exe'}, {'exe': '\\\\server\\share\\equion.exe'}, {'exe': None}, {'exe': 3},
    {'exe': str(Path(sys.executable).with_name('없는-equion.exe'))},
])
def test_bad_registration_is_a_problem_not_a_crash(over):
    register(**over)
    st = engine.status()
    assert st['ready'] is False and ('equion lectern install' in st['problem'] or '다시 설치' in st['problem'])


def test_broken_registration_file():
    path = engine.addon_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{ 깨짐', encoding='utf-8')
    assert engine.status()['ready'] is False
    path.write_text('[1, 2]', encoding='utf-8')
    assert engine.status()['ready'] is False


@pytest.mark.skipif(os.name != 'nt', reason='Windows 에서만 .exe 를 요구한다')
def test_registration_wants_an_exe(tmp_path):
    script = write(tmp_path / 'equion.cmd', '@echo off\n')
    register(exe=str(script))
    assert '.exe' in engine.status()['problem']


@pytest.mark.parametrize('args,ok', [
    (['-I', '-m', 'equion'], True), (['-m', 'equion'], False), (['-I', '-m', 'equion', '-c'], False), (['-c', 'print(1)'], False),
    ('-I -m equion', False), ([], False),
])
def test_module_args_only_the_one_form(tmp_path, args, ok):
    py = tmp_path / 'runtime' / ('python.exe' if os.name == 'nt' else 'python')
    write(py, '')
    register(exe=str(py), args=args)
    st = engine.status()
    assert st['ready'] is ok, st
    if ok:
        assert engine.Worker(tmp_path)._cmd() == [str(py), '-I', '-m', 'equion', 'serve', '--stdio', str(tmp_path)]


def test_module_args_need_python(tmp_path):
    other = write(tmp_path / ('equion.exe' if os.name == 'nt' else 'equion'), '')
    register(exe=str(other), args=['-I', '-m', 'equion'])
    assert engine.status()['ready'] is False


def test_plain_registration_has_no_args(tmp_path):
    register()
    assert engine.Worker(tmp_path)._cmd() == [sys.executable, 'serve', '--stdio', str(tmp_path)]


def test_unregistered_worker_says_how_to_register(tmp_path):
    w = engine.Worker(tmp_path)
    with pytest.raises(engine.EquionError) as err:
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
    with pytest.raises(engine.EquionError) as err:
        w.call('run', {'action': 'boom'})
    assert err.value.kind == 'conflict' and w.alive
    assert w.call('list', {})['n'] == 2


def test_incompatible_equion_is_refused(tmp_path, fake):
    w = fake(tmp_path, 'old')
    with pytest.raises(engine.EquionError) as err:
        w.call('list', {})
    assert err.value.kind == 'old' and engine.NEEDS in err.value.message and not w.alive


@pytest.mark.parametrize('mode,kind', [('die', 'gone'), ('garbage', 'gone'), ('noready', 'input')])
def test_broken_worker_is_reported(tmp_path, fake, mode, kind):
    w = fake(tmp_path, mode)
    with pytest.raises(engine.EquionError) as err:
        w.call('list', {})
    assert err.value.kind == kind and not w.alive


def test_silent_worker_times_out_and_restarts(tmp_path, fake, monkeypatch):
    w = fake(tmp_path, 'silent')
    with pytest.raises(engine.EquionError) as err:
        w.call('list', {}, timeout=1.5)
    assert err.value.kind == 'gone' and '초 안에' in err.value.message and not w.alive
    monkeypatch.setenv('FAKE_MODE', '')
    assert w.call('list', {})['n'] == 1   # 다음 요청 때 새로 뜬다


def test_worker_introduces_the_screen(tmp_path, fake):
    """hello 에 규약 판과 화면 낱말 — equion 의 답(요청 글·명령 줄의 안내 글)을 기억한다"""
    w = fake(tmp_path)
    w.call('list', {})
    assert w.info['protocol'] == engine.PROTOCOL and w.info['ui'] == engine.UI and w.info['prompts']['file'] == '파일 @{path} 로'
    assert w.info['quick']['placeholder'] == '빠른 실행'


@pytest.mark.parametrize('mode', ['v1only', 'noobjects', 'novalues'])
def test_an_equion_without_objects_is_too_old(tmp_path, fake, mode):
    """객체 목록·명령 줄(0.11 까지)이나 값 격자(0.12)가 없는 equion 으로는 분석 공간을 그릴 수 없다 — 어느 판이 필요한지 말한다"""
    w = fake(tmp_path, mode)
    with pytest.raises(engine.EquionError) as err:
        w.call('list', {})
    assert err.value.kind == 'old' and engine.NEEDS in err.value.message and not w.alive


def test_ui_vocabulary_matches_the_screen():
    """화면 낱말은 둘이 같아야 한다 — Lectern 이 equion 에 알리는 것(engine.UI)과 화면이 그리는 것(data.js 의 V2_UI)"""
    text = (Path(__file__).resolve().parents[1] / 'web' / 'js' / 'data.js').read_text(encoding='utf-8')
    line = next(x for x in text.splitlines() if x.startswith('export const V2_UI = '))
    assert json.loads(line.split('=', 1)[1].strip().rstrip(';')) == engine.UI


def test_workers_one_per_project(tmp_path, fake):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    ws = engine.Workers(factory=fake)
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
    ('run', {'action': 'an:hist', 'path': '분석/소비.equion', 'values': {'a:name': 'CP'}, 'context': {'names': ['CP']}}),
    ('run', {'action': 'new', 'values': {'source': 'data', 'data': '자료/a.csv', 'x': None, 'y': True, 'z': ['a', 'b']}}),
    ('run', {'path': '분석/소비.equion', 'action': 'est', 'values': {'a:name': 'eq1'}, 'revision': 3}),
    # 객체 중심 (옛 D255) — 객체 목록, 고른 것으로 할 일, 객체 화면, 명령 줄, 제안, 한 일
    ('objects', {'path': '분석/소비.equion'}), ('verbs', {'path': '분석\\소비.equion', 'names': ['Y', 'nara:s1']}), ('verbs', {'path': '분석/소비.equion', 'names': []}),
    ('screen', {'name': 'object', 'context': {'path': '분석\\소비.equion', 'names': ['Y', 'CP']}}), ('screen', {'name': 'object', 'context': {'path': '분석/소비.equion', 'names': []}}),
    ('line', {'path': '분석/소비.equion', 'text': 'ls CP c Y', 'revision': 3}), ('line', {'path': '분석/소비.equion', 'text': '? est', 'dry': True}),
    ('line', {'path': '분석/소비.equion', 'text': 'x = 1', 'revision': None}),
    ('complete', {'path': '분석/소비.equion', 'text': 'ls C', 'cursor': 4, 'history': ['ls CP c Y']}), ('complete', {'path': '분석/소비.equion', 'text': ''}),
    ('history', {'path': '분석/소비.equion'}), ('history', {'path': '분석/소비.equion', 'limit': 200}),
    # 값 격자 (S6) — 이름이 없으면 시리즈 모두, 음수는 끝에서
    ('values', {'path': '분석\\소비.equion', 'names': ['Y', 'dlog(CP)'], 'start': -40}), ('values', {'path': '분석/소비.equion'}), ('values', {'path': '분석/소비.equion', 'names': [], 'start': 250, 'count': 250}),
    ('run', {'path': '분석/소비.equion', 'action': 'edit', 'revision': 8, 'opts': {'extend': True}, 'args': {'cells': [{'name': 'CP', 'period': '2019Q4', 'value': '1,234.5'}]}}),
    # 되돌리기 (S8) — 어느 내용에서인지 꼭 말한다
    ('undo', {'path': '분석\\소비.equion', 'revision': 8}), ('redo', {'path': '분석/소비.equion', 'revision': 0}),
])
def test_check_args_passes_good_requests(root, op, args):
    got = engine.check_args(root, op, args)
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
    # 객체 중심 (옛 D255) — 정한 칸과 꼴만, 화면의 문맥 속 경로도 본다
    ('objects', {}, 'input'), ('objects', {'path': '../x.equion'}, 'denied'), ('objects', {'path': '분석/소비.equion', 'x': 1}, 'input'),
    ('verbs', {'path': '분석/소비.equion'}, 'input'), ('verbs', {'path': '분석/소비.equion', 'names': 'Y'}, 'input'), ('verbs', {'path': '분석/소비.equion', 'names': ['']}, 'input'),
    ('verbs', {'path': '분석/소비.equion', 'names': [1]}, 'input'), ('verbs', {'path': '분석/소비.equion', 'names': ['x'] * 501}, 'input'),
    ('screen', {'name': 'object', 'context': {'path': '../x.equion', 'names': []}}, 'denied'), ('screen', {'name': 'object', 'context': {'path': 'a.md'}}, 'denied'),
    ('screen', {'name': 'object', 'context': {'path': '분석/소비.equion', 'names': [['Y']]}}, 'input'), ('screen', {'context': ['x']}, 'input'),
    ('form', {'action': 'est', 'path': '분석/소비.equion', 'context': {'names': ['Y']}}, 'input'), ('run', {'action': 'an:hist', 'path': '분석/소비.equion', 'context': {'names': [1]}}, 'input'),
    ('line', {'path': '../x.equion', 'text': 'ls'}, 'denied'), ('line', {'text': 'ls'}, 'input'), ('line', {'path': '분석/소비.equion'}, 'input'),
    ('line', {'path': '분석/소비.equion', 'text': 'a\nb'}, 'input'), ('line', {'path': '분석/소비.equion', 'text': 'x' * 4001}, 'input'),
    ('line', {'path': '분석/소비.equion', 'text': 'ls', 'dry': 'yes'}, 'input'), ('line', {'path': '분석/소비.equion', 'text': 'ls', 'revision': '3'}, 'input'),
    ('line', {'path': '분석/소비.equion', 'text': 'ls', 'who': 'claude'}, 'input'),
    ('complete', {'path': '분석/소비.equion', 'text': 'ls', 'cursor': -1}, 'input'), ('complete', {'path': '분석/소비.equion', 'text': 'ls', 'cursor': True}, 'input'),
    ('complete', {'path': '분석/소비.equion', 'text': 'ls', 'history': 'ls'}, 'input'), ('complete', {'path': '분석/소비.equion', 'text': 'ls', 'history': ['x'] * 201}, 'input'),
    ('history', {'path': '분석/소비.equion', 'limit': 0}, 'input'), ('history', {'path': '분석/소비.equion', 'limit': 'all'}, 'input'),
    ('values', {'names': ['Y']}, 'input'), ('values', {'path': '../x.equion'}, 'denied'), ('values', {'path': '분석/소비.equion', 'names': 'Y'}, 'input'),
    ('values', {'path': '분석/소비.equion', 'start': '0'}, 'input'), ('values', {'path': '분석/소비.equion', 'count': -1}, 'input'), ('values', {'path': '분석/소비.equion', 'count': True}, 'input'),
    ('values', {'path': '분석/소비.equion', 'readonly': True}, 'input'), ('line', {'path': '분석/소비.equion', 'text': 'ls', 'readonly': True}, 'input'),
    ('run', {'path': '../x.equion', 'action': 'edit', 'args': {'cells': []}}, 'denied'),
    ('undo', {'path': '분석/소비.equion'}, 'input'), ('undo', {'path': '분석/소비.equion', 'revision': None}, 'input'), ('undo', {'path': '분석/소비.equion', 'revision': True}, 'input'),
    ('redo', {'path': '분석/소비.equion', 'revision': 3, 'who': 'claude'}, 'input'), ('undo', {'path': '../x.equion', 'revision': 3}, 'denied'), ('redo', {'revision': 3}, 'input'),
])
def test_check_args_refuses(root, op, args, kind):
    with pytest.raises(engine.EquionError) as err:
        engine.check_args(root, op, args)
    assert err.value.kind == kind


# ---- API ------------------------------------------------------------------------------

@pytest.fixture
def studio(fake, monkeypatch):
    """Studio 를 꽂은 앱 — equion 은 가짜로 (mode 는 가짜 equion 의 버릇)"""
    made = []

    def make(mode: str = '', config: Config | None = None, app_mode: str = 'browser') -> AppState:
        ext = Studio()
        ext.workers = engine.Workers(factory=lambda r: fake(r, mode))
        monkeypatch.setattr(extension, 'current', ext)
        st = AppState(config or Config(), mode=app_mode)
        made.append(st)
        return st
    yield make
    for st in made:
        st.close()


@pytest.fixture
def app_state(root, studio):
    st = studio()
    st.open(root)
    return st


def test_api_docs(app_state):
    """설명서 (옛 D251): 인자 없이만"""
    client = create_app(app_state).test_client()
    r = client.post('/api/equion/call', json={'p': app_state.active, 'op': 'docs', 'args': {}})
    assert r.status_code == 200 and [d['file'] for d in r.get_json()['result']['docs']] == ['manual.md', 'follow.md']
    r = client.post('/api/equion/call', json={'p': app_state.active, 'op': 'docs', 'args': {'name': 'manual'}})
    assert r.status_code == 400 and r.get_json()['code'] == 'equion_input'


def test_api_screen_and_form(app_state):
    """시작 화면·새 파일 폼은 경로 없이, 보기만 하는 프로젝트는 새 파일도 만들지 않는다"""
    client = create_app(app_state).test_client()
    pid = app_state.active
    body = client.post('/api/equion/call', json={'p': pid, 'op': 'screen', 'args': {'name': 'start'}}).get_json()
    assert body['prompts']['objects'] == '@{path} 의 {names}' and body['result'] == {'op': 'screen', 'args': {'name': 'start'}}
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'form', 'args': {'action': 'new', 'values': {'source': 'empty'}}})
    assert r.status_code == 200 and r.get_json()['result']['args'] == {'action': 'new', 'values': {'source': 'empty'}}
    app_state.projects[pid].readonly = True
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'run', 'args': {'action': 'new', 'values': {}}})
    assert r.status_code == 403 and r.get_json()['code'] == 'equion_denied'


def test_quick_and_changing_requests():
    """치는 동안의 짧은 요청(제안·미리보기)과 파일을 고칠 수 있는 요청 (옛 D255)"""
    assert engine.quick('complete', {}) and engine.quick('line', {'dry': True})
    assert not engine.quick('line', {}) and not engine.quick('history', {}) and not engine.quick('run', {})
    assert engine.changes_file('run', {}) and engine.changes_file('new', {}) and engine.changes_file('line', {'text': 'x = 1'})
    assert not engine.changes_file('line', {'dry': True}) and not engine.changes_file('complete', {}) and not engine.changes_file('objects', {})


def test_api_line_in_a_readonly_project_and_quick(app_state):
    """명령 줄 (옛 D255): 답에 안내 글(quick), 보기만 하는 프로젝트에서는 미리보기만"""
    client = create_app(app_state).test_client()

    def call(op, **args):
        return client.post('/api/equion/call', json={'p': app_state.active, 'op': op, 'args': {'path': '분석/소비.equion', **args}})
    r = call('objects')
    assert r.status_code == 200 and r.get_json()['quick']['placeholder'] == '빠른 실행'
    assert call('line', text='ls CP c Y', revision=3).get_json()['result']['args'] == {'path': '분석/소비.equion', 'text': 'ls CP c Y', 'revision': 3}
    app_state.projects[app_state.active].readonly = True
    assert call('line', text='ls CP c Y').status_code == 403 and call('line', text='ls CP c Y', dry=True).status_code == 200


def test_api_edit_says_which_cells_are_wrong(app_state):
    """값 고치기 (S6): 틀린 칸의 자리가 화면까지 간다 — 보기만 하는 프로젝트에서는 읽기만"""
    client = create_app(app_state).test_client()

    def call(op, **args):
        return client.post('/api/equion/call', json={'p': app_state.active, 'op': op, 'args': {'path': '분석/소비.equion', **args}})
    r = call('run', action='edit', args={'cells': [{'name': 'CP', 'period': '2024Q4', 'value': 'abc'}]})
    assert r.status_code == 400 and r.get_json()['code'] == 'equion_input' and r.get_json()['cells'] == [{'index': 1, 'name': 'CP', 'period': '2024Q4', 'why': '수가 아닙니다'}]
    assert call('run', action='boom').get_json()['cells'] == []
    app_state.projects[app_state.active].readonly = True
    assert call('values', names=['Y']).status_code == 200
    r = call('run', action='edit', args={'cells': []})
    assert r.status_code == 403 and r.get_json()['code'] == 'equion_denied'


def test_api_undo(app_state):
    """되돌리기 (S8): 요청이 그대로 가고, 보기만 하는 프로젝트에서는 하지 않는다"""
    client = create_app(app_state).test_client()

    def call(op, **args):
        return client.post('/api/equion/call', json={'p': app_state.active, 'op': op, 'args': {'path': '분석/소비.equion', **args}})
    for op in ('undo', 'redo'):
        assert engine.changes_file(op, {}) and not engine.quick(op, {})
        assert call(op, revision=7).status_code == 200
        assert call(op).status_code == 400
    app_state.projects[app_state.active].readonly = True
    for op in ('undo', 'redo'):
        r = call(op, revision=7)
        assert r.status_code == 403 and r.get_json()['code'] == 'equion_denied'


def test_api_look(app_state):
    """문서의 출처를 다시 본다 (S5) — 보기만 하는 프로젝트에서도, 고치는 명령은 하지 않는다"""
    client = create_app(app_state).test_client()

    def look(text, **more):
        return client.post('/api/equion/look', json={'p': app_state.active, 'path': '분석/소비.equion', 'text': text, **more})
    app_state.projects[app_state.active].readonly = True
    assert look('show Y').get_json()['result']['args'] == {'path': '분석/소비.equion', 'text': 'show Y', 'readonly': True}
    r = look('delete Y')
    assert r.status_code == 403 and r.get_json()['code'] == 'equion_denied'
    assert client.post('/api/equion/look', json={'p': app_state.active, 'path': '../x.equion', 'text': 'show'}).status_code == 403


def test_typing_does_not_wait_for_a_long_run(root, fake):
    """계산이 도는 동안 제안은 곧 busy — 줄 서서 기다리지 않는다. 계산은 그대로 끝난다 (옛 D255)"""
    w = fake(root, 'slow')
    w.call('objects', {'path': '분석/소비.equion'})
    done = []
    t = threading.Thread(target=lambda: done.append(w.call('run', {'action': 'est'})))
    t.start()
    time.sleep(0.2)
    began = time.monotonic()
    with pytest.raises(engine.EquionError) as err:
        w.call('complete', {'path': '분석/소비.equion', 'text': 'ls'}, wait=0.1)
    assert err.value.kind == 'busy' and time.monotonic() - began < 1
    t.join()
    assert done == [{'md': '# 오래', 'changed': False}]
    assert w.call('complete', {'path': '분석/소비.equion', 'text': 'ls'}, wait=0.1)['op'] == 'complete'


def running(w, work, state='running', ms=5000):
    """그 일이 그 상태가 될 때까지"""
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        now = w.progress(work)
        if now['state'] == state and (state != 'running' or 'done' in now or ms < 5000):
            return now
        time.sleep(0.01)
    raise AssertionError((work, w.progress(work)))


def start(w, work, **args):
    """뒤에서 하는 일 하나 — (실, 결과 또는 오류가 담길 목록)"""
    out = []

    def go():
        try:
            out.append(w.call('run', {'action': 'solve', **args}, work=work))
        except engine.EquionError as e:
            out.append(e)
    th = threading.Thread(target=go)
    th.start()
    return th, out


def test_progress_and_stop(root, fake):
    """하는 동안의 진행과 멈춤 (S9): 진행은 정한 칸만, 멈추면 그 일만 끝나고 작업 프로세스는 그대로 산다"""
    w = fake(root, 'steps')
    w.call('list', {})
    pid = w.info['pid']
    th, out = start(w, 'w1')
    now = running(w, 'w1')
    assert now['text'].startswith('모형 풀이') and now['total'] == 40 and 0 <= now['done'] <= 40 and now['seconds'] >= 0 and 'junk' not in now
    assert (w.progress('')['work'], w.progress('')['state']) == ('w1', 'running')   # 화면을 다시 불러왔을 때 — 도는 일과 그 표
    assert w.progress('다른 일') == {'state': 'none'} and w.cancel('nope') == 'none'
    began = time.monotonic()
    assert w.cancel('w1') == 'stopped' and time.monotonic() - began < 1
    th.join(5)
    assert out[0].kind == 'cancelled' and w.progress('w1') == {'state': 'none'}
    assert w.call('list', {})['n'] >= 2 and w.info['pid'] == pid   # 새로 뜨지 않았다
    assert w.cancel() == 'none'
    th, out = start(w, 'w2', action='open')
    assert 'total' not in running(w, 'w2')
    th.join(10)
    assert out == [{'md': '# 끝', 'changed': False}]


def test_stopping_a_waiting_job_leaves_the_running_one(root, fake):
    """줄 서 있던 일을 멈추면 그 일만 빠진다 — 앞에서 도는 일은 끝까지"""
    w = fake(root, 'steps')
    w.call('list', {})
    first, a = start(w, 'a')
    running(w, 'a')
    second, b = start(w, 'b')
    assert running(w, 'b', 'waiting') == {'state': 'waiting'}
    assert w.cancel('b') == 'stopped'
    second.join(5)
    assert b[0].kind == 'cancelled' and w.progress('a')['state'] == 'running'
    first.join(10)
    assert a == [{'md': '# 끝', 'changed': False}]


def test_stop_ends_a_stuck_calculation(root, fake, monkeypatch):
    """곧 멈추지 않는 계산이면 작업 프로세스를 끝낸다 — '끊겼다' 가 아니라 '그만두었다'. 다음 요청 때 새로 뜬다"""
    monkeypatch.setattr(engine, 'STOP_WAIT', 0.3)
    w = fake(root, 'stuck')
    w.call('list', {})
    pid = w.info['pid']
    th, out = start(w, 'w1')
    running(w, 'w1', ms=4000)
    end = time.monotonic() + 5
    while w._job.rid is None and time.monotonic() < end:   # 보내기 직전에 멈추면 보내지 않고 끝나 'stopped' 다 — 보낸 뒤를 본다
        time.sleep(0.01)
    assert w.cancel('w1') == 'ended'
    th.join(5)
    assert out[0].kind == 'cancelled' and not w.alive
    assert w.call('list', {})['n'] == 1 and w.info['pid'] != pid


@pytest.mark.parametrize('raw, want', [
    ({'text': 'x' * 500, 'done': 3, 'total': 2}, {'text': 'x' * 200, 'done': 3, 'total': 3}), ({'text': None, 'done': True, 'total': 5}, {'text': ''}),
    ({'done': -1}, {'text': ''}), ({'text': 'a', 'done': 0, 'total': 0}, {'text': 'a', 'done': 0}), ('글', {}), (None, {}),
])
def test_progress_keeps_only_known_values(raw, want):
    assert engine._progress(raw) == want


def test_api_progress_and_stop(app_state):
    """화면의 길 (S9): 작업 프로세스를 띄우지 않고 묻고, 표가 틀리면 없는 일로 본다"""
    client = create_app(app_state).test_client()
    pid = app_state.active
    ask = lambda work: client.get(f'/api/equion/progress?p={pid}&work={work}').get_json()
    assert ask('w1') == {'state': 'none'} and extension.current.workers.peek(pid) is None
    assert client.post('/api/equion/stop', json={'p': pid, 'work': 'w1'}).get_json() == {'state': 'none'}
    client.post('/api/equion/call', json={'p': pid, 'op': 'list', 'args': {}, 'work': 'w1'})
    assert ask('w1') == {'state': 'none'} and ask('../x') == {'state': 'none'}


def test_api_lines_are_kept_per_project(app_state, tmp_path):
    """명령 줄에서 친 줄 (옛 D255): 새것 먼저 50줄, 같은 줄은 하나로, 틀린 줄은 표시. 스크롤을 기억해도 남는다"""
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
    assert len(lines()) == 50 and routes.clean_lines(Config().project_value(root, 'equion_lines')) == lines()   # 0.137 의 자리 그대로 — 그때 친 줄이 이어진다
    for bad in ('', '   ', 'a\nb', 'x' * 4001, None, 3):
        assert add(bad).status_code == 400
    assert client.get('/api/equion/lines?p=nope').status_code == 404
    other = write(tmp_path / 'other' / 'a.md').parent
    app_state.open(other)
    assert client.get(f'/api/equion/lines?p={app_state.active}').get_json()['lines'] == []


def test_broken_values_in_the_config_are_dropped():
    """설정 파일은 사람이 고칠 수 있다 — 꼴이 맞는 것만 쓴다"""
    assert routes.clean_lines(['x', {'line': ''}, {'line': 3}, {'line': 'ls', 'bad': 'no'}]) == [{'line': 'ls'}]
    assert routes.clean_lines('글') == [] and routes.clean_lines(None) == []
    empty = {'space': 'doc', 'split': False}
    assert routes.clean_state(None) == empty and routes.clean_state([1]) == empty and routes.clean_state({'space': 'x', 'split': 1, 'windows': 3}) == empty
    got = routes.clean_state({'space': 'ext', 'split': True, 'width': 5, 'files': float('nan'), 'output': 9999, 'filesOff': True, 'active': 7, 'x': 1,
                              'windows': [{'path': 'a.equion', 'names': ['Y', 3, ''], 'grid': 'x'}, {'names': []}, 'b', {'path': 'a.equion', 'names': ['Y'], 'grid': True}], 'open': ['a.equion', 4]})
    assert got == {'space': 'ext', 'split': True, 'windows': [{'path': 'a.equion', 'names': ['Y']}, {'path': 'a.equion', 'names': ['Y'], 'grid': True}], 'active': 1, 'open': ['a.equion'],
                   'width': 20, 'output': 800, 'filesOff': True}
    folds = [['a.equion', 'series', True], ['a.equion', 'group', 1], ['a.equion', 'group'], ['', 'group', True], 'x', ['a.equion', 3, True], ['a.equion', 'result', False]]
    got = routes.clean_state({'folds': folds, 'info': True, 'byName': 'yes'})   # 접고 펼친 묶음과 변수를 보는 법 (S11)
    assert got == empty | {'folds': [folds[0], folds[-1]], 'info': True}
    assert 'folds' not in routes.clean_state({'folds': {'a': 1}}) and len(routes.clean_state({'folds': [['a', str(i), True] for i in range(999)]})['folds']) == 300


def test_state_comes_back_with_the_project(app_state):
    """분석 공간이 열어 둔 것 — 저장한 것이 다음에 그 프로젝트의 정보(ext)로 온다"""
    client = create_app(app_state).test_client()
    pid = app_state.active
    ext = lambda: next(p for p in client.get('/api/state').get_json()['projects'] if p['id'] == pid)['ext']
    assert ext() == {'space': 'doc', 'split': False}
    want = {'space': 'ext', 'split': False, 'windows': [{'path': '분석/소비.equion', 'names': ['eq1']}], 'active': 0}
    assert client.post('/api/studio/state', json={'p': pid, 'state': want}).get_json() == {'ok': True}
    assert ext() == want
    assert client.post('/api/studio/state', json={'p': 'nope', 'state': want}).status_code == 404


def test_api_status_and_call(app_state):
    client = create_app(app_state).test_client()
    pid = app_state.active
    assert client.get('/api/equion/status').get_json()['ready'] is False   # 등록이 없다 — 작업 프로세스는 가짜라 아래는 된다
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'outline', 'args': {'path': '분석/소비.equion'}})
    body = r.get_json()
    assert r.status_code == 200 and body['result'] == {'op': 'outline', 'args': {'path': '분석/소비.equion'}} and body['equion'] == '9.9.9'
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'run', 'args': {'path': '분석/소비.equion', 'action': 'boom'}})
    body = r.get_json()
    assert r.status_code == 409 and body['kind'] == 'conflict' and body['code'] == 'equion_conflict' and len(body['detail']) == 4000
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'outline', 'args': {'path': '../x.equion'}})
    assert r.status_code == 403 and r.get_json()['code'] == 'equion_denied'
    r = client.post('/api/equion/call', json={'p': pid, 'op': 'hello', 'args': {}})
    assert r.status_code == 403
    assert client.post('/api/equion/stop', json={'p': pid}).get_json() == {'state': 'none'}   # 하는 일이 없으면 프로세스를 끝내지 않는다 (S9)
    assert extension.current.workers.peek(pid).alive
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
    w = extension.current.workers.get(pid, app_state.get(pid).root)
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
def test_remote_mode_follows_remote_terminal(root, studio, terminal):
    """원격 모드: remote_terminal 이 꺼져 있으면 까닭을 말하고 요청을 받지 않고, 켜면 집 PC 에서와 같다 — 요청 거르기는 그대로"""
    register()
    path = config_dir() / 'remote' / 'config.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'remote_host': RHOST, 'remote_users': [RUSER], 'remote_roots': [str(root)], 'remote_terminal': terminal}), encoding='utf-8')
    st = studio(config=Config(path), app_mode='remote')
    st.token = RTOKEN
    st.open(root)
    c = create_app(st).test_client()
    h = remote_headers()
    got = c.get('/api/equion/status', headers=h).get_json()
    r = c.post('/api/equion/call', json={'p': st.active, 'op': 'outline', 'args': {'path': '분석/소비.equion'}}, headers=h)
    look = c.post('/api/equion/look', json={'p': st.active, 'path': '분석/소비.equion', 'text': 'show Y'}, headers=h)   # 문서의 출처 (S5)
    assert look.status_code == (200 if terminal else 403)
    if terminal:
        assert got['ready'] is True
        assert r.status_code == 200 and r.get_json()['result'] == {'op': 'outline', 'args': {'path': '분석/소비.equion'}}
        bad = c.post('/api/equion/call', json={'p': st.active, 'op': 'outline', 'args': {'path': '../x.equion'}}, headers=h)
        assert bad.status_code == 403 and bad.get_json()['code'] == 'equion_denied'
    else:
        assert got['ready'] is False and 'remote_terminal' in got['problem']
        assert r.status_code == 403 and 'remote_terminal' in r.get_json()['error']
        assert c.get(f'/api/equion/lines?p={st.active}', headers=h).status_code == 403
        assert not extension.current.workers.get(st.active, st.get(st.active).root).alive   # 작업 프로세스를 띄우지 않았다


# ---- 스킬 (D253 — 설정 'AI 도구' 의 'Equion 스킬') ---------------------------------------------

def _skill(tmp_path: Path, name: str = 'equion', body: str = '본문') -> Path:
    d = tmp_path / 'skill'
    d.mkdir(exist_ok=True)
    (d / 'SKILL.md').write_text(f'---\nname: {name}\ndescription: 시험\n---\n\n# {name}\n\n{body}\n', encoding='utf-8')
    return d


def test_registration_skill_dir(tmp_path):
    src = _skill(tmp_path)
    register(skill=str(src), version='0.11.1')
    assert engine.registration()['skill'] == str(src)
    assert engine.skills() == [{'name': 'equion', 'tab': 'Equion', 'version': '0.11.1', 'src': str(src)}]


@pytest.mark.parametrize('skill', [None, 3, 'skill', '\\\\server\\share\\skill', 'missing'])
def test_registration_without_a_good_skill_has_none(tmp_path, skill):
    """옛 equion(스킬 자리 없음) · 상대 경로 · UNC · SKILL.md 없는 폴더 — 스킬 줄이 없다 (탭은 그대로)"""
    over = {} if skill is None else {'skill': str(tmp_path / 'nothing') if skill == 'missing' else skill}
    register(**over)
    assert engine.registration()['skill'] is None
    assert engine.skills() == []
    assert engine.status()['ready'] is True


def test_skill_name_from_its_front_matter(tmp_path):
    register(skill=str(_skill(tmp_path, name='equion-tools')))
    assert engine.skills()[0]['name'] == 'equion-tools'
    register(skill=str(_skill(tmp_path, name='../밖')))   # 폴더 이름이 될 수 없는 이름 — 등록 이름으로
    assert engine.skills()[0]['name'] == 'equion'


def test_broken_registration_has_no_skill(tmp_path):
    register(skill=str(_skill(tmp_path)), exe='equion.exe')
    assert engine.skills() == []


def test_api_ai_status_has_the_equion_skill(app_state, root, tmp_path):
    """설정 'AI 도구' 의 'Equion 스킬' 한 줄 — 코어의 ai-status 가 꽂힌 것의 스킬도 견준다. 없으면 빈 목록"""
    client = create_app(app_state).test_client()
    assert client.get('/api/ai-status').get_json()['addons'] == []
    register(skill=str(_skill(tmp_path)), version='0.12.0')
    r = client.get(f'/api/ai-status?p={app_state.active}').get_json()
    assert [(a['name'], a['version']) for a in r['addons']] == [('equion', '0.12.0')] and r['addons'][0]['state'] in ('missing', 'differs')
    assert r['project']['addons'][0] == {**r['project']['addons'][0], 'state': 'missing', 'path': str(root / '.claude' / 'skills' / 'equion')}
    assert extension.current.signature() == 'equion@0.12.0'


def test_newer_file_advice_only_with_the_bundled_engine():
    """더 새 equion 이 쓴 파일 — 함께 든 equion 이면 Studio 를 올리라고 (S4). 글은 equion 이 실제로 보내는 꼴 그대로"""
    msg = '나라.equion: 형식 판 3은(는) 이 equion이 아는 판(2)보다 새것입니다 — equion을 올리세요'
    assert engine.advice(msg, False) == msg
    assert engine.advice(msg, True).startswith(msg) and 'Lectern Studio' in engine.advice(msg, True)
    assert engine.advice('꼭 적을 칸이 비었습니다: 식', True) == '꼭 적을 칸이 비었습니다: 식'
