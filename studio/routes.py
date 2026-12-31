"""분석 공간의 HTTP 경로 (S2) — /api/equion/* 와 /api/studio/state. 토큰·주소 검사는 코어의 server.py 가 먼저 한다.

GET  /api/equion/status          쓸 equion — {ready, version, bundled, problem?, newer?}. 작업 프로세스를 띄우지 않는다
POST /api/equion/call            {p, op, args, work?} → {result, equion, prompts, quick}. 값 고치기의 틀린 칸은 오류의 cells 로 (S6)
POST /api/equion/look            {p, path, text} → {result} — 문서의 출처를 다시 본다 (S5). 보기 명령만, 파일을 고치지 않는다
GET·POST /api/equion/lines       명령 줄에서 친 줄 — 프로젝트마다 최근 50줄, 새것 먼저
GET  /api/equion/progress        맡긴 일의 지금 (p · work) — {state, seconds, text, done, total} (S9)
POST /api/equion/stop            {p, work} → {state} — 하던 일 그만두기 (그 일만)
POST /api/studio/state           그 프로젝트의 분석 공간이 열어 둔 것 — 다음에 켤 때 되살린다
"""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from flask import Flask, abort, jsonify, request

from lectern.i18n import t
from lectern.state import AppState

from . import engine

MAX_LINES = 50        # 프로젝트마다 기억하는 명령 줄 (옛 D255)
MAX_WINDOWS = 30      # 프로젝트마다 되살리는 객체 창
CODES = {'input': 400, 'denied': 403, 'conflict': 409, 'cancelled': 409, 'busy': 423, 'missing': 404, 'old': 409}


def clean_lines(rows: Any) -> list[dict[str, Any]]:
    """설정에 적힌 명령 줄 — 사용자가 고친 값도 있으므로 꼴이 맞는 것만"""
    good = [x for x in rows if isinstance(x, dict) and isinstance(x.get('line'), str) and x['line']] if isinstance(rows, list) else []
    return [{'line': x['line'], 'bad': True} if x.get('bad') is True else {'line': x['line']} for x in good][:MAX_LINES]


def _window(v: Any) -> dict[str, Any] | None:
    if not isinstance(v, dict) or not isinstance(v.get('path'), str) or len(v['path']) > 1000:
        return None
    names = v.get('names')
    names = [n for n in names if isinstance(n, str) and 0 < len(n) <= 200][:engine.MAX_NAMES] if isinstance(names, list) else []
    return {'path': v['path'], 'names': names} | ({'grid': True} if v.get('grid') is True else {}) | ({'peek': True} if v.get('peek') is True else {})   # grid: 값 격자의 창 (S6), peek: 미리보기 (S16)


def _number(v: Any, low: float, high: float) -> float | None:
    return min(high, max(low, float(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None


def clean_state(v: Any) -> dict[str, Any]:
    """분석 공간의 상태 — 아는 열쇠와 꼴만"""
    v = v if isinstance(v, dict) else {}
    out: dict[str, Any] = {'space': 'ext' if v.get('space') == 'ext' else 'doc', 'split': v.get('split') is True}
    windows = [w for w in (_window(x) for x in v['windows'][:MAX_WINDOWS]) if w] if isinstance(v.get('windows'), list) else []
    if windows:
        out['windows'] = windows
        out['active'] = int(_number(v.get('active'), 0, len(windows) - 1) or 0)
    if isinstance(v.get('open'), list):
        out['open'] = [p for p in v['open'] if isinstance(p, str) and len(p) <= 1000][:100]
    for key, low, high in (('width', 20, 80), ('files', 160, 560), ('output', 60, 800)):   # 나란히 볼 때의 폭 %, 작업 파일 창의 폭 px, 출력 기록의 높이 px
        n = _number(v.get(key), low, high)
        if n is not None:
            out[key] = n
    if isinstance(v.get('folds'), list):   # 사람이 접고 펼친 묶음 — [파일, 묶음의 종류, 펼쳤나]
        folds = [x for x in v['folds'] if isinstance(x, list) and len(x) == 3 and all(isinstance(s, str) and 0 < len(s) <= 1000 for s in x[:2]) and isinstance(x[2], bool)][:300]
        if folds:
            out['folds'] = folds
    for key in ('tiles', 'lastTiles'):   # 객체 창을 나란히 (S12)
        if v.get(key) in ('cols', 'rows', 'four'):
            out[key] = v[key]
    for key in ('tx', 'ty'):   # 경계의 자리 %
        n = _number(v.get(key), 5, 95)
        if n is not None:
            out[key] = n
    if windows and isinstance(v.get('view'), list):   # 자리마다의 창의 순번, 비면 -1
        out['view'] = [int(n) if (n := _number(x, -1, len(windows) - 1)) is not None else -1 for x in v['view'][:4]]
    for key in ('filesOff', 'outputOff', 'info', 'byName'):
        if v.get(key) is True:
            out[key] = True
    return out


def clean_work(v: Any) -> str:
    """화면이 일에 붙인 표 (S9) — 영문·숫자 40자까지, 아니면 없는 것으로"""
    return v if isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9-]{1,40}', v) else ''


def add(app: Flask, state: AppState, workers: engine.Workers, project_of: Callable[[Any], Any], body: Callable[[], dict[str, Any]]) -> None:
    def remote_off() -> bool:
        """원격 모드(D229)에서는 원격 터미널(remote_terminal)을 켠 때만 (옛 D250) — 작업 프로세스는 터미널보다 좁은 일이라 함께 허용한다"""
        return state.mode == 'remote' and state.config.get('remote_terminal') is not True

    def off_text() -> str:
        return t('원격 모드에서는 분석 공간이 꺼져 있습니다 — 집 PC 의 원격 설정 파일에서 remote_terminal 을 true 로 바꾸면 터미널과 함께 씁니다')

    @app.get('/api/equion/status')
    def api_equion_status() -> Any:
        if remote_off():
            return jsonify(ready=False, problem=off_text())
        return jsonify(engine.status())

    @app.post('/api/equion/call')
    def api_equion_call() -> Any:
        """정한 요청만 (engine.OPS). run·new 는 사용자가 누를 때만, line 은 명령 줄에서 Enter 를 칠 때만 (dry 면 미리보기 — 파일을 바꾸지 않는다)"""
        if remote_off():
            abort(403, description=off_text())
        data = body()
        project = project_of(data.get('p'))
        op = data.get('op')
        try:
            args = engine.check_args(project.root, op if isinstance(op, str) else '', data.get('args') or {})
            if engine.changes_file(op, args) and project.readonly:   # Lectern 프로그램 폴더 안 (D71)
                return jsonify(error=t('보기만 하는 프로젝트라 작업 파일을 고치지 않습니다 — 폴더를 복사해서 여세요'), kind='denied', code='equion_denied'), 403
            worker = workers.get(project.id, project.root)
            result = worker.call(op, args, wait=engine.QUICK_WAIT if engine.quick(op, args) else None, work=clean_work(data.get('work')))
            return jsonify(result=result, equion=worker.info.get('equion'), prompts=worker.info.get('prompts') or {}, quick=worker.info.get('quick') or {})
        except engine.EquionError as exc:
            return jsonify(error=exc.message, kind=exc.kind, code=f'equion_{exc.kind}', detail=exc.detail[-4000:], cells=exc.cells), CODES.get(exc.kind, 500)

    @app.post('/api/equion/look')
    def api_equion_look() -> Any:
        """문서에 적힌 보기 명령 (S5) — 문서를 열 때 저절로 부르므로 앞의 계산을 오래 기다리지 않는다 (busy 면 화면이 나중에 다시)"""
        if remote_off():
            abort(403, description=off_text())
        data = body()
        project = project_of(data.get('p'))
        try:
            worker = workers.get(project.id, project.root)
            return jsonify(result=engine.look(worker, project.root, {k: data[k] for k in ('path', 'text') if k in data}, wait=engine.LOOK_WAIT))
        except engine.EquionError as exc:
            return jsonify(error=exc.message, kind=exc.kind, code=f'equion_{exc.kind}', detail=exc.detail[-4000:]), CODES.get(exc.kind, 500)

    @app.route('/api/equion/lines', methods=['GET', 'POST'])
    def api_equion_lines() -> Any:
        """config.json 의 그 프로젝트 칸에 남는다 — 창마다 포트가 달라 화면의 저장소는 다음 실행에 남지 않는다. bad: equion 이 받지 않은 줄"""
        if remote_off():
            abort(403)
        if request.method == 'GET':
            return jsonify(lines=clean_lines(state.config.project_value(str(project_of(request.args.get('p')).root), 'equion_lines')))
        data = body()
        root = str(project_of(data.get('p')).root)
        line = data.get('line')
        if not isinstance(line, str) or not line.strip() or len(line) > engine.MAX_LINE or '\n' in line or '\r' in line:
            abort(400)
        line = line.strip()
        new = {'line': line, 'bad': True} if data.get('bad') is True else {'line': line}
        state.config.set_project_value(root, 'equion_lines', lambda old: [new, *(x for x in clean_lines(old) if x['line'] != line)][:MAX_LINES])
        return jsonify(lines=clean_lines(state.config.project_value(root, 'equion_lines')))

    @app.post('/api/equion/stop')
    def api_equion_stop() -> Any:
        """하던 일 멈추기 (S9) — work 를 주면 그 일만 (줄 서 있던 것이면 줄에서 뺀다). 파일은 반쯤 쓴 채 남지 않는다. state: none 이면 이미 끝났다"""
        if remote_off():
            abort(403)
        data = body()
        worker = workers.peek(project_of(data.get('p')).id)
        return jsonify(state=worker.cancel(clean_work(data.get('work'))) if worker else 'none')

    @app.get('/api/equion/progress')
    def api_equion_progress() -> Any:
        """맡긴 일의 지금 (S9) — 작업 프로세스를 띄우지 않고, 도는 일을 기다리지도 않는다"""
        if remote_off():
            abort(403)
        worker = workers.peek(project_of(request.args.get('p')).id)
        return jsonify(worker.progress(clean_work(request.args.get('work'))) if worker else {'state': 'none'})

    @app.post('/api/studio/state')
    def api_studio_state() -> Any:
        """그 프로젝트의 분석 공간이 열어 둔 것 — 다음에 켤 때 되살린다 (읽는 것은 프로젝트 정보의 ext — extension.py 의 project_info)"""
        data = body()
        clean = clean_state(data.get('state'))
        state.config.set_project_value(str(project_of(data.get('p')).root), 'studio', lambda _old: clean)
        return jsonify(ok=True)
