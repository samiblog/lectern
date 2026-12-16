"""문서 속 형광펜·물음·할 일 (D143·D235)과 풀이 문서"""
from lectern.config import Config
from lectern.marks import MAX_PER_DOC, mark_solved, marks_of, solutions_of
from lectern.server import create_app
from lectern.state import AppState


def test_marks_and_tasks():
    text = ('# 글\n\n가 <mark>노랑</mark> 와 <mark class="green">**초록** 말</mark>\n\n'
            '- [ ] 열린 일\n- [x] 끝낸 일\n> - [ ] 인용 안의 일\n  - [ ] 들여쓴 일\n')
    got = marks_of(text)
    assert got['marks'] == [{'line': 3, 'color': '', 'text': '노랑'}, {'line': 3, 'color': 'green', 'text': '초록 말'}]
    assert [t['line'] for t in got['tasks']] == [5, 7, 8] and got['tasks'][0]['text'] == '열린 일'
    assert got['more'] is False


def test_code_is_not_read():
    text = ('```\n<mark>코드 안</mark>\n- [ ] 코드 안의 일\n```\n\n'
            '`<mark>문장 속 코드</mark>` 와 <mark class="pink">밖</mark>\n\n'
            '~~~~\n```\n<mark>네 물결 안</mark>\n~~~~\n<mark class="blue">끝</mark>\n')
    got = marks_of(text)
    assert got['marks'] == [{'line': 6, 'color': 'pink', 'text': '밖'}, {'line': 12, 'color': 'blue', 'text': '끝'}]
    assert got['tasks'] == []


def test_unknown_colors_and_crlf():
    got = marks_of('<mark class="red">정하지 않은 색</mark>\r\n<mark>가</mark>\r\n')
    assert got['marks'] == [{'line': 2, 'color': '', 'text': '가'}]


def test_long_text_and_limit():
    got = marks_of('<mark>' + '가' * 200 + '</mark>\n')
    assert len(got['marks'][0]['text']) == 80 and got['marks'][0]['text'].endswith('…')
    many = '\n'.join(f'- [ ] 일 {i}' for i in range(MAX_PER_DOC + 20))
    got = marks_of(many)
    assert len(got['tasks']) == MAX_PER_DOC and got['more'] is True


def test_api_marks(tmp_path):
    root = tmp_path / 'proj'
    (root / 'sub').mkdir(parents=True)
    (root / 'a.md').write_text('# 가\n\n<mark>칠한 말</mark>\n\n- [ ] 할 일\n', encoding='utf-8')
    (root / 'sub' / 'b.md').write_text('# 나\n\n칠하지 않음\n', encoding='utf-8')
    (root / 'c.html').write_text('<p><mark>html 은 보지 않는다</mark></p>', encoding='utf-8')
    st = AppState(Config(), mode='browser')
    st.open(root.resolve())
    try:
        c = create_app(st).test_client()
        docs = c.get(f'/api/marks?p={st.active}').get_json()['docs']
        assert docs == [{'path': 'a.md', 'marks': [{'line': 3, 'color': '', 'text': '칠한 말'}], 'asks': [], 'tasks': [{'line': 5, 'text': '할 일'}], 'more': False}]
        assert c.get('/api/marks?p=nope').status_code == 404
    finally:
        st.close()



def test_asks_are_apart_from_marks():
    text = ('가 <mark class="ask">헤지 **비율**</mark> 와 <mark>노랑</mark>\n'
            '`<mark class="ask">코드 안</mark>`\n```\n<mark class="ask">블록 안</mark>\n```\n')
    got = marks_of(text)
    assert got['marks'] == [{'line': 1, 'color': '', 'text': '노랑'}]
    assert got['asks'] == [{'line': 1, 'text': '헤지 비율', 'key': '헤지 비율'}]
    long = marks_of('<mark class="ask">' + '가' * 100 + '</mark>')['asks'][0]
    assert len(long['text']) == 80 and long['text'].endswith('…') and len(long['key']) == 100


def test_solutions_of():
    text = ('# 풀이\n\n## 헤지 비율\n\n> 물음: 「헤지 비율」 — [구리.md 12행](research/구리.md)\n> 물음: 「헤지」 — [다른 문서](<notes/띄어 쓴 문서.md>)\n\n뜻.\n\n'
            '## 콘탱고\n\n> **물음**: 「먼 달 가격이…」 — [가](./research/%EA%B5%AC%EB%A6%AC.md#q)\n'
            '> 물음: 「밖」 — [밖](../밖.md)\n> 물음: 「인터넷」 — [웹](https://example.com/a.md)\n'
            '```\n> 물음: 「코드 안」 — [가](a.md)\n```\n> Question: “hedge” — [en](en.md)\n')
    got = solutions_of(text)
    assert got == [{'path': 'research/구리.md', 'key': '헤지 비율', 'line': 3}, {'path': 'notes/띄어 쓴 문서.md', 'key': '헤지', 'line': 3},
                   {'path': 'research/구리.md', 'key': '먼 달 가격이…', 'line': 10}, {'path': 'en.md', 'key': 'hedge', 'line': 10}]


def test_mark_solved():
    docs = [{'path': 'research/구리.md', 'asks': [{'line': 1, 'text': '헤지 비율', 'key': '헤지 비율'},
                                                 {'line': 2, 'text': '먼 달 가격이 가까운 달보다 높은…', 'key': '먼 달 가격이 가까운 달보다 높은 상태'},
                                                 {'line': 3, 'text': '없음', 'key': '없음'}]},
            {'path': 'b.md', 'asks': [{'line': 1, 'text': '헤지 비율', 'key': '헤지 비율'}]}]
    mark_solved(docs, [{'path': 'research/구리.md', 'key': '헤지 비율', 'line': 3}, {'path': 'research/구리.md', 'key': '먼 달 가격이…', 'line': 10}])
    assert [a['solved'] for a in docs[0]['asks']] == [3, 10, 0] and docs[1]['asks'][0]['solved'] == 0
    assert all('key' not in a for d in docs for a in d['asks'])


def test_api_asks_and_explain(tmp_path):
    root = tmp_path / 'proj'
    (root / 'research').mkdir(parents=True)
    (root / 'research' / '구리.md').write_text('# 구리\n\n<mark class="ask">헤지 비율</mark> 과 <mark class="ask">콘탱고</mark>\n', encoding='utf-8')
    st = AppState(Config(), mode='browser')
    st.open(root.resolve())
    try:
        c = create_app(st).test_client()
        r = c.get(f'/api/marks?p={st.active}').get_json()
        assert r['explain'] == {'path': '풀이.md', 'exists': False}
        assert [a['solved'] for a in r['docs'][0]['asks']] == [0, 0]
        assert c.get(f'/api/explain?p={st.active}').get_json() == {'path': '풀이.md', 'exists': False, 'items': []}
        (root / '풀이.md').write_text('# 풀이\n\n## 헤지 비율\n\n> 물음: 「헤지 비율」 — [구리.md 3행](research/구리.md)\n', encoding='utf-8')
        st.projects[st.active].scan(fresh=True)   # 감시가 없는 시험 — 새 파일을 트리에
        r = c.get(f'/api/marks?p={st.active}').get_json()
        assert r['explain'] == {'path': '풀이.md', 'exists': True}
        asks = next(d for d in r['docs'] if d['path'] == 'research/구리.md')['asks']
        assert [(a['text'], a['solved']) for a in asks] == [('헤지 비율', 3), ('콘탱고', 0)]
        assert c.get(f'/api/explain?p={st.active}').get_json() == {'path': '풀이.md', 'exists': True, 'items': [{'path': 'research/구리.md', 'key': '헤지 비율', 'line': 3}]}
    finally:
        st.close()
