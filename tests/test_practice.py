"""따라 해 보기의 연습 폴더 (D242 — lectern/practice.py): 고른 자리에만 만들기 · 덮어쓰지 않기 · 표시 · 처음 상태로는 과정의 파일만"""
import json
from pathlib import Path

import pytest

from lectern import i18n, practice
from lectern.config import Config, value_ok


@pytest.fixture
def parent(tmp_path: Path) -> Path:
    p = tmp_path / '문서'
    p.mkdir()
    return p


def test_create_copies_samples_and_marks(parent):
    made = practice.create(str(parent), 'Lectern 연습')
    assert made == parent / 'Lectern 연습'
    assert (made / 'README.md').is_file() and (made / 'research' / '구리-시장-동향.md').is_file(), '예제 프로젝트'
    assert (made / '따라-해-보기' / '한-줄-편집-연습.md').is_file(), '과정의 연습 파일 — 화면 언어(한국어)의 것'
    assert not (made / '따라-해-보기' / 'en').exists() and not (made / 'tutorial').exists(), '영어 연습 파일은 영어 화면에서만'
    mark = json.loads((made / '.lectern' / 'practice.json').read_text(encoding='utf-8'))
    assert mark['by'] == 'Lectern' and mark['made']
    assert practice.is_practice(made) and not practice.is_practice(parent) and not practice.is_practice('')


def test_create_english(parent, monkeypatch):
    monkeypatch.setattr(i18n, 'language', lambda: 'en')
    made = practice.create(str(parent), 'Lectern practice')
    assert sorted(x.name for x in (made / 'tutorial').iterdir()) == sorted(x.name for x in practice.files_dir('en').iterdir())
    assert (made / 'tutorial' / 'line-edit-practice.md').is_file() and (made / 'tutorial' / 'practice-report.pdf').is_file()
    assert not (made / '따라-해-보기').exists()
    assert practice.course_files('line-edit') == ['tutorial/line-edit-practice.md'], '영어 과정 문서의 files'


def test_create_never_overwrites(parent):
    (parent / '있음').mkdir()
    (parent / '있음' / '내 글.md').write_text('지키는 글', encoding='utf-8')
    with pytest.raises(practice.PracticeError) as e:
        practice.create(str(parent), '있음')
    assert e.value.status == 409
    assert [x.name for x in (parent / '있음').iterdir()] == ['내 글.md'], '이미 있는 폴더에는 아무것도 쓰지 않는다'


@pytest.mark.parametrize('where, name, status', [
    ('relative', '연습', 400),
    ('missing', '연습', 404),
    ('ok', '', 400),
    ('ok', '.숨김', 400),
    ('ok', '끝점.', 400),
    ('ok', 'a/b', 400),
    ('ok', 'a:b', 400),
    ('unc', '연습', 400),
])
def test_create_refuses(parent, where, name, status):
    at = {'relative': '문서', 'missing': str(parent / '없음'), 'ok': str(parent), 'unc': r'\\server\share'}[where]
    with pytest.raises(practice.PracticeError) as e:
        practice.create(at, name)
    assert e.value.status == status
    assert list(parent.iterdir()) == []


def test_create_refuses_program_folder(monkeypatch, parent):
    monkeypatch.setattr(practice, 'is_protected', lambda p: True)
    with pytest.raises(practice.PracticeError) as e:
        practice.create(str(parent), '연습')
    assert e.value.status == 400 and list(parent.iterdir()) == []


def test_course_files_and_sources():
    assert practice.course_files('line-edit') == ['따라-해-보기/한-줄-편집-연습.md']
    assert practice.course_files('first-steps') == []
    assert practice.course_files('ask-explain') == ['따라-해-보기/물음-연습.md', '풀이.md']
    for bad in ['', '../x', 'A', 'a b', 'a/b']:
        with pytest.raises(practice.PracticeError):
            practice.course_files(bad)
    with pytest.raises(practice.PracticeError) as e:
        practice.course_files('no-such-course')
    assert e.value.status == 404
    assert practice.source_of('따라-해-보기/점검-연습.md') == practice.files_dir() / '점검-연습.md'
    assert practice.source_of('tutorial/check-practice.md') == practice.files_dir('en') / 'check-practice.md'
    assert practice.source_of('README.md').name == 'README.md'
    for bad in ['../x.md', '.lectern/practice.json', '없는.md', '', 'research/../../x']:
        assert practice.source_of(bad) is None


def test_every_course_file_has_a_source():
    """과정 문서의 files 와 start 는 예제나 연습 파일에 있다 — 없으면 '처음 상태로' 가 그 파일을 건너뛴다"""
    tut = practice.tutorials_dir()
    ids = json.loads((tut / 'index.json').read_text(encoding='utf-8'))
    assert len(ids) >= 8
    for cid in ids:
        for name in (f'{cid}.md', f'{cid}.en.md'):
            text = (tut / name).read_text(encoding='utf-8')
            head = text.split('---')[1]
            start = next((x.split(':', 1)[1].strip() for x in head.splitlines() if x.startswith('start:')), '')
            assert start and practice.source_of(start), f'{name}: start {start}'
            files = next((x for x in head.splitlines() if x.startswith('files:')), 'files: []')
            for rel in [f.strip() for f in files.split('[', 1)[1].rstrip(']').split(',') if f.strip()]:
                assert practice.source_of(rel), f'{name}: {rel}'


def test_reset_only_course_files(parent):
    made = practice.create(str(parent), '연습')
    doc = made / '따라-해-보기' / '한-줄-편집-연습.md'
    other = made / 'README.md'
    doc.write_text('고친 글', encoding='utf-8')
    other.write_text('내가 고친 README', encoding='utf-8')
    assert practice.reset(str(made), 'line-edit') == ['따라-해-보기/한-줄-편집-연습.md']
    assert doc.read_text(encoding='utf-8') == (practice.files_dir() / '한-줄-편집-연습.md').read_text(encoding='utf-8')
    assert other.read_text(encoding='utf-8') == '내가 고친 README', '과정의 파일이 아닌 것은 그대로'


def test_reset_missing_only(parent):
    made = practice.create(str(parent), '연습')
    expl = made / '풀이.md'
    expl.write_text('내 풀이', encoding='utf-8')
    (made / '따라-해-보기' / '물음-연습.md').unlink()
    assert practice.reset(str(made), 'ask-explain', missing=True) == ['따라-해-보기/물음-연습.md']
    assert expl.read_text(encoding='utf-8') == '내 풀이', '있는 파일은 그대로'


def test_reset_refuses_unmarked(parent):
    (parent / 'p').mkdir()
    with pytest.raises(practice.PracticeError) as e:
        practice.reset(str(parent / 'p'), 'line-edit')
    assert e.value.status == 400
    assert list((parent / 'p').iterdir()) == []


def test_tutor_progress_validation():
    assert value_ok('tutor_progress', {})
    assert value_ok('tutor_progress', {'first-steps': {'at': 3, 'skip': [1, 2]}})
    assert not value_ok('tutor_progress', [])
    assert not value_ok('tutor_progress', {'A B': {'at': 1, 'skip': []}})
    assert not value_ok('tutor_progress', {'x': {'at': -1, 'skip': []}})
    assert not value_ok('tutor_progress', {'x': {'at': 1, 'skip': [0]}})
    assert not value_ok('tutor_progress', {'x': {'at': True, 'skip': []}})
    assert not value_ok('tutor_progress', {f'c{i}': {'at': 1, 'skip': []} for i in range(201)})


def test_api(parent, tmp_path):
    from lectern.server import create_app
    from lectern.state import AppState

    proj = tmp_path / 'proj'
    proj.mkdir()
    (proj / 'a.md').write_text('# 가\n', encoding='utf-8')
    st = AppState(Config(), mode='browser')
    st.open(proj.resolve())
    try:
        c = create_app(st).test_client()
        got = c.get('/api/practice').get_json()
        assert got['dir'] == '' and got['name'] == 'Lectern 연습' and got['parent']
        r = c.post('/api/practice/reset', json={'course': 'line-edit'})
        assert r.status_code == 400, '연습 폴더가 없으면 되돌리지 않는다'
        r = c.post('/api/practice/create', json={'parent': str(parent / '없음'), 'name': '연습'})
        assert r.status_code == 404 and r.get_json()['error']
        r = c.post('/api/practice/create', json={'parent': str(parent), 'name': '연습'})
        assert r.status_code == 200, r.get_json()
        made = Path(r.get_json()['dir'])
        assert made == parent / '연습' and practice.is_practice(made)
        assert c.get('/api/practice').get_json()['dir'] == str(made)
        assert st.config.get('practice_dir') == str(made)
        r = c.post('/api/practice/create', json={'parent': str(parent), 'name': '연습'})
        assert r.status_code == 409
        (made / '따라-해-보기' / '점검-연습.md').write_text('고침', encoding='utf-8')
        r = c.post('/api/practice/reset', json={'course': 'check-with-ai'})
        assert r.get_json() == {'files': ['따라-해-보기/점검-연습.md']}
        assert '[!NOTES]' in (made / '따라-해-보기' / '점검-연습.md').read_text(encoding='utf-8')
        assert c.post('/api/practice/reset', json={'course': '../x'}).status_code == 400
        assert c.post('/api/practice/reset', json={'course': 3}).status_code == 400
        (made / '.lectern' / 'practice.json').unlink()
        assert c.get('/api/practice').get_json()['dir'] == '', '표시가 없어진 폴더는 연습 폴더가 아니다'
    finally:
        st.close()


# ---- 과정 문서의 짜임 (D244 — 22과정. 화면은 tutor.js·tutordata.js 가 읽는다) -------------------------------------

KINDS = {'open', 'overview', 'view', 'event', 'paste', 'pastes', 'paste-to', 'saved', 'click', 'key', 'sidebar', 'panel', 'group', 'find', 'search',
         'terminal', 'terminals', 'busy', 'dom', 'nodom', 'text', 'lint', 'asks', 'contains', 'lacks', 'changed', 'edited', 'clipped'}
NOTE = {'ko': ('확인', '힌트', '보여 줘', '넣기', '열기'), 'en': ('check', 'hint', 'show', 'put', 'open')}


def _course(name: str) -> tuple[dict, list[dict]]:
    """과정 문서 → (맨 앞 설정, 과제들 [{checks: [(kind, rest)], notes: {키: 값}}])"""
    import re
    text = (practice.tutorials_dir() / name).read_text(encoding='utf-8')
    m = re.match(r'---\n(.*?)\n---\n', text, re.S)
    assert m, f'{name}: 맨 앞 설정'
    front = dict(re.match(r'([a-z]+):\s*(.*)$', x).groups() for x in m.group(1).splitlines() if x.strip())
    lang = 'en' if name.endswith('.en.md') else 'ko'
    steps = []
    for line in text[m.end():].splitlines():
        if line.startswith('- [ ] '):
            steps.append({'checks': [], 'notes': {}})
            continue
        note = re.match(r'\s+<!-- ([^:]+): (.*) -->$', line)
        if note and steps:
            key, val = note.groups()
            assert key in NOTE[lang], f'{name}: 모르는 주석 {key}'
            if key == NOTE[lang][0]:
                kind, _, rest = val.strip().partition(' ')
                steps[-1]['checks'].append((kind, rest.strip()))
            else:
                steps[-1]['notes'][NOTE[lang].index(key)] = val
        else:
            assert '<!--' not in line, f'{name}: 주석은 과제 아래에 한 줄씩 — {line}'
    return front, steps


def test_courses_are_whole():
    """모든 과정: 두 언어가 같은 과제·같은 확인 (값만 다름), 아는 확인만, 설명서 쪽·가이드·연습 파일이 있다"""
    import re
    tut = practice.tutorials_dir()
    ids = json.loads((tut / 'index.json').read_text(encoding='utf-8'))
    assert len(ids) == 22 and len(set(ids)) == 22
    manual = tut.parent / 'manual'
    pages = {re.match(r'([\d.]+)-', p.name).group(1) for p in manual.glob('*.md') if re.match(r'[\d.]+-', p.name)}
    guides = {p.name[:2] for p in (practice.samples_dir() / 'guide').glob('[0-9][0-9]-*.md')}
    for cid in ids:
        ko, ko_steps = _course(f'{cid}.md')
        en, en_steps = _course(f'{cid}.en.md')
        assert ko['group'] == en['group'] in ('basic', 'ai'), cid
        assert ko['minutes'] == en['minutes'] and ko.get('requests') == en.get('requests') and ko.get('manual') == en.get('manual'), cid
        assert (ko['group'] == 'ai') == bool(ko.get('requests')), f'{cid}: AI 과정만 AI 요청 수'
        assert ko.get('manual') in pages, f'{cid}: 설명서 쪽 {ko.get("manual")}'
        for g in re.findall(r'\d+', ko.get('guide', '')):
            assert g.zfill(2) in guides, f'{cid}: 가이드 {g}'
        assert ko.get('guide') == en.get('guide'), cid
        assert [[k for k, _ in s['checks']] for s in ko_steps] == [[k for k, _ in s['checks']] for s in en_steps], f'{cid}: 두 언어의 확인이 다르다'
        assert [sorted(s['notes']) for s in ko_steps] == [sorted(s['notes']) for s in en_steps], f'{cid}: 두 언어의 주석이 다르다'
        for name, front, steps in ((f'{cid}.md', ko, ko_steps), (f'{cid}.en.md', en, en_steps)):
            assert steps, name
            files = [f.strip() for f in front.get('files', '[]').strip('[]').split(',') if f.strip()]
            for s in steps:
                for kind, rest in s['checks']:
                    assert kind in KINDS, f'{name}: 모르는 확인 {kind}'
                    if kind in ('contains', 'lacks', 'changed', 'edited', 'open', 'saved'):
                        path = rest.split(' ', 1)[0]
                        made = kind == 'changed' or (kind in ('open', 'contains') and any(path == x for x in ('research/구리-발표.md', 'research/copper-deck.md', '따라-해-보기/내-문체-초안.md', 'tutorial/voice-draft.md')))
                        assert made or practice.source_of(path), f'{name}: 없는 파일 {path}'
                        if kind in ('contains', 'lacks'):
                            re.compile(rest.split(' ', 1)[1])
                            if kind == 'lacks' or path in files:
                                assert path in files, f'{name}: 고치는 파일 {path} 은 files 에 — 처음 상태로 되돌리게'
                    if kind in ('paste', 'text', 'find', 'search'):
                        re.compile(rest.split(' ', 1)[-1])
                if s['notes'].get(4):
                    assert practice.source_of(s['notes'][4]) or s['notes'][4] in ('따라-해-보기/내-문체-초안.md', 'tutorial/voice-draft.md'), name
            for f in files:
                assert practice.source_of(f), f'{name}: files {f}'
