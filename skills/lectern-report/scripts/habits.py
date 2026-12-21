"""보고서 글버릇 셈 — Lectern 스킬 lectern-report (D254).

    <실행기> scripts/habits.py 문서.md [--kind narrative|bullets|review|memo] [--like 견본.md] [--json]

보고서 본문에서 기계로 셀 수 있는 개발자 글버릇과 AI 글버릇을 줄 번호와 함께 찾는다.
맞춤법이나 문체의 좋고 나쁨을 판정하지 않는다 — 찾은 것은 고칠 후보이고, 인용·업계 용어·사람이 정한 표기처럼
까닭이 있으면 그대로 둔다. --like 를 주면 견본(연구원이 직접 쓴 글)과 문장 길이·끝맺음·글머리 줄의 비율을 나란히 보인다.
표준 라이브러리만 쓰고 파일은 읽기만 한다. 결과의 마지막 줄은 JSON 이다.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# 묶음: dev = 개발자 글버릇 (없애는 것이 기본), ai = AI 글버릇 (하나씩 보고 고친다), info = 알림
CHECKS = {
    'code': ('dev', '코드 표기'),
    'path': ('dev', '파일 이름·경로'),
    'arrow': ('dev', '화살표'),
    'slash': ('dev', '빗금으로 잇는 말'),
    'bold-label': ('dev', "'굵은 이름: 설명' 나열"),
    'work-talk': ('dev', '작업 보고 말투'),
    'emoji': ('dev', '이모지·체크 표시'),
    'short-section': ('dev', '짧은 절의 소제목'),
    'bullets': ('dev', '서술식에 글머리 줄'),
    'same-ending': ('ai', '같은 끝맺음 잇따름'),
    'connective': ('ai', '접속어로 문장 잇따라 열기'),
    'wrap-up': ('ai', "끝맺는 요약 ('결론적으로' 등)"),
    'empty-adj': ('ai', "빈 꾸밈말 ('다양한' 등)"),
    'translationese': ('ai', "번역투 ('~에 있어서' 등)"),
    'dash': ('ai', '줄표로 문장 잇기'),
    'bold': ('ai', '굵은 글씨가 잦음'),
    'long-sentence': ('ai', '150자 넘는 문장'),
    'acronym': ('info', '풀어 쓰지 않은 영어 약어 (업계에서 그대로 쓰면 둔다)'),
}

KINDS = {'narrative': '서술식 보고서', 'bullets': '개조식 보고서', 'review': '검토 의견서', 'memo': '메모·브리핑', '': '종류를 주지 않음'}

EXT = r'(?:py|js|mjs|ts|tsx|jsx|md|csv|tsv|json|jsonl|xlsx|xlsm|xls|txt|ipynb|html?|pdf|docx|pptx|hwpx?|ya?ml|toml|ini|cfg|sql|sh|bat|ps1|png|jpe?g|gif|svg|parquet|pkl|log)'
RE_FILE = re.compile(r'(?<![\w./\\])[\w가-힣.\-]+\.' + EXT + r'\b', re.I)
RE_DRIVE = re.compile(r'\b[A-Za-z]:\\[^\s)]*')
RE_DIR = re.compile(r'(?<![\w/])(?:\.{1,2}/|~/)?(?:[A-Za-z_][\w.\-]*/){2,}[\w.\-]*|(?<![\w/])[A-Za-z_][\w.\-]*/(?=[\s,.)]|$)')
RE_ARROW = re.compile(r'→|⇒|⟶|->|=>')
CURRENCY = '원|달러|엔|위안|유로|파운드|루블|루피'
UNIT = r'톤|t|년|월|일|주|명|개|건|시간|kg|km|ℓ|L|㎡|%|배럴|bbl'
RE_SLASH_KO = re.compile(r'([가-힣]{1,10})/([가-힣]{1,10})')
RE_SLASH_EN = re.compile(r'\b([A-Za-z][A-Za-z\-]{2,})/([A-Za-z][A-Za-z\-]{2,})\b')
RE_BOLD_LABEL = re.compile(r'^\s*(?:[-*+]\s+|\d+[.)]\s+)?\*\*[^*\n]{1,30}?(?:\*\*\s*[:：]|[:：]\s*\*\*)')
WORK_TALK = ['확인한 결과', '살펴보겠습니다', '알아보겠습니다', '정리해 보겠습니다']
# '다음과 같습니다' 는 줄 끝에서 목록·표를 여는 때만 — 문단 안에서 다음 문장으로 잇는 것은 사람의 글에도 흔하다
RE_INTRO_TALK = re.compile(r'(?:다음과|아래와)\s*같(?:습니다|다)\s*[.:：]?\s*$')
RE_WORK_HEAD = re.compile(r'^\s*(?:[-*+]\s+)?(?:\*\*)?(?:요약|TL;DR|결론)\s*(?:\*\*)?\s*[:：]|^\s*(?:[-*+]\s+)?(?:\d+\s*단계|Step\s*\d+)\b')
RE_EMOJI = re.compile('[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF\u2B50\u2B06\u2B07\u2705\u274C]')
CONNECTIVES = ('한편', '또한', '아울러', '나아가', '더불어', '게다가', '그리고')
WRAP_UPS = ('결론적으로', '종합하면', '요컨대', '종합적으로 볼 때', '결과적으로 볼 때')
EMPTY_ADJ = ['핵심적인', '중요한', '다양한', '효과적인', '체계적인', '종합적인', '전략적인', '혁신적인', '획기적인', '유의미한']
TRANSLATIONESE = ['에 있어서', '에 있어 ', '를 통해', '을 통해', '것이 요구된다', '것이 요구됩니다', '에 의해', '에 대해서']
RE_ACRONYM = re.compile(r'(?<![A-Za-z])([A-Z][A-Z0-9&]{1,6})(?![A-Za-z])')
COMMON_ACRONYMS = {'AI', 'IT', 'GDP', 'GNI', 'CPI', 'PPI', 'OECD', 'IMF', 'WTO', 'EU', 'US', 'USA', 'UK', 'UN', 'USD', 'KRW', 'EUR',
                   'JPY', 'CNY', 'ESG', 'CEO', 'R&D', 'KOSPI', 'S&P', 'PDF', 'TV', 'PC', 'OPEC', 'LNG', 'LPG', 'WTI', 'FTA', 'ICT'}
LIMIT_SENTENCE = 150
SHORT_SECTION = 120      # 소제목 아래 글이 이보다 짧으면 (공백 빼고 — 두세 문장). 표가 있는 절은 세지 않는다
SHORT_SECTION_BULLETS = 40   # 개조식은 절이 짧은 것이 보통이라 항목 하나쯤일 때만
BOLD_PER_1000 = 3

RE_FENCE = re.compile(r'^\s*(```+|~~~+)')
RE_HEAD = re.compile(r'^(#{1,6})\s+(.*)')
RE_LIST = re.compile(r'^\s*(?:[-*+]|\d+[.)]|[□○◦·ㅇㅁ▪•])\s+')
RE_TABLE = re.compile(r'^\s*\|')
RE_SOURCE = re.compile(r'^\s*(?:자료|출처|주|Source|Note)\s*[:：]', re.I)
RE_APPENDIX = re.compile(r'부록|재현|Appendix|Reproduc', re.I)   # 재현 정보를 모은 절 — 개발자 글버릇을 세지 않는다
RE_SOURCES_HEAD = re.compile(r'^\s*(?:출처|참고\s*문헌|참고\s*자료|자료|Sources?|References)\s*$', re.I)   # 출처 절은 짧은 것이 보통
RE_CAPTION = re.compile(r'^\s*(?:표|그림|Table|Figure)\s*\d+[.:]')


def lines_of(text: str) -> list[tuple[int, str, str]]:
    """본문 줄 (번호, 원문, 줄의 종류) — 맨 앞 설정·코드 블록·HTML 주석은 뺀다.
    종류: head · list · table · source · quote · para"""
    out = []
    raw = text.split('\n')
    i = 0
    if raw and raw[0].strip() == '---':
        for j in range(1, len(raw)):
            if raw[j].strip() in ('---', '...'):
                i = j + 1
                break
    fence = None
    comment = False
    for n in range(i, len(raw)):
        s = raw[n]
        if fence:
            if s.strip().startswith(fence):
                fence = None
            continue
        m = RE_FENCE.match(s)
        if m:
            fence = m.group(1)[:3]
            continue
        if comment:
            if '-->' in s:
                comment = False
                s = s.split('-->', 1)[1]
            else:
                continue
        s = re.sub(r'<!--.*?-->', '', s)
        if '<!--' in s:
            s = s.split('<!--', 1)[0]
            comment = True
        if not s.strip():
            out.append((n + 1, '', 'blank'))
            continue
        body = re.sub(r'^\s*(?:>\s*)+', '', s)
        kind = ('head' if RE_HEAD.match(body) else 'table' if RE_TABLE.match(body) else 'source' if RE_SOURCE.match(body) or RE_CAPTION.match(body)
                else 'list' if RE_LIST.match(body) else 'para')
        out.append((n + 1, body, kind))
    return out


def plain(s: str) -> str:
    """링크의 주소·그림·URL 을 빼고 보이는 글만"""
    s = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', s)
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s)
    s = re.sub(r'\[([^\]]*)\]\[[^\]]*\]', r'\1', s)
    s = re.sub(r'<https?://[^>]+>|https?://\S+', '', s)
    return s


def no_code(s: str) -> str:
    return re.sub(r'`+[^`]*`+', ' ', s)


def text_of(s: str) -> str:
    """글자 수를 셀 글 — 표시를 뺀 것"""
    s = no_code(plain(s))
    s = re.sub(r'^\s*#{1,6}\s+|^\s*(?:[-*+]|\d+[.)])\s+|\*\*|__|\|', ' ', s)
    return s


def appendix_lines(rows: list[tuple[int, str, str]], rx: re.Pattern = RE_APPENDIX) -> set[int]:
    """'부록'·'재현 정보' 같은 제목(rx) 아래의 줄 (같거나 높은 단계의 다음 제목 앞까지)"""
    out: set[int] = set()
    level = 0
    for n, body, k in rows:
        if k == 'head':
            m = RE_HEAD.match(body)
            lv = len(m.group(1))
            if level and lv <= level:
                level = 0
            if not level and rx.search(m.group(2)):
                level = lv
        if level:
            out.add(n)
    return out


def sentences(par: str) -> list[str]:
    par = re.sub(r'\s+', ' ', par).strip()
    parts = re.split(r'(?<=[.!?。])\s+', par)
    return [p.strip() for p in parts if p.strip()]


def last_word(sent: str) -> str:
    w = re.sub(r'[.!?。"”’)\]]+$', '', sent).split()
    return w[-1] if w else ''


def ending_type(sent: str) -> str:
    s = re.sub(r'[\s.!?。"”’)\]*]+$', '', sent)
    if re.search(r'(니다|니까|세요|십시오)$', s):
        return 'hamnida'      # 합니다체
    if re.search(r'다$', s):
        return 'handa'        # 한다체
    if re.search(r'(음|함|임|됨|짐|봄|옴|감|있음|없음)$', s):
        return 'gaejo'        # 개조식 끝맺음 (~함·~임)
    return 'noun'             # 명사·그 밖


def scan(text: str, kind: str = '') -> dict:
    rows = lines_of(text)
    found: list[dict] = []

    def add(line: int, code: str, snippet: str):
        found.append({'line': line, 'code': code, 'text': re.sub(r'\*+|__', '', snippet).strip()[:60]})

    chars = sum(len(re.sub(r'\s', '', text_of(b))) for _, b, k in rows if k != 'blank')
    prose_sents: list[tuple[int, str]] = []
    bullets = paras = bolds = 0
    seen_acronyms: set[str] = set()
    appendix = appendix_lines(rows)
    sources = appendix_lines(rows, RE_SOURCES_HEAD)   # 출처 절의 목록은 글머리 줄로 세지 않는다
    for n, body, k in rows:
        if k == 'blank':
            continue
        if n in appendix:
            continue
        vis = plain(body)
        for m in re.finditer(r'`+[^`]+`+', vis):
            add(n, 'code', m.group(0))
        bare = no_code(vis)
        if k not in ('source',):
            for rx in (RE_DRIVE, RE_FILE, RE_DIR):
                for m in rx.finditer(bare):
                    add(n, 'path', m.group(0))
                bare = rx.sub(' ', bare)
        for m in (RE_ARROW.finditer(bare) if k != 'table' else ()):   # 표의 칸에서 방향을 보이는 화살표는 둔다
            add(n, 'arrow', bare[max(0, m.start() - 12):m.end() + 12])
        if k not in ('table', 'source', 'head'):
            for m in RE_SLASH_KO.finditer(bare):
                a, b = m.group(1), m.group(2)
                if re.fullmatch(CURRENCY, a) or re.fullmatch(CURRENCY, b) or re.fullmatch(UNIT, b) or re.search(r'\d\s*$', bare[:m.start()]):
                    continue
                add(n, 'slash', m.group(0))
            for m in RE_SLASH_EN.finditer(bare):
                a, b = m.group(1), m.group(2)
                if a.isupper() and b.isupper() and len(a) == len(b) == 3:   # USD/KRW 같은 통화 쌍
                    continue
                add(n, 'slash', m.group(0))
        if RE_BOLD_LABEL.match(body):
            add(n, 'bold-label', body)
        for w in WORK_TALK:
            if w in bare:
                add(n, 'work-talk', w)
        m = RE_INTRO_TALK.search(bare)
        if m:
            add(n, 'work-talk', m.group(0).strip(' .:：'))
        if RE_WORK_HEAD.match(body):
            add(n, 'work-talk', body)
        for m in RE_EMOJI.finditer(body):
            add(n, 'emoji', m.group(0))
        if k in ('para', 'list', 'quote'):
            bolds += len(re.findall(r'\*\*[^*]+\*\*', body))
        if k == 'list' and n not in sources:
            bullets += 1
        if k == 'para':
            paras += 1
            for s in sentences(no_code(plain(body))):
                prose_sents.append((n, s))
        if k in ('para', 'list'):
            t = text_of(body)
            for w in EMPTY_ADJ:
                for _ in re.finditer(re.escape(w), t):
                    add(n, 'empty-adj', w)
            for w in TRANSLATIONESE:
                if w in t:
                    add(n, 'translationese', w.strip())
            if k == 'para' and re.search(r'\s[—–]\s|—', t):
                add(n, 'dash', t[max(0, t.find('—') - 12):t.find('—') + 12] if '—' in t else t[:24])
        if k in ('para', 'list', 'head'):
            for m in RE_ACRONYM.finditer(bare):
                a = m.group(1)
                if a in seen_acronyms or a in COMMON_ACRONYMS or not re.search(r'[A-Z]{2}', a):
                    continue
                seen_acronyms.add(a)
                before, after = bare[max(0, m.start() - 24):m.start()], bare[m.end():m.end() + 6]
                if re.search(r'[가-힣][^()]{0,24}\(\s*$', before) or re.match(r'\s*\(\s*[가-힣]', after):
                    continue
                add(n, 'acronym', a)

    # 소제목: 그 아래 글이 짧은 절 (하위 제목 앞까지)
    heads = [(i, n, RE_HEAD.match(b)) for i, (n, b, k) in enumerate(rows) if k == 'head']
    for j, (i, n, m) in enumerate(heads):
        if len(m.group(1)) < 2 or n in appendix or RE_SOURCES_HEAD.match(m.group(2)):
            continue
        end = heads[j + 1][0] if j + 1 < len(heads) else len(rows)
        body_chars = sum(len(re.sub(r'\s', '', text_of(b))) for _, b, k in rows[i + 1:end] if k not in ('blank', 'table'))
        if any(k == 'table' for _, _, k in rows[i + 1:end]):
            continue
        nxt_deeper = j + 1 < len(heads) and len(heads[j + 1][2].group(1)) > len(m.group(1)) and end == heads[j + 1][0]
        if body_chars < (SHORT_SECTION_BULLETS if kind == 'bullets' else SHORT_SECTION) and not (nxt_deeper and body_chars == 0):
            add(n, 'short-section', m.group(2))

    # 서술식에 글머리 줄
    if kind == 'narrative' and bullets and bullets * 2 > paras:
        first = next(n for n, _, k in rows if k == 'list')
        add(first, 'bullets', f'글머리 줄 {bullets} · 문단 {paras}')

    # AI 글버릇 — 문장 단위
    run_word, run_start, run_len = '', 0, 0
    prev_conn = False
    for idx, (n, s) in enumerate(prose_sents):
        w = last_word(s)
        if w and w == run_word:
            run_len += 1
            if run_len == 3:
                add(run_start, 'same-ending', w)
        else:
            run_word, run_start, run_len = w, n, 1
        conn = s.startswith(CONNECTIVES)
        if conn and prev_conn:
            add(n, 'connective', s[:12])
        prev_conn = conn
        if s.startswith(WRAP_UPS):
            add(n, 'wrap-up', s[:12])
        if len(s) > LIMIT_SENTENCE:
            add(n, 'long-sentence', f'{len(s)}자: {s[:30]}')
    if chars and bolds * 1000 / chars > BOLD_PER_1000:
        add(1, 'bold', f'굵은 글씨 {bolds}곳 (1,000자당 {bolds * 1000 / chars:.1f})')

    counts = {c: sum(1 for f in found if f['code'] == c) for c in CHECKS}
    per1000 = {c: round(v * 1000 / chars, 2) if chars else 0 for c, v in counts.items()}
    found.sort(key=lambda f: (f['line'], list(CHECKS).index(f['code'])))
    return {'kind': kind, 'chars': chars, 'bullets': bullets, 'paragraphs': paras, 'counts': counts, 'per1000': per1000,
            'dev_total': sum(v for c, v in counts.items() if CHECKS[c][0] == 'dev'), 'found': found}


def profile(text: str) -> dict:
    """문체의 생김새 — 문장 길이·끝맺음·글머리 줄의 비율 (견본과 견주려고)"""
    rows = lines_of(text)
    sents = []
    items = []
    paras = []
    for _, body, k in rows:
        if k == 'para':
            ss = sentences(text_of(body))
            sents += ss
            paras.append(len(ss))
        elif k == 'list':
            items.append(text_of(body).strip())
    ends = [ending_type(s) for s in sents] + [ending_type(i) for i in items]
    total = len(ends) or 1
    lens = [len(re.sub(r'\s', '', s)) for s in sents]
    lines = len(paras) + len(items) or 1
    return {
        'sentences': len(sents),
        'avg_sentence': round(sum(lens) / len(lens), 1) if lens else 0,
        'avg_paragraph': round(sum(paras) / len(paras), 1) if paras else 0,
        'bullet_share': round(len(items) / lines, 2),
        'endings': {e: round(sum(1 for x in ends if x == e) / total, 2) for e in ('hamnida', 'handa', 'gaejo', 'noun')},
        'top_endings': top_endings(sents + items),
    }


def top_endings(sents: list[str], n: int = 6) -> list[str]:
    tally: dict[str, int] = {}
    for s in sents:
        w = last_word(s)
        if len(w) >= 2:
            tally[w] = tally.get(w, 0) + 1
    return [w for w, c in sorted(tally.items(), key=lambda x: -x[1]) if c >= 2][:n]


ENDING_NAMES = {'hamnida': '합니다체', 'handa': '한다체', 'gaejo': '~함·~임', 'noun': '명사·그 밖'}


def report(path: str, res: dict, like: dict | None, mine: dict | None) -> str:
    out = [f"글버릇 셈 — {Path(path).name} ({KINDS.get(res['kind'], res['kind'])}, 본문 {res['chars']:,}자)"]
    for group, title in (('dev', '개발자 글버릇 — 본문에서 없앤다 (인용·사람이 정한 표기면 둔다)'), ('ai', 'AI 글버릇과 읽기 어려운 곳 — 하나씩 보고 고친다'), ('info', '알림')):
        rows = [(c, CHECKS[c][1], res['counts'][c]) for c in CHECKS if CHECKS[c][0] == group]
        hit = [r for r in rows if r[2]]
        out.append(f'\n{title}')
        if not hit:
            out.append('  없음')
            continue
        for c, name, v in hit:
            where = sorted({f['line'] for f in res['found'] if f['code'] == c})
            shown = ', '.join(map(str, where[:8])) + (' …' if len(where) > 8 else '')
            eg = next(f['text'] for f in res['found'] if f['code'] == c)
            out.append(f'  {name}: {v} ({shown}행) 예: {eg}')
    if like and mine:
        out.append('\n견본과 견주기 (견본 · 이 글)')
        out.append(f"  문장 길이 평균: {like['avg_sentence']}자 · {mine['avg_sentence']}자")
        out.append(f"  문단의 문장 수: {like['avg_paragraph']} · {mine['avg_paragraph']}")
        out.append(f"  글머리 줄의 비율: {like['bullet_share']:.0%} · {mine['bullet_share']:.0%}")
        for e, name in ENDING_NAMES.items():
            out.append(f"  끝맺음 {name}: {like['endings'][e]:.0%} · {mine['endings'][e]:.0%}")
        out.append(f"  견본이 자주 쓰는 끝말: {', '.join(like['top_endings']) or '-'}")
        out.append(f"  이 글이 자주 쓰는 끝말: {', '.join(mine['top_endings']) or '-'}")
    return '\n'.join(out)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description='보고서 글버릇 셈 (Lectern 스킬 lectern-report)')
    ap.add_argument('file', help='Lectern 문서 (.md)')
    ap.add_argument('--kind', choices=[k for k in KINDS if k], default='', help='글 종류 — narrative 서술식 · bullets 개조식 · review 검토 의견서 · memo 메모')
    ap.add_argument('--like', help='견줄 견본 — 연구원이 직접 쓴 같은 종류의 글 (.md·.txt)')
    ap.add_argument('--json', action='store_true', help='JSON 한 줄만')
    a = ap.parse_args(argv)
    path = Path(a.file)
    if not path.is_file():
        print(f'파일이 없습니다: {path}', file=sys.stderr)
        return 2
    text = path.read_text(encoding='utf-8-sig', errors='replace').replace('\r\n', '\n')
    res = scan(text, a.kind)
    like = mine = None
    if a.like:
        lp = Path(a.like)
        if not lp.is_file():
            print(f'견본 파일이 없습니다: {lp}', file=sys.stderr)
            return 2
        like = profile(lp.read_text(encoding='utf-8-sig', errors='replace').replace('\r\n', '\n'))
        mine = profile(text)
        res['profile'] = {'like': like, 'this': mine}
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
        return 0
    print(report(str(path), res, like, mine))
    print(json.dumps({k: res[k] for k in ('kind', 'chars', 'dev_total', 'counts')}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
