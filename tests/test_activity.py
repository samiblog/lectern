"""한 일 (D218) — lectern/activity.py 와 GET /api/activity: 파일 날짜, Claude Code 의 요청·대화 기록, 연 프로젝트만, 쓰는 것 없음."""
from __future__ import annotations

import json
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from conftest import write

from lectern import activity
from lectern.config import Config
from lectern.scanner import DEFAULT_EXCLUDE_DIRS
from lectern.server import create_app
from lectern.state import AppState

TODAY = date.today().isoformat()


def ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')


def today_at(h: int, m: int = 0) -> datetime:
    d = date.today()
    return datetime(d.year, d.month, d.day, h, m)


def snapshot(root: Path) -> dict[str, tuple[int, int]]:
    return {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in root.rglob('*') if p.is_file()}


# ---- 기간 ------------------------------------------------------------------------

def test_day_range_is_local_days_end_inclusive():
    since, until = activity.day_range('2026-11-24', '2026-11-28')
    assert since == ms(datetime(2026, 11, 24))
    assert until == ms(datetime(2026, 11, 29))
    assert activity.day_range('2026-11-28', None) == (ms(datetime(2026, 11, 28)), ms(datetime(2026, 11, 29)))
    assert activity.day_range('2026-11-28', '2026-11-24') == (since, until)   # 거꾸로 주어도


@pytest.mark.parametrize('a,b', [('어제', None), ('2026-13-01', None), ('2024-01-01', '2026-01-01'), (None, None)])
def test_day_range_rejects_bad_input(a, b):
    with pytest.raises((ValueError, TypeError)):
        activity.day_range(a, b)


# ---- 파일 날짜 ---------------------------------------------------------------------

def test_scan_files_follows_tree_rules(tmp_path):
    root = tmp_path / 'proj'
    write(root / '보고서.md')
    write(root / 'docs' / '그림.png', 'x')
    write(root / '.hidden.md')
    write(root / '.lectern' / 'notes.md')
    write(root / 'node_modules' / 'x.md')
    write(root / 'dist' / 'y.md')
    since, until = activity.day_range(TODAY, TODAY)
    got = {f['path']: f for f in activity.scan_files(root, DEFAULT_EXCLUDE_DIRS, since, until, None)['files']}
    assert set(got) == {'보고서.md', 'docs/그림.png'}
    f = got['보고서.md']
    assert f['changed'] and since <= f['changed'] < until
    if os.name == 'nt':
        assert f['made'] and since <= f['made'] < until and f['copied'] is False


def test_scan_files_range_and_copied(tmp_path):
    root = tmp_path / 'proj'
    old = write(root / '옛.md')
    yesterday = datetime.combine(date.today() - timedelta(days=1), datetime.min.time()) + timedelta(hours=12)
    os.utime(old, (yesterday.timestamp(), yesterday.timestamp()))   # 만든 날은 오늘, 고친 날은 어제 — 복사해 온 파일처럼
    since, until = activity.day_range(TODAY, TODAY)
    files = activity.scan_files(root, DEFAULT_EXCLUDE_DIRS, since, until, None)['files']
    if os.name == 'nt':
        assert [(f['path'], f['changed'], f['copied']) for f in files] == [('옛.md', None, True)]
    y = (date.today() - timedelta(days=1)).isoformat()
    since, until = activity.day_range(y, y)
    files = activity.scan_files(root, DEFAULT_EXCLUDE_DIRS, since, until, None)['files']
    assert [(f['path'], f['made']) for f in files] == [('옛.md', None)] and files[0]['changed'] == ms(yesterday)
    since, until = activity.day_range('2020-01-01', '2020-01-02')
    assert activity.scan_files(root, DEFAULT_EXCLUDE_DIRS, since, until, None)['files'] == []


def test_scan_files_titles_from_memory_only(tmp_path, monkeypatch):
    from lectern.titlecache import TitleCache
    root = tmp_path / 'proj'
    doc = write(root / 'a.md', '# 진짜 제목\n')
    cache = TitleCache(root, tmp_path / 'cfg')
    cache.put('a.md', doc.stat(), ('기억한 제목', False))
    write(root / 'a.md', '# 바뀐 제목\n\n더\n')   # 그 뒤 바뀌어도 마지막으로 기억한 제목 (파일을 열지 않는다)
    opened = []
    real_open = open
    monkeypatch.setattr('builtins.open', lambda *a, **k: (opened.append(str(a[0])), real_open(*a, **k))[1])
    since, until = activity.day_range(TODAY, TODAY)
    files = activity.scan_files(root, DEFAULT_EXCLUDE_DIRS, since, until, cache)['files']
    assert files[0]['title'] == '기억한 제목'
    assert not [p for p in opened if p.endswith('a.md')]


# ---- Claude Code 의 기록 ----------------------------------------------------------------

def line(obj, compact=True) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':') if compact else None) + '\n'


def user(text, at, cwd, sid, **extra):
    return {'parentUuid': None, 'isSidechain': False, 'userType': 'external', 'cwd': cwd, 'sessionId': sid, 'type': 'user',
            'message': {'role': 'user', 'content': text}, 'timestamp': iso_z(at), 'origin': {'kind': 'human'}, **extra}


def wrote(path, at, cwd, sid, kind='create'):
    result = {'type': kind, 'filePath': str(path), 'content': '비밀 본문', 'structuredPatch': []} if kind in ('create', 'update') else \
        {'filePath': str(path), 'oldString': 'a', 'newString': 'b', 'structuredPatch': [], 'originalFile': '비밀'}
    return {'type': 'user', 'cwd': cwd, 'sessionId': sid, 'timestamp': iso_z(at),
            'message': {'role': 'user', 'content': [{'type': 'tool_result', 'tool_use_id': 'toolu_1', 'content': '비밀 결과'}]}, 'toolUseResult': result}


@pytest.fixture
def claude(tmp_path):
    """가짜 개인 폴더: 프로젝트 셋(과제·과제-다른·밖)의 대화 기록과 요청 기록"""
    home = tmp_path / 'home'
    root = tmp_path / '과제'
    write(root / '보고서.md')
    write(root / 'sub' / 'x.md')
    other = tmp_path / '과제-다른'   # 대화 기록 폴더 이름이 '과제' 와 겹친다 (한글은 모두 '-')
    other.mkdir()
    base = home / '.claude'
    enc = activity._enc(str(root))
    d = base / 'projects' / enc
    d.mkdir(parents=True)
    cwd = str(root)
    s1 = 'aaaa1111-0000-0000-0000-000000000001'
    with open(d / f'{s1}.jsonl', 'w', encoding='utf-8') as fh:
        fh.write(line({'type': 'queue-operation', 'operation': 'enqueue', 'timestamp': iso_z(today_at(9)), 'sessionId': s1}))
        fh.write(line(user('보고서 초안을 써 줘', today_at(9, 5), cwd, s1, promptSource='typed')))
        fh.write(line({'type': 'assistant', 'cwd': cwd, 'sessionId': s1, 'timestamp': iso_z(today_at(9, 6)),
                       'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': 'Claude 의 답 — 읽지 않는다'},
                                                                    {'type': 'tool_use', 'name': 'Write', 'input': {'file_path': str(root / '보고서.md'), 'content': '본문'}}]}}))
        fh.write(line(wrote(root / '보고서.md', today_at(9, 7), cwd, s1, 'create')))
        fh.write(line(wrote(root / '보고서.md', today_at(9, 30), cwd, s1, 'edit')))
        fh.write(line(wrote(root / '없어진.md', today_at(9, 31), cwd, s1, 'create')))
        fh.write(line(wrote(root / '.claude' / 'settings.local.json', today_at(9, 32), cwd, s1, 'create')))
        fh.write(line(wrote(tmp_path / '밖' / 'a.md', today_at(9, 33), cwd, s1, 'create')))
        fh.write(line(wrote(root / 'node_modules' / 'p' / 'i.js', today_at(9, 34), cwd, s1, 'create')))
        fh.write(line(user('<task-notification>\n<task-id>x</task-id>', today_at(9, 40), cwd, s1, origin={'kind': 'task-notification'})))
        fh.write(line(user('<command-name>/clear</command-name>', today_at(9, 41), cwd, s1)))
        fh.write(line(user('이어 쓰기 요약', today_at(9, 42), cwd, s1, isCompactSummary=True)))
        fh.write(line(user('안쪽 메시지', today_at(9, 43), cwd, s1, isMeta=True)))
        fh.write(line(user([{'type': 'text', 'text': '그림도 넣어 줘'}, {'type': 'image', 'source': {}}], today_at(10), cwd, s1), compact=False))
        fh.write(line({'type': 'ai-title', 'aiTitle': '보고서 초안 쓰기', 'sessionId': s1}))
        fh.write(line({'type': 'custom-title', 'customTitle': '해운 보고서', 'sessionId': s1}))
    sub = d / s1 / 'subagents'
    sub.mkdir(parents=True)
    (sub / 'agent-1.jsonl').write_text(line(wrote(root / 'sub' / 'x.md', today_at(9, 50), cwd, s1, 'edit')), encoding='utf-8')
    s2 = 'bbbb2222-0000-0000-0000-000000000002'   # 하위 폴더에서 띄운 세션 (옛 판 — origin 이 없다)
    old_user = user('하위에서 시킨 일', today_at(11), str(root / 'sub'), s2)
    del old_user['origin']
    (base / 'projects' / f'{enc}-sub').mkdir()
    (base / 'projects' / f'{enc}-sub' / f'{s2}.jsonl').write_text(line(old_user), encoding='utf-8')
    s3 = 'cccc3333-0000-0000-0000-000000000003'   # 이름이 겹친 다른 폴더의 세션
    od = base / 'projects' / activity._enc(str(other))
    od.mkdir(exist_ok=True)
    (od / f'{s3}.jsonl').write_text(line(user('다른 폴더의 비밀 요청', today_at(12), str(other), s3)), encoding='utf-8')
    hist = [
        {'display': '보고서 초안을 써 줘', 'pastedContents': {'1': {'content': '붙여 넣은 비밀'}}, 'timestamp': ms(today_at(9, 5)), 'project': cwd, 'sessionId': s1},
        {'display': '지난달에 시킨 일', 'pastedContents': {}, 'timestamp': ms(today_at(8)), 'project': cwd, 'sessionId': 'dddd4444-old'},   # 대화 기록이 지워진 세션
        {'display': '/clear', 'pastedContents': {}, 'timestamp': ms(today_at(8, 1)), 'project': cwd, 'sessionId': 'dddd4444-old'},
        {'display': '세션 없는 옛 요청', 'pastedContents': {}, 'timestamp': ms(today_at(7)), 'project': cwd},
        {'display': '다른 폴더 요청', 'pastedContents': {}, 'timestamp': ms(today_at(8)), 'project': str(other), 'sessionId': s3},
    ]
    (base / 'history.jsonl').write_text(''.join(line(h) for h in hist), encoding='utf-8')
    activity._sessions.clear()
    activity._history.update(sig=None, rows=[])
    return {'home': home, 'root': root, 'other': other, 's1': s1, 's2': s2, 's3': s3}


def test_claude_sessions_reads_only_this_project(claude):
    since, until = activity.day_range(TODAY, TODAY)
    got = {s['id']: s for s in activity.claude_sessions(claude['root'], DEFAULT_EXCLUDE_DIRS, since, until, home=claude['home'])}
    assert claude['s3'] not in got   # 이름이 겹친 다른 폴더
    s1 = got[claude['s1']]
    assert s1['title'] == '해운 보고서'   # 사람이 붙인 제목이 먼저
    assert [p['text'] for p in s1['prompts']] == ['보고서 초안을 써 줘', '그림도 넣어 줘']   # 알림·명령·요약·안쪽 메시지는 뺀다
    assert [(w['path'], w['op'], w['gone']) for w in s1['writes']] == [
        ('보고서.md', 'create', False), ('보고서.md', 'edit', False), ('없어진.md', 'create', True), ('sub/x.md', 'edit', False)]   # 숨김·밖·제외 폴더는 뺀다, 하위 에이전트도
    assert s1['where'] == '' and s1['older'] is False
    s2 = got[claude['s2']]
    assert s2['where'] == 'sub' and [p['text'] for p in s2['prompts']] == ['하위에서 시킨 일']
    older = got['dddd4444-old']
    assert older['older'] is True and older['title'] is None and [p['text'] for p in older['prompts']] == ['지난달에 시킨 일']
    loose = [s for s in got.values() if s['id'].startswith('h:')]
    assert [p['text'] for s in loose for p in s['prompts']] == ['세션 없는 옛 요청']
    text = json.dumps(list(got.values()), ensure_ascii=False)
    for secret in ('비밀', 'Claude 의 답', '붙여 넣은'):
        assert secret not in text


def test_claude_sessions_range_and_cache(claude):
    y = (date.today() - timedelta(days=1)).isoformat()
    since, until = activity.day_range(y, y)
    assert activity.claude_sessions(claude['root'], DEFAULT_EXCLUDE_DIRS, since, until, home=claude['home']) == []
    since, until = activity.day_range(TODAY, TODAY)
    first = activity.claude_sessions(claude['root'], DEFAULT_EXCLUDE_DIRS, since, until, home=claude['home'])
    n = len(activity._sessions)
    again = activity.claude_sessions(claude['root'], DEFAULT_EXCLUDE_DIRS, since, until, home=claude['home'])
    assert again == first and len(activity._sessions) == n


def test_claude_records_missing_or_broken(tmp_path, claude):
    since, until = activity.day_range(TODAY, TODAY)
    assert activity.claude_sessions(tmp_path / '없음', DEFAULT_EXCLUDE_DIRS, since, until, home=tmp_path / 'nohome') == []
    f = next((claude['home'] / '.claude' / 'projects' / activity._enc(str(claude['root']))).glob('*.jsonl'))
    with open(f, 'a', encoding='utf-8') as fh:
        fh.write('{깨진 줄\n')
        fh.write('[1, 2]\n')
        fh.write(line(user('깨진 줄 뒤의 요청', today_at(13), str(claude['root']), claude['s1'])))
    got = {s['id']: s for s in activity.claude_sessions(claude['root'], DEFAULT_EXCLUDE_DIRS, since, until, home=claude['home'])}
    assert got[claude['s1']]['prompts'][-1]['text'] == '깨진 줄 뒤의 요청'


# ---- 모으기·API ------------------------------------------------------------------------

@pytest.fixture
def two(tmp_path, claude, monkeypatch):
    """탭 하나(과제)와 최근 목록의 닫힌 프로젝트 하나, 개인 폴더는 가짜"""
    monkeypatch.setenv('LECTERN_HOME', str(claude['home']))
    closed = tmp_path / '닫힌'
    write(closed / '닫힌 문서.md')
    st = AppState(Config(), mode='browser')
    st.open(claude['root'])
    st.config.add_recent(str(closed))
    st.config.add_recent(str(tmp_path / '지운 폴더'))
    yield st, claude, closed
    st.close()


def test_collect_tab_and_all(two):
    st, claude, closed = two
    since, until = activity.day_range(TODAY, TODAY)
    one = activity.collect(st, since, until, st.active)
    assert [p['name'] for p in one['projects']] == ['과제'] and one['claude'] is True
    p = one['projects'][0]
    assert p['tab'] == st.active and {f['path'] for f in p['files']} >= {'보고서.md', 'sub/x.md'}
    assert claude['s1'] in {s['id'] for s in p['sessions']}
    every = activity.collect(st, since, until)
    names = [p['name'] for p in every['projects']]
    assert names[0] == '과제' and '닫힌' in names and '지운 폴더' in names
    gone = next(p for p in every['projects'] if p['name'] == '지운 폴더')
    assert gone['error'] == 'missing'
    shut = next(p for p in every['projects'] if p['name'] == '닫힌')
    assert shut['tab'] is None and [f['path'] for f in shut['files']] == ['닫힌 문서.md'] and shut['sessions'] == []


def test_collect_without_claude_records(two):
    st, claude, closed = two
    st.config.update_client({'activity_claude': False})
    since, until = activity.day_range(TODAY, TODAY)
    got = activity.collect(st, since, until, st.active)
    assert got['claude'] is False and got['projects'][0]['sessions'] == []


def test_collect_skips_protected_program_folder(two, monkeypatch):
    st, claude, closed = two
    from lectern import paths
    monkeypatch.setattr(paths, 'is_protected', lambda p: Path(p) == closed)
    since, until = activity.day_range(TODAY, TODAY)
    assert '닫힌' not in [p['name'] for p in activity.collect(st, since, until)['projects']]


def test_collect_slow_folder_does_not_wait(two, monkeypatch):
    st, claude, closed = two
    real = activity._one

    def slow(root, *a):
        if root == closed:
            time.sleep(1.5)
        return real(root, *a)
    monkeypatch.setattr(activity, '_one', slow)
    monkeypatch.setattr(activity, 'READ_WAIT', 0.5)
    since, until = activity.day_range(TODAY, TODAY)
    started = time.monotonic()
    got = {p['name']: p for p in activity.collect(st, since, until)['projects']}
    assert time.monotonic() - started < 1.4
    assert got['닫힌']['error'] == 'slow' and 'files' in got['과제']


def test_api_activity(two):
    st, claude, closed = two
    client = create_app(st).test_client()
    before = snapshot(claude['root']) | snapshot(closed)
    r = client.get(f'/api/activity?from={TODAY}&to={TODAY}&p={st.active}')
    assert r.status_code == 200 and [p['name'] for p in r.get_json()['projects']] == ['과제']
    r = client.get(f'/api/activity?from={TODAY}&to={TODAY}')
    assert len(r.get_json()['projects']) == 3
    assert client.get('/api/activity?from=bad&to=bad').status_code == 400
    assert client.get(f'/api/activity?from={TODAY}&to={TODAY}&p=nope').status_code == 404
    assert snapshot(claude['root']) | snapshot(closed) == before   # 쓰는 것이 없다
    cfg = Path(st.config.path)
    assert not (cfg.parent / 'activity').exists()


def test_retired_work_settings_do_not_stop_saving(tmp_path):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps({'work_kind': 'work', 'docs_kind': 'work', 'settings_section': 'work', 'doc_kinds': ['pdf', 'work'],
                                'work_folders': ['C:\\x'], 'work_home': 'C:\\y', 'work_alerts': False}), encoding='utf-8')
    cfg = Config(path)
    assert cfg.load_error is None
    assert (cfg.get('work_kind'), cfg.get('docs_kind'), cfg.get('settings_section'), cfg.get('doc_kinds')) == ('tasks', 'all', 'general', ['pdf'])
    cfg.update_client({'theme': 'notion'})
    saved = json.loads(path.read_text(encoding='utf-8'))
    assert 'work_folders' not in saved and 'work_home' not in saved and 'work_alerts' not in saved
    assert saved['activity_claude'] is True
