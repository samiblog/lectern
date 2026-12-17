// 따라 해 보기 (D242) — 과정 문서를 읽는다. 화면에 닿지 않는다 (규칙 시험이 node 로 돌린다).
//
// 과정 문서 하나가 과정 하나다 (web/help/tutorials/<id>.md, 영어판 <id>.en.md). 맨 앞 설정과 체크 목록:
//
//   ---
//   title: 첫걸음
//   minutes: 5
//   group: basic          (basic — 손으로 · ai — AI 와 함께)
//   manual: 2             (설명서 쪽)
//   start: README.md      (과정을 열 때 여는 문서 — 연습 폴더 기준)
//   files: [README.md]    ('처음 상태로' 가 되돌리는 파일 — 서버가 이 줄을 읽는다, practice.py)
//   requests: 3           (AI 도구에 보내는 요청 수 — 과정 창에 미리 보인다. 없으면 '넣기' 수)
//   ---
//   # 첫걸음
//   소개 글
//   ## 절 제목
//   - [ ] 할 일 (Markdown 한 줄)
//     <!-- 확인: open research/구리-시장-동향.md -->   (여럿이면 모두 — 없으면 사람이 '했어요')
//     <!-- 힌트: 막혔을 때의 글 -->
//     <!-- 보여 줘: #lec-st-lint -->                   (깜빡여 가리킬 곳 — CSS 선택자)
//     <!-- 넣기: 터미널에 넣을 요청 글 -->              ('요청 넣기' 단추 — Enter 는 사람이)
//     <!-- 열기: reports/x.md -->                     (이 과제를 시작할 때 여는 문서)
//
// 영어판은 같은 꼴에 check · hint · show · put · open.

const KEYS = {
  확인: 'check', check: 'check',
  힌트: 'hint', hint: 'hint',
  '보여 줘': 'show', show: 'show',   // i18n-ok (과정 문서의 열쇠 말)
  넣기: 'put', put: 'put',
  열기: 'open', open: 'open',
};

/** 맨 앞 설정 (key: value, [a, b] 목록, 숫자) — 과정 문서에 쓰는 꼴만 */
export function readFront(text) {
  const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/.exec(text);
  if (!m) return { front: {}, body: text };
  /** @type {Record<string, string | number | string[]>} */
  const front = {};
  for (const line of m[1].split(/\r?\n/)) {
    const kv = /^([A-Za-z_][\w-]*)\s*:\s*(.*?)\s*$/.exec(line);
    if (!kv) continue;
    const v = kv[2];
    front[kv[1]] = /^\[.*\]$/.test(v) ? v.slice(1, -1).split(',').map((s) => s.trim().replace(/^["']|["']$/g, '')).filter(Boolean)
      : /^-?\d+(\.\d+)?$/.test(v) ? Number(v) : v.replace(/^["']|["']$/g, '');
  }
  return { front, body: text.slice(m[0].length) };
}

/** 확인 한 줄 → {kind, args} ('open research/a.md' → {kind: 'open', args: ['research/a.md']}). 정규식 인자는 나누지 않는다 */
export function parseCheck(src) {
  const s = String(src).trim();
  const sp = s.search(/\s/);
  if (sp < 0) return { kind: s, args: [] };
  const kind = s.slice(0, sp);
  const rest = s.slice(sp).trim();
  if (['paste', 'dom', 'nodom', 'click', 'find', 'search'].includes(kind)) return { kind, args: [rest] };
  if (kind === 'contains' || kind === 'lacks') {   // 경로 하나와 정규식 하나
    const sp2 = rest.search(/\s/);
    return sp2 < 0 ? { kind, args: [rest] } : { kind, args: [rest.slice(0, sp2), rest.slice(sp2).trim()] };
  }
  return { kind, args: rest.split(/\s+/) };
}

/** 과정 문서 → {id, title, minutes, group, manual, start, files, ai, intro, steps:[{n, section, text, checks, hint, show, put, open}]} */
export function parseCourse(text, id = '') {
  const { front, body } = readFront(String(text).replace(/\r\n?/g, '\n'));
  const lines = body.split('\n');
  const steps = [];
  const intro = [];
  let title = front.title || '';
  let section = '';
  let step = null;
  for (const line of lines) {
    const h1 = /^#\s+(.+)$/.exec(line);
    const h2 = /^##\s+(.+)$/.exec(line);
    const item = /^[-*]\s+\[[ xX]\]\s+(.+)$/.exec(line);
    const note = /^\s+<!--\s*([^:]+?)\s*:\s*([\s\S]*?)\s*-->\s*$/.exec(line);
    if (h1) {
      if (!title) title = h1[1].trim();
    } else if (h2) {
      section = h2[1].trim();
      step = null;
    } else if (item) {
      step = { n: steps.length + 1, section, text: item[1].trim(), checks: [], hint: '', show: '', put: '', open: '' };
      steps.push(step);
    } else if (note && step) {
      const key = KEYS[note[1]];
      if (key === 'check') step.checks.push(parseCheck(note[2]));
      else if (key) step[key] = note[2];
    } else if (!steps.length && !section && line.trim() && !/^<!--/.test(line.trim())) {
      intro.push(line.trim());
    }
  }
  const files = Array.isArray(front.files) ? front.files : (front.files ? [String(front.files)] : []);
  return {
    id,
    title,
    minutes: Number(front.minutes) || 0,
    group: front.group === 'ai' ? 'ai' : 'basic',
    manual: front.manual != null ? String(front.manual) : '',
    start: front.start ? String(front.start) : '',
    files,
    ai: Number(front.requests) || steps.filter((s) => s.put).length,   // AI 요청 수 (과정 창에 미리 보인다 — 맨 앞 설정 requests, 없으면 '요청 넣기' 수)
    intro: intro.join(' '),
    steps,
  };
}

/** 'n>=3' 같은 견주기 — 'lint <= 0' 의 op 와 n */
export function compare(value, op, n) {
  const v = Number(value);
  const k = Number(n);
  switch (op) {
    case '<': return v < k;
    case '<=': return v <= k;
    case '>': return v > k;
    case '>=': return v >= k;
    case '=': case '==': return v === k;
    case '!=': return v !== k;
    default: return false;
  }
}

/** 진도 {at, skip} — 저장된 값이 틀렸으면 처음부터 */
export function progressOf(all, id, total) {
  const p = all && typeof all === 'object' ? all[id] : null;
  const at = p && Number.isInteger(p.at) ? Math.max(0, Math.min(p.at, total)) : 0;
  const skip = p && Array.isArray(p.skip) ? p.skip.filter((x) => Number.isInteger(x) && x >= 1 && x <= total) : [];
  return { at, skip };
}

/** 키 이벤트 → 'Ctrl+Shift+F' 같은 이름 (확인의 key 와 견준다). 글자는 대문자로 */
export function keyName(e) {
  const parts = [];
  if (e.ctrlKey) parts.push('Ctrl');
  if (e.altKey) parts.push('Alt');
  if (e.shiftKey) parts.push('Shift');
  let k = e.key;
  if (k === ' ') k = 'Space';
  else if (k && k.length === 1) k = k.toUpperCase();
  if (!['Control', 'Alt', 'Shift', 'Meta'].includes(k)) parts.push(k);
  return parts.join('+');
}
