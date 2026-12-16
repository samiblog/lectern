from __future__ import annotations

import os
import sys
import threading
import time

import pytest

from lectern import terminal
from lectern.terminal import Session, Terminals, shell_command, shell_label

windows = pytest.mark.skipif(not terminal.AVAILABLE, reason='Windows 의사 콘솔(ConPTY)이 있어야 한다')


def test_shell_command_uses_full_path_only(tmp_path):
    default, cmd = shell_command(None)
    assert os.path.isabs(default) and default.lower().endswith('powershell.exe') and cmd == f'"{default}" -NoLogo'
    # 이름만·없는 파일·상대경로는 기본 셸 (PATH·현재 폴더에서 찾지 않게 — D29)
    for bad in ('cmd.exe', 'pwsh', str(tmp_path / 'none.exe'), 'tools\\sh.exe'):
        assert shell_command(bad)[0] == default
    exe = sys.executable
    assert shell_command(exe) == (exe, f'"{exe}"')


def test_shell_label():
    assert shell_label(r'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe') == 'PowerShell'
    assert shell_label(r'C:\Program Files\PowerShell\7\pwsh.exe') == 'PowerShell 7'
    assert shell_label(r'C:\Windows\System32\cmd.exe') == '명령 프롬프트'
    assert shell_label(r'D:\tools\nu.exe') == 'nu'


def test_read_many_one_wait_for_all():
    """셸 여럿을 긴 폴링 하나로 (D69): 하나라도 새 출력이면 모두의 것을, 없는 셸은 None, 다른 셸의 출력이 기다림을 깨운다"""
    terms = Terminals()
    a, b = fake_session('abc', 100), fake_session('xy', 0)
    terms._sessions = {'a': a, 'b': b}
    got = terms.read_many({'a': 101, 'b': 2, 'gone': 0}, timeout=5)
    assert got['a']['data'] == 'bc' and got['b']['data'] == '' and got['b']['next'] == 2 and got['gone'] is None
    t0 = time.monotonic()
    assert terms.read_many({'a': 103, 'b': 2}, timeout=0.2) == {'a': a.take(103), 'b': b.take(2)} and time.monotonic() - t0 >= 0.15
    threading.Timer(0.2, lambda: b._append('z')).start()
    t0 = time.monotonic()
    got = terms.read_many({'a': 103, 'b': 2}, timeout=10)
    assert got['b']['data'] == 'z' and got['b']['next'] == 3 and got['a']['data'] == '' and time.monotonic() - t0 < 5
    with b._cond:   # 멈춘 프로그램이 바뀌어도 깨운다 (D58)
        b.stuck, b._stuck_ver = [{'pid': 1, 'name': 'git.exe'}], 1
    assert terms.read_many({'a': 103, 'b': 3}, timeout=0)['b']['stuck'] == [{'pid': 1, 'name': 'git.exe'}]


def fake_session(text: str, start: int = 0) -> Session:
    """의사 콘솔 없이 출력 버퍼만 있는 셸 (read 의 순번 계산 확인용)"""
    s = Session.__new__(Session)
    s._buf, s._start, s._cond = text, start, threading.Condition()
    s.alive, s.exit_code = True, None
    s.stuck, s._stuck_ver = [], 0
    return s


def test_read_from_position_and_reset(monkeypatch):
    s = fake_session('abcdef', start=100)   # 앞 100글자는 MAX_KEEP 을 넘어 버렸다
    assert s.read(103, timeout=0) == {'data': 'def', 'next': 106, 'reset': False, 'alive': True, 'exit': None, 'stuck': []}
    r = s.read(0, timeout=0)   # 버린 앞부분부터 달라면 남은 맨 앞부터, reset 을 단다 (화면을 새로 불러온 경우)
    assert r['data'] == 'abcdef' and r['next'] == 106 and r['reset']
    t0 = time.monotonic()
    assert s.read(106, timeout=0.2)['data'] == '' and time.monotonic() - t0 >= 0.15   # 새 출력을 기다렸다가 빈손
    monkeypatch.setattr(terminal, 'MAX_READ', 4)
    r = s.read(100, timeout=0)
    assert r['data'] == 'abcd' and r['next'] == 104
    s.alive, s.exit_code = False, 3   # 셸이 끝나도 못 받은 출력이 남아 있으면 alive 는 아직 참
    assert s.read(100, timeout=5) == {'data': 'abcd', 'next': 104, 'reset': False, 'alive': True, 'exit': 3, 'stuck': []}
    assert s.read(104, timeout=5) == {'data': 'ef', 'next': 106, 'reset': False, 'alive': False, 'exit': 3, 'stuck': []}
    assert s.read(106, timeout=5) == {'data': '', 'next': 106, 'reset': False, 'alive': False, 'exit': 3, 'stuck': []}


def test_append_keeps_recent_output(monkeypatch):
    monkeypatch.setattr(terminal, 'MAX_KEEP', 5)
    s = fake_session('')
    s._append('12345')
    s._append('678')
    assert s._buf == '45678' and s._start == 3 and s.end == 8


def read_until(session: Session, want: str, timeout: float = 20) -> str:
    out, pos = '', 0
    deadline = time.monotonic() + timeout
    while want not in out and time.monotonic() < deadline:
        r = session.read(pos, timeout=1)
        out += r['data']
        pos = r['next']
        if not r['alive']:
            break
    return out


def wait_for(cond, timeout: float = 10) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if cond():
            return True
        time.sleep(0.1)
    return False


@windows
def test_session_runs_in_project_folder_with_korean(tmp_path, monkeypatch):
    cwd = tmp_path / '한글 폴더'
    cwd.mkdir()
    monkeypatch.setenv('LECTERN_LEAK_TEST', 'leaked')   # 앱이 실행 중에 바꾼 환경 값은 셸로 새지 않는다 (_START_ENV)
    # 폭은 넉넉히 — 프롬프트(임시 폴더 경로)가 폭을 넘으면 콘솔이 줄을 접어 출력에 경로가 이어 나오지 않는다
    # (pytest 임시 폴더 번호가 pytest-1000 을 넘자 100칸에서 접혀 실패했다)
    s = Session('p1', str(cwd), None, 300, 30)
    try:
        assert read_until(s, '>')
        s.write('Write-Output ("lec" + "term" + "한글"); (Get-Location).Path; "[" + $env:LECTERN_LEAK_TEST + "]"\r')
        out = read_until(s, '[]')
        assert 'lecterm한글' in out and str(cwd) in out and '[]' in out and '[leaked]' not in out
    finally:
        s.close()
    assert wait_for(lambda: not s.alive)


def test_console_keys():
    """콘솔에 쓸 글 (D138): 부호와 줄바꿈은 win32-input-mode 의 키로, 한글·영문·ESC 순서는 그대로"""
    from lectern.terminal import console_keys
    assert console_keys('abc 가나다 é 漢') == 'abc 가나다 é 漢'
    assert console_keys('\x1b[A\x1b[200~x\x1b[201~\r\t') == '\x1b[A\x1b[200~x\x1b[201~\r\t'   # 화살표·붙여넣기 표시·Enter·Tab
    dot = '\x1b[0;0;183;1;0;1_\x1b[0;0;183;0;0;1_'
    assert console_keys('가·나') == f'가{dot}나'
    for ch in '—…→’“”℃①「」':
        assert console_keys(ch) == f'\x1b[0;0;{ord(ch)};1;0;1_\x1b[0;0;{ord(ch)};0;0;1_'
    assert console_keys('a\nb') == 'a\x1b[74;36;10;1;8;1_\x1b[74;36;10;0;8;1_b'   # 줄바꿈은 Ctrl+J 키
    assert console_keys('😀') == '😀'   # BMP 밖은 그대로
    esc = '\x1b[27;1;27;1;0;1_\x1b[27;1;27;0;0;1_'   # 홀로 온 ESC 는 Esc 키 (D239 — 표기를 받은 콘솔은 맨 ESC 를 키로 내보내지 않는다)
    assert console_keys('\x1b') == esc
    assert console_keys('\x1b\x1b') == esc + esc
    assert console_keys('ab\x1b') == 'ab' + esc
    assert console_keys('\x1b\x1b[A') == esc + '\x1b[A'   # 뒤의 화살표 순서는 그대로
    assert console_keys('\x1bx') == '\x1bx'   # Alt+글자 (ESC 뒤에 글자)는 그대로


@windows
def test_symbols_reach_a_key_reading_program(tmp_path):
    """부호가 키 입력으로 읽는 프로그램에 닿는다 (D138 — Codex 가 잃던 가운뎃점·줄표): 콘솔이 win32-input-mode 를 청하면
    그 표기로 보내고, 프로그램은 키를 하나씩 읽어(ReadConsoleInput — msvcrt.getwch) 받은 글자의 코드를 찍는다"""
    s = Session('p1', str(tmp_path), None, 100, 30)
    try:
        assert read_until(s, '>')
        if not s.win32_input:
            pytest.skip('이 Windows 의 콘솔은 win32-input-mode 를 청하지 않는다 (옛 conhost)')
        code = "import msvcrt; print('RE'+'ADY', flush=True); print('GOT', [ord(msvcrt.getwch()) for _ in range(5)], 'FIN'+'ISH', flush=True)"
        s.write(f'& \'{sys.executable}\' -c "{code}"\r')
        assert read_until(s, 'READY')
        time.sleep(0.5)
        s.write('가·나—다')
        out = read_until(s, 'FINISH')
        assert f"GOT [{ord('가')}, 183, {ord('나')}, 8212, {ord('다')}]" in out, out[-300:]
    finally:
        s.close()


@windows
def test_busy_and_close_ends_child_programs(tmp_path):
    s = Session('p1', str(tmp_path), None, 80, 24)
    try:
        assert read_until(s, '>')
        assert not s.busy()
        s.write('ping -n 60 127.0.0.1\r')
        assert wait_for(s.busy), '셸에서 띄운 프로그램이 돌면 busy'
    finally:
        s.close()   # 작업 개체째 끝낸다 — ping 까지
    assert wait_for(lambda: not s.alive)
    assert not s.busy()


@windows
def test_ctrl_c_stops_child_program(tmp_path):
    import ctypes
    k = ctypes.WinDLL('kernel32')
    k.SetConsoleCtrlHandler(None, True)   # Lectern 을 띄운 쪽이 새 프로세스 그룹으로 띄운 것처럼 — 'Ctrl+C 무시'가 켜진 채
    try:
        s = Session('p1', str(tmp_path), None, 80, 24)
    finally:
        k.SetConsoleCtrlHandler(None, False)
    try:
        assert read_until(s, '>')
        # 첫 출력을 본 뒤에 보낸다 — 뜬 뒤 콘솔에 붙기까지(약 11ms)의 Ctrl+C 는 Windows 콘솔이 그 프로그램에 전하지 않는다. busy 는 그 틈에도 참이다
        s.write(f'& \'{sys.executable}\' -c "print(\'RE\' + \'ADY\', flush=True); import time; time.sleep(60)"\r')
        assert read_until(s, 'READY')
        assert s.busy()
        s.write('\x03')   # 고른 글이 없을 때의 Ctrl+C
        assert wait_for(lambda: not s.busy(), 10), 'Ctrl+C 로 셸에서 띄운 프로그램이 멈춘다'
        assert s.alive   # 셸은 그대로
    finally:
        s.close()


@windows
def test_stuck_child_is_reported(tmp_path, monkeypatch):
    """시작하다 멈춘 프로그램 (D58): 보안 프로그램이 프로세스 생성을 막으면 자식이 로더도 돌지 않은 일시 정지로 남는다.
    같은 모양(일시 정지로 만든 자식)을 셸에서 띄워, stuck 으로 알리고(긴 폴링을 깨움) 다시 시작(작업 개체째)으로 끝나는지"""
    monkeypatch.setattr(terminal, 'STUCK_AFTER', 0.5)
    monkeypatch.setattr(terminal, 'STUCK_CHECK', 0.2)
    cmd = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'cmd.exe')
    script = tmp_path / 'stuck.py'
    script.write_text(f'import subprocess, time\nsubprocess.Popen([{cmd!r}, "/c", "exit"], creationflags=4)\n'
                      'print("started", flush=True)\ntime.sleep(60)\n', encoding='utf-8')
    s = Session('p1', str(tmp_path), None, 80, 24)
    try:
        assert read_until(s, '>')
        assert s.stuck == [] and s.read(s.end, timeout=0.1)['stuck'] == []
        since = s.end
        s.write(f"& '{sys.executable}' '{script}'\r")
        assert read_until(s, 'started')
        got = s.read(s.end, timeout=10)   # 새 출력이 없어도 stuck 이 바뀌면 돌아온다
        assert wait_for(lambda: s.stuck, 10)
        names = [p['name'].lower() for p in s.stuck]
        assert names == ['cmd.exe'], s.stuck
        assert s.read(since, timeout=0.1)['stuck'] == s.stuck and 'stuck' in got
    finally:
        s.close()   # 다시 시작과 같은 길 — 작업 개체째 끝낸다 (멈춘 자식까지)
    assert wait_for(lambda: not s.alive)


@windows
def test_exit_code_and_end(tmp_path):
    s = Session('p1', str(tmp_path), None, 80, 24)
    assert read_until(s, '>')
    s.write('exit 3\r')
    assert wait_for(lambda: not s.alive)
    r = s.read(s.end, timeout=1)
    assert r['alive'] is False and r['exit'] == 3
    s.write('dir\r')   # 끝난 셸에 보내도 오류 없이 버린다
    s.resize(100, 40)


@windows
def test_terminals_one_shell_per_slot(tmp_path):
    """한 프로젝트에 터미널 여러 개 (D69): 번호마다 셸 하나, of_project 는 번호 차례, 프로젝트를 닫으면 모두 끝난다"""
    a = tmp_path / 'a'
    a.mkdir()
    terms = Terminals()
    try:
        s0 = terms.open('pa', str(a), None, 80, 24)
        s2 = terms.open('pa', str(a), None, 80, 24, slot=2)
        assert s2 is not s0 and s2.slot == 2 and terms.open('pa', str(a), None, 80, 24, slot=2) is s2
        assert [s.slot for s in terms.of_project('pa')] == [0, 2] and terms.of_project('pb') == []
        terms.close(s2.id)
        assert wait_for(lambda: not s2.alive) and [s.slot for s in terms.of_project('pa')] == [0]
        s2b = terms.open('pa', str(a), None, 80, 24, slot=2)
        assert s2b is not s2 and s2b.alive
        terms.close_project('pa')
        assert wait_for(lambda: not s0.alive and not s2b.alive) and terms.of_project('pa') == []
    finally:
        terms.close_all()


@windows
def test_terminals_one_shell_per_project(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    terms = Terminals()
    try:
        s1 = terms.open('pa', str(a), None, 80, 24)
        assert terms.open('pa', str(a), None, 80, 24) is s1   # 돌고 있으면 그 셸
        s2 = terms.open('pb', str(b), None, 80, 24)
        assert s2 is not s1 and terms.get(s1.id) is s1 and terms.get(None) is None and terms.get(123) is None
        terms.close_project('pa')
        assert terms.get(s1.id) is None and wait_for(lambda: not s1.alive)
        s3 = terms.open('pa', str(a), None, 80, 24)
        assert s3 is not s1 and s3.alive
    finally:
        terms.close_all()
    assert wait_for(lambda: not s2.alive and not s3.alive)
