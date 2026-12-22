// 값 격자의 계산 (S6) — 화면 없이 돌아가는 것만: 칸의 글 읽기, 보일 자릿수, 붙여 넣은 표 놓기, 고치던 칸을 새 값에 맞추기, 기간 찾기.
// DOM·store 를 쓰지 않는다 (tools/rules_check.mjs 가 Node 에서 studio/tests/grid_cases.js 로 시험한다). 글자는 부르는 쪽이 t() 로 넘긴다.
//
// 칸의 글을 무엇으로 읽을지는 equion 이 정한다 (equion/workfile/cells.py 의 parse_value). 여기서 같은 규칙으로 먼저 보는 것은 저장을 누르기 전에
// 틀린 칸을 알리려는 것뿐이고, 저장할 때는 친 글을 그대로 보낸다.

/** @typedef {{name: string, period: string, col: number, row: number, old: number | string | null, text: string, value: number | null, ok: boolean, clash?: boolean, why?: string}} Cell 고치던 칸 하나 */

const MISSING = new Set(['', 'na', 'n/a', 'nan', 'null', '.', '#n/a']);
const NUMBER = /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/;
const THOUSANDS = /^[+-]?\d{1,3}(,\d{3})+(\.\d*)?$/;

/** 칸 하나를 가리키는 열쇠 */
export const cellKey = (/** @type {string} */ name, /** @type {string} */ period) => `${name}\n${period}`;

/**
 * 칸에 친 글 → 값. 빈 글·NA 는 결측(null), 천 단위 쉼표는 뗀다
 * @param {string} text
 * @returns {{ok: boolean, value: number | null}}
 */
export function readCell(text) {
  let s = String(text ?? '').trim().replace(/\u2212/g, '-');
  if (MISSING.has(s.toLowerCase())) return { ok: true, value: null };
  if (THOUSANDS.test(s)) s = s.replace(/,/g, '');
  const v = NUMBER.test(s) ? Number(s) : NaN;
  return Number.isFinite(v) ? { ok: true, value: v } : { ok: false, value: null };
}

/** 파일의 값과 같은 값인가 (결측은 결측끼리. 무한은 글로 온다) */
export const sameValue = (/** @type {any} */ a, /** @type {any} */ b) => (a ?? null) === (b ?? null);

/** 고치기 시작할 때 칸에 넣을 글 — 반올림하지 않은 수 그대로 */
export const editText = (/** @type {number | string | null} */ v) => (v == null ? '' : String(v));

/**
 * 열 하나를 보일 소수 자릿수 — 자료에 있는 만큼, 넷까지. 1 보다 작은 값뿐인 열(증가율 등)은 여섯까지
 * @param {(number | string | null)[]} values
 */
export function digitsOf(values) {
  let most = 0;
  let top = 0;
  for (const v of values || []) {
    if (typeof v !== 'number') continue;
    top = Math.max(top, Math.abs(v));
    if (most >= 6) continue;
    const m = /(?:\.(\d+))?(?:e([+-]\d+))?$/i.exec(String(v));
    most = Math.max(most, Math.max(0, (m?.[1]?.length || 0) - Number(m?.[2] || 0)));
  }
  return Math.min(most, top && top < 1 ? 6 : 4);
}

/** 칸에 보일 글 — 천 단위 쉼표와 그 열의 자릿수. 결측은 '' (화면이 흐린 NA 로) */
export function showValue(/** @type {number | string | null} */ v, digits = 4) {
  if (v == null) return '';
  if (typeof v !== 'number') return String(v).replace('Infinity', '∞');
  if (v !== 0 && (Math.abs(v) >= 1e15 || Math.abs(v) < 0.5 * 10 ** -digits)) return v.toExponential(3);
  return v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

/**
 * 붙여 넣은 글 → 칸들 (엑셀·Lectern 의 표가 주는 탭 나눔. 따옴표로 싼 칸도). 끝의 빈 줄 하나는 뺀다
 * @param {string} text
 * @returns {string[][]}
 */
export function parseBlock(text) {
  const src = String(text ?? '').replace(/\r\n?/g, '\n').replace(/\n$/, '');
  const rows = [];
  let row = [];
  let i = 0;
  for (;;) {
    let cell = '';
    if (src[i] === '"') {
      const from = i;
      for (i += 1; i < src.length && !(src[i] === '"' && src[i + 1] !== '"'); i += 1) {
        if (src[i] === '"') i += 1;
        cell += src[i];
      }
      if (src[i] === '"' && (i + 1 >= src.length || src[i + 1] === '\t' || src[i + 1] === '\n')) i += 1;
      else { i = from; cell = ''; }   // 닫는 따옴표가 없거나 뒤에 글이 더 있다 — 보통의 글
    }
    if (!cell) while (i < src.length && src[i] !== '\t' && src[i] !== '\n') { cell += src[i]; i += 1; }
    row.push(cell);
    if (src[i] === '\t') { i += 1; continue; }
    rows.push(row);
    if (i >= src.length) return rows;
    row = [];
    i += 1;
  }
}

/** 고른 범위 — 처음과 끝을 차례대로 */
export const boxOf = (/** @type {{r: number, c: number, r2: number, c2: number}} */ s) => ({
  top: Math.min(s.r, s.r2), bottom: Math.max(s.r, s.r2), left: Math.min(s.c, s.c2), right: Math.max(s.c, s.c2),
});

/**
 * 붙여 넣을 칸들의 자리. 고른 범위가 붙여 넣는 표의 배수면(값 하나면 언제나) 범위를 채우고, 아니면 왼쪽 위부터 그 크기로. 격자 밖의 칸은 세어만 준다
 * @param {string[][]} block
 * @param {{r: number, c: number, r2: number, c2: number}} sel
 * @param {number} rows
 * @param {number} cols
 * @returns {{cells: {row: number, col: number, text: string}[], outside: number, sel: {r: number, c: number, r2: number, c2: number}}}
 */
export function placeBlock(block, sel, rows, cols) {
  const { top, bottom, left, right } = boxOf(sel);
  const h = block.length;
  const w = Math.max(...block.map((x) => x.length));
  const fits = (bottom - top + 1) % h === 0 && (right - left + 1) % w === 0;
  const high = fits ? bottom - top + 1 : h;
  const wide = fits ? right - left + 1 : w;
  const cells = [];
  let outside = 0;
  for (let r = 0; r < high; r += 1) {
    for (let c = 0; c < wide; c += 1) {
      const text = block[r % h][c % w];
      if (text === undefined) continue;   // 줄마다 칸 수가 다르다
      if (top + r >= rows || left + c >= cols) { if (text.trim()) outside += 1; continue; }
      cells.push({ row: top + r, col: left + c, text });
    }
  }
  return { cells, outside, sel: { r: top, c: left, r2: Math.min(rows - 1, top + high - 1), c2: Math.min(cols - 1, left + wide - 1) } };
}

/** 칸들 → 복사할 글 (탭 나눔 — 엑셀에 그대로 붙는다) */
export const blockText = (/** @type {string[][]} */ rows) => rows.map((r) => r.join('\t')).join('\n');

/**
 * 고치던 칸들을 새로 읽은 값에 맞춘다 — 바탕이 그대로면 그대로, 새 값과 같아졌으면 뺀다, 바탕이 달라졌으면 clash 로 표시한다.
 * 없어졌거나 고칠 수 없게 된 열의 칸은 lost 로
 * @param {Map<string, Cell>} draft
 * @param {{cols: any[], periods: string[]}} now
 * @returns {{draft: Map<string, Cell>, clash: Cell[], lost: Cell[]}}
 */
export function rebase(draft, now) {
  const colAt = new Map(now.cols.map((c, i) => [c.name, i]));
  const rowAt = new Map(now.periods.map((p, i) => [p, i]));
  const out = new Map();
  const clash = [];
  const lost = [];
  for (const [key, cell] of draft) {
    const col = colAt.get(cell.name);
    const row = rowAt.get(cell.period);
    if (col === undefined || row === undefined || !now.cols[col].editable) { lost.push(cell); continue; }
    const old = now.cols[col].values[row] ?? null;
    if (cell.ok && sameValue(old, cell.value)) continue;
    const next = { ...cell, col, row, old, clash: cell.clash || !sameValue(old, cell.old) };
    if (!sameValue(old, cell.old)) clash.push(next);
    out.set(key, next);
  }
  return { draft: out, clash, lost };
}

/** 적던 칸들을 바뀐 이름으로 옮긴다 (격자를 열어 둔 채 시리즈의 이름을 바꿨다) */
export function renameDraft(draft, pairs) {
  const to = new Map(pairs);
  return new Map([...draft.values()].map((c) => { const name = to.get(c.name) ?? c.name; return [cellKey(name, c.period), name === c.name ? c : { ...c, name }]; }));
}

/** 고친 칸들 → equion 에 보낼 칸들 (열 차례, 그 안에서 기간 차례 — 한 일의 명령이 짧아진다) */
export const cellsToSend = (/** @type {Map<string, Cell>} */ draft) => [...draft.values()].sort((a, b) => a.col - b.col || a.row - b.row);

const tidy = (/** @type {number} */ v) => Number(v.toPrecision(12));   // 0.1 + 0.2 의 끝자리가 파일에 남지 않게

/**
 * 채우기 (S14) — 앞의 값들에 이어질 n개.
 * how: 'auto' 하나면 같은 값, 간격이 같은 수들이면 그 간격으로 이어서, 아니면 되풀이 · 'same' 마지막 값 · 'step' 마지막 두 값의 간격으로 · 'rate' 마지막 두 값의 증가율로
 * @param {(number | string | null)[]} source 이어 갈 쪽의 차례로
 * @param {number} n
 * @param {'auto' | 'same' | 'step' | 'rate'} [how]
 * @returns {(number | string | null)[] | null} 이을 수 없으면 null
 */
export function fillOn(source, n, how = 'auto') {
  if (!source.length || n < 1) return null;
  const last = source[source.length - 1];
  const back = source[source.length - 2];
  const add = (/** @type {number} */ d) => Array.from({ length: n }, (_, i) => tidy(Number(last) + d * (i + 1)));
  if (how === 'same') return new Array(n).fill(last);
  if (how !== 'auto') {
    if (typeof last !== 'number' || typeof back !== 'number') return null;
    if (how === 'step') return add(last - back);
    return back && last / back > 0 ? Array.from({ length: n }, (_, i) => tidy(last * (last / back) ** (i + 1))) : null;
  }
  const nums = source.every((v) => typeof v === 'number');
  const gaps = nums ? source.slice(1).map((v, i) => Number(v) - Number(source[i])) : [];
  const size = nums ? Math.max(...source.map((v) => Math.abs(Number(v)))) : 0;
  if (gaps.length && gaps.every((d) => Math.abs(d - gaps[0]) <= size * 1e-9)) return add(gaps[0]);
  return Array.from({ length: n }, (_, i) => source[i % source.length]);
}

/** 고른 칸들의 개수·평균·합계 — 수만 */
export function statsOf(/** @type {(number | string | null)[]} */ values) {
  const nums = values.filter((v) => typeof v === 'number');
  const sum = nums.reduce((a, b) => a + b, 0);
  return { n: values.length, count: nums.length, sum, mean: nums.length ? sum / nums.length : null };
}

/**
 * 기간 찾기 — '2019', '2019q4', '2019-4', '2019.12' 처럼 쳐도. 없으면 -1
 * @param {string[]} periods '2019Q4' · '2019M12' · '2019'
 * @param {string} text
 */
export function findPeriod(periods, text) {
  const read = (/** @type {string} */ s) => /^\s*(\d{4})(?:\D*0*(\d{1,2}))?\s*$/.exec(String(s ?? ''));
  const want = read(text);
  if (!want) return -1;
  return periods.findIndex((p) => {
    const at = read(p);
    return !!at && at[1] === want[1] && (want[2] === undefined || at[2] === want[2]);
  });
}
