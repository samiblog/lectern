# -*- mode: python ; coding: utf-8 -*-
# Lectern Studio 의 PyInstaller 설정 (S4) — 저장소의 lectern.spec 을 그대로 쓰고 진입점 · 이름 · 분석 공간의 화면 파일만 더한다.
# 함께 넣는 equion 은 studio/build.py 가 다 지은 뒤에 넣는다. 결과: dist\Lectern Studio\Lectern.exe (설치하면 Lectern 과 같은 자리라 이름이 같다)
from pathlib import Path

_root = Path(SPECPATH).parent
EDITION = {
    'entry': str(_root / 'studio' / '__main__.py'),
    'product': 'Lectern Studio',
    'datas': [(str(_root / 'studio' / 'web'), 'studio/web')],
    'pathex': [str(_root)],
}
SPECPATH = str(_root)
exec(compile((_root / 'lectern.spec').read_text(encoding='utf-8'), str(_root / 'lectern.spec'), 'exec'))
