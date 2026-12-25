// 서버 API 호출과 네이티브(pywebview) 기능 연결

import { S, emit } from './store.js';
import { solo } from './solo.js';
import { viewing, viewConfig, keepViewConfig, layConfig, mayReload } from './viewmode.js';
import { toast, docUrl } from './util.js';
import { t } from './i18n.js';
import { openByExt } from './ext.js';

/** 원격 모드 (D229 — app.py --remote): Cloudflare Access 너머의 브라우저. 집 PC 의 화면·클립보드·개인 폴더에 닿는 일은 하지 않는다 */
export const remoteMode = () => S.mode === 'remote';

const pageToken = (() => {   // 원격 모드의 /api 토큰 — 서버가 페이지에 싣는다 (창 모드는 pywebview 가 준다)
  const v = document.querySelector('meta[name="lec-token"]')?.content || '';
  return v && !v.includes('{') ? v : '';
})();

/** /api 토큰 — 창 모드는 pywebview 의 것, 원격 모드는 페이지에 실린 것. 브라우저 개발 모드는 없다 */
export const apiToken = () => window.pywebview?.token || pageToken;

function headers(extra = {}) {
  const h = { ...extra };
  const token = apiToken();
  if (token) h['X-Token'] = token;
  return h;
}

/** @type {Record<string, number>} */
const lostAt = {};
/** 원격 모드에서 집 PC 에 닿지 못했을 때 (D229) — 무엇을 하면 되는지 한 번 알린다 (까닭마다 1분에 한 번까지 —
 * 다시 띄우는 사이에 '응답하지 않습니다' 가 먼저 떠도 뒤의 '다시 시작됐습니다' 가 막히지 않게).
 * lost: 로그인 시간이 지나 Cloudflare 가 로그인 쪽으로 돌려 fetch 가 실패했다, down: PC 의 Lectern 이 꺼져 Cloudflare 가 5xx 를 줬다,
 * restarted: 집 PC 의 Lectern 이 다시 떠서 이 페이지의 토큰이 지난 것이 됐다 (서버가 code 'restarted' 로 알린다)
 * @param {'lost' | 'down' | 'restarted'} kind */
function remoteLost(kind) {
  if (!remoteMode() || Date.now() - (lostAt[kind] || 0) < 60000) return;
  lostAt[kind] = Date.now();
  if (viewing) {   // 보기 전용 (D269) — 잃을 편집이 없으니 스스로 다시 불러온다. 휴대폰에는 F5 도 없다
    if (kind === 'restarted' && mayReload()) location.reload();
    else toast(kind === 'lost' ? t('집 PC 의 Lectern 에 닿지 못했습니다 — 로그인 시간이 지났을 수 있습니다. 이 페이지를 새로 고치면 다시 로그인합니다')
      : t('집 PC 의 Lectern 이 응답하지 않습니다 — 꺼졌거나 잠들었을 수 있습니다. 켜진 뒤 이 페이지를 새로 고치세요'), 'error', 10000);
    return;
  }
  const text = {
    lost: t('집 PC 의 Lectern 에 닿지 못했습니다 — 로그인 시간이 지났을 수 있습니다. F5 를 누르면 다시 로그인합니다'),
    down: t('집 PC 의 Lectern 이 응답하지 않습니다 — 꺼졌거나 잠들었을 수 있습니다. 켠 뒤 F5 를 누르면 다시 불러옵니다'),
    restarted: t('집 PC 의 Lectern 이 다시 시작됐습니다 — F5 를 누르면 다시 불러옵니다'),
  }[kind];
  toast(text, 'error', 10000);
}
const DOWN = new Set([502, 503, 504, 520, 521, 522, 523, 524, 525, 526, 530]);   // Cloudflare 가 PC 에 닿지 못할 때의 답

async function check(res) {
  if (res.ok) return res;
  if (DOWN.has(res.status)) remoteLost('down');
  let message = `HTTP ${res.status}`;
  let code = '';
  let body = null;
  try {
    body = await res.json();
    if (body?.error) message = body.error;
    if (body?.code) code = body.code;
  } catch { /* 본문이 JSON이 아님 */ }
  if (code === 'restarted') remoteLost('restarted');
  const err = /** @type {any} */ (new Error(message));
  err.status = res.status;
  if (code) err.code = code;   // 서버가 붙인 까닭의 이름 (응답의 code)
  err.body = body;   // 오류와 함께 온 다른 값
  throw err;
}

/** 받기만 하는 요청 — 연결이 잠깐 실패한 것이면 한 번 더 (D81. 다시 보내도 되는 요청에만 쓴다) */
async function fetchRetry(path, options) {
  try {
    return await fetch(path, options);
  } catch {
    await new Promise((r) => setTimeout(r, 200));
    return fetch(path, options).catch((e) => { remoteLost('lost'); throw e; });
  }
}

/** extra: 더 붙일 헤더 (터미널 API 의 X-Term — terminal.js) */
export async function getJSON(path, extra = {}) {
  const res = await fetchRetry(path, { headers: headers(extra), cache: 'no-store' });
  return (await check(res)).json();
}

/**
 * signal: 기다리는 요청을 그만둘 때 (터미널 출력의 긴 폴링 — terminal.js)
 * @param {string} path
 * @param {any} [body]
 * @param {Record<string, any>} [extra]
 * @param {{ signal?: AbortSignal }} [options]
 */
export async function postJSON(path, body, extra = {}, { signal } = {}) {
  const res = await fetch(path, {
    method: 'POST',
    headers: headers({ ...extra, 'Content-Type': 'application/json' }),
    body: JSON.stringify(body ?? {}),
    signal,
  }).catch((e) => { if (e?.name !== 'AbortError') remoteLost('lost'); throw e; });
  const out = await (await check(res)).json();
  if (path === '/api/save') emit('saved', { p: body?.p, path: body?.path });   // 따라 해 보기의 확인 (D242)
  return out;
}

export async function getText(path) {
  const res = await fetchRetry(path, { cache: 'no-store' });
  return (await check(res)).text();
}

const saving = new Map();   // 저장하러 보낸 설정 열쇠와 그 수 (D159 — 다른 창의 변경을 받을 때 이 창이 막 바꾼 값을 덮지 않게)

/** 설정 일부를 저장한다. 실패해도 화면 동작에는 영향이 없다. */
export async function saveConfig(patch) {
  Object.assign(S.config, patch);
  if (viewing) return keepViewConfig(patch);   // 보기 전용 (D269) — 이 브라우저에만
  if (solo && !(solo.deck && ['slide_theme', 'pptx_style', 'recent_templates'].some((k) => k in patch))) return;   // 독립창의 화면 설정은 그 창에서만 (D95 — 설정은 메인 창의 것이다). 슬라이드 창의 스타일만 저장한다 (D96)
  const keys = Object.keys(patch);
  for (const k of keys) saving.set(k, (saving.get(k) || 0) + 1);
  try {
    await postJSON('/api/config', patch);
  } catch (e) {
    console.warn('설정 저장 실패', e);   // i18n-ok (개발자 도구에만)
  } finally {
    for (const k of keys) saving.set(k, saving.get(k) - 1);
  }
}

// ---- 설정 따르기 (D159) — 설정은 Lectern 전체에 하나다. 다른 창(독립창·슬라이드 창·메인 창)이나 설정 파일에서 바뀐 값을 이 창에도 입힌다 ----
// 변경 확인(watch.js)의 대답에 설정의 판 번호가 오고, 이 창이 아는 번호와 다르면 설정을 다시 받는다. 이 창이 마지막으로 받은 서버의 값과
// 달라진 열쇠만 고른다 — 독립창에서만 바꾼 화면 설정(D95)은 다른 창이 그 열쇠를 바꿀 때까지 그대로 둔다.
// 사이드바·목차·터미널의 폭과 보임, 검색·최근 변경의 단추, 사이드바의 펼친 묶음처럼 창마다의 화면 상태는 따르지 않는다.
const FOLLOW = ['language', 'theme', 'slide_theme', 'theme_groups', 'diagram_style', 'diagram_colors', 'docmap_style', 'table_style', 'pptx_style', 'font_scale', 'doc_width', 'line_numbers', 'show_titles', 'doc_kinds', 'side_sort', 'clip_sort',
  'toc_hidden_parts', 'math', 'md_breaks', 'external_images', 'vi_keys', 'editor_keys', 'restore_last', 'expand_first_level', 'terminal_position',
  'terminal_follow_style', 'terminal_font_size', 'terminal_composer', 'csv_stats', 'table_align', 'activity_claude', 'print_font', 'print_margin', 'print_margin_mm', 'print_header', 'print_page_numbers',
  'ai_tool', 'ai_scope_guide', 'ai_scope_skills', 'ai_style_where', 'ai_style', 'ai_suggest', 'recent_md_styles', 'recent_templates', 'recent_puts', 'recent_chars'];
let served = null;   // 이 창이 마지막으로 받은 서버의 설정

/** 처음 설정을 받는다 (main.js) — 따르기의 기준도 이것 */
export async function loadConfig() {
  const config = await getJSON('/api/config');
  served = structuredClone(config);
  return viewing ? layConfig(config) : config;
}

/** 변경 확인이 알려 준 판 번호 rev 가 이 창의 것과 다르면 설정을 다시 받아, 달라진 열쇠를 입히고 'config-follow' (열쇠의 Set) 를 알린다 */
export async function followConfig(rev) {
  if (rev === S.config._rev) return;
  const fresh = await getJSON('/api/config');
  const mine = viewing ? viewConfig() : {};   // 보기 전용 (D269) — 이 브라우저에서 바꾼 것은 그대로 둔다
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const keys = FOLLOW.filter((k) => !same(fresh[k], served?.[k]) && !same(fresh[k], S.config[k]) && !(saving.get(k) > 0) && !(k in mine));
  served = fresh;
  S.config._rev = fresh._rev;
  if (!keys.length) return;
  const next = viewing ? layConfig(fresh) : fresh;
  for (const k of keys) S.config[k] = next[k];
  emit('config-follow', new Set(keys));
}

const OPEN_RESULT = {
  editor: t('편집기로 열었습니다'),
  default: t('기본 앱으로 열었습니다'),
  reveal: t('탐색기에서 파일을 표시했습니다'),
  folder: t('폴더를 열었습니다'),
};

/**
 * 선택된 탭의 프로젝트 안 파일을 OS에 넘겨 연다 (md가 아닌 링크, 트리의 '편집기로 열기', 문서 외 파일).
 * how: 'editor' 면 기본 앱으로 여는 형식(csv 등)도 편집기로. 어떻게 열지는 서버가 정한다 (실행하지 않는다 — osutil.open_path)
 */
/** '폴더' 묶음의 숨긴 파일인지 (D203 — 보기만, 서버에 hidden 을 함께 보낸다) */
export const hiddenFile = (tab, path) => !!tab?.others?.hiddenSet?.has(path);

export async function openExternal(path, line, how) {
  if (!how && openByExt(path)) return;   // 꽂힌 것이 여는 파일 (D256 — ext.js)
  if (remoteMode()) return openInBrowser(S.tab, path);   // 원격 모드 (D229) — 집 PC 의 앱 대신 이 브라우저의 새 탭에서
  try {
    const r = await postJSON('/api/open-external', { p: S.tab?.id, path, line, how, ...(hiddenFile(S.tab, path) ? { hidden: true } : {}) });
    toast(OPEN_RESULT[r.action] || t('열었습니다'));
  } catch (e) {
    toast(e.status === 404 ? t('파일을 찾을 수 없습니다: {path}', { path }) : t('열지 못했습니다: {error}', { error: e.message }), 'error');
  }
}

/** 탐색기에서 보기. path 가 '' 면 프로젝트 폴더 (탭 우클릭) */
export async function revealInExplorer(path, tab = S.tab) {
  if (remoteMode()) {   // 원격 모드 (D229) — 탐색기 대신 파일이면 이 브라우저의 새 탭에서 (보이거나 내려받는다)
    if (path) openInBrowser(tab, path);
    else toast(t('원격 모드에서는 탐색기를 열지 않습니다'), 'error');
    return;
  }
  try {
    await postJSON('/api/reveal', { p: tab?.id, path, ...(hiddenFile(tab, path) ? { hidden: true } : {}) });
  } catch (e) {
    toast(t('탐색기에서 열지 못했습니다: {error}', { error: e.message }), 'error');
  }
}

/** 원격 모드 (D229): 프로젝트 안 파일을 이 브라우저의 새 탭에서 연다 — 브라우저가 보이거나(PDF·그림·글) 내려받는다(Word·엑셀 등) */
export function openInBrowser(tab, path) {
  if (!tab || !path) return;
  const hidden = hiddenFile(tab, path) ? `?hidden=${encodeURIComponent(apiToken() || '1')}` : '';
  window.open(`${docUrl(tab, path)}${hidden}`, '_blank', 'noopener');
  toast(t('브라우저의 새 탭에서 엽니다 — 집 PC 의 앱은 쓰지 않습니다 (원격 모드)'));
}

export const native = {
  has: (name) => typeof window.pywebview?.api?.[name] === 'function',

  async chooseFolder() {
    if (native.has('choose_folder')) return window.pywebview.api.choose_folder();
    const p = window.prompt(t('열 폴더의 전체 경로를 입력하세요 (브라우저 개발 모드)'));
    return p ? p.trim() : null;
  },

  setTitle(title) {
    document.title = remoteMode() ? t('{title} (원격)', { title }) : title;   // 원격 모드 (D229) — 브라우저 탭에서 집 PC 의 것임을 알게
    if (native.has('set_title')) window.pywebview.api.set_title(title)?.catch?.(() => {});
  },

  /** 독립창을 띄운다 (D95 — query 는 solo.soloQuery). 띄웠으면 true */
  async openWindow(query) {
    if (native.has('open_window')) return window.pywebview.api.open_window(query);
    return !!window.open(`/${query}`, '_blank', 'popup,width=1000,height=760');   // 브라우저 개발 모드
  },

  closeWindow() {
    if (native.has('close_window')) window.pywebview.api.close_window();
    else window.close();
  },

  /** 이 독립창이 닫힌다 — 다른 창의 보낼 곳에서 빠지게. 닫히는 중에도 닿도록 keepalive */
  tellGone(id) {
    fetch('/api/window-gone', { method: 'POST', keepalive: true, headers: headers({ 'Content-Type': 'application/json' }), body: JSON.stringify({ w: id }) }).catch(() => {});
  },
};
