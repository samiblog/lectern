// 문서 안에서 찾기 (Ctrl+F)
//
// pywebview는 디버그 모드가 아니면 WebView2의 기본 찾기(Ctrl+F)를 끈다.
// 그래서 CSS Custom Highlight API로 직접 구현한다 (DOM을 바꾸지 않아 다시 그리기와 충돌이 없다).
// html 문서는 iframe 안을 찾는다. 하이라이트는 문서마다 따로라서 iframe 창의 CSS.highlights 에 넣는다 (표시 색은 css/frame.css).
// 사용설명서(help.js)를 연 동안은 설명서 안을 찾는다 (setFindTarget — 찾기 막대도 설명서로 옮긴다).

import { S, on, emit } from './store.js';
import { unfoldTo } from './fold.js';
import { $, debounce, docRoot, screenRect, isMd } from './util.js';
import { t } from './i18n.js';

const MAX_HITS = 2000;
let ranges = [];
let current = -1;
let win = window;   // 하이라이트를 넣은 창 (html 문서면 iframe 의 창)
let target = null;  // 문서 화면 대신 찾을 곳 {root, scroller} — 사용설명서(help.js)를 연 동안
let jumped = false; // 이번 찾기를 뒤로 기록에 남겼는지 — 결과를 옮겨 다녀도 한 번만, 뒤로 하면 찾기 전 자리로 (D78)

const bar = () => $('#lec-findbar');
const rootOf = () => target?.root || docRoot();
const scrollerOf = () => target?.scroller || $('#lec-content');
const input = () => $('#lec-find-input');
const supported = (w) => !!(w.CSS?.highlights && w.Highlight);

function clearMarks() {
  if (supported(win)) {
    win.CSS.highlights.delete('lec-find');
    win.CSS.highlights.delete('lec-find-current');
  }
  ranges = [];
  current = -1;
  ext?.clear();
  $('#lec-find-count').textContent = '';
}

// 같은 블록 안의 글자는 이어 붙여 찾는다 ('**굵게**, `코드`' → '굵게, 코드'). 블록 사이에는 줄바꿈을 넣어 넘어가지 않게 한다
const BLOCKS = 'p, li, td, th, dt, dd, h1, h2, h3, h4, h5, h6, pre, blockquote, figcaption, caption, summary, '
  + 'div, section, article, header, footer, main, nav, aside, table, tr, ul, ol, dl, details, body';

/** root 의 보이는 글자를 한 줄로: text 는 소문자·공백 정리(글자 수는 그대로), parts 는 [시작 위치, 텍스트 노드] */
function flatten(root) {
  const walker = root.ownerDocument.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => (n.parentElement?.closest('.code-tools, .table-copy, .lec-chart-tools, .lec-chart-data, svg, .katex-mathml, script, style')
      ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
  });
  let text = '';
  const parts = [];
  let block = null;
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const here = node.parentElement.closest(BLOCKS);
    if (block && here !== block) text += '\n';
    block = here;
    parts.push([text.length, node]);
    const low = node.nodeValue.toLowerCase();   // 소문자로 바꾸며 글자 수가 달라지는 드문 글자(İ 등)가 있으면 그 노드는 그대로
    text += (low.length === node.nodeValue.length ? low : node.nodeValue).replace(/\s/g, ' ');   // 줄바꿈도 한 글자 공백으로
  }
  return { text, parts };
}

/** 이어 붙인 글자의 위치 → [텍스트 노드, 그 안의 위치] (이분 탐색) */
function locate(parts, at) {
  let lo = 0;
  let hi = parts.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (parts[mid][0] <= at) lo = mid;
    else hi = mid - 1;
  }
  return [parts[lo][1], at - parts[lo][0]];
}

let ext = null;     // 화면이 스스로 찾는 곳 (PDF — pdfview.js 의 pane.findProvider, D201): {search(q) → 수, go(i, scroll) → Range, visible() → Range[], clear()}
let asked = 0;     // 그 화면에 물은 차례 — 늦게 온 대답은 버린다

async function searchExt(provider, query, keepIndex, prev) {
  const ask = ++asked;
  const count = await provider.search(query);
  if (ask !== asked || ext !== provider) return;
  win = window;
  if (!count) {
    $('#lec-find-count').textContent = query.trim() ? t('없음') : '';
    return;
  }
  ranges = Array.from({ length: count });
  goExt(keepIndex && prev >= 0 ? Math.min(prev, count - 1) : 0, !keepIndex);
}

async function goExt(index, scroll = true) {
  if (!ranges.length || !ext) return;
  current = (index + ranges.length) % ranges.length;
  $('#lec-find-count').textContent = `${current + 1}/${ranges.length}`;
  if (scroll && !jumped) {
    jumped = true;
    emit('jump');
  }
  const ask = ++asked;
  const r = await ext.go(current, scroll);
  if (ask !== asked || !supported(window)) return;
  const all = ext.visible();
  if (all.length) window.CSS.highlights.set('lec-find', new window.Highlight(...all));
  if (r) window.CSS.highlights.set('lec-find-current', new window.Highlight(r));
}

function search(keepIndex = false) {
  const prev = current;
  clearMarks();
  const query = input().value;
  ext = !target ? S.pane?.findProvider || null : null;
  if (ext) {
    searchExt(ext, query, keepIndex, prev);
    return;
  }
  const root = rootOf();
  const doc = root.ownerDocument;
  win = doc.defaultView;
  if (!query.trim() || !supported(win)) return;
  const needle = query.toLowerCase().replace(/\s+/g, ' ');
  const { text, parts } = flatten(root);
  for (let i = text.indexOf(needle); i !== -1 && ranges.length < MAX_HITS; i = text.indexOf(needle, i + needle.length)) {
    const [a, aOff] = locate(parts, i);
    const [b, bOff] = locate(parts, i + needle.length - 1);
    const r = doc.createRange();
    r.setStart(a, aOff);
    r.setEnd(b, bOff + 1);
    ranges.push(r);
  }
  if (!ranges.length) {
    $('#lec-find-count').textContent = t('없음');
    return;
  }
  win.CSS.highlights.set('lec-find', new win.Highlight(...ranges));
  go(keepIndex && prev >= 0 ? Math.min(prev, ranges.length - 1) : 0, !keepIndex);
}

function go(index, scroll = true) {
  if (ext) {
    goExt(index, scroll);
    return;
  }
  if (!ranges.length) return;
  current = (index + ranges.length) % ranges.length;
  win.CSS.highlights.set('lec-find-current', new win.Highlight(ranges[current]));
  $('#lec-find-count').textContent = `${current + 1}/${ranges.length}`;
  if (!scroll) return;
  if (!target && !jumped) {
    jumped = true;
    emit('jump');
  }
  if (!target) unfoldTo(ranges[current].startContainer.parentElement);   // 접힌 절 안의 결과는 펴서 보여 준다
  const content = scrollerOf();
  const box = content.getBoundingClientRect();
  const rect = screenRect(ranges[current]);
  if (rect.top < box.top + 56 || rect.bottom > box.bottom - 24) {
    content.scrollTop += rect.top - box.top - box.height / 3;
  }
}

/** vi 키의 n·N (D122): 마지막에 찾은 말로 다음·이전 곳 — 찾기 막대가 닫혀 있으면 초점은 문서에 둔 채 다시 연다. 찾은 말이 없으면 false */
export function findStep(dir) {
  if (!input().value.trim()) return false;
  if (bar().hidden) {
    bar().hidden = false;
    syncReplace();
    search(true);
  }
  if (ranges.length) go(current + dir);
  return true;
}

/** 지금 찾는 곳에서 바꿀 수 있는지 — 고칠 수 있는 md 문서 (D109. 사용설명서·코드 화면·html·보기만 하는 폴더는 찾기만) */
function canReplace() {
  const view = S.pane?.view;
  return !target && !!view?.dataset.docPath && isMd(view.dataset.docPath) && !S.tab?.readonly;
}

/** 찾기 막대의 '바꾸기' 단추와 바꿀 글 줄을 지금 화면에 맞춘다 (D162 — 바꿀 수 없는 화면이면 단추를 감추고 줄을 닫는다) */
function syncReplace() {
  const can = canReplace();
  const btn = $('#lec-find-rep');
  if (!can) $('#lec-replace').hidden = true;
  btn.hidden = !can;
  btn.setAttribute('aria-pressed', String(!$('#lec-replace').hidden));
}

/** Ctrl+H: 찾아 바꾸기 — md 문서에서 (D109). 편집할 수 없는 화면이면 false. toReplace: 찾는 말이 있으면 바꿀 글 칸에 초점 (찾기 막대의 '바꾸기' — D162) */
export function openReplace({ toReplace = false } = {}) {
  if (!canReplace()) return false;
  $('#lec-replace').hidden = false;
  openFind();
  if (toReplace && input().value) {
    $('#lec-replace-input').focus();
    $('#lec-replace-input').select();
  }
  return true;
}

/** 찾기 막대의 '바꾸기' 단추 (D162): 바꿀 글 줄을 열고 닫는다 — 닫으면 찾는 말 칸으로 */
function toggleReplace() {
  if (!$('#lec-replace').hidden) {
    $('#lec-replace').hidden = true;
    syncReplace();
    input().focus();
    return;
  }
  openReplace({ toReplace: true });
}

export function openFind() {
  emit('need-text');   // 마인드맵만 보고 있으면 글도 보이게 (docmap.js)
  bar().hidden = false;
  syncReplace();
  input().focus();
  input().select();
  if (input().value) search();
}

/** 검색어를 넣고 찾기 막대를 연다 (전체 검색 결과로 갈 때). scroll 이 거짓이면 부른 쪽이 위치를 정한다 */
export function findText(query, { scroll = false } = {}) {
  emit('need-text');
  bar().hidden = false;
  syncReplace();
  input().value = query;
  search(!scroll);
}

/** el 안(없으면 그 뒤)의 첫 결과를 지금 결과로 한다. 스크롤은 하지 않는다 (전체 검색 결과의 줄로 갔을 때) */
export function pickMatchAt(el) {
  const i = ranges.findIndex((r) => el.contains(r.startContainer)
    || el.compareDocumentPosition(r.startContainer) & Node.DOCUMENT_POSITION_FOLLOWING);
  if (i >= 0) go(i, false);
}

/** 찾을 곳을 바꾼다 (사용설명서를 여닫을 때 — null 이면 문서 화면). 찾기 막대도 그곳으로 옮기고 결과는 지운다 */
export function setFindTarget(next) {
  closeFind();
  target = next;
  scrollerOf()?.prepend(bar());
}

export function closeFind() {
  $('#lec-replace').hidden = true;
  if (bar().hidden) return false;
  // 찾기 칸에 있던 초점은 본문으로 — 숨은 칸에 남으면 다음 Esc·화살표 키가 그 칸으로 간다
  if (bar().contains(document.activeElement)) scrollerOf()?.focus({ preventScroll: true });
  bar().hidden = true;
  jumped = false;
  clearMarks();
  return true;
}

export function initFind() {
  const run = debounce(() => search(), 120);
  input().addEventListener('input', run);
  input().addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      go(current + (e.shiftKey ? -1 : 1));
    } else if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === 'h') {   // 찾는 말 칸에서도 Ctrl+H 가 바꾸기 (D162)
      e.preventDefault();
      if (canReplace()) toggleReplace();
    } else if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      closeFind();
    }
  });
  $('#lec-find-next').addEventListener('click', () => go(current + 1));
  $('#lec-find-prev').addEventListener('click', () => go(current - 1));
  $('#lec-find-close').addEventListener('click', closeFind);
  $('#lec-find-rep').addEventListener('click', toggleReplace);
  const replace = (all) => emit('replace', { find: input().value, to: $('#lec-replace-input').value, all });
  $('#lec-replace-one').addEventListener('click', () => replace(false));
  $('#lec-replace-all').addEventListener('click', () => replace(true));
  $('#lec-replace-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      replace(e.ctrlKey);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      closeFind();
    }
  });
  // 문서가 다시 그려지면(자동 새로고침 포함) 같은 검색어로 다시 표시. 다른 탭을 고르면 그 탭의 문서에서 (찾기 막대도 그 칸으로 옮겨 간다)
  on('rendered', (pane) => {
    if (pane !== S.pane || bar().hidden) return;
    syncReplace();
    search(true);
  });
  on('pane', () => {
    if (bar().hidden) return;
    syncReplace();
    search(true);
  });
}
