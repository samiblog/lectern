from __future__ import annotations

import time

from lectern.docinfo import doc_info, extract_html_info, extract_info, read_text, split_front_matter, strip_inline


def test_deck_is_read_like_the_screen_reads_it():
    def deck(line):
        return extract_info(f'---\n{line}\n---\n\n# 표지\n').get('deck', False)

    assert deck('marp: true') and deck('marp: yes') and deck('marp: On') and deck('marp : TRUE')
    assert not deck('marp: "true"') and not deck('Marp: true') and not deck('marp: false') and not deck('marp:true')


def test_title_from_h1_and_summary_from_first_paragraph():
    info = extract_info('# 제목\n\n첫 문단 **굵게** 와 [링크](a.md).\n\n둘째 문단\n')
    assert info == {'title': '제목', 'summary': '첫 문단 굵게 와 링크.'}


def test_front_matter_wins():
    info = extract_info('---\nname: plan\ndescription: "계획 설명"\n---\n# 다른 제목\n본문\n')
    assert info['title'] == 'plan'
    assert info['summary'] == '계획 설명'


def test_metadata_line_skipped_for_summary():
    info = extract_info('# 보고서\n\n> 작성: 2026-10-09 | 상태: 초안\n\n진짜 요약 문단입니다.\n')
    assert info['summary'] == '진짜 요약 문단입니다.'


def test_metadata_used_when_nothing_else():
    assert extract_info('# 메모\n\n상태: 초안\n')['summary'] == '상태: 초안'


def test_code_fence_and_tables_ignored():
    text = '```\n# 코드 속 제목\n```\n| a | b |\n|---|---|\n\n## 소제목\n본문\n'
    info = extract_info(text)
    assert info['title'] == '소제목'      # H1이 없으면 첫 제목
    assert info['summary'] == '본문'


def test_list_and_quote_markers_removed():
    assert extract_info('# t\n\n- [ ] 할 일 항목\n')['summary'] == '할 일 항목'
    assert extract_info('# t\n\n> 인용 문장\n')['summary'] == '인용 문장'


def test_summary_truncated():
    info = extract_info('# t\n\n' + '가' * 400)
    assert len(info['summary']) == 160 and info['summary'].endswith('…')


def test_strip_inline_keeps_snake_case():
    assert strip_inline('`code` and snake_case_name and *em*') == 'code and snake_case_name and em'


def test_split_front_matter_without_closing():
    meta, body = split_front_matter('---\ntitle: x\n본문')
    assert meta == {} and body.startswith('---')


def test_doc_info_cache_follows_mtime(tmp_path):
    p = tmp_path / 'a.md'
    p.write_text('# 하나\n', encoding='utf-8')
    assert doc_info(p)['title'] == '하나'
    # 크기가 달라져 캐시가 무효화됨. Windows는 수정 시각 단위가 거칠어(약 15ms) 시각만으로는 바뀐 줄 모를 수 있다
    p.write_text('# 둘째 제목\n', encoding='utf-8')
    assert doc_info(p)['title'] == '둘째 제목'
    assert doc_info(tmp_path / 'none.md') == {'title': None, 'summary': ''}


def test_html_info():
    from lectern.docinfo import extract_html_info

    head = '<html><head><title> 구리 보고서 </title><meta name="description" content="요약 문장"><style>p{}</style></head>'
    assert extract_html_info(head + '<body><h1>제목</h1><p>첫 문단</p></body></html>') == {'title': '구리 보고서', 'summary': '요약 문장'}
    body = '<body><script>var x = "<h1>아님</h1>"</script><h2>둘째</h2><p>첫 <b>문단</b>입니다</p></body>'
    assert extract_html_info(body) == {'title': '둘째', 'summary': '첫 문단입니다'}


def test_heading_closing_hashes_and_long_lines():
    assert extract_info('# 제목 ##\n')['title'] == '제목'
    assert extract_info('# C#\n')['title'] == 'C#'   # 앞에 공백이 없는 # 는 닫는 표시가 아니다
    started = time.perf_counter()
    info = extract_info('# a' + ' ' * 20000 + 'x\n\n본문\n')   # 예전 정규식은 공백 1600개에 4초 걸렸다
    assert time.perf_counter() - started < 0.5 and info['title'].startswith('a') and info['title'].endswith('x')


def test_broken_html_does_not_break_scan():
    # html.parser 는 망가진 표기에서 AssertionError 를 낸다. 한 파일 때문에 트리·개요·검색이 실패하면 안 된다
    assert extract_html_info('<title>망가진 문서</title><p>see <![x> here</p>')['title'] == '망가진 문서'


def test_read_text_reads_windows_encoded_prg(tmp_path):
    # EViews 프로그램은 Windows 인코딩이다 (D85) — 다른 파일은 그대로 UTF-8
    (tmp_path / 'a.prg').write_bytes("' 구리\n".encode('cp949'))
    (tmp_path / 'b.prg').write_bytes("' 구리\n".encode('utf-8'))
    (tmp_path / 'c.prg').write_bytes("' 구리\n".encode('utf-16'))
    (tmp_path / 'd.py').write_bytes("' 구리\n".encode('cp949'))
    for name in ('a.prg', 'b.prg', 'c.prg'):
        assert read_text(tmp_path / name) == "' 구리\n"
    assert '구리' not in read_text(tmp_path / 'd.py')
    # limit 에서 UTF-8 글자가 잘려도 CP949 로 읽지 않는다 (잘린 글자만 버린다)
    assert read_text(tmp_path / 'b.prg', 4) == "' "


def test_front_matter_quotes_only_the_outer_pair():
    """D224: 바깥 따옴표 한 쌍만 뗀다 — 질문 안의 따옴표는 글이다 (빈 지도로 시작이 작은따옴표로 감싼다)"""
    q = lambda v: split_front_matter(f'---\nquestion: {v}\n---\n')[0]['question']
    assert q("'\"운임\" 이 #1 걱정: 정말 오르나?'") == '"운임" 이 #1 걱정: 정말 오르나?'
    assert q("'It''s rising'") == "It's rising"
    assert q('"따옴표 안의 \'작은\' 따옴표"') == "따옴표 안의 '작은' 따옴표"
    assert q('그냥 글') == '그냥 글' and q('"짝이 없는') == '짝이 없는'
