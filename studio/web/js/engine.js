// 분석 엔진(equion 작업 프로세스)과 주고받기 (S2): 요청 하나하나와 프로젝트마다의 상태 — 파일 목록 · 객체 목록 · 동작 목록.
// 계산은 서버가 띄운 equion 이 한다 (studio/engine.py — POST /api/equion/call). 무엇을 고르고 무엇을 할 수 있는지는 모두 equion 이 보낸다.
// 화면을 부르지 않는다 — 그리는 쪽(files·windows·forms·output)이 이 모듈을 부른다.

import { getJSON, postJSON } from '/static/js/api.js';
import { toast } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { fillPrompt } from './data.js';
import { exhibitsIn } from './sourcedata.js';

/** @type {{ready: boolean, version?: string, problem?: string, bundled?: boolean, newer?: string}} */
let engine = { ready: false };
export const engineInfo = () => engine;

/** 쓸 equion 이 있는지 — 작업 프로세스는 처음 요청할 때 뜬다. 원격 모드는 서버가 정해 까닭을 준다 */
export async function loadStatus() {
  try {
    engine = await getJSON('/api/equion/status');
  } catch (e) {
    engine = { ready: false, problem: /** @type {any} */ (e).message };
  }
  return engine;
}

/**
 * 프로젝트 탭마다의 상태.
 * files 는 .equion 파일들, outlines 는 파일 → 객체 목록(objects 의 답), secs 는 사람이 접고 펼친 묶음, pick 은 목록에서 고른 것,
 * wins·active 는 객체 창 (windows.js), logs 는 파일 → 출력 기록 (output.js), drafts 는 파일 → 치다 만 명령 줄 (cmdline.js)
 */
export function stateOf(tab) {
  const saved = tab.ext || {};
  return (tab.studio ??= {
    files: null, open: new Set(saved.open || []), outlines: new Map(), catalog: null, error: '', loading: null, secs: new Map(),
    pick: { path: '', names: [], anchor: null }, prompts: {}, quick: null,
    wins: [], active: null, restored: false, logs: new Map(), drafts: new Map(), pending: null,
    layout: { width: saved.width ?? null, files: saved.files ?? null, output: saved.output ?? null, filesOff: !!saved.filesOff, outputOff: !!saved.outputOff },
  });
}

/** 요청 하나 — 오류면 {message, kind} 를 단 Error 를 던진다 */
export async function call(tab, op, args = {}) {
  try {
    const r = await postJSON('/api/equion/call', { p: tab.id, op, args });
    const st = stateOf(tab);
    if (r.prompts && Object.keys(r.prompts).length) st.prompts = r.prompts;
    if (r.quick) st.quick = r.quick;
    return r.result;
  } catch (e) {
    const err = /** @type {any} */ (e);
    err.kind = String(err.code || '').replace(/^equion_/, '') || 'internal';
    throw err;
  }
}

export async function loadCatalog(tab) {
  const st = stateOf(tab);
  st.catalog ??= await call(tab, 'catalog');
  return st.catalog;
}

export async function loadList(tab) {
  const st = stateOf(tab);
  st.loading ??= call(tab, 'list').then((r) => { st.files = r.files; st.error = ''; }, (e) => { st.error = e.message; }).finally(() => { st.loading = null; });
  await st.loading;
  return st.files || [];
}

/** 파일 하나의 안 — 묶음(sections)마다의 객체와 머리 한 줄(head)·고친 차례(revision) */
export async function loadOutline(tab, path) {
  const o = await call(tab, 'objects', { path });
  const st = stateOf(tab);
  st.outlines.set(path, o);
  const f = (st.files || []).find((x) => x.path === path);
  if (f) f.revision = o.revision;
  return o;
}

/** 그 파일의 객체 하나 (없으면 null) */
export const itemOf = (tab, path, name) => (stateOf(tab).outlines.get(path)?.sections || []).flatMap((s) => s.items || []).find((x) => x.name === name) || null;

// ---- 보고서로 보낸 표의 출처가 묻는 것 (S5 — source.js · 보내기) -------------------------------------
// 분석 공간의 목록(files · outlines)은 건드리지 않는다 — files.js 가 앞의 고친 차례와 견주어 창을 새로 그리므로, 여기서 먼저 바꾸면 그 일을 놓친다.

/** 지금의 작업 파일들 — 함께 물으면 한 번만 */
export function filesNow(tab) {
  const st = stateOf(tab);
  st.listing ??= call(tab, 'list').then((r) => r.files || []).finally(() => { st.listing = null; });
  return st.listing;
}

/** 그 파일의 지금 내용으로 본 것들을 담아 두는 곳 — 파일이 바뀌면 비운다 */
function lookBox(tab, file) {
  const looks = (stateOf(tab).looks ??= new Map());
  const key = [file.revision, file.modified, file.size].join(' ');
  if (looks.get(file.path)?.key !== key) looks.set(file.path, { key, views: new Map(), names: null });
  return looks.get(file.path);
}

/** 그 파일의 객체 이름 → 낡았는지 */
export function namesNow(tab, file) {
  const box = lookBox(tab, file);
  box.names ??= call(tab, 'objects', { path: file.path })
    .then((o) => new Map((o.sections || []).flatMap((s) => s.items || []).map((x) => [x.name, !!x.stale])), (e) => { box.names = null; throw e; });
  return box.names;
}

/** 보기 명령 하나의 지금 결과 — {lines, list: 표·차트들}. 파일을 고치는 명령은 서버가 하지 않는다 */
export function lookAt(tab, file, view) {
  const { views } = lookBox(tab, file);
  if (!views.has(view)) {
    views.set(view, postJSON('/api/equion/look', { p: tab.id, path: file.path, text: view }).then(({ result }) => {
      const lines = String(result?.md || '').replace(/\r\n?/g, '\n').split('\n');
      return { lines, list: exhibitsIn(lines) };
    }, (e) => {
      const err = /** @type {any} */ (e);
      err.kind = String(err.code || '').replace(/^equion_/, '') || 'internal';
      if (!/^(input|missing|denied)$/.test(err.kind)) views.delete(view);   // 바쁘거나 끊긴 것은 다시 묻는다
      throw err;
    }));
  }
  return views.get(view);
}

/** 하던 계산을 그만둔다 — 다음 요청 때 작업 프로세스가 다시 뜬다 */
export const stopWork = (tab) => postJSON('/api/equion/stop', { p: tab.id }).then(() => toast(t('그만두었습니다 — 파일은 그대로입니다')));

/** AI 도구에 맡기는 요청 글 — equion 이 준 글에 경로와 이름을 채운다 (터미널에 Enter 없이 — D51) */
export function askPrompt(tab, path = '', names = []) {
  const p = stateOf(tab).prompts;
  const name = names.join(' ');
  if (!path) return p.start || t('equion 으로 일해 줘 — 먼저 equion guide 를 읽고: ');
  const tpl = names.length > 1 && p.objects ? p.objects : name ? p.object : p.file;
  if (tpl) return fillPrompt(tpl, { path, name, names: name });
  return t('작업 파일 @{path} 로 일해 줘 — 먼저 equion guide 를 읽고, equion {path} show {name} 으로 지금 상태를 본 뒤: ', { path, name });
}
