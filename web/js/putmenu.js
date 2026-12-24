// 넣기 창 (D109): 구성 요소를 고르는 작은 창. 빈 줄의 `/`, 칸의 Ctrl+Shift+/, 우클릭 '여기에 넣기…'·'이 줄 바꾸기…'(그 줄의 `.` — D155).
// 줄 옆에 뜨고 찾기 칸에 초점을 둔다 — 한글은 조합 중이라 키로 옮길 수 없다 (D101). 표시를 외우지 않아도 넣게 한다.
// 고르는 일만 한다: 고른 것을 돌려주면 lineedit.js 가 넣는다. 파일을 고르는 단계(그림·첨부·링크)와 글을 묻는 단계(주·표 크기)도 이 창이 맡는다.

import { S } from './store.js';
import { getJSON, saveConfig } from './api.js';
import { $, toast } from './util.js';
import { html, setHtml } from './html.js';
import { t, LANG } from './i18n.js';

const box = () => $('#lec-put');
const find = () => $('#lec-put-find');
const list = () => $('#lec-put-list');

let waiting = null;   // {resolve, items, sel, free, board, cols, first, current, off} — free: 찾기 칸의 글을 그대로 돌려줄 수 있다, board: 넣기의 판 (D154), first·current·off: 바꾸기 창 (D155)
const RECENT = 5;   // 판 맨 앞의 '최근' (D154 — 설정 recent_puts 에 이름만)
const CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';   // i18n-ok (초성)
/** 한글 낱자의 첫소리만: '쪽 나눔' → 'ㅉ ㄴㄴ' (D154 — 초성으로 거르기. 특수 문자 창도 — charpick.js) */
export const initials = (s) => [...s].map((c) => {
  const n = c.charCodeAt(0) - 0xac00;
  return n >= 0 && n < 11172 ? CHO[Math.floor(n / 588)] : c;
}).join('');
/** 거르기: 이름·찾는 말에 든 글, 또는 자음만 친 글이면 첫소리 (빈칸은 보지 않음) */
function matches(x, q) {
  const text = `${x.name} ${x.words || ''} ${x.sub || ''}`.toLowerCase();
  if (text.includes(q)) return true;
  const bare = q.replace(/\s+/g, '');
  return /^[ㄱ-ㅎ]+$/.test(bare) && initials(x.name).replace(/\s+/g, '').includes(bare);   // i18n-ok (자음)
}

/** 글의 종류 — 넣기와 '이 줄 바꾸기' 가 함께 쓴다 */
const TEXT_ITEMS = () => [
  { id: 'h1', group: t('글'), name: t('제목 1'), hint: 'Ctrl+Alt+1', words: '# heading title' },
  { id: 'h2', group: t('글'), name: t('제목 2'), hint: 'Ctrl+Alt+2', words: '## heading' },
  { id: 'h3', group: t('글'), name: t('제목 3'), hint: 'Ctrl+Alt+3', words: '### heading' },
  { id: 'h4', group: t('글'), name: t('제목 4'), hint: 'Ctrl+Alt+4', words: '#### heading' },
  { id: 'para', group: t('글'), name: t('문단'), hint: 'Ctrl+Alt+0', words: 'paragraph text' },
  { id: 'bullet', group: t('글'), name: t('목록'), words: '- list bullet 글머리' },   // i18n-ok (찾는 말)
  { id: 'number', group: t('글'), name: t('번호 목록'), words: '1. number ordered' },
  { id: 'task', group: t('글'), name: t('할 일'), words: 'todo task checkbox 체크' },   // i18n-ok (찾는 말)
  { id: 'quote', group: t('글'), name: t('인용'), words: '> quote' },
];

const BOX_ITEMS = () => [
  { id: 'box:NOTE', group: t('강조글'), name: t('강조글 — 참고'), words: 'note callout 상자' },   // i18n-ok (찾는 말)
  { id: 'box:TIP', group: t('강조글'), name: t('강조글 — 팁'), words: 'tip callout 상자' },   // i18n-ok (찾는 말)
  { id: 'box:IMPORTANT', group: t('강조글'), name: t('강조글 — 중요'), words: 'important callout 요약 핵심 상자' },   // i18n-ok (찾는 말)
  { id: 'box:WARNING', group: t('강조글'), name: t('강조글 — 경고'), words: 'warning callout 상자' },   // i18n-ok (찾는 말)
  { id: 'box:CAUTION', group: t('강조글'), name: t('강조글 — 주의'), words: 'caution callout 상자' },   // i18n-ok (찾는 말)
];

/** '자료' 묶음의 이름 — 영어 화면에서는 사이드바의 '자료' 목록(Other files)과 다른 말이라 따로 (표·그림·차트·수식·코드) */
const DATA = LANG === 'en' ? t('표·그림') : t('자료');

const BLOCK_ITEMS = () => [
  { id: 'table', group: DATA, name: t('표'), words: 'table' },
  { id: 'image', group: DATA, name: t('그림'), words: 'image picture 이미지 사진' },   // i18n-ok (찾는 말)
  { id: 'chart', group: DATA, name: t('차트'), words: 'chart graph 그래프' },   // i18n-ok (찾는 말)
  { id: 'diagram', group: DATA, name: t('다이어그램'), words: 'diagram mermaid 흐름도' },   // i18n-ok (찾는 말)
  { id: 'math', group: DATA, name: t('수식'), words: 'math equation 공식' },   // i18n-ok (찾는 말)
  { id: 'code', group: DATA, name: t('코드'), words: 'code' },
  { id: 'textbox', group: DATA, name: t('박스글'), words: 'box 박스 상자 참고 sidebar inset 글상자' },   // i18n-ok (찾는 말)
  { id: 'note', group: t('주·참조'), name: t('주'), hint: 'Ctrl+Alt+F', words: 'footnote 각주 미주' },   // i18n-ok (찾는 말)
  { id: 'source', group: t('주·참조'), name: t('출처 줄'), words: 'source 자료 출처' },   // i18n-ok (찾는 말)
  { id: 'tablenote', group: t('주·참조'), name: t('표 주'), words: 'table note 주석' },   // i18n-ok (찾는 말)
  { id: 'link', group: t('주·참조'), name: t('링크'), hint: 'Ctrl+K', words: 'link url' },
  { id: 'ref', group: t('주·참조'), name: t('상호 참조'), words: 'cross reference 참조 표 그림 절 링크' },   // i18n-ok (찾는 말)
  { id: 'cite', group: t('주·참조'), name: t('본문 인용'), words: 'citation cite 인용 문헌 참고문헌' },   // i18n-ok (찾는 말)
  { id: 'attach', group: t('주·참조'), name: t('첨부'), words: 'attachment 붙임 별첨 파일' },   // i18n-ok (찾는 말)
  { id: 'appendix', group: t('주·참조'), name: t('부록'), words: 'appendix' },
  { id: 'rule', group: t('쪽'), name: t('구분선'), words: '--- rule line hr 줄 가로줄 선' },   // i18n-ok (찾는 말)
  { id: 'pagebreak', group: t('쪽'), name: t('쪽 나눔'), words: 'page break 페이지 나누기 인쇄' },   // i18n-ok (찾는 말)
  { id: 'toc', group: t('쪽'), name: t('목차'), words: 'toc contents 차례' },   // i18n-ok (찾는 말)
  { id: 'tables', group: t('쪽'), name: t('표 목차'), words: 'list of tables 표 차례' },   // i18n-ok (찾는 말)
  { id: 'figures', group: t('쪽'), name: t('그림 목차'), words: 'list of figures 그림 차례' },   // i18n-ok (찾는 말)
];

/** 슬라이드에 넣지 않는 것: 각주를 쓰지 않고, 첨부·부록·목차·쪽 나눔·참조·인용은 문서의 것이고, --- 는 장을 가른다 */
const NOT_IN_DECK = new Set(['textbox', 'note', 'tablenote', 'attach', 'appendix', 'rule', 'pagebreak', 'toc', 'tables', 'figures', 'ref', 'cite']);
const SPEAKER = () => ({ id: 'speaker', group: t('주·참조'), name: t('발표자 노트'), words: 'speaker note 노트 메모' });   // i18n-ok (찾는 말)

/** 글 속에 넣는 것 (D149 — 날짜는 달력에서 골라 커서 자리에) */
const INLINE_ITEMS = () => [
  { id: 'date', group: t('글'), name: t('날짜'), hint: 'Ctrl+;', words: 'date today calendar 오늘 달력 기한 마감' },   // i18n-ok (찾는 말)
  { id: 'chars', group: t('글'), name: t('특수 문자'), hint: 'Ctrl+Shift+;', words: 'special character symbol 기호 특수기호 화살 단위 원숫자 동그라미 → · ※ ①' },   // i18n-ok (찾는 말 — D165. '화살표'는 넣지 않는다 — 표를 찾는 '표'에 먼저 걸린다)
];

/** 문서 제목 아래의 부제 (D266) — 어느 줄에서 골라도 제목 아래에 넣는다 */
const SUBTITLE = () => ({ id: 'subtitle', group: t('글'), name: t('부제'), words: 'subtitle 부제목 제목 아래 소제목' });   // i18n-ok (찾는 말)

/** 넣을 수 있는 것 */
export const putItems = (deck = false) => [...TEXT_ITEMS(), ...(deck ? [] : [SUBTITLE()]), ...INLINE_ITEMS(), ...BOX_ITEMS(), ...BLOCK_ITEMS().filter((x) => !deck || !NOT_IN_DECK.has(x.id)), ...(deck ? [SPEAKER()] : [])];
/** 줄 전체의 서식 (D141 — 굵게·기울임·취소선은 다시 고르면 풀고, 형광펜·글자색은 다시 고르면 다음 색) */
const FORMAT_ITEMS = () => [
  { id: 'fmt:bold', group: t('줄 전체의 서식'), name: t('굵게'), words: 'bold 진하게 ** 서식' },   // i18n-ok (찾는 말)
  { id: 'fmt:italic', group: t('줄 전체의 서식'), name: t('기울임'), words: 'italic 이탤릭 * 서식' },   // i18n-ok (찾는 말)
  { id: 'fmt:strike', group: t('줄 전체의 서식'), name: t('취소선'), words: 'strike ~~ 줄 긋기 서식' },   // i18n-ok (찾는 말)
  { id: 'fmt:mark', group: t('줄 전체의 서식'), name: t('형광펜 (다시 고르면 다음 색)'), words: 'mark highlight 형광 색 서식' },   // i18n-ok (찾는 말)
  { id: 'fmt:color', group: t('줄 전체의 서식'), name: t('글자색 (다시 고르면 다음 색)'), words: 'color 색깔 빨강 파랑 서식' },   // i18n-ok (찾는 말)
];

/** 줄을 바꿀 수 있는 것 */
export const changeItems = (picked = false) => [...TEXT_ITEMS(), ...BOX_ITEMS(), ...FORMAT_ITEMS()].map((x) => (picked && PICK_KEYS[x.id] ? { ...x, hint: PICK_KEYS[x.id] } : x));

/** 고른 줄의 한 글자 키 (D128 — spotlight.kindKey) — '고른 줄 바꾸기' 창에 보인다 */
const PICK_KEYS = { h1: '1', h2: '2', h3: '3', h4: '4', para: 'P', bullet: 'L', number: 'N', task: 'T', quote: 'Q', 'box:NOTE': 'C', 'fmt:bold': 'B', 'fmt:italic': 'I', 'fmt:strike': 'S', 'fmt:mark': 'M', 'fmt:color': 'F' };

/** 판에 놓을까 — 넣기 창이고, 거르는 글이 없고, 창이 넓을 때 (D154) */
const boardOn = () => !!waiting?.board && !find().value.trim() && innerWidth >= 720;

/**
 * 넣기의 판 (D154): 묶음(글·강조글·자료·주·참조·쪽)을 열로 — 내리지 않고 한 번에. 맨 앞 열은 최근 넣은 것.
 * waiting.shown 은 열 차례로 이은 목록이고(최근은 겹쳐 들어간다), waiting.cols 는 열마다 [첫 자리, 개수]
 */
function drawBoard() {
  const { items, first } = waiting;
  const recent = first ? [] : (S.config?.recent_puts || []).map((id) => items.find((x) => x.id === id)).filter(Boolean).slice(0, RECENT);
  // 맨 앞 열: 넣기는 최근 넣은 것, 바꾸기는 이 줄에 맞는 것 (D155)
  const lead = first?.items.length ? { name: first.name, items: first.items, cls: 'fit' } : recent.length ? { name: t('최근'), items: recent, cls: 'recent' } : null;
  const cols = lead ? [lead] : [];
  for (const x of items) {
    if (first?.items.includes(x)) continue;
    const col = cols.find((c, i) => (lead ? i > 0 : true) && c.name === x.group);
    if (col) col.items.push(x);
    else cols.push({ name: x.group, items: [x], cls: '' });
  }
  waiting.shown = cols.flatMap((c) => c.items);
  startAt(lead ? lead.items.length : 0);
  let at = 0;
  waiting.cols = cols.map((c) => {
    const span = [at, c.items.length];
    at += c.items.length;
    return span;
  });
  waiting.sel = Math.min(waiting.sel, waiting.shown.length - 1);
  box().classList.add('board');
  list().classList.add('board');
  list().style.setProperty('--cols', String(cols.length));
  setHtml(list(), cols.map((c, ci) => html`<li class="col${ci === 0 && lead ? ` ${lead.cls}` : ''}"><span class="head">${c.name}</span><ul>${c.items.map((x, k) => {
    const i = waiting.cols[ci][0] + k;
    return html`<li role="option" data-i="${i}" class="${rowClass(x, i)}" aria-selected="${i === waiting.sel}" title="${waiting.off[x.id] || x.name}"><span class="t">${x.name.startsWith(`${x.group} — `) ? x.name.slice(x.group.length + 3) : x.name}</span>${nowTag(x)}${x.hint ? html`<kbd>${x.hint}</kbd>` : ''}</li>`;   // 판에서는 묶음 이름을 빼고 ('강조글 — 참고' → '참고')
  })}</ul></li>`));
  list().querySelector('li.sel')?.scrollIntoView({ block: 'nearest' });
}

/** 줄의 꾸밈 — 골라짐, 지금 종류(cur), 바꿀 수 없음(off) (D155) */
const rowClass = (x, i) => [i === waiting.sel ? 'sel' : '', x.id && x.id === waiting.current ? 'cur' : '', waiting.off[x.id] ? 'off' : ''].filter(Boolean).join(' ');
/** 지금 종류의 표시 (D155 — 바꾸기 창) */
const nowTag = (x) => (x.id && x.id === waiting.current ? html`<span class="now">${t('지금')}</span>` : '');

/** 처음 그릴 때 지금 종류에서 시작한다 (D155) — 맨 앞 열(skip 개)에 겹쳐 든 것은 건너뛴다 */
function startAt(skip) {
  if (!waiting.current || waiting.started) return;
  waiting.started = true;
  const i = waiting.shown.findIndex((x, k) => k >= skip && x.id === waiting.current);
  if (i >= 0) waiting.sel = i;
}

/** 판에서 ←→↑↓ (D154): ↑↓ 는 열 안에서, ←→ 는 옆 열의 같은 줄로 */
function moveOnBoard(key) {
  const { cols } = waiting;
  let ci = cols.findIndex(([a, n]) => waiting.sel >= a && waiting.sel < a + n);
  if (ci < 0) ci = 0;
  const [a, n] = cols[ci];
  const row = waiting.sel - a;
  if (key === 'ArrowDown' || key === 'ArrowUp') waiting.sel = a + ((row + (key === 'ArrowDown' ? 1 : -1) + n) % n);
  else {
    const next = cols[(ci + (key === 'ArrowRight' ? 1 : -1) + cols.length) % cols.length];
    waiting.sel = next[0] + Math.min(row, next[1] - 1);
  }
  drawBoard();
}

function draw() {
  if (boardOn()) {
    drawBoard();
    return;
  }
  box().classList.remove('board');
  list().classList.remove('board');
  const q = find().value.trim().toLowerCase();
  const { items } = waiting;
  const shown = (q ? items.filter((x) => matches(x, q)) : items);
  waiting.shown = shown;
  if (!q) startAt(0);
  waiting.sel = Math.min(waiting.sel, Math.max(0, shown.length - 1));
  let group = null;
  setHtml(list(), shown.length ? shown.flatMap((x, i) => {
    const head = x.group && x.group !== group ? html`<li class="head">${x.group}</li>` : '';
    group = x.group ?? group;
    return [head, html`<li role="option" data-i="${i}" class="${rowClass(x, i)}" aria-selected="${i === waiting.sel}" title="${waiting.off[x.id] || ''}">
      <span class="t">${x.name}</span>${nowTag(x)}${x.sub ? html`<span class="p">${x.sub}</span>` : ''}${x.hint ? html`<kbd>${x.hint}</kbd>` : ''}
    </li>`];
  }) : html`<li class="none">${waiting.free ? t('Enter 를 누르면 쓴 글을 씁니다') : t('맞는 것이 없습니다')}</li>`);
  list().querySelector('li.sel')?.scrollIntoView({ block: 'nearest' });
}

/** 창을 at(화면의 요소·좌표) 옆에 놓는다 */
function place(at) {
  const el = box();
  const r = at?.getBoundingClientRect?.() ?? { left: at?.x ?? 200, bottom: at?.y ?? 200, top: at?.y ?? 200 };
  el.hidden = false;
  const { width, height } = el.getBoundingClientRect();
  const left = Math.max(8, Math.min(r.left, innerWidth - width - 8));
  const below = r.bottom + 4;
  el.style.left = `${left}px`;
  el.style.top = `${below + height > innerHeight - 8 ? Math.max(8, r.top - height - 4) : below}px`;
}

/**
 * 고르는 창을 띄운다. 고른 것(또는 free 면 쓴 글 {text}), 그만두면 null.
 * items: [{id, name, group?, sub?, hint?, words?}], title, at: 옆에 놓을 곳, value: 찾기 칸의 처음 글, free: 쓴 글도 받는다,
 * board: 넣기의 판 — 묶음을 열로, 맨 앞에 최근 넣은 것 (D154).
 * 바꾸기 창 (D155): first {name, items} — 맨 앞 열(최근 대신), current — 지금 종류의 id(거기서 시작), off {id: 까닭} — 고를 수 없는 것 (흐리게, 누르면 까닭)
 */
export function pick({ items, title, at = null, value = '', free = false, placeholder = '', board = false, first = null, current = '', off = null }) {
  return new Promise((resolve) => {
    waiting?.resolve(null);
    waiting = { resolve, items, sel: 0, free, shown: items, board, cols: [], first, current, off: off || {}, started: false };
    $('#lec-put-title').textContent = title;
    find().value = value;
    find().placeholder = placeholder || (board ? t('이름·초성으로 거르기 — ㅍ 표, ㅉㄴ 쪽 나눔') : t('이름으로 거르기'));
    draw();
    place(at);
    find().focus();
    find().select();
  });
}

/** 창을 닫은 뒤 초점이 창 안에 남았으면 문서 칸으로 (D158) — 칸이 열려 있으면 lineedit.js 가 칸으로 옮긴다 */
function hide() {
  box().hidden = true;
  const act = document.activeElement;
  if (!act || act === document.body || box().contains(act)) S.pane?.scroller?.focus({ preventScroll: true });
}

export function closePut() {
  if (box().hidden) return false;
  hide();
  const w = waiting;
  waiting = null;
  w?.resolve(null);
  return true;
}

function choose() {
  if (!waiting) return;
  const item = waiting.shown[waiting.sel];
  const text = find().value.trim();
  const w = waiting;
  if (!item && !(w.free && text)) return;
  if (item?.id && w.off[item.id]) {   // 바꿀 수 없는 것 — 까닭을 알리고 창은 그대로 (D155)
    toast(w.off[item.id]);
    return;
  }
  hide();
  waiting = null;
  if (w.board && !w.first && item?.id) saveConfig({ recent_puts: [item.id, ...(S.config?.recent_puts || []).filter((x) => x !== item.id)].slice(0, RECENT) });   // 최근 넣은 것 (D154)
  w.resolve(item ?? { text });
}

/** 글을 묻는다 (주의 내용, 표 크기). 쓴 글, 그만두면 null */
export async function askText({ title, at = null, value = '', placeholder = '' }) {
  const r = await pick({ items: [], title, at, value, free: true, placeholder });
  return r ? r.text : null;
}

/** 프로젝트의 파일 목록 — 문서와 자료 {path, name, doc}. want: 파일을 거르는 함수 */
/** @param {(f: any) => boolean} [want] */
export async function projectFiles(want = () => true) {
  const tab = S.tab;
  const { tree } = await getJSON(`/api/others?p=${encodeURIComponent(tab.id)}`);
  const out = [];
  const walk = (nodes) => {
    for (const n of nodes) {
      if (n.children) walk(n.children);
      else if (!n.excluded) out.push({ path: n.path, name: n.name });
    }
  };
  walk(tree);
  for (const f of tab.fileMap.values()) out.push({ path: f.path, name: f.name, title: f.title, doc: true });
  return out.filter(want);
}

export function initPut() {
  find().addEventListener('input', () => {
    if (!waiting) return;
    waiting.sel = 0;
    draw();
  });
  find().addEventListener('keydown', (e) => {
    if (e.isComposing || e.keyCode === 229 || !waiting) return;
    if (boardOn() && ['ArrowDown', 'ArrowUp', 'ArrowLeft', 'ArrowRight'].includes(e.key)) {   // 판 (D154)
      e.preventDefault();
      moveOnBoard(e.key);
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const n = waiting.shown.length;
      if (n) {
        waiting.sel = (waiting.sel + (e.key === 'ArrowDown' ? 1 : -1) + n) % n;
        draw();
      }
    } else if (e.key === 'Enter') {
      e.preventDefault();
      choose();
    } else if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      closePut();
    }
    e.stopPropagation();
  });
  list().addEventListener('mousedown', (e) => e.preventDefault());   // 초점은 찾기 칸에
  list().addEventListener('click', (e) => {
    const li = e.target.closest('li[data-i]');
    if (!li || !waiting) return;
    waiting.sel = Number(li.dataset.i);
    choose();
  });
  document.addEventListener('mousedown', (e) => {
    if (!box().hidden && !box().contains(e.target)) closePut();
  }, true);
}
