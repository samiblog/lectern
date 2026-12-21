"""Equion 추가 기능 (D249): 등록된 equion 을 작업 프로세스로 띄워 .equion 파일을 읽고 고친다 — 사이드바 'Equion' 탭과 그 화면이 쓴다.

- 등록: 설정 폴더의 addons\\equion.json 하나 (equion 이 `equion lectern install`·설치 파일로 쓴다 — Lectern 은 읽기만). 없으면 탭도 없다.
  거기서 쓰는 값은 실행 파일의 전체 경로 하나뿐이고, 인자는 Lectern 이 정한다 (`serve --stdio <프로젝트 폴더>`). 이름만으로 띄우지 않는다 (원칙 5 — D29).
  equion 설치 파일의 런타임처럼 equion.exe 가 없으면 python.exe 와 정해진 인자 `-I -m equion` 하나만 받는다 (`MODULE_ARGS` — 다른 인자는 받지 않는다).
- 작업 프로세스: 프로젝트마다 하나, 처음 부를 때 띄우고 탭을 닫거나 앱이 끝날 때 끝낸다. Lectern 이 죽어도 입력이 닫혀 저절로 끝난다.
  표준 입출력으로 JSON 한 줄씩 (equion 의 규약 판 1·2 — equion 저장소 docs/reference/protocol.md). 요청은 한 번에 하나.
- 원칙 1 의 예외: 사용자가 Equion 화면에서 '실행'·'만들기'를 누를 때만 그 .equion 파일 하나를 고치거나 새 .equion 파일 하나를 만든다.
  고치는 것은 equion 이 한다 (자물쇠·고친 차례 — 터미널의 Claude 와 함께 써도 꼬이지 않는다).
- 경로: 화면이 보낸 path 는 여기서도 resolve_inside 로 프로젝트 안·숨김 아님·.equion 인지 본다 (equion 도 다시 본다).
- 원격 모드에서는 원격 터미널(remote_terminal)을 켠 때만 쓴다 (D250 — server.py 의 equion_remote_off. 0.131 은 집 PC 에서만이었다).
- 설명서 (D251): docs — equion 이 함께 설치한 사용설명서·따라하기 (인자 없음). 받는 요청은 hello 의 ops 로 알고(0.10.1 부터), 화면은 ops 에
  docs 가 있을 때만 '설명서' 단추를 보인다 — 규약 판(1)은 그대로.
- 규약 판 2 (D252 · equion D74 — equion 0.11 부터): 화면은 '화면 낱말'(UI — 블록·칸·명령·기능·아이콘)만 알고, 시작 화면(screen)·폼(form)·
  폼의 값으로 실행(run 의 values)·요청 글·아이콘·머리 한 줄을 모두 equion 이 보낸다 — equion 에 기능·흐름이 늘어도 Lectern 은 그대로다.
  Lectern 을 고치는 것은 낱말을 늘릴 때뿐. hello 에 판 2 와 낱말을 보내고, 옛 equion(판 1 만 — 0.10.x)이면 판 1 로 다시 인사해 예전처럼 쓴다.
- 객체 중심 (D255 · equion D76 — equion 0.12 부터): 낱말 다섯(objects·multi·verbs·object-screen·quickline)과 요청 다섯 — 객체 목록(objects),
  고른 것으로 할 일(verbs), 명령 줄(line), 제안(complete), 한 일(history). 받는지는 hello 의 ops 로 안다 (옛 equion 이면 예전 화면 그대로).
  명령 줄의 글은 equion 의 line 으로만 간다 — 셸이 아니다. 치는 동안 부르는 짧은 요청은 앞의 계산을 오래 기다리지 않는다 (QUICK_WAIT).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable

from .i18n import t
from .paths import config_dir
from .scanner import resolve_inside

PROTOCOL = 2                # Lectern 이 아는 가장 새 규약 판 (판 1 의 equion 과도 쓴다 — D252)
# 화면 낱말 (D252) — 화면(web/js/equion.js)이 그릴 줄 아는 것. equion 은 이 안에서만 쓴다 (모르는 것은 대체 낱말로).
# 늘릴 때는 화면의 그리는 코드와 함께 (tests/test_equion.py 가 화면 쪽 목록과 같은지 본다)
UI = {
    'blocks': ['md', 'form', 'list', 'buttons'],
    'fields': ['text', 'textarea', 'number', 'check', 'select', 'cards', 'buttons', 'project-file', 'project-folder', 'period'],
    'commands': ['open', 'form', 'run', 'view', 'docs', 'ask', 'object'],
    'features': ['suggest', 'suffix', 'more', 'sections', 'preview', 'live', 'notice', 'objects', 'multi', 'verbs', 'object-screen', 'quickline'],
    'icons': ['equation', 'model', 'note', 'chart', 'table', 'other', 'series', 'group', 'scenario'],
}
MAX_ARGS = 256 * 1024       # 요청 하나의 값 (폼의 글) — 넘으면 거른다
EXTENSION = '.equion'
START_WAIT = 60.0           # 뜨는 데 (Python·equion 을 불러오는 데 몇 초)
CALL_WAIT = 600.0           # 요청 하나 (풀기·전망도 보통 몇 초)
QUICK_WAIT = 0.4            # 치는 동안 부르는 짧은 요청(제안·미리보기)이 앞의 계산을 기다리는 데 — 넘으면 busy, 화면은 조용히 넘기고 다음에 다시 묻는다 (D255)
OPS = frozenset({'list', 'outline', 'catalog', 'view', 'run', 'new', 'check', 'docs', 'screen', 'form',
                 'objects', 'verbs', 'line', 'complete', 'history'})   # 화면이 부를 수 있는 요청 (hello 는 여기서. docs — D251, screen·form — 판 2, D252, 뒤의 다섯 — D255)
# 객체 중심의 요청 다섯이 받는 값 (D255) — 이 밖의 것은 받지 않는다. path 는 모두 꼭 있어야 한다
OBJECT_OPS = {'objects': frozenset({'path'}), 'verbs': frozenset({'path', 'names'}), 'line': frozenset({'path', 'text', 'revision', 'dry'}),
              'complete': frozenset({'path', 'text', 'cursor', 'history'}), 'history': frozenset({'path', 'limit'})}
PATH_OPS = frozenset({'outline', 'view', 'new', 'check', *OBJECT_OPS})     # path 가 꼭 있는 요청 (run·form 은 판 2 에서 없어도 된다 — 프로젝트 동작)
MAX_LINE = 4000             # 명령 줄 한 줄의 글자
MAX_NAMES = 500             # 고른 객체의 수
MAX_HISTORY = 200           # 화면이 기억한 줄 (complete 의 history)
MODULE_ARGS = ['-I', '-m', 'equion']   # 등록의 args 로 받는 단 하나 — python.exe 로 equion 을 모듈로 띄울 때 (설치 파일의 런타임)
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class EquionError(Exception):
    """kind: input(입력) · denied · conflict(그사이 바뀜) · busy · internal · gone(작업 프로세스가 끝남) · missing(등록 없음) · old(판이 맞지 않음)"""

    def __init__(self, message: str, kind: str = 'internal', detail: str = '') -> None:
        super().__init__(message)
        self.message = message
        self.kind = kind
        self.detail = detail


# ---- 등록 ---------------------------------------------------------------------------

def addon_file() -> Path:
    return config_dir() / 'addons' / 'equion.json'


def registration() -> dict[str, Any] | None:
    """등록을 읽어 쓸 값만 — {tab, exe, args, version, protocol}. 없으면 None, 틀렸으면 {'problem': 까닭}."""
    path = addon_file()
    try:
        raw = json.loads(path.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        return {'problem': t('Equion 등록 파일을 읽지 못했습니다 ({error}) — 터미널에서 equion lectern install 을 다시 치면 고쳐집니다', error=e)}
    if not isinstance(raw, dict) or raw.get('name') != 'equion':
        return {'problem': t('Equion 등록 파일의 모양이 맞지 않습니다 — 터미널에서 equion lectern install 을 다시 치면 고쳐집니다')}
    exe = raw.get('exe')
    if not isinstance(exe, str) or not os.path.isabs(exe) or exe.startswith('\\\\'):
        return {'problem': t('Equion 등록에 실행 파일의 전체 경로가 없습니다 — 터미널에서 equion lectern install 을 다시 치면 고쳐집니다')}
    if os.name == 'nt' and not exe.lower().endswith('.exe'):
        return {'problem': t('Equion 등록의 실행 파일이 .exe 가 아닙니다 — 터미널에서 equion lectern install 을 다시 치면 고쳐집니다')}
    args = raw.get('args')
    if args is not None and (args != MODULE_ARGS or os.path.basename(exe).lower() not in ('python.exe', 'python')):
        return {'problem': t('Equion 등록의 인자가 맞지 않습니다 — 터미널에서 equion lectern install 을 다시 치면 고쳐집니다')}
    if not os.path.isfile(exe):
        return {'problem': t('Equion 실행 파일이 없습니다 ({exe}) — equion 을 다시 설치하거나 equion lectern install 을 다시 치세요', exe=exe)}
    tab = raw.get('tab') if isinstance(raw.get('tab'), str) and 0 < len(raw['tab']) <= 20 else 'Equion'
    proto = raw.get('protocol') if isinstance(raw.get('protocol'), int) else None
    ver = raw.get('version') if isinstance(raw.get('version'), str) else ''
    return {'tab': tab, 'exe': exe, 'args': list(MODULE_ARGS) if args else [], 'version': ver[:40], 'protocol': proto,
            'skill': _skill_dir(raw.get('skill'))}


SKILL_NAME = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')


def _skill_dir(value: Any) -> str | None:
    """등록의 스킬 폴더 (D253 — equion 0.11.1 부터): 전체 경로이고 SKILL.md 가 든 폴더만. 없거나 틀렸으면 None (옛 equion 이면 없다)"""
    if not isinstance(value, str) or not os.path.isabs(value) or value.startswith('\\\\'):
        return None
    return value if os.path.isfile(os.path.join(value, 'SKILL.md')) else None


def addon_skills() -> list[dict[str, Any]]:
    """AI 도구에 넣을 추가 기능의 스킬 (D253 — 설정 'AI 도구' 의 'Equion 스킬'): [{name, tab, version, src}].
    name 은 스킬 폴더의 이름 — SKILL.md 맨 앞 설정의 name (영문 소문자 · 숫자 · '-'), 없으면 등록 이름. 등록이 없거나 틀렸으면 빈 목록"""
    reg = registration()
    src = reg.get('skill') if reg and 'problem' not in reg else None
    if not src:
        return []
    name = 'equion'
    try:
        head = Path(src, 'SKILL.md').read_text(encoding='utf-8-sig')[:2000]
        m = re.search(r'^name:\s*([^\s#]+)\s*$', head.split('\n---', 1)[0], re.M) if head.startswith('---') else None
        if m and SKILL_NAME.match(m.group(1)):
            name = m.group(1)
    except OSError:
        return []
    return [{'name': name, 'tab': reg['tab'], 'version': reg['version'], 'src': src}]


def status() -> dict[str, Any]:
    """화면이 탭을 보일지 — 작업 프로세스를 띄우지 않는다."""
    reg = registration()
    if reg is None:
        return {'registered': False}
    if 'problem' in reg:
        return {'registered': True, 'ok': False, 'problem': reg['problem'], 'tab': 'Equion'}
    return {'registered': True, 'ok': True, 'tab': reg['tab'], 'version': reg['version'], 'protocol': reg['protocol']}


def wanted_protocol(reg: dict[str, Any] | None) -> int:
    """먼저 청할 규약 판 — Lectern 이 아는 가장 새 판, 등록에 적힌 판(그 equion 이 말하는 판)이 더 낮으면 그것 (D252).
    등록은 equion 을 설치·올릴 때마다 다시 쓰인다 (equion lectern install) — 판이 없거나 이상하면 Lectern 의 판으로 인사해 본다"""
    p = (reg or {}).get('protocol')
    return min(PROTOCOL, p) if isinstance(p, int) and not isinstance(p, bool) and p >= 1 else PROTOCOL


# ---- 작업 프로세스 ---------------------------------------------------------------------

class Worker:
    """프로젝트 하나의 작업 프로세스. command 는 시험만 바꾼다 (실제는 등록의 exe 와 정한 인자)."""

    def __init__(self, root: Path, command: list[str] | None = None) -> None:
        self.root = root
        self._command = command
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._seq = 0
        self.info: dict[str, Any] = {}      # ready 줄과 hello 의 답 (equion 판 등)
        self.busy_since: float | None = None

    @property
    def alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _cmd(self) -> list[str]:
        if self._command:
            return [*self._command, str(self.root)]
        reg = registration()
        if reg is None:
            raise EquionError(t('Equion 이 등록되어 있지 않습니다 — 터미널에서 equion lectern install 을 치면 등록됩니다'), 'missing')
        if 'problem' in reg:
            raise EquionError(reg['problem'], 'missing')
        return [reg['exe'], *reg['args'], 'serve', '--stdio', str(self.root)]

    def _start(self) -> None:
        env = dict(os.environ)
        for k in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP', 'VIRTUAL_ENV'):   # Lectern(빌드본)의 Python 설정이 equion 에 새지 않게
            env.pop(k, None)
        env.update({'EQUION_WHO': 'lectern', 'PYTHONIOENCODING': 'utf-8', 'PYTHONUTF8': '1'})
        try:
            self._proc = subprocess.Popen(self._cmd(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                          cwd=str(self.root), env=env, creationflags=_NO_WINDOW, close_fds=True)
        except OSError as e:
            raise EquionError(t('Equion 을 띄우지 못했습니다 ({error}) — equion 을 다시 설치하거나 equion lectern install 을 다시 치세요', error=e), 'gone') from e
        ready = self._read(START_WAIT)
        if not ready.get('ready'):
            self.stop()
            raise EquionError(ready.get('error') or t('Equion 이 뜨지 못했습니다'), ready.get('kind') or 'gone')
        self.info = {k: ready.get(k) for k in ('equion', 'protocol', 'pid')}
        base = {'client': 'Lectern', 'client_version': _lectern_version()}
        want = PROTOCOL if self._command else wanted_protocol(registration())
        hello: dict[str, Any] = {'compatible': False, 'supported': [1]}
        if want >= 2:
            try:
                hello = self._exchange('hello', {**base, 'protocol': want, 'ui': UI}, START_WAIT)
            except EquionError as e:   # 옛 equion(0.10.x)은 ui 를 모르는 인자로 거절한다 — 판 1 로 다시
                if e.kind != 'input':
                    raise
        if not hello.get('compatible') and 1 in (hello.get('supported') or []):
            hello = self._exchange('hello', {**base, 'protocol': 1}, START_WAIT)
        self.info.update(hello)
        if not hello.get('compatible'):
            self.stop()
            raise EquionError(hello.get('message') or t('이 equion 과 Lectern 의 규약 판이 맞지 않습니다 — 둘 가운데 옛 것을 새 판으로 올리세요'), 'old')

    def _read(self, timeout: float) -> dict[str, Any]:
        proc = self._proc
        assert proc is not None and proc.stdout is not None
        box: list[bytes] = []
        reader = threading.Thread(target=lambda: box.append(proc.stdout.readline()), daemon=True)
        reader.start()
        reader.join(timeout)
        if reader.is_alive():
            self.stop()
            raise EquionError(t('Equion 이 {n}초 안에 답하지 않아 끝냈습니다 — 다시 실행하면 새로 띄웁니다', n=int(timeout)), 'gone')
        if not box or not box[0]:
            self.stop()
            raise EquionError(t('Equion 작업 프로세스가 끝났습니다 — 다시 실행하면 새로 띄웁니다'), 'gone')
        try:
            data = json.loads(box[0].decode('utf-8'))
        except ValueError as e:
            self.stop()
            raise EquionError(t('Equion 이 알 수 없는 답을 보냈습니다 — 다시 실행하면 새로 띄웁니다'), 'gone') from e
        if not isinstance(data, dict):
            self.stop()
            raise EquionError(t('Equion 이 알 수 없는 답을 보냈습니다 — 다시 실행하면 새로 띄웁니다'), 'gone')
        return data

    def _exchange(self, op: str, args: dict[str, Any], timeout: float) -> Any:
        proc = self._proc
        assert proc is not None and proc.stdin is not None
        self._seq += 1
        rid = self._seq
        try:
            proc.stdin.write((json.dumps({'id': rid, 'op': op, 'args': args}, ensure_ascii=False) + '\n').encode('utf-8'))
            proc.stdin.flush()
        except OSError as e:
            self.stop()
            raise EquionError(t('Equion 작업 프로세스와 끊겼습니다 — 다시 실행하면 새로 띄웁니다'), 'gone') from e
        while True:
            resp = self._read(timeout)
            if resp.get('id') == rid:
                break
        if not resp.get('ok'):
            raise EquionError(str(resp.get('error') or ''), str(resp.get('kind') or 'internal'), str(resp.get('detail') or ''))
        return resp.get('result')

    def call(self, op: str, args: dict[str, Any], timeout: float = CALL_WAIT, wait: float | None = None) -> Any:
        """요청 하나. wait: 앞의 요청이 끝나기를 기다릴 시간 (없으면 timeout 만큼 — 치는 동안의 짧은 요청은 QUICK_WAIT)"""
        if not self._lock.acquire(timeout=timeout if wait is None else wait):
            raise EquionError(t('Equion 이 다른 일을 하는 중입니다 — 끝난 뒤 다시 하세요'), 'busy')
        try:
            if not self.alive:
                self._start()
            self.busy_since = time.monotonic()
            return self._exchange(op, args, timeout)
        finally:
            self.busy_since = None
            self._lock.release()

    def stop(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        for pipe in (proc.stdin,):
            try:
                if pipe:
                    pipe.close()
            except OSError:
                pass
        try:
            proc.wait(2)
        except subprocess.TimeoutExpired:
            try:
                proc.kill()
                proc.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                pass
        try:
            if proc.stdout:
                proc.stdout.close()
        except OSError:
            pass


def _lectern_version() -> str:
    try:
        from . import __version__
        return str(__version__)
    except ImportError:   # pragma: no cover
        return ''


class Workers:
    """프로젝트(id)마다 작업 프로세스 하나 — server.py 가 쓰고, 탭을 닫거나 앱이 끝날 때 끝낸다."""

    def __init__(self, factory: Callable[[Path], Worker] | None = None) -> None:
        self._lock = threading.Lock()
        self._items: dict[str, Worker] = {}
        self._factory = factory or Worker

    def get(self, pid: str, root: Path) -> Worker:
        with self._lock:
            w = self._items.get(pid)
            if w is None or w.root != root:
                if w is not None:
                    w.stop()
                w = self._items[pid] = self._factory(root)
            return w

    def stop(self, pid: str) -> bool:
        with self._lock:
            w = self._items.pop(pid, None)
        if w is None:
            return False
        w.stop()
        return True

    def stop_all(self) -> None:
        with self._lock:
            items, self._items = list(self._items.values()), {}
        for w in items:
            w.stop()


def _plain_values(values: Any, nested: bool = True) -> bool:
    """폼의 값 — 글·수·참거짓·없음, 글의 목록만 (판 2 의 values·context — 무엇을 뜻하는지는 equion 이 정하고 다시 본다)"""
    if not isinstance(values, dict) or len(values) > 200:
        return False
    for k, v in values.items():
        if not isinstance(k, str) or len(k) > 100:
            return False
        if isinstance(v, list):
            if not nested or len(v) > 500 or not all(isinstance(x, str) for x in v):
                return False
        elif not (v is None or isinstance(v, (str, bool, int, float))):
            return False
    return True


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _names(v: Any) -> bool:
    return isinstance(v, list) and len(v) <= MAX_NAMES and all(isinstance(x, str) and 0 < len(x) <= 200 for x in v)


def _object_args(op: str, args: dict[str, Any]) -> bool:
    """객체 중심의 요청 다섯(D255)의 값이 맞는 꼴인지 — 정한 칸만, 글·수의 크기까지 (무엇을 뜻하는지는 equion 이 본다)"""
    if set(args) - OBJECT_OPS[op]:
        return False
    if op == 'verbs':
        return _names(args.get('names'))
    if op in ('line', 'complete'):
        text = args.get('text')
        if not isinstance(text, str) or len(text) > MAX_LINE or '\n' in text or '\r' in text:
            return False
    if op == 'line':
        return isinstance(args.get('dry', False), bool) and (args.get('revision') is None or _is_int(args['revision']))
    if op == 'complete':
        cursor, history = args.get('cursor', 0), args.get('history', [])
        return (_is_int(cursor) and 0 <= cursor <= MAX_LINE and isinstance(history, list) and len(history) <= MAX_HISTORY
                and all(isinstance(x, str) and len(x) <= MAX_LINE for x in history))
    if op == 'history':
        return _is_int(args.get('limit', 1)) and 1 <= args.get('limit', 1) <= 500
    return True


def quick(op: str, args: dict[str, Any]) -> bool:
    """치는 동안 부르는 짧은 요청인지 — 제안과 명령 줄의 미리보기(dry). 계산 중이면 오래 기다리지 않는다 (D255)"""
    return op == 'complete' or (op == 'line' and args.get('dry') is True)


def changes_file(op: str, args: dict[str, Any]) -> bool:
    """파일을 고칠 수 있는 요청인지 — 보기만 하는 프로젝트(D71)에서 막는다. 명령 줄(line)은 미리보기(dry)만 두고 막는다 (D255)"""
    return op in ('run', 'new') or (op == 'line' and args.get('dry') is not True)


def _context(root: Path, op: str, context: Any) -> dict[str, Any]:
    """화면의 문맥 — 글·수·참거짓만. 객체 화면(screen — D255)은 파일(path)과 고른 이름들(names)도 받는다. path 는 요청의 path 와 같게 본다"""
    bad = EquionError(t('요청의 값이 맞지 않습니다'), 'input')
    if not isinstance(context, dict):
        raise bad
    names = context.get('names') if op == 'screen' else None
    plain = {k: v for k, v in context.items() if names is None or k != 'names'}
    if not _plain_values(plain, nested=False) or (names is not None and not _names(names)):
        raise bad
    return {**context, 'path': _inside(root, context['path'])} if op == 'screen' and 'path' in context else context


def _inside(root: Path, rel: Any) -> str:
    """화면이 보낸 .equion 파일의 경로 → 프로젝트 기준 경로. 프로젝트 밖·숨김·다른 형식이면 EquionError"""
    if not isinstance(rel, str) or not rel.strip():
        raise EquionError(t('경로가 없습니다'), 'input')
    rel = rel.replace('\\', '/').strip('/')
    if not rel.lower().endswith(EXTENSION):
        raise EquionError(t('.equion 파일만 엽니다: {path}', path=rel), 'denied')
    if resolve_inside(root, rel) is None:
        raise EquionError(t('프로젝트 밖이거나 숨긴 경로입니다: {path}', path=rel), 'denied')
    return rel


def check_args(root: Path, op: str, args: Any) -> dict[str, Any]:
    """화면이 보낸 요청을 거른다 — 정한 요청만, path 는 프로젝트 안의 .equion 만 (숨김·링크로 밖은 resolve_inside 가 막는다).
    판 2 의 values·context 는 모양만 본다 (글·수·참거짓 — 경로인 칸은 equion 이 폴더 안인지 다시 본다)."""
    if op not in OPS:
        raise EquionError(t('모르는 요청입니다: {op}', op=op), 'denied')
    if not isinstance(args, dict) or (op == 'docs' and args):   # docs 는 인자를 받지 않는다 (D251)
        raise EquionError(t('요청의 값이 맞지 않습니다'), 'input')
    try:
        size = len(json.dumps(args, ensure_ascii=False))
    except (TypeError, ValueError):
        size = MAX_ARGS + 1
    if size > MAX_ARGS:
        raise EquionError(t('요청의 값이 너무 큽니다'), 'input')
    if 'values' in args and not _plain_values(args['values']):
        raise EquionError(t('요청의 값이 맞지 않습니다'), 'input')
    if 'context' in args:
        args = {**args, 'context': _context(root, op, args['context'])}
    if op in OBJECT_OPS and not _object_args(op, args):   # D255
        raise EquionError(t('요청의 값이 맞지 않습니다'), 'input')
    if op == 'screen' and 'path' in args:   # 시작 화면은 파일에 매이지 않는다 (객체 화면의 파일은 context 에)
        raise EquionError(t('요청의 값이 맞지 않습니다'), 'input')
    if op in ('run', 'form', 'screen') and not args.get('path'):   # 판 2 — 파일 없는 화면·프로젝트 동작(새 파일): 경로 없음
        return {k: v for k, v in args.items() if k != 'path'}
    if op in PATH_OPS or op in ('run', 'form') or (op == 'list' and args.get('folder')):
        key = 'folder' if op == 'list' else 'path'
        rel = args.get(key)
        if not isinstance(rel, str) or not rel.strip():
            raise EquionError(t('경로가 없습니다'), 'input')
        rel = rel.replace('\\', '/').strip('/')
        if op != 'list' and not rel.lower().endswith(EXTENSION):
            raise EquionError(t('.equion 파일만 엽니다: {path}', path=rel), 'denied')
        if op == 'new':
            parent = resolve_inside(root, rel.rsplit('/', 1)[0]) if '/' in rel else root
            name = rel.rsplit('/', 1)[-1]
            if parent is None or name.startswith('.') or not parent.is_dir():
                raise EquionError(t('프로젝트 안의 있는 폴더에만 만듭니다: {path}', path=rel), 'denied')
        else:
            target = resolve_inside(root, rel)
            if target is None:
                raise EquionError(t('프로젝트 밖이거나 숨긴 경로입니다: {path}', path=rel), 'denied')
        args = {**args, key: rel}
    return args
