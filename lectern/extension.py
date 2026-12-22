"""코어에 꽂을 자리 (D256): 같은 코드로 짓는 다른 판이 기능을 더하는 곳.

Lectern 판은 아무것도 꽂지 않는다 — 아래 `Extension` 의 처음 값이 곧 '더한 것 없음'이다. 다른 판은 자기 진입점에서 `use()` 로 하나를 꽂은 뒤
app.main() 을 부른다. 의존은 한 방향이다: 꽂는 쪽이 코어를 부르고, 코어는 꽂힌 것의 이름도 하는 일도 모른다 (tests/test_editions.py 가 지킨다).

꽂힌 것의 화면은 web 폴더의 ES 모듈이다. 서버가 `/ext/…` 로 내고, 화면은 시작할 때 scripts 를 불러 `init()` 을 부른다 (web/js/main.js —
작업 공간은 spaces.js, 설명서의 장·단축키는 help.js 가 자리를 낸다).
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from flask import Flask

    from .config import Config
    from .state import AppState


class Extension:
    """꽂을 것의 바탕. 필요한 것만 고쳐 쓴다"""

    name = ''                        # 짧은 이름 (영문 소문자) — 화면과 상태에 실린다. 비면 꽂힌 것이 없다
    title = 'Lectern'                # 창 제목과 화면에 보이는 앱의 이름
    web: Path | None = None          # 이 폴더의 파일을 /ext/ 로 낸다
    scripts: tuple[str, ...] = ()    # web 안의 ES 모듈 — 화면이 시작할 때 불러 init() 을 부른다
    styles: tuple[str, ...] = ()     # web 안의 CSS — app.css 다음에

    def attach(self, state: AppState) -> None:
        """AppState 가 만들어진 뒤 한 번"""

    def routes(self, app: Flask, state: AppState, project_of: Callable[[Any], Any], body: Callable[[], dict[str, Any]]) -> None:
        """HTTP 경로를 더한다. project_of: 프로젝트 id → Project (없으면 404), body: JSON 본문 (객체가 아니면 400)"""

    def project_info(self, config: Config, root: str) -> dict[str, Any] | None:
        """화면이 그 프로젝트 탭과 함께 받는 것 (tab.ext — 지난번에 열어 둔 공간과 창 등). 'space'·'split' 은 spaces.js 가 읽는다"""
        return None

    def project_closed(self, pid: str) -> None:
        """프로젝트 탭이 닫혔다"""

    def close(self) -> None:
        """앱이 끝난다"""

    def skills(self) -> list[dict[str, Any]]:
        """AI 도구에 함께 넣을 스킬 (설정 'AI 도구' — D253): [{name, tab, version, src}]"""
        return []

    def signature(self) -> str:
        """함께 넣는 것의 판 ('이름@판') — 바뀌면 처음 켤 때 한 번 'AI 에 넣어 둔 것'을 본다 (D221·D253)"""
        return ''

    def terminal_env(self) -> dict[str, str]:
        """터미널의 셸에 더할 환경 변수 (PATH 는 이 폴더들을 앞에 — path_dirs)"""
        return {}

    def path_dirs(self) -> list[str]:
        """터미널의 PATH 앞에 둘 폴더 (전체 경로)"""
        return []


current: Extension = Extension()


def use(ext: Extension) -> None:
    """꽂는다 — 진입점이 app.main() 전에 한 번"""
    global current
    current = ext
