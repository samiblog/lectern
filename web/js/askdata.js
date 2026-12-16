// 물음의 글 (D235, DOM 없음): 문서 속 `<mark class="ask">글</mark>` 를 찾고, 풀이 문서의 `> 물음: 「글」 — [위치](경로)` 와 맞춘다.
// 서버 lectern/marks.py 와 같은 규칙이다 — 사이드바 '물음' 목록은 서버가 프로젝트의 문서를 모두 읽어 짓고, 지금 문서의 상태줄·✓ 는 여기가
// 그 문서의 원문만으로 짓는다 (상태줄 때문에 프로젝트 전체를 읽지 않으려고). 규칙 시험은 tools/edges/askdata_cases.js.

/** 사이드바·요청 글에 싣는 글의 길이 (marks.py 의 TEXT_LEN) */
export const ASK_TEXT = 80;

const TAGS = /<[^>]+>/g;
const EMPH = /\*\*|__|~~|\*|`/g;
const FENCE = /^\s{0,3}(?:>\s?)*\s{0,3}(`{3,}|~{3,})/;
const OPEN = '<mark class="ask">';
const ASK = /<mark class="ask">(.*?)<\/mark>/g;
const CODE = /`[^`\n]*`/g;

/** 보이는 글에 가깝게 — 태그·서식 표시를 걷고 빈칸을 하나로 (marks.py 의 _bare) */
export const bareOf = (s) => String(s).replace(TAGS, '').replace(EMPH, '').split(/\s+/).filter(Boolean).join(' ');

/** 줄인 글 — 길면 끝에 '…' (marks.py 의 _plain) */
export function shortOf(s, n = ASK_TEXT) {
  const b = bareOf(s);
  return b.length <= n ? b : `${b.slice(0, n - 1)}…`;
}

/**
 * 문서 원문의 줄들 → 물음 [{line, key, text}] — key 는 줄이지 않은 글(풀이와 맞출 때), text 는 줄인 글. 줄 번호는 1부터.
 * 코드 블록(``` ~~~)과 문장 속 코드 안은 보지 않는다
 * @param {string[]} lines
 */
export function asksIn(lines) {
  /** @type {{ line: number, key: string, text: string }[]} */
  const out = [];
  let fence = '';
  lines.forEach((line, i) => {
    const m = FENCE.exec(line);
    if (m) {
      const mark = m[1];
      if (!fence) {
        fence = mark[0].repeat(mark.length);
        return;
      }
      if (mark[0] === fence[0] && mark.length >= fence.length) {
        fence = '';
        return;
      }
    }
    if (fence) return;
    const bare = line.replace(CODE, (c) => ' '.repeat(c.length));   // 문장 속 코드는 같은 길이의 빈칸으로 — 자리는 그대로
    for (const mk of bare.matchAll(ASK)) {
      const at = (mk.index ?? 0) + OPEN.length;
      const inner = line.slice(at, at + mk[1].length);
      out.push({ line: i + 1, key: bareOf(inner), text: shortOf(inner) });
    }
  });
  return out;
}

/** 물음의 글(key)과 풀이 문서의 「글」(said) — 같거나, 풀이 쪽이 '…' 로 줄였으면 앞부분이 같은지 (marks.py 의 _same) */
export function sameAsk(key, said) {
  const k = bareOf(key);
  const s = bareOf(said);
  if (s.endsWith('…')) return s.length > 1 && k.startsWith(s.slice(0, -1).trimEnd());
  return k === s;
}

/**
 * 물음 하나의 풀이 — 풀이 문서의 줄(그 위의 가장 가까운 제목), 없으면 0.
 * @param {string} path 물음이 든 문서
 * @param {string} key 물음의 글
 * @param {{ path: string, key: string, line: number }[]} items 풀이 문서의 '> 물음:' 줄들 (GET /api/explain)
 */
export function solvedLine(path, key, items) {
  return (items || []).find((s) => s.path === path && sameAsk(key, s.key))?.line ?? 0;
}

/** 요청 글에 싣는 물음 한 줄: `@경로 12행 「글」` (행 글자는 부르는 쪽이 — 화면 언어) */
export const askRef = (path, lineWord, text) => `@${path} ${lineWord} 「${text}」`;
