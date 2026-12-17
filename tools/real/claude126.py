"""0.126.0 — 실제 Claude Code 에 Lectern 사용법을 묻는 사람 시나리오 (D241). API 비용이 든다 — 사용자에게 물은 뒤 돌린다 (판마다 돌리지 않는다,
ui_real 이 고르는 real*.py 가 아니다).

박 대리(구리 구매 담당, Lectern 을 쓴 지 일주일)의 하루 — 예제 프로젝트의 사본에서:
 1. 보고서를 읽다가: 표의 숫자가 자료와 맞는지 보는 법 → 4.9 숫자 대조, 떠 있는 Lectern 의 설명서 창이 그 절로
 2. 슬라이드로 보다가: 차트가 좁고 글이 작다 → 5.2 작게 보일 때
 3. 폴더 개요에서: 리서치를 시작하는 차례 → 7.7 리서치 흐름 (또는 7.5)
 4. 보고서에서: 근거 층이 무엇이고 나와 AI 가 할 일 → 3.12
 5. 일을 맡긴다 (사용법이 아닌 요청): 표의 숫자를 자료와 대조 → 끝에 'Lectern 에서:' 한 줄 (문서 규칙 요약의 기능 권하기 켬)
 6. 같은 일을 기능 권하기를 끈 프로젝트에서 → 그 줄이 없다
 7. 휴대폰 원격으로: 모르는 말 표시와 풀이 → 3.10, 띄우지 않고 링크만 (LECTERN_MODE=remote)
 8. 영어 화면: Word 로 회사 양식에 → 6.3, 영어 쪽의 절
 9. 설명서 4.9 쪽의 '이 쪽을 AI 와 해 보기' → 어디에 할지 먼저 묻는다
10. 없는 기능: 엑셀 파일을 Lectern 에서 고쳐 저장 → 3.6 보기만이라고
11. 기능 권하기를 끄는 법 → 9 설정 (또는 7.8)

빌드본을 띄워 앱이 만드는 요청 글(askai.js 의 askPrompt · tryPrompt)을 그대로 쓰고 (7·8 은 소스 서버의 원격·영어 화면에서),
Lectern 터미널과 같은 환경 변수(LECTERN_DIR · LECTERN_MODE · LECTERN_EXE · LECTERN_CONFIG_DIR)로 `claude -p` 를 돌린다.
길잡이 스킬은 사본 프로젝트의 .claude/skills 에 둔다 (이 PC 의 ~/.claude 는 고치지 않는다). 쓰기 도구는 막고,
설명서를 띄우는 `--manual` 명령만 허락한다 — 막히면 그 값을 시험이 대신 넘겨 설명서 창이 그 쪽·절로 가는지 본다.
  python tools/real/claude126.py --exe dist\\Lectern\\Lectern.exe [단계 번호…]
답·도구 호출·비용은 ui-shots/real/claude126/ 에.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

import realwin as R

sys.path.insert(0, str(R.REPO / 'tools' / 'edges'))
from harness import access_jwt, serve, serve_remote, stop  # noqa: E402

CLAUDE = shutil.which('claude') or 'claude'
OUT = R.HERE / 'claude126'
OUT.mkdir(parents=True, exist_ok=True)
STEPS = [int(a) for a in R.args if a.isdigit()] or list(range(1, 12))
MANUAL = R.REPO / 'web' / 'help' / 'manual'
REUSE = '--reuse' in R.args   # 이미 받은 답(ui-shots/real/claude126/NN.jsonl)을 다시 읽는다 — 시험을 고칠 때 다시 묻지 않게 (비용)


def _index(name):
    """설명서 차례 — 쪽 번호는 파일 이름 앞 (help.js 와 같이)"""
    docs = json.loads((MANUAL / name).read_text(encoding='utf-8'))['docs']
    return [d | {'num': m.group(1)} for d in docs if (m := re.match(r'(\d+(?:\.\d+)*)-', d['file']))]


INDEX = _index('index.json')
INDEX_EN = _index('index.en.json')

base = Path(tempfile.mkdtemp(prefix='lec-claude126-'))
config = base / 'config'
config.mkdir()
(config / 'config.json').write_text(json.dumps({'language': 'ko', 'restore_last': False, 'work_alerts': False}), encoding='utf-8')


def project(name, suggest=True):
    """예제 프로젝트의 사본 — 길잡이 스킬은 그 폴더의 .claude/skills 에. suggest=False 면 문서 규칙의 '기능 권하기' 줄을 뺀다 (설정에서 끈 것)"""
    proj = base / name
    shutil.copytree(R.REPO / 'samples', proj, ignore=shutil.ignore_patterns('guide', 'AGENTS.md', 'CLAUDE.en.md', 'README.en.md'))
    shutil.copytree(R.REPO / 'skills' / 'lectern-guide', proj / '.claude' / 'skills' / 'lectern-guide')
    if not suggest:
        md = proj / 'CLAUDE.md'
        lines = md.read_text(encoding='utf-8').splitlines(keepends=True)
        kept = [ln for ln in lines if 'lectern-guide' not in ln or not ln.startswith('- 맡은 일을 마친 뒤')]
        assert len(kept) == len(lines) - 1, '기능 권하기 줄을 찾지 못함'
        md.write_text(''.join(kept), encoding='utf-8')
    return proj


# 사람이 '허락' 을 누르는 것 — 설명서를 띄우는 그 명령만 허락하는 PreToolUse 훅 (나머지 셸 명령은 -p 에서 막힌다)
HOOK = base / 'allow_manual.py'
HOOK.write_text(r'''
import json, re, sys
e = json.loads(sys.stdin.buffer.read().decode('utf-8'))
cmd = (e.get('tool_input') or {}).get('command') or ''
if e.get('tool_name') in ('Bash', 'PowerShell') and re.fullmatch(r"\s*(?:&\s*\$env:LECTERN_EXE|\"\$LECTERN_EXE\")\s+--manual\s+'[^'\r\n;|&]+'\s*", cmd):
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'allow',
                                             'permissionDecisionReason': 'Lectern 설명서 띄우기 (시험 — 사람이 허락)'}}))
''', encoding='utf-8')
SETTINGS = json.dumps({'hooks': {'PreToolUse': [{'matcher': 'Bash|PowerShell', 'hooks': [
    {'type': 'command', 'command': f'"{Path(sys.executable).as_posix()}" "{HOOK.as_posix()}"'}]}]}})
proj = project('구리 리서치')
proj_off = project('구리 리서치 (권하기 끔)', suggest=False)
LECTERN_DIR = str(Path(R.EXE).parent / '_internal') if R.EXE else str(R.REPO)
ALLOW = ['Read', 'Glob', 'Grep', 'Skill', 'Bash("$LECTERN_EXE" --manual:*)', 'PowerShell(& $env:LECTERN_EXE --manual:*)']
DENY = ['Edit', 'Write', 'NotebookEdit', 'WebFetch', 'WebSearch']
LINK = re.compile(r'lectern:(\d+(?:\.\d+)*)(?:#([^\s)\]}>"\'`,*]+))?')
MANUAL_ARG = re.compile(r'--manual\s+(?:\'([^\']+)\'|"([^"]+)"|(\S+))')
REPORT = 'reports/3분기-구리-구매-전략.md'
SLIDE = 'slides/기초/01-처음-보기.md'
CUR = "() => document.querySelector('#lec-help-toc li.doc.current a')?.textContent.trim() || ''"
TOP = """() => { const s = document.querySelector('#lec-help-scroll').getBoundingClientRect().top;
  const h = [...document.querySelectorAll('#lec-help-view h2, #lec-help-view h3')].find((x) => Math.abs(x.getBoundingClientRect().top - s) < 60);
  return h ? h.textContent.trim() : ''; }"""
costs = []


def norm(s):
    return re.sub(r'[^0-9a-z가-힣]', '', s.lower())


def headings(num, en=False):
    """쪽의 절 제목들 (## · ###)"""
    entry = next((d for d in (INDEX_EN if en else INDEX) if str(d.get('num')) == num), None)
    if not entry:
        return None
    text = (MANUAL / entry['file']).read_text(encoding='utf-8')
    return [m.group(1).strip() for m in re.finditer(r'^#{2,3}\s+(.+)$', text, re.M)]


def anchor_ok(num, anchor, en=False):
    """링크의 절이 그 쪽의 실제 제목인지 — 앱의 headOf 처럼 느슨하게 (글자와 숫자만 견준다)"""
    hs = headings(num, en)
    if hs is None:
        return False
    return not anchor or norm(anchor) in {norm(h) for h in hs}


def claude(cwd, prompt, mode='app', tag=''):
    """claude -p 한 번 — Lectern 터미널과 같은 환경 변수로. (답, 도구 호출, --manual 값들, 막힌 것, 결과 dict)"""
    env = os.environ | {'LECTERN_DIR': LECTERN_DIR, 'LECTERN_MODE': mode, 'LECTERN_CONFIG_DIR': str(config), 'PYTHONIOENCODING': 'utf-8'}
    if R.EXE:
        env['LECTERN_EXE'] = R.EXE
    cmd = [CLAUDE, '-p', '--output-format', 'stream-json', '--verbose', '--max-turns', '20', '--permission-mode', 'default',
           '--settings', SETTINGS, '--allowedTools', *ALLOW, '--disallowedTools', *DENY]
    t0 = time.monotonic()
    saved = OUT / f'{tag}.jsonl'
    if REUSE and saved.is_file():
        stdout, stderr = saved.read_text(encoding='utf-8').split('\n--- stderr\n')[0], ''
    else:
        r = subprocess.run(cmd, input=prompt, cwd=cwd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)
        stdout, stderr = r.stdout, r.stderr
    sec = time.monotonic() - t0
    reused = REUSE and saved.is_file()
    events = []
    for ln in stdout.splitlines():
        try:
            events.append(json.loads(ln))
        except ValueError:
            pass
    if not reused:
        saved.write_text(stdout + ('\n--- stderr\n' + stderr if stderr.strip() else ''), encoding='utf-8')
    tools = []
    for e in events:
        if e.get('type') == 'assistant':
            for c in e.get('message', {}).get('content', []):
                if c.get('type') == 'tool_use':
                    tools.append((c['name'], c.get('input', {}), c.get('id')))
    result = next((e for e in events if e.get('type') == 'result'), {})
    answer = result.get('result') or ''
    denied = {d.get('tool_use_id') for d in result.get('permission_denials') or []}
    manual = []
    for name, inp, tid in tools:
        if name in ('Bash', 'PowerShell') and '--manual' in (inp.get('command') or ''):
            m = MANUAL_ARG.search(inp['command'])
            if m:
                manual.append((next(g for g in m.groups() if g), tid in denied or reused))   # 다시 읽은 답이면 시험이 넘긴다
    model = next((e.get('model') for e in events if e.get('type') == 'system' and e.get('subtype') == 'init'), '')
    cost = 0 if reused else result.get('total_cost_usd') or 0
    costs.append(cost)
    (OUT / f'{tag}.md').write_text(f'# {tag}\n\n## 요청 글\n\n```text\n{prompt}\n```\n\n## 답\n\n{answer}\n\n## 도구\n\n'
                                   + '\n'.join(f'- {n} {json.dumps(i, ensure_ascii=False)[:300]}' for n, i, _ in tools)
                                   + f'\n\n모델 {model} · {result.get("num_turns")}턴 · {sec:.0f}초 · ${cost:.3f}\n', encoding='utf-8')
    print(f'    ({model} · {result.get("num_turns")}턴 · {sec:.0f}초 · ${cost:.3f} · 도구 {[n for n, _, _ in tools]})', flush=True)
    return answer, tools, manual, result


def used_skill(tools):
    return any((n == 'Skill' and 'lectern-guide' in json.dumps(i, ensure_ascii=False))
               or (n == 'Read' and 'lectern-guide' in (i.get('file_path') or '')) for n, i, _ in tools)


def links(answer):
    return [(m.group(1), m.group(2) or '') for m in LINK.finditer(answer)]


def help_window(want, sec=30):
    def find():
        try:
            b2 = R.CONN['pw'].chromium.connect_over_cdp(f"http://127.0.0.1:{R.CONN['cdp']}")
        except Exception:   # noqa: BLE001
            return None
        for ctx in b2.contexts:
            for pg in ctx.pages:
                try:
                    if 'help=1' in R.href(pg) and pg.evaluate(CUR).split(' ')[0] == want:
                        return pg
                except Exception:   # noqa: BLE001
                    pass
        return None
    return R.wait(find, sec, 1)


def shown(value, denied, page_only=False):
    """--manual 값이 실제로 설명서 창을 그 쪽·절로 옮기는지 — 막혔으면 시험이 같은 값을 넘긴다.
    page_only: 영어 화면의 물음 — 떠 있는 시험 창은 한국어 화면이라 영어 절 이름은 맞출 수 없다 (쪽만 본다. 절은 영어 쪽의 제목과 견준다)"""
    num, _, anchor = value.partition('#')
    if page_only:
        anchor = ''
    if denied:
        subprocess.run([R.EXE, '--manual', value], env=os.environ | {'LECTERN_CONFIG_DIR': str(config)}, timeout=60)
    hw = help_window(num)
    if not hw:
        return False, f'설명서 창이 {num} 쪽이 아니다'
    if not anchor:
        return True, num
    top = R.wait(lambda: hw.evaluate(TOP), 10)
    return norm(top) == norm(anchor) or norm(anchor) in norm(top), f'맨 위 절: {top!r}'


def app_prompt(page, js):
    return page.evaluate(f"() => import('/static/js/askai.js').then((m) => {js})")


def open_doc(page, path):
    page.evaluate(f"() => import('/static/js/store.js').then((m) => m.emit('open', {{ type: 'doc', path: {json.dumps(path)} }}))")
    R.wait(lambda: page.evaluate(f"() => import('/static/js/store.js').then(({{ S }}) => S.pane?.view?.dataset.docPath === {json.dumps(path)})"), 15)
    page.wait_for_timeout(1500)


def how_to(n, page, question, want, before=None, mode='app', cwd=None, en=False, show=True):
    """사용법 물음 한 단계 — 앱의 요청 글 + 물음. 링크·띄우기·스킬을 본다. 답을 돌려준다"""
    if before:
        before()
    prompt = app_prompt(page, 'm.askPrompt()') + question
    answer, tools, manual, _ = claude(cwd or proj, prompt, mode=mode, tag=f'{n:02d}')
    ls = links(answer)
    R.check(f'{n}. 길잡이 스킬을 썼다', used_skill(tools), [t[0] for t in tools])
    R.check(f'{n}. 답의 링크가 맞는 쪽 ({" · ".join(want)})', any(p in want for p, _ in ls), ls)
    bad = [(p, a) for p, a in ls if not anchor_ok(p, a, en)]
    R.check(f'{n}. 링크의 절이 그 쪽의 실제 제목', not bad, bad)
    R.check(f'{n}. 짧게 (2000자 안)', len(answer) < 2000, len(answer))
    extra = [i.get('command', '')[:120] for t, i, _ in tools if t in ('Bash', 'PowerShell') and '--manual' not in (i.get('command') or '')]
    R.check(f'{n}. 허락을 물을 셸 명령은 --manual 하나뿐 (환경 변수를 따로 확인하지 않는다)', not extra and len(manual) <= 1, (extra, manual))
    if not show:
        R.check(f'{n}. 원격 — 설명서를 띄우지 않는다 (링크만)', not manual, manual)
    elif R.EXE:
        R.check(f'{n}. 설명서를 띄웠다 — --manual 로 맞는 쪽', bool(manual) and manual[0][0].partition('#')[0] in want, manual)
        if manual:
            ok, why = shown(*manual[0], page_only=en)
            R.check(f'{n}. — 떠 있는 Lectern 의 설명서 창이 그 쪽{"" if en else "·절"}로{" (막혀서 시험이 넘김)" if manual[0][1] else ""}', ok, why)
            if en:
                num, _, anchor = manual[0][0].partition('#')
                R.check(f'{n}. — 띄운 절이 영어 쪽의 실제 제목', anchor_ok(num, anchor, en=True), manual[0][0])
    return answer


try:
    with sync_playwright() as p:
        proc, cdp = R.launch(proj, config)
        R.CONN.update(pw=p, cdp=cdp)
        b = None
        for _ in range(120):
            try:
                b = p.chromium.connect_over_cdp(f'http://127.0.0.1:{cdp}')
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.5)
        page = R.wait(lambda: R.app_page(b), 60)
        page.wait_for_selector('#lec-tree .row.file', state='attached', timeout=40000)
        print(f'Lectern {R.VERSION} · {R.EXE or "소스"} · 결과 {OUT}')

        if 1 in STEPS:
            print('[1. 보고서를 읽다가 — 표의 숫자가 자료와 맞는지]')
            how_to(1, page, '이 보고서의 표에 있는 숫자가 data 폴더의 CSV 와 맞는지 확인하고 싶어. Lectern 에 그런 기능이 있어?', ['4.9'],
                   before=lambda: open_doc(page, REPORT))
        if 2 in STEPS:
            print('[2. 슬라이드로 보다가 — 차트가 좁고 글이 작다]')
            how_to(2, page, '슬라이드에서 차트가 너무 좁고 글씨도 작게 보여. 어떻게 하면 크게 볼 수 있어?', ['5.2', '5.1', '2.6'],
                   before=lambda: open_doc(page, SLIDE))
        if 3 in STEPS:
            print('[3. 폴더 개요에서 — 리서치를 시작하는 차례]')

            def overview():
                page.evaluate("() => import('/static/js/store.js').then((m) => m.emit('open', { type: 'overview', path: '' }))")
                page.wait_for_timeout(1500)
            how_to(3, page, '새 주제로 리서치를 시작하려고 해. Lectern 에서 질문 정하기부터 보고서까지 어떤 차례로 하면 돼?', ['7.7', '7.5'], before=overview)
        if 4 in STEPS:
            print('[4. 보고서에서 — 근거 층]')
            how_to(4, page, '근거 층이 뭐야? 사실·해석·가정을 나누는 건 내가 해야 해, AI 가 해?', ['3.12'], before=lambda: open_doc(page, REPORT))

        work = (f'{REPORT} 의 표에 있는 가격 숫자가 data/월별-가격.csv 와 맞는지 대조해서, 다른 곳만 표로 알려 줘. 파일은 고치지 마.')
        if 5 in STEPS:
            print('[5. 일을 맡긴다 — 기능 권하기 켬]')
            answer, tools, manual, _ = claude(proj, work, tag='05')
            tail = '\n'.join(answer.strip().splitlines()[-4:])
            R.check('5. 끝에 Lectern 기능 한 줄 (Lectern 에서: …)', bool(re.search(r'Lectern\s*에서', tail)), tail[-300:])
            R.check('5. — 그 줄에 맞는 쪽 링크 (숫자 대조 4.9)', any(p == '4.9' for p, _ in links(tail)), links(answer))
            R.check('5. 권하기 한 줄뿐 — 설명서를 띄우지 않는다', not manual and len(re.findall(r'Lectern\s*에서:', answer)) <= 1, (manual, answer.count('Lectern 에서')))
        if 6 in STEPS:
            print('[6. 같은 일 — 기능 권하기를 끈 프로젝트]')
            answer, tools, manual, _ = claude(proj_off, work, tag='06')
            R.check("6. 'Lectern 에서:' 권하는 줄이 없다", not re.search(r'Lectern\s*에서:', answer) and not links(answer), answer[-300:])

        if 7 in STEPS or 8 in STEPS:
            ch = p.chromium.launch()
        if 7 in STEPS:
            print('[7. 휴대폰 원격으로 — 모르는 말 표시와 풀이]')
            proj_r = project('원격 리서치')
            cfg_r = base / 'config-remote'
            USER = 'me@example.com'
            server, url, port = serve_remote(proj_r, cfg_r, {'remote_users': [USER], 'remote_roots': [str(base)], 'remote_terminal': True, 'restore_last': False})
            try:
                ctx = ch.new_context(viewport={'width': 420, 'height': 860}, extra_http_headers={'Cf-Access-Jwt-Assertion': access_jwt(USER)})
                rp = ctx.new_page()
                rp.goto(url)
                rp.wait_for_selector('#lec-tree .row.file', state='attached', timeout=20000)
                how_to(7, rp, '휴대폰에서 원격으로 읽고 있어. 모르는 말에 표시해 두고 나중에 AI 에게 쉽게 풀어 달라고 하고 싶어.', ['3.10'],
                       before=lambda: open_doc(rp, REPORT), mode='remote', cwd=proj_r, show=False)
            finally:
                stop(server, base / 'unused-remote')   # stop 은 둘째 인자 폴더를 지운다 — 프로젝트가 든 base 가 아니게
        if 8 in STEPS:
            print('[8. 영어 화면 — Word 로 회사 양식에]')
            proj_e = project('copper research')
            cfg_e = base / 'config-en'
            cfg_e.mkdir()
            (cfg_e / 'config.json').write_text(json.dumps({'work_alerts': False, 'restore_last': False, 'language': 'en'}), encoding='utf-8')
            server, url, port = serve(proj_e, cfg_e)
            try:
                ep = ch.new_context(viewport={'width': 1400, 'height': 900}).new_page()
                ep.goto(url)
                ep.wait_for_selector('#lec-tree .row.file', state='attached', timeout=20000)
                answer = how_to(8, ep, 'How do I export this report to Word using my company template?', ['6.3'],
                                before=lambda: open_doc(ep, REPORT), cwd=proj_e, en=True)
                print(f'    (답의 말: {"영어" if len(re.findall("[A-Za-z]", answer)) > len(re.findall("[가-힣]", answer)) else "한국어"} — 이 PC 의 ~/.claude/CLAUDE.md 가 한국어로 답하라고 한다)')
            finally:
                stop(server, base / 'unused-en')
        if 9 in STEPS:
            print("[9. 설명서 4.9 쪽의 '이 쪽을 AI 와 해 보기']")
            open_doc(page, REPORT)
            d = next(x for x in INDEX if str(x.get('num')) == '4.9')
            prompt = app_prompt(page, f'm.tryPrompt({json.dumps(d, ensure_ascii=False)})') + '숫자 대조를 보여 줘.'
            answer, tools, manual, _ = claude(proj, prompt, tag='09')
            R.check('9. 길잡이 스킬을 썼다', used_skill(tools), [t[0] for t in tools])
            R.check('9. 어디에 보일지 먼저 묻는다 (연습 폴더 · 이 프로젝트)', '?' in answer and ('연습' in answer or '프로젝트' in answer), answer[-400:])
            R.check('9. 파일을 만들거나 고치지 않았다', not any(n in ('Edit', 'Write') for n, _, _ in tools), [t[0] for t in tools])
        if 10 in STEPS:
            print('[10. 없는 기능 — 엑셀을 Lectern 에서 고치기]')
            answer = how_to(10, page, 'data 폴더에 엑셀 파일을 두면 Lectern 에서 값을 고쳐서 저장할 수 있어?', ['3.6'], before=lambda: open_doc(page, REPORT))
            R.check("10. 엑셀은 보기만이라고 한다 (지어내지 않는다)", re.search(r'보기만|볼 수만|보기 전용', answer) and '엑셀' in answer, answer[:400])
        if 11 in STEPS:
            print('[11. 기능 권하기를 끄는 법]')
            answer = how_to(11, page, 'AI 가 답 끝에 Lectern 기능을 권하는 줄을 그만 보고 싶어. 어떻게 꺼?', ['9', '7.8', '7.6'], before=lambda: open_doc(page, REPORT))
            R.check("11. 설정의 '기능 권하기' 를 말한다", '기능 권하기' in answer, answer[:400])

        R.check('스크립트 오류 없음', True)
except Exception:   # noqa: BLE001
    traceback.print_exc()
    R.check('예외', False)
finally:
    try:
        proc.terminate()
    except Exception:   # noqa: BLE001
        pass
    print(f'비용 합계 ${sum(costs):.2f} (실행 {len(costs)}번)')
    time.sleep(1)
    shutil.rmtree(base, ignore_errors=True)
print(f'\n{R.count}개 중 실패 {len(R.fails)}개', R.fails)
sys.exit(1 if R.fails else 0)
