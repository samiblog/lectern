"""별표 (D260): .lectern/stars.md 에 달고 떼기, 사람이 적은 줄은 그대로, 옮기거나 지운 것, 이름 바꾸기를 따라가기, 지키는 것"""
from pathlib import Path

import pytest

from lectern import paths, stars
from lectern.editing import EditError


def put(root: Path, rel: str, text: str = '# 글\n') -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode('utf-8'))


def item(path: str, kind: str = 'file', state: str = 'ok') -> dict[str, str]:
    return {'path': path, 'type': kind, 'state': state}


def body(root: Path) -> str:
    return (root / '.lectern' / 'stars.md').read_bytes().decode('utf-8')


def test_reading_lines():
    text = ('# 별표\n\n> 설명\n\n- [보고서/최종.md](<보고서/최종.md>)\n- [조사/](<조사/>)\n* [a[1].md](<a[1].md>)\n'
            '- [손으로](./data/b.csv)\n- 그냥 적은 줄\n- [두 번](<조사/>)\n- [딴 글](<c.md>) 뒤에 글\r\n')
    assert stars.paths_of(text) == {'보고서/최종.md': False, '조사': True, 'a[1].md': False, 'data/b.csv': False}


def test_nothing_is_made_until_a_star(tmp_path):
    root = tmp_path.resolve()
    put(root, 'a.md')
    assert stars.state_of(root) == {'path': '.lectern/stars.md', 'exists': False, 'items': []}
    assert stars.set_stars(root, ['a.md'], False)['items'] == []          # 떼기는 파일을 만들지 않는다
    assert not (root / '.lectern').exists()


def test_star_and_unstar(tmp_path):
    root = tmp_path.resolve()
    put(root, '보고서/최종 보고서.md')
    put(root, '조사/구리.md')
    before = (root / '보고서/최종 보고서.md').read_bytes()
    r = stars.set_stars(root, ['보고서/최종 보고서.md', '조사/'], True)
    assert r == {'path': '.lectern/stars.md', 'exists': True, 'items': [item('보고서/최종 보고서.md'), item('조사', 'dir')]}
    assert body(root).startswith('# ') and body(root).endswith(
        '\n\n- [보고서/최종 보고서.md](<보고서/최종 보고서.md>)\n- [조사/](<조사/>)\n')
    assert (root / '보고서/최종 보고서.md').read_bytes() == before          # 문서는 그대로
    text = body(root)
    stars.set_stars(root, ['조사'], True)                                   # 이미 있는 것은 그대로
    assert body(root) == text
    assert stars.set_stars(root, ['보고서/최종 보고서.md'], False)['items'] == [item('조사', 'dir')]
    assert stars.set_stars(root, ['조사'], False)['items'] == []
    assert stars.set_stars(root, ['조사'], True)['items'] == [item('조사', 'dir')]
    assert body(root).count('\n\n\n') == 0 and body(root).endswith('\n\n- [조사/](<조사/>)\n')


def test_human_lines_stay(tmp_path):
    root = tmp_path.resolve()
    for rel in ('a.md', 'b.md', 'c.md'):
        put(root, rel)
    file = root / '.lectern' / 'stars.md'
    file.parent.mkdir()
    file.write_bytes('# 내 별표\r\n\r\n먼저 볼 것\r\n\r\n- [에이](a.md)\r\n- 메모 한 줄\r\n'.encode('utf-8'))
    assert stars.state_of(root)['items'] == [item('a.md')]
    stars.set_stars(root, ['b.md'], True)
    assert body(root) == '# 내 별표\r\n\r\n먼저 볼 것\r\n\r\n- [에이](a.md)\r\n- 메모 한 줄\r\n\r\n- [b.md](<b.md>)\r\n'
    stars.set_stars(root, ['a.md'], False)
    assert body(root) == '# 내 별표\r\n\r\n먼저 볼 것\r\n\r\n- 메모 한 줄\r\n\r\n- [b.md](<b.md>)\r\n'


def test_moved_and_deleted_stay_until_unstarred(tmp_path):
    root = tmp_path.resolve()
    put(root, 'a.md')
    put(root, '조사/b.md')
    stars.set_stars(root, ['a.md', '조사'], True)
    (root / 'a.md').unlink()
    (root / '조사/b.md').unlink()
    (root / '조사').rmdir()
    assert stars.state_of(root)['items'] == [item('a.md', 'file', 'missing'), item('조사', 'dir', 'missing')]
    assert stars.set_stars(root, ['a.md'], False)['items'] == [item('조사', 'dir', 'missing')]   # 없는 것도 뗄 수 있다


def test_rename_follows(tmp_path):
    root = tmp_path.resolve()
    put(root, '보고서/초안.md')
    put(root, 'b.md')
    stars.renamed(root, 'b.md', 'c.md')                                     # 별표가 없으면 아무 일도
    assert not (root / '.lectern').exists()
    stars.set_stars(root, ['보고서/초안.md', 'b.md'], True)
    (root / '보고서/초안.md').rename(root / '보고서/최종.md')
    stars.renamed(root, '보고서/초안.md', '보고서/최종.md')
    assert stars.state_of(root)['items'] == [item('보고서/최종.md'), item('b.md')]


def test_only_inside_the_project(tmp_path):
    root = (tmp_path / 'p').resolve()
    put(root, 'a.md')
    put(root, '.숨김/b.md')
    put(tmp_path, '밖.md')
    for bad in ('../밖.md', '.숨김/b.md', '없는.md', 'C:/Windows/win.ini', '//server/share/x.md'):
        with pytest.raises(EditError) as e:
            stars.set_stars(root, ['a.md', bad], True)
        assert e.value.status == 404
    with pytest.raises(EditError):
        stars.set_stars(root, ['', '/'], True)
    assert not (root / '.lectern').exists()                                 # 하나라도 안 되면 아무것도 쓰지 않는다


def test_protected_folder(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    put(root, 'a.md')
    monkeypatch.setattr(paths, 'is_protected', lambda p: True)
    with pytest.raises(EditError) as e:
        stars.set_stars(root, ['a.md'], True)
    assert e.value.status == 403 and not (root / '.lectern').exists()


def test_too_many(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    monkeypatch.setattr(stars, 'MAX_ITEMS', 2)
    for rel in ('a.md', 'b.md', 'c.md'):
        put(root, rel)
    stars.set_stars(root, ['a.md', 'b.md'], True)
    with pytest.raises(EditError) as e:
        stars.set_stars(root, ['c.md'], True)
    assert e.value.status == 400 and len(stars.state_of(root)['items']) == 2
