"""로컬 HTTP 서버 (127.0.0.1 전용).

- /              index.html (모드 정보 주입)
- /static/...    web/ 정적 파일 (앱 UI, vendor 라이브러리, 테마)
- /api/...       JSON API — pywebview 모드에서는 X-Token 헤더 검사. 프로젝트(탭)를 다루는 요청은 p=<프로젝트 id>
- /doc/<id>/<경로> 그 프로젝트 안의 파일 (md 원문, 이미지 등). 숨김·프로젝트 밖·모르는 id 는 404

API 명세는 docs/ARCHITECTURE.md 에 있다. 바꾸면 문서도 함께 고친다.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import posixpath
import re
from pathlib import Path
from typing import Any

from flask import Flask, Response, abort, jsonify, request, send_file

from . import __version__, activity, aistatus, checked, claims, clips, numcheck, docxexport, equion, rawfiles, editing, fileclip, htmlexport, i18n, layouts, mdstyles, mydiagrams, notes, osutil, practice, pptxexport, remote, research, sheet, slidetemplates, styles, terminal
from .config import MAX_DOC_TABS, is_number
from .docinfo import doc_info, read_text
from .marks import EXPLAIN_NAMES, MARKS_READ, explain_name, mark_solved, marks_of, solutions_of
from .i18n import t
from .paths import config_dir, gone_local, skills_dir, web_dir
from .scanner import DEFAULT_EXCLUDE_DIRS, MAX_DIR_ENTRIES, MAX_HIDDEN, MAX_OTHER_FILES, list_all, list_folders, doc_kind, in_excluded, is_code, iter_files, list_dir, resolve_inside, scan_hidden
from .search import MAX_QUERY, search
from .state import AppState, Project, TooManyTabs

RECENT_FILES = 50   # 최근 변경에 싣는 코드·자료 파일 수 (/api/others/recent)

RECENT_IN_OVERVIEW = 6
ALLOWED_HOSTS = frozenset({'127.0.0.1', 'localhost'})

# 형식이 틀리면 브라우저가 거부하는 파일들. Windows에서 mimetypes 는 레지스트리 값을 기본값보다 우선하는데,
# 레지스트리에 .js·.css 가 text/plain 으로 잡힌 PC가 있다. 그러면 모듈 스크립트·스타일이 거부되어 화면이 빈다.
FIXED_TYPES = {
    '.js': 'text/javascript',
    '.mjs': 'text/javascript',
    '.css': 'text/css',
    '.svg': 'image/svg+xml',   # <img> 의 SVG 는 이 형식이어야 그려진다 (/doc/* 의 그림)
    '.woff2': 'font/woff2',
    '.wasm': 'application/wasm',   # pdf.js 의 그림 디코더 (D201)
    '.bcmap': 'application/octet-stream',
    '.pfb': 'application/octet-stream',
}

# 원격 모드의 웹 앱 매니페스트 (D230): 브라우저의 '앱 설치'·'홈 화면에 추가' 가 이름·아이콘·창 모양을 읽는다.
# Cloudflare Access 뒤에서는 로그인 쿠키와 함께 받아야 한다 (use-credentials — 없으면 Access 가 로그인 쪽으로 돌린다)
MANIFEST_LINK = '<link rel="manifest" href="/static/manifest.json" crossorigin="use-credentials">'


def content_security_policy(external_images: bool) -> str:
    """앱 페이지(/)의 CSP. 문서 HTML은 앱과 같은 출처에서 그려지므로, 정화(doc.js)를 빠져나간 경로의 요청도 브라우저가 막게 한다.

    스타일은 앱 자신의 파일과 인라인만 (KaTeX·Mermaid·xterm 은 인라인 스타일을 쓴다) — 내 스타일(D53)이 숨겨서라도 인터넷의 css 를
    @import 하지 못하게. 스크립트는 앱 자신의 파일만 (D14 → D38).
    """
    img = "'self' data: blob:" + (' http: https:' if external_images else '')
    return '; '.join((
        # 스크립트는 앱 자신의 파일만 (문서에 끼어든 인라인 스크립트·이벤트 속성을 브라우저가 막는다 — 터미널이 생겨 한 단계 올림, D38).
        # pywebview 가 결과를 돌려줄 때 eval 을 쓸 수 있어 'unsafe-eval' 은 둔다 (D14). pywebview 가 넣는 스크립트는 페이지 CSP 를 받지 않는다
        "script-src 'self' 'unsafe-eval'",
        f'img-src {img}',
        "style-src 'self' 'unsafe-inline'",
        "media-src 'self'",
        "font-src 'self' data:",
        "connect-src 'self'",
        "object-src 'none'",
        "frame-src 'self'",          # html 문서를 iframe 으로 보인다 (D27)
        "base-uri 'none'",
        "form-action 'none'",
    ))


def html_doc_policy(external_images: bool) -> str:
    """문서로 보는 html(/doc/*.html)의 CSP. 스크립트·연결·폼·하위 프레임은 막고, 문서 안의 스타일과 프로젝트 안의 그림만 허용한다.

    allow-same-origin 이 있어야 앱이 iframe 안을 읽어 목차·찾기·링크를 다룰 수 있다. allow-scripts 가 없으므로
    문서 자신의 스크립트는 돌지 않는다 (D27). 인터넷 그림은 md 와 같은 설정 external_images 를 따른다.
    """
    img = "'self' data:" + (' http: https:' if external_images else '')
    return '; '.join((
        'sandbox allow-same-origin allow-modals',   # allow-modals: 앱이 문서를 인쇄하려고 (스크립트는 여전히 없음)
        "default-src 'none'",
        f'img-src {img}',
        "style-src 'self' 'unsafe-inline'",
        "font-src 'self' data:",
        "media-src 'self'",
        "base-uri 'self'",
        "form-action 'none'",
    ))


def create_app(state: AppState) -> Flask:
    for ext, mime in FIXED_TYPES.items():
        mimetypes.add_type(mime, ext)   # 레지스트리를 읽은 뒤에 덮어쓴다 (add_type 이 먼저 init 한다)
    web = web_dir()
    app = Flask(__name__, static_folder=str(web), static_url_path='/static')
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    def project_of(pid: Any) -> Project:
        project = state.get(pid)
        if project is None:
            abort(404, description=t('열려 있지 않은 프로젝트입니다. 탭이 닫혔을 수 있습니다'))
        return project

    def arg_project() -> Project:
        """GET 요청의 ?p=<프로젝트 id>"""
        return project_of(request.args.get('p'))

    def body() -> dict[str, Any]:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400)
        return data

    def path_from_body(hidden_ok: bool = False) -> Path:
        data = body()
        root = project_of(data.get('p')).root
        rel = data.get('path')
        if not isinstance(rel, str):
            abort(400)
        target = resolve_inside(root, rel, hidden_ok=hidden_ok)
        if target is None or not editing.present(target):   # 저장하며 바꿔 끼우는 순간이면 잠깐 기다린다
            abort(404)
        return target

    def public_host() -> str:
        """원격 모드의 공개 주소 이름 (설정 remote_host — D229). 다른 모드면 빈 글"""
        name = state.config.get('remote_host') if state.mode == 'remote' else ''
        return name.strip().lower() if isinstance(name, str) else ''

    def origin_ok(origin: str) -> bool:
        """요청을 보낸 페이지가 Lectern 자신인지 — 같은 주소, 원격 모드면 https://공개 이름도 (터널은 http 로 넘긴다)"""
        return origin == f'{request.scheme}://{request.host}' or (bool(public_host()) and origin == f'https://{public_host()}')

    def remote_check(host: str) -> None:
        """원격 모드 (D229 — lectern/remote.py): Cloudflare Access 를 거친 요청, 허락한 이메일, POST 는 Lectern 페이지에서 보낸 것만.
        토큰의 서명은 cloudflared 가 본다 — 여기는 Access 를 빼먹은 설정을 막는 두 번째 띠다"""
        if host not in ALLOWED_HOSTS and host != public_host():
            abort(403, description=t('이 주소로는 받지 않습니다 — 집 PC 의 원격 설정 파일에서 remote_host 를 확인하세요'))
        email = remote.email_of(request.headers.get(remote.HEADER))
        if email is None:
            abort(403, description=t('Cloudflare Access 로그인을 거친 요청만 받습니다 (원격 모드)'))
        if email not in remote.users(state.config.get('remote_users')):
            abort(403, description=t('이 이메일로는 들어올 수 없습니다 — 집 PC 의 원격 설정 파일 remote_users 에 적은 이메일만 들어옵니다'))
        if request.method == 'POST' and not origin_ok(request.headers.get('Origin') or ''):
            abort(403, description=t('Lectern 화면에서 보낸 요청만 받습니다'))

    def pc_only() -> None:
        """집 PC 의 화면·클립보드·개인 폴더(홈)에 닿는 일 — 원격 모드에서는 하지 않는다 (D229)"""
        if state.mode == 'remote':
            abort(403, description=t('원격 모드에서는 하지 않는 일입니다 — 집 PC 의 화면·클립보드·개인 폴더에 닿습니다'))

    @app.before_request
    def check_request() -> Any:
        host = request.host.rsplit(':', 1)[0].lower()
        if state.mode == 'remote':
            remote_check(host)
        elif host not in ALLOWED_HOSTS:   # DNS 리바인딩 방지: 다른 도메인 이름으로 들어온 요청은 거부
            abort(403)
        if state.token and request.path.startswith('/api/'):
            if request.headers.get('X-Token') != state.token:
                if state.mode == 'remote' and request.headers.get('X-Token'):   # 원격 모드 (D229): 집 PC 의 Lectern 이 다시 떠서 페이지의 토큰이 지난 것 — 화면이 F5 를 알린다
                    return jsonify(error=t('집 PC 의 Lectern 이 다시 시작됐습니다 — F5 를 누르면 다시 불러옵니다'), code='restarted'), 403
                abort(403)
        # POST 는 JSON 본문만: 다른 사이트의 폼·단순 요청은 사전 확인(preflight) 없이 올 수 있다 (토큰이 없는 브라우저 모드)
        if request.method == 'POST' and request.path.startswith('/api/') and not request.is_json:
            abort(415, description=t('JSON 본문만 받습니다'))

    @app.after_request
    def common_headers(resp: Response) -> Response:
        if request.path.startswith(('/api/', '/doc/', '/userstyle/')) or request.path == '/':
            resp.headers['Cache-Control'] = 'no-cache'
        if request.path.startswith('/doc/'):
            # 프로젝트 안의 html·svg 를 주소로 직접 열어도 앱과 같은 출처에서 스크립트가 돌지 않게 한다 (D20).
            # 문서로 보는 html 은 doc() 가 따로 정한다 (html_doc_policy)
            resp.headers.setdefault('Content-Security-Policy', 'sandbox')
            resp.headers['X-Content-Type-Options'] = 'nosniff'
            # html 문서 속 인터넷 그림이 앱 주소(Referer)를 보내지 않게 (md 그림은 img 마다 no-referrer, D19)
            resp.headers['Referrer-Policy'] = 'no-referrer'
        return resp

    @app.get('/pdf-preview/<token>.pdf')
    def pdf_preview(token: str) -> Response:
        """'PDF·인쇄' 창의 미리보기 PDF (D134 — 창의 js_api pdf_preview 가 메모리에 둔 것). 토큰이 비밀이다 — iframe 은
        X-Token 머리를 보낼 수 없어 /api 밖에 둔다. 디스크의 파일은 내주지 않는다"""
        from . import pdfexport

        data = pdfexport.preview_bytes(token)
        if data is None:
            abort(404)
        resp = Response(data, content_type='application/pdf')
        resp.headers['Cache-Control'] = 'no-store'
        resp.headers['Content-Disposition'] = 'inline; filename="preview.pdf"'
        resp.headers['X-Content-Type-Options'] = 'nosniff'
        resp.headers['Referrer-Policy'] = 'no-referrer'
        return resp

    @app.post('/api/export/keep')
    def api_export_keep() -> Any:
        """내보내기 창의 'html 로 저장' (D144): 화면이 지은 html 한 파일을 메모리에 두고 토큰을 준다 — 미리보기와 저장이 같은 바이트를 쓴다.
        디스크에는 쓰지 않는다 (저장은 창의 저장 대화상자 — native.save_export)"""
        from . import pdfexport

        data = body()
        try:
            token = pdfexport.keep_html(data.get('text'))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        return jsonify(token=token, size=len(pdfexport.preview_bytes(token, 'html') or b''))

    @app.post('/api/export/docx')
    def api_export_docx() -> Any:
        """{p, path, style} — 내보내기 창의 Word (D146): 스킬의 build_docx 로 docx 를 만들어 메모리에 두고 토큰을 준다.
        디스크에는 쓰지 않는다 (저장은 창의 저장 대화상자 — native.save_export). 보기만 하는 프로젝트의 문서도 된다"""
        from . import pdfexport

        target = path_from_body()
        if target.suffix.lower() != '.md':
            abort(404)
        try:
            data, report = docxexport.build(target, body().get('style') or '')
        except docxexport.ExportError as exc:
            return jsonify(error=exc.message), exc.status
        return jsonify(token=pdfexport.keep_preview(data, 'docx'), size=len(data), **report)

    @app.get('/export-file/<token>.docx')
    def export_file_docx(token: str) -> Response:
        """브라우저 개발 모드의 'Word로 저장…' — 메모리의 docx 를 내려받기로. 토큰이 비밀이다 (<a download> 는 X-Token 을 보낼 수 없다)"""
        from . import pdfexport

        data = pdfexport.preview_bytes(token, 'docx')
        if data is None:
            abort(404)
        resp = Response(data, content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
        resp.headers['Cache-Control'] = 'no-store'
        resp.headers['Content-Disposition'] = 'attachment'   # 이름은 화면의 <a download> 가 준다 (머리의 이름이 그것을 이긴다)
        resp.headers['X-Content-Type-Options'] = 'nosniff'
        return resp

    @app.get('/api/docx-styles')
    def api_docx_styles() -> Any:
        """Word 양식: Lectern 양식 18가지(D147 — builtin)와 보관소(D146 — 설정 폴더의 docx-styles)의 양식, 그 폴더 경로"""
        return jsonify(styles=docxexport.list_styles(), builtin=docxexport.list_builtin(), dir=str(docxexport.styles_dir()))

    @app.post('/api/docx-styles/folder')
    def api_docx_styles_folder() -> Any:
        """Word 양식 보관소를 탐색기로 연다 (없으면 만든다 — 빈 폴더 하나)"""
        return open_folder(docxexport.styles_dir())

    @app.get('/export-preview/<token>.html')
    def export_preview(token: str) -> Response:
        """내보내기 창의 html 미리보기 (D144 — /api/export/keep 이 메모리에 둔 것). 토큰이 비밀이다 (iframe 은 X-Token 을 보낼 수 없다).
        스크립트가 없는 파일이지만 sandbox 로 한 번 더 막는다 — 미리보기 안에서는 무엇도 돌지 않고 앱의 출처도 쓰지 못한다"""
        from . import pdfexport

        data = pdfexport.preview_bytes(token, 'html')
        if data is None:
            abort(404)
        resp = Response(data, content_type='text/html; charset=utf-8')
        imgs = 'data: https: http:' if state.config.get('external_images') is not False else 'data:'
        resp.headers['Content-Security-Policy'] = f"sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src {imgs}; font-src data:"
        resp.headers['Cache-Control'] = 'no-store'
        resp.headers['X-Content-Type-Options'] = 'nosniff'
        resp.headers['Referrer-Policy'] = 'no-referrer'
        return resp

    @app.get('/')
    def index() -> Response:
        html = (web / 'index.html').read_text(encoding='utf-8')
        html = html.replace('{{MODE}}', state.mode).replace('{{VERSION}}', __version__).replace('{{TERM}}', state.term_secret)
        html = html.replace('{{TOKEN}}', state.token if state.mode == 'remote' and state.token else '')   # 원격 모드의 /api 토큰 (D229 — Access 를 거친 페이지만 받는다)
        html = html.replace('{{LANG}}', i18n.language())   # 화면 언어 (설정 language, D46) — web/js/i18n.js 가 읽는다
        html = html.replace('{{MANIFEST}}', MANIFEST_LINK if state.mode == 'remote' else '')   # 앱 설치는 원격 모드만 (D230)
        state.set_unsaved(request.args.get('w', ''), [])   # 화면을 다시 불러왔다 — 편집 상자도 없다 (D54, 창을 닫을 때 묻는 목록)
        resp = Response(html, content_type='text/html; charset=utf-8')
        resp.headers['Content-Security-Policy'] = content_security_policy(state.config.get('external_images') is not False)
        resp.headers['Referrer-Policy'] = 'no-referrer'
        return resp

    @app.get('/api/state')
    def api_state() -> Any:
        return jsonify(state.info())

    @app.post('/api/open')
    def api_open() -> Any:
        """폴더를 탭으로 연다 (이미 열려 있으면 그 탭). 연 탭이 선택된다. 돌려주는 것은 /api/state 와 같고 opened 가 그 탭의 id."""
        folder = body().get('path')
        if not isinstance(folder, str) or not folder.strip():
            abort(400)
        try:
            project = state.open(folder.strip().strip('"'))
        except (OSError, NotADirectoryError, TooManyTabs) as exc:
            return jsonify(error=str(exc)), 400
        return jsonify(state.info() | {'opened': project.id})

    @app.post('/api/close')
    def api_close() -> Any:
        """탭을 닫는다 (그 폴더의 감시를 멈춘다). 이미 닫혔으면 그대로. /api/state 와 같은 것을 돌려준다."""
        pid = body().get('p')
        if not isinstance(pid, str):
            abort(400)
        if state.may_close and not state.may_close(pid):
            abort(409, description=t('독립창의 저장하지 않은 편집을 두기로 해서 닫지 않았습니다'))
        state.close_tab(pid)
        return jsonify(state.info())

    @app.post('/api/tab-move')
    def api_tab_move() -> Any:
        """프로젝트 탭을 끌어 옮긴다 (D163): p 를 to 번째(0부터)로. /api/state 와 같은 것을 돌려준다 — 화면은 그 차례로 맞춘다."""
        data = body()
        to = data.get('to')
        if not isinstance(to, int) or isinstance(to, bool):
            abort(400)
        project = project_of(data.get('p'))
        state.move_tab(project.id, to)
        return jsonify(state.info())

    @app.post('/api/activate')
    def api_activate() -> Any:
        """선택된 탭을 알린다 (다음 실행에 되살리고, 폴더 대화상자가 그 폴더에서 시작)."""
        project = project_of(body().get('p'))
        state.activate(project.id)
        return jsonify(ok=True)

    @app.get('/api/recent')
    def api_recent() -> Any:
        """최근에 쓴 프로젝트 폴더 (D223 — 최신순, 탭 막대의 ∨·시작 화면). 이 PC 의 드라이브에서 없어진 폴더는 뺀다 (설정에는 남는다)"""
        roots = state.remote_roots() if state.mode == 'remote' else None   # 원격 모드 (D229) — 열 수 있는 것만
        return jsonify(recent=[f for f in state.config.get('recent') or [] if isinstance(f, str) and not gone_local(f)
                               and (roots is None or remote.listed(f, roots))])

    def remote_exclude() -> frozenset[str]:
        extra = state.config.get('exclude_dirs')
        return DEFAULT_EXCLUDE_DIRS | frozenset(str(x).lower() for x in extra if isinstance(x, str)) if isinstance(extra, list) else DEFAULT_EXCLUDE_DIRS

    @app.get('/api/remote/folders')
    def api_remote_folders() -> Any:
        """?path= — 원격 모드의 폴더 열기 창 (D234): 그 폴더 바로 아래의 폴더. 열 수 있는 곳(remote_roots·메인 폴더) 안만, 트리처럼
        숨김·링크·제외 폴더는 빼고. path 가 비면 열 수 있는 곳들. 이미 탭으로 연 폴더는 open. 창에서는 Windows 의 폴더 대화상자를 쓴다"""
        if state.mode != 'remote':
            abort(404)
        folder = request.args.get('path', '')
        try:
            found = remote.browse(folder, state.remote_roots(), config_dir(), remote_exclude())
        except NotADirectoryError:
            return jsonify(error=t('폴더가 없습니다: {path}', path=folder)), 404
        except OSError as exc:
            return jsonify(error=t('폴더를 읽지 못했습니다: {error}', error=exc.strerror or str(exc))), 400
        if found is None:
            return jsonify(error=t('원격에서 열 수 있는 폴더가 아닙니다: {path} — 집 PC 의 원격 설정 파일에서 remote_roots 에 그 폴더나 상위 폴더를 적으세요',
                                   path=folder)), 403
        opened = {os.path.normcase(p.root) for p in state.projects.values()}
        for d in found['dirs']:
            d['open'] = os.path.normcase(d['path']) in opened
        return jsonify(found)

    @app.post('/api/remote/folders/new')
    def api_remote_folders_new() -> Any:
        """{parent, name} — 원격 모드의 폴더 열기 창 (D234): 열 수 있는 곳 안의 폴더 parent 에 사용자가 이름을 정한 폴더 하나.
        덮어쓰지 않는다 (editing.folder_in — D114 와 같은 이름 검사). 돌려주는 것은 만든 폴더의 전체 경로"""
        if state.mode != 'remote':
            abort(404)
        data = body()
        parent, name = data.get('parent'), data.get('name')
        if not isinstance(parent, str) or not parent.strip() or not isinstance(name, str):
            abort(400)
        base = remote.allowed(parent.strip(), state.remote_roots(), config_dir())
        if base is None:
            return jsonify(error=t('원격에서 열 수 있는 폴더가 아닙니다: {path} — 집 PC 의 원격 설정 파일에서 remote_roots 에 그 폴더나 상위 폴더를 적으세요',
                                   path=parent)), 403
        if not base.is_dir():
            return jsonify(error=t('폴더가 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다')), 404
        try:
            return jsonify(path=str(editing.folder_in(base, name, remote_exclude())))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.get('/api/tree')
    def api_tree() -> Any:
        project = arg_project()
        if request.args.get('quick') == '1':   # 처음 그릴 때 (D140): 기억한 제목만으로 바로 — pending 은 제목을 아직 모르는 문서 수
            tree, pending = project.scan_quick()
            return jsonify(root=str(project.root), tree=tree, pending=pending)
        return jsonify(root=str(project.root), tree=project.scan(fresh=request.args.get('fresh') == '1'), pending=0)

    @app.get('/api/others')
    def api_others() -> Any:
        """문서 외 파일의 트리 (사이드바 아래 목록). 문서 트리와 따로 — 화면이 그 목록을 보일 때만 부른다."""
        project = arg_project()
        nodes, count, truncated = project.scan_others(fresh=request.args.get('fresh') == '1')
        return jsonify(tree=nodes, count=count, truncated=truncated, limit=MAX_OTHER_FILES)

    @app.get('/api/others/recent')
    def api_others_recent() -> Any:
        """?code=1&others=1 — 최근에 고친 코드·자료 파일 (사이드바 '최근 변경', D50). 최근 것부터 RECENT_FILES 개.
        문서는 화면이 트리의 수정 시각으로 섞는다."""
        project = arg_project()
        files = project.recent_others(request.args.get('code') == '1', request.args.get('others') == '1', RECENT_FILES)
        return jsonify(files=files, limit=RECENT_FILES)

    @app.get('/api/others/hidden')
    def api_others_hidden() -> Any:
        """'폴더' 묶음의 나머지 (D203) — 숨김·링크 항목과 빈 폴더 (평평한 목록, path 로 자리). 숨긴 폴더·제외 폴더의 안은 /api/others/dir?all=1"""
        project = arg_project()
        nodes, truncated = scan_hidden(project.root, project.exclude)
        return jsonify(nodes=nodes, truncated=truncated, limit=MAX_HIDDEN)

    @app.get('/api/others/dir')
    def api_others_dir() -> Any:
        """제외 폴더(dist·build·node_modules 등) 안의 한 단계 — 자료 목록에서 그 폴더를 펼칠 때 (D49).
        숨김·밖·없는 경로는 404, 제외 폴더 안이 아니면 400 (그 밖의 폴더는 /api/others 가 이미 싣는다).
        all=1: '폴더' 묶음 (D203) — 숨긴 폴더도, 숨김·링크 항목까지 모두 (list_all)"""
        project = arg_project()
        rel = request.args.get('path', '').strip('/')
        every = request.args.get('all') == '1'
        target = resolve_inside(project.root, rel, hidden_ok=every) if rel else None
        if every:
            if target is None or target == project.root or not target.is_dir() or (project.root / rel).is_symlink():
                abort(404)
            rel = target.relative_to(project.root).as_posix()
            nodes, truncated = list_all(project.root, rel)
            return jsonify(path=rel, nodes=nodes, truncated=truncated, limit=MAX_DIR_ENTRIES)
        if target is None or target == project.root or not target.is_dir():
            abort(404)
        rel = target.relative_to(project.root).as_posix()
        if not in_excluded(rel, project.exclude):
            abort(400, description=t('제외 폴더 안이 아닙니다'))
        nodes, truncated = list_dir(project.root, rel)
        return jsonify(path=rel, nodes=nodes, truncated=truncated, limit=MAX_DIR_ENTRIES)

    @app.get('/api/marks')
    def api_marks() -> Any:
        """문서 속 형광펜·물음·할 일 (D143·D235 — 사이드바 '작업'의 하위 묶음). 읽은 글은 검색과 같은 기억을 쓴다 (바뀐 문서만 다시 읽는다).
        explain: 풀이 문서 {path, exists} — 맨 위의 풀이.md(또는 explanations.md). 물음마다 solved 는 풀이 문서의 줄 (없으면 0)"""
        project = arg_project()
        docs = []
        explain = None
        for f in iter_files(project.scan()):
            if f.get('kind') != 'markdown':
                continue
            if f['path'] in EXPLAIN_NAMES and (explain is None or EXPLAIN_NAMES.index(f['path']) < EXPLAIN_NAMES.index(explain)):
                explain = f['path']
            try:
                text = project.texts.read(project.root / f['path'], MARKS_READ)
            except OSError:
                continue
            got = marks_of(text)
            if got['marks'] or got['asks'] or got['tasks']:
                docs.append({'path': f['path'], **got})
        solutions = []
        if explain:
            try:
                solutions = solutions_of(project.texts.read(project.root / explain, MARKS_READ))
            except OSError:
                pass
        mark_solved(docs, solutions)
        return jsonify(docs=docs, explain={'path': explain or explain_name(i18n.language() == 'en'), 'exists': bool(explain)})

    @app.get('/api/explain')
    def api_explain() -> Any:
        """풀이 문서 (D235) — 프로젝트 맨 위의 풀이.md(또는 explanations.md) 하나만 읽는다: {path, exists, items:[{path, key, line}]}.
        지금 문서의 물음에 풀이가 있는지(상태줄·✓)를 프로젝트 전체를 읽지 않고 안다. 없으면 화면 언어의 이름과 빈 목록"""
        project = arg_project()
        for name in EXPLAIN_NAMES:
            target = resolve_inside(project.root, name)
            if target is None or not target.is_file():
                continue
            try:
                text = project.texts.read(target, MARKS_READ)
            except OSError:
                continue
            return jsonify(path=name, exists=True, items=solutions_of(text))
        return jsonify(path=explain_name(i18n.language() == 'en'), exists=False, items=[])

    @app.get('/api/checked')
    def api_checked() -> Any:
        """확인 기록 (D236 — .lectern/checked.md, 없으면 만들지 않고 빈 목록). 적힌 문서만 다시 읽어 지문을 맞춘다:
        {path, exists, items:[{path, at, state: ok | changed | missing}]}"""
        return jsonify(checked.state_of(arg_project().root))

    @app.get('/api/claims')
    def api_claims() -> Any:
        """?p=&path= — 문서 속 주장-근거 표와 줄마다 근거의 상태 (D237 — 읽기만, lectern/claims.py). 없거나 밖이면 빈 tables"""
        project = arg_project()
        rel = request.args.get('path', '')
        if not rel.lower().endswith('.md') or resolve_inside(project.root, rel) is None:
            return jsonify(path=rel, error='missing', tables=[])
        return jsonify(claims.claims_of(project.root, rel))

    @app.get('/api/numcheck')
    def api_numcheck() -> Any:
        """?p=&path= — 숫자 대조 (D238 — 읽기만, lectern/numcheck.py): 표 아래 출처 줄의 자료 파일과 표의 숫자. {path, tables, issues:[{line, code, args}]}"""
        project = arg_project()
        rel = request.args.get('path', '')
        if not rel.lower().endswith('.md') or resolve_inside(project.root, rel) is None:
            return jsonify(path=rel, tables=0, issues=[])
        return jsonify(numcheck.check_doc(project.root, rel))

    @app.post('/api/checked')
    def api_checked_set() -> Any:
        """{p, path, on} — 문서 하나를 확인함으로 적거나(on) 걷는다 (D236 — 사람이 누를 때만, .lectern/checked.md 한 파일에만). 돌려주는 것은 GET 과 같다"""
        data = body()
        rel = data.get('path')
        if not isinstance(rel, str):
            abort(400)
        try:
            return jsonify(checked.set_checked(project_of(data.get('p')).root, rel, bool(data.get('on'))))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.get('/api/overview')
    def api_overview() -> Any:
        project = arg_project()
        root = project.root
        rel = request.args.get('path', '').strip('/')
        if rel:
            target = resolve_inside(root, rel)
            if target is None or not target.is_dir():
                abort(404)
            # 'docs/../docs' 나 대소문자가 다른 'DOCS' 도 트리와 같은 경로로 맞춘다
            rel = '' if target == root else target.relative_to(root).as_posix()
        nodes = project.scan(rel=rel)
        dirs, files = [], []
        for node in nodes:
            if node['type'] == 'dir':
                inner = list(iter_files(node['children']))
                dirs.append({
                    'name': node['name'], 'path': node['path'], 'count': len(inner),
                    'mtime': max((f['mtime'] for f in inner), default=0),
                })
            else:
                info = doc_info(root / node['path'])
                files.append(node | {'summary': info['summary']})
        recent = sorted(iter_files(nodes), key=lambda f: f['mtime'], reverse=True)[:RECENT_IN_OVERVIEW]
        return jsonify(path=rel, name=(rel.rsplit('/', 1)[-1] if rel else (root.name or str(root))),
                       dirs=dirs, files=files, recent=recent,
                       total=sum(1 for _ in iter_files(nodes)))

    @app.get('/api/search')
    def api_search() -> Any:
        project = arg_project()
        query = request.args.get('q', '')
        if len(query) > MAX_QUERY:
            abort(400, description=t('검색어는 {n}자까지입니다', n=MAX_QUERY))
        # docs·code: 찾을 묶음 (없으면 문서만 — 예전 화면과 같게). 코드는 사이드바 '코드' 목록의 파일 (D44)
        want_docs = request.args.get('docs', '1') != '0'
        want_code = request.args.get('code', '0') == '1'
        docs = [f for f in iter_files(project.scan()) if f.get('kind') != 'pdf'] if want_docs else []   # PDF 의 글은 읽지 않는다 (D201 — 이름으로는 '문서 열기')
        code = [f for f in iter_files(project.scan_others()[0]) if is_code(f['name'])] if want_code else []
        return jsonify(search(project.root, docs, code, query, project.texts))

    @app.get('/api/changes')
    def api_changes() -> Any:
        """?since=<id>:<seq>,<id>:<seq>… — 화면이 아는 탭마다 그 순번 뒤의 변경. 한 번의 요청으로 모든 탭을 본다.
        닫힌 탭은 빠진다. tabs_seq 가 화면이 아는 값과 다르면 탭 목록이 바뀐 것이다 (다른 실행이 넘긴 폴더)."""
        projects = {}
        for item in request.args.get('since', '').split(','):
            pid, _, seq = item.partition(':')
            project = state.get(pid)
            if project is not None and seq.isdigit():
                projects[pid] = project.log.since(int(seq))
        # 창들이 서로 알고 문서를 받는 곳이기도 하다 (D95): w 창 id(메인은 빈 값), wp 그 창의 프로젝트, wt 그 창의 이름
        window = request.args.get('w', '')
        try:
            decks = json.loads(request.args.get('wd', '[]'))
        except ValueError:
            decks = []
        state.board.seen(window, request.args.get('wp', ''), request.args.get('wt', ''), [d for d in decks if isinstance(d, str)] if isinstance(decks, list) else [])
        news = {'windows': state.board.others(window), 'inbox': state.board.take(window)}
        # config: 설정의 판 번호 (D159) — 바뀌었으면 창이 설정을 다시 읽어 입힌다
        return jsonify(tabs_seq=state.tabs_seq, projects=projects, config=state.config.revision(), **{k: v for k, v in news.items() if v})

    @app.post('/api/window-send')
    def api_window_send() -> Any:
        """{to, type, path, top} — 문서를 다른 창으로 보낸다 (D95). to: 창 id, 메인 창은 빈 값. 그 창이 없으면 ok=false.
        type 'sample' 은 사용설명서 창의 예제 링크 — 메인 창이 예제 프로젝트를 열고 그 문서로 (D181, 메인 창에만).
        type 'tutor' 는 사용설명서·가이드 창의 '따라 해 보기' — path 는 과정 이름, 메인 창이 그 과정을 연다 (D244, 메인 창에만)"""
        data = body()
        to, kind, path = data.get('to'), data.get('type'), data.get('path')
        if not isinstance(to, str) or kind not in ('doc', 'code', 'sample', 'tutor') or not isinstance(path, str) or (kind in ('sample', 'tutor') and to):
            abort(400)
        if kind == 'tutor' and not re.fullmatch(r'[a-z0-9-]{1,40}', path):
            abort(400)
        top = data.get('top')
        sent = state.board.send(to, {'type': kind, 'path': path, 'top': top if isinstance(top, (int, float)) else 0})
        if sent and state.on_send:
            state.on_send(to)
        return jsonify(ok=sent)

    @app.post('/api/window-note')
    def api_window_note() -> Any:
        """{p, note: {title, body, path, line, end}} — 독립창의 '새 메모로 보내기'를 메인 창에 맡긴다 (D95). 메모는 메인 창이 쓴다"""
        data = body()
        pid, note = data.get('p'), data.get('note')
        if not isinstance(pid, str) or not isinstance(note, dict):
            abort(400)
        kept = {k: note[k] for k in ('title', 'body', 'path', 'find') if isinstance(note.get(k), str)}   # find: 형광펜에 단 메모가 찾아갈 글 (D143)
        kept |= {k: note[k] for k in ('line', 'end') if isinstance(note.get(k), int) and not isinstance(note.get(k), bool)}
        state.board.send('', {'note': kept, 'p': pid})
        if state.on_send:
            state.on_send('')
        return jsonify(ok=True)

    @app.post('/api/window-gone')
    def api_window_gone() -> Any:
        """{w} — 독립창이 닫힌다. 다른 창의 보낼 곳에서 뺀다"""
        window = body().get('w')
        if not isinstance(window, str):
            abort(400)
        state.board.forget(window)
        return jsonify(ok=True)

    @app.get('/api/config')
    def api_config_get() -> Any:
        # _rev: 이 설정의 판 번호 (D159 — 창이 변경 확인의 config 와 견준다. 저장되지 않는다)
        return jsonify(state.config.public() | {'_rev': state.config.rev})

    @app.get('/api/ai-status')
    def api_ai_status() -> Any:
        """?p=<탭 id> — AI 도구에 건네는 것의 지금 상태 (D159, aistatus.py). 개인 폴더와 그 프로젝트의 정해진 파일만 읽기만 한다.
        p 가 없거나 닫힌 탭이면 프로젝트 쪽은 빈다"""
        pc_only()
        project = state.get(request.args.get('p'))
        en = i18n.language() == 'en'
        return jsonify(aistatus.status(aistatus.home_dir(), state.config.get('ai_tool'), skills_dir(), aistatus.lectern_styles(web_dir() / 'help', en),
                                       project.root if project is not None else None, en, addons=equion.addon_skills()))

    def raw_catalog() -> tuple[list[dict[str, Any]], str]:
        """설정 원문 보기의 목록 (D160 — rawfiles.py). 경로는 여기서만 정한다. 원격 모드는 보이지 않는다 (개인 폴더의 설정 파일 — D229)"""
        pc_only()
        project = state.get(request.args.get('p'))
        en = i18n.language() == 'en'
        tool = state.config.get('ai_tool')
        groups = rawfiles.catalog(aistatus.home_dir(), tool, state.config.path, skills_dir(), aistatus.lectern_styles(web_dir() / 'help', en),
                                  project.root if project is not None else None, project.name if project is not None else '', en)
        return groups, {'codex': 'Codex', 'antigravity': 'Antigravity', 'opencode': 'OpenCode'}.get(tool, 'Claude Code')

    @app.get('/api/raw/list')
    def api_raw_list() -> Any:
        """?p=<탭 id> — 원문을 볼 수 있는 것들 (D160): [{group, items:[{id, label, path, exists, kind}]}]"""
        return jsonify(groups=raw_catalog()[0])

    @app.get('/api/raw')
    def api_raw() -> Any:
        """?id=<목록의 id>&f=<스킬 폴더 안의 파일>&p=<탭 id> — 원문 줄과 Lectern 이 단 설명 줄 (D160). 읽기만 한다"""
        groups, cli = raw_catalog()
        got = rawfiles.read(groups, request.args.get('id', ''), request.args.get('f', ''), cli)
        if got is None:
            abort(404)
        return jsonify(got)

    @app.post('/api/config')
    def api_config_set() -> Any:
        patch = request.get_json(silent=True)
        if not isinstance(patch, dict):
            abort(400)
        state.config.update_client(patch)
        return jsonify(state.config.public())

    @app.post('/api/position')
    def api_position() -> Any:
        """탭(p)에서 보는 문서와 스크롤 위치 {p, path, scroll, docs?} (다음에 열 때 되살림). docs: 열어 둔 문서 탭들의 문서 (탭 차례,
        20개까지 — D64·D67. 없어진 문서는 뺀다). 설정 restore_last 가 꺼져 있으면 기록하지 않는다.
        path 가 '' 이고 docs 가 [] 면 사용자가 문서 탭을 모두 닫아 폴더 개요만 남은 것이다 (D133) — 마지막 문서와 문서 탭 목록을 비운다."""
        data = body()
        root = project_of(data.get('p')).root
        rel, scroll, docs = data.get('path'), data.get('scroll', 0), data.get('docs')
        if not isinstance(rel, str) or (docs is not None and (not isinstance(docs, list) or len(docs) > MAX_DOC_TABS)):
            abort(400)
        if rel == '':
            if docs != []:
                abort(400)
            if state.config.get('restore_last') is not False:
                state.config.forget_docs(str(root))
            return jsonify(ok=True)
        target = resolve_inside(root, rel)
        if target is None or not editing.present(target):   # 저장하며 바꿔 끼우는 순간이면 잠깐 기다린다
            abort(404)
        if not editing.present_file(target) or not is_number(scroll) or not 0 <= scroll < 10**8:
            abort(400)
        if state.config.get('restore_last') is not False:
            doc = target.relative_to(root).as_posix()
            kept = []
            for d in docs if docs is not None else [doc]:
                found = resolve_inside(root, d) if isinstance(d, str) and d else None
                if found is not None and editing.present_file(found):
                    kept.append(found.relative_to(root).as_posix())
            state.config.remember_position(str(root), doc, int(scroll), list(dict.fromkeys(kept)) or [doc])
        return jsonify(ok=True)

    # ---- 오른쪽 터미널 (D38) ----------------------------------------------------------
    # 셸로 가는 길은 사용자의 키 입력(/api/term/input)뿐이다. 토큰(창 모드)에 더해 페이지에 실은 비밀값(X-Term)과
    # 요청을 보낸 페이지(Origin)를 확인한다 — 다른 사이트나 다른 프로그램이 셸에 명령을 넣지 못하게.

    def term_guard() -> None:
        if state.mode == 'remote' and state.config.get('remote_terminal') is not True:   # D229 — 켜기 전에 Access 를 세게
            abort(403, description=t('원격 모드에서는 터미널이 꺼져 있습니다 — 집 PC 의 원격 설정 파일에서 remote_terminal 을 true 로 바꾸면 씁니다 (먼저 Cloudflare Access 를 세게 하세요)'))
        if not state.terminals.available:
            abort(501, description=t('터미널은 Windows 10(1809) 이상에서만 쓸 수 있습니다'))
        if request.headers.get('X-Term') != state.term_secret:
            abort(403)
        origin = request.headers.get('Origin')
        if origin and not origin_ok(origin):
            abort(403)

    def session_of(sid: Any) -> terminal.Session:
        session = state.terminals.get(sid)
        if session is None:
            abort(404, description=t('끝난 터미널입니다'))
        return session

    def term_size(data: dict[str, Any]) -> tuple[int, int]:
        cols, rows = data.get('cols', 80), data.get('rows', 24)
        if not all(isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 1000 for v in (cols, rows)):
            abort(400)
        return cols, rows

    @app.post('/api/term/open')
    def api_term_open() -> Any:
        """탭(p)의 n 번 터미널(0 부터, MAX_SLOTS 개까지 — D69) 셸을 그 프로젝트 폴더에서 띄운다 (이미 돌고 있으면 그것). {id, n, shell, cwd}"""
        term_guard()
        data = body()
        project = project_of(data.get('p'))
        cols, rows = term_size(data)
        slot = data.get('n', 0)
        if not isinstance(slot, int) or isinstance(slot, bool) or not 0 <= slot < terminal.MAX_SLOTS:
            abort(400)
        if project.readonly:   # Lectern 프로그램 폴더 안 (예제 등 — D71)
            return jsonify(error=t('Lectern 프로그램 폴더 안에서는 터미널을 열지 않습니다 — 그 폴더를 다른 곳에 복사해 여세요')), 403
        try:
            session = state.terminals.open(project.id, str(project.root), state.config.get('terminal_shell'), cols, rows, slot)
        except OSError as exc:
            return jsonify(error=t('셸을 시작하지 못했습니다 ({error}). 설정 파일의 terminal_shell 을 확인하세요', error=exc)), 500
        return jsonify(id=session.id, n=session.slot, shell=terminal.shell_label(session.exe), cwd=str(project.root))

    @app.get('/api/term/list')
    def api_term_list() -> Any:
        """?p= — 그 탭의 돌고 있는 셸들 {terms: [{id, n, shell}]} (D69 — 화면을 다시 불러온 뒤 터미널 탭을 되살린다)"""
        term_guard()
        project = arg_project()
        return jsonify(terms=[{'id': s.id, 'n': s.slot, 'shell': terminal.shell_label(s.exe)} for s in state.terminals.of_project(project.id)])

    @app.post('/api/term/read')
    def api_term_read() -> Any:
        """{want: {셸 id: from(받은 곳)}} — 셸들의 출력을 긴 폴링 하나로 (D69 — 브라우저는 한 주소에 연결을 6개까지만 연다).
        하나라도 새 출력이 생기거나 셸이 끝나거나 멈춘 프로그램이 바뀔 때까지 기다린다.
        {terms: {셸 id: {data, next, reset, alive, exit, stuck} 또는 null(없는 셸)}} — stuck: 시작하다 멈춘 프로그램 [{pid, name}] (D58)"""
        term_guard()
        want = body().get('want')
        if not isinstance(want, dict) or not 0 < len(want) <= 256 or not all(
                isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) and v >= 0 for k, v in want.items()):
            abort(400)
        return jsonify(terms=state.terminals.read_many(want, terminal.READ_WAIT))

    @app.post('/api/term/input')
    def api_term_input() -> Any:
        """사용자가 친 키·붙여 넣은 글 {t, data}"""
        term_guard()
        data = body()
        text = data.get('data')
        if not isinstance(text, str):
            abort(400)
        if len(text) > 65536:
            abort(413, description=t('한 번에 보낼 수 있는 글은 65536자까지입니다'))
        session_of(data.get('t')).write(text)
        return jsonify(ok=True)

    @app.post('/api/term/relay')
    def api_term_relay() -> Any:
        """{p, text, stay, n?} — 독립창에서 고른 '터미널에 붙여 넣기'를 메인 창에 맡긴다 (D95). 셸로 바로 보내지 않는다:
        메인 창이 사용자가 고른 것과 같은 길(/api/term/input, Enter 없이)로 넣는다. stay 면 창을 앞으로 가져오지 않는다.
        n: 받을 터미널의 번호 (0 부터 — Shift+숫자·숫자+누르기, D137). 없으면 메인 창에서 최근에 쓴 터미널 (D194)"""
        term_guard()
        data = body()
        text, pid, stay, n = data.get('text'), data.get('p'), data.get('stay', False), data.get('n')
        if not isinstance(text, str) or not isinstance(pid, str) or not isinstance(stay, bool):
            abort(400)
        if n is not None and (type(n) is not int or not 0 <= n < terminal.MAX_SLOTS):
            abort(400)
        if len(text) > 65536:
            abort(413, description=t('한 번에 보낼 수 있는 글은 65536자까지입니다'))
        state.board.send('', {'term': text, 'p': pid, 'stay': stay, **({'n': n} if n is not None else {})})
        if not stay and state.on_send:
            state.on_send('')
        return jsonify(ok=True)

    @app.post('/api/term/resize')
    def api_term_resize() -> Any:
        term_guard()
        data = body()
        session_of(data.get('t')).resize(*term_size(data))
        return jsonify(ok=True)

    @app.get('/api/term/info')
    def api_term_info() -> Any:
        """{alive, busy, stuck} — busy: 셸에서 띄운 프로그램이 돌고 있음 (탭을 닫기 전에 묻는다), stuck: 시작하다 멈춘 프로그램 (D58)"""
        term_guard()
        session = session_of(request.args.get('t'))
        return jsonify(alive=session.alive, busy=session.busy(), stuck=session.stuck)

    @app.post('/api/term/close')
    def api_term_close() -> Any:
        """셸과 셸에서 띄운 프로그램을 끝낸다 (다시 시작할 때)"""
        term_guard()
        sid = body().get('t')
        if not isinstance(sid, str):
            abort(400)
        state.terminals.close(sid)
        return jsonify(ok=True)

    @app.post('/api/open-config')
    def api_open_config() -> Any:
        """설정 파일을 편집기로 연다 (API로 못 바꾸는 editor·exclude_dirs 를 고치도록). 파일이 없으면 기본값으로 만든다."""
        pc_only()
        if not state.config.path.exists():
            state.config.save()
        try:
            how = osutil.open_path(state.config.path, None, state.config.get('editor'))
        except OSError as exc:
            return jsonify(error=str(exc)), 500
        return jsonify(action=how, path=str(state.config.path))

    # ---- 편집 모드 (D54): 문서·코드 파일을 고쳐 저장 (원칙 1 의 예외 — 사용자가 저장할 때만) ----------------

    @app.get('/api/source')
    def api_source() -> Any:
        """?p=&path= — 편집할 원문 {path, text(LF), newline, bom, hash, size}. 문서·코드·UTF-8·2MB 까지"""
        project = arg_project()
        rel = request.args.get('path', '')
        target = resolve_inside(project.root, rel) if rel else None
        if target is None:   # 없음·밖·숨김 — 어느 것인지 밝히지 않는다
            return jsonify(error=t('파일이 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다')), 404
        try:
            return jsonify(path=rel, **editing.read_source(target))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.get('/api/sheet')
    def api_sheet() -> Any:
        """?p=&path=&sheet= — 엑셀 보기 (D77): {sheets:[{name, hidden}], index, sheet:{name, rows, first_col, cols, formulas, truncated}}.
        .xlsx·.xlsm 만, 값만 (보기 전용 — lectern/sheet.py). hidden=1: '폴더' 묶음의 숨긴 파일 (D203 — 보기만)"""
        project = arg_project()
        rel = request.args.get('path', '')
        target = resolve_inside(project.root, rel, hidden_ok=request.args.get('hidden') == '1') if rel else None
        if target is None or not target.is_file():   # 없음·밖·숨김 — 어느 것인지 밝히지 않는다
            return jsonify(error=t('파일이 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다')), 404
        try:
            index = int(request.args.get('sheet', '0'))
        except ValueError:
            index = 0
        try:
            return jsonify(path=rel, **sheet.read(target, index))
        except sheet.SheetError as exc:
            return jsonify(error=exc.message), exc.status
        except OSError as exc:
            return jsonify(error=t('엑셀 파일을 읽지 못했습니다 — 손상되었거나 다른 형식입니다 ({error})', error=exc.strerror or str(exc))), 500

    @app.post('/api/save')
    def api_save() -> Any:
        """{p, path, text, hash, force, create} — 고친 글을 저장한다. 지금 파일의 내용이 원문을 줄 때(hash)와 다르면 409 (force 면 덮어씀).
        없는 파일은 404. {hash, size} — 다음 저장에 쓴다. create 면 새 Markdown 문서를 만든다 (D63·D65 — 새로 만들기·새 문서로 보내기:
        이미 있는 폴더에, 같은 이름이 있으면 409) — {hash, size, path(프로젝트 기준, 폴더는 실제 이름)}"""
        data = body()
        rel = data.get('path')
        text = data.get('text')
        if not isinstance(rel, str) or not isinstance(text, str):
            abort(400)
        project = project_of(data.get('p'))
        if data.get('create') is True:
            try:
                target = editing.new_doc_path(project.root, rel, project.exclude)
                made = editing.create_source(target, text) | {'path': target.relative_to(project.root).as_posix()}
            except editing.EditError as exc:
                return jsonify(error=exc.message), exc.status
            return jsonify(made)
        target = resolve_inside(project.root, rel)
        if target is None:   # 없음·밖·숨김 — 새로 만들지 않는다
            return jsonify(error=t('파일이 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다')), 404
        try:
            return jsonify(editing.save_source(target, text, data.get('hash'), bool(data.get('force'))))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.get('/api/new-doc')
    def api_new_doc() -> Any:
        """?p=&path= — 그 자리에 새 문서를 만들 수 있는지 (D65 — 경로를 정하면 먼저 묻고, 되면 POST /api/save 의 create 로 만든다).
        읽기만 한다. {path(프로젝트 기준 — 폴더는 실제 이름)} 또는 {error, status} — 물음에 대한 답이라 늘 200 (화면이 실패한 요청으로 적지 않게)"""
        project = arg_project()
        try:
            target = editing.new_doc_path(project.root, request.args.get('path', ''), project.exclude)
        except editing.EditError as exc:
            return jsonify(error=exc.message, status=exc.status)
        if target.exists():
            return jsonify(error=t('같은 이름의 파일이 있습니다 — 다른 이름으로 만드세요'), status=409)
        return jsonify(path=target.relative_to(project.root).as_posix())

    # ---- 한 일 (D218): 연 프로젝트의 파일 날짜와 Claude Code 의 기록에서 짓는다 (lectern/activity.py — 읽기만, 쓰는 것 없음) ----

    @app.get('/api/activity')
    def api_activity() -> Any:
        """?from=YYYY-MM-DD&to=YYYY-MM-DD[&p=<탭 id>] — 그 기간에 만들고 고친 파일과 Claude Code 세션. p 가 없으면 Lectern 에서 연 프로젝트 모두
        (열린 탭·최근 목록). {claude, projects: [{root, name, tab, files, sessions, more} | {root, name, tab, error: missing|slow}]}"""
        try:
            since, until = activity.day_range(request.args.get('from'), request.args.get('to'))
        except ValueError:
            abort(400)
        pid = request.args.get('p')
        if pid is not None:
            project_of(pid)
        return jsonify(activity.collect(state, since, until, pid))

    @app.get('/api/research')
    def api_research() -> Any:
        """?p= — 이 프로젝트의 리서치 지도들 (D219 — 머리 설정 `lectern: research` 인 문서, 읽기만). 지도마다 질문·제목·연결(대상이 있는지·바뀐 시각)·
        절·빈 곳. 거꾸로 연결(이 문서를 가리키는 지도)은 화면이 이것으로 셈한다. {maps: [{path, title, question, mtime, heads, links, gaps} | {path, error}]}"""
        project = arg_project()
        return jsonify(maps=research.maps_of(project.root, project.scan()))

    @app.get('/api/notes')
    def api_notes() -> Any:
        """?p= — 프로젝트 메모의 글 (D92 — .lectern/notes.md, 없으면 만들지 않고 빈 글). {text, hash, exists}"""
        try:
            return jsonify(notes.read_notes(arg_project().root))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.post('/api/notes')
    def api_notes_save() -> Any:
        """{p, text, hash} — 프로젝트 메모를 쓴다. 경로는 정해져 있다. 그사이 바뀌었으면 409. {hash, size}"""
        data = body()
        text = data.get('text')
        if not isinstance(text, str):
            abort(400)
        try:
            return jsonify(notes.save_notes(project_of(data.get('p')).root, text, data.get('hash')))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.get('/api/clips')
    def api_clips() -> Any:
        """?p= — 프로젝트의 근거함들 (D197 — .lectern/clips/, 없으면 만들지 않고 빈 목록). {boxes: [{file, text, hash, mtime} | {file, error}], cur(지금 근거함으로 적어 둔 파일 — D199)}"""
        root = arg_project().root
        return jsonify(clips.read_clips(root) | {'cur': state.config.clip_box(str(root))})

    @app.post('/api/clips/current')
    def api_clips_current() -> Any:
        """{p, file} — 지금 근거함(담는 곳)을 설정에 적는다 (D199 — 이름만, 근거함 파일은 건드리지 않는다)"""
        data = body()
        if not clips.good_name(data.get('file')):
            abort(400)
        state.config.remember_clip(str(project_of(data.get('p')).root), data['file'])
        return jsonify(ok=True)

    @app.post('/api/clips')
    def api_clips_save() -> Any:
        """{p, file, text, hash} — 근거함 하나를 쓴다, 그사이 바뀌었으면 409. {p, title, text} — 새 근거함 (file 없이). {file, hash, mtime}"""
        data = body()
        text = data.get('text')
        if not isinstance(text, str):
            abort(400)
        root = project_of(data.get('p')).root
        try:
            if data.get('file') is None:
                return jsonify(clips.create_clips(root, str(data.get('title') or ''), text))
            return jsonify(clips.save_clips(root, data.get('file'), text, data.get('hash')))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.post('/api/clips/delete')
    def api_clips_delete() -> Any:
        """{p, file} — 근거함 하나를 휴지통으로 (사용자가 물은 뒤 고를 때만)"""
        data = body()
        try:
            clips.delete_clips(project_of(data.get('p')).root, data.get('file'))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status
        return jsonify(ok=True)

    @app.post('/api/rename')
    def api_rename() -> Any:
        """{p, path, name} — 파일 하나의 이름을 바꾼다 (D66 — 같은 폴더 안에서 이름만, 같은 이름이 있으면 409). {path(바뀐 경로, 프로젝트 기준)}"""
        data = body()
        rel, name = data.get('path'), data.get('name')
        if not isinstance(rel, str) or not isinstance(name, str):
            abort(400)
        project = project_of(data.get('p'))
        try:
            target = editing.rename_file(project.root, rel, name, project.exclude)
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status
        path = target.relative_to(project.root).as_posix()
        state.board.renamed(data.get('p'), rel, path)
        return jsonify(path=path)

    @app.get('/api/folders')
    def api_folders() -> Any:
        """새 문서를 만들 수 있는 폴더들 (D114 — 비어 있는 폴더도). {folders: [경로…]}. 프로젝트 맨 위는 화면이 더한다"""
        project = arg_project()
        return jsonify(folders=list_folders(project.root, project.exclude))

    @app.post('/api/new-folder')
    def api_new_folder() -> Any:
        """{p, parent, name} — 폴더 하나를 만든다 (D114). 같은 이름이 있으면 409. {path}"""
        data = body()
        parent, name = data.get('parent', ''), data.get('name')
        if not isinstance(parent, str) or not isinstance(name, str):
            abort(400)
        project = project_of(data.get('p'))
        try:
            return jsonify(path=editing.make_folder(project.root, parent, name, project.exclude))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    def practice_folder() -> str:
        """설정의 연습 폴더 — 표시 파일이 있을 때만 (D242)"""
        folder = state.config.get('practice_dir')
        return folder if isinstance(folder, str) and folder and practice.is_practice(folder) else ''

    @app.get('/api/practice')
    def api_practice() -> Any:
        """따라 해 보기의 연습 폴더 (D242). {dir: 만든 연습 폴더(없으면 ''), parent: 처음 권하는 자리, name: 처음 권하는 이름}.
        원격 모드는 메인 폴더(없으면 열 수 있는 첫 폴더)를 권한다"""
        if state.mode == 'remote':
            roots = state.remote_roots()
            parent = state.config.get('remote_home') or (roots[0] if roots else '')
        else:
            parent = str(practice.default_parent())
        return jsonify(dir=practice_folder(), parent=parent, name=t('Lectern 연습'))

    @app.post('/api/practice/create')
    def api_practice_create() -> Any:
        """{parent, name} — 연습 폴더를 만들고 예제를 복사한다 (D242 — 사용자가 과정 창에서 '만들기'를 누를 때만, 덮어쓰지 않음). {dir}"""
        data = body()
        parent, name = data.get('parent'), data.get('name')
        if not isinstance(parent, str) or not isinstance(name, str):
            abort(400)
        if state.mode == 'remote' and remote.allowed(parent, state.remote_roots(), config_dir()) is None:
            return jsonify(error=t('원격에서 열 수 있는 폴더 안에만 연습 폴더를 만듭니다 — 집 PC 의 원격 설정 remote_roots 를 보세요')), 403
        try:
            made = practice.create(parent, name)
        except practice.PracticeError as exc:
            return jsonify(error=str(exc)), exc.status
        state.config.set_practice(str(made))
        return jsonify(dir=str(made))

    @app.post('/api/practice/reset')
    def api_practice_reset() -> Any:
        """{course, missing} — 연습 폴더에서 그 과정의 파일(과정 문서의 files:)만 처음 것으로 되돌린다 (D242 — 사용자가 물음에 그렇다고
        할 때). missing: 없는 파일만 채운다 (과정을 시작할 때). {files}"""
        data = body()
        course = data.get('course')
        if not isinstance(course, str):
            abort(400)
        try:
            return jsonify(files=practice.reset(practice_folder(), course, missing=data.get('missing') is True))
        except practice.PracticeError as exc:
            return jsonify(error=str(exc)), exc.status

    @app.post('/api/files/copy')
    def api_files_copy() -> Any:
        """{p, paths} — '폴더' 묶음에서 고른 파일·폴더를 Windows 클립보드에 '복사' 로 (D203 — 탐색기에서 붙여 넣는다). 숨긴 것도, 링크는 빼고"""
        pc_only()
        data = body()
        rels = data.get('paths')
        if not isinstance(rels, list) or not rels or len(rels) > 1000 or not all(isinstance(r, str) and r for r in rels):
            abort(400)
        project = project_of(data.get('p'))
        targets = []
        for rel in rels:
            raw = project.root / rel
            target = resolve_inside(project.root, rel, hidden_ok=True)
            if target is None or target == project.root or raw.is_symlink() or fileclip.is_link(raw) or not target.exists():
                continue
            targets.append(target)
        if not targets:
            return jsonify(error=t('복사할 수 있는 파일이 없습니다 — 바로가기 폴더는 복사하지 않습니다')), 400
        try:
            fileclip.put(targets)
        except fileclip.ClipError as exc:
            return jsonify(error=exc.message), 500
        return jsonify(count=len(targets))

    @app.post('/api/files/paste')
    def api_files_paste() -> Any:
        """{p, dir} — Windows 클립보드의 파일·폴더를 그 폴더에 복사한다 (D203 — '폴더' 묶음에서만, 덮어쓰지 않고 '- 복사본').
        {copied, cut(탐색기의 잘라내기 — 원본은 그대로), skipped}"""
        pc_only()
        data = body()
        rel = data.get('dir', '')
        if not isinstance(rel, str):
            abort(400)
        project = project_of(data.get('p'))
        if project.readonly:
            return jsonify(error=t('Lectern 프로그램 폴더 안에는 붙여 넣지 않습니다 — 그 폴더를 다른 곳에 복사해 여세요')), 403
        target = resolve_inside(project.root, rel, hidden_ok=True) if rel else project.root
        if target is None or not target.is_dir() or (rel and fileclip.is_link(project.root / rel)):
            return jsonify(error=t('붙여 넣을 폴더가 없습니다 — 그사이 지워졌거나 이름이 바뀌었습니다')), 404
        try:
            editing._protect(target)
            got = fileclip.paste(target)
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status
        except fileclip.ClipError as exc:
            return jsonify(error=exc.message), 400
        return jsonify(**got)

    @app.post('/api/new-file')
    def api_new_file() -> Any:
        """{p, path, header?} — 새 코드·자료 파일 하나를 만든다 (D177 — 사용자가 '만들기'에서 이름을 정할 때만). 코드·텍스트는 빈 파일,
        CSV 는 UTF-8 BOM 과 머리행(header — 열 이름들, 있으면), TSV 는 머리행. 같은 이름이 있으면 409. {path(프로젝트 기준, 폴더는 실제 이름), kind}"""
        data = body()
        rel, header = data.get('path'), data.get('header') or []
        if not isinstance(rel, str) or not isinstance(header, list) or not all(isinstance(c, str) for c in header) or len(header) > 500:
            abort(400)
        project = project_of(data.get('p'))
        try:
            target = editing.new_file_path(project.root, rel, project.exclude)
            editing.create_file(target, editing.new_file_bytes(target.name, header))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status
        return jsonify(path=target.relative_to(project.root).as_posix(), kind=editing.new_file_kind(target.name))

    @app.post('/api/paste-image')
    def api_paste_image() -> Any:
        """{p, doc, data(base64)} — 붙여 넣은 그림 한 장을 문서 옆 폴더에 새 파일로 (D111). {path(프로젝트 기준)}"""
        data = body()
        rel, raw = data.get('doc'), data.get('data')
        if not isinstance(rel, str) or not isinstance(raw, str):
            abort(400)
        try:
            image = base64.b64decode(raw, validate=True)
        except ValueError:
            return jsonify(error=t('그림 파일이 아닙니다 — PNG, JPEG, GIF, WebP 를 붙여 넣으세요')), 400
        project = project_of(data.get('p'))
        try:
            saved = editing.save_image(project.root, rel, image)
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status
        folder = rel.rsplit('/', 1)[0] + '/' if '/' in rel else ''
        return jsonify(path=f'{folder}{saved}')

    @app.post('/api/delete-doc')
    def api_delete_doc() -> Any:
        """{p, path} — 문서 하나를 휴지통으로 (D104 — 문서만, 코드와 자료는 400). 휴지통이 없는 드라이브·다른 프로그램이 쓰면 409"""
        data = body()
        rel = data.get('path')
        if not isinstance(rel, str):
            abort(400)
        project = project_of(data.get('p'))
        try:
            editing.delete_doc(project.root, rel, project.exclude, project.html_exclude)
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status
        state.board.deleted(data.get('p'), rel)
        return jsonify(ok=True)

    @app.post('/api/editing')
    def api_editing() -> Any:
        """{dirty: [경로…]} — 저장하지 않은 편집이 있는 파일. 창을 닫을 때 묻는 데 쓴다 (app.py)"""
        dirty = body().get('dirty')
        window = body().get('w', '')   # 독립창이면 창 id (D95)
        if not isinstance(dirty, list) or not isinstance(window, str):
            abort(400)
        state.set_unsaved(window[:32], [str(p) for p in dirty if isinstance(p, str)][:20])
        return jsonify(ok=True)

    def open_folder(folder: Path) -> Any:
        """설정 폴더 안의 폴더를 탐색기로 연다 (없으면 빈 폴더 하나를 만든다)"""
        pc_only()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            osutil.open_default(folder)
        except OSError as exc:
            return jsonify(error=str(exc), path=str(folder)), 500
        return jsonify(path=str(folder))

    # ---- 내 스타일 (D53): 설정 폴더의 styles\*.css ----------------------------------------

    @app.get('/api/styles')
    def api_styles() -> Any:
        """내 스타일 목록과 폴더·만드는 법(설명서) 경로 — 화면이 스타일 목록과 설정 창에 쓴다"""
        guide = web_dir() / 'help' / ('styles.en.md' if i18n.language() == 'en' else 'styles.md')
        return jsonify(styles=styles.list_styles(), dir=str(styles.styles_dir()), guide=str(guide), builtin=styles.builtin_styles())

    @app.get('/userstyle/<name>')
    def user_style(name: str) -> Response:
        """스타일 파일 하나 — 인터넷에서 불러오는 길(@import·url()·image-set())을 지운 것. <link> 가 부르므로 토큰 없이"""
        text = styles.read_style(name)
        if text is None:
            abort(404)
        resp = Response(text, content_type='text/css; charset=utf-8')
        resp.headers['X-Content-Type-Options'] = 'nosniff'
        return resp

    @app.get('/api/styles/made')
    def api_styles_made() -> Any:
        """'내 스타일 만들기' 가 만든 스타일의 값 (D211 — 다시 열 때). 그 창이 만든 것이 아니면 404"""
        got = styles.made_values(request.args.get('file', ''))
        if got is None:
            abort(404)
        return jsonify(got)

    @app.post('/api/styles/made')
    def api_styles_make() -> Any:
        """{name, base, dark, values, file?, stamp?, copy?} — '내 스타일 만들기' 의 저장 (D211). 새 파일 하나, 또는 그 창이 만든 그 파일만"""
        data = body()
        try:
            return jsonify(styles.save_made(data.get('name'), data.get('base'), data.get('dark'), data.get('values'),
                                            data.get('file'), data.get('stamp'), data.get('copy')))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.post('/api/styles/folder')
    def api_styles_folder() -> Any:
        """스타일 폴더를 탐색기로 연다 (없으면 만든다 — 빈 폴더 하나). 설정 창의 '스타일 폴더 열기'"""
        return open_folder(styles.styles_dir())

    # ---- 내 도해 스타일·내 색 조합 (D215): 설정 폴더의 diagram-styles\*.json ----------------------------------

    @app.get('/api/diagram-styles')
    def api_diagram_styles() -> Any:
        """내 도해 스타일·내 색 조합 (정해진 값만 거른 것)·고칠 것, 폴더와 만드는 법(안내) 경로 — 그림 그리기·고르기 창·설정 창이 쓴다 (읽기만)"""
        guide = web_dir() / 'help' / ('diagram-styles.en.md' if i18n.language() == 'en' else 'diagram-styles.md')
        return jsonify(**mydiagrams.load(), dir=str(mydiagrams.styles_dir()), guide=str(guide))

    @app.post('/api/diagram-styles/folder')
    def api_diagram_styles_folder() -> Any:
        """내 도해 스타일 폴더를 탐색기로 연다 (없으면 빈 폴더 하나를 만든다)"""
        return open_folder(mydiagrams.styles_dir())

    # ---- 지면 틀 (D145): web/layouts 와 설정 폴더의 layouts ------------------------------------------

    @app.get('/api/layouts')
    def api_layouts() -> Any:
        """고를 수 있는 틀 — 앱의 틀(묶음 차례) 다음에 내 틀. 내 틀 폴더와 만드는 법(작성 안내)의 경로도"""
        guide = web_dir() / 'help' / ('layouts.en.md' if i18n.language() == 'en' else 'layouts.md')
        return jsonify(layouts=layouts.list_layouts(), dir=str(layouts.user_dir()), guide=str(guide), builtin=str(layouts.builtin_dir()))

    @app.get('/api/layouts/<path:lid>')
    def api_layout(lid: str) -> Any:
        """틀 하나 — 거른 CSS 와 뼈대, 모든 틀 앞에 들어가는 _base.css. 없으면 404"""
        got = layouts.read_layout(lid)
        if got is None:
            abort(404)
        return jsonify(got)

    @app.post('/api/layouts/folder')
    def api_layouts_folder() -> Any:
        """내 틀 폴더를 탐색기로 연다 (없으면 만든다 — 빈 폴더 하나). 설정 창의 '틀 폴더 열기'"""
        return open_folder(layouts.user_dir())

    # ---- Lectern 슬라이드 템플릿 (D101): web/templates 와 설정 폴더의 templates ---------------------

    @app.get('/api/slide-templates')
    def api_slide_templates() -> Any:
        """고를 수 있는 템플릿 묶음 — 기본 묶음 다음에 사용자의 것"""
        return jsonify(groups=slidetemplates.list_groups(), dir=str(slidetemplates.templates_dir()))

    @app.post('/api/slide-templates')
    def api_slide_template_save() -> Any:
        """{name, text, category} — '이 장을 템플릿으로 저장'. '내 템플릿' 묶음에 장 하나를 더한다 (분류는 고를 때만 — D247)"""
        data = body()
        try:
            return jsonify(template=slidetemplates.save_template(data.get('name'), data.get('text'), data.get('category') or ''))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.post('/api/slide-templates/folder')
    def api_slide_templates_folder() -> Any:
        """템플릿 폴더를 Lectern 탭으로 연다 (없으면 만든다 — 빈 폴더 하나). 묶음을 평소처럼 고치게"""
        folder = slidetemplates.templates_dir()
        try:
            folder.mkdir(parents=True, exist_ok=True)
            project = state.open(str(folder))
        except (OSError, NotADirectoryError, TooManyTabs) as exc:
            return jsonify(error=str(exc)), 400
        return jsonify(state.info() | {'opened': project.id})

    # ---- md 문서 스타일 (D103): 설정 폴더의 md-styles ------------------------------------------

    @app.get('/api/md-styles')
    def api_md_styles() -> Any:
        """내 스타일 목록"""
        return jsonify(styles=mdstyles.list_styles(), dir=str(mdstyles.styles_dir()))

    @app.post('/api/md-styles')
    def api_md_style_save() -> Any:
        """{name, kind, marks} — '이 문서를 스타일로 만들기'. 새 파일 하나만 만든다"""
        data = body()
        try:
            return jsonify(style=mdstyles.save_style(data.get('name'), data.get('kind'), data.get('marks')))
        except editing.EditError as exc:
            return jsonify(error=exc.message), exc.status

    @app.post('/api/md-styles/folder')
    def api_md_styles_folder() -> Any:
        """내 스타일 폴더를 탐색기로 연다 (없으면 만든다 — 빈 폴더 하나)"""
        return open_folder(mdstyles.styles_dir())

    # ---- pptx 전환 (D102): 설정 폴더의 pptx-styles ----------------------------------------------

    @app.get('/api/pptx-styles')
    def api_pptx_styles() -> Any:
        """?p=&path= — 고를 수 있는 pptx 스타일과 이 문서가 기억하는 것"""
        project = arg_project()
        target = resolve_inside(project.root, request.args.get('path', ''))
        if target is None or not editing.present_file(target):
            abort(404)
        return jsonify(styles=pptxexport.list_styles(), dir=str(pptxexport.styles_dir()), default=state.config.get('pptx_style') or '',
                       memory=pptxexport.doc_memory(target), out=pptxexport.free_path(target).name, readonly=project.readonly)

    @app.get('/pptxstyle/<file>')
    def pptx_style_preview(file: str) -> Response:
        """pptx 스타일의 미리보기 그림 — <img> 가 부르므로 토큰 없이"""
        path = pptxexport.preview_path(file)
        if path is None:
            abort(404)
        return send_file(path, mimetype='image/png', conditional=True, max_age=0)

    @app.post('/api/pptx-styles/folder')
    def api_pptx_styles_folder() -> Any:
        """pptx 스타일 보관소를 탐색기로 연다 (없으면 만든다 — 빈 폴더 하나)"""
        return open_folder(pptxexport.styles_dir())

    @app.post('/api/pptx-export')
    def api_pptx_export() -> Any:
        """{p, path, style} — 문서 옆에 새 pptx 를 만든다. 사용자가 'pptx 로 전환' 을 누를 때만"""
        data = body()
        project = project_of(data.get('p'))
        if project.readonly:   # Lectern 프로그램 폴더 안 (D71)
            return jsonify(error=t('보기만 하는 프로젝트라 pptx 를 만들지 않습니다 — 폴더를 복사해서 여세요')), 403
        target = path_from_body()
        try:
            return jsonify(pptxexport.export(target, data.get('style') or ''))
        except pptxexport.ExportError as exc:
            return jsonify(error=exc.message), exc.status

    # ---- html 로 전환 (D129): 화면이 지은 impress.js 발표를 문서 옆에 ------------------------------------

    @app.get('/api/html-export')
    def api_html_export_name() -> Any:
        """?p=&path= — 만들 파일 이름 (창의 제목)"""
        project = arg_project()
        target = resolve_inside(project.root, request.args.get('path', ''))
        if target is None or not editing.present_file(target):
            abort(404)
        try:
            return jsonify(out=htmlexport.free_path(target).name, readonly=project.readonly)
        except htmlexport.ExportError as exc:
            return jsonify(error=exc.message), exc.status

    @app.post('/api/html-export')
    def api_html_export() -> Any:
        """{p, path, html} — 문서 옆에 새 html 하나. 사용자가 'html 로 전환' 의 만들기를 누를 때만"""
        data = body()
        project = project_of(data.get('p'))
        if project.readonly:   # Lectern 프로그램 폴더 안 (D71)
            return jsonify(error=t('보기만 하는 프로젝트라 html 을 만들지 않습니다 — 폴더를 복사해서 여세요')), 403
        target = path_from_body()
        try:
            out = htmlexport.write(target, data.get('html'))
        except htmlexport.ExportError as exc:
            return jsonify(error=exc.message), exc.status
        return jsonify(path=out.name)

    @app.post('/api/html-export/open')
    def api_html_export_open() -> Any:
        """{p, path} — 이번 실행에 만든 html 만 기본 브라우저로 (원칙 5)"""
        pc_only()
        target = path_from_body()
        try:
            htmlexport.open_made(target)
        except htmlexport.ExportError as exc:
            return jsonify(error=exc.message), exc.status
        except OSError as exc:
            return jsonify(error=str(exc)), 500
        return jsonify(action='default')

    @app.post('/api/open-external')
    def api_open_external() -> Any:
        pc_only()   # 원격 모드의 화면은 브라우저 새 탭·코드 화면으로 연다 (api.js 의 openExternal)
        target = path_from_body(hidden_ok=body().get('hidden') is True)   # 숨긴 파일은 '폴더' 묶음에서만 (D203)
        line = body().get('line')
        line = int(line) if isinstance(line, int) or (isinstance(line, str) and line.isdigit()) else None
        prefer_editor = body().get('how') == 'editor'   # '편집기로 열기' — 기본 앱 형식(csv 등)도 편집기로
        try:
            how = osutil.open_path(target, line, state.config.get('editor'), prefer_editor)
        except OSError as exc:
            return jsonify(error=str(exc)), 500
        return jsonify(action=how)

    @app.post('/api/exists')
    def api_exists() -> Any:
        """문서 속 경로 표기(src/app.py:42) 중 프로젝트 안에 실제로 있는 파일 (본문 경로 자동 링크, pathlink.js).

        {p, paths:[...], base:'문서가 있는 폴더', dirs} → {found:{입력: 프로젝트 기준 경로}}. 프로젝트 기준으로 먼저,
        없으면 문서 폴더 기준으로 본다. 숨김·밖은 없는 것으로 한다 (resolve_inside). 폴더는 dirs 가 true 일 때만
        있는 것으로 하고 끝에 / 를 붙인다 (모아 보기의 깨진 링크 — 문서가 없는 폴더를 가리키는 링크, D62).
        """
        data = body()
        root = project_of(data.get('p')).root
        paths, base, dirs = data.get('paths'), data.get('base') or '', data.get('dirs') is True
        if not isinstance(paths, list) or len(paths) > 500 or not isinstance(base, str):
            abort(400)
        found: dict[str, str] = {}
        for raw in paths:
            if not isinstance(raw, str) or not raw or len(raw) > 300:
                continue
            rel = raw.replace('\\', '/')
            for cand in (rel.lstrip('/'), posixpath.join(base, rel) if base and not rel.startswith('/') else None):
                target = resolve_inside(root, cand) if cand else None
                if target is not None and target.is_file():
                    found[raw] = target.relative_to(root).as_posix()
                    break
                if dirs and target is not None and target != root and target.is_dir():
                    found[raw] = f'{target.relative_to(root).as_posix()}/'
                    break
        return jsonify(found=found)

    @app.post('/api/reveal')
    def api_reveal() -> Any:
        pc_only()
        target = path_from_body(hidden_ok=body().get('hidden') is True)   # 숨긴 것은 '폴더' 묶음에서만 (D203)
        try:
            osutil.reveal(target)
        except OSError as exc:
            return jsonify(error=str(exc)), 500
        return jsonify(action='reveal')

    @app.get('/doc/<pid>/<path:rel>')
    def doc(pid: str, rel: str) -> Response:
        root = project_of(pid).root
        # 숨긴 파일은 '폴더' 묶음의 코드 화면만 (D203 — 보기만): 앱의 토큰을 아는 요청만. 문서 속 그림·링크는 토큰을 모른다
        hidden = request.args.get('hidden')
        target = resolve_inside(root, rel, hidden_ok=bool(hidden) and hidden == (state.token or '1'))
        if target is None or not editing.present_file(target):   # 저장하며 바꿔 끼우는 순간이면 잠깐 기다린다
            abort(404)
        kind = doc_kind(target.name)
        if kind == 'markdown':
            return Response(editing.steady(read_text, target), content_type='text/markdown; charset=utf-8')   # 저장과 겹쳐도
        if kind == 'html':
            # Claude 가 만드는 문서는 UTF-8 이다 (D1). meta charset 이 없어도 한글이 깨지지 않게 헤더로 정한다
            resp = send_file(target, mimetype='text/html', conditional=True, max_age=0)
            resp.headers['Content-Type'] = 'text/html; charset=utf-8'
            resp.headers['Content-Security-Policy'] = html_doc_policy(state.config.get('external_images') is not False)
            return resp
        if kind == 'pdf':   # pdf.js 가 받아 그린다 (D201 — web/vendor/pdfjs). 주소로 바로 열어도 아무것도 돌지 않게
            resp = send_file(target, mimetype='application/pdf', conditional=True, max_age=0)
            resp.headers['Content-Security-Policy'] = 'sandbox'
            resp.headers['X-Content-Type-Options'] = 'nosniff'
            return resp
        return send_file(target, conditional=True, max_age=0)

    @app.errorhandler(404)
    @app.errorhandler(403)
    @app.errorhandler(400)
    @app.errorhandler(405)
    @app.errorhandler(413)
    @app.errorhandler(415)
    @app.errorhandler(501)
    @app.errorhandler(500)
    def json_error(err: Any) -> Any:
        if request.path.startswith('/api/'):
            return jsonify(error=getattr(err, 'description', str(err))), getattr(err, 'code', 500)
        return Response(re.sub(r'<[^>]+>', '', str(err)), status=getattr(err, 'code', 500),
                        content_type='text/plain; charset=utf-8')

    # ---- Equion 추가 기능 (D249 — lectern/equion.py): 등록된 equion 작업 프로세스와 JSON 한 줄씩 ---------------------------

    def equion_remote_off() -> bool:
        """원격 모드(D229)에서는 원격 터미널(remote_terminal)을 켠 때만 Equion 을 쓴다 (D250) — 작업 프로세스는 터미널보다
        좁은 일(정한 요청 열다섯 · 프로젝트 안의 .equion)이라, 터미널을 허용했으면 함께 허용한다"""
        return state.mode == 'remote' and state.config.get('remote_terminal') is not True

    @app.get('/api/equion/status')
    def api_equion_status() -> Any:
        """등록이 있는지 (탭을 보일지) — 작업 프로세스를 띄우지 않는다. 원격 모드는 원격 터미널을 켠 때만 (D250)"""
        if equion_remote_off():
            return jsonify(registered=False)
        return jsonify(equion.status())

    @app.post('/api/equion/call')
    def api_equion_call() -> Any:
        """{p, op, args} — 정한 요청만(list·outline·catalog·view·run·new·check·docs·screen·form, 객체 중심의 objects·verbs·line·complete·history — D255).
        run·new 는 사용자가 Equion 화면에서 누를 때만, line 은 명령 줄에서 Enter 를 칠 때만 (dry 면 미리보기 — 파일을 바꾸지 않는다).
        답의 ops 는 그 equion 이 받는 요청 (hello 의 ops — 0.10.1 부터, 옛 equion 이면 빈 목록 — 화면이 '설명서' 단추를 정한다, D251).
        protocol 은 그 equion 과 정한 규약 판 — 2 면 화면이 시작 화면·폼을 equion 의 화면 자료로 그리고, prompts 는 'Claude 에게 맡기기'의 글 (D252),
        quick 은 명령 줄의 안내 글 (D255)"""
        if equion_remote_off():
            abort(403, description=t('원격 모드에서는 Equion 탭이 꺼져 있습니다 — 집 PC 의 원격 설정 파일에서 remote_terminal 을 true 로 바꾸면 터미널과 함께 씁니다'))
        data = body()
        project = project_of(data.get('p'))
        op = data.get('op')
        try:
            args = equion.check_args(project.root, op if isinstance(op, str) else '', data.get('args') or {})
            if equion.changes_file(op, args) and project.readonly:   # Lectern 프로그램 폴더 안 (D71)
                return jsonify(error=t('보기만 하는 프로젝트라 Equion 파일을 고치지 않습니다 — 폴더를 복사해서 여세요'), kind='denied', code='equion_denied'), 403
            worker = state.equion.get(project.id, project.root)
            result = worker.call(op, args, wait=equion.QUICK_WAIT if equion.quick(op, args) else None)
            return jsonify(result=result, equion=worker.info.get('equion'), ops=list(worker.info.get('ops') or []),
                           protocol=worker.info.get('protocol') or 1, prompts=worker.info.get('prompts') or {}, quick=worker.info.get('quick') or {})
        except equion.EquionError as exc:
            code = {'input': 400, 'denied': 403, 'conflict': 409, 'busy': 423, 'missing': 404, 'old': 409}.get(exc.kind, 500)
            return jsonify(error=exc.message, kind=exc.kind, code=f'equion_{exc.kind}', detail=exc.detail[-4000:]), code

    @app.route('/api/equion/lines', methods=['GET', 'POST'])
    def api_equion_lines() -> Any:
        """Equion 명령 줄에서 친 줄 (D255) — 프로젝트마다 최근 50줄, 새것 먼저. GET ?p= 은 읽기, POST {p, line, bad} 는 하나 더하기
        (사용자가 Enter 를 친 줄 — 틀린 줄은 bad). config.json 의 그 프로젝트 칸에 남는다 — 창마다 포트가 달라 화면의 저장소는 다음 실행에 남지 않는다"""
        if equion_remote_off():
            abort(403)
        if request.method == 'GET':
            return jsonify(lines=state.config.equion_lines(str(project_of(request.args.get('p')).root)))
        data = body()
        root = str(project_of(data.get('p')).root)
        line = data.get('line')
        if not isinstance(line, str) or not line.strip() or len(line) > equion.MAX_LINE or '\n' in line or '\r' in line:
            abort(400)
        state.config.add_equion_line(root, line.strip(), data.get('bad') is True)
        return jsonify(lines=state.config.equion_lines(root))

    @app.post('/api/equion/stop')
    def api_equion_stop() -> Any:
        """{p} — 그 프로젝트의 작업 프로세스를 끝낸다 (하던 일 취소 — 파일은 반쯤 쓴 채 남지 않는다). 다음 요청 때 다시 뜬다"""
        project = project_of(body().get('p'))
        return jsonify(stopped=state.equion.stop(project.id))

    return app
