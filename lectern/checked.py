"""확인 (D236): 사람이 읽고 납득한 문서를 프로젝트의 .lectern/checked.md 에 적는다 — 그때의 내용 지문과 함께.

AI 가 넓힌 지식을 사람이 얼마나 따라왔는지 보이려는 기록이다 (D235 물음의 짝 — 물음은 모르는 곳, 확인은 따라온 곳).
문서 단위다. 지문은 형광펜·물음 표시(<mark>)와 줄 끝 빈칸을 걷은 글의 sha256 앞 12자리 — 표시만 달고 지워서는 '바뀜' 이 되지 않는다.

원칙 1 의 예외 (메모 D92·근거함 D197 과 같은 자리): 사용자가 '확인함' 을 누르거나 걷을 때만, 이 파일 하나에만 쓴다.
문서 자체에는 쓰지 않는다. 경로는 고정이라 요청이 고르지 못하고, .lectern 이 링크·정션이면 쓰지 않는다.
파일은 Markdown 목록이라 Claude Code 가 그대로 읽는다 — Lectern 이 적는 줄 말고 사람이 적은 줄은 그대로 둔다:

    - 2026-12-16 · a1b2c3d4e5f6 · [research/구리.md](<research/구리.md>)
"""
from __future__ import annotations

import datetime
import hashlib
import os
import re
from pathlib import Path
from typing import Any

from . import editing, paths
from .editing import EditError
from .i18n import t
from .notes import NOTES_DIR, _is_link
from .scanner import resolve_inside

CHECKED_FILE = 'checked.md'
CHECKED_REL = f'{NOTES_DIR}/{CHECKED_FILE}'
MAX_ITEMS = 2000
READ_LIMIT = 2 * 1024 * 1024
_MARK_TAG = re.compile(r'</?mark\b[^>]*>', re.IGNORECASE)
_ENTRY = re.compile(r'^- (?P<at>\d{4}-\d{2}-\d{2}) · (?P<fp>[0-9a-f]{12}) · \[[^\]]*\]\(<(?P<path>[^>]+)>\)\s*$')


def checked_path(root: Path) -> Path:
    return root / NOTES_DIR / CHECKED_FILE


def fingerprint(text: str) -> str:
    """문서 글의 지문 — 줄바꿈·줄 끝 빈칸·끝의 빈 줄과 형광펜·물음 표시는 보지 않는다"""
    body = _MARK_TAG.sub('', text.replace('\r\n', '\n').replace('\r', '\n'))
    body = '\n'.join(line.rstrip() for line in body.split('\n')).strip('\n')
    return hashlib.sha256(body.encode('utf-8')).hexdigest()[:12]


def entries_of(text: str) -> list[dict[str, str]]:
    """checked.md 의 글 → [{path, at, fp}] (Lectern 이 적는 꼴의 줄만, 같은 경로는 뒤의 것)"""
    found: dict[str, dict[str, str]] = {}
    for line in text.split('\n'):
        m = _ENTRY.match(line.rstrip('\r'))
        if m:
            found[m['path']] = {'path': m['path'], 'at': m['at'], 'fp': m['fp']}
    return list(found.values())[:MAX_ITEMS]


def _entry(path: str, at: str, fp: str) -> str:
    return f'- {at} · {fp} · [{path}](<{path}>)'


def _read_text(path: Path) -> str | None:
    try:
        with open(path, 'rb') as f:
            data = f.read(READ_LIMIT + 1)
    except OSError:
        return None
    if len(data) > READ_LIMIT:
        return None
    return data.decode('utf-8', errors='replace')


def _doc(root: Path, rel: str) -> Path | None:
    """확인할 수 있는 문서 — 프로젝트 안의 보이는 md 파일"""
    if not rel or not rel.lower().endswith('.md'):
        return None
    target = resolve_inside(root, rel)
    return target if target is not None and target.is_file() else None


def state_of(root: Path) -> dict[str, Any]:
    """{path, exists, items:[{path, at, state}]} — state: ok(그대로) · changed(확인한 뒤 바뀜) · missing(없음·읽지 못함)"""
    file = checked_path(root)
    if _is_link(file.parent) or _is_link(file) or not file.is_file():
        return {'path': CHECKED_REL, 'exists': False, 'items': []}
    text = _read_text(file) or ''
    items = []
    for e in entries_of(text):
        doc = _doc(root, e['path'])
        body = _read_text(doc) if doc else None
        state = 'missing' if body is None else 'ok' if fingerprint(body) == e['fp'] else 'changed'
        items.append({'path': e['path'], 'at': e['at'], 'state': state})
    return {'path': CHECKED_REL, 'exists': True, 'items': items}


def _header() -> str:
    title = t('확인한 문서')
    note = t("Lectern 이 적습니다 — 사람이 읽고 납득한 문서와 그때 내용의 지문. 문서가 바뀌면 화면에 '확인 뒤 바뀜' 으로 보입니다.")
    return f'# {title}\n\n> {note}\n'


def set_checked(root: Path, rel: str, on: bool, today: str | None = None) -> dict[str, Any]:
    """문서 rel 을 확인함으로 적거나(on — 지금 내용의 지문으로, 이미 있으면 새로) 걷는다. 돌려주는 것은 state_of"""
    file = checked_path(root)
    if paths.is_protected(file):
        raise EditError(403, t('Lectern 프로그램 폴더 안에서는 확인을 적지 않습니다 — 고쳐 보려면 그 폴더를 복사해 여세요'))
    if _is_link(file.parent) or _is_link(file):
        raise EditError(403, t('.lectern 폴더가 링크라 쓰지 않았습니다 — 보통 폴더로 바꾸세요'))
    line = ''
    if on:
        doc = _doc(root, rel)
        body = _read_text(doc) if doc else None
        if body is None:
            raise EditError(404, t('확인할 문서를 찾지 못했습니다: {path}', path=rel))
        line = _entry(rel, today or datetime.date.today().isoformat(), fingerprint(body))
    if file.is_file():
        src = editing.read_source(file)
        lines = src['text'].split('\n')
        kept = [x for x in lines if not ((m := _ENTRY.match(x.rstrip('\r'))) and m['path'] == rel)]
        if line:
            while kept and not kept[-1].strip():
                kept.pop()
            kept.append(line)
            kept.append('')
        if kept != lines:
            editing.save_source(file, '\n'.join(kept), src['hash'])
    elif line:
        try:
            os.makedirs(file.parent, exist_ok=True)
        except OSError as exc:
            raise EditError(500, t('.lectern 폴더를 만들지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
        editing.create_source(file, f'{_header()}\n{line}\n')
    return state_of(root)
