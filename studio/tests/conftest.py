"""Studio 시험의 바탕 — 코어의 tests/conftest.py 를 그대로 쓴다 (격리된 설정 폴더 · 예시 프로젝트 · write)"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location('core_conftest', Path(__file__).resolve().parents[2] / 'tests' / 'conftest.py')
_core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_core)
globals().update({k: v for k, v in vars(_core).items() if not k.startswith('__')})
