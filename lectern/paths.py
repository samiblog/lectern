"""리소스 폴더와 설정 폴더 위치.

PyInstaller로 묶으면 web/ 폴더는 sys._MEIPASS(onedir에서는 _internal) 아래에 풀린다.
개발 중에는 저장소 루트의 web/ 를 그대로 쓴다.
"""
from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

APP_NAME = 'Lectern'


def resource_dir() -> Path:
    base = getattr(sys, '_MEIPASS', None)
    if base:
        return Path(base)
    return Path(__file__).resolve().parent.parent


def web_dir() -> Path:
    return resource_dir() / 'web'


def samples_dir() -> Path:
    """예제 프로젝트 (D57) — 개발 중에는 저장소의 samples/, 설치하면 _internal\\samples (lectern.spec 의 datas)."""
    return resource_dir() / 'samples'


def skills_dir() -> Path:
    """Claude Code 스킬 (D98) — 개발 중에는 저장소의 skills/, 설치하면 _internal\\skills. 앱은 읽기만 한다"""
    return resource_dir() / 'skills'


def program_dir() -> Path | None:
    """설치된 Lectern 의 프로그램 폴더 (PyInstaller 로 묶었을 때 Lectern.exe 가 있는 곳). 개발 중이면 None"""
    return Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else None


def protected_dirs() -> list[Path]:
    """보기만 하는 폴더 (D71): 설치본은 프로그램 폴더 전체(예제 _internal\\samples 를 품는다), 개발 중에는 예제 samples 만.
    그 안을 프로젝트로 열면 터미널을 열지 않고, 그 안의 파일은 편집·새 문서·이름 바꾸기로 고치지 않는다"""
    base = program_dir()
    return [base] if base else [samples_dir().resolve()]


def is_protected(path: Path) -> bool:
    """path(이미 resolve 한 절대경로 — 프로젝트 폴더나 resolve_inside 가 준 경로)가 보기만 하는 폴더이거나 그 안인지.
    글자로만 견준다 (여기서 resolve 하지 않는다 — D29)"""
    target = os.path.normcase(str(path))
    for base in protected_dirs():
        top = os.path.normcase(str(base)).rstrip('\\/')
        if target == top or target.startswith(top + os.sep):
            return True
    return False


def config_dir() -> Path:
    """설정 폴더. 테스트에서는 LECTERN_CONFIG_DIR 로 바꿀 수 있다."""
    override = os.environ.get('LECTERN_CONFIG_DIR')
    if override:
        return Path(override)
    appdata = os.environ.get('APPDATA')
    if appdata:
        return Path(appdata) / APP_NAME
    return Path.home() / '.config' / 'lectern'


DRIVE_NO_ROOT_DIR = 1   # GetDriveTypeW — 그런 드라이브가 없다 (빼 둔 USB 등)
DRIVE_REMOTE = 4        # 네트워크 드라이브


def gone_local(folder: str) -> bool:
    """이 PC 의 드라이브에 있던 폴더가 없어졌는지 (최근 연 폴더 — D223). 네트워크 경로(\\\\서버·연결한 네트워크 드라이브)는
    묻지 않고 그대로 둔다 — 있는지 보는 것만으로 그 서버에 접속해 로그인 정보가 간다 (D29). 드라이브가 없으면(빼 둔 USB) 없어진 것"""
    if not folder or folder.replace('/', '\\').startswith('\\\\'):
        return False
    drive = os.path.splitdrive(folder)[0]
    if sys.platform == 'win32' and len(drive) == 2:
        kernel = ctypes.WinDLL('kernel32')
        kernel.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
        kind = kernel.GetDriveTypeW(drive + '\\')
        if kind == DRIVE_REMOTE:
            return False
        if kind == DRIVE_NO_ROOT_DIR:
            return True
    return not os.path.isdir(folder)
