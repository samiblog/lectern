"""프로젝트 폴더 스캔과 경로 안전 검사.

트리에서 빠지는 것
- 이름이 '.'으로 시작하는 파일·폴더 (.git, .claude, .venv …)
- Windows 숨김(HIDDEN)·시스템(SYSTEM) 속성 파일·폴더
- 심볼릭 링크와 정션 (순환·프로젝트 밖 참조 방지)
- 제외 폴더 (node_modules, __pycache__ … + 설정의 exclude_dirs)
- 문서(.md, .html)가 하나도 없는 폴더
- html 은 앱 소스·빌드 결과인 경우가 많아, src·public·static·templates·web·www·frontend·out 폴더 안에서는
  문서로 보지 않는다 (md 는 그대로 보인다). 설정 html_exclude_dirs 로 이름을 더한다 (D27)
"""
from __future__ import annotations

import os
import re
import stat
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from .docinfo import cached_info, doc_info
from .osutil import how_to_open

DOC_TYPES = {'.md': 'markdown', '.markdown': 'markdown', '.html': 'html', '.htm': 'html', '.pdf': 'pdf'}   # PDF 는 보기만 (D201)
DEFAULT_HTML_EXCLUDE_DIRS = frozenset({'src', 'public', 'static', 'templates', 'web', 'www', 'frontend', 'out'})
DEFAULT_EXCLUDE_DIRS = frozenset({
    'node_modules', '__pycache__', 'venv', 'env', 'dist', 'build', 'target',
    'site-packages', 'htmlcov',
})
_HIDDEN_ATTRS = getattr(stat, 'FILE_ATTRIBUTE_HIDDEN', 0x2) | getattr(stat, 'FILE_ATTRIBUTE_SYSTEM', 0x4)
_JUNCTION_TAG = getattr(stat, 'IO_REPARSE_TAG_MOUNT_POINT', 0xA0000003)

Node = dict[str, Any]


def natural_key(name: str) -> list:
    """'2장' < '10장' 순서가 되도록 숫자 부분을 정수로 비교한다."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', name)]


def doc_kind(name: str) -> str | None:
    """'markdown' | 'html' | 'pdf' | None (문서가 아님)"""
    return DOC_TYPES.get(os.path.splitext(name)[1].lower())


def has_hidden_attr(st: os.stat_result) -> bool:
    # st_file_attributes 는 Windows에만 있다. 다른 OS에서는 점(.) 규칙만 적용된다.
    return bool(getattr(st, 'st_file_attributes', 0) & _HIDDEN_ATTRS)


def _is_link(entry: os.DirEntry) -> bool:
    """심볼릭 링크 또는 정션. 정션은 reparse tag 로 본다 (DirEntry.is_junction 은 3.12부터라 3.10·3.11에는 없다)."""
    try:
        if entry.is_symlink():
            return True
        # st_reparse_tag 는 Windows에만 있다. 다른 OS에는 정션이 없다
        return getattr(entry.stat(follow_symlinks=False), 'st_reparse_tag', 0) == _JUNCTION_TAG
    except OSError:
        return True


class Titles:
    """트리의 제목을 어디서 얻을지 (D140). cache: 프로젝트의 제목 기억(titlecache.TitleCache — get·put), quick: 기억한 제목만 쓰고
    파일은 열지 않는다. 훑은 뒤 missing 은 quick 이라 제목을 모르는 채 둔 문서 수, seen 은 본 문서의 경로"""

    def __init__(self, cache: Any = None, quick: bool = False):
        self.cache = cache
        self.quick = quick
        self.missing = 0
        self.seen: set[str] = set()

    def of(self, full: Path, rel: str, st: os.stat_result) -> tuple[str | None, bool, bool]:
        """(제목, Lectern 슬라이드인지, 리서치 지도인지 — D219). 수정 시각과 크기가 기억과 같으면 파일을 열지 않는다"""
        self.seen.add(rel)
        known = self.cache.get(rel, st) if self.cache else None
        if known is not None:
            return known
        info = cached_info(full, st)
        if info is None:
            if self.quick:
                self.missing += 1
                return None, False, False
            info = doc_info(full, st)
            if cached_info(full, st) is None:   # 읽지 못했다 (잠긴 파일 등) — 기억하지 않는다
                return info['title'], bool(info.get('deck')), bool(info.get('research'))
        got = (info['title'], bool(info.get('deck')), bool(info.get('research')))
        if self.cache:
            self.cache.put(rel, st, got)
        return got


def scan(root: Path, exclude: Iterable[str] = DEFAULT_EXCLUDE_DIRS, rel: str = '',
         with_info: bool = True, html_exclude: Iterable[str] = DEFAULT_HTML_EXCLUDE_DIRS, titles: Titles | None = None) -> list[Node]:
    """root/rel 아래의 트리. 각 노드의 path는 root 기준 '/' 구분 상대경로. 파일 노드의 kind 는 markdown | html | pdf.
    titles: 제목을 기억에서 얻는다 (D140 — 없으면 문서마다 앞부분을 읽는다)"""
    excl = frozenset(x.lower() for x in exclude)
    html_excl = frozenset(x.lower() for x in html_exclude)
    html_ok = not any(part.lower() in html_excl for part in rel.split('/') if part)
    return _scan_dir(root, rel, excl, with_info, html_excl, html_ok, titles or Titles())


def _scan_dir(root: Path, rel: str, exclude: frozenset[str], with_info: bool,
              html_excl: frozenset[str], html_ok: bool, titles: Titles) -> list[Node]:
    base = root / rel if rel else root
    try:
        with os.scandir(base) as it:
            entries = list(it)
    except OSError:
        return []
    dirs: list[Node] = []
    files: list[Node] = []
    for entry in entries:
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
            if name.lower() in exclude:
                continue
            children = _scan_dir(root, path, exclude, with_info, html_excl, html_ok and name.lower() not in html_excl, titles)
            if children:
                dirs.append({'type': 'dir', 'name': name, 'path': path, 'children': children})
        else:
            kind = doc_kind(name)
            if kind is None or (kind == 'html' and not html_ok):
                continue
            node: Node = {'type': 'file', 'name': name, 'path': path, 'kind': kind,
                          'mtime': st.st_mtime, 'size': st.st_size}
            if with_info:
                node['title'], deck, research = titles.of(Path(entry.path), path, st)
                if deck:
                    node['deck'] = True
                if research:
                    node['research'] = True   # 리서치 지도 (D219)
            files.append(node)
    dirs.sort(key=lambda n: natural_key(n['name']))
    files.sort(key=lambda n: natural_key(n['name']))
    return dirs + files


MAX_OTHER_FILES = 5000   # '문서 외 파일' 목록에 싣는 파일 수. 넘으면 거기서 멈춘다 (소스가 아주 많은 프로젝트)
MAX_DIR_ENTRIES = 5000   # 제외 폴더 안을 한 단계씩 볼 때(list_dir) 싣는 항목 수

# 코드 파일: 소스·스크립트·웹(css·소스 폴더의 html)·설정. 사이드바 '코드' 목록·코드 화면(화면은 web/js/icons.js 의 code 종류)과
# 전체 검색의 '코드'(D44)가 같은 목록을 쓴다 — 두 곳을 함께 고친다 (tests/test_search.py 가 맞춰 본다)
CODE_EXT = frozenset((
    'py pyw js mjs cjs ts tsx jsx json jsonc yaml yml toml ini cfg conf env css scss less htm html xml xsl sh bash zsh bat cmd '
    'ps1 psm1 c h cc cpp hpp cs java kt go rs rb php sql r ipynb vue svelte lua swift dart pl gradle lock prg'
).split())


def is_code(name: str) -> bool:
    ext = name.rsplit('.', 1)[-1].lower() if '.' in name.lstrip('.') else ''
    return ext in CODE_EXT


def list_folders(root: Path, exclude: Iterable[str] = DEFAULT_EXCLUDE_DIRS, limit: int = MAX_OTHER_FILES) -> list[str]:
    """새 문서를 만들 수 있는 폴더들 (D114) — 비어 있는 폴더도 넣는다. 숨김·링크·제외 폴더는 뺀다. 프로젝트 기준 경로"""
    excl = frozenset(x.lower() for x in exclude)
    found: list[str] = []

    def walk(rel: str) -> None:
        try:
            with os.scandir(root / rel if rel else root) as it:
                entries = sorted(it, key=lambda e: natural_key(e.name))
        except OSError:
            return
        for entry in entries:
            name = entry.name
            if len(found) >= limit or name.startswith('.') or name.lower() in excl or _is_link(entry):
                continue
            try:
                if not entry.is_dir(follow_symlinks=False) or has_hidden_attr(entry.stat(follow_symlinks=False)):
                    continue
            except OSError:
                continue
            path = f'{rel}/{name}' if rel else name
            found.append(path)
            walk(path)

    walk('')
    return found


def child_folders(folder: Path, exclude: Iterable[str] = DEFAULT_EXCLUDE_DIRS, limit: int = 500) -> tuple[list[str], bool]:
    """폴더 바로 아래의 폴더 이름 (원격 모드의 폴더 열기 창 — D234). 트리처럼 숨김·링크·제외 폴더는 뺀다 — 문서가 없는 폴더는 넣는다.
    (이름들, limit 에서 잘랐는지). 읽지 못하면 OSError"""
    excl = frozenset(x.lower() for x in exclude)
    names: list[str] = []
    with os.scandir(folder) as it:
        for entry in it:
            name = entry.name
            if name.startswith('.') or name.lower() in excl or _is_link(entry):
                continue
            try:
                if not entry.is_dir(follow_symlinks=False) or has_hidden_attr(entry.stat(follow_symlinks=False)):
                    continue
            except OSError:
                continue
            names.append(name)
    names.sort(key=natural_key)
    return names[:limit], len(names) > limit


def scan_others(root: Path, exclude: Iterable[str] = DEFAULT_EXCLUDE_DIRS,
                html_exclude: Iterable[str] = DEFAULT_HTML_EXCLUDE_DIRS, limit: int = MAX_OTHER_FILES) -> tuple[list[Node], int, bool]:
    """문서가 아닌 파일의 트리 — 사이드바 '코드'·'자료' 목록. 문서는 md 와 트리에 보이는 html 이다 (소스 폴더의 html 은 여기 나온다).

    숨김·링크 규칙은 scan() 과 같고, 이런 파일이 없는 폴더는 뺀다. 파일 노드는 {type, name, path, mtime, size, open}
    (open: osutil.how_to_open — 두 번 누르면 어떻게 열리는지). 제외 폴더(dist·build·node_modules 등)는 안을 훑지 않고
    접힌 폴더 노드 {type: 'dir', children: None, excluded: True} 로만 싣는다 — 안이 비었는지도 보지 않고, 화면이 펼칠 때 list_dir 로 읽는다
    (D49, 파일 수에 넣지 않음).
    (노드 목록, 실은 파일 수, limit 에서 멈췄는지)
    """
    excl = frozenset(x.lower() for x in exclude)
    html_excl = frozenset(x.lower() for x in html_exclude)
    count = [0, False]   # 실은 파일 수, 멈췄는지

    def walk(rel: str, html_ok: bool) -> list[Node]:
        base = root / rel if rel else root
        try:
            with os.scandir(base) as it:
                entries = sorted(it, key=lambda e: natural_key(e.name))
        except OSError:
            return []
        dirs: list[Node] = []
        files: list[Node] = []
        for entry in entries:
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
                if count[1]:
                    continue
                if name.lower() in excl:
                    dirs.append({'type': 'dir', 'name': name, 'path': path, 'children': None, 'excluded': True})
                    continue
                children = walk(path, html_ok and name.lower() not in html_excl)
                if children:
                    dirs.append({'type': 'dir', 'name': name, 'path': path, 'children': children})
                continue
            kind = doc_kind(name)
            if kind in ('markdown', 'pdf') or (kind == 'html' and html_ok):
                continue   # 문서 트리에 있다
            if count[0] >= limit:
                count[1] = True
                continue
            count[0] += 1
            files.append({'type': 'file', 'name': name, 'path': path, 'mtime': st.st_mtime, 'size': st.st_size,
                          'open': how_to_open(name)})
        return dirs + files

    nodes = walk('', True)
    return nodes, count[0], count[1]


def in_excluded(rel: str, exclude: Iterable[str]) -> bool:
    """root 기준 경로 rel 이 제외 폴더(그 자체나 그 안)인지"""
    excl = frozenset(x.lower() for x in exclude)
    return any(part.lower() in excl for part in rel.split('/') if part)


def list_dir(root: Path, rel: str, limit: int = MAX_DIR_ENTRIES) -> tuple[list[Node], bool]:
    """제외 폴더 안의 한 단계 (D49) — 자료 목록에서 펼칠 때. 숨김·링크는 빼고 종류는 나누지 않는다 (문서·코드도 여기).
    하위 폴더는 다시 접힌 노드(children None)로, 모든 노드에 excluded: True. (노드 목록, limit 에서 멈췄는지)"""
    try:
        with os.scandir(root / rel) as it:
            entries = sorted(it, key=lambda e: natural_key(e.name))
    except OSError:
        return [], False
    dirs: list[Node] = []
    files: list[Node] = []
    for entry in entries:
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
        if len(dirs) + len(files) >= limit:
            return dirs + files, True
        path = f'{rel}/{name}'
        if is_dir:
            dirs.append({'type': 'dir', 'name': name, 'path': path, 'children': None, 'excluded': True})
        else:
            files.append({'type': 'file', 'name': name, 'path': path, 'mtime': st.st_mtime, 'size': st.st_size,
                          'open': how_to_open(name), 'excluded': True})
    return dirs + files, False


# ---- '폴더' 묶음의 모든 것 (D203) -----------------------------------------------------------
# 문서 트리·코드·자료 목록은 숨김을 빼지만 '폴더' 묶음은 모두 보인다 — 점으로 시작하는 것, Windows 숨김·시스템 속성, 바로가기 폴더(링크·정션 — 보이기만,
# 따라가지 않는다), 빈 폴더. 문서·코드·자료 목록(scan·scan_others)에 없는 것만 따로 싣고, 화면이 폴더마다 끼워 넣는다.
MAX_HIDDEN = 5000


def _entry_node(entry: os.DirEntry, path: str, hidden: bool) -> Node | None:
    """한 항목의 노드 — 링크는 {link: True} 파일처럼, 폴더는 접힌 채(children None), 파일은 크기·시각과 함께"""
    try:
        st = entry.stat(follow_symlinks=False)
    except OSError:
        return None
    hidden = hidden or entry.name.startswith('.') or has_hidden_attr(st)
    if _is_link(entry):
        return {'type': 'file', 'name': entry.name, 'path': path, 'link': True, 'hidden': hidden, 'size': 0, 'mtime': st.st_mtime, 'open': 'none'}
    if entry.is_dir(follow_symlinks=False):
        return {'type': 'dir', 'name': entry.name, 'path': path, 'children': None, 'hidden': hidden}
    return {'type': 'file', 'name': entry.name, 'path': path, 'mtime': st.st_mtime, 'size': st.st_size, 'open': how_to_open(entry.name), 'hidden': hidden}


def scan_hidden(root: Path, exclude: Iterable[str] = DEFAULT_EXCLUDE_DIRS, limit: int = MAX_HIDDEN) -> tuple[list[Node], bool]:
    """숨김·링크 항목과 빈 폴더 — 숨기지 않은 폴더(제외 폴더 밖)를 훑으며. 숨긴 폴더·제외 폴더의 안은 펼칠 때 list_all 로.
    (평평한 노드 목록 — path 로 자리를 정한다, limit 에서 멈췄는지)"""
    excl = frozenset(x.lower() for x in exclude)
    out: list[Node] = []

    def walk(rel: str) -> bool:   # 이 폴더에 무엇이든 있는지
        base = root / rel if rel else root
        try:
            with os.scandir(base) as it:
                entries = list(it)
        except OSError:
            return True
        for entry in entries:
            if len(out) >= limit:
                return True
            path = f'{rel}/{entry.name}' if rel else entry.name
            try:
                st = entry.stat(follow_symlinks=False)
                plain_dir = entry.is_dir(follow_symlinks=False) and not _is_link(entry)
            except OSError:
                continue
            if entry.name.startswith('.') or has_hidden_attr(st) or _is_link(entry):
                node = _entry_node(entry, path, False)
                if node:
                    out.append(node)
            elif plain_dir and entry.name.lower() not in excl and not walk(path):
                out.append({'type': 'dir', 'name': entry.name, 'path': path, 'children': [], 'empty': True})
        return bool(entries)

    walk('')
    return out, len(out) >= limit


def list_all(root: Path, rel: str, limit: int = MAX_DIR_ENTRIES) -> tuple[list[Node], bool]:
    """폴더 하나의 모든 것 (한 단계) — '폴더' 묶음에서 숨긴 폴더·제외 폴더를 펼칠 때. 숨긴 폴더 안의 것은 모두 hidden.
    (노드 목록, limit 에서 멈췄는지)"""
    inside_hidden = is_hidden_path(root, root / rel) if rel else False
    try:
        with os.scandir(root / rel) as it:
            entries = sorted(it, key=lambda e: natural_key(e.name))
    except OSError:
        return [], False
    dirs: list[Node] = []
    files: list[Node] = []
    for entry in entries:
        if len(dirs) + len(files) >= limit:
            return dirs + files, True
        node = _entry_node(entry, f'{rel}/{entry.name}' if rel else entry.name, inside_hidden)
        if node:
            (dirs if node['type'] == 'dir' else files).append(node)
    return dirs + files, False

def iter_files(nodes: list[Node]) -> Iterator[Node]:
    """트리의 파일 노드 (아직 읽지 않은 제외 폴더 — children None — 는 건너뛴다)"""
    for node in nodes:
        if node['type'] == 'file':
            yield node
        else:
            yield from iter_files(node['children'] or [])


def is_hidden_path(root: Path, target: Path) -> bool:
    """root 에서 target 까지 경로 중 숨김 요소가 하나라도 있으면 True. 마지막 이름이 없으면 숨김이 아니다 — 있는지는 부르는 쪽이 본다.
    저장이 파일을 바꿔 끼우는 순간(ReplaceFileW — editing._swap)에는 원래 이름이 잠깐 비는데, 그때 숨김으로 보면 그 순간에 들어온
    문서 읽기·위치 기억·저장이 404 를 받는다 (2026-11-08 시나리오 시험에서 찾음)"""
    cur = root
    parts = target.relative_to(root).parts
    for i, part in enumerate(parts):
        if part.startswith('.'):
            return True
        cur = cur / part
        try:
            st = os.stat(cur, follow_symlinks=False)
        except FileNotFoundError:
            return i < len(parts) - 1
        except OSError:
            return True
        if has_hidden_attr(st):
            return True
    return False


def resolve_inside(root: Path, rel: str, hidden_ok: bool = False) -> Path | None:
    """root 기준 상대경로 rel 을 실제 경로로. root 밖이거나 숨김 경로면 None.

    root 는 resolve() 된 절대경로여야 한다. 링크를 따라가 root 밖으로 나가는 경우도 막는다.
    hidden_ok: 숨김 경로도 — '폴더' 묶음에서 숨긴 파일을 보기만 하고 복사할 때만 (D203). 쓰는 길(저장 등)은 쓰지 않는다
    """
    if '\x00' in rel:
        return None
    # resolve() 하기 전에 글자만으로 root 안인지 본다. \\서버\공유 같은 값을 resolve() 하면 Windows 가 그 서버에 접속해
    # 로그인 정보(NTLM)를 건넬 수 있다 — /doc/%5C%5C서버… 주소 하나로 (점검에서 발견). 드라이브·루트로 시작하는 값도 여기서 걸린다
    base = os.path.normcase(os.path.join(root, ''))
    joined = os.path.normcase(os.path.normpath(os.path.join(root, rel)))
    if joined != os.path.normcase(str(root)) and not joined.startswith(base):
        return None
    try:
        target = (root / rel).resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    if target == root:
        return target
    if not target.is_relative_to(root):
        return None
    if not hidden_ok and is_hidden_path(root, target):
        return None
    return target
