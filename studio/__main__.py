"""Lectern Studio 진입점 — python -m studio [폴더] (인자는 app.py 와 같다). 분석 공간을 꽂고 Lectern 을 켠다."""
from __future__ import annotations

import sys
from pathlib import Path

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # python studio 로 띄워도 lectern·app 을 찾게

import app  # noqa: E402
from lectern import extension  # noqa: E402
from studio.extension import Studio  # noqa: E402

if __name__ == '__main__':
    extension.use(Studio())
    app.main()
