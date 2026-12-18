"""시작할 때 팁 (D245) — web/help/tips.json 의 짜임: 두 언어, 가리키는 설명서 쪽·따라 해 보기 과정·단축키가 실제로 있다."""
import json
import re
from pathlib import Path

from lectern.config import DEFAULTS, value_ok

WEB = Path(__file__).resolve().parents[1] / 'web'


def tips() -> list[dict]:
    return json.loads((WEB / 'help' / 'tips.json').read_text(encoding='utf-8'))


def test_tips_are_whole():
    items = tips()
    assert 20 <= len(items) <= 60
    ids = [x['id'] for x in items]
    assert len(set(ids)) == len(ids), '같은 id 가 둘'
    assert items[0]['id'] == 'tutor' and items[0].get('course') == 'first-steps', '처음 켜는 사람의 첫 팁은 따라 해 보기'
    pages = {re.match(r'([\d.]+)-', p.name).group(1) for p in (WEB / 'help' / 'manual').glob('*.md') if re.match(r'[\d.]+-', p.name)}
    courses = set(json.loads((WEB / 'help' / 'tutorials' / 'index.json').read_text(encoding='utf-8')))
    shortcuts = (WEB / 'js' / 'help.js').read_text(encoding='utf-8')
    for x in items:
        assert set(x) <= {'id', 'ko', 'en', 'keys', 'manual', 'course', 'pc'}, x['id']
        assert re.fullmatch(r'[a-z0-9-]{1,30}', x['id'])
        assert x['ko'].strip() and x['en'].strip(), x['id']
        assert len(x['ko']) <= 120 and len(x['en']) <= 170, f"{x['id']}: 팁은 한두 문장"
        assert not re.search(r'[가-힣]', x['en']), f"{x['id']}: 영어 팁에 한국어"
        assert x.get('manual') in pages, f"{x['id']}: 설명서 쪽 {x.get('manual')}"
        if 'course' in x:
            assert x['course'] in courses, f"{x['id']}: 과정 {x['course']}"
        for key in filter(None, x.get('keys', '').split(' / ')):
            assert key in shortcuts, f"{x['id']}: 단축키 표에 없는 키 {key}"


def test_tip_settings():
    assert DEFAULTS['startup_tips'] is True and DEFAULTS['tip_next'] == 0
    assert value_ok('tip_next', 5) and value_ok('tip_next', 0)
    for bad in (-1, 1000, True, '3', 1.5):
        assert not value_ok('tip_next', bad)
    assert value_ok('startup_tips', False) and not value_ok('startup_tips', 'no')
