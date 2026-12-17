"""따라 해 보기의 연습 폴더 (D242).

사용자가 과정 창에서 '만들기'를 누를 때만, 고른 자리에 새 폴더 하나를 만들고 예제 프로젝트(samples)와 과정의 연습 파일을
복사한다 — 연습 파일은 화면 언어의 것 (web/help/tutorials/files → '따라-해-보기', files/en → 'tutorial'). 이미 있는 폴더에는
만들지 않는다 (덮어쓰지 않음). 연습 폴더의 표시는 `.lectern/practice.json` 하나 — '처음 상태로'는 이 표시가 있는 폴더에서만,
그 과정 문서의 맨 앞 설정 `files:` 에 적힌 파일만 예제의 것으로 되돌린다 (요청은 과정 이름만 고른다). 과정을 시작할 때는
그 파일 가운데 없는 것만 채운다 (missing — 화면 언어를 바꾼 뒤의 과정, 사람이 지운 파일).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from pathlib import Path

from . import i18n
from .i18n import t
from .paths import is_protected, samples_dir, web_dir

MARK = ('.lectern', 'practice.json')
FOLDERS = {'ko': '따라-해-보기', 'en': 'tutorial'}   # i18n-ok (폴더 이름) — 과정의 연습 파일이 가는 하위 폴더 (화면 언어마다)


class PracticeError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def tutorials_dir() -> Path:
    return web_dir() / 'help' / 'tutorials'


def files_dir(lang: str = 'ko') -> Path:
    """과정의 연습 파일 — 한국어는 files, 영어는 files/en"""
    return tutorials_dir() / 'files' / 'en' if lang == 'en' else tutorials_dir() / 'files'


def default_parent() -> Path:
    """연습 폴더를 처음 권하는 자리 — 내 문서 (없으면 집 폴더)"""
    home = Path.home()
    docs = home / 'Documents'
    return docs if docs.is_dir() else home


def is_practice(folder: str | os.PathLike | None) -> bool:
    return bool(folder) and Path(folder, *MARK).is_file()


def create(parent: str, name: str) -> Path:
    """parent(이미 있는 폴더) 안에 name 폴더를 만들고 예제와 연습 파일을 복사한다. 만든 폴더의 경로. 안 되면 PracticeError"""
    if not isinstance(parent, str) or not parent.strip() or not os.path.isabs(parent):
        raise PracticeError(400, t('연습 폴더를 만들 자리가 올바르지 않습니다'))
    if parent.startswith(('\\\\', '//')):   # 네트워크 경로는 resolve 하지 않는다 (D29)
        raise PracticeError(400, t('네트워크 폴더에는 연습 폴더를 만들지 않습니다 — 이 PC 의 폴더를 고르세요'))
    base = Path(parent)
    if not base.is_dir():
        raise PracticeError(404, t('고른 폴더가 없습니다 — 다른 폴더를 고르세요'))
    name = (name or '').strip()
    if not name or name.startswith('.') or name[-1] in ' .' or re.search(r'[\\/:*?"<>|]', name):
        raise PracticeError(400, t('쓸 수 없는 이름입니다 — 점으로 시작하거나 끝나는 이름, / \\ : * ? " < > | 같은 글자가 든 이름은 쓸 수 없습니다'))
    target = base / name
    if is_protected(target):
        raise PracticeError(400, t('Lectern 프로그램 폴더 안에는 연습 폴더를 만들지 않습니다 — 다른 폴더를 고르세요'))
    src = samples_dir()
    if not src.is_dir():
        raise PracticeError(404, t('예제 폴더가 없습니다. Lectern 을 다시 설치하면 생깁니다'))
    try:
        target.mkdir()   # 있으면 실패한다 — 덮어쓰지 않는다
    except FileExistsError as exc:
        raise PracticeError(409, t('같은 이름이 있습니다 — 다른 이름을 쓰세요')) from exc
    except OSError as exc:
        raise PracticeError(500, t('연습 폴더를 만들지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
    try:
        shutil.copytree(src, target, dirs_exist_ok=True, symlinks=False)
        lang = 'en' if i18n.language() == 'en' else 'ko'
        if files_dir(lang).is_dir():
            shutil.copytree(files_dir(lang), target / FOLDERS[lang], dirs_exist_ok=True, symlinks=False,
                            ignore=None if lang == 'en' else shutil.ignore_patterns('en'))
        mark = target.joinpath(*MARK)
        mark.parent.mkdir(exist_ok=True)
        mark.write_text(json.dumps({'made': time.strftime('%Y-%m-%dT%H:%M:%S'), 'by': 'Lectern'}, ensure_ascii=False), encoding='utf-8')
    except OSError as exc:
        raise PracticeError(500, t('예제를 복사하지 못했습니다: {error}', error=exc.strerror or str(exc))) from exc
    return target


def course_files(course: str) -> list[str]:
    """과정 문서(화면 언어의 것)의 맨 앞 설정 files: [a, b] — 되돌릴 파일 (연습 폴더 기준 경로)"""
    if not re.fullmatch(r'[a-z0-9-]+', course or ''):
        raise PracticeError(400, t('과정 이름이 올바르지 않습니다'))
    path = tutorials_dir() / f'{course}.md'
    if i18n.language() == 'en' and (tutorials_dir() / f'{course}.en.md').is_file():
        path = tutorials_dir() / f'{course}.en.md'
    if not path.is_file():
        raise PracticeError(404, t('과정이 없습니다: {name}', name=course))
    text = path.read_text(encoding='utf-8')
    m = re.match(r'---\r?\n(.*?)\r?\n---', text, re.S)
    found = re.search(r'^files:\s*\[(.*?)\]\s*$', m.group(1), re.M) if m else None
    if not found:
        return []
    return [f.strip().strip('"\'') for f in found.group(1).split(',') if f.strip()]


def source_of(rel: str) -> Path | None:
    """연습 폴더 기준 경로 → 예제(또는 과정의 연습 파일)의 처음 것"""
    parts = [p for p in rel.replace('\\', '/').split('/') if p]
    if not parts or any(p in ('.', '..') or p.startswith('.') for p in parts):
        return None
    lang = next((k for k, v in FOLDERS.items() if v == parts[0]), None)
    if lang:
        src = files_dir(lang).joinpath(*parts[1:])
    else:
        src = samples_dir().joinpath(*parts)
    return src if src.is_file() else None


def reset(folder: str, course: str, missing: bool = False) -> list[str]:
    """연습 폴더(표시가 있는 폴더)에서 그 과정의 파일을 처음 것으로 (missing: 없는 파일만 채운다). 되돌린 파일의 경로들"""
    if not is_practice(folder):
        raise PracticeError(400, t('연습 폴더가 아닙니다 — 따라 해 보기에서 만든 폴더에서만 처음 상태로 되돌립니다'))
    root = Path(folder)
    done = []
    for rel in course_files(course):
        src = source_of(rel)
        if src is None:
            continue
        dest = root.joinpath(*rel.replace('\\', '/').split('/'))
        if dest.is_symlink() or (dest.exists() and not dest.is_file()) or (missing and dest.exists()):
            continue   # 링크·폴더는 건드리지 않는다
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        done.append(rel)
    return done
