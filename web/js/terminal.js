// 오른쪽 터미널 (D38): 프로젝트 탭마다 셸(기본 Windows PowerShell 5.1)을 그 프로젝트 폴더에서 띄워 보인다.
// 화면은 xterm.js (web/vendor/xterm — 처음 열 때 불러온다), 셸은 서버의 Windows 의사 콘솔 (lectern/terminal.py·conpty.py).
// 키 입력은 POST /api/term/input, 출력은 모든 셸을 긴 폴링 하나로 POST /api/term/read (readAll). 터미널 API 는 페이지에 실린
// 실행마다 새 비밀값(meta lec-term → X-Term 헤더)을 함께 보낸다.
//
// - 한 프로젝트에 터미널을 MAX_TERMS 개까지 (D69 — 하나는 Claude Code, 다른 것은 다른 일에). 머리줄의 터미널 탭
//   [1 PowerShell][2 PowerShell][+] 로 고르고 더하고 × 로 그 셸을 끝낸다 (하나뿐이어도). 탭마다 tab.terms(번호 차례)와 고른 것 tab.term.
//   서버는 번호(n — 0 부터)마다 셸 하나 (POST /api/term/open 의 n). 화면을 다시 불러오면 돌고 있는 셸들을 되살린다 (GET /api/term/list).
// - 사용자가 버튼·Ctrl+` 로 열 때만 시작한다 (앱을 켤 때마다 닫힌 채). 셸로 명령을 보내는 길은 사용자의 키 입력뿐이다 —
//   예외는 사용자가 우클릭 메뉴에서 고른 '터미널에 붙여 넣기'(D51)이고, 이것도 Ctrl+V 와 같은 길로 Enter 없이 넣는다 (pasteToTerminal).
// - 패널을 감춰도(머리줄 오른쪽 ×·Ctrl+`) 셸은 그대로 돈다. 탭을 닫으면 끝난다 — 셸에서 띄운 프로그램이 돌고 있으면 먼저 묻는다 (tabs.js).
//   다른 탭을 고르면 그 탭의 셸로 바뀐다 (패널이 열려 있으면 그 탭의 셸을 띄운다).
// - 오른쪽에 두고 터미널이 둘 이상이면 위아래로 쌓는다 (D137 — 1번이 맨 아래, 번호가 클수록 위). 칸마다 머리줄(번호·이름·×),
//   칸 사이 경계를 끌어 높이를 바꾸고(tab.termWeights — 메모리에만, 더하거나 닫으면 균등), 두 번 누르면 균등. 문서 아래에 두면 탭.
//   화면은 터미널마다 칸(term.pane > .term-pane-body > term.box)이고, 터미널 모음이 빌려 간 상자는 돌려줄 때 그 칸으로 간다.
// - 보내기: 최근에 쓴 터미널(탭의 고른 터미널 tab.term — 누르거나 초점이 간 것, 고른 것, 마지막으로 보낸 것)이 기본이고 (D194 —
//   Shift+→·▣ 터미널·요청 글 모두), Shift+숫자·메뉴의 숫자+누르기는 그 번호의 터미널로 (D137 — pasteToTerminal 의 n).
// - 자리는 오른쪽 또는 문서 아래 (D52 — 설정 terminal_position: auto 면 창이 세로로 길 때 아래). 오른쪽이면 목차 자리를 쓰므로
//   목차를 감춘다 (목차 버튼으로 함께 볼 수 있다 — toc.js). 아래면 #lec-main 이 격자가 되어 문서·목차 아래에 전체 폭으로 놓인다.
// - 색은 문서 스타일을 따른다 (아래 '색'). 설정 창에서 끄면 늘 어둡게.
// - 터미널 모음(gather.js)은 탭마다 고른 터미널의 화면(tab.term.box)을 이 패널에서 모음 칸으로 옮겨 보이고, 닫으면 되돌린다
//   (returnTerminals). 모으는 동안(gathered) 이 패널은 화면을 옮기거나 감추지 않는다. 셸이 생기거나 끝나면 'terms' 이벤트.
// - 셸에서 띄운 프로그램이 시작하다 멈추면(보안 프로그램이 프로세스 생성을 막음 — D58) 머리줄 아래 띠로 알리고 다시 시작을 권한다
//   (term.stuck — 아래 '시작하다 멈춘 프로그램'). 멈춤이 바뀌어도 'terms' 이벤트.
// - 보기만 하는 프로젝트(tab.readonly — D71: Lectern 프로그램 폴더 안, 설치된 예제 등)는 셸을 띄우지 않고 패널에 안내만 보인다
//   (#lec-term-locked). 서버의 /api/term/open 도 403.
// - 터미널 안에서는 앱 단축키를 쓰지 않는다 (main.js — Ctrl+` 만 예외). Ctrl+C 는 고른 글이 있으면 복사, 없으면 셸로(중단).
//   Ctrl+V 는 붙여 넣기. 우클릭은 Windows 콘솔처럼 고른 글이 있으면 복사, 없으면 붙여 넣기.

import { S, on, emit } from './store.js';
import { getJSON, postJSON, saveConfig, revealInExplorer, remoteMode } from './api.js';
import { solo } from './solo.js';
import { updateTocVisibility } from './toc.js';
import { html, setHtml } from './html.js';
import { $, toast, copyText, blockedReadOnly } from './util.js';
import { t } from './i18n.js';
import { isSpaceKey } from './spaces.js';
import { aiResume } from './aitool.js';

const TERM_HEADER = { 'X-Term': document.querySelector('meta[name="lec-term"]')?.content || '' };
export const MAX_TERMS = 5;   // 프로젝트마다 터미널 수 (서버 terminal.MAX_SLOTS — D69)
const MIN_WIDTH = 280;
const DOC_MIN = 360;   // 본문에 남길 폭
const MIN_HEIGHT = 120;      // 아래 터미널의 높이 (D52)
const MIN_PANE = 72;         // 쌓은 터미널 칸 하나의 높이 (D137 — 머리줄과 서너 줄)
const DOC_MIN_HEIGHT = 160;  // 아래 터미널 위에 문서를 남길 높이
const SEND_CHUNK = 16384;
const root = document.documentElement;

// ---- 색 (문서 스타일을 따른다 — 설정 terminal_follow_style, 끄면 늘 DARK) ----------------------
// 바탕·글자·커서·선택 색은 지금 스타일의 CSS 변수(코드 블록 바탕 --md-code-bg, 글자 --md-fg, 링크 --md-link)에서,
// ANSI 16색은 이름이 같은 터미널 색표가 있는 스타일은 그것을, 나머지는 밝은/어두운 기본 색표를 쓴다.
// 셸·프로그램은 어두운 바탕을 가정하고 흰 글자 등을 쓰므로(PSReadLine 의 숫자 등), 글자와 그 칸 바탕의 대비가
// MIN_CONTRAST 보다 낮으면 xterm 이 글자 색을 진하게·옅게 고친다 (minimumContrastRatio — 밝은 바탕에서도 다 읽히게).
const MIN_CONTRAST = 4.5;
const ANSI = ['black', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan', 'white',
  'brightBlack', 'brightRed', 'brightGreen', 'brightYellow', 'brightBlue', 'brightMagenta', 'brightCyan', 'brightWhite'];
const ansi = (...colors) => Object.fromEntries(ANSI.map((name, i) => [name, colors[i]]));
const PALETTES = {
  // Windows Terminal 의 Campbell (파랑만 밝게)
  dark: ansi('#0c0c0c', '#c50f1f', '#13a10e', '#c19c00', '#3b78ff', '#a23fb0', '#3a96dd', '#cccccc',
    '#767676', '#e74856', '#16c60c', '#f9f1a5', '#5f9bff', '#c75fd6', '#61d6d6', '#f2f2f2'),
  // 밝은 바탕용: 흰색(white·brightWhite)은 프로그램이 '또렷한 글자'로 쓰므로 어두운 회색·검정으로
  light: ansi('#24292f', '#c4262e', '#116329', '#8a5a00', '#0b62c4', '#8250df', '#1b7c83', '#57606a',
    '#6e7781', '#a40e26', '#1a7f37', '#9a6700', '#0550ae', '#6639ba', '#136061', '#1f2328'),
  solarized: ansi('#073642', '#dc322f', '#859900', '#b58900', '#268bd2', '#d33682', '#2aa198', '#eee8d5',
    '#002b36', '#cb4b16', '#586e75', '#657b83', '#839496', '#6c71c4', '#93a1a1', '#fdf6e3'),
  'gruvbox-light': ansi('#fbf1c7', '#cc241d', '#98971a', '#d79921', '#458588', '#b16286', '#689d6a', '#7c6f64',
    '#928374', '#9d0006', '#79740e', '#b57614', '#076678', '#8f3f71', '#427b58', '#3c3836'),
  nord: ansi('#3b4252', '#bf616a', '#a3be8c', '#ebcb8b', '#81a1c1', '#b48ead', '#88c0d0', '#e5e9f0',
    '#4c566a', '#bf616a', '#a3be8c', '#ebcb8b', '#81a1c1', '#b48ead', '#8fbcbb', '#eceff4'),
  dracula: ansi('#21222c', '#ff5555', '#50fa7b', '#f1fa8c', '#bd93f9', '#ff79c6', '#8be9fd', '#f8f8f2',
    '#6272a4', '#ff6e6e', '#69ff94', '#ffffa5', '#d6acff', '#ff92df', '#a4ffff', '#ffffff'),
  'one-dark': ansi('#282c34', '#e06c75', '#98c379', '#e5c07b', '#61afef', '#c678dd', '#56b6c2', '#dcdfe4',
    '#5a6374', '#e06c75', '#98c379', '#e5c07b', '#61afef', '#c678dd', '#56b6c2', '#dcdfe4'),
  github: ansi('#24292f', '#cf222e', '#116329', '#4d2d00', '#0969da', '#8250df', '#1b7c83', '#6e7781',
    '#57606a', '#a40e26', '#1a7f37', '#633c01', '#218bff', '#a475f9', '#3192aa', '#8c959f'),
  'github-dark': ansi('#484f58', '#ff7b72', '#3fb950', '#d29922', '#58a6ff', '#bc8cff', '#39c5cf', '#b1bac4',
    '#6e7681', '#ffa198', '#56d364', '#e3b341', '#79c0ff', '#d2a8ff', '#56d4dd', '#ffffff'),
};
// 스타일 id → 색표 (없으면 밝기에 따라 light / dark). 새 스타일은 따로 적지 않아도 된다
const PALETTE_OF = { 'solarized-light': 'solarized', 'solarized-dark': 'solarized' };

// 늘 어둡게: 스타일과 상관없이 (설정 terminal_follow_style 끔)
const DARK = {
  background: '#1e1f22', foreground: '#cccccc', cursor: '#e6e6e6', cursorAccent: '#1e1f22',
  selectionBackground: '#3a5f8f', selectionInactiveBackground: '#33414f', ...PALETTES.dark,
};

/** '#rgb'·'#rrggbb' 를 투명도를 준 rgba() 로 (그 밖의 형식이면 그대로) */
function withAlpha(color, alpha) {
  let hex = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(color)?.[1];
  if (!hex) return color;
  if (hex.length === 3) hex = [...hex].map((c) => c + c).join('');
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

/** 지금 터미널 색 {theme(xterm), dark}. 스타일 파일(--md-*)이 적용된 뒤에 부른다 */
function currentColors() {
  if (S.config.terminal_follow_style === false) return { theme: DARK, dark: true };
  const dark = root.dataset.ui === 'dark';
  const css = getComputedStyle(root);
  const v = (name, fallback) => css.getPropertyValue(name).trim() || fallback;
  const background = v('--md-code-bg', DARK.background);
  const foreground = v('--md-fg', DARK.foreground);
  const accent = v('--md-link', foreground);
  const palette = PALETTES[PALETTE_OF[root.dataset.theme] || root.dataset.theme] || PALETTES[dark ? 'dark' : 'light'];
  return {
    dark,
    theme: {
      background, foreground, cursor: accent, cursorAccent: background,
      selectionBackground: withAlpha(accent, dark ? 0.4 : 0.25), selectionInactiveBackground: withAlpha(accent, dark ? 0.25 : 0.14),
      ...palette,
    },
  };
}

/** 패널·모음 칸과 열린 모든 터미널에 지금 색을 입힌다 (스타일을 바꾸거나 설정을 바꿀 때) */
function applyColors() {
  const { theme, dark } = currentColors();
  root.style.setProperty('--term-bg', theme.background);   // 터미널 둘레 여백도 같은 바탕 (app.css — 패널과 모음 칸)
  root.style.setProperty('--term-fg', theme.foreground);   // 입력창의 글자 (D239)
  root.classList.toggle('term-light', !dark);              // 스크롤바 색 (color-scheme)
  for (const tab of S.tabs) for (const term of termsOf(tab)) term.xterm.options.theme = theme;
  return theme;
}
// PC 에 있는 글꼴만 (D26): 고정폭 영문 → 한글 고정폭 → 맑은 고딕
const FONT = '"Cascadia Mono", "Cascadia Code", Consolas, D2Coding, "NanumGothicCoding", "Malgun Gothic", monospace';
/** 글자 크기(px)의 범위와 기본 — 설정 terminal_font_size (D130, 설정 창. config.py 의 TERM_FONT 와 같게) */
const TERM_FONT = { min: 10, max: 24, base: 14 };
const termFontSize =(value = S.config.terminal_font_size) => (Number.isInteger(value) && value >= TERM_FONT.min && value <= TERM_FONT.max ? value : TERM_FONT.base);

/** 열린 모든 터미널(패널·모음)에 지금 글자 크기를 입히고 칸에 다시 맞춘다 — 셸에는 새 줄·칸 수가 간다 (onResize) */
function applyFont() {
  const size = termFontSize();
  root.style.setProperty('--term-font', `${size}px`);   // 입력창도 같은 크기 (D239)
  for (const tab of S.tabs) {
    for (const term of termsOf(tab)) {
      if (term.xterm.options.fontSize === size) continue;
      term.xterm.options.fontSize = size;
      fitNow(term);
    }
  }
}

let open = false;
export const terminalOpen = () => open;
/** 터미널 모음(gather.js)이 화면들을 가져가 있는지 */
export const gathered = () => root.classList.contains('gather-on');
/** 탭의 터미널들 (번호 차례) */
export const termsOf = (tab) => tab?.terms || [];

// ---- xterm.js 불러오기 (처음 열 때 한 번) -------------------------------------------

let loading = null;
const loaded = () => typeof window.Terminal === 'function' && window.FitAddon?.FitAddon && window.Unicode11Addon?.Unicode11Addon;

function script(src) {
  return new Promise((resolve, reject) => {
    const el = document.createElement('script');
    el.src = src;
    el.onload = resolve;
    el.onerror = () => reject(new Error(t('{name} 를 불러오지 못했습니다', { name: src })));
    document.head.append(el);
  });
}

function loadLib() {
  if (loaded()) return Promise.resolve();
  loading ??= (async () => {
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = '/static/vendor/xterm/xterm.css';
    document.head.append(css);
    await script('/static/vendor/xterm/xterm.js');
    await Promise.all([script('/static/vendor/xterm/addon-fit.js'), script('/static/vendor/xterm/addon-unicode11.js')]);
    // 문서 속 id 가 window.<id> 로 잡혀 이름을 가릴 수 있다 — 진짜 라이브러리인지 본다 (mermaid.js 처럼)
    if (!loaded()) throw new Error(t('터미널 화면 라이브러리를 불러오지 못했습니다. Lectern 을 다시 실행해 보세요'));
  })();
  loading.catch(() => { loading = null; });
  return loading;
}

// ---- 셸 하나 (탭의 tab.terms 하나 — 번호 n) -------------------------------------------

const sleep = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

/**
 * 탭의 n 번 터미널 화면(xterm)을 만들어 tab.terms 에 넣는다. 칸(term.pane)은 늘 오른쪽 패널에 만들고, 화면 상자는 그 칸에 —
 * parent(터미널 모음 칸)를 주면 상자만 거기에 (숨긴 채 — 모음이 고른 것을 보인다). 셸은 start() 가 띄운다
 */
function create(tab, n = 0, parent = null) {
  const pane = document.createElement('div');
  pane.className = 'term-pane';
  pane.hidden = true;
  pane.dataset.n = String(n);
  setHtml(pane, [html`<div class="term-pane-head"><span class="n">${n + 1}</span><span class="name"></span><span class="state"></span>`,
    html`<span class="term-tab-close" role="button" data-close="${n}" title="${t('이 터미널 끝내기 — 셸과 거기서 띄운 프로그램을 끝냄')}"><svg aria-hidden="true"><use href="#i-close"/></svg></span></div>`,
    html`<div class="term-pane-body"></div>`]);
  $('#lec-term-body').append(pane);
  const box = document.createElement('div');
  box.className = 'term-box';
  box.hidden = !!parent;
  (parent || pane.lastElementChild).append(box);
  const term = {
    tab, n, pane, box, xterm: null, fit: null, id: null, next: 0, alive: false, starting: null, pending: '', sending: false, shell: '',
    stuck: [], queued: 0, sent: 0, waiters: [], composing: false,
  };
  mount(term);
  paneTerms.set(pane.lastElementChild, term);
  paneSizes.observe(pane.lastElementChild);
  // 쌓은 칸을 누르거나 그 셸에 초점이 가면 그 터미널이 '고른 터미널' (다시 시작·F6·모음이 쓴다)
  box.addEventListener('focusin', () => {
    if (tab.term === term || !termsOf(tab).includes(term)) return;
    tab.term = term;
    renderHead();
    markPanes(tab);
    emit('terms');
  });
  // Ctrl+V (브라우저의 붙여 넣기): xterm 보다 먼저 받아 같은 길로 (pasteText — 여러 줄이 Codex 에서 보내지지 않게)
  box.addEventListener('paste', (e) => {
    const text = e.clipboardData?.getData('text/plain');
    if (text == null) return;
    e.preventDefault();
    e.stopPropagation();
    if (text) pasteText(term, plainText(text));
  }, true);
  box.addEventListener('contextmenu', (e) => {
    e.preventDefault();
    if (term.xterm.hasSelection()) copySelection(term);
    else pasteFromClipboard(term);
  });
  tab.terms = [...termsOf(tab), term].sort((a, b) => a.n - b.n);
  tab.term ||= term;
  tab.termWeights = null;   // 더하면 균등 (D137)
  return term;
}

/** 화면(xterm)을 만들어 term 의 상자에 단다 — 처음 만들 때와 '화면 다시 붙기'. 상자의 이벤트(초점·붙여 넣기·우클릭)는 create 가 한 번 단다 */
function mount(term) {
  const xterm = new window.Terminal({
    fontFamily: FONT, fontSize: termFontSize(), lineHeight: 1.1, cursorBlink: true, scrollback: 5000,
    allowProposedApi: true,   // unicode11 (한글처럼 두 칸인 글자의 폭)
    theme: applyColors(), minimumContrastRatio: MIN_CONTRAST,
  });
  const fit = new window.FitAddon.FitAddon();
  xterm.loadAddon(fit);
  xterm.loadAddon(new window.Unicode11Addon.Unicode11Addon());
  xterm.unicode.activeVersion = '11';
  xterm.open(term.box);
  xterm.onData((data) => {
    if (term.xterm !== xterm) return;   // 다시 붙기 전의 화면
    if (term.alive) send(term, data);
    else if (!term.starting && data === '\r') start(term);   // 끝난 셸: Enter 로 다시 시작
  });
  xterm.onResize(({ cols, rows }) => {
    if (term.alive && term.xterm === xterm) postJSON('/api/term/resize', { t: term.id, cols, rows }, TERM_HEADER).catch(() => {});
  });
  xterm.attachCustomKeyEventHandler((e) => keyFor(term, e));
  xterm.registerLinkProvider(manualLinks(xterm));   // 사용설명서 링크 lectern:7.6#절 (D241 — 길잡이 스킬의 답)
  // xterm 은 마우스가 다른 줄로 옮겨 가야 링크를 다시 찾는다 — 마우스를 둔 줄에 AI 가 답을 찍으면 그 링크가 잡히지 않는다.
  // 글이 들어올 때마다 크기가 바뀐 때처럼 다시 찾게 한다 (xterm 내부 값 — 없으면 아무 일도 하지 않는다)
  xterm.onWriteParsed(() => {
    const linkifier = xterm._core?.linkifier;
    if (linkifier && '_wasResized' in linkifier) linkifier._wasResized = true;
  });
  Object.assign(term, { xterm, fit });
}

// 터미널의 사용설명서 링크 (D241): AI 도구가 답에 단 `lectern:7.6#세-갈래` — 누르면 그 쪽을 연다 (설명서 창, 원격이면 이 화면에 덮어서).
// 한글은 두 칸이라 글자 차례와 칸 자리가 다르다 — 칸마다 글자를 모아 자리를 잰다. 화면 폭에 접혀 이어진 줄(isWrapped)은 한 줄로 본다
const MANUAL_LINK = /lectern:(\d+(?:\.\d+)*)(#[^\s)\]}>"'`,]+)?/g;

function manualLinks(xterm) {
  return {
    provideLinks(y, done) {
      const buf = xterm.buffer.active;
      if (!buf.getLine(y - 1)) return done(undefined);
      let top = y - 1;
      while (top > 0 && buf.getLine(top)?.isWrapped) top -= 1;   // 접힌 줄의 첫 줄
      let text = '';
      const at = [];   // 글자 차례 → [칸 자리(0부터), 줄(1부터), 폭]
      for (let row = top; row === top || buf.getLine(row)?.isWrapped; row++) {
        const line = buf.getLine(row);
        if (!line) break;
        for (let x = 0; x < line.length; x++) {
          const cell = line.getCell(x);
          if (!cell || cell.getWidth() === 0) continue;   // 두 칸 글자의 뒤 칸
          for (const ch of cell.getChars() || ' ') {
            at.push([x, row + 1, cell.getWidth()]);
            text += ch;
          }
        }
      }
      const links = [];
      for (const m of text.matchAll(MANUAL_LINK)) {
        const word = m[0].replace(/[.,;:!?。]+$/, '');
        const first = at[m.index];
        const last = at[m.index + word.length - 1];
        if (!first || !last || first[1] > y || last[1] < y) continue;   // 이 줄에 걸친 링크만
        links.push({
          range: { start: { x: first[0] + 1, y: first[1] }, end: { x: last[0] + last[2], y: last[1] } },
          text: word,
          decorations: { underline: true, pointerCursor: true },
          activate: () => emit('manual-page', word.slice('lectern:'.length)),
        });
      }
      done(links.length ? links : undefined);
    },
  };
}

async function copySelection(term) {
  const text = term.xterm.getSelection();
  term.xterm.clearSelection();
  if (text) toast(await copyText(text) ? t('복사했습니다') : t('복사하지 못했습니다'));
  term.xterm.focus();   // copyText 가 잠시 다른 칸을 쓸 수 있다
}

/**
 * 글을 셸에 붙여 넣는다 — Ctrl+V·우클릭·'터미널에 붙여 넣기' 모두 이 길 (D138).
 * 받는 프로그램이 붙여넣기 모드(bracketed paste)를 켰으면 표시 사이에 넣되 줄바꿈은 LF 로 보낸다. xterm 의 paste 는 CR 로 바꾸는데,
 * Windows 의 Codex 는 표시 안의 CR 을 Enter 로 받아 첫 줄에서 보내 버린다 (2026-11-14 실제 시험 — LF 면 Claude Code·Codex·Antigravity
 * 모두 여러 줄을 입력 칸에 그대로 둔다). 모드를 켜지 않은 셸 프롬프트는 xterm 의 길 그대로다 (CR — 줄마다 Enter)
 */
function pasteText(term, text) {
  if (term.alive && term.xterm.modes.bracketedPasteMode) return send(term, `\x1b[200~${text.replace(/\r\n?/g, '\n')}\x1b[201~`);
  term.xterm.paste(text);   // onData 가 곧바로 send 를 부른다
  return send(term, '');    // 그 글이 서버에 닿았는지 (입력창 — D239)
}

async function pasteFromClipboard(term) {
  try {
    pasteText(term, plainText(await navigator.clipboard.readText()));
  } catch {
    toast(t('붙여 넣지 못했습니다. Ctrl+V 로 붙여 넣으세요'));
  }
}

/** xterm 이 키를 셸로 보내기 전에. false 면 xterm 이 다루지 않는다 (브라우저 기본 동작이나 앱이 다룬다) */
function keyFor(term, e) {
  if (e.type !== 'keydown') return true;
  if (e.key === 'F6') return false;   // 문서 ↔ 터미널 (main.js, D79)
  if (isSpaceKey(e)) return false;   // 작업 공간 바꾸기 (main.js, D256)
  if (e.altKey && !e.ctrlKey && !e.shiftKey && e.code === 'KeyM') return false;   // 메모 (main.js, D92)
  const ctrl = e.ctrlKey && !e.altKey && !e.metaKey;
  if (ctrl && (e.code === 'Backquote' || e.key === 'Tab')) return false;     // 패널 열고 닫기, 다음·이전 탭 (main.js)
  if (ctrl && e.code === 'KeyC' && (e.shiftKey || term.xterm.hasSelection())) {   // 고른 글 복사 (없으면 Ctrl+C 는 셸로 — 중단)
    e.preventDefault();
    copySelection(term);
    return false;
  }
  if (ctrl && e.code === 'KeyV') return false;   // 브라우저의 붙여 넣기 → 상자의 paste 가 받아 셸로 보낸다 (pasteText)
  return true;
}

/**
 * 키 입력을 순서대로 보낸다. 보내는 중에 친 것은 모았다가 이어서. 그 글이 서버에 닿으면 true, 못 보내고 버렸으면 false 인 약속 —
 * 입력창(D239)은 이것을 보고 글을 지우거나 남긴다
 */
function send(term, data) {
  term.pending += data;
  term.queued += data.length;
  const done = new Promise((resolve) => { term.waiters.push({ mark: term.queued, resolve }); });
  if (!term.sending) flush(term);
  return done;
}

/** 보낸 데까지 기다리던 것을 푼다 (ok 가 false 면 모두 — 모아 둔 것을 함께 버렸다) */
function settle(term, ok) {
  term.waiters = term.waiters.filter((w) => {
    if (ok && w.mark > term.sent) return true;
    w.resolve(ok);
    return false;
  });
}

async function flush(term) {
  term.sending = true;
  while (term.pending && term.alive) {
    let n = Math.min(SEND_CHUNK, term.pending.length);
    if (n < term.pending.length && /[\ud800-\udbff]/.test(term.pending[n - 1])) n += 1;   // 대리 문자 쌍을 가르지 않게
    if (n < term.pending.length) {   // ESC 순서(붙여넣기 끝 표시 등)를 가르지 않게 — 조각이 ESC 로 끝나면 서버가 Esc 키로 바꾼다 (D239)
      const esc = term.pending.lastIndexOf('\x1b', n - 1);
      if (esc > 0 && esc >= n - 32) n = esc;
    }
    const chunk = term.pending.slice(0, n);
    term.pending = term.pending.slice(n);
    try {
      await postJSON('/api/term/input', { t: term.id, data: chunk }, TERM_HEADER);
      term.sent += chunk.length;
      settle(term, true);
    } catch {
      // 연결이 끊겼거나 서버가 답하지 않음 — 모아 둔 키를 버린다. 전에는 말없이 버렸다: 원격에서 친 글이 사라지는 까닭이 보이게 알린다 (D239)
      const lost = chunk.length + term.pending.length;
      term.pending = '';
      term.sent = term.queued;
      settle(term, false);
      if (!term.composing) lostNotice(term, lost);
    }
  }
  if (term.pending && !term.alive) {   // 보내는 사이 셸이 끝났다 — 다음 셸로 넘기지 않는다
    term.pending = '';
    term.sent = term.queued;
    settle(term, false);
  }
  settle(term, true);   // 보낼 것 없이 기다리던 것 (send(term, ''))
  term.sending = false;
}

let lostAt = 0;
/** 친 키를 보내지 못해 버렸다 — 1분에 한 번까지 알린다 */
function lostNotice(term, count) {
  if (Date.now() - lostAt < 60000) return;
  lostAt = Date.now();
  toast(t('{n}번 터미널에 친 글 {count}자를 보내지 못했습니다 — 연결이 끊겼거나 서버가 답하지 않습니다. 다시 쳐 주세요', { n: term.n + 1, count }), 'error', 6000);
}

/** 셸을 띄운다 (끝난 셸이면 새로). 이미 돌고 있는 셸이 서버에 있으면 그것에 붙고, 남은 출력부터 다시 보인다 */
function start(term) {
  term.starting ??= (async () => {
    try {
      await term.tab.closing?.get(term.n);   // 이 번호의 셸을 막 닫았다 — 서버가 끝낸 뒤에 연다 (먼저 열면 아직 도는 옛 셸에 붙는다)
      fitNow(term);
      const { cols, rows } = term.xterm;
      const d = await postJSON('/api/term/open', { p: term.tab.id, n: term.n, cols, rows }, TERM_HEADER);
      if (!termsOf(term.tab).includes(term)) {   // 셸이 뜨는 동안 × 로 닫았다 — 서버에 생긴 셸을 끝낸다 (남으면 다음 + 가 그 셸에 붙는다)
        await postJSON('/api/term/close', { t: d.id }, TERM_HEADER).catch(() => {});
        return;
      }
      if (term.id && term.id !== d.id) term.xterm.write('\r\n');
      Object.assign(term, { id: d.id, next: 0, alive: true, shell: d.shell });
      // 숨은 채 만들어 기본 크기(80×24)로 열었거나 그사이 화면에 맞춰 크기가 바뀌었으면 셸에도 (그동안의 onResize 는 버려졌다)
      if (term.xterm.cols !== cols || term.xterm.rows !== rows) {
        postJSON('/api/term/resize', { t: d.id, cols: term.xterm.cols, rows: term.xterm.rows }, TERM_HEADER).catch(() => {});
      }
      renderHead();
      emit('terms');
      pump(term, d.id);
    } catch (e) {
      term.xterm.write(`\r\n\x1b[91m${e.message}\x1b[0m\r\n`);
    } finally {
      term.starting = null;
    }
  })();
  return term.starting;
}

// ---- 출력 받기 ---------------------------------------------------------------------
// 모든 탭의 모든 셸 출력을 긴 폴링 하나로 받는다 (POST /api/term/read 의 want — D69). 브라우저는 한 주소에 연결을 6개까지만
// 열어서, 셸마다 긴 폴링을 걸면 터미널이 여럿일 때 키 입력·문서 요청이 그 뒤에서 기다렸다. 셸이 새로 붙으면 기다리던 읽기를
// 그만두고 그 셸을 넣어 다시 건다.

const reading = new Map();   // 셸 id → term
let readOn = false;
let readAbort = null;

const stillReading = (term, id) => term.id === id && term.alive && S.tabs.includes(term.tab) && termsOf(term.tab).includes(term);

/** 셸의 출력을 받기 시작한다. 셸이 끝나거나 탭·터미널이 닫히면 뺀다 */
function pump(term, id) {
  reading.set(id, term);
  if (readOn) readAbort?.abort();
  else readAll();
}

async function readAll() {
  readOn = true;
  try {
    for (;;) {
      for (const [id, term] of reading) if (!stillReading(term, id)) reading.delete(id);
      if (!reading.size) return;
      const want = Object.fromEntries([...reading].map(([id, term]) => [id, term.next]));
      readAbort = new AbortController();
      let d;
      try {
        d = await postJSON('/api/term/read', { want }, TERM_HEADER, { signal: readAbort.signal });
      } catch (e) {
        if (e.name !== 'AbortError') await sleep(1000);   // 서버가 잠시 답하지 않음 (AbortError: 새 셸이 붙었다)
        continue;
      }
      for (const [id, r] of Object.entries(d.terms || {})) {
        const term = reading.get(id);
        // null: 서버에 없는 셸. 물은 곳(want)이 지금 받을 곳과 다르면 그사이 다시 붙었다 (화면 다시 붙기 — 맨 앞부터 다시 받는다) — 버린다
        if (term?.id === id && want[id] === term.next) received(term, r || { data: '', next: term.next, alive: false, exit: null });
      }
    }
  } finally {
    readOn = false;
  }
}

function received(term, d) {
  if (d.data) term.xterm.write(d.data);
  term.next = d.next;
  setStuck(term, d.alive ? d.stuck || [] : []);
  if (!d.alive) {
    term.alive = false;
    const code = d.exit != null ? ` (${t('종료 코드 {code}', { code: d.exit })})` : '';
    term.xterm.write(`\r\n\x1b[90m[${t('셸이 끝났습니다{code}. Enter 를 누르면 다시 시작합니다', { code })}]\x1b[0m\r\n`);
    emit('terms');
  }
}

function fitNow(term) {
  if (!term || term.box.hidden || !term.box.clientWidth) return;
  try {
    term.fit.fit();
  } catch { /* 크기를 잴 수 없는 순간 */ }
}

/** 다시 시작: 탭의 고른 터미널(과 거기서 띄운 프로그램)을 끝내고 새로 */
export async function restartTerminal(tab = S.tab) {
  const term = tab?.term;
  if (!term) return;
  const old = term.id;
  term.id = null;   // 지금 받는 출력(끝났다는 알림 포함)은 버린다 — pump
  if (term.alive) {
    term.alive = false;
    await postJSON('/api/term/close', { t: old }, TERM_HEADER).catch(() => {});
  }
  term.xterm.reset();
  term.stuck = [];
  await start(term);
  focusInput(term);
}

/**
 * 화면 다시 붙기 (2026-11-19): 터미널의 화면(xterm)만 새로 만들어 같은 셸에 다시 붙는다 — 셸과 거기서 도는 프로그램(Claude Code 등)은
 * 그대로 두고, 서버가 들고 있는 최근 출력(512K 글자 — terminal.MAX_KEEP)을 맨 앞부터 다시 받아 보인다. 화면을 다시 불러올 때(F5 가 아니라
 * 언어 바꾸기 등) 셸에 다시 붙는 길과 같다. 오래 쓴 화면에서 한글 입력이 이상할 때 화면 쪽 탓인지 가려 보는 데 쓴다.
 * 끝에 크기를 한 번 흔들어 콘솔이 지금 화면을 통째로 다시 그리게 한다 — 잘린 출력부터 다시 보여도 맨 끝 모습이 맞게.
 */
export async function reattachTerminal(term = S.tab?.term) {
  if (!term || term.starting) return;
  if (!term.alive) {
    toast(t('터미널 셸이 끝나 있습니다. 터미널에서 Enter 를 누르면 다시 시작합니다'));
    return;
  }
  if (!term.box.clientWidth && !gathered()) {   // 감춘 터미널 — 보이게 해서 칸 크기로 맞춘다 (숨은 화면은 80×24 라 셸 크기를 흔들면 안 된다)
    toggleTerminal(true, { focus: false });
    if (S.tab === term.tab && term.tab.term !== term) selectTerminal(term.tab, term);
    await new Promise(requestAnimationFrame);
  }
  const { id } = term;
  term.xterm.dispose();
  mount(term);
  term.next = 0;   // 서버에 남은 맨 앞부터 (since 가 버린 앞부분이면 남은 맨 앞부터 준다)
  pump(term, id);   // 기다리던 읽기를 그만두고 다시 건다 — 그 답은 readAll 이 버린다 (물은 곳이 다르다)
  fitNow(term);
  if (term.box.clientWidth) {
    const { cols, rows } = term.xterm;
    await postJSON('/api/term/resize', { t: id, cols, rows: Math.max(2, rows - 1) }, TERM_HEADER).catch(() => {});
    await postJSON('/api/term/resize', { t: id, cols, rows }, TERM_HEADER).catch(() => {});
  }
  if (term.id === id) term.xterm.focus();
  toast(t('터미널 화면을 다시 붙였습니다 — 셸과 그 안에서 도는 프로그램은 그대로입니다'));
}

// ---- 시작하다 멈춘 프로그램 (D58) ----------------------------------------------------
// 보안 프로그램(DRM 등)이 프로세스 생성을 막으면 셸에서 띄운 프로그램이 시작하지 못한 채 멈추고, 그것을 띄운 프로그램
// (Claude Code 등)도 함께 멈춘다. 서버가 몇 초 안에 알아채 read 의 stuck 으로 알린다. 멈춘 프로그램은 종료 권한이 깎여 있어
// 작업 개체째 끝내는 '다시 시작'만 듣는다.

export const stuckMessage = (stuck) => t('셸에서 띄운 프로그램({name})이 시작하다 멈췄습니다. 보안 프로그램(DRM 등)이 프로그램 실행을 막을 때 생깁니다. 다시 시작을 누르면 셸과 멈춘 프로그램을 끝내고 새 셸을 엽니다 — {resume}.',
  { name: [...new Set(stuck.map((p) => p.name))].join(', '), resume: aiResume() });

function setStuck(term, stuck) {
  const key = (list) => (list || []).map((p) => p.pid).join();
  if (key(stuck) === key(term.stuck)) return;
  const was = !!term.stuck?.length;
  term.stuck = stuck;
  renderHead();
  emit('terms');
  // 보이지 않는 터미널이면 한 번 알린다 (터미널 모음은 칸마다 '멈춤'을 보인다)
  if (stuck.length && !was && !gathered() && !(open && term.tab === S.tab && term.tab.term === term)) {
    toast(t("'{name}' 탭의 {n}번 터미널에서 프로그램이 시작하다 멈췄습니다. 터미널을 열고 다시 시작을 누르세요.", { name: term.tab.name, n: term.n + 1 }), 'error', 8000);
  }
}

// ---- 패널 ---------------------------------------------------------------------

/** 터미널 탭의 이름: 셸 이름 */
export const termLabel = (term) => term.shell || 'PowerShell';

/** 머리줄: 터미널 탭들([1 PowerShell ×][2 PowerShell ×] — × 는 하나뿐이어도), [+], 프로젝트 이름, 멈춤 띠 */
function renderHead() {
  const tab = S.tab;
  const terms = termsOf(tab);
  const box = $('#lec-term-tabs');
  setHtml(box, terms.map((term) => {
    const on = term === tab.term;
    const state = !term.alive ? ' ended' : term.stuck?.length ? ' stuck' : '';
    const close = html`<span class="term-tab-close" role="button" data-close="${term.n}" title="${t('이 터미널 끝내기 — 셸과 거기서 띄운 프로그램을 끝냄')}"><svg aria-hidden="true"><use href="#i-close"/></svg></span>`;
    return [html`<button type="button" role="tab" class="term-tab${on ? ' on' : ''}${state}" data-n="${term.n}" aria-selected="${on}"`, html` title="${`${term.n + 1} · ${termLabel(term)}`}">`, html`<span class="n">${term.n + 1}</span><span class="name">${termLabel(term)}</span>${close}</button>`];
  }));
  // 그래도 넘치면(좁은 패널) 고른 탭이 보이게 탭 줄을 민다
  const cur = box.querySelector('.term-tab.on');
  if (cur) {
    const a = box.getBoundingClientRect();
    const b = cur.getBoundingClientRect();
    if (b.left < a.left) box.scrollLeft -= a.left - b.left;
    else if (b.right > a.right) box.scrollLeft += b.right - a.right;
  }
  const add = $('#lec-term-new');
  add.disabled = !tab || tab.readonly || terms.length >= MAX_TERMS;
  add.title = tab?.readonly ? t('이 프로젝트에서는 터미널을 열지 않습니다 — Lectern 프로그램 폴더 안')
    : terms.length >= MAX_TERMS ? t('터미널은 프로젝트마다 {n}개까지입니다', { n: MAX_TERMS })
      : t('새 터미널 — 이 프로젝트 폴더에서 (프로젝트마다 {n}개까지)', { n: MAX_TERMS });
  $('#lec-term-restart').disabled = !!tab?.readonly;
  const title = $('#lec-term-title');
  title.textContent = tab ? tab.name : t('터미널 — 열린 프로젝트가 없습니다');
  title.title = tab ? tab.root : '';
  if (tab) markPanes(tab);
  showStuck();
  applyComposer();   // 받을 터미널의 번호, 탭이 바뀌면 그 탭의 쓰다 만 글 (D239)
}

/** 선택된 탭의 고른 셸에 멈춘 프로그램이 있으면 머리줄 아래 띠와 다시 시작 버튼 강조 */
function showStuck() {
  const term = S.tab?.term;
  const stuck = term?.alive ? term.stuck || [] : [];
  $('#lec-term-stuck').hidden = !stuck.length;
  $('#lec-term-restart').classList.toggle('attention', stuck.length > 0);
  if (stuck.length) $('#lec-term-stuck-text').textContent = stuckMessage(stuck);
}

/**
 * 탭의 터미널들을 되살린다: 서버에 돌고 있는 셸(화면을 다시 불러옴)이 있으면 그것들에, 없으면 1번을 새로. parent: 화면을 둘 곳.
 * 한 번에 하나만 (패널을 보이는 길과 새 터미널·모음 칸을 만드는 길이 함께 부를 수 있다 — 같은 약속을 기다린다).
 * 되살린 셸은 모두 붙어 출력을 받는다 (고른 것만 붙이면 다른 길이 그사이 다른 터미널을 고를 때 1번이 붙지 않은 채 남았다)
 */
function restoreTerms(tab, parent) {
  tab.restoring ??= (async () => {
    let listed = [];
    try {
      listed = (await getJSON(`/api/term/list?p=${encodeURIComponent(tab.id)}`, TERM_HEADER)).terms || [];
    } catch { /* 처음 여는 셸로 */ }
    if (!S.tabs.includes(tab) || termsOf(tab).length) return;   // 그사이 탭을 닫았거나 다른 길로 만들었다
    if (!listed.length) listed = [{ n: 0 }];
    for (const { n } of listed) create(tab, n, parent);
    for (const term of termsOf(tab)) start(term);
  })().finally(() => { tab.restoring = null; });
  return tab.restoring;
}

// ---- 쌓기 (D137): 오른쪽 패널에 터미널이 둘 이상이면 위아래로 — 1번이 맨 아래 -----------------------------

const paneTerms = new WeakMap();   // 칸의 몸통(.term-pane-body) → term
let fitRaf = 0;
const fitLater = new Set();
// 칸 크기가 바뀌면(패널·창 크기, 경계 끌기, 쌓기 ↔ 탭) 그 터미널의 글자 칸 수를 다시 맞춘다 (셸에도 알린다 — onResize)
const paneSizes = new ResizeObserver((entries) => {
  for (const e of entries) {
    const term = paneTerms.get(e.target);
    if (term) fitLater.add(term);
  }
  cancelAnimationFrame(fitRaf);
  fitRaf = requestAnimationFrame(() => {
    if (!gathered()) for (const term of fitLater) fitNow(term);
    fitLater.clear();
  });
});

/** 지금 탭의 터미널을 쌓아 보이는지: 오른쪽에 두고 둘 이상 */
const stacked = (tab = S.tab) => !!tab && !terminalBelow() && termsOf(tab).length > 1;

/** 위에서 아래로 놓을 차례 — 번호가 큰 것이 위 */
const topDown = (tab) => [...termsOf(tab)].sort((a, b) => b.n - a.n);

/** 칸 머리줄의 이름·상태와 고른 칸 표시 */
function markPanes(tab) {
  for (const term of termsOf(tab)) {
    const head = term.pane.firstElementChild;
    head.querySelector('.name').textContent = termLabel(term);
    head.title = `${term.n + 1} · ${termLabel(term)} — ${t('Shift+{n} 으로 이 터미널에 보냅니다', { n: term.n + 1 })}`;
    const state = !term.alive && term.id ? t('끝남') : term.stuck?.length ? t('멈춤') : '';
    head.querySelector('.state').textContent = state;
    term.pane.classList.toggle('on', term === tab.term);
    term.pane.classList.toggle('ended', !term.alive && !!term.id);
    term.pane.classList.toggle('stuck', !!term.stuck?.length);
  }
}

/** 칸들을 놓는다: 지금 탭의 고른 터미널만(탭) 또는 모두를 위아래로(쌓기). 다른 탭의 칸은 감춘다. 모음이 화면을 가져가 있으면 그대로 */
function layout() {
  if (gathered()) return;
  const tab = S.tab;
  const stack = open && stacked(tab);
  $('#lec-term').classList.toggle('stacked', stack);
  for (const other of S.tabs) {
    for (const term of termsOf(other)) {
      term.pane.hidden = !(other === tab && (stack || term === other.term));
      const body = term.pane.lastElementChild;
      if (term.box.parentElement !== body) body.append(term.box);   // 모음에서 돌아옴
      term.box.hidden = term.pane.hidden;   // 상자도 함께 (보이는 화면을 상자로 찾는 곳이 있다 — 모음·점검)
    }
  }
  const body = $('#lec-term-body');
  if (stack) {
    // 차례가 다를 때만 다시 놓는다 (상자를 옮기면 셸에 있던 초점이 빠진다)
    const want = topDown(tab);
    const key = want.map((x) => x.n).join();
    if (body.dataset.stack !== `${tab.id}|${key}`) {
      body.dataset.stack = `${tab.id}|${key}`;
      const had = document.activeElement?.closest?.('.term-pane');
      for (const el of body.querySelectorAll(':scope > .term-split')) el.remove();
      want.forEach((term, i) => {
        if (i) {
          const split = document.createElement('div');
          split.className = 'term-split';
          split.setAttribute('role', 'separator');
          split.setAttribute('aria-orientation', 'horizontal');
          split.title = t('끌어서 위아래 터미널의 높이 조절 (두 번 누르면 똑같이)');
          split.dataset.above = String(want[i - 1].n);
          split.dataset.below = String(term.n);
          body.append(split);
        }
        body.append(term.pane);
      });
      had?.querySelector('.xterm-helper-textarea')?.focus({ preventScroll: true });
    }
    const weights = tab.termWeights;
    for (const term of want) term.pane.style.flexGrow = String(weights?.get(term.n) || 1);
  } else {
    delete body.dataset.stack;
    for (const el of body.querySelectorAll(':scope > .term-split')) el.remove();
  }
  if (tab) markPanes(tab);
}

/** 보이는 터미널들 (쌓았으면 모두, 아니면 고른 것) */
const shownTerms = (tab = S.tab) => (open && tab && !tab.readonly ? (stacked(tab) ? termsOf(tab) : tab.term ? [tab.term] : []) : []);

/** 쌓은 칸 사이 경계를 끌어 위아래 칸의 높이를 나눈다. 두 번 누르면 모두 똑같이 */
function bindSplits() {
  const body = $('#lec-term-body');
  body.addEventListener('pointerdown', (e) => {
    const split = e.target.closest?.('.term-split');
    if (!split || e.button !== 0) return;
    e.preventDefault();
    const tab = S.tab;
    const above = termsOf(tab).find((x) => String(x.n) === split.dataset.above);
    const below = termsOf(tab).find((x) => String(x.n) === split.dataset.below);
    if (!above || !below) return;
    split.setPointerCapture(e.pointerId);
    // 지금 높이를 무게로 — 끄는 두 칸만 바뀌고 나머지는 그대로
    const weights = new Map(termsOf(tab).map((x) => [x.n, x.pane.getBoundingClientRect().height]));
    const a0 = weights.get(above.n);
    const sum = a0 + weights.get(below.n);
    const apply = () => { for (const x of termsOf(tab)) x.pane.style.flexGrow = String(weights.get(x.n)); };
    apply();
    const move = (ev) => {
      const a = Math.max(MIN_PANE, Math.min(sum - MIN_PANE, a0 + ev.clientY - e.clientY));
      weights.set(above.n, a);
      weights.set(below.n, sum - a);
      apply();
    };
    const up = () => {
      split.removeEventListener('pointermove', move);
      split.removeEventListener('pointerup', up);
      root.classList.remove('resizing-rows', 'resizing-term');
      tab.termWeights = weights;
    };
    root.classList.add('resizing-rows', 'resizing-term');
    split.addEventListener('pointermove', move);
    split.addEventListener('pointerup', up);
  });
  body.addEventListener('dblclick', (e) => {
    if (!e.target.closest?.('.term-split')) return;
    S.tab.termWeights = null;
    layout();
  });
  // 칸 머리줄: 누르면 그 터미널을 고르고, × 는 그 터미널을 끝낸다 (가운데 버튼도)
  const termOfHead = (el) => {
    const pane = el?.closest?.('.term-pane-head')?.parentElement;
    return pane ? termsOf(S.tab).find((x) => x.pane === pane) || null : null;
  };
  body.addEventListener('click', (e) => {
    const term = termOfHead(e.target);
    if (!term) return;
    if (e.target.closest('[data-close]')) closeTerminal(term);
    else selectTerminal(S.tab, term);
  });
  body.addEventListener('mousedown', (e) => { if (e.button === 1 && termOfHead(e.target)) e.preventDefault(); });
  body.addEventListener('auxclick', (e) => {
    const term = e.button === 1 && termOfHead(e.target);
    if (term) closeTerminal(term);
  });
  body.addEventListener('contextmenu', (e) => {   // 쌓은 칸의 머리줄 우클릭 — 탭 줄이 없을 때도 그 터미널의 화면 다시 붙기 (D178)
    const term = termOfHead(e.target);
    if (!term) return;
    e.preventDefault();
    import('./ui.js').then(({ showMenu }) => showMenu(e.clientX, e.clientY, [reattachItem(term), { label: t('터미널 설정…'), action: () => emit('open-settings', 'term') }]));
  });
}

/** 보낸 칸을 잠깐 표시한다 (쌓았을 때 — 어느 터미널에 들어갔는지) */
function flash(term) {
  if (!stacked(term.tab)) return;
  term.pane.classList.remove('flash');
  void term.pane.offsetWidth;
  term.pane.classList.add('flash');
  setTimeout(() => term.pane.classList.remove('flash'), 1000);
}

/** 선택된 탭의 셸을 보인다 — 쌓았으면 모두, 아니면 고른 것 (없으면 만든다 — 패널이 열려 있을 때만). 터미널 모음이 화면을 가져가 있으면 머리줄만 */
async function showCurrent({ focus = false } = {}) {
  renderHead();
  if (gathered()) return;
  layout();
  $('#lec-term-locked').hidden = !S.tab?.readonly;
  if (!open || !S.tab || S.tab.readonly) return;   // 보기만 하는 프로젝트 (D71) — 셸 대신 안내
  try {
    await loadLib();
  } catch (e) {
    toast(e.message, 'error');
    return;
  }
  const tab = S.tab;
  if (!termsOf(tab).length) await restoreTerms(tab);
  if (tab !== S.tab || !tab.term) return;
  renderHead();
  layout();
  for (const term of shownTerms(tab)) {
    fitNow(term);
    if (!term.alive && !term.id) start(term);
  }
  const term = tab.term;
  if (term.starting) await term.starting;
  if (focus && tab === S.tab) focusInput(term);
}

/** 탭의 터미널 하나를 고른다 (머리줄의 터미널 탭·쌓은 칸의 머리줄, 터미널 모음 칸의 번호) */
export function selectTerminal(tab, term) {
  if (!termsOf(tab).includes(term)) return;
  tab.term = term;
  if (tab === S.tab) renderHead();
  emit('terms');
  if (gathered()) return;   // 모음이 화면을 옮긴다 ('terms')
  if (tab === S.tab) layout();
  if (tab === S.tab && open) {
    fitNow(term);
    if (!term.alive && !term.id) start(term);
    focusInput(term);   // 입력창이 보이면 입력창으로 — 받을 곳이 이 터미널이 된다 (D239)
  }
}

/** 새 터미널 (머리줄의 +): 빈 번호 가운데 가장 작은 것으로 만들어 고르고 셸을 띄운다. 만든 터미널 (못 만들면 null) */
export async function newTerminal(tab = S.tab) {
  if (!tab || blockedReadOnly(tab)) return null;
  if (termsOf(tab).length >= MAX_TERMS) {
    toast(t('터미널은 프로젝트마다 {n}개까지입니다', { n: MAX_TERMS }), 'error');
    return null;
  }
  if (!gathered() && !open) toggleTerminal(true);
  try {
    await loadLib();
  } catch (e) {
    toast(e.message, 'error');
    return null;
  }
  if (!termsOf(tab).length) await restoreTerms(tab);   // 처음 여는 탭 — 1번부터 (되살린 셸이 있으면 그것들 다음)
  const used = new Set(termsOf(tab).map((x) => x.n));
  let n = 0;
  while (used.has(n)) n += 1;
  if (n >= MAX_TERMS) {   // 되살리고 보니 다 찼다
    toast(t('터미널은 프로젝트마다 {n}개까지입니다', { n: MAX_TERMS }), 'error');
    return null;
  }
  const term = create(tab, n);
  selectTerminal(tab, term);
  await start(term);
  if (tab === S.tab && !gathered()) focusInput(term);
  return term;
}

/** 터미널 하나를 끝낸다 (터미널 탭의 ×·가운데 버튼 — 하나뿐이어도): 셸에서 프로그램이 돌고 있으면 묻고, 셸과 그 프로그램을 끝낸다 */
export async function closeTerminal(term) {
  const tab = term?.tab;
  if (!tab || !termsOf(tab).includes(term)) return false;
  if (await terminalBusy(term) && !window.confirm(t('{n}번 터미널에서 프로그램이 실행 중입니다. 터미널을 끝내면 그 프로그램도 끝납니다. 끝낼까요?', { n: term.n + 1 }))) return false;
  if (!termsOf(tab).includes(term)) return false;   // 묻는 사이 다른 길로 끝냈다 (× 를 두 번 누름 등)
  const i = termsOf(tab).indexOf(term);
  // 셸을 끝낸다 (뜨는 중이면 start 가 뜬 뒤에). 같은 번호로 곧 + 하면 start 가 이것을 기다린다
  const done = term.starting || (term.alive ? postJSON('/api/term/close', { t: term.id }, TERM_HEADER).catch(() => {}) : null);
  if (done) {
    const closing = (tab.closing ??= new Map());
    closing.set(term.n, done);
    done.finally(() => { if (closing.get(term.n) === done) closing.delete(term.n); });
  }
  term.alive = false;
  term.id = null;
  term.xterm.dispose();
  term.box.remove();
  term.pane.remove();
  tab.terms = termsOf(tab).filter((x) => x !== term);
  tab.termWeights = null;   // 닫으면 균등 (D137)
  if (tab.term === term) tab.term = tab.terms[Math.min(i, tab.terms.length - 1)] || null;
  if (tab.term) selectTerminal(tab, tab.term);
  else {
    // 마지막 터미널 — 패널을 감춘다. 머리줄 오른쪽 ×(감추기)와 같아 보이니 셸이 끝났다고 알린다. 다음에 열면 1번을 새로
    if (tab === S.tab && open) toggleTerminal(false);
    renderHead();
    layout();
    emit('terms');
    toast(t('{n}번 터미널을 끝냈습니다 — 다시 열면 새 셸로 시작합니다', { n: term.n + 1 }));
  }
  return true;
}

/** 패널을 열고 닫는다 (버튼·Ctrl+`). 닫아도 셸은 그대로 돈다. focus: 열면서 셸에 입력이 가게 (모두 펼치기는 문서 칸에 남긴다 — D73) */
export function toggleTerminal(want = !open, { focus = true } = {}) {
  if (solo) return;   // 터미널은 메인 창에 (D95)
  const was = open;
  open = want;
  root.classList.toggle('term-on', open);
  if (!open) root.classList.remove('toc-with-term');
  $('#lec-term').hidden = !open;
  $('#lec-term-resizer').hidden = !open;
  $('#lec-btn-term').classList.toggle('on', open);
  $('#lec-btn-term').setAttribute('aria-pressed', String(open));
  updateTocVisibility();
  if (open) showCurrent({ focus });
  else if (document.activeElement?.closest?.('#lec-term')) $('#lec-content')?.focus({ preventScroll: true });
  if (open !== was) emit('term-panel', open);
}

/** F6 (main.js, D79): 고른 터미널로 초점을 옮긴다 — 패널이 닫혀 있으면 열면서 */
export function focusTerminal() {
  if (solo || !S.tab || blockedReadOnly(S.tab)) return;
  if (open) showCurrent({ focus: true });
  else toggleTerminal(true);
}

const byNumber = (tab) => [...termsOf(tab)].sort((a, b) => a.n - b.n);

/**
 * F6 의 차례에 드는 터미널 (main.js, D162): 이 탭의 터미널 모두 — 번호 차례 (쌓았든 탭이든). 패널이 닫혀 있거나 아직 없으면 [null] —
 * 한 곳으로 보아 열면서 1번으로. 독립창·보기만 하는 프로젝트(D71)·터미널 모음 중이면 [] (건너뛴다)
 */
export function hopTerminals(tab = S.tab) {
  if (solo || !tab || tab.readonly || gathered()) return [];
  const terms = open ? byNumber(tab) : [];
  return terms.length ? terms : [null];
}

/** 초점이 있는 터미널 — 그 칸 안 (머리줄 포함). 없으면 null */
export function focusedTerminal(tab = S.tab) {
  const el = document.activeElement;
  if (el && el.id === 'lec-term-input') return composeTarget(tab);   // 입력창 — 받을 터미널 (F6 이 그 다음으로, D239)
  return termsOf(tab).find((x) => x.pane?.contains(el) || x.box?.contains(el)) || null;
}

/** F6 (D162): 그 터미널로 초점을 — 고른 터미널이 된다. null 이면 패널을 열면서 가장 작은 번호(없으면 1번을 만들어)로 */
export function hopToTerminal(term) {
  const tab = S.tab;
  if (!tab) return;
  if (term) {
    selectTerminal(tab, term);
    return;
  }
  const first = byNumber(tab)[0];
  if (first) tab.term = first;
  if (open) showCurrent({ focus: true });
  else toggleTerminal(true);
}

/** 탭을 닫기 전에: 그 탭의 셸들에서 프로그램이 돌고 있으면 묻는다. 닫아도 되면 true */
export async function confirmCloseTerminal(tab) {
  const busy = [];
  for (const term of termsOf(tab)) if (await terminalBusy(term)) busy.push(term.n + 1);
  if (!busy.length) return true;
  return window.confirm(t("'{name}' 탭의 터미널({list}번)에서 프로그램이 실행 중입니다. 탭을 닫으면 함께 끝납니다. 닫을까요?",
    { name: tab.name, list: busy.join(', ') }));
}

/** 닫힌 탭의 화면들을 치운다 (셸은 서버가 탭을 닫을 때 끝낸다) */
export function disposeTerminal(tab) {
  for (const term of termsOf(tab)) {
    term.alive = false;
    term.id = null;
    term.xterm.dispose();
    term.box.remove();
    term.pane.remove();
  }
  tab.terms = [];
  tab.term = null;
  emit('terms');
}

/**
 * 터미널에 붙여 넣을 글: 제어 문자를 뺀다. 터미널에서 글자는 곧 키 입력이라, ESC 로 시작하는 순서는 Enter 없이 명령을 돌리고
 * 붙여넣기의 끝 표시를 흉내 낸다 — 문서의 글이 사용자가 고른 '붙여 넣기'를 타고 올 수 있다 (D96). 탭과 줄바꿈만 남긴다
 */
export const plainText = (text) => String(text).replace(/\r\n?/g, '\n').replace(/[\u0000-\u0008\u000b-\u001f\u007f-\u009f]/g, '');

// 메뉴의 숫자+누르기 (D137 — ui.js 가 항목을 부르기 직전에 'term-target' 으로 번호를 주고, 부른 뒤 지운다).
// 그 항목이 곧바로(같은 차례에) 보내는 글만 그 번호로 간다 — 창을 거쳐 나중에 보내는 것은 기본 터미널로
let target = null;
function takeTarget() {
  const n = target;
  target = null;
  return n;
}

/** 'term-paste' 의 값: 글, 또는 {text, n, back} (n: 번호를 정한 보내기 — D137, back: stay 일 때 초점을 둘 곳 — 사이드바의 행, D195) */
const pasteArgs = (d, stay) => (d && typeof d === 'object' ? [d.text, { stay, n: Number.isInteger(d.n) ? d.n : null, back: d.back || null }] : [d, { stay }]);

/** 고른 터미널에 글을 넣는다 — 사용자의 Ctrl+V 와 같은 길 (xterm 의 paste → onData → POST /api/term/input). Enter 는 누르지 않는다 */
async function pasteInto(term, raw) {
  const text = plainText(raw);
  if (term.starting) await term.starting;
  if (!term.alive) {
    toast(t('터미널 셸이 끝나 있습니다. 터미널에서 Enter 를 누르면 다시 시작합니다'), 'error');
    return false;
  }
  const lines = text.split(/\r\n|\r|\n/).length;
  if (lines > 1 && !term.xterm.modes.bracketedPasteMode
    && !window.confirm(t('{n}줄을 터미널에 붙여 넣습니다. 셸 프롬프트에서는 줄마다 명령으로 실행될 수 있습니다. 붙여 넣을까요?', { n: lines }))) {
    return false;
  }
  pasteText(term, text);
  term.xterm.focus();
  return true;
}

/**
 * 글을 선택된 탭의 최근에 쓴 터미널에 붙여 넣는다 — Shift+→, 우클릭 메뉴의 '터미널에 붙여 넣기', 요청 글 (D51, 'term-paste' 이벤트).
 * 최근에 쓴 터미널은 탭의 고른 터미널(`tab.term`) — 마지막으로 누르거나 초점이 간 것, 터미널 탭·칸 머리줄에서 고른 것, 마지막으로 보낸 것
 * (D194 — 사용자 결정, D69 의 '늘 가장 작은 번호'를 고침. 설정 창의 ▣ 는 D180 부터 그랬다). 터미널이 하나도 없으면 1번을 열어 넣는다.
 * 무엇이 도는지 찾지 않는다 (D69 — 사용자 결정).
 * 끝의 줄바꿈은 떼어 Enter 를 누르지 않는다. 터미널이 닫혀 있으면 열고 셸을 띄운다. 여러 줄이면, 받는 프로그램이 붙여넣기
 * 모드(bracketed paste — Claude Code 등)를 켜 두지 않았을 때 한 번 묻는다 — 셸 프롬프트에서는 줄마다 명령으로 실행될 수 있다.
 * stay: 초점은 문서에 둔다 (Ctrl+Shift+→ — D79·D97). 아니면 터미널로. back 이 있으면 문서가 아니라 그곳에 (사이드바 목록의 행 — D195).
 * n: 받을 터미널의 번호 (0 부터 — Shift+숫자, 메뉴의 숫자+누르기 — D137). 없는 번호면 넣지 않고 알린다 (새로 만들지 않는다 —
 * 셸이 막 뜨는 사이에 글이 들어가면 받을 프로그램이 없다). 1번은 터미널이 하나도 없으면 지금처럼 열어서 넣는다
 */
export async function pasteToTerminal(text, { stay = false, n = null, back = null } = {}) {
  const tab = S.tab;
  text = String(text ?? '').replace(/[\r\n]+$/, '');
  if (n == null) n = takeTarget();
  // 사용설명서 창은 보기만이지만 요청 글은 메인 창의 터미널로 넘긴다 ('AI 에게 묻기' — D241). 프로젝트 자체가 보기만이면 막는다
  if (!tab || !text || (solo?.help && !tab.viewOnly ? false : blockedReadOnly(tab))) return;
  if (remoteMode() && !S.remote?.terminal) {   // 원격 모드에서 터미널이 꺼져 있다 (D229 — remote_terminal) — 글이 사라지지 않게 이 기기의 클립보드로
    toast(await copyText(text) ? t('원격 모드에서는 터미널이 꺼져 있어 클립보드에 복사했습니다 — 이 기기의 AI 도구에 붙여 넣으세요')
      : t('원격 모드에서는 터미널이 꺼져 있습니다 — 클립보드에도 복사하지 못했습니다'), '', 6000);
    return;
  }
  if (solo) {   // 터미널은 메인 창에 있다 — 메인 창이 같은 길로 넣는다 (D95)
    try {
      await postJSON('/api/term/relay', { p: tab.id, text, stay, ...(n != null ? { n } : {}) }, TERM_HEADER);
      toast(n != null ? t('메인 창에 맡겼습니다 — {n}번 터미널로, Enter 는 누르지 않습니다 (없는 번호면 메인 창이 알립니다)', { n: n + 1 }) : t('메인 창의 터미널로 보냈습니다 — Enter 는 누르지 않습니다'));
    } catch (e) {
      toast(t('메인 창으로 보내지 못했습니다: {error}', { error: e.message }), 'error');
    }
    return;
  }
  const missing = () => toast(t('{n}번 터미널이 없습니다 — 터미널 머리줄의 + 로 엽니다', { n: n + 1 }), 'error');
  if (n != null && n > 0 && termsOf(tab).length && !termsOf(tab).some((x) => x.n === n)) {
    missing();   // 패널을 열기 전에 — 없는 번호로 패널만 열리지 않게
    return;
  }
  if (!gathered()) {
    if (!open) toggleTerminal(true, { focus: !stay });
    await showCurrent();
  }
  if (tab !== S.tab) return;   // 그사이 다른 탭
  const term = n == null ? (termsOf(tab).includes(tab.term) ? tab.term : termsOf(tab)[0]) : termsOf(tab).find((x) => x.n === n);   // 최근에 쓴 터미널 (D194)
  if (!term) {
    if (n != null && termsOf(tab).length) missing();
    return;   // 화면 라이브러리를 읽지 못함 (showCurrent 가 알렸다)
  }
  if (term !== tab.term) selectTerminal(tab, term);   // 넣는 터미널을 보인다 (셸이 없으면 띄운다)
  if (composerShown()) {   // 입력창이 보이면 그 커서 자리로 — 고쳐서 Enter 로 보낸다 (D239)
    putInComposer(term, text, { stay, back });
    return;
  }
  if (!(await pasteInto(term, text))) return;
  flash(term);
  if (stay) (back?.isConnected ? back : S.pane?.scroller)?.focus({ preventScroll: true });
  // 넣었다는 것을 알린다 — 메뉴의 복사(줄)와 헷갈리지 않게, 어느 탭의 몇 번 터미널인지도
  toast(t("'{name}' 탭의 {n}번 터미널에 넣었습니다 — Enter 는 누르지 않았습니다", { name: tab.name, n: term.n + 1 }));
}

// ---- 입력창 (D239) -------------------------------------------------------------------
// 터미널 아래에 붙은 글 칸 하나(#lec-term-compose). 글을 다 쓰고 고친 뒤 Enter 로 받는 터미널(탭의 고른 터미널 — D194)에 한 번에 넣는다.
// 원격(Cloudflare 너머)에서는 키마다 요청이 오가 친 글이 늦게 보이고 끊기면 사라졌다. 오래 쓴 터미널에서는 한글 조합이 흐트러지기도 한다.
// 입력창에서 쓰는 동안은 브라우저의 글 칸이라 기다림이 없고, 셸로는 보낼 때 한 번 가고, 실패하면 글이 칸에 남는다.
// 설정 terminal_composer: auto(원격 모드면 켬, 창이면 끔 — 사용자 결정) | on | off. 머리줄의 버튼도 같은 설정을 바꾼다.
// - 글은 붙여 넣기와 같은 길(pasteText — D138: 붙여넣기 모드면 표시 + LF, 셸 프롬프트의 여러 줄은 묻는다), Enter 는 글이 서버에 닿은 뒤 따로.
// - 칸에 글이 있으면 키는 칸 것이다 (Shift+화살표·Home·Ctrl+Z…). 빈 칸의 Enter·↑·↓·Tab·Shift+Tab 과 Esc(늘)는 그 키를 터미널로 —
//   선택 창, 중단, 셸 기록, Claude Code 의 모드. Ctrl+C 는 고른 글이 없으면 셸로 (터미널 안의 keyFor 와 같은 규칙).
// - 넣기(Shift+→·Shift+숫자·▣ 터미널·요청 글)는 입력창이 보이면 그 커서 자리로 (사용자 결정) — 고쳐서 Enter 로 보낸다.
// - 쓰다 만 글은 프로젝트마다 남는다 (localStorage — 탭을 바꾸거나 다시 불러와도). 보낸 글은 Ctrl+↑·↓ 로 다시 (이 화면에서만).

const ENTER_GAP = 60;      // 글이 서버에 닿은 뒤 Enter 를 보내기까지 (ms) — 붙여 넣은 글과 같은 읽기에 섞이지 않게
const HISTORY_MAX = 50;
const DRAFT_KEY = 'lectern.compose:';
const sentTexts = [];      // 입력창에서 보낸 글 (최근 것이 끝)
let recallAt = -1;         // Ctrl+↑ 로 거슬러 보는 자리 (-1: 쓰던 글)
let recallDraft = '';
let draftTab = null;       // 입력창의 글이 어느 탭의 것인지
let draftTimer = 0;

const composeSetting = () => (['on', 'off'].includes(S.config.terminal_composer) ? S.config.terminal_composer : 'auto');
/** 입력창을 쓰는지 — 설정과 모드 (원격에서 터미널을 끈 경우와 독립창은 쓰지 않는다) */
export const composerOn = () => !solo && !(remoteMode() && !S.remote?.terminal)
  && (composeSetting() === 'on' || (composeSetting() === 'auto' && remoteMode()));
const input = () => $('#lec-term-input');
/** 입력창이 지금 보이는지 — 패널이 열려 있고 셸을 띄우는 프로젝트이고 모음이 화면을 가져가지 않았을 때 */
const composerShown = () => composerOn() && open && !!S.tab && !S.tab.readonly && !gathered();
/** 받을 터미널: 탭의 고른 터미널 (D194) */
const composeTarget = (tab = S.tab) => (termsOf(tab).includes(tab?.term) ? tab.term : termsOf(tab)[0] || null);

/** 그 터미널에 입력이 가게 — 입력창이 보이면 입력창(받을 곳은 그 터미널), 아니면 그 화면 */
function focusInput(term) {
  if (!term) return;
  if (composerShown() && term.tab === S.tab) input().focus({ preventScroll: true });
  else term.xterm.focus();
}

/** 입력창을 보이거나 감추고, 받을 터미널의 번호·머리줄 버튼·그 탭의 쓰다 만 글을 맞춘다 */
function applyComposer() {
  const on = composerOn();
  const btn = $('#lec-term-compose-btn');
  btn.hidden = solo || (remoteMode() && !S.remote?.terminal);
  btn.setAttribute('aria-pressed', String(on));
  btn.title = on ? t('입력창 끄기 — 터미널에 바로 칩니다') : t('입력창 켜기 — 글을 다 쓰고 고친 뒤 한 번에 터미널로');
  const box = $('#lec-term-compose');
  box.hidden = !(on && S.tab && !S.tab.readonly);
  loadDraft(on ? S.tab : null);
  const term = composeTarget();
  const to = $('#lec-term-compose-to');
  to.textContent = term ? `→ ${term.n + 1}` : '→';
  to.title = term ? t('받을 터미널: {n}번 — 쌓은 칸을 누르거나 F6 으로 바꿉니다', { n: term.n + 1 }) : t('받을 터미널 — 쌓은 칸을 누르거나 F6 으로 바꿉니다');
  if (!box.hidden) autosize();
}

/** 쓰는 만큼 높이를 늘린다 (CSS 의 max-height — 여섯 줄까지, 그 뒤는 칸 안 스크롤) */
function autosize() {
  const el = input();
  el.style.height = 'auto';
  el.style.height = `${el.scrollHeight + 2}px`;   // 위아래 테두리
  const h = $('#lec-term-compose').offsetHeight;
  if (h) document.documentElement.style.setProperty('--compose-h', `${h}px`);   // 알림을 입력창 위로 (app.css)
}

const draftKey = (tab) => DRAFT_KEY + (tab?.root || '');

function saveDraft() {
  clearTimeout(draftTimer);
  draftTimer = 0;
  if (!draftTab) return;
  try {
    const text = input().value;
    if (text) localStorage.setItem(draftKey(draftTab), text);
    else localStorage.removeItem(draftKey(draftTab));
  } catch { /* 저장소를 쓸 수 없는 창 — 메모리에만 */ }
}

/** 입력창의 글을 그 탭의 것으로 — 다른 탭을 고르면 지금 글을 남기고 그 탭의 쓰다 만 글을 */
function loadDraft(tab) {
  if (draftTab === tab) return;
  if (draftTab) saveDraft();
  draftTab = tab;
  let text = '';
  try {
    text = tab ? localStorage.getItem(draftKey(tab)) || '' : '';
  } catch { /* 위와 같다 */ }
  input().value = text;
  recallAt = -1;
}

/** 빈 칸의 키를 그대로 터미널로 — 끝난 셸이면 Enter 로 다시 시작 (터미널 화면과 같다) */
function passKey(data) {
  const term = composeTarget();
  if (!term) return;
  if (term.alive) send(term, data);
  else if (!term.starting && data === '\r') start(term);
}

/** 화살표 키: 프로그램이 커서 키 모드(DECCKM)를 켰으면 ESC O, 아니면 ESC [ — xterm 이 보내는 것과 같게 */
const arrowKey = (term, d) => (term?.xterm.modes.applicationCursorKeysMode ? `\x1bO${d}` : `\x1b[${d}`);

/**
 * 입력창의 글을 받을 터미널에 넣는다. enter: 넣은 뒤 Enter 도 (보내기). 칸은 바로 비우고, 보내지 못하면 글을 되돌린다
 * (그사이 친 글은 뒤에 남긴다)
 */
async function submit(enter) {
  const el = input();
  const raw = el.value;
  const term = composeTarget();
  if (!raw || !term) return;
  if (term.starting) await term.starting;
  if (!term.alive) {
    toast(t('터미널 셸이 끝나 있습니다. 터미널에서 Enter 를 누르면 다시 시작합니다'), 'error');
    return;
  }
  const text = plainText(raw);
  const lines = text.split('\n').length;
  if (lines > 1 && !term.xterm.modes.bracketedPasteMode
    && !window.confirm(t('{n}줄을 터미널에 붙여 넣습니다. 셸 프롬프트에서는 줄마다 명령으로 실행될 수 있습니다. 붙여 넣을까요?', { n: lines }))) {
    el.focus();
    return;
  }
  el.value = '';
  autosize();
  recallAt = -1;
  if (sentTexts.at(-1) !== raw) sentTexts.push(raw);
  if (sentTexts.length > HISTORY_MAX) sentTexts.shift();
  const box = $('#lec-term-compose');
  box.classList.remove('failed');
  term.composing = true;
  let ok;
  try {
    ok = await pasteText(term, text);
    if (ok && enter) {
      await sleep(ENTER_GAP);
      ok = term.alive && await send(term, '\r');
    }
  } finally {
    term.composing = false;
  }
  if (ok) {
    flash(term);
    saveDraft();
    return;
  }
  el.value = el.value ? `${raw}\n${el.value}` : raw;
  autosize();
  saveDraft();
  box.classList.add('failed');
  setTimeout(() => box.classList.remove('failed'), 4000);
  // 원격(D229)에서는 로그인 시간이 지난 것과 끊긴 것을 가를 수 없다 — api.js 의 'F5 로 다시 로그인' 알림을 이것이 덮으니 함께 알리고,
  // F5 를 눌러도 글이 남는다는 것도 (쓰다 만 글은 localStorage 에 — saveDraft)
  toast(remoteMode()
    ? t('{n}번 터미널에 보내지 못했습니다 — 글은 입력창에 남겨 두었습니다. 다시 Enter 로 보내고, 그래도 안 되면 F5 (로그인 시간이 지났을 수 있습니다 — 다시 불러와도 글은 남습니다)', { n: term.n + 1 })
    : t('{n}번 터미널에 보내지 못했습니다 — 글은 입력창에 남겨 두었습니다. 연결을 확인하고 다시 보내세요', { n: term.n + 1 }), 'error', remoteMode() ? 10000 : 6000);
}

/** Ctrl+↑(dir 1)·Ctrl+↓(-1): 입력창에서 보낸 글을 거슬러 본다. 맨 아래로 오면 쓰던 글 */
function recall(dir) {
  if (!sentTexts.length) return;
  const el = input();
  if (recallAt === -1) recallDraft = el.value;
  const at = Math.max(-1, Math.min(sentTexts.length - 1, recallAt + dir));
  if (at === recallAt) return;
  recallAt = at;
  el.value = at === -1 ? recallDraft : sentTexts[sentTexts.length - 1 - at];
  el.setSelectionRange(el.value.length, el.value.length);
  autosize();
}

function onComposeKey(e) {
  if (e.isComposing || e.keyCode === 229) return;   // 한글 조합 중 — 조합만 끝낸다 (Enter 로 보내지 않는다)
  const el = e.currentTarget;
  const mod = e.ctrlKey || e.metaKey;
  const plain = !mod && !e.altKey && !e.shiftKey;
  const empty = !el.value;
  const take = () => {
    e.preventDefault();
    e.stopPropagation();
  };
  if (e.key === 'Enter' && !e.altKey) {
    if (e.shiftKey && !mod) return;   // 새 줄 (글 칸 그대로 — D164 의 Shift+Enter)
    take();
    if (mod && !e.shiftKey) {   // Ctrl+Enter: Enter 없이 넣기 — 터미널에서 이어 친다 (Tab 완성·@ 파일 찾기·/ 명령)
      if (!empty) submit(false);
    } else if (!mod) {
      if (empty) passKey('\r');
      else submit(true);
    }
    return;
  }
  if (e.key === 'Escape' && plain) {   // 늘 터미널로 (Claude Code 의 중단) — 칸의 글은 그대로
    take();
    passKey('\x1b');
    return;
  }
  if (empty && plain && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {   // 선택 창·셸 기록
    take();
    passKey(arrowKey(composeTarget(), e.key === 'ArrowUp' ? 'A' : 'B'));
    return;
  }
  if (e.key === 'Tab' && !mod && !e.altKey) {   // 빈 칸이면 터미널로 (Shift+Tab: Claude Code 의 모드), 글이 있으면 칸을 떠나지 않는다
    take();
    if (empty) passKey(e.shiftKey ? '\x1b[Z' : '\t');
    return;
  }
  if (mod && !e.altKey && !e.shiftKey && e.code === 'KeyC' && el.selectionStart === el.selectionEnd) {   // 고른 글이 없으면 셸로 (중단)
    take();
    passKey('\x03');
    return;
  }
  if (mod && !e.altKey && !e.shiftKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
    take();
    recall(e.key === 'ArrowUp' ? 1 : -1);
  }
}

/**
 * 넣기(Shift+→·▣ 터미널·요청 글 등)를 입력창의 커서 자리에 — 앞 글과 붙지 않게 사이를 띄운다 (여러 줄 글이면 줄을 바꿔).
 * stay 면 초점은 문서(또는 back)에 둔다
 */
function putInComposer(term, text, { stay = false, back = null } = {}) {
  const el = input();
  const at = el.selectionStart ?? el.value.length;
  const end = el.selectionEnd ?? at;
  const before = el.value.slice(0, at);
  const gap = before && !/\s$/.test(before) ? (text.includes('\n') ? '\n' : ' ') : '';
  el.setRangeText(gap + text, at, end, 'end');
  recallAt = -1;
  autosize();
  saveDraft();
  flash(term);
  if (stay) (back?.isConnected ? back : S.pane?.scroller)?.focus({ preventScroll: true });
  else el.focus({ preventScroll: true });
  toast(t("'{name}' 탭의 입력창에 넣었습니다 — 고친 뒤 Enter 로 {n}번 터미널에 보냅니다", { name: term.tab.name, n: term.n + 1 }));
}

function bindComposer() {
  const el = input();
  el.addEventListener('keydown', onComposeKey);
  el.addEventListener('input', () => {
    recallAt = -1;
    $('#lec-term-compose').classList.remove('failed');
    autosize();
    clearTimeout(draftTimer);
    draftTimer = setTimeout(saveDraft, 400);
  });
  el.addEventListener('blur', () => { if (draftTimer) saveDraft(); });
  $('#lec-term-send').addEventListener('click', () => {
    if (el.value) submit(true);
    else passKey('\r');
    el.focus({ preventScroll: true });
  });
  $('#lec-term-compose-to').addEventListener('click', () => el.focus());
  // 머리줄 버튼: 지금과 반대로 (자동이었으면 이제 켬·끔으로 고정 — 설정 창에서 자동으로 되돌린다)
  $('#lec-term-compose-btn').addEventListener('click', () => {
    saveConfig({ terminal_composer: composerOn() ? 'off' : 'on' });   // S.config 는 바로 바뀐다 — 저장은 뒤에서
    applyComposer();
    focusInput(composeTarget());
  });
  on('term-composer', () => {   // 설정 창
    applyComposer();
    if (document.activeElement === el && !composerShown()) composeTarget()?.xterm.focus();
  });
  window.addEventListener('pagehide', saveDraft);
}

// ---- 터미널 모음(gather.js)이 쓰는 것 ----------------------------------------------------

export const fitTerminal = fitNow;

/** 돌고 있는 셸 수 — 모든 탭의 모든 터미널 (툴바 '터미널 모음' 버튼의 숫자) */
export const liveTerminals = () => S.tabs.reduce((n, tab) => n + termsOf(tab).filter((term) => term.alive).length, 0);

/** 탭의 고른 터미널을 parent(모음 칸)에 보이고, 셸이 없으면 띄운다 (터미널이 하나도 없으면 되살리거나 1번을 만든다) */
export async function ensureTerminal(tab, parent) {
  if (tab.readonly) throw new Error(t('이 프로젝트에서는 터미널을 열지 않습니다 — Lectern 프로그램 폴더 안'));   // D71
  await loadLib();
  if (!termsOf(tab).length) await restoreTerms(tab, parent);
  const term = tab.term;
  if (term.box.parentElement !== parent) parent.append(term.box);
  term.box.hidden = false;
  fitNow(term);
  if (!term.alive && !term.id) await start(term);
  return term;
}

/** 셸에서 띄운 프로그램이 도는지. 모르면 null */
export async function terminalBusy(term) {
  if (!term?.alive) return false;
  try {
    return (await getJSON(`/api/term/info?t=${encodeURIComponent(term.id)}`, TERM_HEADER)).busy;
  } catch {
    return null;
  }
}

/** 모음 칸에 옮겨 둔 화면들을 오른쪽 패널의 제 칸으로 되돌린다 (터미널 모음을 닫을 때) */
export function returnTerminals() {
  for (const tab of S.tabs) {
    for (const term of termsOf(tab)) {
      const body = term.pane.lastElementChild;
      if (term.box.parentElement !== body) body.append(term.box);
      term.box.hidden = false;
    }
  }
  showCurrent();
}

// ---- 자리: 오른쪽 / 아래 (D52) ----------------------------------------------------------
// 설정 terminal_position: auto(창이 세로로 길면 — 높이 ≥ 폭 — 아래, 아니면 오른쪽) | side | bottom. 머리줄 버튼은 side·bottom 을 바꾼다

const portrait = window.matchMedia('(orientation: portrait)');
const placeSetting = () => (['side', 'bottom'].includes(S.config.terminal_position) ? S.config.terminal_position : 'auto');

/** 터미널을 문서 아래에 두는지 */
export const terminalBelow = () => placeSetting() === 'bottom' || (placeSetting() === 'auto' && portrait.matches);

function applyPlace() {
  const below = terminalBelow();
  root.classList.toggle('term-bottom', below);
  const handle = $('#lec-term-resizer');
  handle.setAttribute('aria-orientation', below ? 'horizontal' : 'vertical');
  handle.title = below ? t('끌어서 터미널 높이 조절 (두 번 누르면 기본 높이)') : t('끌어서 터미널 폭 조절 (두 번 누르면 기본 폭)');
  const btn = $('#lec-term-place');
  btn.title = below ? t('터미널을 오른쪽으로') : t('터미널을 아래로');
  btn.querySelector('use').setAttribute('href', below ? '#i-term-side' : '#i-term-bottom');
  updateTocVisibility();
  layout();   // 오른쪽이면 쌓기, 아래면 탭 (D137)
  for (const term of shownTerms()) if (!term.alive && !term.id) start(term);
}

function applyWidth() {
  const px = Number(S.config.terminal_width);
  if (px) root.style.setProperty('--term-w', `${Math.round(px)}px`);
  else root.style.removeProperty('--term-w');   // app.css 의 기본 폭
  const h = Number(S.config.terminal_height);
  if (h) root.style.setProperty('--term-h', `${Math.round(h)}px`);
  else root.style.removeProperty('--term-h');   // 기본 높이
}

/** 경계를 끌어 폭(아래에 두면 높이)을 바꾼다. 두 번 누르면 기본 */
function bindResizer() {
  const handle = $('#lec-term-resizer');
  handle.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId);
    const main = $('#lec-main').getBoundingClientRect();
    const below = terminalBelow();
    const sizeAt = below
      ? (ev) => Math.round(Math.max(MIN_HEIGHT, Math.min(main.height - DOC_MIN_HEIGHT, main.bottom - ev.clientY)))
      : (ev) => Math.round(Math.max(MIN_WIDTH, Math.min(main.width - DOC_MIN, main.right - ev.clientX)));
    const move = (ev) => root.style.setProperty(below ? '--term-h' : '--term-w', `${sizeAt(ev)}px`);
    const busy = [below ? 'resizing-rows' : 'resizing', 'resizing-term'];
    const up = (ev) => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', up);
      root.classList.remove(...busy);
      if (below ? ev.clientY !== e.clientY : ev.clientX !== e.clientX) saveConfig({ [below ? 'terminal_height' : 'terminal_width']: sizeAt(ev) });
    };
    root.classList.add(...busy);
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', up);
  });
  handle.addEventListener('dblclick', () => {
    saveConfig({ [terminalBelow() ? 'terminal_height' : 'terminal_width']: null });   // S.config 는 바로 바뀐다 — 저장은 뒤에서
    applyWidth();
  });
}

/** 메뉴의 '화면 다시 붙기' — 그 터미널 번호를 함께 보인다 */
const reattachItem = (term) => ({ label: t('{n}번 터미널 화면 다시 붙기', { n: term.n + 1 }),
  tip: t('셸과 그 안의 프로그램은 그대로 두고 화면만 새로'), action: () => reattachTerminal(term) });

export function initTerminal() {
  $('#lec-term .term-head')?.addEventListener('contextmenu', (e) => {   // 머리줄 우클릭 — 터미널 설정 (D154)
    if (e.target.closest('#lec-term-tabs')) return;
    e.preventDefault();
    import('./ui.js').then(({ showMenu }) => showMenu(e.clientX, e.clientY, [
      ...(S.tab?.term ? [reattachItem(S.tab.term)] : []),
      { label: t('터미널 설정…'), action: () => emit('open-settings', 'term') }]));
  });
  $('#lec-term-close').addEventListener('click', () => toggleTerminal(false));
  $('#lec-term-restart').addEventListener('click', () => restartTerminal());
  $('#lec-term-stuck-restart').addEventListener('click', () => restartTerminal());
  $('#lec-term-new').addEventListener('click', () => newTerminal());
  // 터미널 탭: 누르면 고르기, × 는 그 터미널 끝내기 (하나뿐이어도), 가운데 버튼도
  const tabs = $('#lec-term-tabs');
  const termAt = (el) => termsOf(S.tab).find((term) => String(term.n) === el?.closest('.term-tab')?.dataset.n) || null;
  tabs.addEventListener('click', (e) => {
    const term = termAt(e.target);
    if (!term) return;
    if (e.target.closest('[data-close]')) closeTerminal(term);
    else selectTerminal(S.tab, term);
  });
  tabs.addEventListener('contextmenu', (e) => {   // 터미널 탭 우클릭 — 그 터미널의 화면 다시 붙기
    const term = termAt(e.target);
    if (!term) return;
    e.preventDefault();
    import('./ui.js').then(({ showMenu }) => showMenu(e.clientX, e.clientY, [reattachItem(term), { label: t('터미널 설정…'), action: () => emit('open-settings', 'term') }]));
  });
  tabs.addEventListener('mousedown', (e) => { if (e.button === 1) e.preventDefault(); });
  tabs.addEventListener('auxclick', (e) => {
    const term = e.button === 1 && termAt(e.target);
    if (term) closeTerminal(term);
  });
  // 머리줄 버튼: 오른쪽 ↔ 아래 (설정이 자동이었으면 이제 그 자리로 고정 — 설정 창에서 자동으로 되돌린다)
  $('#lec-term-place').addEventListener('click', () => {
    saveConfig({ terminal_position: terminalBelow() ? 'side' : 'bottom' });   // S.config 는 바로 바뀐다 — 저장은 뒤에서
    applyPlace();
  });
  portrait.addEventListener('change', applyPlace);   // 창 모양이 바뀜 (자동일 때만 자리가 바뀐다)
  on('term-place', applyPlace);                      // 설정 창
  bindResizer();
  // 머리줄 오른쪽의 프로젝트 이름: 터미널 탭이 많아 자리가 거의 없으면 글자 조각 대신 감춘다 (자리는 그대로 — 크기가 돌지 않게)
  // 보기만 하는 프로젝트(D71)를 고르면 셸 자리에 이 안내 (showCurrent)
  const locked = document.createElement('div');
  locked.id = 'lec-term-locked';
  locked.className = 'term-locked';
  locked.hidden = true;
  setHtml(locked, [html`<p><strong>${t('이 프로젝트에서는 터미널을 열지 않습니다')}</strong></p>`, html`<p>${t('Lectern 프로그램 폴더 안에 있는 프로젝트(설치된 예제 등)는 보기만 합니다 — 터미널·편집·새 문서·이름 바꾸기가 없습니다. 예제로 Claude Code 같은 AI 도구를 써 보려면 이 폴더를 다른 곳(문서 폴더 등)에 복사해 그 복사본을 여세요.')}</p>`, html`<button type="button" class="text-btn">${t('탐색기에서 이 폴더 보기')}</button>`]);
  locked.querySelector('button').addEventListener('click', () => revealInExplorer('', S.tab));
  $('#lec-term-body').append(locked);
  const title = $('#lec-term-title');
  new ResizeObserver(() => { title.style.visibility = title.clientWidth < 40 ? 'hidden' : ''; }).observe(title);
  applyWidth();
  applyPlace();
  // 패널 크기가 바뀌면 글자 칸 수를 다시 맞추는 것은 칸마다 (paneSizes — 쌓은 칸 하나만 바뀌기도 한다)
  // 다른 탭을 고르면 그 탭의 셸로. 터미널에서 Ctrl+Tab 으로 왔으면 새 셸에 입력이 가게
  on('tab', () => showCurrent({ focus: !!document.activeElement?.closest?.('#lec-term') }));
  // 색: 스타일 파일을 바꿔 끼우면(theme.js) 다 불러온 뒤에 CSS 변수를 읽는다. 설정 창에서 '스타일에 맞춤'을 바꿔도
  $('#lec-theme-css').addEventListener('load', applyColors);
  $('#lec-user-css').addEventListener('load', applyColors);   // 내 스타일 (D53)
  on('term-colors', applyColors);
  on('term-font', applyFont);
  on('ai-tool', showStuck);   // 멈춘 프로그램 띠의 이어 가기 명령 (D138)
  on('term-paste', (d) => pasteToTerminal(...pasteArgs(d, false)));   // 우클릭 메뉴의 '터미널에 붙여 넣기' (ui.js), Shift+→·Shift+숫자
  on('term-paste-stay', (d) => pasteToTerminal(...pasteArgs(d, true)));   // Ctrl+Shift+→·Ctrl+Shift+숫자 (spotlight.js, D79·D97·D137)
  on('term-target', (n) => { target = Number.isInteger(n) ? n : null; });   // 메뉴의 숫자+누르기 (ui.js, D137)
  on('terms', () => { if (S.tab && !gathered()) markPanes(S.tab); });   // 셸이 끝나거나 멈춤 — 칸 머리줄
  bindSplits();
  bindComposer();
  applyColors();
  applyFont();
  renderHead();
}
