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
export const V2_UI = {"blocks": ["md", "form", "list", "buttons"], "fields": ["text", "textarea", "number", "check", "select", "cards", "buttons", "project-file", "project-folder", "period"], "commands": ["open", "form", "run", "view", "docs", "ask"], "features": ["suggest", "suffix", "more", "sections", "preview", "live", "notice"], "icons": ["equation", "model", "note", "chart", "table", "other"]};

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

/** equion 이 준 요청 글에 경로·이름을 채운다 ({path} · {name}) */
export function fillPrompt(template, vars) {
  return String(template ?? '').replace(/\{(path|name)\}/g, (_, k) => String(vars?.[k] ?? ''));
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

