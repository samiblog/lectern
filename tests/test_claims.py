"""근거 층 (D237): 주장-근거 표 찾기(머리행의 낱말·코드 블록·인용·구분 열), 줄마다 근거의 상태, 확인한 근거, API"""
import os
import time
from pathlib import Path

from lectern import checked, claims

DOC = """# 보고서

| 주장 | 구분 | 근거 |
|---|---|---|
| 재고가 **줄었다** | 사실 | [재고 자료](data/값.csv) |
| 값이 오를 것 | 해석 | [근거 문서](근거.md) · <data/값.csv> |
| 수요가 는다 | 가정 | (출처 필요) |
| 공급이 준다 | Fact | 업계 보고서 |
| 없는 것 | | [없음](없는.md) |
| 밖 | | [밖](../밖.md) |
| 웹 | | [링크](https://example.com) |
| 폴더 | | [자료 폴더](data/) |

| 품목 | 값 |
|---|---|
| 구리 | 10 |

```
| 주장 | 근거 |
|---|---|
| 코드 안 | 표가 아니다 |
```

> | 주장 | 근거 |
> |---|---|
> | 인용 안 | 보지 않는다 |

| Claim | Source |
|:--|--:|
| English header | [a](근거.md) |
"""


def make(root: Path) -> None:
    (root / 'data').mkdir(parents=True)
    (root / 'data' / '값.csv').write_text('a\n1\n', encoding='utf-8')
    (root / '근거.md').write_text('# 근거\n', encoding='utf-8')
    (root / '보고서.md').write_bytes(DOC.encode('utf-8'))


def test_tables_of():
    found = claims.tables_of(DOC.split('\n'))
    assert [(tb['line'], tb['claim'], tb['evidence'], tb['kind'], len(tb['rows'])) for tb in found] == [(3, 0, 2, 1, 8), (28, 0, 1, -1, 1)]
    assert found[0]['end'] == 12 and found[0]['rows'][0]['line'] == 5


def test_claims_of_states(tmp_path):
    root = tmp_path.resolve()
    make(root)
    out = claims.claims_of(root, '보고서.md')
    rows = out['tables'][0]['rows']
    got = [(r['line'], r['claim'], r['kind'], r['state']) for r in rows]
    assert got == [(5, '재고가 줄었다', 'fact', 'ok'), (6, '값이 오를 것', 'interp', 'ok'), (7, '수요가 는다', 'assume', 'none'), (8, '공급이 준다', 'fact', 'text'),
                   (9, '없는 것', '', 'missing'), (10, '밖', '', 'missing'), (11, '웹', '', 'ok'), (12, '폴더', '', 'ok')]
    assert [x.get('path') for x in rows[1]['links']] == ['근거.md', 'data/값.csv'], '링크와 <경로> 둘 다'
    assert rows[5]['links'][0].get('outside') is True
    assert rows[6]['links'] == [{'text': '링크', 'web': True}]
    assert out['tables'][0]['claim'] == 0 and out['tables'][1]['rows'][0]['state'] == 'ok'

    old = time.time() - 100   # 문서가 근거보다 오래됐으면 — 근거가 나중에 바뀜
    os.utime(root / '보고서.md', (old, old))
    rows = claims.claims_of(root, '보고서.md')['tables'][0]['rows']
    assert rows[0]['state'] == 'newer' and rows[1]['state'] == 'newer' and rows[7]['state'] == 'ok', '폴더는 고친 시각을 보지 않는다'


def test_checked_evidence(tmp_path):
    root = tmp_path.resolve()
    make(root)
    assert claims.claims_of(root, '보고서.md')['tables'][0]['rows'][1]['links'][0]['checked'] == ''
    checked.set_checked(root, '근거.md', True)
    assert claims.claims_of(root, '보고서.md')['tables'][0]['rows'][1]['links'][0]['checked'] == 'ok'
    assert not (root / '보고서.md').read_bytes() != DOC.encode('utf-8'), '문서는 그대로'


def test_missing_and_api(tmp_path):
    from lectern.config import Config
    from lectern.server import create_app
    from lectern.state import AppState

    root = tmp_path / 'proj'
    root.mkdir()
    make(root)
    assert claims.claims_of(root.resolve(), '없는.md') == {'path': '없는.md', 'error': 'missing', 'tables': []}
    st = AppState(Config(), mode='browser')
    st.open(root.resolve())
    try:
        c = create_app(st).test_client()
        r = c.get(f'/api/claims?p={st.active}&path=보고서.md').get_json()
        assert [len(tb['rows']) for tb in r['tables']] == [8, 1]
        assert c.get(f'/api/claims?p={st.active}&path=../밖.md').get_json()['tables'] == []
    finally:
        st.close()
