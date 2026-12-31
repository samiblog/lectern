// 분석 공간의 진입 (S1·S2) — 코어의 ext.js 가 부른다: register() 는 다른 모듈의 init 전에, init() 은 화면이 이어진 뒤에.
// 공간 하나(spaces.js) · 설명서의 장(help.js) · 단축키 · F6 의 자리 · .equion 파일을 여는 법을 코어의 자리에 꽂는다.

import './strings.js';
import { setHtml, raw } from '/static/js/html.js';
import { S, on } from '/static/js/store.js';
import { addKeys, addStop, addOpener, addUnsaved } from '/static/js/ext.js';
import { addSpace, showSpace, spaceShown, spaceOver } from '/static/js/spaces.js';
import { addShortcuts, addChapter } from '/static/js/help.js';
import { solo } from '/static/js/solo.js';
import { aiName } from '/static/js/aitool.js';
import { toast } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { engineInfo, loadStatus, stateOf } from './engine.js';
import { frame, part, buildFrame, applyLayout, toggleFiles, filesShown, save } from './frame.js';
import { initFiles, drawFiles, refreshList, refreshSoon, focusFiles, focusFilter } from './files.js';
import { initWindows, openWin, openStart, openDocs, askAi, restoreWins, showActive, activate, closeWin, activeWin, stepWin, nthWin, nthView, focusWin, unsavedWins, restyle, dropTabs } from './windows.js';
import { flipTiles } from './tiles.js';
import { gridKey } from './grid.js';
import { undoFile } from './undo.js';
import { initOutput, drawOutput } from './output.js';
import { focusLine, hasLine } from './cmdline.js';
import { initSources, checkAll } from './source.js';
import { chapter } from './manual.js';

/** 분석 공간의 아이콘 — 코어의 아이콘(index.html)과 같은 결 */
const ICONS = `<svg style="display:none" aria-hidden="true">
  <symbol id="i-series" viewBox="0 0 20 20"><path d="M3 3.5v13h14"/><path d="m5.5 12.5 3-4 3 2.5 4.5-6"/></symbol>
  <symbol id="i-group" viewBox="0 0 20 20"><path d="m10 3 7 3.5-7 3.5-7-3.5z"/><path d="m3 10 7 3.5 7-3.5M3 13.5 10 17l7-3.5"/></symbol>
  <symbol id="i-scenario" viewBox="0 0 20 20"><path d="M3 10h4.5c3 0 3-5 6-5H17M7.5 10c3 0 3 5 6 5H17"/><path d="m15 3 2 2-2 2M15 13l2 2-2 2"/></symbol>
  <symbol id="i-cal" viewBox="0 0 20 20"><rect x="2.5" y="4" width="15" height="13" rx="1.8"/><path d="M2.5 8h15M6.5 2.5v3M13.5 2.5v3"/><path d="M6 11h1.5M9.3 11h1.5M12.6 11h1.5M6 14h1.5M9.3 14h1.5"/></symbol>
  <symbol id="i-tiles" viewBox="0 0 20 20"><rect x="3" y="3.5" width="14" height="13" rx="1.6"/><path d="M10 3.5v13M10 10h7"/></symbol>
  <symbol id="i-undo" viewBox="0 0 20 20"><path d="M7 4 3.5 7.5 7 11"/><path d="M3.5 7.5H12a4.5 4.5 0 0 1 0 9H7.5"/></symbol>
  <symbol id="i-redo" viewBox="0 0 20 20"><path d="m13 4 3.5 3.5L13 11"/><path d="M16.5 7.5H8a4.5 4.5 0 0 0 0 9h4.5"/></symbol>
</svg>`;

const KEYS = () => [
  [t('작업 공간'), [
    ['F9', t('보고서 공간 ↔ 분석 공간 (나란히 볼 때는 초점만 옮긴다)')],
    ['Shift+F9', t('나란히 보기 — 왼쪽 보고서, 오른쪽 분석')],
    ['F6 / Shift+F6', t('작업 파일 → 객체 창 → 출력 기록 → 명령 줄 → 터미널로 / 거꾸로')],
    ['Ctrl+B', t('분석 공간에서 — 작업 파일 창 펼치고 접기')],
  ], 'analysis'],
  [t('작업 파일 창'), [
    ['↑ / ↓', t('옮겨 가며 고르기 — 멈추면 미리 보입니다 (Shift 와 함께면 사이 모두, Ctrl 과 함께면 고른 것을 둔 채 자리만)')],
    ['→ / ←', t('펼치기 / 접기')],
    [t('Enter / 두 번 누르기'), t('고른 것을 남는 창으로 열기 — 여럿이면 함께 보는 창 하나')],
    [t('Space / Ctrl+누르기'), t('하나씩 더하고 빼기 (Shift+누르기는 사이 모두)')],
    ['Ctrl+Enter', t('지금 창 옆에 열기 — 하나만 보이면 좌우로 나눕니다')],
    ['Shift+F10', t('고른 것으로 할 일 — 오른쪽 메뉴')],
    ['Ctrl+F', t('파일·객체 거르기')],
    ['Ctrl+N', t('새 작업 파일')],
  ], 'analysis'],
  [t('객체 창'), [
    ['1~9', t('그 순번의 보기 (단추 앞의 숫자)')],
    ['Ctrl+Tab / Ctrl+Shift+Tab', t('다음 / 이전 창')],
    ['Alt+1~9', t('그 순번의 창 (9 는 마지막)')],
    ['Ctrl+W', t('창 닫기')],
    ['Ctrl+\\', t('창 나란히 놓기 ↔ 하나만')],
    ['Esc', t('열어 둔 폼 닫기 (폼 안에서)')],
    ['Ctrl+Z / Ctrl+Y', t('작업 파일에 마지막으로 한 일 되돌리기 / 다시 하기')],
  ], 'analysis'],
  [t('값 격자'), [
    [t('Enter / F2 / 두 번 누르기'), t('칸의 값 고치기 — 수를 바로 치면 새로 적기')],
    [t('치는 동안 Enter · Tab · ↑ · ↓'), t('적고 다음 칸으로 (Esc 는 그만두기)')],
    ['Delete', t('고른 칸 비우기 (결측으로)')],
    ['Ctrl+C / Ctrl+X / Ctrl+V', t('고른 칸 복사 · 잘라내기 · 붙여 넣기 — 엑셀의 칸 범위 그대로')],
    ['Ctrl+D', t('고른 범위를 앞의 값으로 채우기 — 간격·증가율로 잇는 것은 우클릭, 오른쪽 아래 점을 끌어도')],
    ['Ctrl+Z / Ctrl+Y', t('저장하기 전의 고친 것 되돌리기 / 다시 하기')],
    ['Ctrl+S', t('고친 칸을 한 번에 파일에 저장')],
    ['Ctrl+G', t('기간으로 가기')],
    [t('Shift+화살표 / Ctrl+A'), t('여러 칸 고르기 / 모두 고르기 — 아래에 평균과 합계')],
    [t('Ctrl+화살표 / Home / End / PgUp / PgDn'), t('끝으로 / 줄의 처음 / 줄의 끝 / 한 화면씩')],
  ], 'analysis'],
  [t('명령 줄'), [
    ['/', t('분석 공간 어디서나 명령 줄로')],
    ['Enter', t('친 줄 하기 — 제안 목록에서 고른 것이 있으면 그것 받기')],
    ['Tab / →', t('흐린 글자 받기 (→ 는 줄 끝에서, 흐린 글자가 없으면 Tab 은 첫 제안)')],
    ['↑ / ↓', t('앞에 친 줄 / 다음 줄 — 제안 목록이 떠 있으면 그 안에서 고르기')],
    ['Ctrl+Space', t('제안 목록 열기 (빈 줄이면 앞서 한 줄)')],
    ['Ctrl+R', t('기록 창 — 앞서 친 줄과 이 파일의 한 일')],
    ['F1', t('치던 명령의 설명서 (명령 줄에서)')],
    ['Esc', t('제안 목록·기록 창 닫기, 없으면 줄 비우기')],
  ], 'analysis'],
];

export function register() {
  addShortcuts(KEYS(), ['analysis', t('분석')]);
  addChapter(chapter());
  addOpener('.equion', (path) => {
    if (solo) { toast(t('작업 파일은 메인 창의 분석 공간에서 엽니다')); return; }
    showSpace('ext', { focus: false });
    openWin(S.tab, path);
  });
}

const typing = (e) => !!e.target.closest?.('input, textarea, select, [contenteditable]:not([contenteditable="false"])');
const popped = () => !!document.querySelector('.overlay:not([hidden]), #lec-menu:not([hidden]), #lec-help:not([hidden])');

/** 분석 공간의 키 — 분석 공간이 덮고 있거나 초점이 그 안일 때만. 다뤘으면 true */
function onKey(e) {
  if (!spaceShown() || e.isComposing || popped()) return false;
  const inside = frame().contains(e.target);
  if (!inside && !(spaceOver() && !e.target.closest?.('#lec-term'))) return false;
  if (gridKey(activeWin(), e)) return true;   // 값 격자 안의 키 — 숫자는 보기 고르기가 아니라 칸에 적는 것
  const mod = e.ctrlKey || e.metaKey;
  if (mod && !e.altKey) {
    if ((e.code === 'KeyZ' || (e.code === 'KeyY' && !e.shiftKey)) && !typing(e)) {   // 파일에 한 일 (S8) — 누르고 있어도 한 번만
      if (!e.repeat) undoFile(e.code === 'KeyZ' && !e.shiftKey);
      return true;
    }
    if (e.key === 'Tab' || e.key === 'PageDown' || e.key === 'PageUp') { stepWin(e.key === 'PageUp' || (e.key === 'Tab' && e.shiftKey) ? -1 : 1); return true; }
    if (e.shiftKey) return false;
    if (e.code === 'KeyW' || e.key === 'F4') { if (activeWin()) closeWin(activeWin()); return true; }
    if (e.code === 'KeyF') { focusFilter(); return true; }
    if (e.code === 'KeyB') { toggleFiles(); return true; }
    if (e.code === 'Backslash') { flipTiles(); return true; }
    if (e.code === 'KeyN') { openStart(); return true; }
    return false;
  }
  if (e.altKey && !mod && !e.shiftKey && /^Digit[1-9]$/.test(e.code)) { nthWin(Number(e.code.slice(5))); return true; }
  if (e.altKey || mod || e.shiftKey || typing(e)) return false;
  if (e.code === 'Slash' || e.key === '/') return focusLine();
  if (/^(Digit|Numpad)[1-9]$/.test(e.code) && !e.target.closest?.('.st-files')) return nthView(Number(e.code.at(-1)));
  return false;
}

/** 공간이 보이면 — 처음이면 지난번의 창을 되살리고, 아무것도 없으면 새 작업 파일 화면 */
function enter() {
  if (!frame()) return;
  applyLayout();
  const tab = S.tab;
  if (!tab || !spaceShown(tab)) return;
  const st = stateOf(tab);
  const first = !st.restored;
  if (first) restoreWins(tab);
  drawFiles();
  if (first && !st.wins.length && engineInfo().ready) openStart({ focus: false });
  else if (st.active) activate(tab, st.active, { focus: false });
  else showActive();
  if (first || !st.files) refreshList(tab);
}

function focusSpace() {
  const w = activeWin();
  if (w) focusWin(w);
  else focusFiles();
}

export async function init() {
  const box = addSpace({
    name: t('분석'), icon: 'i-series', tip: t('분석 공간 — 작업 파일(.equion)의 시리즈·식·모형으로 추정하고 풀기 (F9)'), focus: focusSpace, side: () => toggleFiles(),
    width: () => (S.tab ? stateOf(S.tab).layout.width : null),
    saveWidth: (w) => { if (S.tab) { stateOf(S.tab).layout.width = w; save(); } },
  });
  initSources();
  if (!box) { loadStatus().then(checkAll); return; }   // 독립창 — 공간은 메인 창에만
  const icons = document.createElement('div');
  setHtml(icons, raw(ICONS));
  document.body.prepend(icons);
  buildFrame(box);
  initFiles();
  initWindows();
  initOutput();
  box.addEventListener('click', (e) => {
    const act = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.st-top [data-act], .st-files-head [data-act], .st-strip'))?.dataset.act;
    if (act === 'new') openStart();
    else if (act === 'files') toggleFiles();
    else if (act === 'undo') undoFile();
    else if (act === 'redo') undoFile(false);
    else if (act === 'docs') openDocs();
    else if (act === 'ai') askAi();
  });
  addKeys(onKey);
  addUnsaved(unsavedWins);
  addStop({ el: () => part('.st-files'), shown: () => spaceShown() && filesShown(), go: focusFiles });
  addStop({ el: () => part('.st-windows'), shown: () => spaceShown() && !!activeWin(), go: () => focusWin(activeWin()) });
  addStop({ el: () => part('.st-output'), shown: () => spaceShown() && !!part('.st-log') && !part('.st-output').hidden && !frame().classList.contains('st-output-off'), go: () => part('.st-log').focus({ preventScroll: true }) });
  addStop({ el: () => part('.st-dock'), shown: () => spaceShown() && hasLine(), go: focusLine });
  on('space-shown', enter);
  on('space', () => save());
  on('tabs', dropTabs);
  on('touched', (tab) => { if (tab?.studio?.files) refreshSoon(); });
  on('others', (tab) => { if (tab?.studio?.files) refreshSoon(); });
  on('refresh-view', (pane) => { if (!pane) restyle(); });
  on('ai-tool', () => { part('.st-ai').textContent = t('{ai} 에게 맡기기', { ai: aiName() }); });
  await loadStatus();
  drawOutput();
  checkAll();
}
