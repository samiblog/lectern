"""한 일 (D218): Lectern 에서 연 프로젝트에서 만들고 고친 파일과 Claude Code 에 시킨 일을 날짜별로 (GET /api/activity).

Lectern 은 따로 적지 않는다 — 이미 남아 있는 흔적에서 볼 때마다 짓는다. 쓰는 것은 없다.
  - 파일 날짜: 프로젝트 안 파일의 만든 시각(st_birthtime)·고친 시각(st_mtime). 숨김·링크·제외 폴더는 트리와 같이 뺀다.
    문서 제목은 제목 기억(D140)에서만 — 파일을 열지 않는다.
  - Claude Code 의 요청 기록 ~/.claude/history.jsonl: 요청 글(display)·시각·띄운 폴더·세션. 붙여 넣은 내용(pastedContents)은 버린다.
    대화 기록보다 오래 남는다 (Claude Code 는 대화 기록을 30일쯤 뒤에 지운다).
  - Claude Code 의 대화 기록 ~/.claude/projects/<폴더>/<세션>.jsonl: 세션 제목(custom-title·ai-title), 사람이 친 요청
    (origin.kind == human), Claude 가 쓰거나 고친 파일의 경로(도구 결과의 filePath). Claude 의 답·도구 결과의 내용은 버린다.
원칙 3(고른 폴더와 그 하위만)의 예외라 좁게 둔다:
  - 프로젝트는 Lectern 에서 연 것뿐이다 (열린 탭, 설정의 recent·projects). 요청은 그 가운데 하나를 고를 뿐 새 경로를 읽게 하지 못한다.
  - Claude 기록은 그 프로젝트(와 하위 폴더)에서 띄운 세션만 남기고 나머지 줄은 읽자마자 버린다. 기록의 자리는 코드에 고정이다 (aistatus 처럼).
  - Lectern 프로그램 폴더 안(D71 — 예제)·링크·정션·숨김은 보지 않는다.
연결이 끊긴 드라이브의 폴더는 응답이 늦을 수 있어 프로젝트마다 따로 훑고, 늦으면 기다리지 않고 'slow' 로 둔다.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from . import paths, remote
from .aistatus import home_dir
from .scanner import DEFAULT_EXCLUDE_DIRS, _is_link, doc_kind, has_hidden_attr
from .titlecache import TitleCache

READ_WAIT = 8.0          # 한 번에 기다리는 시간(초). 넘은 프로젝트는 'slow' — 다음 번에 다시 본다
MAX_SEEN = 200_000       # 프로젝트 하나에서 훑는 파일·폴더 수
MAX_FILES = 3000         # 프로젝트 하나에서 돌려주는 바뀐 파일 수 (최근 것부터)
MAX_PROMPTS = 300        # 세션 하나에서 돌려주는 요청 수
MAX_WRITES = 2000        # 세션 하나에서 돌려주는 쓰기 수
PROMPT_LEN = 600         # 요청 글을 이만큼에서 자른다
MAX_DAYS = 400           # 한 번에 고를 수 있는 기간
COPIED_SLACK = 60.0      # 만든 시각이 고친 시각보다 이만큼(초) 넘게 늦으면 복사해 온 파일 ('가져옴')

_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix='activity')
_lock = threading.Lock()
_sessions: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}   # 대화 기록 파일 → ((크기, 수정 시각), 읽은 것)
_history: dict[str, Any] = {'sig': None, 'rows': []}                # 요청 기록 → (크기, 수정 시각), [(ms, 폴더, 글, 세션)]
MAX_CACHED = 600


def _norm(path: str | os.PathLike) -> str:
    return os.path.normcase(os.path.normpath(str(path)))


def _inside(path: str, root_norm: str) -> bool:
    p = _norm(path)
    return p == root_norm or p.startswith(root_norm.rstrip(os.sep) + os.sep)


def _ms(seconds: float) -> int:
    return int(round(seconds * 1000))


def _iso_ms(text: Any) -> int | None:
    """대화 기록의 시각 ('2026-11-21T21:15:40.080Z') → ms"""
    if not isinstance(text, str) or not text:
        return None
    try:
        return _ms(datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp())
    except ValueError:
        return None


def day_range(start: Any, end: Any) -> tuple[int, int]:
    """'YYYY-MM-DD' 두 날 (이 컴퓨터의 날짜) → [시작 ms, 끝 ms). 틀리면 ValueError"""
    a = date.fromisoformat(str(start))
    b = date.fromisoformat(str(end)) if end else a
    if b < a:
        a, b = b, a
    if (b - a).days > MAX_DAYS:
        raise ValueError('range')
    since = datetime.combine(a, datetime.min.time()).timestamp()
    until = datetime.combine(b + timedelta(days=1), datetime.min.time()).timestamp()
    return _ms(since), _ms(until)


# ---- 프로젝트 ----------------------------------------------------------------------

def known_roots(state: Any) -> list[tuple[Path, str | None]]:
    """Lectern 에서 연 프로젝트들 — 열린 탭(탭 차례), 설정의 recent·projects. (폴더, 열린 탭의 id). 프로그램 폴더 안은 뺀다"""
    out: list[tuple[Path, str | None]] = []
    seen: set[str] = set()

    def add(folder: Any, pid: str | None) -> None:
        if not isinstance(folder, str) or not folder:
            return
        key = _norm(folder)
        if key in seen:
            return
        seen.add(key)
        path = Path(folder)
        if getattr(state, 'mode', 'app') == 'remote' and not remote.listed(folder, state.remote_roots()):   # 원격 모드는 열 수 있는 폴더만 (D229)
            return
        if path.is_absolute() and not paths.is_protected(path):
            out.append((path, pid))

    for project in list(state.projects.values()):
        if not project.readonly:
            add(str(project.root), project.id)
    for folder in state.config.get('recent') or []:
        add(folder, None)
    projects = state.config.get('projects')
    for folder in projects if isinstance(projects, dict) else []:
        add(folder, None)
    return out


def _exclude(config: Any) -> frozenset[str]:
    extra = config.get('exclude_dirs') or []
    return DEFAULT_EXCLUDE_DIRS | frozenset(str(x).lower() for x in extra)


def _birth(st: os.stat_result) -> float | None:
    """만든 시각 — Windows 는 st_birthtime(3.12+)·st_ctime. 다른 OS 에서 모르면 None"""
    birth = getattr(st, 'st_birthtime', None)
    if birth is None and os.name == 'nt':
        birth = st.st_ctime
    return birth


def scan_files(root: Path, exclude: frozenset[str], since: int, until: int, titles: TitleCache | None) -> dict[str, Any]:
    """그 기간에 만들었거나 고친 파일 — {files: [{path, made, changed, copied, title, deck}], more}. 시각은 ms, 기간 밖이면 None"""
    hits: list[dict[str, Any]] = []
    seen = 0
    lo, hi = since / 1000, until / 1000

    def walk(rel: str) -> None:
        nonlocal seen
        try:
            with os.scandir(root / rel if rel else root) as it:
                entries = list(it)
        except OSError:
            return
        for entry in entries:
            seen += 1
            if seen > MAX_SEEN:
                return
            name = entry.name
            if name.startswith('.') or _is_link(entry):
                continue
            try:
                st = entry.stat(follow_symlinks=False)
                is_dir = entry.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if has_hidden_attr(st):
                continue
            path = f'{rel}/{name}' if rel else name
            if is_dir:
                if name.lower() not in exclude:
                    walk(path)
                continue
            birth = _birth(st)
            made = birth if birth is not None and lo <= birth < hi else None
            changed = st.st_mtime if lo <= st.st_mtime < hi else None
            if made is None and changed is None:
                continue
            row: dict[str, Any] = {'path': path, 'made': _ms(made) if made is not None else None,
                                   'changed': _ms(changed) if changed is not None else None,
                                   'copied': birth is not None and birth - st.st_mtime > COPIED_SLACK}
            if titles is not None and doc_kind(name):
                info = titles.get(path, st) or titles.last(path)
                if info:
                    row['title'], row['deck'] = info[0], info[1]
            hits.append(row)

    walk('')
    hits.sort(key=lambda r: max(r['made'] or 0, r['changed'] or 0), reverse=True)
    return {'files': hits[:MAX_FILES], 'more': len(hits) > MAX_FILES or seen > MAX_SEEN}


# ---- Claude Code 의 기록 -------------------------------------------------------------

def claude_dir(home: Path | None = None) -> Path:
    return (home or home_dir()) / '.claude'


def _enc(path: str) -> str:
    """Claude Code 가 대화 기록 폴더의 이름을 짓는 법 — 글자·숫자가 아닌 것은 모두 '-' (한글도)"""
    return re.sub(r'[^A-Za-z0-9]', '-', path)


_USER = re.compile(r'"type"\s*:\s*"user"')


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):   # 그림을 붙인 요청 — 글 조각만
        return '\n'.join(b.get('text', '') for b in content if isinstance(b, dict) and b.get('type') == 'text' and isinstance(b.get('text'), str))
    return ''


def _human_prompt(d: dict[str, Any]) -> str | None:
    """사람이 친 요청이면 그 글 (도구 결과·알림·명령·이어 쓰기 요약·안쪽 메시지는 None)"""
    if d.get('type') != 'user' or d.get('isMeta') or d.get('isSidechain') or d.get('isCompactSummary') or 'toolUseResult' in d:
        return None
    origin = d.get('origin')
    if isinstance(origin, dict) and origin.get('kind') != 'human':
        return None
    message = d.get('message')
    text = _text_of(message.get('content') if isinstance(message, dict) else None).strip()
    if not text or text.startswith('<') or text.startswith('Caveat:'):
        return None   # <command-name>·<task-notification>·<local-command-stdout> 같은 안쪽 글
    return text[:PROMPT_LEN]


def _read_transcript(path: Path, writes_only: bool = False) -> dict[str, Any]:
    """대화 기록 하나 — {cwd, title, prompts: [(ms, 글)], writes: [(ms, 절대 경로, create|edit)]}. 필요한 줄만 JSON 으로 읽는다"""
    cwd: str | None = None
    ai_title = custom = None
    prompts: list[tuple[int, str]] = []
    writes: list[tuple[int, str, str]] = []
    try:
        fh = open(path, encoding='utf-8', errors='replace')
    except OSError:
        return {'cwd': None, 'title': None, 'prompts': [], 'writes': []}
    with fh:
        for line in fh:
            want = False
            if '"filePath"' in line and '"toolUseResult"' in line:
                want = True
            elif not writes_only and ('"ai-title"' in line or '"custom-title"' in line):
                want = True
            elif not writes_only and '"toolUseResult"' not in line and _USER.search(line, 0, 4000):
                want = True
            elif cwd is None and '"cwd"' in line[:4000]:
                want = True
            if not want:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            if cwd is None and isinstance(d.get('cwd'), str):
                cwd = d['cwd']
            kind = d.get('type')
            if kind == 'ai-title' and isinstance(d.get('aiTitle'), str):
                ai_title = d['aiTitle']
                continue
            if kind == 'custom-title' and isinstance(d.get('customTitle'), str):
                custom = d['customTitle']
                continue
            at = _iso_ms(d.get('timestamp'))
            if at is None:
                continue
            result = d.get('toolUseResult')
            if isinstance(result, dict) and isinstance(result.get('filePath'), str) and (
                    'structuredPatch' in result or result.get('type') in ('create', 'update')):
                writes.append((at, result['filePath'], 'create' if result.get('type') == 'create' else 'edit'))
                continue
            if not writes_only:
                text = _human_prompt(d)
                if text:
                    prompts.append((at, text))
    return {'cwd': cwd, 'title': (custom or ai_title or None), 'prompts': prompts, 'writes': writes}


def _cached(path: Path, st: os.stat_result, writes_only: bool) -> dict[str, Any]:
    key = f'{_norm(path)}|{int(writes_only)}'
    sig = (st.st_size, st.st_mtime_ns)
    with _lock:
        hit = _sessions.get(key)
        if hit and hit[0] == sig:
            return hit[1]
    data = _read_transcript(path, writes_only)
    with _lock:
        if len(_sessions) > MAX_CACHED:
            _sessions.clear()
        _sessions[key] = (sig, data)
    return data


def _history_rows(base: Path) -> list[tuple[int, str, str, str | None]]:
    """요청 기록 — [(ms, 띄운 폴더, 글, 세션)]. 붙여 넣은 내용은 읽지 않는다"""
    path = base / 'history.jsonl'
    try:
        st = path.stat()
    except OSError:
        return []
    sig = (str(path), st.st_size, st.st_mtime_ns)
    with _lock:
        if _history['sig'] == sig:
            return _history['rows']
    rows: list[tuple[int, str, str, str | None]] = []
    try:
        with open(path, encoding='utf-8', errors='replace') as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(d, dict):
                    continue
                at, folder, text = d.get('timestamp'), d.get('project'), d.get('display')
                if not isinstance(at, (int, float)) or not isinstance(folder, str) or not isinstance(text, str):
                    continue
                text = text.strip()
                if not text or re.fullmatch(r'/\S+', text):   # /clear 같은 명령 하나
                    continue
                sid = d.get('sessionId')
                rows.append((int(at), folder, text[:PROMPT_LEN], sid if isinstance(sid, str) else None))
    except OSError:
        return []
    with _lock:
        _history.update(sig=sig, rows=rows)
    return rows


def _rel_inside(path: str, root: Path, root_norm: str, exclude: frozenset[str]) -> str | None:
    """Claude 가 쓴 파일의 절대 경로 → 프로젝트 기준 경로. 밖이거나 숨김('.'으로 시작)·제외 폴더 안이면 None"""
    if not _inside(path, root_norm):
        return None
    try:
        rel = Path(os.path.normpath(path)).relative_to(Path(os.path.normpath(str(root)))).as_posix()
    except ValueError:
        try:
            rel = os.path.relpath(path, str(root)).replace(os.sep, '/')
        except ValueError:
            return None
    parts = [p for p in rel.split('/') if p and p != '.']
    if not parts or any(p.startswith('.') or p == '..' for p in parts) or any(p.lower() in exclude for p in parts[:-1]):
        return None
    return '/'.join(parts)


def claude_sessions(root: Path, exclude: frozenset[str], since: int, until: int, home: Path | None = None) -> list[dict[str, Any]]:
    """그 프로젝트(와 하위 폴더)에서 띄운 Claude Code 세션 가운데 그 기간에 요청이나 쓰기가 있는 것.
    [{id, title, where(띄운 폴더 — 프로젝트 기준), prompts: [{at, text}], writes: [{at, path, op, gone}], more, older}]
    older: 대화 기록이 지워져 요청 기록만 남은 세션 (제목·쓴 파일을 모른다)"""
    base = claude_dir(home)
    root_norm = _norm(root)
    enc = _enc(str(root)).lower()
    found: dict[str, dict[str, Any]] = {}
    projects = base / 'projects'
    try:
        dirs = [e for e in os.scandir(projects) if e.is_dir(follow_symlinks=False)
                and (e.name.lower() == enc or e.name.lower().startswith(enc + '-'))]
    except OSError:
        dirs = []
    for folder in dirs:
        try:
            files = [e for e in os.scandir(folder.path) if e.name.endswith('.jsonl') and e.is_file(follow_symlinks=False)]
        except OSError:
            continue
        for entry in files:
            try:
                st = entry.stat()
            except OSError:
                continue
            if st.st_mtime * 1000 < since:   # 기간 전에 끝난 세션
                continue
            data = _cached(Path(entry.path), st, False)
            if not data['cwd'] or not _inside(data['cwd'], root_norm):   # 이름이 겹친 다른 폴더 (한글이 모두 '-' 라)
                continue
            sid = entry.name[:-6]
            writes = list(data['writes'])
            sub = Path(folder.path) / sid / 'subagents'   # 세션 안의 하위 에이전트가 쓴 것
            try:
                for e in os.scandir(sub):
                    if e.name.endswith('.jsonl') and e.is_file(follow_symlinks=False):
                        writes += _cached(Path(e.path), e.stat(), True)['writes']
            except OSError:
                pass
            found[sid] = {'id': sid, 'title': data['title'], 'cwd': data['cwd'], 'prompts': data['prompts'], 'writes': writes, 'older': False}
    for at, folder, text, sid in _history_rows(base):   # 대화 기록이 없는 세션 (지워졌거나 남기지 않은 것)
        if not since <= at < until or not _inside(folder, root_norm):
            continue
        key = sid or 'h:' + time.strftime('%Y-%m-%d', time.localtime(at / 1000)) + ':' + folder
        if sid and sid in found and not found[sid]['older']:
            continue
        got = found.setdefault(key, {'id': sid or key, 'title': None, 'cwd': folder, 'prompts': [], 'writes': [], 'older': True})
        got['prompts'].append((at, text))
    out: list[dict[str, Any]] = []
    for s in found.values():
        prompts = sorted((p for p in s['prompts'] if since <= p[0] < until), key=lambda p: p[0])
        writes_in: list[dict[str, Any]] = []
        exists: dict[str, bool] = {}
        for at, path, op in sorted(s['writes'], key=lambda w: w[0]):
            if not since <= at < until:
                continue
            rel = _rel_inside(path, root, root_norm, exclude)
            if rel is None:
                continue
            if rel not in exists:
                exists[rel] = (root / rel).exists()
            writes_in.append({'at': at, 'path': rel, 'op': op, 'gone': not exists[rel]})
        if not prompts and not writes_in:
            continue
        where = _rel_inside(s['cwd'], root, root_norm, frozenset()) if _norm(s['cwd']) != root_norm else ''
        out.append({'id': s['id'], 'title': s['title'], 'where': where or '', 'older': s['older'],
                    'prompts': [{'at': at, 'text': text} for at, text in prompts[:MAX_PROMPTS]],
                    'writes': writes_in[:MAX_WRITES], 'more': len(prompts) > MAX_PROMPTS or len(writes_in) > MAX_WRITES})
    out.sort(key=lambda s: min([p['at'] for p in s['prompts']] + [w['at'] for w in s['writes']]))
    return out


# ---- 모으기 ---------------------------------------------------------------------------

def _one(root: Path, exclude: frozenset[str], since: int, until: int, titles: TitleCache | None, with_claude: bool) -> dict[str, Any]:
    if not root.is_dir():
        return {'error': 'missing'}
    data = scan_files(root, exclude, since, until, titles)
    data['sessions'] = claude_sessions(root, exclude, since, until) if with_claude else []
    if os.name == 'nt' and not str(root).startswith('\\\\'):   # 설정의 projects 는 소문자로 적혀 있다 — 이름은 실제 글자로 (\\서버 는 묻지 않는다, D29)
        try:
            data['real'] = os.path.realpath(root)
        except (OSError, ValueError):
            pass
    return data


def collect(state: Any, since: int, until: int, pid: str | None = None) -> dict[str, Any]:
    """한 일의 재료. pid 가 있으면 그 탭의 프로젝트만, 없으면 Lectern 에서 연 프로젝트 모두.
    {claude(Claude 기록을 읽는지), projects: [{root, name, tab, files, sessions, more} | {root, name, tab, error: missing|slow}]}"""
    config = state.config
    with_claude = config.get('activity_claude') is not False and getattr(state, 'mode', 'app') != 'remote'   # 원격 모드는 개인 폴더(홈)를 읽지 않는다 (D229)
    if pid is not None:
        project = state.get(pid)
        targets = [(project.root, project.id)] if project is not None and not project.readonly else []
    else:
        targets = known_roots(state)
    open_projects = {p.id: p for p in list(state.projects.values())}
    jobs: list[tuple[Path, str | None, Future]] = []
    for root, tab in targets:
        project = open_projects.get(tab) if tab else None
        exclude = project.exclude if project else _exclude(config)
        titles = project.titles if project else TitleCache(root, config.path.parent)
        jobs.append((root, tab, _pool.submit(_one, root, exclude, since, until, titles, with_claude)))
    deadline = time.monotonic() + READ_WAIT
    out = []
    for root, tab, job in jobs:
        try:
            data = job.result(timeout=max(0.01, deadline - time.monotonic()))
        except FutureTimeout:
            data = {'error': 'slow'}
        real = Path(data.pop('real', None) or root)
        out.append({'root': str(real), 'name': real.name or str(real), 'tab': tab} | data)
    return {'claude': with_claude, 'projects': out}
