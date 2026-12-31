// 분석 엔진(equion 작업 프로세스)과 주고받기 (S2): 요청 하나하나와 프로젝트마다의 상태 — 파일 목록 · 객체 목록 · 동작 목록.
// 계산은 서버가 띄운 equion 이 한다 (studio/engine.py — POST /api/equion/call). 무엇을 고르고 무엇을 할 수 있는지는 모두 equion 이 보낸다.
// 화면을 부르지 않는다 — 그리는 쪽(files·windows·forms·output)이 이 모듈을 부른다.

import { getJSON, postJSON } from '/static/js/api.js';
import { toast } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { fillPrompt, progressView } from './data.js';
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
 * files 는 .equion 파일들, outlines 는 파일 → 객체 목록(objects 의 답), secs 는 사람이 접고 펼친 묶음('파일\n종류' → 펼쳤나), pick 은 목록에서 고른 것,
 * wins·active 는 객체 창 (windows.js), before 는 미리보기 앞에 보던 창 (S16), view 는 나란히 놓았을 때 자리마다의 창 (tiles.js — 빈 자리는 null), logs 는 파일 → 출력 기록 (output.js), drafts 는 파일 → 치다 만 명령 줄 (cmdline.js)
 */
export function stateOf(tab) {
  const saved = tab.ext || {};
  return (tab.studio ??= {
    files: null, open: new Set(saved.open || []), outlines: new Map(), catalog: null, error: '', loading: null, secs: new Map((saved.folds || []).map(([path, kind, open]) => [`${path}\n${kind}`, open])),
    pick: { path: '', names: [], anchor: null }, prompts: {}, quick: null,
    wins: [], active: null, before: null, view: [], restored: false, logs: new Map(), drafts: new Map(), pending: null, queue: null,
    layout: { width: saved.width ?? null, files: saved.files ?? null, output: saved.output ?? null, filesOff: !!saved.filesOff, outputOff: !!saved.outputOff,
      info: !!saved.info, byName: !!saved.byName, tiles: saved.tiles || '', lastTiles: saved.lastTiles || '', tx: saved.tx ?? null, ty: saved.ty ?? null },   // info·byName: 변수를 설명과 함께 · 이름 차례로 (S11)
  });
}

/**
 * 요청의 줄 — 작업 프로세스는 한 번에 하나만 하므로 화면도 프로젝트마다 하나씩만 보낸다. 한꺼번에 보내면 긴 계산 동안 브라우저의 연결(주소마다 여섯)이
 * 기다리는 요청으로 차서 진행을 묻거나 멈추는 요청까지 막힌다. queue 가 null 이면 아무도 하지 않는 중
 * @type {(tab: any, work: string) => Promise<void>}
 */
const turnOf = (tab, work) => new Promise((go, drop) => {
  const st = stateOf(tab);
  if (st.queue) st.queue.push({ work, go, drop });
  else { st.queue = []; go(); }
});
const passOn = (st) => { const next = st.queue.shift(); if (next) next.go(); else st.queue = null; };
const queued = (tab, work) => (stateOf(tab).queue || []).find((x) => x.work === work);
/** 치는 동안의 짧은 요청 — 줄 서지 않는다. 계산 중이면 서버가 곧 busy 로 답한다 (engine.quick) */
const isQuick = (op, args) => op === 'complete' || (op === 'line' && args.dry === true);

/** 요청 하나 — 오류면 {message, kind} 를 단 Error 를 던진다. work 는 오래 걸릴 수 있는 일의 표 (startWork) */
export async function call(tab, op, args = {}, work = '') {
  if (isQuick(op, args)) return send(tab, op, args, work);
  await turnOf(tab, work);
  try { return await send(tab, op, args, work); } finally { passOn(stateOf(tab)); }
}

async function send(tab, op, args, work) {
  try {
    const r = await postJSON('/api/equion/call', { p: tab.id, op, args, ...(work ? { work } : {}) });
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
  const was = st.outlines.get(path);
  st.outlines.set(path, o);
  const f = (st.files || []).find((x) => x.path === path);
  if ((was && was.revision !== o.revision) || (f && f.revision !== o.revision)) (st.moved ??= new Set()).add(path);   // 읽어 보니 그사이 바뀌었다 — 창과 기록에 알릴 것 (refreshList 가, 여기서 한 일이면 applied 가 걷는다)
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

const WATCH_FIRST = 600;   // 이보다 짧은 일은 진행을 묻지 않는다
const WATCH_EVERY = 400;
let works = 0;

/**
 * 오래 걸릴 수 있는 일 하나 (S9) — id 를 call 에 함께 보내면 그동안의 진행을 show 로 받고, stop 으로 그 일만 멈춘다. 끝나면 꼭 end.
 * 멈춘 일의 call 은 kind 'cancelled' 로 끝난다 — 멈추기 전에 이미 끝났으면 보통의 답이 온다
 * @param {any} tab
 * @param {(view: ReturnType<typeof progressView> & {stopping: boolean}) => void} show
 * @param {{id: string, gone: () => void}} [other] 화면을 다시 불러오기 전에 시킨 일 — 그 표와, 끝났을 때 할 일
 */
export function startWork(tab, show, other) {
  works += 1;
  const id = other?.id || `w${Date.now().toString(36)}-${works}`;
  let over = false;
  let stopping = false;
  let last = progressView({ state: 'running' });
  let timer = 0;
  const draw = () => { if (!over) show({ ...last, stopping }); };
  const ask = async () => {
    if (queued(tab, id)) { last = progressView({ state: 'waiting' }); draw(); } else try {
      const p = await getJSON(`/api/equion/progress?p=${encodeURIComponent(tab.id)}&work=${id}`);
      if (p.state !== 'none') { last = progressView(p); draw(); } else if (other && !over) { over = true; other.gone(); }
    } catch { /* 다음에 다시 */ }
    if (!over) timer = window.setTimeout(ask, WATCH_EVERY);
  };
  timer = window.setTimeout(ask, other ? 0 : WATCH_FIRST);
  return {
    id,
    stop() {
      if (over || stopping) return;
      const mine = queued(tab, id);
      if (mine) {   // 아직 보내지 않았다 — 줄에서 뺀다
        stateOf(tab).queue = stateOf(tab).queue.filter((x) => x !== mine);
        mine.drop(Object.assign(new Error(t('그만두었습니다 — 파일은 그대로입니다')), { kind: 'cancelled' }));
        return;
      }
      stopping = true;
      draw();
      postJSON('/api/equion/stop', { p: tab.id, work: id }).then((r) => { if (r.state === 'none') { stopping = false; draw(); } }, (e) => { stopping = false; draw(); toast(e.message, 'error'); });
    },
    end() { over = true; clearTimeout(timer); },
  };
}

/** 이 화면이 시키지 않은 도는 일의 표 — 화면을 다시 불러오기 전에 시킨 것. 없으면 빈 글 */
export const runningWork = (tab) => getJSON(`/api/equion/progress?p=${encodeURIComponent(tab.id)}`).then((p) => (p.state === 'none' ? '' : p.work), () => '');

/** AI 도구에 맡기는 요청 글 — equion 이 준 글에 경로와 이름을 채운다 (터미널에 Enter 없이 — D51) */
export function askPrompt(tab, path = '', names = []) {
  const p = stateOf(tab).prompts;
  const name = names.join(' ');
  if (!path) return p.start || t('equion 으로 일해 줘 — 먼저 equion guide 를 읽고: ');
  const tpl = names.length > 1 && p.objects ? p.objects : name ? p.object : p.file;
  if (tpl) return fillPrompt(tpl, { path, name, names: name });
  return t('작업 파일 @{path} 로 일해 줘 — 먼저 equion guide 를 읽고, equion {path} show {name} 으로 지금 상태를 본 뒤: ', { path, name });
}
