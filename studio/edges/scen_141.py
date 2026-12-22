"""사람 시나리오 (S12~S14) — 자료 하나를 받은 연구원의 첫날. 명령은 하나도 치지 않는다.

받은 CSV 로 작업 파일을 만들고, 추정 · 모형 · 시나리오 · 풀이 · 차트를 거쳐 보고서에 끌어다 놓는다. 걸음은 studio/real/flow.py 에 있고
빌드본에서도 같은 길을 간다 (real141 — 깨끗한 PC 처럼 꾸민 환경). 작업 파일의 이름에 빈칸이 있다. 그다음 날은 scen_141b."""
import sys
import traceback
from pathlib import Path

from kit import load, make
from playwright.sync_api import sync_playwright

from harness import check, fails, menu_click, report, serve, stop

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'real'))
import flow  # noqa: E402

base, proj, config = make('lec-scen141-', '정부지출 연구')
flow.material(proj)
errors = []
server = None
try:
    server, url, port = serve(proj, config)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = load(b.new_context(viewport={'width': 1760, 'height': 1000}), url, errors, analysis=False)
        flow.round_trip(page, check, menu_click, proj)
        check('화면 스크립트 오류 없음', not errors, errors[:3])
        b.close()
except Exception:  # noqa: BLE001
    traceback.print_exc()
    fails.append('점검이 멈춤')
finally:
    stop(server, base)
report()
