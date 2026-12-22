"""Lectern 의 꽂을 자리(lectern/extension.py)에 꽂는 것 (S1) — 분석 공간의 서버 쪽과 화면 파일."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from flask import Flask

from lectern import i18n
from lectern.config import Config
from lectern.extension import Extension
from lectern.paths import resource_dir
from lectern.state import AppState

from . import engine, routes
from .i18n import EN


class Studio(Extension):
    name = 'studio'
    title = 'Lectern Studio'
    web = resource_dir() / 'studio' / 'web'
    scripts = ('js/main.js',)
    styles = ('css/studio.css',)

    def __init__(self) -> None:
        i18n.EXTRA.update(EN)
        self.workers = engine.Workers()

    def attach(self, state: AppState) -> None:
        self.state = state

    def routes(self, app: Flask, state: AppState, project_of: Callable[[Any], Any], body: Callable[[], dict[str, Any]]) -> None:
        routes.add(app, state, self.workers, project_of, body)

    def project_info(self, config: Config, root: str) -> dict[str, Any] | None:
        return routes.clean_state(config.project_value(root, 'studio'))

    def project_closed(self, pid: str) -> None:
        self.workers.stop(pid)

    def close(self) -> None:
        self.workers.stop_all()

    def skills(self) -> list[dict[str, Any]]:
        return engine.skills()

    def signature(self) -> str:
        reg = engine.current()
        return f"equion@{reg['version']}" if reg and reg.get('version') else ''

    def path_dirs(self) -> list[str]:
        return engine.path_dirs()
