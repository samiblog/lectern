// 보기 전용 (D269) — 원격 모드의 /view 화면인지와, 그 화면이 이 브라우저에 기억하는 것. 화면의 막대·메뉴·키는 viewbar.js.
//
// 보기 전용 화면은 같은 앱이고 다른 것은 둘이다: 페이지에 실린 토큰이 읽기만 되고(server.py 의 VIEW_READS), 화면이 막대 둘과 문서 하나로 줄어든다.
// 집 PC 의 설정·탭·마지막 위치는 원래 화면의 것이라 바꾸지 않는다 — 목록을 켰는지, 글자 크기, 읽던 문서와 자리는 이 브라우저(localStorage)에 둔다.
// 여러 모듈이 읽으므로 아무것도 불러오지 않는다 (순환이 생기지 않게 — solo.js 처럼).

/** 보기 전용 화면인지 */
export const viewing = document.querySelector('meta[name="lec-view"]')?.content === '1';

const WANT = 'lec-view';            // 이 브라우저는 보기 전용으로 — 주소 / 를 열면 /view 로 (bootguard.js)
const CONFIG = 'lec-view-config';   // 보기 전용 화면에서 바꾼 화면 설정
const PLACES = 'lec-view-places';   // 읽던 자리 {last: 폴더, docs: {폴더: {doc, scroll: {문서: 위치}}}}
const MAX_ROOTS = 20;
const MAX_DOCS = 40;

/** @returns {any} */
function read(key) {
  try {
    const v = JSON.parse(localStorage.getItem(key) || 'null');
    return v && typeof v === 'object' && !Array.isArray(v) ? v : {};
  } catch {
    return {};
  }
}

function write(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch { /* 기억하지 못할 뿐이다 */ }
}

/** 이 브라우저가 다음에도 보기 전용으로 열지 */
export function wantView(on) {
  try {
    if (on) localStorage.setItem(WANT, '1');
    else localStorage.removeItem(WANT);
  } catch { /* 다음에 다시 고르면 된다 */ }
}

/** 저절로 다시 불러와도 되는지 — 1분에 한 번까지 (다시 불러와도 같은 답이면 되풀이하지 않게) */
export function mayReload() {
  try {
    if (Date.now() - (Number(sessionStorage.getItem('lec-view-reload')) || 0) < 60000) return false;
    sessionStorage.setItem('lec-view-reload', String(Date.now()));
    return true;
  } catch {
    return false;
  }
}

// ---- 화면 설정 -----------------------------------------------------------------

/** 처음 값: 목차는 접어 두고, 목록은 파일 이름 대신 문서 제목으로 — 읽는 사람은 제목으로 찾는다 */
const FIRST = { sidebar_visible: true, toc_visible: false, show_titles: true };
/** 늘 이 값: 왼쪽은 문서만, 고치는 데 쓰는 표시와 마인드맵은 없다 */
const FIXED = { files_open: 'docs', line_numbers: false, vi_keys: false, overview_mindmap: false, startup_tips: false };

/** 이 브라우저에서 바꾼 화면 설정 */
export const viewConfig = () => read(CONFIG);

/** 화면 설정을 이 브라우저에 (집 PC 의 설정 파일에는 쓰지 않는다) */
export const keepViewConfig = (patch) => write(CONFIG, { ...read(CONFIG), ...patch });

/** 집 PC 의 설정에 이 화면의 것을 얹는다. PDF 를 '문서' 로 옮겨 둔 사람은 그대로 (D206), 오피스 파일은 뺀다 — 이 화면에서는 읽지 못한다 */
export function layConfig(config) {
  const kinds = Array.isArray(config.doc_kinds) ? config.doc_kinds.filter((k) => k === 'pdf') : [];
  return { ...config, doc_kinds: kinds, ...FIRST, ...viewConfig(), ...FIXED };
}

// ---- 읽던 자리 -----------------------------------------------------------------

/** 마지막에 보던 프로젝트 폴더 */
export const lastRoot = () => (typeof read(PLACES).last === 'string' ? read(PLACES).last : '');

/** 그 폴더에서 읽던 문서와 문서마다의 자리 {doc, scroll} — 없으면 null */
export function placeOf(root) {
  const p = read(PLACES).docs?.[root];
  return p && typeof p === 'object' ? { doc: typeof p.doc === 'string' ? p.doc : '', scroll: p.scroll && typeof p.scroll === 'object' ? p.scroll : {} } : null;
}

/** 읽던 자리를 적는다. doc 이 비면 폴더만 (폴더 개요를 보는 중) */
export function keepPlaceOf(root, doc = '', top = 0) {
  const all = read(PLACES);
  const docs = all.docs && typeof all.docs === 'object' ? all.docs : {};
  const was = docs[root];
  delete docs[root];   // 막 본 것이 끝으로 — 넘치면 오래된 폴더부터 버린다
  const scroll = { ...(was?.scroll || {}) };
  if (doc) {
    delete scroll[doc];
    scroll[doc] = Math.round(top);
  }
  docs[root] = { doc: doc || was?.doc || '', scroll: Object.fromEntries(Object.entries(scroll).slice(-MAX_DOCS)) };
  write(PLACES, { last: root, docs: Object.fromEntries(Object.entries(docs).slice(-MAX_ROOTS)) });
}
