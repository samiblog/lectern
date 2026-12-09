"""편집 모드 (D54): 문서·코드 파일의 원문을 주고, 고친 것을 저장한다 (GET /api/source, POST /api/save).

보기 전용(원칙 1)의 예외 — 사용자가 편집 모드에서 저장할 때만 그 파일 하나에 쓴다. 이미 있는 문서(md·html)·코드·자료(csv·tsv·txt — D171) 파일만.
새로 만드는 것은 사용자가 '만들기'에서 경로를 정할 때의 새 Markdown 문서 하나 (D63·D65 — create_source: '새로 만들기'·'새 문서로 보내기'),
이름을 정한 빈 코드·자료 파일 하나 (D177 — create_file: CSV 는 BOM 과 머리행만), 폴더 하나 (D114 — make_folder)뿐이다 — 프로젝트 안의
이미 있는 폴더에, 같은 이름이 있으면 만들지 않는다. 파일 이름 바꾸기는 사이드바에서 고른 파일 하나를 같은 폴더 안에서만
(D66 — rename_file). 문서 삭제는 휴지통으로만 (D104 — delete_doc). 옮기기는 없다. 문서·코드는 UTF-8 글만 고친다 (D1 — 다른 인코딩을 고치면 글자가 깨진다).
- 원문의 줄바꿈(CRLF/LF)과 BOM 은 저장할 때 그 파일의 것을 되살린다 (편집기는 LF 로만 다룬다). 섞여 있으면 많은 쪽으로.
- 그사이 다른 곳(Claude Code 등)이 고쳤으면 덮어쓰지 않는다 — 원문을 줄 때의 내용(SHA-256)과 지금 파일의 내용을 맞춰 보고
  다르면 409. 수정 시각·크기만으로는 같은 순간에 같은 크기로 바뀐 것을 놓친다. 화면이 물어서 덮어쓰기로 하면 force.
- 같은 폴더의 임시 파일(.lectern-….tmp — 점으로 시작해 감시·목록에 나오지 않는다)에 다 쓴 뒤 바꿔 끼운다 — 쓰다 멈춰도 원래 파일이
  남게. Windows 는 ReplaceFileW 로 — 원래 파일의 속성(숨김 등)·만든 시각·권한(ACL)을 그대로 둔다. 바꿔 끼울 수 없으면(다른 프로그램이
  잠깐 열어 둠) 조금 기다려 다시 해 보고, 그래도 안 되면 그 자리에 쓴다. 원래 자리에 새 내용이 들어갔는지 확인하기 전에는 임시 파일을
  지우지 않는다 — 저장이 끝내 안 되면 그 임시 파일에 고친 내용이 남는다 (오류에 그 경로). 읽기 전용 파일은 고치지 않는다.
"""
from __future__ import annotations

import hashlib
import os
import secrets
import sys
import time
from pathlib import Path
from typing import Any

from . import paths, trash
from .docinfo import WINDOWS_TEXT_EXT
from .i18n import t
from .scanner import doc_kind, is_code, resolve_inside

MAX_EDIT_BYTES = 2 * 1024 * 1024
MAX_IMAGE_BYTES = 20 * 1024 * 1024
BOM = b'\xef\xbb\xbf'
CRLF = '\r\n'
# Windows 가 파일 이름에 받지 않는 글자와 이름 (새 문서 — D63, 이름 바꾸기 — D66)
BAD_NAME_CHARS = frozenset('<>:"/\\|?*') | frozenset(chr(c) for c in range(32))
RESERVED_NAMES = frozenset({'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1, 10)), *(f'lpt{i}' for i in range(1, 10))})


class EditError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


# 편집 모드로 고치는 자료 파일 (D171): 보기와 같은 차례로 인코딩을 알아보고 그 인코딩 그대로 저장한다 (엑셀이 저장한 CSV 는 대개 CP949).
# log 는 프로그램이 덧붙이는 파일이라 보기만, 엑셀은 값만 읽은 표라 보기만 (D77). 화면은 icons.js 의 DATA_EDIT_EXT
DATA_EDIT_EXT = frozenset({'.csv', '.tsv', '.txt'})
UTF16_BOMS = {'utf-16-le': b'\xff\xfe', 'utf-16-be': b'\xfe\xff'}


def can_edit(name: str) -> bool:
    """편집 모드로 고칠 수 있는 종류 — 문서(md·html — PDF 는 보기만, D201)와 코드, 자료 파일 csv·tsv·txt (D171)"""
    return doc_kind(name) in ('markdown', 'html') or is_code(name) or Path(name).suffix.lower() in DATA_EDIT_EXT


def _protect(path: Path) -> None:
    """Lectern 프로그램 폴더 안(예제 등)의 파일은 고치지 않는다 (D71 — 다시 설치하면 덮이고, 앱 파일이 바로 옆에 있다)"""
    if paths.is_protected(path):
        raise EditError(403, t('Lectern 프로그램 폴더 안의 파일은 고치지 않습니다 — 고쳐 보려면 그 폴더를 다른 곳에 복사해 여세요'))


def present(path: Path) -> bool:
    """path 가 있는지. 저장이 바꿔 끼우는 순간(ReplaceFileW — _swap)에는 원래 이름이 잠깐 없으니, 없으면 조금 기다려 본다.
    그 순간에 들어온 읽기(문서 그리기·위치 기억·다른 창의 저장)가 '파일이 없습니다'를 받지 않게. 정말 없으면 0.1초쯤 늦게 False"""
    for attempt in range(10):
        if path.exists():
            return True
        if attempt < 9:
            time.sleep(0.015)
    return False


def present_file(path: Path) -> bool:
    """path 가 파일인지 — present 처럼 바꿔 끼우는 순간이면 조금 기다린다. 있는지 본 뒤에 따로 is_file() 을 부르면 그 사이에
    바꿔 끼우기가 끼어 '파일이 아니다'가 된다. 폴더면 기다리지 않고 False"""
    for attempt in range(10):
        if path.is_file():
            return True
        if path.is_dir():
            return False
        if attempt < 9:
            time.sleep(0.015)
    return False


def _check(path: Path) -> os.stat_result:
    _protect(path)
    if not present(path):
        raise EditError(404, t('파일이 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다'))
    if not present_file(path) or not can_edit(path.name):
        raise EditError(400, t('문서·코드와 csv·tsv·txt 파일만 편집할 수 있습니다'))
    st = steady(path.stat)
    if st.st_size > MAX_EDIT_BYTES:
        raise EditError(413, t('{n}MB 가 넘는 파일은 편집할 수 없습니다', n=MAX_EDIT_BYTES // (1024 * 1024)))
    return st


def _encoding(path: Path, data: bytes) -> str:
    """편집할 글의 인코딩. 문서·코드는 UTF-8 만. 자료 파일(csv·tsv·txt — D171)은 보기(codeview.js 의 decode)와 같은 차례로
    UTF-16(BOM) → UTF-8 → CP949 — 엑셀이 '유니코드 텍스트'로 저장하면 UTF-16, CSV 로 저장하면 대개 CP949 다"""
    if path.suffix.lower() not in DATA_EDIT_EXT:
        return 'utf-8'
    for enc, mark in UTF16_BOMS.items():
        if data.startswith(mark):
            return enc
    try:
        (data[len(BOM):] if data.startswith(BOM) else data).decode('utf-8')
        return 'utf-8'
    except UnicodeDecodeError:
        return 'cp949'


def _decode(data: bytes, enc: str = 'utf-8') -> str:
    if enc in UTF16_BOMS:
        try:
            text = data[2:].decode(enc)
        except UnicodeDecodeError as exc:
            raise EditError(400, t('글자가 깨진 UTF-16 파일이라 편집할 수 없습니다')) from exc
        if '\x00' in text:
            raise EditError(400, t('글 파일이 아니라서 편집할 수 없습니다'))
        return text
    body = data[len(BOM):] if data.startswith(BOM) else data
    if b'\x00' in body:
        raise EditError(400, t('글 파일이 아니라서 편집할 수 없습니다'))
    try:
        return body.decode(enc)
    except UnicodeDecodeError as exc:
        if enc == 'cp949':
            raise EditError(400, t('UTF-8·UTF-16·CP949 어느 것으로도 읽히지 않는 파일이라 편집할 수 없습니다')) from exc
        raise EditError(400, t('UTF-8 이 아닌 파일은 편집할 수 없습니다 (Lectern 은 UTF-8 글만 고칩니다)')) from exc


def _encode(body: str, enc: str, current: bytes) -> bytes:
    """고친 글을 그 파일의 인코딩으로. CP949 에 없는 글자는 저장하지 않고 그 글자를 알린다 (? 로 바꾸면 글이 조용히 망가진다)"""
    if enc in UTF16_BOMS:
        return UTF16_BOMS[enc] + body.encode(enc, errors='replace')
    if enc == 'cp949':
        try:
            return body.encode('cp949')
        except UnicodeEncodeError:
            bad = []
            for c in body:
                if c not in bad:
                    try:
                        c.encode('cp949')
                    except UnicodeEncodeError:
                        bad.append(c)
            raise EditError(400, t('이 파일은 CP949(엑셀이 저장한 한국어 CSV 등)라 {chars} 를 저장할 수 없습니다 — 그 글자를 빼고 저장하세요',
                                   chars=' '.join(bad[:8]) + (' …' if len(bad) > 8 else ''))) from None
    # 짝 없는 대리 문자(깨진 붙여 넣기 등)는 ? 로 — UTF-8 로 쓸 수 없다
    return (BOM if current.startswith(BOM) else b'') + body.encode('utf-8', errors='replace')


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def steady(read: Any, *args: Any) -> Any:
    """read(*args) — 저장이 바꿔 끼우는 순간(_swap)이면 파일이 잠깐 없거나 잠겨 있어 조금 기다려 다시 읽는다"""
    for attempt in range(10):
        try:
            return read(*args)
        except (FileNotFoundError, PermissionError):
            if attempt == 9:
                raise
            time.sleep(0.02)


def _read_whole(path: Path) -> bytes:
    """다른 프로그램이 쓰는 중이면(읽은 길이가 크기와 다름) 잠깐 기다려 다시 읽는다"""
    for _ in range(5):
        size = steady(lambda: path.stat().st_size)
        data = steady(path.read_bytes)
        if len(data) == size:
            return data
        time.sleep(0.05)
    return data


def _newline(text: str) -> str:
    """그 파일의 줄바꿈 — 섞여 있으면 많은 쪽 (Claude Code 가 LF 로 쓴 파일에 PowerShell 이 CRLF 줄을 더한 경우 등).
    읽은 글로 센다 — UTF-16 은 바이트로 세면 줄바꿈이 \r\0\n\0 이라 맞지 않는다"""
    crlf = text.count('\r\n')
    return '\r\n' if crlf > text.count('\n') - crlf else '\n'


def read_source(path: Path) -> dict[str, Any]:
    """편집할 원문: {text(LF), newline, bom, encoding(UTF-8·UTF-16·CP949 — D171), hash(원문 바이트의 SHA-256), size}"""
    _check(path)
    data = _read_whole(path)
    enc = _encoding(path, data)
    text = _decode(data, enc)
    return {'text': text.replace('\r\n', '\n'), 'newline': _newline(text), 'bom': data.startswith(BOM),
            'encoding': {'utf-8': 'UTF-8', 'cp949': 'CP949'}.get(enc, 'UTF-16'),
            'hash': _digest(data), 'size': len(data)}


def _swap(tmp: Path, path: Path, backup: Path | None = None) -> None:
    """임시 파일(tmp)로 path 를 바꿔 끼운다. Windows 는 ReplaceFileW — 원래 파일의 속성·만든 시각·ACL 을 남긴다.
    backup 을 주면 바꿔 끼우기 직전의 원래 파일이 그 이름으로 남는다 (Windows 만 — 무엇을 덮었는지 save_source 가 본다)"""
    if sys.platform == 'win32':
        import ctypes

        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        flags = 0x2 | 0x4   # REPLACEFILE_IGNORE_MERGE_ERRORS | REPLACEFILE_IGNORE_ACL_ERRORS
        if kernel32.ReplaceFileW(str(path), str(tmp), str(backup) if backup else None, flags, None, None):
            return
        error = ctypes.get_last_error()
        # 바꿔 끼우다 멈추면 원래 파일은 없어지고 새 글은 임시 파일 이름으로 남는다 (ERROR_UNABLE_TO_MOVE_REPLACEMENT) —
        # 다시 시도하며 기다리는 동안 문서가 없지 않게 새 글을 바로 그 자리에 놓는다
        if not path.exists() and tmp.exists():
            os.replace(tmp, path)
            return
        raise PermissionError(error or 5, 'ReplaceFileW', str(path))
    os.replace(tmp, path)


def _holds(path: Path, data: bytes) -> bool:
    """path 에 data 가 그대로 들어 있는지"""
    try:
        return path.read_bytes() == data
    except OSError:
        return False


def _changed(path: Path, expect: Any) -> bool:
    """path 의 지금 내용이 원문을 줄 때(expect — hash)와 다른지. 없거나 읽을 수 없으면 모른다(False) —
    바꿔 끼우다 멈춰 원래 이름이 빈 것일 수 있고, 그때 새 글을 놓는 것은 _swap·save_source 가 한다"""
    try:
        return _digest(_read_whole(path)) != expect
    except OSError:
        return False


def _drop(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass   # 지우지 못한 임시 파일 (점으로 시작해 목록에 나오지 않는다)


def _overwrote(path: Path, data: bytes, backup: Path, expect: Any) -> bool:
    """바꿔 끼운 뒤: 바로 앞의 원래 파일(backup)이 원문 그대로였는지 본다. 마지막으로 본 뒤 바꿔 끼우기까지의 아주 짧은 사이에
    다른 곳이 썼으면 그 글을 제자리에 되돌려 놓고 True — 덮어쓰지 않는다. backup 이 없으면(Windows 가 아님) 볼 것이 없다"""
    if not backup.exists():
        return False
    try:
        before = steady(backup.read_bytes)
    except OSError:
        _drop(backup)
        return False
    if _digest(before) == expect:
        _drop(backup)
        return False
    if _holds(path, data):   # 그 뒤에 또 다른 글이 들어오지 않았으면 덮은 글을 되돌린다
        try:
            steady(os.replace, backup, path)
            return True
        except OSError:
            pass
    return False   # 되돌리지 못했다 — 덮은 글은 backup(점으로 시작하는 이름)에 남는다


def save_source(path: Path, text: str, expect: Any, force: bool = False) -> dict[str, Any]:
    """고친 글(text — 줄바꿈은 무엇이든)을 그 파일의 줄바꿈·BOM 으로 저장한다. expect: 원문을 줄 때의 hash. {hash, size}"""
    _check(path)
    current = _read_whole(path)
    if not force and _digest(current) != expect:
        raise EditError(409, t('편집하는 동안 다른 곳에서 이 파일이 바뀌었습니다'))
    enc = _encoding(path, current)
    old = _decode(current, enc)   # 그사이 읽을 수 없는 파일로 바뀌었으면 덮어쓰지 않는다
    if not os.access(path, os.W_OK):
        raise EditError(403, t('읽기 전용 파일이라 저장하지 않았습니다 — 파일 속성에서 읽기 전용을 끄면 저장할 수 있습니다'))
    body = text.replace('\r\n', '\n').replace('\r', '\n')
    # 글이 모두 ASCII 면 UTF-8 로도 읽히지만 한글을 넣으면 파일이 UTF-8 이 되어 EViews 에서 깨진다 (D85)
    if path.suffix.lower() in WINDOWS_TEXT_EXT and current.isascii() and not body.isascii():
        raise EditError(400, t('EViews 파일은 Windows 인코딩이라 한글을 넣어 저장하지 않았습니다 — 저장하면 UTF-8 로 바뀌어 EViews 에서 글자가 깨집니다'))
    if _newline(old) == '\r\n':
        body = body.replace('\n', '\r\n')
    data = _encode(body, enc, current)   # 그 파일의 인코딩·BOM 그대로 (D171)
    if len(data) > MAX_EDIT_BYTES:
        raise EditError(413, t('{n}MB 가 넘는 파일은 편집할 수 없습니다', n=MAX_EDIT_BYTES // (1024 * 1024)))
    token = secrets.token_hex(4)
    tmp = path.with_name(f'.lectern-{token}.tmp')   # 짧게 — 긴 경로가 Windows 의 길이 한도를 넘지 않게
    backup = None if force else path.with_name(f'.lectern-{token}.bak')
    conflict = EditError(409, t('편집하는 동안 다른 곳에서 이 파일이 바뀌었습니다'))
    error: OSError | None = None
    swapped = False
    try:
        with open(tmp, 'xb') as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        # 임시 파일을 쓰고 잠긴 파일을 기다리는 사이에 다른 곳(Claude Code 등)이 쓴 글을 덮지 않게, 바꿔 끼우기 바로 앞에서 다시 본다.
        # 처음에 한 번만 보면 그사이의 글이 바꿔 끼우기에 지워진다 (2026-11-08 동시 쓰기 시험에서 찾음)
        for attempt in range(5):   # Lectern 이나 다른 프로그램이 잠깐 읽는 중이면 바꿔 끼울 수 없다 — 조금 기다려 다시
            if not force and _changed(path, expect):
                raise conflict
            try:
                _swap(tmp, path, backup)
                swapped = True
                break
            except PermissionError:
                time.sleep(0.05 * (attempt + 1))
        else:
            if not force and _changed(path, expect):
                raise conflict
            path.write_bytes(data)   # 그래도 안 되면 그 자리에 쓴다
    except EditError:
        _drop(tmp)
        if backup is not None and backup.exists() and not _changed(backup, expect):
            _drop(backup)   # 앞서 바꿔 끼우다 멈춰 남은 원래 파일 — 원문 그대로라 지켜 둘 것이 없다
        raise
    except OSError as exc:
        error = exc
    if swapped and backup is not None and _overwrote(path, data, backup, expect):
        _drop(tmp)
        raise conflict
    # 바꿔 끼웠으면 저장된 것이다 — 바로 뒤에 다른 곳이 또 써서 지금 내용이 다르더라도
    saved = swapped or _holds(path, data)
    if saved:
        _drop(tmp)   # 지우지 못해도 저장은 됐다
    elif tmp.exists():   # 저장하지 못했다 — 고친 내용은 임시 파일에 남겨 둔다
        reason = (error.strerror or str(error)) if error else '?'
        raise EditError(500, t('저장하지 못했습니다: {error}. 고친 내용은 {tmp} 에 남겨 두었습니다', error=reason, tmp=str(tmp)))
    else:
        raise EditError(500, t('저장하지 못했습니다: {error}', error=(error.strerror or str(error)) if error else '?'))
    return {'hash': _digest(data), 'size': len(data)}


def new_doc_path(root: Path, rel: str, exclude: frozenset[str]) -> Path:
    """새 Markdown 문서를 만들 자리 (D63). rel: 프로젝트 기준 경로 ('reports/요약.md'). 이미 있는 폴더에, .md 만,
    숨김·제외 폴더 안과 Windows 가 받지 않는 이름은 안 된다 — 트리에 보이고 다시 열 수 있는 문서만 만든다. 안 되면 EditError"""
    parts = rel.replace('\\', '/').strip('/').split('/')
    name = parts[-1]
    if any(p in ('', '.', '..') for p in parts):
        raise EditError(400, t('새 문서의 경로가 올바르지 않습니다'))
    stem = os.path.splitext(name)[0]
    if (doc_kind(name) != 'markdown' or not stem.strip() or name.startswith('.') or name[-1] in ' .'
            or any(c in BAD_NAME_CHARS for c in name) or stem.lower() in RESERVED_NAMES):
        raise EditError(400, t('새 문서는 .md 로 끝나는 이름이어야 합니다 — 점으로 시작하거나 : * ? " < > | 같은 글자가 든 이름은 쓸 수 없습니다'))
    return _place(root, parts[:-1], exclude) / name


def _place(root: Path, folders: list[str], exclude: frozenset[str]) -> Path:
    """새 파일을 둘 폴더 — 프로젝트 안의 이미 있는 폴더만. 제외 폴더 안과 정션·링크를 거쳐 다른 곳으로 가는 폴더(트리에 없는 폴더)는 안 된다"""
    excluded = next((f for f in folders if f.lower() in exclude), None)
    if excluded:
        raise EditError(400, t('제외 폴더({name}) 안에는 만들지 않습니다 — 트리에 보이지 않습니다', name=excluded))
    folder = resolve_inside(root, '/'.join(folders)) if folders else root
    if folder is None or not folder.is_dir() or os.path.normcase(folder) != os.path.normcase(os.path.join(root, *folders)):
        raise EditError(404, t('폴더가 없습니다 — 새 문서는 이미 있는 폴더에만 만듭니다'))
    _protect(folder)
    return folder


# 새로 만드는 코드·자료 파일 (D177 — 사용자가 이름을 정한 빈 파일 하나). 코드는 scanner.CODE_EXT 에서 문서로 보는 html·htm,
# 빈 파일로는 열리지 않는 ipynb, 도구가 만드는 lock 을 뺀 것. 자료는 편집 모드로 고치는 csv·tsv·txt (D171)
NEW_CODE_SKIP = frozenset({'html', 'htm', 'ipynb', 'lock'})


def new_file_kind(name: str) -> str | None:
    """새로 만들 수 있는 파일이면 'code'·'data', 아니면 None"""
    ext = os.path.splitext(name)[1].lower()
    if ext in DATA_EDIT_EXT:
        return 'data'
    return 'code' if is_code(name) and ext[1:] not in NEW_CODE_SKIP else None


def new_file_path(root: Path, rel: str, exclude: frozenset[str]) -> Path:
    """새 코드·자료 파일을 만들 자리 (D177). rel: 프로젝트 기준 경로 ('분석/정리.py'). 이미 있는 폴더에, 확장자는 new_file_kind 가 받는 것만.
    숨김·제외 폴더 안과 Windows 가 받지 않는 이름은 안 된다. 안 되면 EditError"""
    parts = rel.replace('\\', '/').strip('/').split('/')
    name = parts[-1]
    if any(p in ('', '.', '..') for p in parts):
        raise EditError(400, t('파일 경로가 올바르지 않습니다'))
    stem = os.path.splitext(name)[0]
    if (not stem.strip() or name.startswith('.') or name[-1] in ' .' or any(c in BAD_NAME_CHARS for c in name)
            or stem.lower() in RESERVED_NAMES):
        raise EditError(400, t('쓸 수 없는 이름입니다 — 점으로 시작하거나 끝나는 이름, / \\ : * ? " < > | 같은 글자가 든 이름은 쓸 수 없습니다'))
    if not new_file_kind(name):
        raise EditError(400, t('만들 수 있는 것은 코드 파일(.py·.js·.json 등)과 자료 파일(.csv·.tsv·.txt)입니다 — 이름 끝에 확장자를 쓰세요'))
    return _place(root, parts[:-1], exclude) / name


def new_file_bytes(name: str, header: list[str] | None = None) -> bytes:
    """새 파일의 처음 내용 (D177). 코드·텍스트는 빈 파일. CSV 는 UTF-8 BOM 을 붙인다 — 한국어 엑셀이 바로 열어도 한글이 깨지지 않게
    (그 뒤 편집 모드가 BOM 을 그대로 둔다 — D171). 머리행(header — 열 이름들)이 있으면 CSV·TSV 의 첫 줄로, 줄 끝은 CRLF (엑셀과 같게)"""
    ext = os.path.splitext(name)[1].lower()
    cols = [' '.join(str(c).split()) for c in (header or [])]
    cols = cols if any(cols) else []
    if ext == '.csv':
        line = ','.join(f'"{c.replace(chr(34), chr(34) * 2)}"' if any(x in c for x in ',"') else c for c in cols)
        return BOM + ((line + CRLF).encode('utf-8') if cols else b'')
    if ext == '.tsv' and cols:
        return ('\t'.join(cols) + CRLF).encode('utf-8')
    return b''


def create_file(path: Path, data: bytes) -> dict[str, Any]:
    """새 파일(path — new_file_path 가 정한 자리)을 만들어 data 를 쓴다. 같은 이름이 있으면 409 — 덮어쓰지 않는다. {hash, size}"""
    _protect(path)
    try:
        with open(path, 'xb') as fh:   # 있으면 실패 (대소문자만 다른 이름도 — Windows)
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
    except FileExistsError as exc:
        raise EditError(409, t('같은 이름의 파일이 있습니다 — 다른 이름으로 만드세요')) from exc
    except OSError as exc:
        raise EditError(500, t('파일을 만들지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
    return {'hash': _digest(data), 'size': len(data)}


def create_source(path: Path, text: str) -> dict[str, Any]:
    """새 문서(path — new_doc_path 가 정한 자리)를 만들어 text 를 쓴다 (LF, BOM 없음). 같은 이름이 있으면 409 — 덮어쓰지 않는다. {hash, size}"""
    _protect(path)
    body = text.replace('\r\n', '\n').replace('\r', '\n')
    data = body.encode('utf-8', errors='replace')
    if len(data) > MAX_EDIT_BYTES:
        raise EditError(413, t('{n}MB 가 넘는 파일은 편집할 수 없습니다', n=MAX_EDIT_BYTES // (1024 * 1024)))
    try:
        with open(path, 'xb') as fh:   # 있으면 실패 (대소문자만 다른 이름도 — Windows)
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
    except FileExistsError as exc:
        raise EditError(409, t('같은 이름의 파일이 있습니다 — 다른 이름으로 만드세요')) from exc
    except OSError as exc:
        raise EditError(500, t('새 문서를 만들지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
    return {'hash': _digest(data), 'size': len(data)}


def make_folder(root: Path, parent: str, name: str, exclude: frozenset[str]) -> str:
    """폴더 하나를 만든다 (D114 — 사용자가 이름을 정할 때만). parent: 이미 있는 폴더 ('' 면 프로젝트 맨 위). 같은 이름이 있으면 만들지 않는다.
    프로젝트 기준 경로. 안 되면 EditError"""
    parts = [p for p in parent.replace('\\', '/').strip('/').split('/') if p]
    if any(p in ('.', '..') for p in parts):
        raise EditError(400, t('파일 경로가 올바르지 않습니다'))
    if any(p.lower() in exclude for p in parts):
        raise EditError(400, t('제외 폴더 안에는 폴더를 만들지 않습니다'))
    base = resolve_inside(root, '/'.join(parts)) if parts else root
    if base is None or not base.is_dir() or (parts and os.path.normcase(base) != os.path.normcase(os.path.join(root, *parts))):
        raise EditError(404, t('폴더가 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다'))
    return '/'.join([*parts, folder_in(base, name, exclude).name])


def folder_in(base: Path, name: str, exclude: frozenset[str]) -> Path:
    """이미 있는 폴더 base 안에 폴더 하나 (D114 — make_folder, 원격 모드의 폴더 열기 창 — D234). 이름 검사·덮어쓰지 않음.
    base 는 부르는 쪽이 이미 본 경로다 (프로젝트 안 — resolve_inside, 원격에서 열 수 있는 곳 — remote.allowed). 안 되면 EditError"""
    _protect(base / 'x')
    name = name.strip()
    if (not name or name.startswith('.') or name[-1] in ' .' or any(c in BAD_NAME_CHARS for c in name) or name.lower().split('.')[0] in RESERVED_NAMES):
        raise EditError(400, t('쓸 수 없는 이름입니다 — 점으로 시작하거나 끝나는 이름, / \\ : * ? " < > | 같은 글자가 든 이름은 쓸 수 없습니다'))
    if name.lower() in exclude:
        raise EditError(400, t('{name} 은 제외 폴더 이름이라 목록에 나오지 않습니다 — 다른 이름을 쓰세요', name=name))
    target = base / name
    try:
        target.mkdir()   # 있으면 실패한다 — 덮어쓰지 않는다
    except FileExistsError as exc:
        raise EditError(409, t('같은 이름이 있습니다 — 다른 이름을 쓰세요')) from exc
    except OSError as exc:
        raise EditError(500, t('폴더를 만들지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
    return target


def _image_ext(data: bytes) -> str | None:
    """그림 파일의 첫 바이트로 본 확장자. 그림이 아니면 None"""
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if data.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return '.gif'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return '.webp'
    return None


def save_image(root: Path, rel: str, data: bytes) -> str:
    """붙여 넣은 그림 한 장을 문서 옆 '문서이름-그림' 폴더에 새 파일로 저장한다 (D111 — 사용자가 붙여 넣거나 끌어 넣을 때만).
    덮어쓰지 않고, 폴더가 없으면 만든다. 문서 기준의 상대 경로. 안 되면 EditError"""
    parts = rel.replace('\\', '/').strip('/').split('/')
    if any(p in ('', '.', '..') for p in parts) or doc_kind(parts[-1]) != 'markdown':
        raise EditError(400, t('파일 경로가 올바르지 않습니다'))
    source = resolve_inside(root, '/'.join(parts))
    if source is None or not source.is_file() or os.path.normcase(source) != os.path.normcase(os.path.join(root, *parts)):
        raise EditError(404, t('파일이 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다'))
    _protect(source)
    ext = _image_ext(data)
    if not ext:
        raise EditError(400, t('그림 파일이 아닙니다 — PNG, JPEG, GIF, WebP 를 붙여 넣으세요'))
    if len(data) > MAX_IMAGE_BYTES:
        raise EditError(413, t('그림이 너무 큽니다 — 20MB 까지 넣습니다'))
    folder = source.parent / t('{name}-그림', name=source.stem)
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise EditError(409, t('{name} 폴더를 쓸 수 없습니다 — 이름이 같은 파일이 있습니다', name=folder.name))
    try:
        folder.mkdir(exist_ok=True)
        for n in range(1, 10000):
            target = folder / (t('그림 {n}', n=n) + ext)
            try:
                with open(target, 'xb') as f:   # 있으면 실패한다 — 덮어쓰지 않는다
                    f.write(data)
                return f'{folder.name}/{target.name}'
            except FileExistsError:
                continue
    except OSError as exc:
        raise EditError(500, t('그림을 저장하지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
    raise EditError(409, t('그림 폴더가 가득 찼습니다 — 다른 이름의 문서로 옮기세요'))


def delete_doc(root: Path, rel: str, exclude: frozenset[str], html_exclude: frozenset[str]) -> None:
    """문서 하나를 휴지통으로 보낸다 (D104 — 사이드바 '문서' 목록의 우클릭). 트리에 나오는 문서만: 코드와 자료, 제외 폴더,
    링크, 숨김, 프로그램 폴더 안은 받지 않는다. 되살릴 수 없게 지우는 길은 없다 (trash.py). 안 되면 EditError — 파일은 그대로다"""
    parts = rel.replace('\\', '/').strip('/').split('/')
    if any(p in ('', '.', '..') for p in parts):
        raise EditError(400, t('파일 경로가 올바르지 않습니다'))
    folders = [f.lower() for f in parts[:-1]]
    kind = doc_kind(parts[-1])
    if not kind or (kind == 'html' and any(f in html_exclude for f in folders)):
        raise EditError(400, t('문서만 지웁니다 — 코드와 자료는 지우지 않습니다'))
    if kind == 'pdf':
        raise EditError(400, t('PDF 는 보기만 합니다 — 지우려면 탐색기에서 지우세요'))
    if any(f in exclude for f in folders):
        raise EditError(400, t('제외 폴더 안의 문서는 지우지 않습니다'))
    source = resolve_inside(root, '/'.join(parts))
    if source is None or not source.is_file() or os.path.normcase(source) != os.path.normcase(os.path.join(root, *parts)):
        raise EditError(404, t('파일이 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다'))
    _protect(source)
    try:
        trash.send(source)
    except trash.TrashError as exc:
        raise EditError(409, exc.message) from exc


def rename_file(root: Path, rel: str, name: str, exclude: frozenset[str]) -> Path:
    """파일 하나의 이름을 바꾼다 (D66 — 사이드바의 '이름 바꾸기'). 같은 폴더 안에서 이름만 — 옮기지 않는다. 프로젝트 안의 보이는
    파일만 (숨김·제외 폴더 안·링크는 안 된다), 새 이름은 Windows 가 받는 이름이고 점으로 시작하지 않는다 (트리에서 사라지지 않게).
    같은 이름이 있으면 바꾸지 않는다 (대소문자만 바꾸는 것은 된다). 바뀐 경로, 안 되면 EditError"""
    parts = rel.replace('\\', '/').strip('/').split('/')
    if any(p in ('', '.', '..') for p in parts):
        raise EditError(400, t('파일 경로가 올바르지 않습니다'))
    excluded = next((f for f in parts[:-1] if f.lower() in exclude), None)
    if excluded:
        raise EditError(400, t('제외 폴더({name}) 안의 파일은 이름을 바꾸지 않습니다', name=excluded))
    source = resolve_inside(root, '/'.join(parts))
    # 링크·정션을 거쳐 다른 곳을 가리키는 경로도 막는다 (트리에 없는 파일)
    if source is None or not source.is_file() or os.path.normcase(source) != os.path.normcase(os.path.join(root, *parts)):
        raise EditError(404, t('파일이 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다'))
    _protect(source)
    name = name.strip()
    stem = os.path.splitext(name)[0]
    if (not name or not stem.strip() or name.startswith('.') or name[-1] in ' .' or any(c in BAD_NAME_CHARS for c in name)
            or stem.lower().split('.')[0] in RESERVED_NAMES):
        raise EditError(400, t('쓸 수 없는 이름입니다 — 점으로 시작하거나 끝나는 이름, / \\ : * ? " < > | 같은 글자가 든 이름은 쓸 수 없습니다'))
    target = source.with_name(name)
    if name == source.name:
        return source
    same_file = os.path.normcase(target) == os.path.normcase(source)   # 대소문자만 바꿈 (Windows 에서는 같은 파일)
    if not same_file and (target.exists() or target.is_symlink()):
        raise EditError(409, t('같은 이름의 파일이 있습니다 — 다른 이름을 고르세요'))
    try:
        os.rename(source, target)   # Windows 는 대상이 있으면 실패한다 — 덮어쓰지 않는다
    except FileExistsError as exc:
        raise EditError(409, t('같은 이름의 파일이 있습니다 — 다른 이름을 고르세요')) from exc
    except PermissionError as exc:
        raise EditError(409, t('다른 프로그램이 이 파일을 쓰고 있어 이름을 바꾸지 못했습니다 — 그 프로그램에서 닫은 뒤 다시 하세요')) from exc
    except OSError as exc:
        raise EditError(500, t('이름을 바꾸지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
    return target
