"""Lectern 진입점.

    python app.py [폴더]              pywebview 창으로 실행 (기본)
    python app.py --browser [폴더]    개발용: 서버만 띄우고 일반 브라우저로 확인
    python app.py --debug [폴더]      창 + 개발자 도구
    python app.py --remote [폴더]     원격 모드: 창 없이 서버만 (127.0.0.1:8770), Cloudflare Tunnel·Access 너머에서 쓴다 (D229)

지난 실행에 열어 둔 프로젝트 탭들을 되살리고, 폴더를 주면 그 폴더를 탭으로 더해 고른다.
창 모드에서 Lectern 창이 이미 떠 있으면 새 창을 띄우지 않고 그 창에 폴더를 탭으로 넘긴다 (lectern/instance.py).
--browser·--debug·--remote 실행은 따로 뜬다. 원격 모드는 설정 폴더 안의 remote 폴더에 config.json 을 따로 쓴다.
"""
from __future__ import annotations

import argparse
import logging
import os
import secrets
import sys
import threading
from typing import Any
from urllib.parse import urlencode

from lectern import __version__, extension, instance, remote, terminal
from lectern.config import DEFAULTS, Config
from lectern.i18n import t
from lectern.paths import config_dir, resource_dir
from lectern.server import create_app
from lectern.state import AppState, TooManyTabs


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog='Lectern', description='Lectern: 프로젝트 문서(Markdown·HTML)를 한눈에 보는 로컬 뷰어')   # i18n-ok (개발용 명령줄)
    parser.add_argument('folder', nargs='?', help='열 프로젝트 폴더')   # i18n-ok
    parser.add_argument('--browser', action='store_true', help='창 없이 서버만 실행 (개발용)')   # i18n-ok
    parser.add_argument('--remote', action='store_true', help='원격 모드: 창 없이 서버만, Cloudflare Tunnel·Access 너머에서 (D229)')   # i18n-ok
    parser.add_argument('--port', type=int, default=0, help='서버 포트 (기본: 자동, --browser 기본 8765, --remote 기본 8770)')   # i18n-ok
    parser.add_argument('--debug', action='store_true', help='개발자 도구 사용')   # i18n-ok
    parser.add_argument('--manual', metavar='쪽', help='사용설명서의 그 쪽을 설명서 창에 띄운다 — 7.6 · 7.6#절 (D241, 길잡이 스킬이 쓴다)')   # i18n-ok
    parser.add_argument('--version', action='version', version=__version__)
    return parser.parse_args(argv)


def setup_logging(quiet: bool) -> None:
    if quiet:
        logging.getLogger('waitress').setLevel(logging.ERROR)


def open_initial(state: AppState, folder: str | None) -> None:
    """지난 실행의 탭들을 되살리고(없어진 폴더는 건너뜀), 폴더 인자가 있으면 그 폴더를 탭으로 더해 고른다."""
    tabs = state.config.get('tabs') or []
    if not tabs and state.config.get('last_folder'):
        tabs = [state.config.get('last_folder')]   # 탭이 생기기 전(v0.6 이하)의 설정
    state.restore(tabs, state.config.get('active_tab'))
    if folder:
        open_folder(state, folder)


def remote_start(state: AppState, folder: str | None) -> str | None:
    """원격 모드의 시작 폴더 (D229): 실행할 때 준 폴더, 없으면 설정 remote_home(메인 폴더). 둘 다 remote_roots 밖이어도
    열 수 있게 한다 (그 안의 폴더도 — state.remote_extra). 없는 폴더면 open_folder 가 화면에 알린다 (만들지 않는다 — 원칙 1)"""
    home = state.config.get('remote_home')
    given = [f for f in (folder, home if isinstance(home, str) else None) if f and f.strip()]
    state.remote_extra = list(dict.fromkeys(os.path.abspath(os.path.expanduser(f.strip())) for f in given))
    return state.remote_extra[0] if state.remote_extra else None


def open_folder(state: AppState, folder: str) -> None:
    """실행 인자로 받은 폴더를 탭으로 연다. 열지 못하면 창에 알린다 (창 모드에서는 콘솔이 보이지 않는다)."""
    try:
        state.open(folder)
    except (OSError, NotADirectoryError, TooManyTabs) as exc:
        print(t('폴더를 열 수 없습니다: {error}', error=exc), file=sys.stderr)
        state.notify(t('폴더를 열 수 없습니다: {error}', error=exc))


HTTP_THREADS = 32                    # 터미널의 긴 폴링이 자리를 오래 쓰고, 시작할 때 요청이 몰린다
MEMORY_BUFFER = 64 * 1024 * 1024     # waitress 는 이보다 큰 요청·응답을 임시 파일에 쓴다 — 문서 내용이 디스크에 남지 않게


class HttpServer:
    """로컬 서버 (D82). 연결을 재사용한다 — 응답마다 닫는 Werkzeug 개발 서버는 닫힌 연결이 쌓여 시작 파일을 받지 못하는 일이 있었다"""

    def __init__(self, app: Any, port: int) -> None:
        from waitress.server import create_server

        self._server = create_server(app, host='127.0.0.1', port=port, threads=HTTP_THREADS, ident='Lectern',
                                     inbuf_overflow=MEMORY_BUFFER, outbuf_overflow=MEMORY_BUFFER)
        self.server_port = self._server.effective_port

    def serve_forever(self) -> None:
        self._server.run()
        self._server.task_dispatcher.shutdown(timeout=1)   # 긴 폴링이 남아 있어도 기다리지 않는다 (일꾼 스레드는 daemon)

    def shutdown(self) -> None:
        """연결을 모두 닫아 serve_forever 를 끝낸다. waitress 에는 정지 API 가 없고 이벤트 루프는 한 스레드라, 밖에서 닫으면 루프가 닫힌 소켓을 건드린다 — 루프 안에서 닫는다"""
        server = self._server

        def close_all() -> None:
            for channel in list(server._map.values()):
                channel.close()

        server.trigger.pull_trigger(close_all)


def make_http_server(state: AppState, port: int) -> HttpServer:
    """창 모드와 브라우저 모드가 함께 쓰는 서버. 127.0.0.1 에만 바인딩한다."""
    return HttpServer(create_app(state), port)


def run_browser(state: AppState, port: int) -> None:
    server = make_http_server(state, port or 8765)
    # 출력을 파일·NUL로 돌리면 stdout 은 cp949 라 '—' 같은 글자에서 죽는다 (tools/ui_smoke.py 가 그렇게 띄운다)
    print(f'Lectern (브라우저 모드): http://127.0.0.1:{server.server_port}/  (종료: Ctrl+C)')   # i18n-ok
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def run_remote(state: AppState, port: int) -> None:
    """원격 모드 (D229): 창 없이 서버만 127.0.0.1 에. 바깥과 잇는 것은 사용자가 설치한 cloudflared 다 (Lectern 은 바깥에 요청하지 않는다).
    설정이 비어 있어도 뜬다 — 요청마다 무엇을 적으라는 403 이 나가고, 그것이 사용자가 보는 안내다 (창이 없어 콘솔을 볼 수 없다)"""
    server = make_http_server(state, port or remote.DEFAULT_PORT)
    print(f'Lectern (원격 모드): http://127.0.0.1:{server.server_port}/  설정: {state.config.path}')   # i18n-ok
    for key in ('remote_host', 'remote_users', 'remote_roots'):
        if not state.config.get(key):
            print(f'  {key} 가 비었습니다 — 설정 파일에 적으세요', file=sys.stderr)   # i18n-ok
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


DEFAULT_WINDOW = (DEFAULTS['window']['width'], DEFAULTS['window']['height'])
MIN_WINDOW = (720, 480)
SOLO_WIDTH = 1000   # 독립창의 폭 (D95)


def window_size(saved: Any) -> tuple[int, int]:
    """설정의 창 크기. 손으로 고쳐 형식이 틀렸으면 기본값, 최소 크기보다 작으면 최소 크기."""
    try:
        width, height = int(saved['width']), int(saved['height'])
    except (TypeError, KeyError, ValueError):
        return DEFAULT_WINDOW
    return max(width, MIN_WINDOW[0]), max(height, MIN_WINDOW[1])


def confirm_discard(paths: list[str]) -> bool:
    """창을 닫을 때 저장하지 않은 편집을 버릴지 묻는다 (예 = 닫음). pywebview 는 closing 처리기를 창의 스레드에서 바로 부르므로
    (Event(…, True)) 그 스레드의 창들을 막는 Windows 메시지 상자(MB_TASKMODAL)를 띄운다"""
    if sys.platform != 'win32':
        return True
    import ctypes

    files = '\n'.join(f'  {p}' for p in paths[:8]) + ('\n  …' if len(paths) > 8 else '')
    text = t('저장하지 않은 편집이 있습니다:\n{files}\n\n닫으면 이 내용은 사라집니다. 닫을까요?', files=files)
    MB_YESNO, MB_ICONWARNING, MB_DEFBUTTON2, MB_TASKMODAL, MB_SETFOREGROUND, IDYES = 0x4, 0x30, 0x100, 0x2000, 0x10000, 6
    flags = MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2 | MB_TASKMODAL | MB_SETFOREGROUND
    return ctypes.windll.user32.MessageBoxW(None, text, extension.current.title, flags) == IDYES


def run_window(state: AppState, port: int, debug: bool, receiver: instance.Receiver | None = None) -> None:
    import webview

    from lectern.native import NativeApi
    from lectern.windows import SoloWindows

    state.token = getattr(webview, 'token', None)
    server = make_http_server(state, port)
    threading.Thread(target=server.serve_forever, name='lectern-http', daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}/'
    state.base_url = url   # 지면 틀의 PDF 를 찍는 숨은 창이 미리보기 html 을 연다 (D145 — native.layout_pdf)

    width, height = window_size(state.config.get('window'))

    def create_solo(query: str, wid: str) -> Any:
        """독립창 하나 (D95). 메인 창보다 좁게 — 나란히 놓기 좋게"""
        solo_api = NativeApi(state, solos)
        solo = webview.create_window(
            extension.current.title, url + query, js_api=solo_api,
            width=min(width, SOLO_WIDTH), height=height,
            min_size=MIN_WINDOW, text_select=True, zoomable=True,
        )
        solo_api._window = solo

        def on_solo_closing() -> bool | None:
            files = state.unsaved_by.get(wid)
            if files and not solos.quitting and not confirm_discard(files):
                return False
            return None

        solo.events.closing += on_solo_closing
        solo.events.closed += lambda: solos.forget(wid)
        return solo

    solos = SoloWindows(state, create_solo, confirm_discard)
    api = NativeApi(state, solos)
    window = webview.create_window(
        extension.current.title, url, js_api=api,
        width=width, height=height,
        min_size=MIN_WINDOW,
        text_select=True,   # 본문 선택·복사
        zoomable=True,      # Ctrl+휠 확대
    )
    api._window = window
    solos._main = window
    state.on_active = solos.wake
    state.on_closed = solos.project_closed
    state.may_close = solos.may_close
    solos.start()

    # 최소화·최대화한 채로 닫으면 그때 크기를 저장하지 않는다 (다음 실행 때 아주 작거나 화면만 한 일반 창이 되지 않도록)
    shown = {'state': 'normal'}
    window.events.minimized += lambda: shown.update(state='minimized')
    window.events.maximized += lambda: shown.update(state='maximized')
    window.events.restored += lambda: shown.update(state='normal')

    def on_closing() -> bool | None:
        # 편집 모드에서 저장하지 않은 것이 있으면 묻는다 (D54). 아니오면 닫지 않는다
        if state.unsaved and not confirm_discard(state.unsaved):
            return False
        solos.quitting = True   # 독립창의 것까지 물었다
        if shown['state'] != 'normal':
            return None
        try:
            state.config.set_window(window.width, window.height)
        except Exception:  # 창 크기 저장 실패는 무시
            pass
        return None

    window.events.closing += on_closing
    window.events.closed += solos.close_all   # 남은 창이 있으면 프로그램이 끝나지 않는다

    def show_manual(at: str) -> None:
        """사용설명서의 그 쪽을 설명서 창에 (D241 — 다른 실행이 --manual 로 넘긴 것). 설명서 창이 있으면 그 창이 그 쪽으로 옮겨 간다.
        설명서를 덮어 보는 설정(ref_windows off)이거나 연 프로젝트가 없으면 메인 창이 받아 연다 (화면 help.js 의 openManualAt)"""
        pid = state.active
        if pid and state.config.get('ref_windows') != 'off':
            query = '?' + urlencode({'solo': pid, 'w': secrets.token_hex(8), 'type': 'doc', 'path': '', 'help': '1', 'hash': '#' + at})
            if solos.open(query):
                return
        state.board.send('', {'type': 'manual', 'at': at})
        bring_forward(None)

    def bring_forward(folder: str | None) -> None:
        """다음 실행(탐색기 우클릭 등)이 넘긴 폴더를 탭으로 열고 창을 앞으로. 화면은 tabs_seq 로 새 탭을 알아챈다."""
        if folder:
            open_folder(state, folder)
        if shown['state'] == 'minimized':
            window.restore()
        window.show()

    solos.bring_main = lambda: bring_forward(None)
    state.on_send = solos.front
    if receiver:
        receiver.start(bring_forward, show_manual)
    try:
        webview.start(debug=debug)
    finally:
        server.shutdown()


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    setup_logging(quiet=not (args.browser or args.debug))
    # 원격 모드 (D229)는 설정 파일을 따로 — 창으로 쓰는 Lectern 의 탭·위치와 섞이지 않게. 내 스타일 등 설정 폴더의 다른 것은 같이 쓴다
    config = Config(config_dir() / 'remote' / 'config.json') if args.remote else Config()
    # 창은 하나, 프로젝트는 탭 (D34): Lectern 창이 이미 떠 있으면 폴더를 그 창에 넘기고 끝낸다.
    # 폴더는 이 실행의 현재 폴더 기준이라(run.bat .) 넘기기 전에 절대경로로 바꾼다
    receiver = None
    if args.manual and os.environ.get('LECTERN_MODE') == 'remote':
        # 원격 모드의 터미널에서 부른 것 (길잡이 스킬 — D241): 사람은 다른 기기에 있다 — 집 PC 에 창을 띄우지 않는다.
        # 원격 모드의 서버는 창이 아니라 넘길 곳도 없다 (instance 는 창 모드만). 설명서는 터미널의 링크로
        print(t('원격 모드의 터미널입니다 — 이 PC 에 설명서 창을 띄우지 않습니다. 링크로 여세요: lectern:{at}', at=args.manual), file=sys.stderr)
        return
    if not (args.browser or args.debug or args.remote):
        pipe = instance.pipe_name(config.path.parent)
        manual = args.manual if args.manual and instance.MANUAL_AT.fullmatch(args.manual) else None
        if instance.forward(pipe, os.path.abspath(os.path.expanduser(args.folder)) if args.folder else None, manual):
            return
        receiver = instance.listen(pipe)
    if config.load_error:
        print(config.load_error, file=sys.stderr)
    state = AppState(config, mode='remote' if args.remote else 'browser' if args.browser else 'app')
    if args.remote:
        state.token = secrets.token_urlsafe(24)   # /api 토큰 — 페이지에 실어 준다 (Access 를 거친 페이지만 받는다)
    open_initial(state, remote_start(state, args.folder) if args.remote else args.folder)
    # 셸에 Lectern 을 알린다 (D241 — 터미널의 AI 도구가 설명서를 찾고 띄우는 길. 원격이면 띄우지 않고 링크만)
    terminal.EXTRA_ENV.update(LECTERN_DIR=str(resource_dir()), LECTERN_MODE=state.mode,
                              **({'LECTERN_EXE': sys.executable} if getattr(sys, 'frozen', False) else {}), **extension.current.terminal_env())
    if extension.current.path_dirs():   # 꽂힌 것이 함께 든 명령 (D256)
        terminal.EXTRA_ENV['PATH'] = os.pathsep.join([*extension.current.path_dirs(), os.environ.get('PATH', '')])
    if args.manual and instance.MANUAL_AT.fullmatch(args.manual) and not (args.browser or args.remote):
        state.board.send('', {'type': 'manual', 'at': args.manual})   # 꺼져 있던 Lectern — 메인 창이 뜨면 받아 연다
    # 폴더 인자(run.bat . 등 현재 폴더 기준)를 푼 뒤에는 앱 폴더로 옮긴다. 현재 폴더가 열린 프로젝트면
    # Windows 가 프로그램을 찾을 때 그 안의 파일(code.cmd 등)을 먼저 잡을 수 있다 (osutil.find_editor 참고)
    os.chdir(resource_dir())
    try:
        if args.remote:
            run_remote(state, args.port)
        elif args.browser:
            run_browser(state, args.port)
        else:
            run_window(state, args.port, args.debug, receiver)
    finally:
        state.close()


if __name__ == '__main__':
    main()
