"""앱 전역 상태: 열린 프로젝트들(탭), 프로젝트마다 변경 감시, 설정.

프로젝트(폴더) 하나가 화면의 탭 하나다 (D34). 서버가 열린 순서와 선택된 탭을 들고 있고, 화면은 /api/state 로 맞춘다.
프로젝트마다 실행 동안만 쓰는 무작위 id 를 붙여 주소(/doc/<id>/…, ?p=<id>)에 쓴다 — 폴더 경로가 주소에 드러나지 않고,
문서가 다른 탭 프로젝트의 주소를 짐작해 그 파일을 불러올 수 없게.
"""
from __future__ import annotations

import os
import secrets
import threading
from pathlib import Path
from typing import Any, Callable

from . import __version__, aistatus, extension, i18n, remote
from .changes import ChangeLog, Watcher
from .config import MAX_TABS, Config
from .i18n import t
from .paths import config_dir, is_protected, samples_dir, skills_dir, web_dir
from .scanner import DEFAULT_EXCLUDE_DIRS, DEFAULT_HTML_EXCLUDE_DIRS, Node, Titles, is_code, iter_files, scan, scan_others
from .titlecache import TitleCache
from .search import TextCache
from .terminal import Terminals
from .windows import WindowBoard


class TooManyTabs(Exception):
    pass


class Project:
    """열린 프로젝트 폴더 하나 (탭 하나): 변경 기록, 감시, 스캔 캐시."""

    def __init__(self, pid: str, root: Path, config: Config):
        self.id = pid
        self.root = root
        self.config = config
        self.log = ChangeLog()
        self._watcher: Watcher | None = None
        # 스캔 결과. 변경 기록(seq)이 그대로면 다시 쓴다 — 문서가 수천 개여도 트리·개요·검색이 폴더를 매번 훑지 않게
        self._scans: dict[tuple, tuple[int, list]] = {}
        self._others_at = 0        # 마지막 문서 외 파일 스캔을 시작할 때의 변경 순번 (그 뒤로 내용이 바뀐 파일은 recent_others 가 다시 본다)
        self.texts = TextCache()   # 전체 검색이 읽은 글 (수정 시각·크기가 그대로면 다시 쓴다)
        # 제목 기억 (D140): 설정 폴더의 cache\titles-….json — 다음 실행에 문서마다 파일을 열지 않고 트리를 그린다
        self.titles = TitleCache(root, config.path.parent)
        # 보기만 하는 프로젝트 (D71 — Lectern 프로그램 폴더 안: 예제 등). 터미널을 열지 않고 파일을 고치지 않는다
        self.readonly = is_protected(root)

    @property
    def name(self) -> str:
        return self.root.name or str(self.root)

    @property
    def exclude(self) -> frozenset[str]:
        extra = self.config.get('exclude_dirs') or []
        return DEFAULT_EXCLUDE_DIRS | frozenset(str(x).lower() for x in extra)

    @property
    def html_exclude(self) -> frozenset[str]:
        extra = self.config.get('html_exclude_dirs') or []
        return DEFAULT_HTML_EXCLUDE_DIRS | frozenset(str(x).lower() for x in extra)

    def scan(self, rel: str = '', with_info: bool = True, fresh: bool = False) -> list:
        """폴더의 트리 (설정의 제외 폴더를 반영). 마지막 스캔 뒤로 파일 변경이 없으면 그 결과를 그대로 쓴다.

        감시가 놓칠 수 있는 변경(숨김 속성 바꾸기 등)은 fresh=True(화면의 F5)로 새로 훑는다. 돌려준 목록은 고치지 않는다.
        """
        key = (rel, with_info, self.exclude, self.html_exclude)
        seq = self.log.tree_seq   # 문서 외 파일의 내용 수정(touch)으로는 다시 훑지 않는다
        hit = self._scans.get(key)
        if hit and hit[0] == seq and not fresh:
            return hit[1]
        titles = Titles(self.titles)
        nodes = scan(self.root, self.exclude, rel=rel, with_info=with_info, html_exclude=self.html_exclude, titles=titles)
        self._keep(key, seq, nodes, titles if with_info and not rel else None)
        return nodes

    def _keep(self, key: tuple, seq: int, nodes: list, titles: Titles | None) -> None:
        """스캔 결과를 적어 둔다. titles: 프로젝트 전체를 제목과 함께 훑었다 — 없어진 문서의 기억을 버리고 제목 기억을 파일에 적는다"""
        if len(self._scans) > 64:
            self._scans.clear()
        self._scans[key] = (seq, nodes)
        if titles is not None and titles.seen:   # 하나도 못 봤으면 폴더를 읽지 못한 것일 수 있다 (뽑힌 드라이브) — 기억을 버리지 않는다
            self.titles.keep(titles.seen)
        self.titles.save()

    def scan_quick(self) -> tuple[list, int]:
        """프로젝트의 트리를 파일을 열지 않고 — 기억한 제목만으로 (D140). (트리, 제목을 아직 모르는 문서 수).

        모르는 문서가 없으면 보통 스캔과 같은 결과라 그대로 적어 둔다. 있으면 화면이 이름으로 먼저 그리고 보통 스캔(scan)을 뒤에서 청한다.
        """
        key = ('', True, self.exclude, self.html_exclude)
        seq = self.log.tree_seq
        hit = self._scans.get(key)
        if hit and hit[0] == seq:
            return hit[1], 0
        titles = Titles(self.titles, quick=True)
        nodes = scan(self.root, self.exclude, html_exclude=self.html_exclude, titles=titles)
        if not titles.missing:
            self._keep(key, seq, nodes, titles)
        return nodes, titles.missing

    def scan_others(self, fresh: bool = False) -> tuple[list, int, bool]:
        """문서 외 파일의 트리 (scanner.scan_others). 그 뒤로 파일이 생기거나 지워지지 않았으면(others_seq) 마지막 결과를 쓴다 —
        문서 내용만 바뀔 때는 다시 훑지 않는다. 돌려준 목록은 고치지 않는다."""
        key = ('others', self.exclude, self.html_exclude)
        seq = self.log.others_seq
        hit = self._scans.get(key)
        if hit and hit[0] == seq and not fresh:
            return hit[1]
        self._others_at = self.log.seq
        result = scan_others(self.root, self.exclude, self.html_exclude)
        self._scans[key] = (seq, result)
        return result

    def recent_others(self, code: bool, others: bool, limit: int) -> list[Node]:
        """최근에 고친 문서 외 파일 (사이드바 '최근 변경'의 코드·자료, D50). code: 코드 파일, others: 자료.
        목록은 scan_others 의 것을 쓰고, 그 뒤로 내용이 바뀐 파일(감시가 남긴 touch)만 수정 시각을 새로 읽는다. 최근 것부터 limit 개"""
        nodes, _, _ = self.scan_others()
        touched = set(self.log.touched_since(self._others_at))
        files = []
        for f in iter_files(nodes):
            if not (code if is_code(f['name']) else others):
                continue
            if f['path'] in touched:
                try:
                    st = (self.root / f['path']).stat()
                except OSError:
                    continue   # 그사이 지워짐 (목록은 다음 변경 때 다시 읽는다)
                f = {**f, 'mtime': st.st_mtime, 'size': st.st_size}
            files.append(f)
        files.sort(key=lambda f: -f['mtime'])
        return files[:limit]

    def start(self) -> None:
        self._watcher = Watcher(self.root, self.log, self.exclude)
        self._watcher.start()
        self.log.push(None, True)

    def stop(self) -> None:
        if self._watcher:
            self._watcher.stop()
            self._watcher = None

    @property
    def watch_backend(self) -> str:
        return self._watcher.backend if self._watcher else 'none'

    def info(self) -> dict[str, Any]:
        return {
            'id': self.id,
            'root': str(self.root),
            'name': self.name,
            'seq': self.log.seq,
            'watch': self.watch_backend,
            'readonly': self.readonly,
            'position': self.config.position(str(self.root)),   # 마지막 문서와 스크롤 위치
            'ext': extension.current.project_info(self.config, str(self.root)),   # 꽂힌 것의 상태 (D256)
        }


class AppState:
    def __init__(self, config: Config, mode: str = 'app'):
        self.config = config
        i18n.use_setting(lambda: self.config.get('language'))   # 서버 문구의 언어 (D46)
        self.mode = mode                 # 'app' (pywebview 창) | 'browser' (개발용) | 'remote' (원격 모드 — D229)
        self.view_token = secrets.token_urlsafe(24)   # 보기 전용 화면(/view — D269)의 /api 토큰. 이 토큰으로는 읽기만 (server.py 의 VIEW_READS)
        self.token: str | None = None    # pywebview 세션 토큰 (원격 모드는 실행마다 만들어 페이지에 싣는다). None 이면 검사 안 함
        self.remote_extra: list[str] = []   # 원격 모드에서 remote_roots 말고도 열 수 있는 폴더 — 실행할 때 준 폴더·메인 폴더 remote_home (app.py)
        self.base_url = ''               # 창 모드의 서버 주소 'http://127.0.0.1:포트/' — 지면 틀의 PDF 를 찍는 숨은 창이 쓴다 (D145)
        self.projects: dict[str, Project] = {}   # 열린 순서 = 탭 순서
        self.active: str | None = None           # 선택된 탭 (다음 실행에 되살리고, 폴더 대화상자가 여기서 시작)
        # 탭 목록이 바뀔 때마다 늘어난다. 다른 실행이 넘긴 폴더로 탭이 생기면 화면이 /api/changes 로 알아챈다
        self.tabs_seq = 0
        self.notices: list[dict[str, Any]] = []   # 화면에 알릴 말 [{id, text}] — 화면이 처음 보는 id 만 한 번 보인다
        # 오른쪽 터미널 (D38): 탭마다 셸. 터미널 API 는 페이지에 실어 주는 실행마다 새 비밀값(X-Term)도 확인한다
        self.terminals = Terminals()
        extension.current.attach(self)   # 꽂힌 것 (D256 — Lectern 판은 없다)
        # 저장하지 않은 파일 — 창마다 (메인 창은 '', 독립창은 창 id). D54·D95: 화면이 알리고 창을 닫을 때 묻는다
        self.unsaved_by: dict[str, list[str]] = {}
        # 독립창(D95 — windows.py)이 듣는다. 창 없이 띄우면 없다
        self.board = WindowBoard()   # 창들이 문서를 주고받는 곳
        self.on_send: Callable[[str], None] | None = None
        self.on_active: Callable[[], None] | None = None
        self.on_closed: Callable[[str], None] | None = None
        self.may_close: Callable[[str], bool] | None = None
        self.term_secret = secrets.token_hex(16)
        self._lock = threading.RLock()

    @property
    def unsaved(self) -> list[str]:
        """저장하지 않은 파일 (모든 창)"""
        return list(dict.fromkeys(p for files in self.unsaved_by.values() for p in files))

    def set_unsaved(self, window: str, files: list[str]) -> None:
        if files:
            self.unsaved_by[window] = files
        else:
            self.unsaved_by.pop(window, None)

    def _tell_active(self) -> None:
        if self.on_active:
            self.on_active()

    def get(self, pid: Any) -> Project | None:
        return self.projects.get(pid) if isinstance(pid, str) else None

    @property
    def active_project(self) -> Project | None:
        return self.get(self.active)

    def _find(self, path: Path) -> Project | None:
        key = os.path.normcase(str(path))
        return next((p for p in self.projects.values() if os.path.normcase(str(p.root)) == key), None)

    def open(self, folder: str | os.PathLike, remember: bool = True) -> Project:
        """폴더를 탭으로 연다 (이미 열려 있으면 그 탭). 연 탭이 선택된 탭이 된다.

        remember: 최근 폴더와 열린 탭 목록을 설정에 기록한다 (시작할 때 되살리는 중에는 끈다).
        원격 모드(D229)는 remote_roots 안만 연다 — 글자로 먼저 본 뒤에 resolve 한다 (remote.allowed).
        """
        if self.mode == 'remote':
            found = remote.allowed(os.fspath(folder), self.remote_roots() + [str(samples_dir())], config_dir())
            if found is None:
                raise PermissionError(t('원격에서 열 수 있는 폴더가 아닙니다: {path} — 집 PC 의 원격 설정 파일에서 remote_roots 에 그 폴더나 상위 폴더를 적으세요',
                                        path=folder))
            path = found
        else:
            path = Path(folder).expanduser().resolve()
        if not path.is_dir():
            raise NotADirectoryError(t('폴더가 아닙니다: {path}', path=path))
        with self._lock:
            project = self._find(path)
            if project is None:
                if len(self.projects) >= MAX_TABS:
                    raise TooManyTabs(t('탭은 {n}개까지 열 수 있습니다. 안 쓰는 탭을 닫고 다시 여세요', n=MAX_TABS))
                pid = secrets.token_hex(4)
                while pid in self.projects:
                    pid = secrets.token_hex(4)
                project = Project(pid, path, self.config)
                project.start()
                self.projects[pid] = project
            self.active = project.id
            self.tabs_seq += 1   # 이미 열린 탭을 고른 것도 — 다른 실행이 넘긴 폴더면 화면이 그 탭으로 가야 한다
        self._tell_active()
        if remember:
            self.config.add_recent(str(path))
            self.remember_tabs()
        return project

    def restore(self, folders: list[str], active: Any = 0) -> None:
        """지난 실행의 탭들을 연다. 없어진 폴더는 건너뛴다. active: 선택돼 있던 탭의 순번."""
        opened: list[Project | None] = []
        for folder in folders[:MAX_TABS]:
            try:
                opened.append(self.open(folder, remember=False) if Path(folder).is_dir() else None)
            except (OSError, NotADirectoryError, TooManyTabs):
                opened.append(None)
        index = active if isinstance(active, int) and not isinstance(active, bool) else 0
        chosen = opened[index] if 0 <= index < len(opened) else None
        if chosen is None:
            chosen = next((p for p in opened if p), None)
        self.active = chosen.id if chosen else None
        if chosen:
            self.config.add_recent(str(chosen.root))   # 켜자마자 쓰는 프로젝트 — 최근에 쓴 차례의 맨 앞 (D223)

    def close_tab(self, pid: str) -> bool:
        """탭을 닫는다 (감시를 멈춘다). 선택된 탭이었으면 그 오른쪽(없으면 왼쪽) 탭이 선택된다."""
        with self._lock:
            project = self.projects.get(pid)
            if project is None:
                return False
            ids = list(self.projects)
            i = ids.index(pid)
            del self.projects[pid]
            picked = None
            if self.active == pid:
                rest = ids[:i] + ids[i + 1:]
                self.active = rest[min(i, len(rest) - 1)] if rest else None
                picked = self.projects.get(self.active) if self.active else None
            self.tabs_seq += 1
        project.stop()
        self.terminals.close_project(pid)   # 그 탭의 셸과 셸에서 띄운 프로그램도
        extension.current.project_closed(pid)   # (D256)
        self.remember_tabs()
        if picked:
            self.config.add_recent(str(picked.root))   # 닫으면 옆 탭으로 간다 — 이어서 쓰는 그 프로젝트가 최근의 맨 앞 (D223)
        if self.on_closed:
            self.on_closed(pid)
        self._tell_active()
        return True

    def move_tab(self, pid: str, to: int) -> bool:
        """탭을 차례의 to 번째(0부터, 끝을 넘으면 끝)로 옮긴다 — 화면에서 끌어 옮길 때 (D163). 다음 실행에도 그 차례로 되살린다."""
        with self._lock:
            if pid not in self.projects:
                return False
            items = list(self.projects.items())
            i = next(k for k, (key, _) in enumerate(items) if key == pid)
            to = max(0, min(to, len(items) - 1))
            if to == i:
                return True
            items.insert(to, items.pop(i))
            self.projects = dict(items)
            self.tabs_seq += 1
        self.remember_tabs()
        return True

    def activate(self, pid: str) -> bool:
        """사람이 탭을 골랐다 — 다음 실행에 되살릴 탭, 그리고 최근에 쓴 프로젝트의 맨 앞 (D223 — 연 때만 적으면
        열어 둔 채 쓰는 프로젝트는 처음 연 자리에 머문다)"""
        project = self.projects.get(pid)
        if project is None:
            return False
        if self.active != pid:
            self.active = pid
            self.remember_tabs()
            self._tell_active()
            self.config.add_recent(str(project.root))
        return True

    def remote_roots(self) -> list[str]:
        """원격 모드에서 열 수 있는 폴더 (D229): 시작 폴더(실행할 때 준 폴더·메인 폴더)를 앞에 — 폴더 열기 입력의 처음 값 — 그리고 설정 remote_roots.
        예제(보기만)는 open 이 더한다"""
        roots = self.config.get('remote_roots')
        return self.remote_extra + [r for r in roots if isinstance(r, str) and r not in self.remote_extra] if isinstance(roots, list) else list(self.remote_extra)

    def notify(self, text: str) -> None:
        """화면에 알린다 (실행 인자나 다른 실행이 넘긴 폴더를 열지 못했을 때 등). 화면은 tabs_seq 가 바뀐 것을 보고 /api/state 를 다시 읽는다."""
        with self._lock:
            last = self.notices[-1]['id'] if self.notices else 0
            self.notices = (self.notices + [{'id': last + 1, 'text': text}])[-5:]
            self.tabs_seq += 1

    def remember_tabs(self) -> None:
        with self._lock:
            roots = [str(p.root) for p in self.projects.values()]
            ids = list(self.projects)
            active = ids.index(self.active) if self.active in ids else 0
        self.config.set_tabs(roots, active)

    def close(self) -> None:
        """앱을 끝낼 때: 모든 감시를 멈춘다 (열린 탭 목록은 다음 실행을 위해 그대로 둔다)."""
        with self._lock:
            projects = list(self.projects.values())
        for project in projects:
            project.stop()
        self.terminals.close_all()
        extension.current.close()

    def info(self) -> dict[str, Any]:
        with self._lock:
            projects = list(self.projects.values())
            active = self.active
            tabs_seq = self.tabs_seq
            notices = list(self.notices)
        return {
            'projects': [p.info() for p in projects],
            'active': active,
            'tabs_seq': tabs_seq,
            'max_tabs': MAX_TABS,
            'mode': self.mode,
            'sep': os.sep,
            'version': __version__,
            'config_error': self.config.load_error,
            'notices': notices,
            # 예제 프로젝트(없으면 None)와 AI 용 작성 안내의 경로 — 시작 화면의 '예제 열기', 설정 창의 요청 글 (D57)
            'samples': str(samples_dir()) if samples_dir().is_dir() else None,
            'writing_guide': str(web_dir() / 'help' / ('writing.en.md' if i18n.language() == 'en' else 'writing.md')),
            'slides_guide': str(web_dir() / 'help' / ('slides.en.md' if i18n.language() == 'en' else 'slides.md')),
            'skills_dir': str(skills_dir()),
            # Claude Code 의 글쓰기용 출력 스타일 (D132 — 설정 창의 요청 글이 이 경로를 준다. 설치는 사용자가 시킬 때 Claude 가)
            'writing_style': str(web_dir() / 'help' / ('research-writing.en.md' if i18n.language() == 'en' else 'research-writing.md')),
            # 글쓰기 스타일 넷 (D161 — 고르기 창과 요청 글이 고른 스타일의 경로를 준다), 새 스타일 만들기 안내
            'writing_styles': aistatus.lectern_styles(web_dir() / 'help', i18n.language() == 'en'),
            'style_guide': str(web_dir() / 'help' / ('new-style.en.md' if i18n.language() == 'en' else 'new-style.md')),
            # 다듬기 점검·내 문체 안내 (D148 — 문서 우클릭과 설정 창의 요청 글이 이 경로를 준다. 고치는 것은 사람이 고를 때 AI 도구가)
            'review_guide': str(web_dir() / 'help' / ('review.en.md' if i18n.language() == 'en' else 'review.md')),
            'voice_guide': str(web_dir() / 'help' / ('voice.en.md' if i18n.language() == 'en' else 'voice.md')),
            # 풀이 안내 (D235 — 물음을 Claude 에 보내는 요청 글이 이 경로를 준다. 풀이를 쓰는 것은 AI 도구가)
            'explain_guide': str(web_dir() / 'help' / ('explain.en.md' if i18n.language() == 'en' else 'explain.md')),
            # 사용설명서 폴더 (D241 — 'AI 에게 사용법 묻기' 요청 글이 이 경로를 준다. 길잡이 스킬이 없어도 설명서를 읽게)
            'manual_dir': str(web_dir() / 'help' / 'manual'),
            'ext_sig': extension.current.signature(),   # 꽂힌 것이 AI 에 함께 넣는 것의 판 (D256 — 새 판 알림)
            # 원격 모드 (D229): 화면이 '원격' 표시·폴더 열기 안내·터미널 안내에 쓴다. 다른 모드면 None
            'remote': {'host': self.config.get('remote_host') or '', 'roots': self.remote_roots(),
                       'terminal': self.config.get('remote_terminal') is True} if self.mode == 'remote' else None,
        }
