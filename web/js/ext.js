// 꽂힌 것의 자리 (D256 — 서버 쪽은 lectern/extension.py). 같은 코드로 짓는 다른 판이 화면을 더하는 곳이고, Lectern 판은 아무것도 꽂지 않는다.
// 코어는 꽂힌 것의 이름도 하는 일도 모른다 — 아래의 자리에 넣은 함수를 부를 뿐이다 (tests/test_editions.py 가 지킨다).
// - 스크립트: index.html 의 <meta name="lec-ext"> 가 주소를 준다. boot() 이 맨 먼저 불러 register() 를, 화면이 다 이어진 뒤 init() 을 부른다 (main.js)
// - 키(addKeys)·F6 의 초점 자리(addStop)·파일 열기(addOpener)·문서의 우클릭 메뉴(addDocItems)·저장하지 않은 것(addUnsaved)·내보내기 전에 알릴 것(addExportNote)은 여기, 작업 공간은 spaces.js, 설명서의 장·단축키 묶음은 help.js, 문구는 i18n.js

const meta = /** @type {HTMLMetaElement | null} */ (document.querySelector('meta[name="lec-ext"]'));

/** 꽂힌 것의 이름 — Lectern 판이면 빈 글 */
export const EXT = meta?.content || '';
/** 창 제목에 보이는 앱의 이름 */
export const APP = meta?.dataset.title || 'Lectern';

const modules = [];

/** 스크립트를 부르고 register() — 다른 모듈의 init 보다 먼저 */
export async function loadExtension() {
  for (const src of (meta?.dataset.scripts || '').split(' ').filter(Boolean)) {
    const m = await import(src);
    modules.push(m);
    m.register?.();
  }
}

/** 화면이 다 이어진 뒤, 프로젝트 탭을 되살리기 전에 */
export async function initExtension() {
  for (const m of modules) await m.init?.();
}

/** 키 처리기 — 발표·장 모아 보기 다음, 다른 모든 키보다 먼저 본다. 다뤘으면 true */
const keys = new Set();
export const addKeys = (/** @type {(e: KeyboardEvent) => boolean} */ fn) => { keys.add(fn); };
export const extKey = (/** @type {KeyboardEvent} */ e) => [...keys].some((fn) => fn(e));

/** F6 이 도는 자리 — {el: 초점이 이 안이면 여기, shown(), go()}. 사이드바 다음에 붙는다 */
const stops = [];
export const addStop = (/** @type {{el: () => Element | null, shown: () => boolean, go: () => void}} */ stop) => { stops.push(stop); };
export const extStops = () => stops.filter((s) => s.shown());

/** 문서의 우클릭 메뉴에 더할 항목 (문서 안에 다는 표시는 class lec-ext-mark 로 — 인쇄·PDF·html 에서 걷는다) — (그 블록의 원문 줄 범위 [첫, 끝]) → 항목들. 블록만의 일 바로 다음에 붙는다 */
const docItems = [];
export const addDocItems = (/** @type {(range: number[]) => MenuItem[]} */ fn) => { docItems.push(fn); };
export const extDocItems = (/** @type {number[] | null} */ range) => (range ? docItems.flatMap((fn) => fn(range)) : []);

/**
 * 내보내기 전에 알릴 것 (D258) — (문서 칸) → {text, label, run} 또는 null. 내보내기 메뉴의 맨 위와 'PDF·인쇄' 창에 한 줄로 보이고, run 은 그것을 보거나 고치는 일.
 * 내보내기를 막지는 않는다
 */
const exportNotes = [];
export const addExportNote = (/** @type {(pane: any) => {text: string, label: string, run: () => void} | null} */ fn) => { exportNotes.push(fn); };
export const extExportNotes = (/** @type {any} */ pane) => (pane ? exportNotes.map((fn) => fn(pane)).filter((x) => !!x) : []);

/** 저장하지 않은 것 — (프로젝트 탭) → 사람에게 보일 이름들. 프로젝트를 닫거나 화면을 다시 불러오거나 앱을 끄기 전에 코어의 편집과 함께 묻는다. 바뀌면 'unsaved' 이벤트를 낸다 */
const unsaved = [];
export const addUnsaved = (/** @type {(tab: Tab) => string[]} */ fn) => { unsaved.push(fn); };
export const extUnsaved = (/** @type {Tab} */ tab) => unsaved.flatMap((fn) => fn(tab));

/** 파일 여는 법: 확장자('.x') → 그 파일을 여는 함수 (경로). 목록·링크에서 연 파일이 기본 앱으로 가기 전에 본다 */
const openers = new Map();
export const addOpener = (/** @type {string} */ ext, /** @type {(path: string) => void} */ fn) => { openers.set(ext.toLowerCase(), fn); };
export function openByExt(path) {
  const fn = openers.get(/\.[^./\\]+$/.exec(path)?.[0].toLowerCase() || '');
  if (!fn) return false;
  fn(path);
  return true;
}
