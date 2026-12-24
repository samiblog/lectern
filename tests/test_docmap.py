"""문서의 마인드맵 (D262·D263) — 설정 값과, 스타일의 수가 화면(web/js/mapstyles.js)·사용설명서의 번호표와 맞는지."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from lectern import config
from lectern.config import Config

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / 'web' / 'help' / 'manual'


def style_names() -> list[str]:
    js = (ROOT / 'web' / 'js' / 'mapstyles.js').read_text(encoding='utf-8')
    body = js[js.index('const STYLES = ['):js.index('export const mapStyles')]
    return re.findall(r"key: '\w+', name: t\('([^']+)'\)", body)


def manual_rows(name: str) -> list[tuple[int, str]]:
    text = (MANUAL / name).read_text(encoding='utf-8')
    return [(int(n), label.strip()) for n, label in re.findall(r'^\| (\d+) \| ([^|]+) \|', text, re.M)]


def test_count_matches_config():
    assert len(style_names()) == config.DOCMAP_STYLES == 16


def test_manual_table_matches():
    names = style_names()
    assert manual_rows('3.13-마인드맵으로-보기.md') == list(enumerate(names, 1))
    en = json.loads(re.search(r'^export .*?(\{$.*^\})', (ROOT / 'web' / 'js' / 'lang' / 'en.js').read_text(encoding='utf-8'), re.S | re.M)[1])
    assert manual_rows('3.13-mind-map-view.en.md') == [(i, en[n]) for i, n in enumerate(names, 1)]


@pytest.mark.parametrize('key, good, bad', [
    ('docmap', ['split', 'map'], ['text', '', None, 1]),
    ('docmap_style', [1, 16], [0, 17, 1.5, '1', True, None]),
    ('table_style', [1, 10], [0, 11, 1.5, '1', True, None]),
    ('docmap_width', [0.2, 0.5, 0.8], [0.1, 0.9, 'half', None, True]),
])
def test_setting_values(tmp_path, key, good, bad):
    assert key in config.CLIENT_KEYS
    for v in good:
        assert config.value_ok(key, v), (key, v)
    for v in bad:
        assert not config.value_ok(key, v), (key, v)
    assert config.value_ok(key, Config(tmp_path / 'config.json').get(key))


def test_settings_other_windows_follow():
    """'config-follow' 를 듣는 모듈이 보는 열쇠는 모두 api.js 의 FOLLOW 에 있다 — 빠지면 다른 창이 따라오지 않는다 (0.143 의 시나리오가 찾았다)"""
    js = ROOT / 'web' / 'js'
    api = (js / 'api.js').read_text(encoding='utf-8')
    known = set(re.findall(r"'(\w+)'", re.search(r'const FOLLOW = \[(.*?)\];', api, re.S)[1]))
    missing = {}
    for f in js.glob('*.js'):
        text = f.read_text(encoding='utf-8')
        for m in re.finditer(r"on\('config-follow', \(keys\) => ", text):
            body = text[m.end():m.end() + 900].split('\n  });')[0].split('\n});')[0]
            miss = set(re.findall(r"keys\.has\('(\w+)'\)", body)) - known
            if miss:
                missing[f.name] = miss
    assert not missing
