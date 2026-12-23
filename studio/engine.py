"""분석 엔진 equion 과의 연결 (S2 · 옛 D249~D255): equion 을 작업 프로세스로 띄워 .equion 파일을 읽고 고친다 — 분석 공간이 쓴다.

- 어느 equion 인지: Studio 설치 파일에 든 것(`bundled`)이 먼저, 없으면(개발 중) 설정 폴더의 addons\\equion.json (`equion lectern install` 이 쓴 등록 —
  읽기만). 등록에서 쓰는 값은 실행 파일의 전체 경로 하나뿐이고 인자는 여기서 정한다 (`serve --stdio <프로젝트 폴더>`). 이름만으로 띄우지 않는다
  (코어의 원칙 5 — D29). equion.exe 가 없는 런타임이면 python.exe 와 정해진 인자 `-I -m equion` 하나만 받는다 (`MODULE_ARGS`).
- 작업 프로세스: 프로젝트마다 하나, 처음 부를 때 띄우고 탭을 닫거나 앱이 끝날 때 끝낸다. 앱이 죽어도 입력이 닫혀 저절로 끝난다.
  표준 입출력으로 JSON 한 줄씩 (equion 의 규약 판 3 — equion 저장소 docs/reference/protocol.md). 요청은 한 번에 하나이고, 오래 걸리는 일은 답이 오기 전에
  진행 줄이 온다. 멈출 때는 cancel 을 보내고, 곧 멈추지 않으면 프로세스를 끝낸다 (S9).
- 코어 원칙 1 의 예외 (S1): 사용자가 분석 공간에서 '실행'·'만들기'를 누르거나 명령 줄에서 Enter 를 칠 때만 그 .equion 파일 하나를 고치거나 새로 하나
  만든다. 고치는 것은 equion 이 한다 (자물쇠·고친 차례 — 터미널의 Claude 와 함께 써도 꼬이지 않는다).
- 경로: 화면이 보낸 path 는 여기서도 resolve_inside 로 프로젝트 안·숨김 아님·.equion 인지 본다 (equion 도 다시 본다).
- 원격 모드에서는 원격 터미널(remote_terminal)을 켠 때만 쓴다 (routes.py 의 remote_off — 옛 D250).
- 화면은 '화면 낱말'(UI — 블록·칸·명령·기능·아이콘)만 안다: 시작 화면(screen)·폼(form)·실행(run)·요청 글·고른 것으로 할 일(verbs)·명령 줄(line)·
  제안(complete)·한 일(history)을 모두 equion 이 보낸다 — equion 에 기능이 늘어도 Studio 는 그대로다. 낱말을 늘릴 때만 고친다 (E1 의 경계).
- 규약 판 1 과 객체 요청이 없는 equion(0.11 까지)은 받지 않는다 — 까닭과 할 일을 알린다 (S1).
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

from lectern import __version__
from lectern.i18n import t
from lectern.paths import config_dir, resource_dir
from lectern.scanner import resolve_inside

PROTOCOL = 3                # 말하는 규약 판 — 3: 하는 동안의 진행 줄과 멈춤(cancel) (S9)
NEEDS = '0.13.0'            # 값 격자(values)와 보기만 하는 줄(readonly)이 든 첫 equion (S6)
# 화면 낱말 (옛 D252) — 화면(web/js/data.js 의 V2_UI)이 그릴 줄 아는 것. equion 은 이 안에서만 쓴다 (모르는 것은 대체 낱말로).
# 늘릴 때는 화면의 그리는 코드와 함께 (tests/test_engine.py 가 화면 쪽 목록과 같은지 본다)
UI = {
    'blocks': ['md', 'form', 'list', 'buttons'],
    'fields': ['text', 'textarea', 'number', 'check', 'select', 'cards', 'buttons', 'project-file', 'project-folder', 'period'],
    'commands': ['open', 'form', 'run', 'view', 'docs', 'ask', 'object', 'grid'],
    'features': ['suggest', 'suffix', 'more', 'sections', 'preview', 'live', 'notice', 'objects', 'multi', 'verbs', 'object-screen', 'quickline', 'row-fields', 'preview-chart', 'studio', 'facts'],   # studio: 분석 공간의 화면이다 — equion 의 설명서·화면 글이 이것으로 갈린다 (0.13 부터)
    'icons': ['equation', 'model', 'note', 'chart', 'table', 'other', 'series', 'group', 'scenario'],
}
MAX_ARGS = 256 * 1024       # 요청 하나의 값 (폼의 글) — 넘으면 거른다
EXTENSION = '.equion'
START_WAIT = 60.0           # 뜨는 데 (Python·equion 을 불러오는 데 몇 초)
CALL_WAIT = 600.0           # 요청 하나 (풀기·전망도 보통 몇 초)
QUICK_WAIT = 0.4            # 치는 동안 부르는 짧은 요청(제안·미리보기)이 앞의 계산을 기다리는 데 — 넘으면 busy, 화면은 조용히 넘기고 다음에 다시 묻는다 (D255)
STOP_WAIT = 2.0             # 멈추라고 한 뒤 기다리는 데 — 안에서 끊을 자리가 없는 계산이면 프로세스를 끝낸다 (S9)
LOOK_WAIT = 3.0             # 문서의 출처를 다시 볼 때 앞의 계산을 기다리는 데 — 넘으면 busy (S5)
OPS = frozenset({'list', 'outline', 'catalog', 'view', 'run', 'new', 'check', 'docs', 'screen', 'form',
                 'objects', 'verbs', 'line', 'complete', 'history', 'values', 'undo', 'redo'})   # 화면이 부를 수 있는 요청 (hello 는 여기서. docs — D251, screen·form — 판 2, D252, 뒤의 다섯 — D255, values — S6, undo·redo — S8)
# 객체 중심의 요청(D255)과 값 격자(S6)·되돌리기(S8)가 받는 값 — 이 밖의 것은 받지 않는다. path 는 모두 꼭 있어야 한다
OBJECT_OPS = {'objects': frozenset({'path'}), 'verbs': frozenset({'path', 'names'}), 'line': frozenset({'path', 'text', 'revision', 'dry'}),
              'complete': frozenset({'path', 'text', 'cursor', 'history'}), 'history': frozenset({'path', 'limit'}),
              'values': frozenset({'path', 'names', 'start', 'count'}), 'undo': frozenset({'path', 'revision'}), 'redo': frozenset({'path', 'revision'})}
PATH_OPS = frozenset({'outline', 'view', 'new', 'check', *OBJECT_OPS})     # path 가 꼭 있는 요청 (run·form 은 판 2 에서 없어도 된다 — 프로젝트 동작)
MAX_LINE = 4000             # 명령 줄 한 줄의 글자
MAX_NAMES = 500             # 고른 객체의 수
MAX_HISTORY = 200           # 화면이 기억한 줄 (complete 의 history)
MODULE_ARGS = ['-I', '-m', 'equion']   # 등록의 args 로 받는 단 하나 — python.exe 로 equion 을 모듈로 띄울 때 (설치 파일의 런타임)
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class EquionError(Exception):
    """kind: input(입력) · denied · conflict(그사이 바뀜) · busy · cancelled(사람이 멈춤 — S9) · internal · gone(작업 프로세스가 끝남) · missing(등록 없음) · old(판이 맞지 않음)"""

    def __init__(self, message: str, kind: str = 'internal', detail: str = '', cells: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.kind = kind
        self.detail = detail
        self.cells = cells if isinstance(cells, list) else []   # 값 고치기에서 틀린 칸들 — [{index, name, period, why}] (S6)


def advice(message: str, has_bundle: bool) -> str:
    """더 새 equion 이 쓴 파일이면 할 일을 덧붙인다 — 함께 든 equion 은 따로 올리는 것이 아니라 Studio 를 새 판으로 올린다 (S4)"""
    if has_bundle and re.search(r'형식 판 \d+.*새것', message):   # i18n-ok — equion 이 보낸 글
        return message + '\n' + t('이 equion 은 Lectern Studio 에 함께 든 것입니다 — Lectern Studio 를 새 판으로 올리면 열립니다')
    return message


# ---- 등록 ---------------------------------------------------------------------------

def bundle_dir() -> Path:
    """설치 파일에 함께 든 equion (S4 — studio/build.py 가 넣는다): bin\\equion.exe · runtime\\python.exe · bundle.json"""
    return resource_dir() / 'equion'


def bundled() -> dict[str, Any] | None:
    """함께 든 equion — registration() 과 같은 꼴. 개발 중에는 없다"""
    base = bundle_dir()
    try:
        info = json.loads((base / 'bundle.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    exe = base / 'runtime' / 'python.exe'
    if not isinstance(info, dict) or not exe.is_file():
        return None
    skill = base / str(info.get('skill') or '')
    return {'exe': str(exe), 'args': list(MODULE_ARGS), 'version': str(info.get('version') or ''), 'protocol': info.get('protocol'),
            'skill': _skill_dir(str(skill)), 'bundled': True}


def path_dirs() -> list[str]:
    """터미널의 PATH 앞에 둘 폴더 — 함께 든 equion 의 bin (터미널의 Claude 도 같은 equion 을 쓰게)"""
    base = bundle_dir() / 'bin'
    return [str(base)] if (base / 'equion.exe').is_file() else []


def addon_file() -> Path:
    return config_dir() / 'addons' / 'equion.json'


def current() -> dict[str, Any] | None:
    """지금 쓸 equion — 함께 든 것, 없으면 등록"""
    return bundled() or registration()


def registration() -> dict[str, Any] | None:
    """등록을 읽어 쓸 값만 — {exe, args, version, protocol, skill}. 없으면 None, 틀렸으면 {'problem': 까닭}."""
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
    proto = raw.get('protocol') if isinstance(raw.get('protocol'), int) else None
    ver = raw.get('version') if isinstance(raw.get('version'), str) else ''
    return {'exe': exe, 'args': list(MODULE_ARGS) if args else [], 'version': ver[:40], 'protocol': proto,
            'skill': _skill_dir(raw.get('skill'))}


SKILL_NAME = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')


def _skill_dir(value: Any) -> str | None:
    """등록의 스킬 폴더 (D253 — equion 0.11.1 부터): 전체 경로이고 SKILL.md 가 든 폴더만. 없거나 틀렸으면 None (옛 equion 이면 없다)"""
    if not isinstance(value, str) or not os.path.isabs(value) or value.startswith('\\\\'):
        return None
    return value if os.path.isfile(os.path.join(value, 'SKILL.md')) else None


def skills() -> list[dict[str, Any]]:
    """AI 도구에 넣을 equion 의 스킬 (옛 D253 — 설정 'AI 도구' 의 'Equion 스킬'): [{name, tab, version, src}].
    name 은 스킬 폴더의 이름 — SKILL.md 맨 앞 설정의 name (영문 소문자 · 숫자 · '-'), 없으면 equion. 없거나 틀렸으면 빈 목록"""
    reg = current()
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
    return [{'name': name, 'tab': 'Equion', 'version': reg['version'], 'src': src}]


def _ver(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r'\d+', v)[:3])


def status() -> dict[str, Any]:
    """분석 공간이 쓸 equion — 작업 프로세스를 띄우지 않는다. {ready, version, problem?, bundled, newer?}
    newer: 함께 든 것보다 새 equion 이 따로 등록되어 있다 (알리기만 — 쓰는 것은 함께 든 것이다, S4)"""
    reg = current()
    if reg is None:
        return {'ready': False, 'problem': t('equion 이 없습니다 — equion 을 설치하고 터미널에서 equion lectern install 을 치면 여기서 씁니다')}
    if 'problem' in reg:
        return {'ready': False, 'problem': reg['problem']}
    out: dict[str, Any] = {'ready': True, 'version': reg['version'], 'bundled': bool(reg.get('bundled'))}
    if reg.get('bundled'):
        other = registration()
        if other and 'problem' not in other and _ver(other['version']) > _ver(reg['version']):
            out['newer'] = other['version']
    return out


# ---- 작업 프로세스 ---------------------------------------------------------------------

def _stopped() -> EquionError:
    return EquionError(t('그만두었습니다 — 파일은 그대로입니다'), 'cancelled')


class Job:
    """맡긴 일 하나 — 줄 서 있거나 도는 중 (S9). work 는 화면이 붙인 표: 이것으로 진행을 묻고 이 일만 멈춘다"""

    def __init__(self, work: str = '') -> None:
        self.work = work
        self.rid: int | None = None          # equion 에 보낸 요청의 id — 도는 동안만
        self.since: float | None = None      # 차례가 온 때 (줄 서 있으면 None)
        self.progress: dict[str, Any] = {}
        self.stop = False                    # 사람이 멈추라고 했다
        self.over = threading.Event()

    def now(self) -> dict[str, Any]:
        if self.since is None:
            return {'state': 'waiting'}
        return {'state': 'running', 'seconds': round(time.monotonic() - self.since, 1), **self.progress}


def _progress(v: Any) -> dict[str, Any]:
    """진행 줄에서 쓸 것만 — {text, done, total}. 끝을 모르면 total 이 없다"""
    if not isinstance(v, dict):
        return {}
    out: dict[str, Any] = {'text': str(v.get('text') or '')[:200]}
    done, total = v.get('done'), v.get('total')
    if _is_int(done) and done >= 0:
        out['done'] = done
        if _is_int(total) and total > 0:
            out['total'] = max(total, done)
    return out


class Worker:
    """프로젝트 하나의 작업 프로세스. command 는 시험만 바꾼다 (실제는 등록의 exe 와 정한 인자)."""

    def __init__(self, root: Path, command: list[str] | None = None) -> None:
        self.root = root
        self._command = command
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._seq = 0
        self.info: dict[str, Any] = {}      # ready 줄과 hello 의 답 (equion 판 등)
        self._write = threading.Lock()      # 요청을 쓰는 줄 — 일을 보내는 쪽과 멈추라는 쪽이 섞이지 않게
        self._jobs: list[Job] = []          # 줄 서 있거나 도는 일
        self._job: Job | None = None        # 도는 일

    @property
    def alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _cmd(self) -> list[str]:
        if self._command:
            return [*self._command, str(self.root)]
        reg = current()
        if reg is None:
            raise EquionError(status()['problem'], 'missing')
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
        try:
            hello = self._exchange('hello', {'client': 'Lectern Studio', 'client_version': __version__, 'protocol': PROTOCOL, 'ui': UI}, START_WAIT)
        except EquionError as e:   # 옛 equion(0.10.x)은 ui 를 모르는 인자로 거절한다
            if e.kind != 'input':
                raise
            hello = {'compatible': False}
        self.info.update(hello)
        if not hello.get('compatible') or not OBJECT_OPS.keys() <= set(hello.get('ops') or []):
            self.stop()
            raise EquionError(t('이 equion({v})은 분석 공간이 쓰는 기능이 없습니다 — equion {need} 이상을 설치하세요', v=self.info.get('equion') or '?', need=NEEDS), 'old')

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

    def _send(self, op: str, args: dict[str, Any], job: Job | None = None) -> int:
        proc = self._proc
        if proc is None or proc.stdin is None:
            raise OSError('gone')
        with self._write:
            if job is not None and job.stop:
                raise _stopped()
            self._seq += 1
            rid = self._seq
            proc.stdin.write((json.dumps({'id': rid, 'op': op, 'args': args}, ensure_ascii=False) + '\n').encode('utf-8'))
            proc.stdin.flush()
            if job is not None:
                job.rid = rid
        return rid

    def _exchange(self, op: str, args: dict[str, Any], timeout: float, job: Job | None = None) -> Any:
        """요청 하나를 보내고 답을 기다린다. timeout 은 줄과 줄 사이 — 진행 줄이 오는 동안은 끝내지 않는다"""
        try:
            rid = self._send(op, args, job)
        except (OSError, ValueError) as e:
            self.stop()
            raise EquionError(t('Equion 작업 프로세스와 끊겼습니다 — 다시 실행하면 새로 띄웁니다'), 'gone') from e
        while True:
            resp = self._read(timeout)
            if resp.get('id') != rid:      # 멈추라는 요청의 답 등
                continue
            if 'progress' in resp and 'ok' not in resp:
                if job is not None:
                    job.progress = _progress(resp['progress'])
                continue
            break
        if job is not None:
            job.rid = None
        if not resp.get('ok'):
            if resp.get('kind') == 'cancelled':
                raise _stopped()
            raise EquionError(advice(str(resp.get('error') or ''), bundled() is not None), str(resp.get('kind') or 'internal'), str(resp.get('detail') or ''), resp.get('cells'))
        return resp.get('result')

    def _turn(self, job: Job, limit: float) -> None:
        """차례를 기다린다 — 기다리는 동안 멈추라고 하면 줄에서 뺀다"""
        end = time.monotonic() + limit
        while not self._lock.acquire(timeout=max(0.0, min(0.1, end - time.monotonic()))):
            if job.stop:
                raise _stopped()
            if time.monotonic() >= end:
                raise EquionError(t('Equion 이 다른 일을 하는 중입니다 — 끝난 뒤 다시 하세요'), 'busy')

    def call(self, op: str, args: dict[str, Any], timeout: float = CALL_WAIT, wait: float | None = None, work: str = '') -> Any:
        """요청 하나. wait: 앞의 요청이 끝나기를 기다릴 시간 (없으면 timeout 만큼 — 치는 동안의 짧은 요청은 QUICK_WAIT). work: 화면이 붙인 표 (S9)"""
        job = Job(work)
        self._jobs.append(job)
        try:
            self._turn(job, timeout if wait is None else wait)
            try:
                if job.stop:
                    raise _stopped()
                self._job, job.since = job, time.monotonic()
                if not self.alive:
                    self._start()
                return self._exchange(op, args, timeout, job)
            except EquionError as e:
                if job.stop and e.kind == 'gone':   # 멈추려고 프로세스를 끝냈다 — 끊긴 것이 아니다
                    raise _stopped() from e
                raise
            finally:
                self._job = None
                self._lock.release()
        finally:
            self._jobs.remove(job)
            job.over.set()

    def progress(self, work: str) -> dict[str, Any]:
        """그 일의 지금 — {state: waiting · running · none, seconds, text, done, total}. work 가 비었으면 도는 일과 그 표 (화면을 다시 불러왔을 때)"""
        if not work:
            job = self._job
            return {**job.now(), 'work': job.work} if job and job.work else {'state': 'none'}
        job = next((j for j in list(self._jobs) if j.work == work), None)
        return job.now() if job else {'state': 'none'}

    def cancel(self, work: str = '') -> str:
        """일을 멈춘다 (S9). work 가 비었으면 도는 일. 줄 서 있던 일은 빼고, 도는 일은 equion 에 멈추라고 한 뒤 STOP_WAIT 까지 기다렸다가 안 되면
        프로세스를 끝낸다 — 파일은 임시 파일에 쓰고 바꿔 끼우므로 반쯤 쓴 채 남지 않는다. 돌려주는 것: none · stopped · ended(프로세스를 끝냄)"""
        job = next((j for j in list(self._jobs) if j.work == work), None) if work else self._job
        if job is None:
            return 'none'
        with self._write:
            job.stop = True
            rid = job.rid
        if job is self._job and rid is not None:
            try:
                self._send('cancel', {'id': rid})
            except (OSError, ValueError):
                pass
        if job.over.wait(STOP_WAIT):
            return 'stopped'
        if job is self._job:
            self.stop(now=True)
        job.over.wait(STOP_WAIT)
        return 'ended'

    def stop(self, now: bool = False) -> None:
        """작업 프로세스를 끝낸다. now: 도는 일이 끝나기를 기다리지 않는다"""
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
            if now:
                proc.kill()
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


class Workers:
    """프로젝트(id)마다 작업 프로세스 하나 — routes.py 가 쓰고, 탭을 닫거나 앱이 끝날 때 끝낸다."""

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

    def peek(self, pid: str) -> Worker | None:
        """이미 있는 것만 — 새로 띄우지 않는다"""
        with self._lock:
            return self._items.get(pid)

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
    """객체 중심의 요청(D255)과 값 격자(S6)의 값이 맞는 꼴인지 — 정한 칸만, 글·수의 크기까지 (무엇을 뜻하는지는 equion 이 본다)"""
    if set(args) - OBJECT_OPS[op]:
        return False
    if op == 'verbs':
        return _names(args.get('names'))
    if op == 'values':
        return _names(args.get('names', [])) and _is_int(args.get('start', 0)) and _is_int(args.get('count', 0)) and args.get('count', 0) >= 0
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
    if op in ('undo', 'redo'):
        return _is_int(args.get('revision'))   # 어느 내용에서 되돌리는지 꼭 말한다 — 그사이 바뀌었으면 하지 않게
    if op == 'history':
        return _is_int(args.get('limit', 1)) and 1 <= args.get('limit', 1) <= 500
    return True


def quick(op: str, args: dict[str, Any]) -> bool:
    """치는 동안 부르는 짧은 요청인지 — 제안과 명령 줄의 미리보기(dry). 계산 중이면 오래 기다리지 않는다 (D255)"""
    return op == 'complete' or (op == 'line' and args.get('dry') is True)


def changes_file(op: str, args: dict[str, Any]) -> bool:
    """파일을 고칠 수 있는 요청인지 — 보기만 하는 프로젝트(D71)에서 막는다. 명령 줄(line)은 미리보기(dry)만 두고 막는다 (D255)"""
    return op in ('run', 'new', 'undo', 'redo') or (op == 'line' and args.get('dry') is not True)


def look(worker: Worker, root: Path, args: Any, wait: float | None = None) -> Any:
    """보기 명령 하나 (S5) — 문서에 적힌 출처를 다시 볼 때 쓴다. 문서의 글은 믿을 수 없으므로 readonly 로 부른다: 파일을 고치는 줄이면 equion 이
    하지 않고 denied 로 답한다 (묻고 다시 부르는 사이의 틈이 없다 — S6). 설명서('? est')는 보기가 아니다. args: {path, text}"""
    args = check_args(root, 'line', args if isinstance(args, dict) and args.keys() <= {'path', 'text'} else None)
    try:
        result = worker.call('line', {**args, 'readonly': True}, wait=wait)
    except EquionError as e:
        if e.kind != 'denied':
            raise
        result = None
    if not isinstance(result, dict) or result.get('help') or result.get('changed') is not False:
        raise EquionError(t('보기만 하는 명령이 아니어서 하지 않았습니다: {text}', text=args['text']), 'denied')
    return result


def _context(root: Path, op: str, context: Any) -> dict[str, Any]:
    """화면의 문맥 — 글·수·참거짓만. 객체 화면(screen — D255)과 그 보기(run — S15)는 고른 이름들(names)도, 객체 화면은 파일(path)도 받는다. path 는 요청의 path 와 같게 본다"""
    bad = EquionError(t('요청의 값이 맞지 않습니다'), 'input')
    if not isinstance(context, dict):
        raise bad
    names = context.get('names') if op in ('screen', 'run') else None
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
