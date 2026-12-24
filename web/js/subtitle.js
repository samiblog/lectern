// 문서의 부제 (D266): 맨 앞 설정의 '부제:'·'부제목:'·'subtitle:' 줄 하나. 글에서는 제목 바로 아래의 작은 글로(doc.js), 마인드맵에서는 가운데 제목의 둘째 줄로(docmap.js) 보인다.
//
// - Word·지면 틀이 표지에 쓰던 값과 같은 줄이다 (layout.js 의 ALIAS·build_docx.py 의 FM_ALIAS) — 영어 키가 있으면 그것이 먼저인 것도 같다.
// - 넣고 고치고 지우는 것은 그 줄만 바꾼다. 맨 앞 설정이 없으면 만들고, 부제를 지워 설정이 비면 함께 걷는다.
// - 값은 YAML 로 읽히게 쓴다: ': ' 나 '#' 이 든 글은 따옴표로 감싼다. 여러 줄로 쓴 값(|·>·이어 쓴 줄)은 한 줄로 읽고, 고치면 한 줄이 된다.

import { blocksOf, deckOf, frontEnd } from './lineops.js';
import { headLevel } from './docops.js';

const KEYS = ['subtitle', '부제', '부제목'];   // i18n-ok (원문의 키) — 앞의 것이 먼저
const TITLE_KEYS = ['title', '제목'];   // i18n-ok (원문의 키)
const KEY_LINE = /^([\p{L}_$][\p{L}\p{N}_$. -]*?)[ \t]*:(?:[ \t]+(.*)|[ \t]*)$/u;
const FOLDED = /^[|>][+-]?\d?[+-]?\s*$/;

/** 설정의 값 하나 → 글 (따옴표를 떼고, '[가, 나]' 는 '가, 나', 끝의 주석은 뺀다) */
function plain(value) {
  const v = value.trim();
  const q = /^(["'])([\s\S]*)\1$/.exec(v);
  if (q) return (q[1] === "'" ? q[2].replace(/''/g, "'") : q[2].replace(/\\(["\\])/g, '$1')).trim();
  const list = /^\[(.*)\]$/.exec(v);
  if (list) return list[1].split(',').map((x) => plain(x)).filter(Boolean).join(', ');
  return v.replace(/(?:^|\s+)#(?:\s.*)?$/, '').trim();
}

/** 글 → 설정의 값. YAML 이 다르게 읽을 글만 따옴표로 */
function written(text) {
  const risky = /^[\s!&*?|>%@`"'#,[\]{}]|^[-:?](?:\s|$)|:(?:\s|$)|\s#|^(?:true|false|yes|no|on|off|null|~)$/i.test(text);
  if (!risky) return text;
  return /["\\]/.test(text) ? `'${text.replace(/'/g, "''")}'` : `"${text}"`;
}

/** 맨 앞 설정의 키마다 {key, a, b(이어 쓴 줄까지), value}. 설정이 아니면(가로줄 사이의 글) null */
function entries(lines) {
  const end = frontEnd(lines);
  if (!end) return [];
  const out = [];
  for (let n = 2; n < end; n++) {
    const s = lines[n - 1];
    if (!s.trim() || /^\s*#/.test(s)) continue;
    if (/^\s|^-(?:\s|$)/.test(s)) {   // 앞 키에 딸린 줄
      if (!out.length) return null;
      out.at(-1).b = n;
      continue;
    }
    const m = KEY_LINE.exec(s);
    if (!m) return null;
    out.push({ key: m[1].trim(), a: n, b: n, value: m[2] ?? '' });
  }
  return out;
}

const find = (list, keys) => keys.map((k) => list.find((x) => x.key === k)).find(Boolean) ?? null;

/**
 * 문서의 부제 {a, b(그 줄들), key, text} — 줄이 없거나 Lectern 슬라이드면 null. 값이 비었으면 text 는 ''
 * @param {string[]} lines
 */
export function subtitleOf(lines) {
  if (lines[0]?.trim() !== '---' || deckOf(lines)) return null;
  const hit = find(entries(lines) ?? [], KEYS);
  if (!hit) return null;
  const more = lines.slice(hit.a, hit.b).map((s) => s.trim()).filter(Boolean);
  const text = FOLDED.test(hit.value.trim()) ? more.join(' ') : plain([hit.value, ...more].join(' '));
  return { a: hit.a, b: hit.b, key: hit.key, text: text.replace(/\s+/g, ' ').trim() };
}

/** 부제가 붙을 제목의 줄 — 문서의 첫 제목이 '# 제목'(또는 === 밑줄)일 때. 없으면 0 */
export function titleLine(lines) {
  for (const x of blocksOf(lines)) {
    if (x.kind === 'heading') return headLevel(lines[x.a - 1]) === 1 ? x.a : 0;
    const under = x.kind === 'text' && x.b > x.a && /^ {0,3}(=+|-+)\s*$/.exec(lines[x.b - 1]);
    if (under) return under[1][0] === '=' ? x.a : 0;
  }
  return 0;
}

/**
 * 부제를 text 로 — 없으면 넣고, 빈 글이면 그 줄을 지운다. {lines, line(그 줄 — 지웠으면 0)} 또는 {error: 'front'}(맨 앞 설정을 읽을 수 없다)
 * @param {string[]} lines
 * @param {string} text
 * @param {{ en?: boolean }} [o] en: 새로 넣을 때의 키 — 영어 화면이거나 설정의 키가 모두 영어면 subtitle, 아니면 부제
 */
export function setSubtitle(lines, text, { en = false } = {}) {
  const value = text.replace(/\s+/g, ' ').trim();
  const now = subtitleOf(lines);
  if (now && !value) {
    const next = [...lines.slice(0, now.a - 1), ...lines.slice(now.b)];
    const end = frontEnd(next);
    if (!end || next.slice(1, end - 1).some((s) => s.trim())) return { lines: next, line: 0 };
    return { lines: next.slice(next[end]?.trim() === '' && next.length > end + 1 ? end + 1 : end), line: 0 };   // 부제만 있던 설정은 뒤의 빈 줄 하나와 함께 걷는다
  }
  if (now) return { lines: [...lines.slice(0, now.a - 1), `${now.key}: ${written(value)}`, ...lines.slice(now.b)], line: now.a };
  if (!value) return { lines, line: 0 };
  const list = entries(lines);
  if (!list || deckOf(lines)) return { error: 'front' };
  const key = en || (list.length && list.every((x) => /^[\x20-\x7e]+$/.test(x.key))) ? 'subtitle' : '부제';   // i18n-ok (원문의 키)
  const row = `${key}: ${written(value)}`;
  if (!frontEnd(lines)) return { lines: ['---', row, '---', ...(lines[0]?.trim() === '' ? [] : ['']), ...lines], line: 2 };
  const at = find(list, TITLE_KEYS)?.b ?? 1;   // 제목 키 바로 아래, 없으면 맨 앞에
  return { lines: [...lines.slice(0, at), row, ...lines.slice(at)], line: at + 1 };
}
