// 되돌리기 (S8): 작업 파일에 마지막으로 한 일을 되돌리고, 되돌린 것을 다시 한다. 앞의 상태는 equion 이 이 PC 에 두고, 무엇을 되돌릴 수 있는지도
// equion 이 말한다 (객체 목록의 undo · redo · undo_why). 여기는 단추와 키, 묻기, 되돌린 뒤의 창만 — 창을 다시 그리는 일은 windows.js 가 (host).
// 이 화면에서 한 일이 아니면(터미널의 Claude 등) 먼저 묻는다. 값 격자에서는 적던 칸이 먼저이고, 파일까지 가려면 한 번 더 누른다.

import { S } from '/static/js/store.js';
import { toast } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { call, stateOf, engineInfo } from './engine.js';
import { undoKey, renamedOf } from './data.js';
import { part } from './frame.js';
import { whoName } from './cmdline.js';

let host = /** @type {any} */ (null);
let turn = Promise.resolve();   // 이어 누르면 앞의 것이 끝난 뒤 차례로
let waiting = 0;
let armed = '';        // 값 격자에서 한 번 눌러 둔 일 — 한 번 더 누르면 한다
let armedTimer = 0;
let armedAt = 0;

/** @param {{renamed: Function, done: Function, reread: Function, windows: Function, reopen: Function, open: Function}} hooks */
export function initUndo(hooks) {
  host = hooks;
}

const now = () => {
  const tab = S.tab;
  const path = tab ? stateOf(tab).active?.path || '' : '';
  return { tab, path, o: path ? stateOf(tab).outlines.get(path) : null };
};

/** 맨 위 줄의 두 단추 — 무엇을 되돌리는지는 마우스를 올리면 */
export function drawUndo() {
  const { tab, path, o } = now();
  for (const [act, item, name, key, none] of /** @type {[string, any, string, string, string][]} */ ([
    ['undo', o?.undo, t('되돌리기'), 'Ctrl+Z', o?.undo_why || t('되돌릴 일이 없습니다')],
    ['redo', o?.redo, t('되돌린 것 다시 하기'), 'Ctrl+Y', t('다시 할 일이 없습니다')],
  ])) {
    const b = part(`.st-top [data-act=${act}]`);
    b.hidden = !path || !!tab?.readonly;
    b.classList.toggle('off', !item);   // 눌러 보면 까닭이 나오게 disabled 로 두지 않는다
    b.setAttribute('aria-disabled', item ? 'false' : 'true');
    const label = item ? `${name} (${key})` : name;
    b.setAttribute('aria-label', label);
    b.title = item ? `${label}\n${item.cmd}\n${whoName(item.who)}${item.summary ? ` · ${item.summary}` : ''}` : `${name} — ${none}`;
  }
}

/**
 * 지금 창의 파일에 마지막으로 한 일을 되돌린다 (back 이 거짓이면 되돌린 것을 다시)
 * @param {boolean} [back]
 * @param {{twice?: boolean, begin?: () => void}} [how] twice: 값 격자에서 — 처음에는 무엇을 되돌릴지만 말하고, 이어서 한 번 더 눌러야 한다.
 *   begin: 파일을 바꾸러 가기 바로 전
 * @returns {Promise<boolean>} 했는지
 */
export function undoFile(back = true, { twice = false, begin = () => {} } = {}) {
  const at = now();
  let did = false;
  waiting += 1;
  turn = turn.then(async () => {
    const here = now();
    if (waiting <= 0 || here.tab !== at.tab || here.path !== at.path) return;
    did = await one(back, twice, begin);
    if (!did) waiting = 1;   // 하지 못했으면 이어 누른 것도 버린다
  }).catch(() => {}).then(() => { waiting = Math.max(0, waiting - 1); });
  return turn.then(() => did);
}

/** 하나 되돌리기. 했으면 true */
async function one(back, twice, begin) {
  const { tab, path, o } = now();
  if (!tab || !path || !o || tab.readonly || !engineInfo().ready) return false;
  const item = back ? o.undo : o.redo;
  if (!item) { toast(back ? o.undo_why || t('되돌릴 일이 없습니다') : t('다시 할 일이 없습니다')); return false; }
  const key = `${path}\n${back}\n${undoKey(item)}`;
  if (twice && armed === key && Date.now() - armedAt < 500) { armedAt = Date.now(); return false; }   // 칸을 되돌리려고 이어 누르던 키 — 읽고 나서 누른 것만 듣는다
  if (twice && armed !== key) {
    armed = key;
    armedAt = Date.now();
    clearTimeout(armedTimer);
    armedTimer = window.setTimeout(() => { armed = ''; }, 6000);
    toast(back ? t('적던 칸은 모두 되돌렸습니다. 한 번 더 누르면 파일에 한 일을 되돌립니다: {cmd}', { cmd: item.cmd }) : t('한 번 더 누르면 되돌린 일을 다시 합니다: {cmd}', { cmd: item.cmd }), '', 5000);
    return false;
  }
  armed = '';
  if (back && item.who !== 'lectern' && !window.confirm(t('이 화면에서 한 일이 아닙니다 ({who}). 되돌릴까요?\n\n{cmd}', { who: whoName(item.who), cmd: item.cmd }))) return false;
  try {
    const had = host.windows(tab, path);
    begin();
    const r = await call(tab, back ? 'undo' : 'redo', { path, revision: o.revision });
    host.renamed(tab, path, renamedOf(r));   // 이름 바꾸기를 되돌렸으면 열어 둔 창도 앞의 이름으로
    await host.done(tab, path);
    const closed = (stateOf(tab).undone ??= new Map());   // 되돌려서 닫힌 창 — 다시 하면 다시 연다
    const at = `${path}\n${undoKey(item)}`;
    if (back) {
      const left = new Set(host.windows(tab, path).map((x) => x.id));
      closed.set(at, had.filter((x) => !left.has(x.id)));
      if (tab === S.tab && stateOf(tab).active?.path !== path) await host.open(tab, path);   // 마지막 창까지 닫혔으면 파일의 창 — 다시 할 단추가 남게
    } else {
      for (const x of (closed.get(at) || []).sort((a, b) => Number(a.active) - Number(b.active))) await host.reopen(tab, path, x);   // 보던 창을 맨 나중에
      closed.delete(at);
    }
    toast(back ? t('되돌렸습니다: {cmd} — Ctrl+Y 로 다시 합니다', { cmd: item.cmd }) : t('다시 했습니다: {cmd}', { cmd: item.cmd }), '', 3500);
    return true;
  } catch (e) {
    const err = /** @type {any} */ (e);
    if (err.kind === 'conflict') await host.reread(tab, path).catch(() => {});
    toast(err.message || String(e), 'error');
    return false;
  }
}
