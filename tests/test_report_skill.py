"""보고서 쓰기 스킬 (D254 — skills/lectern-report): 머리말, 글버릇 셈(scripts/habits.py)이 찾는 것과 건너뛰는 것, 견본과 견주기.
셈은 표준 라이브러리만 쓰고 파일을 읽기만 한다 — 스킬 실행기(lectern-skill.exe)·Python 3.10 어느 쪽으로도 돈다."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / 'skills' / 'lectern-report'
SCRIPT = SKILL / 'scripts' / 'habits.py'

spec = importlib.util.spec_from_file_location('report_habits', SCRIPT)
habits = importlib.util.module_from_spec(spec)
spec.loader.exec_module(habits)

DESIGN = """# 구리 가격 요인 분석

요약 문단이다.

## 분석 설정
- **대상**: 수도권 물류센터
- **방법**: 사용량 → 요금표 → 비용
- **코드**: `src/vol/measure.py`

결과는 다음과 같습니다.

## 결과
- 냉동/상온 차이가 크다 ✅
"""

REPORT = """---
title: 시험
---

# 냉동 센터의 전력 비용

수도권 물류센터 12곳의 전력 비용을 견주면 냉동 센터가 상온 센터보다 세 배 빠르게 늘었다. 요금은 같은 폭으로 올랐는데 냉동 센터의 사용량이 여름 낮에 몰렸기 때문이다. 원/달러 환율과 USD/KRW 시세는 그대로 두고, 가격 (USD/t) 같은 단위도 문제 삼지 않는다.

| 방향 | 값 |
|---|---:|
| 재고 → 가격 | 0.4 |

표 1. 전력 비용

자료: 전력-비용.csv

```python
print('코드 블록은 세지 않는다 → `x`')
```

<!-- 주석의 `코드` 도 세지 않는다 -->

## 출처

- 한국전력 전기요금표 (2026)

## 부록: 재현 정보

분석 코드는 `src/power.py` 에 있다.
"""


def codes(res: dict) -> dict[str, int]:
    return {c: n for c, n in res['counts'].items() if n}


def test_skill_head_and_layout():
    head = (SKILL / 'SKILL.md').read_text(encoding='utf-8').split('---')[1]
    assert 'name: lectern-report' in head and 'description: "' in head   # ': ' 가 든 설명은 따옴표로 (0.128.1)
    assert (SKILL / 'references' / 'genres.md').is_file()
    body = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
    for name in ('research-writing.md', 'business-report.md', 'academic-writing.md', 'plain-explainer.md', 'writing.md', 'review.md', 'voice.md'):
        assert name in body and (ROOT / 'web' / 'help' / name).is_file(), name   # 스킬이 가리키는 Lectern 의 안내는 있어야 한다


def test_finds_design_spec_habits():
    res = habits.scan(DESIGN, 'narrative')
    found = codes(res)
    assert found['bold-label'] == 3 and found['arrow'] == 2 and found['code'] == 1 and found['work-talk'] == 1
    assert found['slash'] == 1 and found['emoji'] == 1 and found['short-section'] == 2
    assert res['dev_total'] == sum(n for c, n in found.items() if habits.CHECKS[c][0] == 'dev')


def test_leaves_reports_alone():
    """보고서 글: 통화 쌍·단위의 빗금, 표 칸의 화살표, '자료:' 줄의 파일 이름, 코드 블록·주석·부록은 세지 않는다"""
    res = habits.scan(REPORT, 'narrative')
    assert res['dev_total'] == 0, res['found']
    assert res['chars'] > 100


def test_intro_talk_only_at_line_end():
    """'다음과 같습니다' 는 줄 끝에서 목록을 여는 때만 — 문단 안에서 다음 문장으로 잇는 사람의 글은 세지 않는다 (D254)"""
    text = ('# 의견\n\n신규 물동량이 생기는 과정은 다음과 같습니다. 호주에서 수소로 환원한 철을 들여와 전기로에 넣습니다.\n\n'
            '주요 결과는 아래와 같습니다:\n\n- 재고가 줄었다\n')
    res = habits.scan(text, 'review')
    assert [f['line'] for f in res['found'] if f['code'] == 'work-talk'] == [5]


def test_short_sections_by_kind():
    """짧은 절: 서술식은 두세 문장(120자) 아래, 개조식은 항목 하나쯤(60자) 아래만 — 개조식은 절이 짧은 것이 보통이다"""
    text = '# 제목\n\n첫 문단이다.\n\n## 값이 내리기를 기다릴 근거가 약함\n\n- 가격은 다섯 분기 내리 올랐고 재고는 1년 사이 절반 가까이 줄었음\n- 중국 수입은 1분기보다 7% 늘었음\n'
    assert habits.scan(text, 'narrative')['counts']['short-section'] == 1
    assert habits.scan(text, 'bullets')['counts']['short-section'] == 0


def test_bullets_only_for_narrative():
    text = '# 제목\n\n' + '\n'.join(f'- 항목 {i}은 근거와 뜻이 서는 문장으로 쓴다' for i in range(6)) + '\n'
    assert habits.scan(text, 'narrative')['counts']['bullets'] == 1
    assert habits.scan(text, 'bullets')['counts']['bullets'] == 0
    assert habits.scan(text, '')['counts']['bullets'] == 0


def test_ai_habits():
    text = ('# 제목\n\n'
            '가격은 오를 것으로 판단됩니다. 재고는 줄 것으로 판단됩니다. 수입은 늘 것으로 판단됩니다. '
            '또한 환율도 중요한 변수다. 아울러 금리도 다양한 경로로 영향을 준다. 결론적으로 구매를 앞당긴다.\n\n'
            '이 문단은 품질 관리에 있어서 원가를 통해 본다 — 줄표로 잇는다.\n')
    found = codes(habits.scan(text, 'narrative'))
    assert found['same-ending'] == 1 and found['connective'] == 1 and found['wrap-up'] == 1
    assert found['empty-adj'] == 2 and found['translationese'] == 2 and found['dash'] == 1


def test_acronyms_first_use_only():
    text = '# 제목\n\n지수가중 방식(EWMA)으로 쟀다. EWMA 를 다시 쓴다. HMM 으로 나눴다. GDP 와 OECD 는 그대로 둔다. VAR(벡터 자기회귀)도 둔다.\n'
    res = habits.scan(text, 'narrative')
    assert [f['text'] for f in res['found'] if f['code'] == 'acronym'] == ['HMM']


def test_profile_against_sample():
    sample = '# 의견\n\n적절한 것으로 보입니다. 다만 보완이 필요해 보입니다.\n\n장기 전망은 낮출 필요가 있습니다.\n'
    mine = '# 결과\n\n- 재고가 줄었음\n- 가격이 올랐음\n- 수입은 그대로임\n'
    a, b = habits.profile(sample), habits.profile(mine)
    assert a['endings']['hamnida'] == 1.0 and a['bullet_share'] == 0
    assert b['endings']['gaejo'] == 1.0 and b['bullet_share'] == 1.0


def test_cli_prints_report_and_json(tmp_path):
    doc = tmp_path / '보고서.md'
    doc.write_text(DESIGN, encoding='utf-8')
    like = tmp_path / '견본.md'
    like.write_text('# 견본\n\n적절한 것으로 보입니다.\n', encoding='utf-8')
    r = subprocess.run([sys.executable, '-I', str(SCRIPT), str(doc), '--kind', 'narrative', '--like', str(like)],
                       capture_output=True, text=True, encoding='utf-8', timeout=60)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.strip().splitlines()
    assert lines[0].startswith('글버릇 셈 — 보고서.md (서술식 보고서') and '견본과 견주기' in r.stdout
    last = json.loads(lines[-1])
    assert last['dev_total'] >= 10 and set(last) == {'kind', 'chars', 'dev_total', 'counts'}
    r = subprocess.run([sys.executable, '-I', str(SCRIPT), str(doc), '--json'], capture_output=True, text=True, encoding='utf-8', timeout=60)
    assert 'found' in json.loads(r.stdout) and len(r.stdout.strip().splitlines()) == 1
    r = subprocess.run([sys.executable, '-I', str(SCRIPT), str(tmp_path / '없음.md')], capture_output=True, text=True, encoding='utf-8', timeout=60)
    assert r.returncode == 2 and '파일이 없습니다' in r.stderr


def test_script_reads_only():
    src = SCRIPT.read_text(encoding='utf-8')
    for word in ('write_text', 'write_bytes', "open(", 'unlink', 'rmtree', 'subprocess', 'urllib', 'socket'):
        assert word not in src, word
