// 템플릿 갤러리 (D101): Lectern 슬라이드의 장 뼈대를 미리 보고 고른다. 새로 만들기·새 장·앞에 새 장·템플릿 바꾸기가 같은 창을 쓴다.
// 왼쪽에 묶음 목록(최근 쓴 것, 기본, 사용자의 묶음), 위에 찾기. 묶음에 분류(<!-- category: … --> — D247)가 있으면 그 묶음을 고를 때
// 아래에 분류가 펼쳐진다 (지금 묶음 하나만). 번호는 보는 목록 안의 차례 — 묶음 전체는 묶음 안의 장 차례, 분류는 1부터.
// 미리보기는 그림 파일이 아니라 템플릿을 실제 렌더러로 그린 것이다 — 템플릿을 고치면 미리보기도 바뀐다. 무대에서 그리고 칸으로 옮긴다.
// 보이는 칸만 그린다 (묶음 전체는 60장이 넘을 수 있다).
// 부르는 쪽은 lineedit·newdialog 이고 이 모듈은 doc.js 를 쓰므로 import 순환을 피해 이벤트로 받는다:
//   emit('pick-template', {title, resolve, group, mode, slide}) — mode 'add'(지난번 분류에서)·'change'(지금 장과 같은 짜임의 분류에서), 없으면 새 문서(첫 분류)
// 이름 묻기: emit('ask-template-name', {resolve, category}) — category 면 분류 칸도 보이고 {name, category} 로 돌려준다
// Claude 가 할 일은 요청 글을 터미널에 넣는 데까지다 (Enter 는 사용자가 — D51).

import { S, on, emit } from './store.js';
import { getJSON, postJSON, saveConfig } from './api.js';
import { renderMarkdown, splitFrontMatter } from './markdown.js';
import { sanitizeHtml, resolveRef } from './doc.js';
import { renderCharts } from './charts.js';
import { readDeck, prepareDeck, fitDeck } from './slides.js';
import { $, $$, toast } from './util.js';
import { html, raw, setHtml } from './html.js';
import { t } from './i18n.js';

const box = () => $('#lec-gallery');
const list = () => $('#lec-gallery-list');
const find = () => $('#lec-gallery-find');
const THUMB_W = 232;      // 미리보기 폭 (px) — app.css 의 .lec-tpl-view 와 같게
const RECENT = 6;
const RECENT_VIEW = '\n최근';   // i18n-ok (묶음 이름과 겹치지 않는 표시)
const SEP = '\n';         // 분류 보기의 id: 묶음 이름 + SEP + 분류 (묶음 이름에는 줄바꿈이 없다)

let waiting = null;       // 고르기를 기다리는 resolve
let groups = [];          // [{name, own, templates:[{number, name, category, text}]}]
let folder = '';
let view = '';            // 지금 보는 것: 묶음 이름, 묶음+SEP+분류, RECENT_VIEW
let lastView = '';        // 지난번에 새 장·템플릿 바꾸기에서 고른 보기 — 새 장은 거기서 연다 (이번 실행 동안. 새 문서의 표지는 기억하지 않는다)
let asked = '';           // 이번에 연 까닭: '' 새 문서, 'add', 'change'
let items = [];           // 보이는 템플릿 [{group, own, number, name, category, text, label}]
let sel = 0;
let typed = '';           // 번호를 친 글자 (두 자리 번호)
let typedAt = 0;
let watcher = null;       // 보이는 칸만 그리는 IntersectionObserver
const drawn = new Map();  // 템플릿 글 → 그린 미리보기 (DOM) — 같은 글이면 다시 그리지 않는다

const flat = (g) => g.templates.map((x) => ({ ...x, group: g.name, own: g.own, label: x.number }));
const groupOfView = (id) => (id === RECENT_VIEW ? '' : id.split(SEP)[0]);
const noCategory = () => t('분류 없음');

/** 묶음의 분류 [{name, count}] — 처음 나온 차례, 분류 없는 장은 끝의 '분류 없음'. 분류를 하나도 쓰지 않은 묶음은 [] */
function categoriesOf(g) {
  if (!g?.templates.some((x) => x.category)) return [];
  const out = new Map();
  for (const x of g.templates) if (x.category) out.set(x.category, (out.get(x.category) || 0) + 1);
  const rest = g.templates.filter((x) => !x.category).length;
  return [...[...out].map(([name, count]) => ({ name, count })), ...(rest ? [{ name: '', count: rest }] : [])];
}

const categoryView = (g, c) => `${g}${SEP}${c}`;

function recentItems() {
  const all = groups.flatMap(flat);
  return (S.config.recent_templates || [])
    .map((key) => all.find((x) => `${x.group}\t${x.name}` === key))
    .filter(Boolean).map((x, i) => ({ ...x, label: i + 1 }));
}

/** 보기 id 의 템플릿들 — 분류면 1부터 번호, 묶음 전체면 묶음 안의 차례 */
function itemsOf(id) {
  if (id === RECENT_VIEW) return recentItems();
  const [name, category] = id.split(SEP);
  const g = groups.find((x) => x.name === name) || groups[0];
  if (!g) return [];
  if (category === undefined) return flat(g);
  return flat(g).filter((x) => x.category === category).map((x, i) => ({ ...x, label: i + 1 }));
}

/** 있는 보기인지 — 묶음이 바뀌거나 분류가 없어졌으면 아니다 */
function exists(id) {
  if (!id || id === RECENT_VIEW) return id === RECENT_VIEW && recentItems().length > 0;
  const [name, category] = id.split(SEP);
  const g = groups.find((x) => x.name === name);
  return !!g && (category === undefined || categoriesOf(g).some((c) => c.name === category));
}

/** 장의 짜임 — 배치·격자·class·화살표 줄, 칸 이름, 코드 블록의 말, 표가 있는지. 템플릿 바꾸기가 지금 장과 같은 짜임의 템플릿을 찾는다 */
function shapeOf(text) {
  const marks = new Set();
  let fence = '';
  for (const line of String(text).split('\n')) {
    const s = line.trim();
    const f = /^(`{3,}|~{3,})\s*([\w-]*)/.exec(s);
    if (fence) {
      if (f && f[1][0] === fence[0] && f[1].length >= fence.length && !f[2]) fence = '';
      continue;
    }
    if (f) {
      fence = f[1];
      marks.add(`f:${f[2]}`);
    } else if (/^<!--\s*_?(?:layout|grid|class|links)\s*:/.test(s)) marks.add(s.replace(/\s+/g, ' '));
    else if (/^:::\s+\S/.test(s)) marks.add(`c:${s.split(/\s+/)[1]}`);
    else if (s.startsWith('|')) marks.add('table');
  }
  return [...marks].sort().join('|');
}

/** 지금 장과 짜임이 같은 템플릿 — 여럿이면 장에 남은 줄(고치지 않은 안내 글·칸 줄)이 가장 많이 같은 것, 그것도 같으면 앞의 것 */
function sameShape(g, slide) {
  if (!g || !slide) return null;
  const want = shapeOf(slide);
  const hits = g.templates.filter((x) => x.category && shapeOf(x.text) === want);
  if (hits.length < 2) return hits[0] || null;
  const have = new Set(slide.split('\n').map((s) => s.trim()).filter(Boolean));
  const score = (x) => x.text.split('\n').filter((s) => s.trim() && have.has(s.trim())).length;
  return hits.reduce((best, x) => (score(x) > score(best) ? x : best));
}

/** 템플릿 글을 Lectern 슬라이드 한 장으로 그려 미리보기를 만든다 */
async function draw(text) {
  const source = `---\nmarp: true\n---\n\n${text.replace(/\{\{(제목|title)\}\}/g, t('제목'))}`;
  const deck = readDeck(splitFrontMatter(source).frontMatter);
  const { html: markup } = renderMarkdown(source, { math: S.config.math !== false, deck, cells: true });
  const stage = document.createElement('article');
  stage.className = 'md-body lec-marp lec-deck lec-stage';
  stage.style.width = `${THUMB_W}px`;
  stage.style.setProperty('--slide-scale', '1');
  setHtml(stage, raw(sanitizeHtml(markup)));
  document.body.append(stage);
  try {
    prepareDeck(stage, deck, source);
    await renderCharts(stage, { tab: S.tab, path: '', sanitize: sanitizeHtml, resolveRef });
    fitDeck(stage);
  } finally {
    stage.remove();
  }
  const out = document.createElement('article');
  out.className = 'md-body lec-marp lec-deck lec-tpl-view';
  out.setAttribute('aria-hidden', 'true');
  out.replaceChildren(...stage.childNodes);
  for (const el of $$('.lec-slide-notes, .lec-slide-play, .lec-tag, .lec-slide-tags', out)) el.remove();
  return out;
}

async function preview(item, slot) {
  try {
    if (!drawn.has(item.text)) drawn.set(item.text, await draw(item.text));
    const shown = drawn.get(item.text).cloneNode(true);
    const width = parseFloat(shown.querySelector('.lec-slide-wrap')?.style.getPropertyValue('--slide-w')) || 1280;
    shown.style.setProperty('--slide-scale', String(THUMB_W / width));
    slot.replaceChildren(shown);
  } catch (e) {
    console.warn('템플릿 미리보기 실패', item.name, e);   // i18n-ok (개발자 도구에만)
  }
}

function showGroups() {
  const open = groupOfView(view);
  const rows = recentItems().length ? [html`<li data-g="${RECENT_VIEW}" class="${view === RECENT_VIEW && !find().value ? 'sel' : ''}">${t('최근 쓴 것')}</li>`] : [];
  for (const g of groups) {
    const cats = categoriesOf(g);
    const mark = cats.length ? html`<span class="lec-gal-fold">${g.name === open ? '▾' : '▸'}</span>` : '';
    rows.push(html`<li data-g="${g.name}" class="${g.name === view && !find().value ? 'sel' : ''}">${mark}${g.name}</li>`);
    if (g.name !== open) continue;
    for (const c of cats) {
      const id = categoryView(g.name, c.name);
      rows.push(html`<li data-g="${id}" class="lec-gal-cat${id === view && !find().value ? ' sel' : ''}"><span>${c.name || noCategory()}</span><i>${c.count}</i></li>`);
    }
  }
  setHtml($('#lec-gallery-groups'), rows);
  $('#lec-gallery-groups li.sel')?.scrollIntoView({ block: 'nearest' });
}

function showItems() {
  const searching = !!find().value;
  const other = view === RECENT_VIEW || searching;   // 여러 묶음이 섞이면 묶음 이름도 보인다
  const whole = !searching && view !== RECENT_VIEW && !view.includes(SEP) && categoriesOf(groups.find((g) => g.name === view)).length > 0;
  const rows = [];
  let last = null;
  items.forEach((item, i) => {
    if (whole && item.category !== last) {   // 묶음 전체 보기는 분류 제목을 사이에 둔다
      last = item.category;
      rows.push(html`<li class="lec-tpl-cat" role="presentation">${item.category || noCategory()}</li>`);
    }
    const where = other ? [item.group, item.category].filter(Boolean).join(' · ') : '';
    rows.push(html`<li role="option" data-i="${i}" class="lec-tpl${i === sel ? ' sel' : ''}" aria-selected="${i === sel}">
    <div class="lec-tpl-thumb"></div>
    <span class="lec-tpl-name"><b>${item.label}</b> ${item.name}${where ? html` <i>${where}</i>` : ''}</span>
  </li>`);
  });
  setHtml(list(), rows.length ? rows : html`<li class="lec-tpl-none">${t('맞는 템플릿이 없습니다')}</li>`);
  list().scrollTop = 0;
  watcher?.disconnect();
  watcher = new IntersectionObserver((seen) => {
    for (const e of seen) {
      if (!e.isIntersecting) continue;
      watcher.unobserve(e.target);
      const item = items[+e.target.dataset.i];
      if (item) preview(item, e.target.querySelector('.lec-tpl-thumb'));
    }
  }, { root: list(), rootMargin: '300px 0px' });
  for (const li of $$('.lec-tpl', list())) watcher.observe(li);
  $('.lec-tpl.sel', list())?.scrollIntoView({ block: 'nearest' });
}

function showView(id, start = 0) {
  view = id;
  find().value = '';
  items = itemsOf(id);
  sel = Math.max(0, Math.min(start, items.length - 1));
  showGroups();
  showItems();
}

function search() {
  const q = find().value.trim().toLowerCase();
  if (!q) {
    showView(view);
    return;
  }
  items = groups.flatMap(flat).filter((x) => `${x.name}\n${x.category}\n${x.text}`.toLowerCase().includes(q)).map((x, i) => ({ ...x, label: i + 1 }));
  sel = 0;
  showGroups();
  showItems();
}

function mark(i) {
  sel = i;
  $$('.lec-tpl', list()).forEach((li, n) => {
    li.classList.toggle('sel', n === i);
    li.setAttribute('aria-selected', String(n === i));
    if (n === i) li.scrollIntoView({ block: 'nearest' });
  });
}

function finish(item) {
  const done = waiting;
  waiting = null;
  box().hidden = true;
  watcher?.disconnect();
  if (item) {
    const key = `${item.group}\t${item.name}`;
    saveConfig({ recent_templates: [key, ...(S.config.recent_templates || []).filter((x) => x !== key)].slice(0, RECENT) });
    if (asked && view !== RECENT_VIEW && !find().value) lastView = view;
  }
  done?.(item);
}

/** 창이 열려 있으면 닫는다 (main.js 의 Esc) */
export function closeGallery() {
  if (box().hidden) return false;
  finish(null);
  return true;
}

/** 처음 보일 것 {id, start}: 새 문서는 첫 분류(표지), 새 장은 지난번 분류(없으면 둘째 분류), 템플릿 바꾸기는 지금 장의 분류 */
function firstView(g, mode, slide) {
  const cats = categoriesOf(g);
  if (!cats.length) return { id: g.name, start: mode ? Math.min(2, g.templates.length - 1) : 0 };   // 분류 없는 묶음은 예전처럼 (새 장은 셋째 장)
  if (mode === 'change') {
    const hit = sameShape(g, slide);
    if (hit) {
      const id = categoryView(g.name, hit.category);
      return { id, start: itemsOf(id).findIndex((x) => x.name === hit.name) };
    }
  }
  if (mode && exists(lastView) && groupOfView(lastView) === g.name) return { id: lastView, start: 0 };
  return { id: categoryView(g.name, cats[mode && cats.length > 1 ? 1 : 0].name), start: 0 };
}

async function open({ title, resolve, group = '', mode = '', slide = '' }) {
  if (waiting) waiting(null);
  waiting = resolve;
  asked = mode;
  try {
    ({ groups, dir: folder } = await getJSON('/api/slide-templates'));
  } catch (e) {
    toast(t('템플릿을 읽지 못했습니다 — F5 를 누르면 다시 불러옵니다'));
    finish(null);
    return;
  }
  $('#lec-gallery-title').textContent = title;
  box().hidden = false;
  const g = groups.find((x) => x.name === group) || groups[0];
  if (!g) showView(RECENT_VIEW);
  else {
    const { id, start } = firstView(g, mode, slide);
    showView(id, Math.max(0, start));
  }
  find().focus();   // 초점은 찾기 칸에 둔다 — 한글은 조합 중이라 키로 옮길 수 없다. 빈 칸일 때의 숫자는 번호다
}

/** 한 줄에 몇 개 있는지 — 위아래 키 */
function perRow() {
  const cells = $$('.lec-tpl', list());
  const top = cells[0]?.offsetTop;
  const n = cells.findIndex((li) => li.offsetTop !== top);
  return n > 0 ? n : Math.max(1, cells.length);
}

/** PageUp·PageDown — 왼쪽 목록의 다음 줄 (묶음을 옮기면 그 묶음의 분류가 펼쳐진다) */
function nextView(dir) {
  const ids = $$('#lec-gallery-groups li').map((li) => li.dataset.g);
  showView(ids[(ids.indexOf(view) + dir + ids.length) % ids.length]);
}

function onKey(e) {
  const go = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: perRow(), ArrowUp: -perRow() }[e.key];
  if (go) {
    e.preventDefault();
    if (items.length) mark(Math.min(items.length - 1, Math.max(0, sel + go)));
  } else if (e.key === 'PageDown' || e.key === 'PageUp') {
    e.preventDefault();
    nextView(e.key === 'PageDown' ? 1 : -1);
  } else if (e.key === 'Enter') {
    e.preventDefault();
    if (items[sel]) finish(items[sel]);
  } else if (e.key === 'Escape') {
    e.preventDefault();
    e.stopPropagation();
    if (find().value) {
      find().value = '';
      search();
    } else finish(null);
  } else if (/^\d$/.test(e.key) && !find().value) {   // 번호로 고르기: 1 뒤에 2 를 치면 12 다
    e.preventDefault();
    typed = Date.now() - typedAt < 900 ? typed + e.key : e.key;
    typedAt = Date.now();
    const i = items.findIndex((x) => String(x.label) === typed);
    if (i >= 0) mark(i);
  }
}

/** 이름을 묻는다 (이 장을 템플릿으로 저장 — category 면 분류 칸도, {name, category} 로 / Lectern 문서 스타일 저장은 이름만) */
async function askName({ resolve, title = '', category = false }) {
  const dialog = $('#lec-tplname');
  const input = $('#lec-tplname-input');
  const kind = $('#lec-tplname-category');
  const done = (name) => {
    dialog.hidden = true;
    input.onkeydown = null;
    kind.onkeydown = null;
    dialog.onmousedown = null;
    resolve(category ? (name ? { name, category: kind.value.trim() } : null) : name);
  };
  input.value = '';
  kind.value = '';
  kind.hidden = !category;
  $('#lec-tplname-title').textContent = title || t('이 장을 템플릿으로 저장');
  dialog.hidden = false;
  input.focus();
  const onKeys = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      done(input.value.trim());
    } else if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      done('');
    }
  };
  input.onkeydown = onKeys;
  kind.onkeydown = onKeys;
  dialog.onmousedown = (e) => { if (e.target === dialog) done(''); };
  if (!category) return;
  try {   // 고를 수 있는 분류 — 내 템플릿의 것 먼저, 그다음 다른 묶음의 것
    const { groups: all } = await getJSON('/api/slide-templates');
    const names = [...new Set([...all.filter((g) => g.own), ...all.filter((g) => !g.own)].flatMap((g) => g.templates.map((x) => x.category)).filter(Boolean))];
    setHtml($('#lec-tplname-cats'), names.map((n) => html`<option value="${n}"></option>`));
  } catch { /* 목록이 없어도 적을 수 있다 */ }
}

export function initGallery() {
  on('pick-template', open);
  on('ask-template-name', askName);
  find().addEventListener('keydown', onKey);
  list().addEventListener('click', (e) => {
    const li = e.target.closest('.lec-tpl');
    if (li) finish(items[+li.dataset.i]);
  });
  find().addEventListener('input', search);
  $('#lec-gallery-groups').addEventListener('click', (e) => {
    const li = e.target.closest('li[data-g]');
    if (li) {
      showView(li.dataset.g);
      find().focus();
    }
  });
  box().addEventListener('mousedown', (e) => { if (e.target === box()) finish(null); });
  $('#lec-gallery-cancel').addEventListener('click', () => finish(null));
  $('#lec-gallery-folder').addEventListener('click', async () => {
    finish(null);
    try {
      await postJSON('/api/slide-templates/folder', {});   // Lectern 탭으로 — 묶음을 평소처럼 고친다
    } catch (e) {
      toast(e.message);
    }
  });
  $('#lec-gallery-ask').addEventListener('click', () => {
    const text = t("Lectern 슬라이드 템플릿을 만들어 줘. {guide} 의 '템플릿' 장을 읽고 {dir} 에 묶음 파일로 써. 원하는 모양: ", { guide: S.slidesGuide, dir: folder });
    finish(null);
    emit('term-paste', text);   // 터미널에 붙여 넣기 (D51 — Enter 는 사용자가)
  });
}
