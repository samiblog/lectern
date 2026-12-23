"""별표 (D260): 사람이 왼쪽 목록에서 별표를 단 문서·자료·코드·폴더를 프로젝트의 .lectern/stars.md 에 적는다.

원칙 1 의 예외 (메모 D92·근거함 D197·확인 D236 과 같은 자리): 사용자가 별표를 달거나 뗄 때, 그리고 Lectern 에서 별표한 파일의
이름을 바꿀 때만 이 파일 하나에 쓴다. 문서 자체에는 쓰지 않는다. 경로는 고정이라 요청이 고르지 못하고, .lectern 이 링크·정션이면 쓰지 않는다.
파일은 Markdown 목록이라 Claude Code 가 그대로 읽는다 ('별표한 문서만 읽어 줘'). 사람이나 AI 가 같은 꼴로 더한 줄도 별표로 읽고,
그 밖의 줄은 그대로 둔다. 폴더는 끝에 / 를 붙인다:

    - [reports/최종.md](<reports/최종.md>)
    - [research/](<research/>)
"""
from __future__ import annotations

import os
import re
import threading
from pathlib import Path
from typing import Any, Iterable

from . import editing, paths
from .editing import EditError
from .i18n import t
from .notes import NOTES_DIR, _is_link
from .scanner import resolve_inside

STARS_FILE = 'stars.md'
STARS_REL = f'{NOTES_DIR}/{STARS_FILE}'
MAX_ITEMS = 1000
READ_LIMIT = 2 * 1024 * 1024
_LOCK = threading.Lock()   # 잇달아 달고 떼는 요청이 서로의 줄을 지우지 않게
# 이름에 ] 가 들어도(a[1].md) 읽히게 마지막 '](' 까지. 사람이 쓴 줄은 <> 없이도
_ENTRY = re.compile(r'^[-*] \[.*\]\((?:<(?P<quoted>[^<>]+)>|(?P<bare>[^()<>\s]+))\)\s*$')


def stars_path(root: Path) -> Path:
    return root / NOTES_DIR / STARS_FILE


def clean(path: str) -> str:
    """프로젝트 기준 경로의 꼴 — / 로 나누고 앞뒤의 / 는 뗀다"""
    path = path.replace('\\', '/')
    while path.startswith('./'):
        path = path[2:]
    return path.strip('/')


def path_in(line: str) -> str | None:
    """그 줄이 별표 한 줄이면 경로, 아니면 None"""
    m = _ENTRY.match(line.rstrip('\r'))
    return (clean(m['quoted'] or m['bare']) or None) if m else None


def paths_of(text: str) -> dict[str, bool]:
    """stars.md 의 글 → {경로: 폴더로 적혔는지(끝의 /)} (적힌 차례, 같은 것은 한 번)"""
    found: dict[str, bool] = {}
    for line in text.split('\n'):
        rel = path_in(line)
        if rel and rel not in found and len(found) < MAX_ITEMS:
            found[rel] = line.rstrip().rstrip(')>').endswith('/')
    return found


def _entry(path: str, folder: bool) -> str:
    shown = f'{path}/' if folder else path
    return f'- [{shown}](<{shown}>)'


def _header() -> str:
    title = t('별표')
    note = t('Lectern 이 적습니다 — 왼쪽 목록에서 별표를 단 문서와 폴더. 경로는 프로젝트 폴더 기준입니다.')
    return f'# {title}\n\n> {note}\n'


def _file(root: Path) -> Path | None:
    """읽을 수 있는 stars.md — 없거나 링크면 None"""
    file = stars_path(root)
    return None if _is_link(file.parent) or _is_link(file) or not file.is_file() else file


def state_of(root: Path) -> dict[str, Any]:
    """{path, exists, items:[{path, type: dir | file, state: ok | missing}]} — 적힌 차례. 없으면 만들지 않고 빈 목록"""
    file = _file(root)
    if file is None:
        return {'path': STARS_REL, 'exists': False, 'items': []}
    try:
        with open(file, 'rb') as f:
            data = f.read(READ_LIMIT)
    except OSError:
        return {'path': STARS_REL, 'exists': True, 'items': []}
    items = []
    for rel, folder in paths_of(data.decode('utf-8-sig', errors='replace')).items():
        target = resolve_inside(root, rel)
        if target is not None and target.exists():
            items.append({'path': rel, 'type': 'dir' if target.is_dir() else 'file', 'state': 'ok'})
        else:
            items.append({'path': rel, 'type': 'dir' if folder else 'file', 'state': 'missing'})
    return {'path': STARS_REL, 'exists': True, 'items': items}


def _writable(root: Path) -> Path:
    file = stars_path(root)
    if paths.is_protected(file):
        raise EditError(403, t('Lectern 프로그램 폴더 안에서는 별표를 달지 않습니다 — 써 보려면 그 폴더를 복사해 여세요'))
    if _is_link(file.parent) or _is_link(file):
        raise EditError(403, t('.lectern 폴더가 링크라 쓰지 않았습니다 — 보통 폴더로 바꾸세요'))
    return file


def set_stars(root: Path, rels: Iterable[str], on: bool) -> dict[str, Any]:
    """rels 에 별표를 달거나(on) 뗀다. 이미 달린 것은 그대로 둔다. 돌려주는 것은 state_of"""
    with _LOCK:
        _write(root, [p for p in dict.fromkeys(clean(r) for r in rels) if p], on)
        return state_of(root)


def _write(root: Path, want: list[str], on: bool) -> None:
    file = _writable(root)
    if not want:
        raise EditError(400, t('별표를 달 것을 고르세요'))
    src = editing.read_source(file) if file.is_file() else None
    lines = src['text'].split('\n') if src else []
    if on:
        have = set(paths_of(src['text'])) if src else set()
        new = []
        for rel in want:
            target = resolve_inside(root, rel)
            if target is None or not target.exists():
                raise EditError(404, t('별표를 달 파일을 찾지 못했습니다: {path}', path=rel))
            if rel not in have:
                new.append(_entry(rel, target.is_dir()))
        if len(have) + len(new) > MAX_ITEMS:
            raise EditError(400, t('별표는 {n}개까지 답니다', n=MAX_ITEMS))
        if not new:
            return
        if src is None:
            try:
                os.makedirs(file.parent, exist_ok=True)
            except OSError as exc:
                raise EditError(500, t('.lectern 폴더를 만들지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
            editing.create_source(file, _header() + '\n' + '\n'.join(new) + '\n')
            return
        kept = list(lines)
        while kept and not kept[-1].strip():
            kept.pop()
        kept += [*([''] if kept and path_in(kept[-1]) is None else []), *new, '']   # 머리말 바로 아래면 한 줄 띄운다
    else:
        kept = [x for x in lines if path_in(x) not in want]
    if src is not None and kept != lines:
        editing.save_source(file, '\n'.join(kept), src['hash'])


def renamed(root: Path, old: str, new: str) -> None:
    """Lectern 에서 이름을 바꾼 파일의 별표를 새 이름으로 (D66). 별표가 없거나 쓰지 못하면 그대로 — 이름 바꾸기는 이미 끝났다"""
    file = _file(root)
    if file is None or paths.is_protected(file):
        return
    old, new = clean(old), clean(new)
    with _LOCK:
        try:
            src = editing.read_source(file)
            lines = src['text'].split('\n')
            moved = [_entry(new, False) if path_in(x) == old else x for x in lines]
            if moved != lines:
                editing.save_source(file, '\n'.join(moved), src['hash'])
        except (EditError, OSError):
            return
