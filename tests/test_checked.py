"""확인 (D236): .lectern/checked.md 에 적고 걷기, 지문(형광펜·물음·줄 끝 빈칸은 보지 않음), 확인 뒤 바뀜·없음, 지키는 것"""
from pathlib import Path

import pytest

from lectern import checked
from lectern.editing import EditError


def doc(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode('utf-8'))


def test_fingerprint_ignores_marks_and_spacing():
    base = checked.fingerprint('# 가\n\n본문 물음\n')
    assert checked.fingerprint('# 가\r\n\r\n본문 <mark class="ask">물음</mark>  \r\n\r\n') == base
    assert checked.fingerprint('# 가\n\n<mark class="green">본문</mark> 물음') == base
    assert checked.fingerprint('# 가\n\n본문  물음\n') != base   # 줄 안의 빈칸은 글이다
    assert len(base) == 12


def test_entries_of_reads_only_lectern_lines():
    text = ('# 확인한 문서\n\n- 2026-12-16 · a1b2c3d4e5f6 · [a.md](<a.md>)\n- 사람이 적은 줄\n'
            '- 2026-12-17 · 0123456789ab · [띄운 이름.md](<폴더/띄운 이름.md>)\n- 2026-12-18 · ffffffffffff · [a.md](<a.md>)\n')
    assert checked.entries_of(text) == [{'path': 'a.md', 'at': '2026-12-18', 'fp': 'ffffffffffff'},
                                        {'path': '폴더/띄운 이름.md', 'at': '2026-12-17', 'fp': '0123456789ab'}]


def test_name_with_brackets(tmp_path):
    root = tmp_path.resolve()
    doc(root, 'a[1].md', '# 에이\n')
    assert checked.set_checked(root, 'a[1].md', True)['items'][0]['path'] == 'a[1].md'   # D260 과 함께 고침 — 적고도 읽지 못했다


def test_set_and_state(tmp_path):
    root = tmp_path.resolve()
    doc(root, 'research/구리 동향.md', '# 구리\n\n본문 물음\n')
    doc(root, 'b.md', '# 비\n')
    assert checked.state_of(root) == {'path': '.lectern/checked.md', 'exists': False, 'items': []}
    r = checked.set_checked(root, 'research/구리 동향.md', True, today='2026-12-16')
    assert r['items'] == [{'path': 'research/구리 동향.md', 'at': '2026-12-16', 'state': 'ok'}]
    checked.set_checked(root, 'b.md', True, today='2026-12-16')
    file = root / '.lectern' / 'checked.md'
    text = file.read_text(encoding='utf-8')
    assert text.startswith('# ') and '- 2026-12-16 · ' in text and '[research/구리 동향.md](<research/구리 동향.md>)' in text

    doc(root, 'research/구리 동향.md', '# 구리\n\n본문 <mark class="ask">물음</mark>\n')
    assert checked.state_of(root)['items'][0]['state'] == 'ok', '물음을 달아도 그대로'
    doc(root, 'research/구리 동향.md', '# 구리\n\n고친 본문\n')
    assert checked.state_of(root)['items'][0]['state'] == 'changed'
    (root / 'b.md').unlink()
    assert checked.state_of(root)['items'][1] == {'path': 'b.md', 'at': '2026-12-16', 'state': 'missing'}

    r = checked.set_checked(root, 'research/구리 동향.md', True, today='2026-12-20')   # 다시 확인 — 그 줄을 새로 (차례는 끝으로)
    assert [(i['path'], i['at'], i['state']) for i in r['items']] == [('b.md', '2026-12-16', 'missing'), ('research/구리 동향.md', '2026-12-20', 'ok')]
    with open(file, 'a', encoding='utf-8', newline='') as f:
        f.write('\n사람이 덧붙인 말\n')
    r = checked.set_checked(root, 'b.md', False)
    assert [i['path'] for i in r['items']] == ['research/구리 동향.md']
    assert '사람이 덧붙인 말' in file.read_text(encoding='utf-8'), '사람이 적은 줄은 그대로'
    assert text.count('\r\n') == 0


def test_refuses(tmp_path):
    root = tmp_path.resolve()
    doc(root, 'a.md', '# 가\n')
    doc(root, 'code.py', 'x = 1\n')
    doc(root, '.hidden/b.md', '# 숨김\n')
    for rel in ('없는.md', 'code.py', '../a.md', '.hidden/b.md', ''):
        with pytest.raises(EditError) as e:
            checked.set_checked(root, rel, True)
        assert e.value.status == 404, rel
    assert not (root / '.lectern').exists(), '확인할 수 없으면 폴더도 만들지 않는다'
    assert checked.set_checked(root, 'a.md', False)['exists'] is False, '없는 것을 걷기는 아무것도 쓰지 않는다'
    assert not (root / '.lectern').exists()


def test_api(tmp_path):
    from lectern.config import Config
    from lectern.server import create_app
    from lectern.state import AppState

    root = tmp_path / 'proj'
    doc(root, 'a.md', '# 가\n')
    st = AppState(Config(), mode='browser')
    st.open(root.resolve())
    try:
        c = create_app(st).test_client()
        assert c.get(f'/api/checked?p={st.active}').get_json() == {'path': '.lectern/checked.md', 'exists': False, 'items': []}
        r = c.post('/api/checked', json={'p': st.active, 'path': 'a.md', 'on': True})
        assert r.status_code == 200, r.get_json()
        assert [(i['path'], i['state']) for i in r.get_json()['items']] == [('a.md', 'ok')]
        r = c.post('/api/checked', json={'p': st.active, 'path': '없는.md', 'on': True})
        assert r.status_code == 404 and r.get_json()['error']
        r = c.post('/api/checked', json={'p': st.active, 'path': 'a.md', 'on': False})
        assert r.get_json()['items'] == []
    finally:
        st.close()
