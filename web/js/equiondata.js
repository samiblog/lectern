// Equion 화면(equion.js — D249)의 계산 — 화면 없이 돌아가는 것만: 폼의 값 → 작업 프로세스에 보낼 인자, 칸의 종류, 이름 후보, 요청 글.
// DOM·store 를 쓰지 않는다 (tools/rules_check.mjs 가 Node 에서 tools/edges/equion_cases.js 로 시험한다). 글자는 부르는 쪽이 t() 로 넘긴다.

/**
 * 여럿을 받는 칸의 글 → 낱말들. 빈칸으로 나누되 괄호·따옴표 안의 빈칸은 나누지 않는다 ('dlog(CN) Y' → ['dlog(CN)', 'Y'])
 * @param {string} text
 * @returns {string[]}
 */
export function splitWords(text) {
  const out = [];
  let cur = '';
  let depth = 0;
  let quote = '';
  for (const ch of String(text ?? '')) {
    if (quote) {
      if (ch === quote) quote = '';
      else cur += ch;
      continue;
    }
    if (ch === '"' || ch === "'") { quote = ch; continue; }
    if (ch === '(') depth += 1;
    if (ch === ')') depth = Math.max(0, depth - 1);
    if (/\s/.test(ch) && depth === 0) {
      if (cur) out.push(cur);
      cur = '';
      continue;
    }
    cur += ch;
  }
  if (cur) out.push(cur);
  return out;
}

/** 줄마다 하나 (선택지의 list — 항등식처럼 빈칸이 든 값) — 빈 줄은 뺀다 */
export const splitLines = (text) => String(text ?? '').split(/\r?\n/).map((s) => s.trim()).filter(Boolean);

/**
 * 인자·선택지의 칸 모양 — 'textarea'·'select'·'check'·'number'·'text'. names(이름 후보 목록 id)가 있으면 그 목록을 단다
 * @param {{kind?: string, type?: string, nargs?: string|null, choices?: string[]}} f
 * @returns {{input: string, list: string, many: boolean}}
 */
export function fieldShape(f) {
  const many = f.nargs === '+' || f.nargs === '*' || f.type === 'list';
  if (f.type === 'bool') return { input: 'check', list: '', many: false };
  if (f.type === 'choice' || (f.choices && f.choices.length)) return { input: 'select', list: '', many: false };
  if (f.type === 'int' || f.type === 'float') return { input: 'number', list: '', many: false };
  if (f.kind === 'text' || f.type === 'list') return { input: 'textarea', list: '', many };
  if (f.kind === 'analysis') return { input: 'select', list: '', many: false };
  // equation 은 식의 글(추정식) — 이름 후보를 달지 않는다
  const list = { series: 'series', model: 'models', object: 'objects', name: 'names', target: 'names' }[f.kind || ''] || '';
  return { input: 'text', list, many };
}

/**
 * 개요(outline)의 이름 후보 — 시리즈·식·모형·객체·모두
 * @param {any} outline
 */
export function nameLists(outline) {
  const series = (outline?.series || []).map((s) => s.name);
  const objects = (outline?.objects || []).map((o) => o.name);
  const kind = (k) => (outline?.objects || []).filter((o) => o.kind === k).map((o) => o.name);
  return { series, objects, equations: kind('equation'), models: kind('model'), names: [...series, ...objects] };
}

/**
 * 폼의 값 → run 의 {args, opts}. values: 칸 이름 → 글(체크 칸은 true/false). 빈 칸은 보내지 않는다 (작업 프로세스의 기본값).
 * 빠진 꼭 필요한 인자는 missing 에. an 은 분석의 선택지를 opts.options 로 묶는다
 * @param {any} action catalog 의 동작
 * @param {Record<string, any>} values
 * @param {any} [analysis] an 일 때 고른 분석
 * @returns {{args: Record<string, any>, opts: Record<string, any>, missing: string[]}}
 */
export function buildRequest(action, values, analysis = null) {
  const args = {};
  const opts = {};
  const missing = [];
  for (const g of action.args || []) {
    const raw = values[`a:${g.name}`];
    const text = typeof raw === 'string' ? raw.trim() : '';
    const many = g.nargs === '+' || g.nargs === '*';
    if (!text) {
      if (g.nargs !== '?' && g.nargs !== '*') missing.push(g.name);
      continue;
    }
    args[g.name] = many ? splitWords(text) : text;
  }
  for (const o of action.options || []) {
    if (o.type === 'dict') continue;
    const v = putOption(o, values[`o:${o.name}`]);
    if (v !== undefined) opts[o.name] = v;
  }
  if (analysis) {
    const inner = {};
    for (const o of analysis.options || []) {
      const v = putOption(o, values[`x:${o.name}`]);
      if (v !== undefined) inner[o.name] = v;
    }
    if (Object.keys(inner).length) opts.options = inner;
  }
  return { args, opts, missing };
}

/** 선택지 하나의 값 — 기본값과 같거나 비었으면 undefined (보내지 않는다) */
function putOption(o, raw) {
  if (o.type === 'bool') return raw === true && o.default !== true ? true : raw === false && o.default === true ? false : undefined;
  const text = typeof raw === 'string' ? raw.trim() : raw == null ? '' : String(raw);
  if (!text) return undefined;
  if (o.type === 'list') return splitLines(text);
  if (o.type === 'int' || o.type === 'float') {
    const n = Number(text);
    if (!Number.isFinite(n)) return undefined;
    const v = o.type === 'int' ? Math.trunc(n) : n;
    return v === o.default ? undefined : v;
  }
  return text === String(o.default ?? '') ? undefined : text;
}

/**
 * 새 파일의 경로를 다듬는다 — 앞뒤 빈칸·역슬래시, 확장자가 없으면 .equion 을 붙인다. 틀리면 ''(밖·숨김·빈 이름)
 * @param {string} raw
 */
export function cleanEquionPath(raw) {
  let p = String(raw ?? '').trim().replace(/\\/g, '/').replace(/^\.\//, '').replace(/\/+/g, '/').replace(/^\/+/, '');
  if (!p || /(^|\/)\.\.?(\/|$)/.test(p) || /^[A-Za-z]:/.test(p)) return '';
  if (p.split('/').some((x) => x.startsWith('.'))) return '';
  if (!/\.equion$/i.test(p)) p += '.equion';
  return /^\.equion$/i.test(p.split('/').pop() || '') ? '' : p;
}

/**
 * 결과 md 를 문서에 넣을 꼴로 — 첫 줄의 '# 제목' 을 level 단계 제목으로 내리고 그 아래 제목들도 같이 (문서의 절 하나가 되게)
 * @param {string} md
 * @param {number} [level] 결과의 맨 위 제목이 될 단계 (2 = ##)
 */
export function demoteHeadings(md, level = 2) {
  const shift = Math.max(0, level - 1);
  let fence = '';
  return String(md ?? '').split('\n').map((line) => {
    const f = line.match(/^(```+|~~~+)/);
    if (f) {
      if (!fence) fence = f[1];
      else if (line.startsWith(fence)) fence = '';
      return line;
    }
    if (fence) return line;
    const h = line.match(/^(#{1,6})(\s.*)$/);
    return h ? `${'#'.repeat(Math.min(6, h[1].length + shift))}${h[2]}` : line;
  }).join('\n');
}

// ---- 판 2 (D252) — 화면 낱말과 그 계산 ----------------------------------------------------------------

/** 화면 낱말 — 이 화면이 그릴 줄 아는 것 (lectern/equion.py 의 UI 와 같아야 한다 — tests/test_equion.py 가 본다) */
export const V2_UI = {"blocks": ["md", "form", "list", "buttons"], "fields": ["text", "textarea", "number", "check", "select", "cards", "buttons", "project-file", "project-folder", "period"], "commands": ["open", "form", "run", "view", "docs", "ask", "object"], "features": ["suggest", "suffix", "more", "sections", "preview", "live", "notice", "objects", "multi", "verbs", "object-screen", "quickline"], "icons": ["equation", "model", "note", "chart", "table", "other", "series", "group", "scenario"]};

/**
 * 폼의 칸을 절로 — 처음 나온 차례대로, 절마다 접지 않은 칸과 '더 보기'에 접은 칸(more)
 * @param {any[]} fields
 * @returns {{title: string, fields: any[], more: any[]}[]}
 */
export function groupSections(fields) {
  const out = [];
  const byTitle = new Map();
  for (const f of fields || []) {
    const title = typeof f.section === 'string' ? f.section : '';
    let s = byTitle.get(title);
    if (!s) {
      s = { title, fields: [], more: [] };
      byTitle.set(title, s);
      out.push(s);
    }
    (f.more ? s.more : s.fields).push(f);
  }
  return out;
}

/** 단추의 명령(data-do 의 JSON) — 객체가 아니면 null */
export function parseDo(text) {
  try {
    const v = JSON.parse(String(text ?? ''));
    return v && typeof v === 'object' && !Array.isArray(v) ? v : null;
  } catch {
    return null;
  }
}

/** equion 이 준 요청 글에 경로·이름을 채운다 ({path} · {name} · {names}) */
export function fillPrompt(template, vars) {
  return String(template ?? '').replace(/\{(path|names?)\}/g, (_, k) => String(vars?.[k] ?? ''));
}

/** 파일 경로들 → 그 폴더들 (위 폴더까지, 가나다 차례) */
export function foldersOf(paths) {
  const set = new Set();
  for (const p of paths || []) {
    const parts = String(p).replace(/\\/g, '/').split('/').slice(0, -1);
    for (let i = 1; i <= parts.length; i += 1) set.add(parts.slice(0, i).join('/'));
  }
  return [...set].filter(Boolean).sort((a, b) => a.localeCompare(b));
}

/** 파일이 받는 확장자인가 — accept 가 비면 모두 */
export function acceptsFile(path, accept) {
  if (!Array.isArray(accept) || !accept.length) return true;
  const low = String(path ?? '').toLowerCase();
  return accept.some((x) => low.endsWith(String(x).toLowerCase()));
}

// ---- 객체 중심 (D255) — 목록·여럿 고르기·메뉴·명령 줄의 계산 ----------------------------------------------

/** 화면의 자리(hash)와 고른 이름들 — 이름마다 한 줄 (이름에는 빈칸이 있을 수 있어도 줄바꿈은 없다) */
export const joinNames = (names) => (names || []).join('\n');
export const splitNames = (hash) => String(hash ?? '').split('\n').map((s) => s.trim()).filter(Boolean);

/**
 * 객체 목록의 묶음을 거르기 칸의 말로 — 이름(보일 글)·설명에 그 말이 든 항목만, 비는 묶음은 뺀다. 말이 비면 그대로
 * @param {any[]} sections
 * @param {string} word 소문자
 */
export function filterSections(sections, word) {
  const all = sections || [];
  if (!word) return all;
  const has = (x) => [x.name, x.label, x.info].some((v) => String(v ?? '').toLowerCase().includes(word));
  return all.map((s) => ({ ...s, items: (s.items || []).filter(has) })).filter((s) => s.items.length);
}

/**
 * Shift+누르기 — 보이는 이름들에서 두 이름 사이를 모두, 앞서 누른 것이 첫째가 되게 (둘 가운데 하나가 보이지 않으면 누른 것 하나)
 * @param {string[]} shown 보이는 행의 차례
 * @param {string|null} from 앞서 누른 것
 * @param {string} to 누른 것
 */
export function rangeNames(shown, from, to) {
  const a = shown.indexOf(from ?? '');
  const b = shown.indexOf(to);
  if (a < 0 || b < 0) return [to];
  const list = shown.slice(Math.min(a, b), Math.max(a, b) + 1);
  return a > b ? list.reverse() : list;
}

/** 여러 이름 가운데 아직 있는 것만 (터미널이 지웠을 수 있다). sections 가 없으면 그대로 */
export function aliveNames(names, sections) {
  if (!Array.isArray(sections)) return names || [];
  const have = new Set(sections.flatMap((s) => (s.items || []).map((x) => x.name)));
  return (names || []).filter((n) => have.has(n));
}

/**
 * 할 일 메뉴를 나눈다 — equion 이 준 차례대로 갈래(group)마다, 메뉴가 room 줄을 넘으면 갈래마다 앞의 몇만 두고 나머지는 '더 보기' 로 (D248 의 열두 줄)
 * @param {any[]} items
 * @param {number} room 할 일이 쓸 수 있는 줄 수 ('더 보기' 한 줄 포함)
 * @returns {{main: any[][], more: any[][]}}
 */
export function splitVerbs(items, room) {
  const groups = [...new Set((items || []).map((x) => x.group || ''))].map((g) => items.filter((x) => (x.group || '') === g));
  if ((items || []).length <= room || !groups.length) return { main: groups, more: [] };
  const keep = groups.map(() => 0);
  for (let left = room - 1; left > 0;) {   // 갈래마다 고르게 — 한쪽이 짧으면 남은 자리를 다른 갈래가
    let moved = false;
    for (let i = 0; i < groups.length && left > 0; i += 1) if (keep[i] < groups[i].length) { keep[i] += 1; left -= 1; moved = true; }
    if (!moved) break;
  }
  return { main: groups.map((g, i) => g.slice(0, keep[i])).filter((g) => g.length), more: groups.map((g, i) => g.slice(keep[i])).filter((g) => g.length) };
}

/** 글의 from~to 를 text 로 바꾼 글과 커서 자리 (제안·흐린 글자를 받을 때) */
export function replaceRange(value, from, to, text) {
  const v = String(value ?? '');
  const a = Math.max(0, Math.min(from, v.length));
  const b = Math.max(a, Math.min(to, v.length));
  return { value: v.slice(0, a) + text + v.slice(b), cursor: a + text.length };
}

/**
 * 더 치는 동안의 흐린 글자 — 앞서 받은 제안이 지금 글을 그대로 잇고 있으면 남은 부분 (새 답이 올 때까지 깜빡이지 않게), 아니면 ''
 * @param {string} full 앞서 받은 글과 흐린 글자를 이은 것
 * @param {string} value 지금 글
 */
export const restGhost = (full, value) => (value && full.length > value.length && full.startsWith(value) ? full.slice(value.length) : '');

/**
 * 제안 목록을 저절로 펼칠지 — 치던 낱말이 있거나 고를 것이 몇 안 되는 자리(선택지·고를 값·분석…). 식 안의 빈자리처럼 시리즈가 모두 맞는 곳과
 * 친 그대로인 하나뿐이면 펼치지 않는다 (Ctrl+Space 로는 언제든)
 * @param {any} r complete 의 답
 */
export function wantsList(r) {
  const items = r?.items || [];
  if (!items.length || !String(r.text || '').trim()) return false;
  const typed = r.token?.text || '';
  if (typed) return !(items.length === 1 && items[0].insert === typed);
  return items.every((x) => ['choice', 'option', 'analysis', 'model', 'scenario', 'period'].includes(x.kind));
}

/** 설명서를 물을 이름 — 첫 낱말, 분석(an)이면 고른 분석. 빈 줄이면 '' (꼴 표) */
export function helpTopic(text) {
  const words = String(text ?? '').trim().replace(/^\?\s*/, '').split(/\s+/).filter(Boolean);
  if (/^[^\s=]+\s*=/.test(String(text ?? '').trim())) return 'genr';   // 이름 = 식
  return words[0] === 'an' && /^[a-z_]\w*$/i.test(words[1] || '') ? words[1] : words[0] || '';
}
