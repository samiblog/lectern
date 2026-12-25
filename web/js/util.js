// 공용 도우미 함수

import { t } from './i18n.js';
import { viewing } from './viewmode.js';

/** @type {(sel: string, root?: ParentNode) => any} */
export const $ = (sel, root = document) => root.querySelector(sel);
/** @type {(sel: string, root?: ParentNode) => any[]} */
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

/** 'docs/한글 문서.md' → URL 경로 조각마다 인코딩 */
export const encodePath = (p) => p.split('/').map(encodeURIComponent).join('/');

/** 탭(프로젝트) 안 파일의 주소: /doc/<탭 id>/<경로>. 상대경로 링크·그림은 이 주소를 기준으로 푼다 (doc.js 의 resolveRef) */
export const docUrl = (tab, p) => `/doc/${tab.id}/${encodePath(p)}`;

export const basename = (p) => p.slice(p.lastIndexOf('/') + 1);
export const dirname = (p) => (p.includes('/') ? p.slice(0, p.lastIndexOf('/')) : '');
// 서버(scanner.natural_key)와 같은 자연 정렬: 숫자 부분은 수로, 나머지는 소문자로 ('2장' < '10장')
const natKey = (s) => s.split(/(\d+)/).map((w, i) => (i % 2 ? Number(w) : w.toLowerCase()));
export function natCompare(a, b) {
  const x = natKey(a);
  const y = natKey(b);
  for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
  return x.length - y.length;
}

/** 앱 안에서 여는 링크 → 그 대상 {type, path, hash?, line?} (doc.js 가 적고 docmenu.js 가 읽는다). 요소의 속성은 문서가 심을 수 있어 믿지 않는다 */
export const linkTargets = new WeakMap();

export const isMd = (p) => /\.(md|markdown)$/i.test(p);
export const isHtml = (p) => /\.html?$/i.test(p);
export const isPdf = (p) => /\.pdf$/i.test(p);   // 보기만 하는 문서 (D201 — pdfview.js)

/** 지금 화면의 문서 내용 뿌리: md 는 #lec-view, html 문서는 iframe 의 body (htmldoc.js) */
export function docRoot() {
  const frame = document.querySelector('#lec-view > iframe.lec-html:not(.lec-loading)');
  return frame?.contentDocument?.body || document.querySelector('#lec-view');
}

/** 요소·Range 의 화면 좌표. html 문서(iframe) 안의 것은 iframe 위치만큼 더한다 */
export function screenRect(node) {
  const r = node.getBoundingClientRect();
  const doc = node.ownerDocument || node.startContainer?.ownerDocument;
  const frame = doc?.defaultView?.frameElement;
  if (!frame) return r;
  const f = frame.getBoundingClientRect();
  return { top: r.top + f.top, bottom: r.bottom + f.top, left: r.left + f.left, right: r.right + f.left, width: r.width, height: r.height };
}

const pad = (n) => String(n).padStart(2, '0');
const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();

/** 유닉스 초 → 'YYYY-MM-DD HH:MM' */
export function formatDateTime(sec) {
  const d = new Date(sec * 1000);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** 바이트 → '532 B', '12.4 KB', '3.1 MB' (탐색기처럼 1024 단위) */
export function formatSize(n) {
  if (!Number.isFinite(n)) return '';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  let v = n;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i += 1;
  }
  return `${i === 0 || v >= 10 ? Math.round(v) : v.toFixed(1)} ${units[i]}`;
}

export const formatClock = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];   // 영어 날짜 (t 의 mon)

/** 유닉스 초 → '방금', '5분 전', '어제', '10월 3일' */
export function timeAgo(sec) {
  if (!sec) return '';
  const diff = Date.now() / 1000 - sec;
  if (diff < 45) return t('방금');
  if (diff < 3600) return t('{n}분 전', { n: Math.max(1, Math.round(diff / 60)) });
  const d = new Date(sec * 1000);
  const now = new Date();
  const days = Math.round((startOfDay(now) - startOfDay(d)) / 86400000);
  if (days === 0) return t('{n}시간 전', { n: Math.round(diff / 3600) });
  if (days === 1) return t('어제');
  if (days < 7) return t('{n}일 전', { n: days });
  if (d.getFullYear() === now.getFullYear()) return t('{m}월 {d}일', { m: d.getMonth() + 1, d: d.getDate(), mon: MONTHS[d.getMonth()] });
  return `${d.getFullYear()}.${d.getMonth() + 1}.${d.getDate()}`;
}

/**
 * 원문 줄 범위의 글: [12, 12] → '12행', [12, 20] → '12~20행' (Claude용 위치 '@경로 12~20행' — D24)
 * @type {(range: number[]) => string}
 */
export const rangeText = ([a, b]) => (a === b ? t('{a}행', { a }) : t('{a}~{b}행', { a, b }));

/** 조각의 담은 곳 '경로 12~20행' — PDF 에서 담은 것은 '경로 3쪽' (D201 — 조각의 page 값) */
export const spotText = (sn) => `${sn.path}${sn.lines ? ` ${rangeText(sn.lines)}` : sn.extra?.page ? ` ${t('{n}쪽', { n: sn.extra.page })}` : ''}`;

/** Claude용 위치 '@경로 12~20행' — 엑셀 보기는 시트 이름도 ('@표.xlsx '1분기' 시트 3~5행' — D77) */
export const lineRef = (path, range, sheet = '') => `@${path} ${sheet ? `${t("'{name}' 시트", { name: sheet })} ` : ''}${rangeText(range)}`;

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.cssText = 'position:fixed;left:-9999px;top:0';
    document.body.append(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch { ok = false; }
    ta.remove();
    return ok;
  }
}

/**
 * 브라우저가 바로 복사한 것을 알린다 (D151 — 끌어 고른 글·고른 낱말의 Ctrl+C, 우클릭의 복사). 입력 칸·편집기·터미널(모두 글 상자)은 빼고,
 * 앱이 복사하는 길(copyText — 고른 줄의 원문·위치)은 저마다 알린다. main.js 가 앱 문서에, htmldoc.js 가 html 문서(iframe)에 단다
 */
export function noteCopy(e) {
  const el = e.target?.closest ? e.target : e.target?.parentElement;
  if (el?.closest?.('input, textarea, select')) return;
  const text = (el?.ownerDocument ?? document).getSelection()?.toString().replace(/\s+/g, ' ').trim();
  if (!text) return;
  toast(t('복사했습니다: {what}', { what: text.length > 40 ? `${text.slice(0, 40)}…` : text }));
}

let toastTimer = 0;
/**
 * 보기만 하는 프로젝트(D71 — Lectern 프로그램 폴더 안: 설치된 예제 등)면 알리고 true. 터미널·편집·새 문서·이름 바꾸기·보내기 앞에서 부른다
 * (서버도 막는다 — 여기는 까닭을 먼저 알리려는 것)
 */
export function blockedReadOnly(tab) {
  if (!tab?.readonly) return false;
  if (['help', 'guide'].some((k) => new URLSearchParams(location.search).get(k) === '1')) {   // 보기 창 (D181 — solo.ref)
    toast(t('사용설명서·예제 가이드 창은 보기만 합니다 — 고치려면 메인 창에서 여세요'), 'error', 5000);
    return true;
  }
  if (viewing) {   // 보기 전용 화면 (D269)
    toast(t('보기 전용입니다 — 고치려면 ⋯ 메뉴에서 모든 기능으로 돌아가세요'), 'error', 5000);
    return true;
  }
  toast(t('이 프로젝트는 Lectern 프로그램 폴더 안에 있어 보기만 합니다 — 고치거나 터미널을 쓰려면 폴더를 다른 곳에 복사해 여세요'), 'error', 6000);
  return true;
}

export function toast(message, kind = '', ms = kind === 'error' ? 4000 : 2200) {
  const el = $('#lec-toast');
  el.textContent = message;
  el.className = kind;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, ms);
}

/** 새 문서 탭을 뒤에서 열지 (D64·D91): Ctrl(⌘)+누르기, 가운데 버튼 (middleClickOpens 가 Ctrl+누르기로 바꿔 보낸다) */
export const newTabWanted = (e) => !!(e && (e.ctrlKey || e.metaKey));

/** 본문의 링크·경로 표기로 열 곳 (D91): 누르기는 지금 탭 (Alt+← 로 돌아온다), Ctrl+누르기·가운데 버튼은 뒤에서 새 문서 탭 */
export const linkHow = (e) => (newTabWanted(e) ? { newTab: true, behind: true } : {});

/**
 * 사이드바 목록·빠른 열기로 열 곳 (D91) — 'open' 대상에 더한다. 누르기는 새 문서 탭으로, Ctrl+누르기·가운데 버튼은 보던 문서를
 * 두고 뒤에서, Alt+누르기는 지금 탭. 지금 탭이 문서가 아니면(폴더 개요) doctabs.js 가 그 자리에서 연다
 */
export const openHow = (e) => {
  if (e?.altKey) return {};
  return newTabWanted(e) ? { newTab: true, behind: true } : { newTab: true };
};

/** Enter 를 누르기로: Ctrl·Alt 를 함께 넘긴다 (openHow 가 본다) */
export function clickFromKey(e) {
  e.target.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ctrlKey: e.ctrlKey, metaKey: e.metaKey, altKey: e.altKey }));
}

/** 두 번 누르기의 두 번째 누르기 — 첫 누르기가 이미 열었다 */
export const repeatClick = (e) => (e?.detail || 0) > 1;

/** box 안의 selector 를 가운데 버튼으로 누르면 Ctrl+누르기처럼 — 새 문서 탭에서 연다 (D64). 가운데 버튼의 자동 스크롤 대신 */
export function middleClickOpens(box, selector) {
  box.addEventListener('mousedown', (e) => { if (e.button === 1 && e.target.closest?.(selector)) e.preventDefault(); });
  box.addEventListener('auxclick', (e) => {
    const el = e.button === 1 && e.target.closest?.(selector);
    if (!el || !box.contains(el)) return;
    e.preventDefault();
    e.target.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ctrlKey: true, clientX: e.clientX, clientY: e.clientY }));
  });
}

export function debounce(fn, ms) {
  let timer = 0;
  const call = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
  call.cancel = () => clearTimeout(timer);
  return call;
}

/**
 * 목록을 다시 그려도 키보드 초점을 지킨다 (파일이 바뀌면 트리·검색 결과를 새로 그린다).
 * 초점이 area 안 목록의 행에 있었으면, 다시 그린 뒤 같은 목록에서 같은 data-* 를 가진 행으로 돌려준다.
 */
export function keepFocus(area, draw) {
  const el = document.activeElement;
  const list = el && el !== area && area.contains(el) ? el.parentElement?.closest('[id]') : null;
  const sel = list ? Object.entries(el.dataset)
    .map(([k, v]) => `[data-${k.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}="${CSS.escape(v)}"]`).join('') : '';
  draw();
  if (sel && document.activeElement !== el) document.getElementById(list.id)?.querySelector(`${el.localName}${sel}`)?.focus({ preventScroll: true });
}

/** 문서 안의 앵커(#id) 요소. root 범위 안에서만 찾는다 (앱 UI의 id와 겹치지 않도록). */
export function findAnchor(root, hash) {
  if (!hash || hash === '#') return null;
  let id = hash.replace(/^#/, '');
  try { id = decodeURIComponent(id); } catch { /* 그대로 사용 */ }
  return root.querySelector(`#${CSS.escape(id)}`) || root.querySelector(`[name="${CSS.escape(id)}"]`);
}
