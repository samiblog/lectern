// 마인드맵에서 고치기 (D264): 가지의 글을 그 자리에서 고치고, 새 가지를 더하고, 지우고, 끌거나 키로 옮긴다. 그리는 것은 docmap.js, 줄의 계산은 treeops.js.
//
// - 고친 것은 바로 원래 문서에 저장된다 — 한 줄 편집과 같은 길(lineedit.js 의 saveMapEdit)이라 제목·표 번호가 맞춰지고 Ctrl+Z 로 되돌아온다. 마인드맵만의 것은 아무것도 적지 않는다.
// - 키는 문서와 같다: Enter·F2 고치기, Shift+Enter 아래에 새 가지 (Ctrl+Shift+Enter 위에), Alt+↑·↓ 옮기기, Alt+Shift+←·→ 와 Tab 레벨 (Tab 은 항목만), Delete 지우기, Ctrl+Z·Y.
//   가지를 고른 채라 한 번에 바꾼다 (문서의 현재 줄은 두 번 — D139).
// - 새 가지는 칸에 글을 쓰고 Enter 를 눌러야 문서에 들어간다 — 빈 제목·빈 항목을 파일에 남기지 않게.
// - 일은 차례로 한다: 앞의 저장이 화면에 닿은 뒤에 다음 것을 센다 (Alt+↓ 를 잇달아 눌러도 같은 가지가 두 칸). 칸에 쓰던 글은 칸을 연 때의 원문으로 계산해 그 줄만 바꾼다 —
//   그사이 AI 가 다른 곳을 고쳤으면 둘 다 남고, 같은 줄을 고쳤으면 저장하지 않고 알린다 (replaceLines).
// - 표·차트·강조글·코드의 글은 여기서 고치지 않는다 — Enter 는 글로 데려간다 (docmap.toText).

import { S } from './store.js';
import { html, setHtml } from './html.js';
import { t, LANG } from './i18n.js';
import { blockedReadOnly, toast } from './util.js';
import { appKey, redoLineEdit, saveMapEdit, settleLineEdit, undoLineEdit } from './lineedit.js';
import { droppedNotes } from './docops.js';
import { docTree, keysOf, visibleText } from './doctree.js';
import { addNode, kindOfNew, moveNode, readTree, removeNode, setText, shiftNode, textOf } from './treeops.js';
import { setSubtitle, subtitleOf, titleLine } from './subtitle.js';

const START = 5;        // 이만큼 움직여야 끌기다 (px)
const REACH = 70;       // 끌 때 가지에서 이만큼 안이면 그 가지에 놓는다 (px)
const EDGE = 34;        // 끌면서 가장자리에 닿으면 마인드맵이 따라 움직이는 폭 (px)
const OPEN_AFTER = 650; // 접은 가지 위에 머물면 펼친다 (ms)

/** docmap.js 가 주는 것 — 서로 부르지 않게 (순환) */
let M = /** @type {any} */ (null);
let turn = Promise.resolve(/** @type {any} */ (null));
let waiting = 0;

/** 일을 차례에 세운다 */
function queue(job) {
  waiting += 1;
  const mine = turn.then(job);
  turn = mine.then(() => null, () => null).then(() => { waiting -= 1; });
  return mine;
}

const nap = (ms) => new Promise((r) => { setTimeout(r, ms); });

/** 그린 마인드맵이 지금 원문의 것이 될 때까지 기다린다 */
async function ready(box) {
  await settleLineEdit();
  for (let waited = 0; waited < 5000; waited += 40) {
    await box.drawing;
    if (!box.isConnected) return false;
    if (box.lines && box.lines === box.pane.source?.lines) return true;
    await nap(40);
  }
  return false;
}

function why(error) {
  switch (error) {
    case 'root': return t('문서 제목과 각주는 옮기거나 지우지 않습니다');
    case 'inside': return t('가지를 자기 하위로는 옮기지 못합니다');
    case 'leaf': return t('문단·표·강조글 아래에는 가지를 두지 못합니다 — 항목이나 절 아래에 둡니다');
    case 'section': return t('절은 항목 아래로 옮기지 못합니다 — 절이나 문서 제목 아래에 둡니다');
    case 'order': return t('절의 글은 하위 절보다 앞에 있어야 합니다');
    case 'split': return t('문단이나 표는 목록 한가운데에 두지 못합니다 — 목록의 앞이나 뒤에 둡니다');
    case 'kind': return t('할 일이나 표가 든 항목은 □·○ 목록으로 바꾸지 못합니다');
    case 'deep': return t('더 깊은 수준으로는 옮기지 못합니다');
    case 'underline': return t('밑줄(=== · ---)로 만든 제목이 있어 옮기지 못합니다 — 글에서 # 제목으로 바꾸면 됩니다');
    case 'edge': return t('더 옮길 곳이 없습니다');
    case 'first': return t('앞에 같은 수준의 가지가 없어 안으로 옮기지 못합니다');
    case 'top': return t('더 바깥 수준이 없습니다');
    case 'level': return t('레벨은 절과 항목에만 있습니다');
    case 'front': return t('문서 맨 앞의 설정을 읽을 수 없어 부제를 넣지 못했습니다 — 편집 모드(Ctrl+E)에서 고치세요');
    case 'empty': return t('빈 글로 바꾸지 않았습니다 — 가지를 지우려면 Delete');
    default: return t('문서로 쓸 수 없는 모양이라 바꾸지 않았습니다 — 글에서 고쳐 주세요');
  }
}

const tell = (error) => { if (error !== 'same') toast(why(error), '', 3500); };

// ---- 저장 ------------------------------------------------------------------------------------------

/**
 * 다시 그린 마인드맵이 이어 갈 것 (docmap.draw 가 읽는다): 접고 펼친 것을 새 번호로, 고를 가지, 화면에서 자리를 지킬 가지.
 * 옮긴 가지가 보이게 그 위는 모두 펼친다
 */
function carryOf(box, r, keep) {
  const fold = new Map();
  for (const { d } of M.walk(box)) if (d.children.length && r.map.has(d.payload.i)) fold.set(r.map.get(d.payload.i), !!d.payload.fold);
  const { nodes } = readTree(r.lines);
  for (let n = nodes[Math.max(0, r.at)]?.up; n; n = n.up) fold.set(n.i, false);
  let hold = null;
  for (let n = box.nodes[keep]; n && !hold; n = n.up) {
    const at = r.map.has(n.i) && M.placeOf(box, n.i);
    if (at) hold = { i: r.map.get(n.i), sx: at.sx, sy: at.sy };
  }
  return { kinds: nodes.map((n) => n.kind).join(), fold, sel: r.at, hold };
}

/** 저장한 뒤 그린 마인드맵에서 그 가지의 번호 — 그사이 다른 곳이 바뀌어 번호가 밀렸으면 이름으로 찾는다 */
function whereNow(box, r) {
  const { nodes } = readTree(r.lines);
  if (nodes.length === box.nodes.length && nodes.every((n, k) => n.kind === box.nodes[k].kind)) return r.at;
  const at = box.keys.indexOf(keysOf(docTree(r.lines))[r.at]);
  return at >= 0 ? at : Math.min(r.at, box.nodes.length - 1);
}

/** 계산한 것을 저장하고 다시 그려질 때까지 기다린다. 저장했으면 r (at 은 새로 그린 번호), 아니면 null */
async function save(box, lines, r, { keep = box.sel, note = '' } = {}) {
  if (r.error) {
    tell(r.error);
    return null;
  }
  if (r.lines.length === lines.length && r.lines.every((s, k) => s === lines[k])) return r;
  if (box.isConnected && box.lines === lines) box.carry = carryOf(box, r, keep);
  const ok = await saveMapEdit(box.pane, box.dataset.path, lines, r.lines, note);
  await box.drawing;
  box.carry = null;
  if (!ok) return null;
  if (!box.isConnected) return r;
  const at = whereNow(box, r);
  if (S.pane === box.pane && box.nodes[at]) {
    if (box.sel !== at) M.select(box, at);
    M.lead(box, box.nodes[at]);
  }
  return { ...r, at };
}

/** 고른 가지에 할 일 하나를 차례에 세운다. op(줄, 가지의 번호) → treeops 의 결과 */
const act = (box, op, opts) => queue(async () => {
  if (blockedReadOnly(box.pane.tab) || !await ready(box) || box.sel == null) return null;
  const { lines } = box;
  const i = opts?.i ?? box.sel;
  const r = op(lines, i);
  return save(box, lines, r, { keep: box.nodes[i]?.up?.i ?? i, ...opts?.after?.(lines, r) });
});

/** 지우기 — 함께 지운 하위 가지의 수와, 쓰지 않게 된 각주를 알린다 */
const remove = (box) => act(box, removeNode, {
  after: (lines, r) => {
    if (r.error) return {};
    const notes = droppedNotes(lines, r.lines).length;
    return { note: [r.count ? t('하위 {n}개까지 지웠습니다 — Ctrl+Z 로 되돌립니다', { n: r.count }) : '', notes ? t('본문에서 쓰지 않게 된 각주 {n}개가 문서 끝에 남았습니다', { n: notes }) : ''].filter(Boolean).join(' · ') };
  },
});

const shift = (box, dir) => act(box, (lines, i) => shiftNode(lines, i, dir));

/** 부제를 고친 결과 (D266) — treeops 의 것과 같은 꼴로. 가지는 그대로다 */
function withSubtitle(lines, text) {
  const r = setSubtitle(lines, text, { en: LANG === 'en' });
  return r.error ? r : { ...r, at: 0, map: new Map(readTree(lines).nodes.map((n) => [n.i, n.i])) };
}

// ---- 글을 쓰는 칸 -------------------------------------------------------------------------------------

/**
 * 가지 i 의 글을 고치는 칸을 연다. where 가 있으면 그 앞(before)·뒤(after)·하위(into)의 새 가지다.
 * wait: 앞의 일의 저장 — 칸은 곧바로 열려 글을 받고, 저장이 끝나면 그 결과의 가지에 잇는다 (이어 쓰기 — Shift+Enter). sub: 가지의 글이 아니라 부제를 (가운데 제목에서 — D266). text: 저장하지 못해 다시 여는 글
 */
function openEditor(box, i, where = '', { wait = null, at = null, kind = where ? kindOfNew(box.lines, i, where) : '', text = null, focus = true, sub = false } = {}) {
  closeEditor(box, true);
  M.closeCard(box);
  if (where && !kind) {
    tell(box.nodes[i]?.kind === 'root' || box.nodes[i]?.kind === 'notes' ? 'root' : 'leaf');
    return null;
  }
  const own = where ? null : sub ? { text: box.nodes[i].sub ?? '' } : textOf(box.lines, box.nodes[i]);
  if (!where && !own) return null;
  const el = document.createElement('div');
  el.className = `dm-edit${kind === 'head' || ['head', 'root'].includes(box.nodes[i].kind) && !where && !sub ? ' dm-edit-head' : ''}`;
  setHtml(el, html`<textarea rows="1" spellcheck="false" aria-label="${where ? t('새 가지의 글') : sub ? t('부제') : t('가지의 글')}" placeholder="${where ? (kind === 'head' ? t('새 절의 제목') : t('새 항목')) : box.nodes[i].a ? '' : t('문서 제목')}"></textarea>
    <span class="dm-edit-hint">${where ? t('Enter 넣기 · Shift+Enter 이어 쓰기 · Tab 레벨 · Esc') : sub ? (own?.text ? t('Enter 저장 · 비우면 부제를 지웁니다 · Esc') : t('Enter 저장 · Esc')) : t('Enter 저장 · Shift+Enter 아래에 새 가지 · Esc')}</span>`);
  const area = /** @type {HTMLTextAreaElement} */ (el.querySelector('textarea'));
  area.value = text ?? own?.text ?? '';
  // show: 그사이 다시 그려졌으면 그 가지의 새 번호 (lines·i 는 칸을 연 때의 것). levels: 앞의 저장을 기다리는 동안 누른 레벨 바꾸기
  const e = { el, area, i, where, kind, lines: box.lines, start: own?.text ?? '', sub, wait: null, at: null, show: null, levels: [] };
  box.edit = e;
  box.append(el);
  if (wait) follow(box, e, wait, at);
  area.addEventListener('keydown', (ev) => editorKey(box, e, ev));
  area.addEventListener('input', () => placeEditor(box));
  area.addEventListener('paste', (ev) => {   // 가지의 글은 한 줄이다 — 여러 줄을 붙이면 이어 쓴다
    const pasted = ev.clipboardData?.getData('text/plain') ?? '';
    if (!/[\r\n]/.test(pasted)) return;
    ev.preventDefault();
    document.execCommand('insertText', false, pasted.replace(/\s*[\r\n]+\s*/g, ' ').trim());
  });
  area.addEventListener('blur', () => setTimeout(() => { if (box.edit === e && document.activeElement !== area && document.hasFocus()) closeEditor(box, true, { focus: false }); }, 0));
  placeEditor(box);
  if (!where) M.reveal(box, i);
  if (focus) {
    area.focus({ preventScroll: true });
    area.setSelectionRange(area.value.length, area.value.length);
  }
  return e;
}

/** 칸을 연 채 앞의 일이 저장되기를 기다렸다가 그 결과의 가지에 잇는다. 기다리는 동안은 at 에 머문다 */
function follow(box, e, job, at) {
  e.at = at;
  e.wait = job.then((r) => {
    Object.assign(e, { wait: null, at: null, show: null });
    if (r) e.i = r.at;
    if (r || box.isConnected) e.lines = box.isConnected ? box.lines : r.lines;
    if (e.sub) e.start = subtitleOf(e.lines)?.text ?? '';
    else if (!e.where) e.start = textOf(e.lines, readTree(e.lines).nodes[e.i])?.text ?? e.start;
    if (box.edit === e || e.where) for (const dir of e.levels.splice(0)) relevel(box, e, dir);
    if (box.edit === e) placeEditor(box);
  });
}

/** 칸을 그 가지 위(새 가지면 들어갈 자리)에 놓는다 — 마인드맵을 옮기거나 확대해도 따라간다 */
export function placeEditor(box) {
  const e = box.edit;
  if (!e) return;
  const { W, H, top } = M.frame(box);
  const { el, area } = e;
  const i = e.show ?? e.i;
  const place = M.placeOf(box, M.nearest(box, i));
  const k = place?.k ?? 1;
  const node = box.nodes[i];
  el.style.fontSize = `${Math.max(13, Math.round(14 * k * 10) / 10)}px`;
  const most = Math.min(W - 16, 460);
  const least = Math.min(most, Math.max(e.where ? 230 : 200, (place && !e.where ? place.w : 250 * k) + 26));
  el.style.width = `${least}px`;
  Object.assign(area.style, { height: '0', overflow: 'hidden', whiteSpace: 'pre' });   // 재는 동안 스크롤바가 폭을 먹지 않게 — 실제 창에서 한 줄이 두 줄로 재인다
  const width = Math.min(most, Math.max(least, area.scrollWidth + 16));   // 쓰는 만큼 넓어진다 (16: 양쪽 여백 — scrollWidth 에는 오른쪽 것이 빠진다)
  el.style.width = `${width}px`;
  area.style.whiteSpace = '';
  const high = area.scrollHeight;
  area.style.height = `${Math.min(H * 0.5, high)}px`;
  area.style.overflow = high > H * 0.5 ? 'auto' : 'hidden';
  if (e.at) {   // 앞 칸의 저장을 기다리는 동안은 그 아래에
    el.style.left = `${Math.min(e.at.x, W - width - 8)}px`;
    el.style.top = `${Math.min(e.at.y, top + H - el.offsetHeight - 8)}px`;
    return;
  }
  if (!place) return;
  let { x, y } = place;
  if (e.sub) {   // 부제가 있는 자리, 없으면 제목 바로 아래
    const now = box.querySelector('.dm-sub')?.getBoundingClientRect();
    y = now ? now.top - box.getBoundingClientRect().top - box.clientTop : y + place.h + 5;
  } else if (e.where === 'after') y += place.h + 3;
  else if (e.where === 'before') y -= el.offsetHeight + 3;
  else if (e.where === 'into') {
    const last = node && node.children.filter((c) => c.kind !== 'notes').at(-1);
    const at = last && M.isShown(box, last.i) ? M.placeOf(box, last.i) : null;
    [x, y] = at ? [at.x, at.y + at.h + 3] : [x + place.w + 40 * k, y];
  }
  el.style.left = `${Math.max(8, Math.min(x - 6, W - width - 8))}px`;
  el.style.top = `${Math.max(top + 4, Math.min(y - 3, top + H - el.offsetHeight - 8))}px`;
}

/** 칸을 닫는다. keep: 고친 글을 저장한다. 저장한 결과(또는 null)를 돌려준다. 저장하지 못한 글은 칸을 다시 열어 남긴다 */
export function closeEditor(box, keep, { focus = true } = {}) {
  const e = box?.edit;
  if (!e) return Promise.resolve(null);
  box.edit = null;
  const inside = e.el.contains(document.activeElement);
  e.el.remove();
  if (inside && focus) box.focus({ preventScroll: true });
  const text = e.area.value;
  if (!keep || (e.where ? !text.trim() : !e.wait && text === e.start)) return Promise.resolve(null);
  return queue(async () => {
    if (e.wait) await e.wait;
    await settleLineEdit();
    let r = /** @type {any} */ (e.sub ? withSubtitle(e.lines, text) : e.where ? addNode(e.lines, e.i, e.where, text) : setText(e.lines, e.i, text));
    for (const dir of e.where || r.error ? [] : e.levels) {   // 저장을 기다리는 동안 레벨을 바꾸고 바로 닫았다
      const s = shiftNode(r.lines, r.at, dir);
      if (!s.error) r = { ...s, map: new Map([...r.map].map(([a, x]) => [a, s.map.get(x)])) };
    }
    const name = box.keys?.[e.show ?? e.i];
    const done = r.error ? null : await save(box, e.lines, r, { keep: e.where === 'into' ? e.i : box.nodes[e.i]?.up?.i ?? e.i });
    if (r.error) toast(why(r.error), 'error', 5000);
    if (!done && r.error !== 'empty') again(box, e, name, text, inside && focus);
    return done;
  });
}

/** 저장하지 못한 글을 버리지 않는다 — 그 가지에 칸을 다시 연다. 다른 칸이 열려 있거나 문서를 떠났으면 글을 알림에 */
async function again(box, e, name, text, focus) {
  if (await ready(box) && !box.edit && S.pane === box.pane) {
    const at = box.keys.indexOf(name);
    const i = at >= 0 ? at : Math.min(e.i, box.nodes.length - 1);
    if (openEditor(box, i, e.where, { text, focus, sub: e.sub })) return;
  }
  toast(t('저장하지 못한 글: {text}', { text: text.slice(0, 200) }), 'error', 9000);
}

/** 고른 글을 표시로 감싸거나 푼다 (굵게·기울임·취소선) */
function wrap(area, mark) {
  const { selectionStart: a, selectionEnd: b, value } = area;
  if (a === b) return;
  const n = mark.length;
  const inner = value.slice(a, b);
  const outer = value.slice(a - n, a) === mark && value.slice(b, b + n) === mark;
  if (outer) area.setSelectionRange(a - n, b + n);
  const next = outer ? inner : inner.startsWith(mark) && inner.endsWith(mark) && inner.length > 2 * n ? inner.slice(n, -n) : `${mark}${inner}${mark}`;
  document.execCommand('insertText', false, next);
  const from = area.selectionStart - next.length;
  area.setSelectionRange(from, from + next.length);
}

function editorKey(box, e, ev) {
  if (ev.key === 'F6') {   // 터미널·사이드바로 — 칸은 저장하고 닫는다
    closeEditor(box, true);
    return;
  }
  if (appKey(ev) || (ev.altKey && !ev.ctrlKey && !ev.shiftKey && !ev.metaKey && ev.code === 'KeyG')) {   // 앱 키(탭 바꾸기·닫기 등)와 Alt+G(글로)는 저장한 뒤에 — 한 줄 편집의 칸과 같게 (D152)
    ev.preventDefault();
    ev.stopPropagation();
    const init = { key: ev.key, code: ev.code, ctrlKey: ev.ctrlKey, shiftKey: ev.shiftKey, altKey: ev.altKey, metaKey: ev.metaKey, bubbles: true, cancelable: true };
    closeEditor(box, true).then(() => document.dispatchEvent(new KeyboardEvent('keydown', init)));
    return;
  }
  ev.stopPropagation();
  if (ev.isComposing || ev.keyCode === 229) return;   // 한글 조합 중
  const mod = ev.ctrlKey || ev.metaKey;
  let done = true;
  if (e.sub && (ev.key === 'Tab' || (ev.altKey && ev.shiftKey) || (mod && (ev.code === 'KeyB' || ev.code === 'KeyI' || (ev.shiftKey && ev.code === 'KeyX'))))) {   // 부제에는 레벨도 서식도 없다
    ev.preventDefault();
    return;
  }
  if (ev.key === 'Escape') closeEditor(box, false);
  else if (ev.key === 'Enter' && ev.shiftKey) goOn(box, e, mod ? 'before' : 'after');
  else if (ev.key === 'Enter' || (mod && !ev.shiftKey && !ev.altKey && ev.code === 'KeyS')) closeEditor(box, true);
  else if (ev.key === 'Tab' && !mod && !ev.altKey) relevel(box, e, ev.shiftKey ? 'out' : 'in');
  else if (ev.altKey && ev.shiftKey && !mod && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) relevel(box, e, ev.key === 'ArrowLeft' ? 'out' : 'in');
  else if (mod && !ev.shiftKey && !ev.altKey && ev.code === 'KeyB') wrap(e.area, '**');
  else if (mod && !ev.shiftKey && !ev.altKey && ev.code === 'KeyI') wrap(e.area, '*');
  else if (mod && ev.shiftKey && !ev.altKey && ev.code === 'KeyX') wrap(e.area, '~~');
  else done = false;
  if (done) ev.preventDefault();
}

/** 저장하고 그 아래(위)에 새 가지의 칸을 이어서 연다. 새 가지의 칸이 비었으면 그만둔다 */
function goOn(box, e, where) {
  if (e.where && !e.area.value.trim()) {
    closeEditor(box, false);
    return;
  }
  const at = { x: e.el.offsetLeft, y: where === 'after' ? e.el.offsetTop + e.area.offsetHeight + 6 : e.el.offsetTop };
  const i = e.show ?? e.i;
  const way = !e.where && box.nodes[i]?.kind === 'root' ? 'into' : where;
  openEditor(box, i, way, { wait: closeEditor(box, true), at, kind: e.kind || kindOfNew(box.lines, i, way) });
}

/** 칸을 연 채 레벨을 바꾼다 — 있던 가지는 쓰던 글까지 저장하며 옮기고, 새 가지는 들어갈 자리만. 칸은 닫히지 않는다 (이어서 친다) */
function relevel(box, e, dir) {
  if (e.wait) {   // 앞의 저장이 끝난 뒤에 (follow · closeEditor)
    e.levels.push(dir);
    return;
  }
  if (!e.where) {
    if (box.nodes[e.show ?? e.i]?.kind !== 'item') {
      toast(t('제목의 수준은 Alt+Shift+→ · ← 로 바꿉니다'));
      return;
    }
    const text = e.area.value;
    const job = queue(async () => {
      await settleLineEdit();
      const own = text === e.start || !text.trim() ? { lines: e.lines } : setText(e.lines, e.i, text);
      const r = own.error ? own : shiftNode(own.lines, e.i, dir);
      return save(box, e.lines, r, { keep: box.nodes[e.i]?.up?.i ?? e.i });
    });
    follow(box, e, job, { x: e.el.offsetLeft, y: e.el.offsetTop });
    return;
  }
  const node = readTree(e.lines).nodes[e.i];
  if (!node) return;
  const to = dir === 'in' ? inner(node, e.where) : e.where === 'into' ? [node.i, 'after'] : node.up ? [node.up.i, 'after'] : null;
  if (!to || kindOfNew(e.lines, to[0], to[1]) !== e.kind) {
    toast(why(dir === 'in' ? 'first' : 'top'));
    return;
  }
  [e.i, e.where] = to;
  if (box.edit !== e) return;   // 이미 닫고 저장을 기다린다
  if (e.where === 'into') M.unfold(box, e.show ?? e.i);
  placeEditor(box);
}

/** 새 가지를 한 단계 안으로 — 바로 앞 형제의 하위로 */
function inner(node, where) {
  if (where === 'after') return ['item', 'head'].includes(node.kind) ? [node.i, 'into'] : null;
  const kids = where === 'before' ? node.up?.children ?? [] : node.children;
  const prev = where === 'before' ? kids[kids.indexOf(node) - 1] : kids.at(-1);
  return prev && ['item', 'head'].includes(prev.kind) ? [prev.i, 'into'] : null;
}

/** 칸을 연다. 앞의 일이 저장되는 사이면 새 가지의 칸은 곧바로 열고(고른 가지에 잇는다), 글 고치기는 저장이 끝난 뒤에 */
function start(box, i, where = '', { sub = false } = {}) {
  if (blockedReadOnly(box.pane.tab)) return;
  if (where === 'into') M.unfold(box, i);
  if (!waiting && box.lines === box.pane.source?.lines) {
    openEditor(box, i, where, { sub });
    return;
  }
  const at = where && i === box.sel ? M.placeOf(box, i) : null;
  if (at) {
    const wait = turn.then(async () => (await ready(box) ? { at: box.sel, lines: box.lines } : null));
    openEditor(box, i, where, { wait, at: { x: at.x - 6, y: at.y + (where === 'before' ? -at.h : at.h) } });
    return;
  }
  const mine = i === box.sel;
  box.opening = true;   // 열리기 전에 친 글자가 마인드맵의 키로 듣지 않게
  queue(async () => { if (await ready(box) && box.nodes[i]) openEditor(box, mine ? box.sel : i, where, { sub }); }).finally(() => { box.opening = false; });
}

// ---- 키와 메뉴 ---------------------------------------------------------------------------------------

/** 그 가지의 글을 여기서 고칠 수 있는지 */
const canWrite = (box, node) => !!box.lines && !!node && !!textOf(box.lines, node);

/** 마인드맵에 초점이 있을 때의 고치는 키. 받았으면 true */
export function mapEditKey(box, e) {
  const mod = e.ctrlKey || e.metaKey;
  const node = box.nodes[box.sel ?? 0];
  const { key } = e;
  if (box.opening && !mod && !e.altKey && (key.length === 1 || ['Enter', 'Delete', 'Backspace', 'Tab'].includes(key))) return true;
  if (mod && !e.shiftKey && !e.altKey && (e.code === 'KeyZ' || e.code === 'KeyY')) {   // 앞의 일이 저장된 뒤에 — 그것부터 되돌린다
    queue(async () => {
      await ready(box);
      (e.code === 'KeyZ' ? undoLineEdit : redoLineEdit)();
      await ready(box);
    });
    return true;
  }
  if (key === 'Enter' && e.shiftKey && !e.altKey) {
    start(box, node.i, node.kind === 'root' ? 'into' : mod ? 'before' : 'after');
    return true;
  }
  if (mod) return false;
  if (e.altKey && !e.shiftKey && (key === 'ArrowUp' || key === 'ArrowDown')) shift(box, key === 'ArrowUp' ? 'up' : 'down');
  else if (e.altKey && e.shiftKey && (key === 'ArrowLeft' || key === 'ArrowRight')) shift(box, key === 'ArrowLeft' ? 'out' : 'in');
  else if (e.altKey) return false;
  else if (key === 'Tab') {
    if (node.kind === 'item') shift(box, e.shiftKey ? 'out' : 'in');
    else toast(node.kind === 'head' ? t('제목의 수준은 Alt+Shift+→ · ← 로 바꿉니다') : why('level'));
  } else if (key === 'Delete' && !e.shiftKey) remove(box);
  else if ((key === 'Enter' || key === 'F2') && !e.shiftKey && canWrite(box, node)) start(box, node.i);
  else return false;
  return true;
}

/** 우클릭 메뉴의 고치는 항목들. toText: 글에서 고치기 (표·차트·강조글) */
export function mapEditItems(box, i, toText) {
  const node = box.nodes[i];
  if (!node || node.kind === 'notes') return [];
  const below = node.kind === 'root' ? '' : kindOfNew(box.lines, i, 'after');
  const under = kindOfNew(box.lines, i, 'into');
  const free = node.kind !== 'root';
  const leveled = node.kind === 'item' || node.kind === 'head';
  return [
    canWrite(box, node) ? { label: t('글 고치기'), hint: 'Enter', action: () => start(box, i) } : node.a ? { label: t('글에서 고치기'), hint: 'Enter', action: toText } : null,
    !free && box.lines && titleLine(box.lines) ? { label: node.sub ? t('부제 고치기') : t('부제 넣기'), action: () => start(box, i, '', { sub: true }) } : null,   // D266
    below ? { label: below === 'head' ? t('아래에 새 절') : t('아래에 새 항목'), hint: 'Shift+Enter', action: () => start(box, i, 'after') } : null,
    under ? { label: under === 'head' ? t('하위에 새 절') : t('하위에 새 항목'), hint: free ? '' : 'Shift+Enter', action: () => start(box, i, 'into') } : null,
    free ? { label: t('옮기기'), action: () => {}, sub: [
      { label: t('위로'), hint: 'Alt+↑', action: () => shift(box, 'up') },
      { label: t('아래로'), hint: 'Alt+↓', action: () => shift(box, 'down') },
      ...(leveled ? [{ label: t('안으로 — 앞 가지의 하위로'), hint: 'Alt+Shift+→', action: () => shift(box, 'in') },
        { label: t('밖으로 — 위 가지의 뒤로'), hint: 'Alt+Shift+←', action: () => shift(box, 'out') }] : []),
    ] } : null,
    free ? { label: t('지우기'), hint: 'Delete', action: () => remove(box) } : null,
  ].filter(Boolean);
}

// ---- 끌어 옮기기 --------------------------------------------------------------------------------------

/** 끌 수 있는 가지인지 — 문서 제목과 각주는 자리를 지킨다 (제목을 끌면 마인드맵이 움직인다) */
export function grabbable(target) {
  const el = /** @type {HTMLElement | null} */ (target instanceof Element ? target.closest('.dm-n[data-i]') : null);
  return el && !el.matches('.dm-root, .dm-notes') ? el : null;
}

/** 누른 가지를 끌면 옮긴다 (마우스·펜 — 손가락은 마인드맵을 민다) */
function onGrab(box, down) {
  const el = grabbable(down.target);
  if (!el || down.button || down.pointerType === 'touch' || down.ctrlKey) return;
  let drag = null;
  const move = (ev) => {
    if (!drag) {
      if (Math.hypot(ev.clientX - down.clientX, ev.clientY - down.clientY) < START) return;
      drag = blockedReadOnly(box.pane.tab) || waiting || box.lines !== box.pane.source?.lines ? null : beginDrag(box, Number(el.dataset.i));
      if (!drag) {
        end();
        return;
      }
    }
    drag.x = ev.clientX;
    drag.y = ev.clientY;
    aim(box, drag);
  };
  const up = () => {
    const d = drag;
    end();
    if (d?.to) act(box, (lines) => moveNode(lines, d.i, d.to.i, d.to.where), { i: d.i, after: () => ({ keep: d.to.i }) });
    else if (d?.why) tell(d.why);
  };
  const key = (ev) => {
    if (ev.key !== 'Escape') return;
    ev.preventDefault();
    ev.stopPropagation();
    end();
  };
  const end = () => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    window.removeEventListener('pointercancel', end);
    window.removeEventListener('blur', end);
    window.removeEventListener('keydown', key, true);
    if (drag) {
      box.dragged = true;   // 놓을 때 따라오는 click 은 고르기가 아니다
      setTimeout(() => { box.dragged = false; }, 0);
      endDrag(box, drag);
    }
    drag = null;
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
  window.addEventListener('pointercancel', end);
  window.addEventListener('blur', end);
  window.addEventListener('keydown', key, true);
}

function beginDrag(box, i) {
  closeEditor(box, true);
  M.closeCard(box);
  const node = box.nodes[i];
  const ghost = document.createElement('div');
  ghost.className = 'dm-ghost';
  const size = countOf(node);
  const text = visibleText(node.caption || node.text || node.name || '').slice(0, 40);
  setHtml(ghost, html`<b>${text || t('가지')}</b>${size ? html`<i>+${size}</i>` : ''}<span class="dm-ghost-why"></span>`);
  const mark = document.createElement('div');
  mark.className = 'dm-drop';
  mark.hidden = true;
  box.append(mark, ghost);
  box.classList.add('dm-dragging');
  const drag = { i, last: i + size, ghost, mark, x: 0, y: 0, to: null, why: '', tried: new Map(), frame: 0, over: null, since: 0, at: null };
  dim(box, drag);
  const tick = () => {   // 가장자리에 닿으면 마인드맵이 움직이고, 접은 가지 위에 머물면 펼친다
    drag.frame = requestAnimationFrame(tick);
    const r = M.svg(box).getBoundingClientRect();
    const push = (v, lo, hi) => (v < lo + EDGE ? Math.min(12, (lo + EDGE - v) / 3) : v > hi - EDGE ? -Math.min(12, (v - hi + EDGE) / 3) : 0);
    const inside = drag.x > r.left - 60 && drag.x < r.right + 60 && drag.y > r.top - 60 && drag.y < r.bottom + 60;
    const [dx, dy] = inside && drag.x ? [push(drag.x, r.left, r.right), push(drag.y, r.top, r.bottom)] : [0, 0];
    if (dx || dy) M.panBy(box, dx, dy);
    const at = M.svg(box).querySelector(':scope > g')?.getAttribute('transform');
    if (at !== drag.at) {   // 마인드맵이 움직였다 (가장자리·끄는 중에 굴린 휠) — 마우스를 옮기지 않아도 놓을 자리를 다시 본다
      if (drag.at && drag.x) aim(box, drag);
      drag.at = at;
    }
    if (drag.over != null && drag.since && performance.now() - drag.since > OPEN_AFTER) {
      drag.since = 0;
      M.unfold(box, drag.over).then(() => {
        if (!box.contains(ghost)) return;
        dim(box, drag);
        aim(box, drag);
      });
    }
  };
  drag.frame = requestAnimationFrame(tick);
  return drag;
}

const countOf = (node) => node.children.reduce((n, c) => n + 1 + countOf(c), 0);

/** 끄는 가지와 그 하위를 흐리게 (번호는 문서 차례라 이어져 있다) */
function dim(box, drag) {
  for (const el of box.querySelectorAll('.dm-n[data-i]')) el.classList.toggle('dm-moving', Number(el.dataset.i) >= drag.i && Number(el.dataset.i) <= drag.last);
}

function endDrag(box, drag) {
  cancelAnimationFrame(drag.frame);
  drag.ghost.remove();
  drag.mark.remove();
  box.classList.remove('dm-dragging');
  for (const el of box.querySelectorAll('.dm-moving')) el.classList.remove('dm-moving');
}

/** 거기에 놓으면 어떻게 되는지 — 미리 계산해 본다 (놓을 수 없는 곳은 끄는 동안 알린다) */
function tryMove(box, drag, i, where) {
  const id = `${i}:${where}`;
  if (!drag.tried.has(id)) drag.tried.set(id, moveNode(box.lines, drag.i, i, where).error ?? '');
  return drag.tried.get(id);
}

/** 마우스가 가리키는 자리 — 가지의 위쪽은 그 앞, 아래쪽은 그 뒤, 가운데와 오른쪽은 그 하위 */
function aim(box, drag) {
  const me = box.nodes[drag.i];
  const r = box.getBoundingClientRect();
  drag.ghost.style.transform = `translate(${Math.round(drag.x - r.left + 14)}px, ${Math.round(drag.y - r.top + 22)}px)`;   // 놓을 자리의 글을 가리지 않게 조금 아래에
  let best = null;
  for (const at of M.shown(box)) {
    const dx = Math.max(at.x - (drag.x - r.left), 0, drag.x - r.left - at.x - at.w);
    const dy = Math.max(at.y - (drag.y - r.top), 0, drag.y - r.top - at.y - at.h);
    const far = Math.hypot(dx * 0.7, dy);
    if (!best || far < best.far) best = { at, far, ry: (drag.y - r.top - at.y) / at.h, right: drag.x - r.left > at.x + at.w + 6 };
  }
  let node = best && best.far <= REACH ? box.nodes[best.at.i] : null;
  let ways = [];
  if (node) {
    const { ry, right } = best;
    ways = right ? ['into', 'after'] : ry < 0.3 ? ['before', 'into'] : ry > 0.7 ? ['after', 'into'] : ['into', ry < 0.5 ? 'before' : 'after'];
    if (node.kind === 'root') ways = ['into'];
    else if (me.kind === 'head') {
      if (node.kind !== 'head') ways = ['into'];
      while (node.kind !== 'head' && node.kind !== 'root') node = node.up;   // 절은 절 아래로
    } else if (node.kind === 'head') ways = ['into'];
  }
  drag.to = null;
  drag.why = '';
  const [first, ...rest] = ways;
  let where = first;
  let error = node ? tryMove(box, drag, node.i, first) : '';
  if (['leaf', 'order', 'split', 'section', 'root', 'shape', 'kind'].includes(error)) for (const w of rest) {
    if (tryMove(box, drag, node.i, w)) continue;
    where = w;
    error = '';
    break;
  }
  if (node && !error) drag.to = { i: node.i, where };
  else if (error && error !== 'same' && !(error === 'inside')) drag.why = error;
  const over = node && where === 'into' && M.isFolded(box, node.i) && !(node.i >= drag.i && node.i <= drag.last) ? node.i : null;
  if (over !== drag.over) {
    drag.over = over;
    drag.since = over == null ? 0 : performance.now();
  }
  drawAim(box, drag, node, where);
}

function drawAim(box, drag, node, where) {
  const { mark, ghost } = drag;
  const at = node && (drag.to || drag.why) ? M.placeOf(box, node.i) : null;
  ghost.classList.toggle('dm-no', !!drag.why);
  ghost.querySelector('.dm-ghost-why').textContent = drag.why ? why(drag.why) : '';
  mark.hidden = !at;
  if (!at) return;
  mark.className = `dm-drop dm-drop-${where}${drag.why ? ' dm-no' : ''}`;
  mark.style.left = `${at.x}px`;
  mark.style.width = `${at.w}px`;
  mark.style.top = `${where === 'after' ? at.y + at.h : at.y}px`;
  mark.style.height = where === 'into' ? `${at.h}px` : '0';
}

/** docmap.js 가 마인드맵을 만들 때 부른다 */
export function bindMapEdit(box, api) {
  M = api;
  box.addEventListener('pointerdown', (e) => onGrab(box, e));
}
