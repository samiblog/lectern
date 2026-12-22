// 결과 보내기 (S2·S5·S13): 창의 결과를 보고서로 — 보고 있는 문서의 현재 줄 아래 · 편집 중인 문서의 커서 자리 · 새 문서, 그리고 끌어다 놓은 자리.
// 표·차트마다 바로 아래에 자료 줄(출처)을 단다. 저장은 코어의 길(insertLines — 되돌리기 한 걸음 · insertIntoDoc — 편집기에)뿐이다.
// 끌기는 표·차트 옆의 손잡이(.st-grip)로 — 글자를 고르는 끌기와 섞이지 않게. 창 머리의 '문서로 보내기' 를 끌면 결과 전부다.

import { S } from '/static/js/store.js';
import { showMenu } from '/static/js/ui.js';
import { createDoc } from '/static/js/newdoc.js';
import { insertIntoDoc, editingDoc } from '/static/js/editor.js';
import { insertLines, linesEditable } from '/static/js/lineedit.js';
import { hereLine } from '/static/js/spotlight.js';
import { placeLine, placeText } from '/static/js/snippet.js';
import { askText } from '/static/js/putmenu.js';
import { $$, toast, basename, dirname, isMd, screenRect } from '/static/js/util.js';
import { showSpace } from '/static/js/spaces.js';
import { t } from '/static/js/i18n.js';
import { stateOf, call, filesNow, namesNow, lookAt } from './engine.js';
import { demoteHeadings } from './data.js';
import { exhibitsIn, withSources, linksOf, bareView, namesIn, levelAt, dropGaps } from './sourcedata.js';

/**
 * 보이는 결과가 나오는 보기 명령들 — 이 결과의 명령부터, 다음은 그 객체의 다른 보기. own: 첫 것이 바로 이 결과다.
 * 파일을 고친 명령(추정·풀이)의 결과도 '보기' 에 같은 표가 있으면 이을 수 있다
 */
async function viewsOf(w) {
  const seen = w.seeing || bareView(w.command);
  if (w.kind !== 'object') return { views: [seen].filter(Boolean), own: true };
  const { items = [] } = await call(w.tab, 'verbs', { path: w.path, names: w.names });
  const verbs = items.filter((x) => x.changes === false && x.command && x.do?.run).map((x) => ({ id: x.id, view: bareView(x.command) }));
  const now = verbs.find((x) => x.id === w.into)?.view;
  const first = seen || now || '';
  return { views: [...new Set([first, ...verbs.map((x) => x.view)])].filter(Boolean).slice(0, 8), own: !!first };
}

/** 보낼 표·차트의 출처 (S5) — 자료 줄의 글, 다시 볼 명령, 고친 차례. 볼 수 없으면 글만 */
async function sourceOf(w) {
  const { tab, path, md } = w;
  let rev = w.rev ?? 0;
  /** @type {({view: string, item: number} | null)[]} */
  let links = [];
  let names = w.names;
  try {
    const file = (await filesNow(tab)).find((f) => f.path === path);
    if (file) {
      const { views, own } = await viewsOf(w);
      const looks = [];
      let mine = own;
      for (const view of views) {
        const now = await lookAt(tab, file, view).catch(() => null);
        if (now) looks.push({ view, now });
        else if (view === views[0]) mine = false;   // 이 결과의 명령은 보기가 아니다 (est · solve)
        links = linksOf(md, looks, mine);
        if (links.every(Boolean)) break;
      }
      if (linksOf(md, looks).every(Boolean)) rev = file.revision ?? rev;
      if (w.kind !== 'object' && w.command) names = namesIn(bareView(w.command), await namesNow(tab, file));
    }
  } catch { /* 이을 수 없으면 자료 글만 */ }
  const what = [basename(path), names.length > 3 ? t('{names} 외 {n}', { names: names.slice(0, 2).join(' · '), n: names.length - 2 }) : names.join(' · ')].filter(Boolean).join(' · ');
  return { text: rev ? t('자료: {what} · 고친 차례 {n}', { what, n: rev }) : t('자료: {what}', { what }), path, rev, links };
}

const exhibitsOf = (w) => exhibitsIn(w.md.replace(/\r\n?/g, '\n').split('\n'));

/** only 번째 표·차트(-1 은 전부)를 넣을 글 — body(level): level 은 결과의 제목이 될 단계 */
async function pieceOf(w, only) {
  const n = exhibitsOf(w).length;
  const { md } = w;
  const from = await sourceOf(w);
  const lost = (only < 0 ? from.links.slice(0, n) : [from.links[only]]).filter((x) => !x).length + (from.links.length ? 0 : only < 0 ? n : 0);
  return { body: (level) => withSources(only < 0 ? demoteHeadings(md, level) : md, from, only),
    note: n && lost ? ` · ${t('{n}개는 다시 볼 보기가 없어 자료 글만 달았습니다', { n: lost })}` : '' };
}

/** 편집 중인 문서의 그 자리에 — 저장은 사람이. at(ed): 넣을 줄과 칸, 없으면 커서 */
async function toEditor(w, only, path, at = null) {
  const { body, note } = await pieceOf(w, only);
  showSpace('doc', { focus: false });
  await insertIntoDoc(path, (text, ed) => {
    const cur = at || ed.cm.getCursor();
    const piece = body(levelAt(text.split('\n'), cur.line + 1));
    return { line: cur.line, ch: cur.ch, text: `\n${piece}\n`, offset: 1, size: piece.length };
  });
  if (note) toast(note.slice(3));
}

/** 읽고 있는 문서에 바로 저장한다 — where(text): 이 줄 앞에 (0부터) */
async function toReading(w, only, pane, path, where) {
  const { body, note } = await pieceOf(w, only);
  showSpace('doc', { focus: false });
  if (S.pane !== pane || pane.current?.path !== path) return;
  const ok = await insertLines(pane, path, (text) => {
    const all = text.split('\n');
    const at = where(text, all);
    return at == null ? null : placeText(all, at, body(levelAt(all, at)));
  });
  if (ok) toast(t('{name} 에 넣었습니다 — Ctrl+Z 로 되돌립니다', { name: basename(path) }) + note, '', 5000);
}

/** 받을 수 있는 문서 — 편집 중이면 그것, 아니면 읽고 있는 md */
function openDoc() {
  const pane = S.pane;
  const editing = editingDoc();
  const reading = !editing && pane?.current?.type === 'doc' && isMd(pane.current.path || '') && linesEditable() ? pane.current.path : '';
  return { pane, editing, reading };
}

/** '문서로 보내기' 와 손잡이의 메뉴. only: 표·차트 하나만 (-1 은 전부 — 아래에 하나씩 고르는 길도) */
function sendMenu(w, button, only = -1) {
  if (!w.md) return;
  const list = exhibitsOf(w);
  const lines = w.md.split('\n');
  const { pane, editing, reading } = openDoc();
  const here = reading ? hereLine() : 0;
  const toNew = async (k) => {
    const guess = `${dirname(w.path) ? `${dirname(w.path)}/` : ''}${basename(w.path).replace(/\.equion$/i, '')}-${t('결과')}.md`;
    const where = await askText({ title: t('새 문서의 경로 — 같은 이름이 있으면 만들지 않습니다'), value: guess });
    if (!where) return;
    const { body, note } = await pieceOf(w, k);
    const made = await createDoc(where.trim(), { title: stateOf(w.tab).outlines.get(w.path)?.title || basename(w.path) });
    showSpace('doc', { focus: false });   // 저장은 사람이 하니 문서가 보이게 (나란히면 그대로)
    const piece = body(2);
    await insertIntoDoc(made, (text) => ({ line: text.split('\n').length, ch: 0, text: `\n${piece}\n`, offset: 1, size: piece.length }));
    toast(t('새 문서에 넣었습니다 — Ctrl+S 로 저장합니다') + note);
  };
  const toHere = (k) => toReading(w, k, pane, reading, (text, all) => {
    const inside = exhibitsIn(all).find((x) => (x.caption < 0 ? x.a : x.caption) <= here - 1 && here - 1 <= x.end);   // 표의 캡션이나 자료 줄이면 그 표 다음에
    return placeLine(text, here ? { at: 'cursor', line: inside ? inside.end : here - 1 } : { at: 'end' });
  });
  const guard = (fn, k) => () => fn(k).catch((e) => toast(e.message, 'error'));
  /** @returns {MenuItem[]} */
  const places = (k) => [
    ...(reading ? [{ label: t('보고 있는 문서의 현재 줄 아래에 — {name}', { name: basename(reading) }), action: guard(toHere, k) }] : []),
    ...(editing ? [{ label: t('편집 중인 문서의 커서 자리로 — {name}', { name: basename(editing.path) }), action: guard((x) => toEditor(w, x, editing.path), k) }] : []),
    { label: t('새 문서로…'), action: guard(toNew, k) },
  ];
  const r = screenRect(button);
  showMenu(r.left, r.bottom + 2, [...places(only), ...(only < 0 && list.length > 1 ? /** @type {MenuItem[]} */ (['-', { header: t('하나만 보내기') },
    ...list.slice(0, 20).map((x, i) => ({ label: x.caption < 0 ? (x.kind === 'chart' ? t('차트') : t('표')) : lines[x.caption].trim().replace(/\*\*/g, ''), sub: () => places(i) }))]) : [])]);
}
export const sendOut = (w, button) => sendMenu(w, button);

// ---- 끌어다 놓기 (S13) --------------------------------------------------------------------

const TYPE = 'application/x-lectern-result';
/** @type {{w: any, only: number} | null} 끄는 중인 것 — 같은 창 안에서만 */
let dragging = null;
/** @type {{line: number, ch?: number, y: number, left: number, width: number} | null} */
let spot = null;

/** 결과의 표·차트마다 손잡이 — 글과 짝이 맞을 때만 (n번째 표·차트 = md 의 n번째) */
export function drawGrips(w, box) {
  $$('.st-grip', box).forEach((x) => x.remove());
  const els = $$('table, pre.lec-chart', box).filter((el) => !el.parentElement.closest('table, pre.lec-chart'));
  if (!w.md || els.length !== exhibitsOf(w).length) return;
  els.forEach((el, i) => {
    const holder = el.closest('.lec-exhibit, .table-wrap') || el;
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'st-grip';
    b.draggable = true;
    b.dataset.item = String(i);
    b.title = t('끌어서 옆의 보고서에 놓기 — 누르면 보낼 곳');
    b.setAttribute('aria-label', t('이 표·차트 보내기'));
    b.textContent = '⠿';
    holder.before(b);
  });
}

/** 창의 결과에서 눌린 손잡이 */
export const gripMenu = (w, grip) => sendMenu(w, grip, Number(grip.dataset.item));

function lineMark() {
  let el = document.getElementById('lec-ext-drop');
  if (!el) {
    el = document.createElement('div');
    el.id = 'lec-ext-drop';
    document.body.append(el);
  }
  el.hidden = !spot;
  if (spot) Object.assign(el.style, { left: `${spot.left}px`, width: `${spot.width}px`, top: `${spot.y - 1}px` });
}

/** 놓을 자리 — 문서의 블록과 블록 사이 가운데 손에 가장 가까운 곳. 편집 중이면 그 줄 앞 */
function spotAt(e) {
  const { pane, editing, reading } = openDoc();
  const at = /** @type {HTMLElement} */ (e.target);
  if (!pane?.el.contains(at)) return null;
  if (editing) {
    const { cm } = pane.editor || {};
    if (!cm?.getWrapperElement().contains(at)) return null;
    const pos = cm.coordsChar({ left: e.clientX, top: e.clientY }, 'client');
    const box = cm.getScrollerElement().getBoundingClientRect();
    return { line: pos.line, ch: 0, y: cm.charCoords({ line: pos.line, ch: 0 }, 'client').top, left: box.left + 8, width: box.width - 24 };
  }
  if (!reading || !pane.view?.contains(at)) return null;
  const blocks = $$('[data-lines]', pane.view).filter((el) => el.offsetHeight && !el.parentElement.closest('[data-lines]')).map((el) => {
    const [a, b] = el.dataset.lines.split('-').map(Number);
    const r = el.getBoundingClientRect();
    return { a, b: b || a, top: r.top, bottom: r.bottom, left: r.left, width: r.width };
  });
  const gaps = dropGaps(pane.source?.path === reading ? pane.source.lines : [], blocks);
  const best = gaps.reduce((m, g) => (!m || Math.abs(g.y - e.clientY) < Math.abs(m.y - e.clientY) ? g : m), null);
  return best && { line: best.at, y: best.y, left: best.left, width: best.width };
}

function onOver(e) {
  if (!dragging) return;
  spot = S.tab?.readonly ? null : spotAt(e);
  lineMark();
  if (!spot) return;
  e.preventDefault();
  e.stopPropagation();
  e.dataTransfer.dropEffect = 'copy';
}

function onDrop(e) {
  if (!dragging) return;
  e.preventDefault();
  e.stopPropagation();
  const { w, only } = dragging;
  const to = spotAt(e) && spot;
  endDrag();
  if (!to || S.tab?.readonly) return;
  const { pane, editing, reading } = openDoc();
  const lines = pane.source?.lines;
  const job = editing ? toEditor(w, only, editing.path, { line: to.line, ch: 0 })
    : toReading(w, only, pane, reading, (text, all) => {
      if (lines && lines.length === all.length) return to.line;
      toast(t('그사이 문서가 바뀌었습니다 — 다시 끌어다 놓으세요'));
      return null;
    });
  job.catch((err) => toast(err.message, 'error'));
}

function endDrag() {
  dragging = null;
  spot = null;
  lineMark();
  document.documentElement.classList.remove('st-dragging');
}

/** @param {HTMLElement} box 창들의 자리 @param {(el: HTMLElement) => any} winAt 그 자리의 창 */
export function initSend(box, winAt) {
  box.addEventListener('dragstart', (e) => {
    const el = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest?.('.st-grip, [data-act=send]'));
    const w = el && winAt(el);
    if (!w?.md) return;
    dragging = { w, only: el.classList.contains('st-grip') ? Number(/** @type {HTMLElement} */ (el).dataset.item) : -1 };
    e.dataTransfer.effectAllowed = 'copy';
    e.dataTransfer.setData(TYPE, '1');
    const holder = dragging.only < 0 ? null : el.nextElementSibling;
    if (holder) e.dataTransfer.setDragImage(holder, 12, 12);
    document.documentElement.classList.add('st-dragging');
  });
  box.addEventListener('dragend', endDrag);
  const docs = document.getElementById('lec-panes');
  docs?.addEventListener('dragover', onOver, true);
  docs?.addEventListener('drop', onDrop, true);
  docs?.addEventListener('dragleave', (e) => { if (dragging && !docs.contains(/** @type {Node} */ (e.relatedTarget))) { spot = null; lineMark(); } });
}
