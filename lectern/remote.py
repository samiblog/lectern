"""원격 모드 (D229) — Cloudflare Tunnel·Access 너머에서 집 PC 의 Lectern 을 쓸 때의 검사.

Lectern 은 여전히 127.0.0.1 에만 열리고 바깥에 요청하지 않는다 (원칙 2). 바깥과 잇는 것은 사용자가 설치한 cloudflared 이고,
Access 토큰의 서명은 cloudflared 가 같은 PC 에서 검증한다 (originRequest.access). 여기서는 토큰 머리가 있는지와 그 안의 email 만
본다 — Access 를 빼먹은 설정을 막는 두 번째 띠다. 서명을 여기서 보려면 Cloudflare 의 공개 키를 받아 와야 한다 (바깥 요청).

원격에서 여는 폴더는 설정 remote_roots 안만이다. 글자로 먼저 보고 그다음에 resolve 한다 — \\\\서버 경로를 resolve 하면
Windows 가 그 서버에 접속해 로그인 정보를 건넨다 (D29). Lectern 설정 폴더를 품거나 그 안에 있는 폴더는 열지 않는다 —
원격에서 설정 파일의 remote_terminal·remote_users 를 고치지 못하게.
폴더 열기 창(D234)은 열 수 있는 곳 안의 폴더만 보인다 — 트리처럼 숨김·링크·제외 폴더는 빼고 (browse).
"""
from __future__ import annotations

import base64
import json
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .scanner import child_folders

HEADER = 'Cf-Access-Jwt-Assertion'   # Access 를 거친 요청에 Cloudflare 가 붙이는 토큰 (쿠키보다 이 머리를 권한다)
DEFAULT_PORT = 8770                  # 원격 모드의 기본 포트 — 터널이 넘기는 곳과 같게 (--port 로 바꾼다)
MAX_TOKEN = 16384


def email_of(assertion: str | None) -> str | None:
    """Access 토큰(JWT)에 든 email (소문자). 형식이 틀리면 None. 서명은 보지 않는다 — cloudflared 가 본다"""
    if not isinstance(assertion, str) or len(assertion) > MAX_TOKEN or assertion.count('.') != 2:
        return None
    payload = assertion.split('.')[1]
    try:
        data = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
    except (ValueError, UnicodeDecodeError):   # binascii.Error·JSONDecodeError 도 ValueError
        return None
    email = data.get('email') if isinstance(data, dict) else None
    return email.strip().lower() if isinstance(email, str) and '@' in email else None


def users(value: Any) -> set[str]:
    """설정 remote_users — 들어올 수 있는 이메일 (소문자)"""
    return {u.strip().lower() for u in value if isinstance(u, str) and '@' in u} if isinstance(value, list) else set()


def _network(path: str) -> bool:
    return path.startswith(('\\\\', '//'))


def _under(path: str, root: str) -> bool:
    """글자로만: path 가 root 이거나 그 안인지 (대소문자·구분자 무시)"""
    p, r = os.path.normcase(os.path.normpath(path)), os.path.normcase(os.path.normpath(root))
    return p == r or p.startswith(r.rstrip('\\/') + os.sep)


def allowed(folder: str, roots: Iterable[str], settings: Path) -> Path | None:
    """원격에서 열 수 있는 폴더면 resolve 한 경로, 아니면 None.
    roots: 허락한 폴더들 (설정 remote_roots 와 실행할 때 준 폴더). settings: Lectern 설정 폴더 — 이것을 품거나 그 안이면 열지 않는다"""
    raw = os.path.abspath(os.path.expanduser(folder))
    plain = [os.path.abspath(os.path.expanduser(r)) for r in roots if isinstance(r, str) and r.strip()]
    plain = [r for r in plain if not _network(r)]
    if _network(raw) or not any(_under(raw, r) for r in plain):
        return None
    real = Path(raw).resolve()
    real_roots = [str(Path(r).resolve()) for r in plain]
    if not any(_under(str(real), r) for r in real_roots):   # 링크·정션으로 밖을 가리키면
        return None
    conf = str(settings.resolve())
    if _under(conf, str(real)) or _under(str(real), conf):
        return None
    return real


def listed(folder: str, roots: Iterable[str]) -> bool:
    """글자로만 — 최근 폴더 목록에서 원격에서 열 수 있는 것만 보일 때 (파일 시스템에 닿지 않는다)"""
    raw = os.path.abspath(os.path.expanduser(folder))
    return not _network(raw) and any(_under(raw, os.path.abspath(os.path.expanduser(r))) for r in roots if isinstance(r, str) and r.strip())


MAX_FOLDERS = 500   # 폴더 열기 창(D234)에 한 폴더의 하위 폴더를 몇 개까지


def places(roots: Iterable[str], settings: Path) -> list[Path]:
    """폴더 열기 창(D234)의 맨 위 — 열 수 있는 곳 (실행할 때 준 폴더·메인 폴더, 그리고 remote_roots 의 차례). 있는 폴더만, 겹치면 한 번"""
    roots = [r for r in roots if isinstance(r, str) and r.strip()]
    found: list[Path] = []
    for r in roots:
        real = allowed(r, roots, settings)
        if real is not None and real.is_dir() and os.path.normcase(real) not in {os.path.normcase(f) for f in found}:
            found.append(real)
    return found


def browse(folder: str, roots: Iterable[str], settings: Path, exclude: Iterable[str]) -> dict[str, Any] | None:
    """폴더 열기 창(D234): folder 바로 아래의 폴더 — {'path', 'parent', 'dirs': [{'name', 'path'}], 'truncated'}.
    folder 가 비면 열 수 있는 곳들 (path·parent 는 ''). parent 가 ''면 위는 열 수 있는 곳들. 열 수 있는 곳이 아니면 None,
    폴더가 없으면 NotADirectoryError, 읽지 못하면 OSError. Lectern 설정 폴더를 품거나 그 안인 폴더는 보이지 않는다 (열지 못하니)"""
    roots = [r for r in roots if isinstance(r, str) and r.strip()]
    if not folder.strip():
        return {'path': '', 'parent': None, 'dirs': [{'name': str(p), 'path': str(p)} for p in places(roots, settings)], 'truncated': False}
    real = allowed(folder.strip().strip('"'), roots, settings)
    if real is None:
        return None
    if not real.is_dir():
        raise NotADirectoryError(str(real))
    names, truncated = child_folders(real, exclude, MAX_FOLDERS)
    conf = str(settings.resolve())
    dirs = [{'name': n, 'path': str(real / n)} for n in names
            if not _under(conf, str(real / n)) and not _under(str(real / n), conf)]
    up = real.parent
    parent = str(up) if up != real and allowed(str(up), roots, settings) is not None else ''
    return {'path': str(real), 'parent': parent, 'dirs': dirs, 'truncated': truncated}
