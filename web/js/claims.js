// 근거 층 (D237): 주장-근거 표(머리행에 주장·근거 열 — lectern/claims.py)의 줄마다 근거 상태. VISION 6 합성 '주장마다 근거가 있는가'.
//
// - 주장 칸 끝에 작은 표시(.lec-claim — 글자 없이 CSS 로만 그려 표 복사·선택에 섞이지 않는다): 근거 없음·없는 근거·링크 없는 근거·나중에 바뀐 근거·근거 있음(확인한 근거면 ✓ — D236).
// - 상태줄 '근거 m/n' (#lec-st-claims): 주장 n 가운데 근거가 있는 m. 누르면 상태마다 주장 목록 — 고르면 그 줄로, 근거를 열고, 다시 볼 주장 목록을 터미널에.
// - 읽기만 한다 (GET /api/claims — 표가 든 문서에서만 묻는다). 결과물에서는 걷는다 (mdhtml.js 의 DROP, print.css).

import { S, on, emit } from './store.js';
import { getJSON } from './api.js';
import { showMenu } from './ui.js';
import { $, $$, copyText, toast } from './util.js';
import { t } from './i18n.js';
import { followLine } from './spotlight.js';

/** 주장 열·근거 열이 함께 있는 머리행이 있을 것 같은 문서 — 서버에 묻기 전에 원문으로 어림 (claims.py 의 낱말과 같게) */
const CLAIM = /주장|claim/i;   // i18n-ok (원문의 낱말)
const EVIDENCE = /근거|출처|evidence|source/i;   // i18n-ok
export const hasClaimTable = (lines) => lines.some((l, i) => l.includes('|') && CLAIM.test(l) && EVIDENCE.test(l) && /^\s*\|?\s*:?-{1,}/.test(lines[i + 1] || ''));

/** 나쁜 것부터 — 목록의 차례 */
const ORDER = ['none', 'missing', 'text', 'newer', 'ok'];
const STATE = () => ({
  none: t('근거 없음'),
  missing: t('없는 근거'),
  text: t('링크 없는 근거'),
  newer: t('근거가 나중에 바뀜'),
  ok: t('근거 있음'),
});
const KIND = () => ({ fact: t('사실'), interp: t('해석'), assume: t('가정') });

const docView = (pane) => !!pane?.view && pane.view.classList.contains('md-body') && !pane.view.classList.contains('code-view') && !!pane.view.dataset.docPath;

/** 줄의 근거를 확인(D236)했는가 — 링크한 md 문서가 모두 확인함이면 */
const confirmed = (row) => row.state === 'ok' && row.links.some((l) => l.path) && row.links.filter((l) => l.path && /\.md$/i.test(l.path)).every((l) => l.checked === 'ok')
  && row.links.some((l) => l.checked === 'ok');

function tipOf(row) {
  const s = STATE()[row.state];
  const kind = row.kind ? `${KIND()[row.kind]} · ` : '';
  const links = row.links.map((l) => `· ${l.path || l.text}${l.checked === 'ok' ? ` (${t('확인함')})` : ''}`);
  return [`${kind}${s}${confirmed(row) ? ` · ${t('확인한 근거')}` : ''}`, ...links].join('\n');
}

function clear(pane) {
  for (const el of $$('.lec-claim', pane.view)) el.remove();
}

/** 칸의 표에 표시를 단다 */
function paint(pane) {
  clear(pane);
  const r = pane.claims;
  if (!r || r.path !== pane.view.dataset.docPath) return;
  for (const tb of r.tables) {
    const table = pane.view.querySelector(`table[data-lines^="${tb.line}-"]`);
    if (!table) continue;
    for (const row of tb.rows) {
      const tr = table.querySelector(`tr[data-lines^="${row.line}-"]`);
      const cell = tr?.children[tb.claim];
      if (!cell) continue;
      const mark = document.createElement('span');
      mark.className = `lec-claim cl-${row.state}${confirmed(row) ? ' cl-checked' : ''}`;
      mark.dataset.line = String(row.line);
      mark.title = tipOf(row);
      mark.setAttribute('contenteditable', 'false');
      cell.append(mark);
    }
  }
}

/** 문서를 그린 뒤 — 표가 있으면 서버에 묻는다. 그사이 다시 그렸으면 앞의 것은 버린다 */
async function check(pane) {
  if (!docView(pane)) return;
  const gen = (pane.claimGen = (pane.claimGen || 0) + 1);
  const path = pane.view.dataset.docPath;
  if (!pane.source?.lines || pane.source.path !== path || !hasClaimTable(pane.source.lines)) {
    pane.claims = null;
    if (pane === S.pane) renderStatus();
    return;
  }
  let r;
  try {
    r = await getJSON(`/api/claims?p=${encodeURIComponent(pane.tab.id)}&path=${encodeURIComponent(path)}`);
  } catch {
    return;
  }
  if (gen !== pane.claimGen || pane.view.dataset.docPath !== path) return;
  pane.claims = r.tables?.length ? r : null;
  paint(pane);
  if (pane === S.pane) renderStatus();
}

/** 칸의 주장 줄들 */
const rowsOf = (pane) => (pane?.claims && pane.claims.path === pane.view?.dataset.docPath ? pane.claims.tables.flatMap((tb) => tb.rows) : []);

function renderStatus() {
  const btn = $('#lec-st-claims');
  if (!btn) return;
  const rows = docView(S.pane) ? rowsOf(S.pane) : [];
  btn.hidden = !rows.length;
  if (!rows.length) return;
  const good = rows.filter((r) => r.state === 'ok' || r.state === 'newer').length;
  btn.classList.toggle('warn', rows.some((r) => r.state !== 'ok'));
  btn.querySelector('span').textContent = t('근거 {m}/{n}', { m: good, n: rows.length });
  btn.title = t('주장-근거 표 — 주장 {n} 가운데 따라갈 근거가 있는 것 {m}. 누르면 목록', { n: rows.length, m: good });
}

/** 다시 볼 주장 — 터미널에 넣을 글 */
function listText(path, rows) {
  const bad = rows.filter((r) => r.state !== 'ok');
  return [t('{path} 의 주장-근거 표에서 근거를 다시 볼 주장이다. 근거를 찾아 표의 근거 칸에 링크로 달거나, 근거가 없으면 주장을 고치거나 (출처 필요) 로 남겨 줘. 근거가 바뀐 것은 주장이 아직 맞는지 봐 줘.', { path }),
    ...bad.map((r) => `@${path} ${t('{a}행', { a: r.line })} 「${r.claim}」 — ${STATE()[r.state]}`)].join('\n');
}

function statusMenu() {
  const pane = S.pane;
  const rows = rowsOf(pane);
  if (!rows.length) return;
  const path = pane.view.dataset.docPath;
  const names = STATE();
  /** @type {MenuItem[]} */
  const items = [];
  for (const s of ORDER) {
    const part = rows.filter((r) => r.state === s);
    if (!part.length) continue;
    if (items.length) items.push('-');
    items.push({ header: `${names[s]} ${part.length}` });
    for (const r of part.slice(0, 30)) {
      items.push({ label: `${confirmed(r) ? '✓ ' : ''}${r.claim || '…'}`, hint: [r.kind ? KIND()[r.kind] : '', t('{a}행', { a: r.line })].filter(Boolean).join(' · '), tip: tipOf(r),
        action: () => followLine(r.line) });
    }
  }
  if (rows.some((r) => r.state !== 'ok')) {
    const text = listText(path, rows);
    items.push('-', { label: t('다시 볼 주장을 터미널에 붙여 넣기'), tip: t('근거가 없거나 없는 근거·링크 없는 근거·바뀐 근거의 주장 — 터미널에 (Enter 는 누르지 않음)'), action: () => emit('term-paste', text) },
      { label: t('목록 복사'), action: () => copyText(text).then(() => toast(t('복사했습니다'))) });
  }
  const r = $('#lec-st-claims').getBoundingClientRect();
  showMenu(r.left, r.top, items);
}

/** 표시를 누르면 그 줄의 근거 — 열기 */
function onMarkClick(e) {
  const mark = /** @type {HTMLElement} */ (e.target).closest?.('.lec-claim');
  if (!mark) return;
  const pane = S.pane;
  const row = rowsOf(pane).find((r) => r.line === Number(mark.dataset.line));
  if (!row) return;
  e.preventDefault();
  e.stopPropagation();
  /** @type {MenuItem[]} */
  const items = [{ header: tipOf(row).split('\n')[0] }];
  for (const l of row.links) {
    if (l.path && l.exists && !l.outside) items.push({ label: l.text && l.text !== l.path ? `${l.text} — ${l.path}` : l.path, hint: l.checked === 'ok' ? t('확인함') : '', action: () => emit('open', { type: l.dir ? 'overview' : 'doc', path: l.path }) });
    else items.push({ header: l.web ? `${l.text} (${t('인터넷 주소')})` : `${l.text} — ${t('없음')}` });
  }
  if (items.length === 1) items.push({ header: names(row) });
  const b = mark.getBoundingClientRect();
  showMenu(b.left, b.bottom + 2, items);
}
const names = (row) => (row.state === 'none' ? t('근거 칸이 비었습니다') : row.state === 'text' ? t('근거가 글로만 적혀 있어 따라갈 수 없습니다') : '');

export function initClaims() {
  on('rendered', (pane) => check(pane));
  on('view', renderStatus);
  on('pane', renderStatus);
  on('checked', () => { for (const tab of S.tabs) for (const p of tab.panes || []) if (p.claims) check(p); });   // 확인한 근거 (D236)
  on('touched', (tab) => { for (const p of tab?.panes || []) if (p.claims) check(p); });   // 근거 파일(자료)이 바뀌면
  on('tree', () => { for (const p of S.tab?.panes || []) if (p.claims) check(p); });   // 근거 문서가 생기거나 바뀌면
  $('#lec-st-claims')?.addEventListener('click', statusMenu);
  document.getElementById('lec-panes')?.addEventListener('click', onMarkClick, true);
}
