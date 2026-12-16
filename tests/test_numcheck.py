"""숫자 대조 (D238): 칸의 숫자 읽기, 표 아래 출처 줄의 자료 파일, 자릿수·% 로 맞추기, 일부만 다른 열·통째로 없는 열·없는 파일, 엑셀, API"""
import zipfile
from pathlib import Path

from lectern import numcheck as nc

DOC = """# 보고서

| 분기 | 가격 (USD/t) | 재고 (천 t) | 변화 |
|---|---:|---:|---:|
| 1분기 | 10,593 | 268 | +3.9% |
| 2분기 | 11,070 | 241 | 5.7% |
| 합계 | — | 509 | 메모 |

자료: [월별 값](data/값.csv)

| 분기 | 가격 | 차이 |
|---|---|---|
| 1분기 | 10,593 | 414 |

주: 계산한 값
자료: `data/값.csv`, data/없는.xlsx

| 이름 | 값 |
|---|---|
| a | 999 |

```
| 코드 | 값 |
|---|---|
| a | 1 |
자료: data/값.csv
```
"""


def make(root: Path) -> None:
    (root / 'data').mkdir(parents=True)
    (root / 'data' / '값.csv').write_bytes('분기,가격,재고,비율\n1분기,10593.4,268,0.039\n2분기,11007,241,0.057\n합,,509,\n'.encode('cp949'))
    (root / '보고서.md').write_bytes(DOC.encode('utf-8'))


def test_number_of():
    assert nc.number_of('10,593') == (10593.0, 0, False)
    assert nc.number_of('**+3.9%**') == (3.9, 1, True)
    assert nc.number_of('(1,234.50)') == (-1234.5, 2, False)
    assert nc.number_of('−2.5') == (-2.5, 1, False)
    assert nc.number_of('$11,220') == (11220.0, 0, False)
    assert nc.number_of('3.2%p') == (3.2, 1, False)
    for text in ('약 3', '1분기', '—', '', '10,59', '2026-01'):
        assert nc.number_of(text) is None, text


def test_found_in():
    values = sorted([10593.4, 0.039, 268.0])
    assert nc.found_in(values, 10593.0, 0, False)
    assert not nc.found_in(values, 10594.0, 0, False)
    assert nc.found_in(values, 3.9, 1, True), '% 는 자료의 비율과도'
    assert not nc.found_in(values, 3.9, 1, False)


def test_refs_and_sources():
    assert nc.refs_in('자료: [값](data/값.csv), `b.tsv`, <c.xlsx>, e/f.xlsm, 그림.png, [띄움](<g h.csv>)') == ['data/값.csv', 'g h.csv', 'c.xlsx', 'b.tsv', 'e/f.xlsm']
    lines = DOC.split('\n')
    assert nc.sources_after(lines, 7) == [(9, '자료: [월별 값](data/값.csv)')]
    assert [x[0] for x in nc.sources_after(lines, 13)] == [15, 16], '주: 다음의 자료: 도'
    assert nc.sources_after(lines, 21) == []


def test_check_doc(tmp_path):
    root = tmp_path.resolve()
    make(root)
    out = nc.check_doc(root, '보고서.md')
    assert out['tables'] == 2
    assert out['issues'] == [
        {'line': 6, 'code': 'num-miss', 'args': {'value': '11,070', 'col': '가격 (USD/t)', 'file': 'data/값.csv'}},
        {'line': 11, 'code': 'num-col', 'args': {'col': '차이', 'file': 'data/값.csv'}},
        {'line': 16, 'code': 'num-nofile', 'args': {'file': 'data/없는.xlsx'}},
    ]
    assert (root / '보고서.md').read_bytes() == DOC.encode('utf-8')


def xlsx(path: Path, rows: list[list[str]]) -> None:
    """가장 작은 엑셀 파일 — 글은 inlineStr, 숫자는 값"""
    def cell(r, c, v):
        ref = f'{chr(65 + c)}{r + 1}'
        try:
            float(v)
            return f'<c r="{ref}"><v>{v}</v></c>'
        except ValueError:
            return f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>'
    data = ''.join(f'<row r="{r + 1}">' + ''.join(cell(r, c, v) for c, v in enumerate(row)) + '</row>' for r, row in enumerate(rows))
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr('xl/workbook.xml', '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="값" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr('xl/worksheets/sheet1.xml', f'<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{data}</sheetData></worksheet>')


def test_xlsx(tmp_path):
    root = tmp_path.resolve()
    xlsx(root / '값.xlsx', [['분기', '가격'], ['1분기', '10593.4'], ['2분기', '11007']])
    (root / 'a.md').write_text('| 분기 | 가격 |\n|---|---|\n| 1분기 | 10,593 |\n| 2분기 | 11,008 |\n\n자료: 값.xlsx\n', encoding='utf-8')
    out = nc.check_doc(root, 'a.md')
    assert out['tables'] == 1 and [(i['line'], i['code'], i['args']['value']) for i in out['issues']] == [(4, 'num-miss', '11,008')]


def test_api(tmp_path):
    from lectern.config import Config
    from lectern.server import create_app
    from lectern.state import AppState

    root = tmp_path / 'proj'
    root.mkdir()
    make(root)
    st = AppState(Config(), mode='browser')
    st.open(root.resolve())
    try:
        c = create_app(st).test_client()
        r = c.get(f'/api/numcheck?p={st.active}&path=보고서.md').get_json()
        assert [i['code'] for i in r['issues']] == ['num-miss', 'num-col', 'num-nofile']
        assert c.get(f'/api/numcheck?p={st.active}&path=../밖.md').get_json()['issues'] == []
    finally:
        st.close()
