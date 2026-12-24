// Lectern 슬라이드 (D59·D96): 맨 앞 설정에 marp: true 가 있는 md 를 16:9 슬라이드로 그린다 — Marp 에서 출발한 Lectern 의 발표 형식.
//
// - 그리는 것은 문서 화면과 같은 렌더러다 (markdown.js·doc.js) — Mermaid·차트·수식·코드 색·표·강조글이 그대로 된다.
//   markdown-it 의 줄(---)마다 나눈다 (slideRule — headingDivider 면 그 수준까지의 제목 앞에서도). 슬라이드 하나 =
//   .lec-slide-wrap[data-lines] > .lec-slide-frame(화면 폭의 16:9 틀) > section.lec-slide(1280×720 을 transform 으로 줄임).
//   발표자 노트(지시어가 아닌 HTML 주석)는 틀 아래 .lec-slide-notes 에.
// - Marp 지시어: 맨 앞 설정과 HTML 주석의 paginate·header·footer·class(lead·invert)·backgroundColor·color·backgroundImage,
//   _ 를 앞에 붙이면 그 장만. size(16:9·4:3), headingDivider, style(이 문서의 슬라이드 안에만 입힌다 — 인터넷 주소는 지운다).
//   그림 문법 ![bg](…)(left·right[:N%]·contain·cover·auto·N%·vertical), ![w:300 h:200](…). theme 은 읽지 않는다 — 색·글꼴은 Lectern 스타일.
// - Lectern 이 더한 것 (D96): 칸 ::: 이름 낱말…  … :::(cellRule), 배치 layout·grid·cols·rows, 글자 크기 text, 작은 머리글 eyebrow, 장별 CSS <style scoped>.
//   글자 크기는 스타일과 상관없이 pt 로 정해져 있다 (base.css 의 --t-*) — 1280px 슬라이드는 PowerPoint 와이드 화면과 같은 크기다.
// - 넘치면: 그림·다이어그램을 남은 높이에 맞춰 줄이고 차트는 그 높이로 다시 그린다(fitSlide). 그래도 넘치면 글을 바닥 크기까지 줄이고(D188),
//   그래도 넘치면 글은 잘리고 틀에 '넘침' 표시. 칸의 차트는 200px(chartFloor)까지만 글보다 먼저 줄고, 그 아래는 글을 88% 까지 줄인 뒤에 (D240).
//   넘침과 잘못 쓴 칸(checkSlide)은 장마다 wrap.dataset.issues 에 모은다 — 상태줄의 '점검'(slidetools.js)이 읽는다.
// - 상태줄의 '문서로 보기'로 보통 문서처럼, '발표'(Shift+F5)는 present.js. 인쇄하면 한 장에 한 쪽 (base.css 의 @page lec-slide).

import { S, on, emit } from './store.js';
import { $, $$ } from './util.js';
import { marksOf, lineOfY, yOfLine } from './editsync.js';
import { t } from './i18n.js';
import { LAYOUTS, SAFE_AREA, SAFE_TRACK, textSizes, readCellHead } from './slideops.js';
import { cellSlips, checkClipped, checkContrast, checkDiagrams, checkImages, checkMarks, commentSlip, gridSlips, impressSlips, openBlock, openFence, strayLines, textSlips } from './slidelint.js';
import { confinedCss } from './csssafe.js';
import { raw, setHtml } from './html.js';

const SIZES = { '16:9': [1280, 720], '4:3': [960, 720] };
const GLOBAL = new Set(['theme', 'style', 'headingDivider', 'size', 'math', 'title', 'description', 'author', 'image', 'keywords', 'reading',
  'url', 'marp', 'lang', 'transition', 'duration']);   // duration: 발표 시간(분) — 발표자 화면의 남은 시간 (D243)
const LOCAL = ['paginate', 'header', 'footer', 'class', 'backgroundColor', 'backgroundImage', 'backgroundPosition',
  'backgroundRepeat', 'backgroundSize', 'color', 'layout', 'grid', 'cols', 'rows', 'text', 'eyebrow', 'links', 'hidden', 'template', 'category', 'impress'];
const LOCAL_SET = new Set(LOCAL);
// 칸 배치는 그 장에만 — 장마다 다른 것이 보통이라 Marp 처럼 뒤로 물려주지 않는다. impress 는 html 로 전환(D129)의 그 장 자리
// (맨 앞 설정의 impress 는 배치 방식이라 장에 물려주지 않는다)
const PER_SLIDE = ['layout', 'grid', 'cols', 'rows', 'text', 'eyebrow', 'links', 'hidden', 'template', 'category', 'impress'];
const SAFE_CSS = /^[#\w\s(),.%+-]{1,120}$/;   // 색·크기·그라데이션 — 따옴표·세미콜론·url() 은 받지 않는다
const FIGS = 'pre.mermaid > svg, .lec-chart svg:not(svg svg), img';
/** 칸의 차트를 줄이는 마지막 높이(슬라이드 px) — 그보다 낮으면 읽을 수 없다 (D188) */
const CHART_MIN = 120;

/** 칸의 차트가 글보다 먼저 줄지 않는 높이(슬라이드 px, D240) — 장 높이의 1/4 남짓. 이보다 낮으면 축과 막대가 납작해진다 */
const CHART_SOFT = 200;
/** 차트를 지키려고 글을 먼저 줄이는 한도 (D240) — 본문 18pt 가 16pt 남짓. 그 아래는 차트를 CHART_MIN 까지 줄인 뒤에 */
const TEXT_FIRST = 0.88;

/**
 * 칸의 차트가 글보다 먼저 줄지 않는 높이 — CHART_SOFT, 칸이 작으면 칸의 3/4 까지만 (CHART_MIN 아래로는 아니다).
 * 차트는 처음부터 이 높이 이상으로 그리고(charts.js), 넘치면 글을 TEXT_FIRST 까지 줄인 뒤에야 CHART_MIN 까지 줄인다 (fitCells).
 * 칸 높이의 절반으로 잡으면 큰 칸(554px)에서 글이 바닥까지 줄고 같은 줄의 칸까지 따라 줄었다 — 차트 180→247px 에 글 18→14pt
 * @param {HTMLElement} cell
 */
export function chartFloor(cell) {
  return Math.round(Math.max(CHART_MIN, Math.min(CHART_SOFT, cell.clientHeight * 0.75)));
}
/** 슬라이드 안의 다이어그램·차트를 키우는 배율 — 그 글자(12~16px)가 슬라이드 글자(본문 × 1.8)와 어울리게. charts.js 도 쓴다 */
export const SLIDE_ZOOM = 1.7;

let deckSeq = 0;
const asDocument = new Set();   // '문서로 보기'를 고른 Lectern 슬라이드 (탭 id + 경로) — 앱을 다시 켜면 다시 슬라이드

// ---- 맨 앞 설정·주석 지시어 읽기 (YAML 의 작은 부분: key: 값, 따옴표, true/false/숫자, | > 블록 글) ----------------

function scalar(value) {
  const v = value.trim();
  const q = /^(["'])([\s\S]*)\1$/.exec(v);
  if (q) return q[1] === "'" ? q[2].replace(/''/g, "'") : q[2];   // 작은따옴표 안의 '' 는 ' (YAML)
  if (/^(true|yes|on)$/i.test(v)) return true;
  if (/^(false|no|off)$/i.test(v)) return false;
  if (/^-?\d+(\.\d+)?$/.test(v)) return Number(v);
  return v.replace(/\s+#\s.*$/, '');   // 끝 주석 (값이 #fff 처럼 # 로 시작하는 것은 색으로 둔다)
}

/**
 * key: 값 줄들을 읽는다 (Lectern 슬라이드의 설정, 모아 보기의 문서 정보 D62). 키는 한글도 된다.
 * 값: 따옴표 글, true/false, 숫자, `|`·`>` 블록 글, 목록(`[a, b]` 또는 아래 줄의 `- a`). 아래에 들여 쓴 `키: 값` 은
 * 점으로 이은 키로 (`author:` 아래의 `name: 김` → `author.name`). 그 밖의 들여 쓴 줄(목록 항목의 이어진 줄 등)은 건너뛴다.
 * 읽을 수 없는 줄이 있으면 strict 일 때 null (주석이 지시어인지 노트인지 가를 때)
 */
export function readYaml(raw, strict = false) {
  const out = {};
  let lines = String(raw).split(/\r?\n/);
  const margin = Math.min(...lines.filter((l) => l.trim()).map((l) => l.match(/^\s*/)[0].length), 99);
  if (margin && margin < 99) lines = lines.map((l) => l.slice(margin));   // 통째로 들여 쓴 것 (주석 속 지시어)
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim() || /^\s*#/.test(line)) continue;
    const m = /^\s/.test(line) ? null : /^([\p{L}_$][\p{L}\p{N}_$.-]*)\s*:(?:\s+(.*)|\s*)$/u.exec(line.trim());
    if (!m) {
      if (strict) return null;
      continue;
    }
    /** @type {any} */
    let value = m[2] ?? '';
    const flow = /^\[(.*)\]$/.exec(value.trim());
    const next = lines.slice(i + 1).find((l) => l.trim() && !/^\s*#/.test(l)) || '';
    if (!value.trim() && /^\s+[\p{L}_$][\p{L}\p{N}_$.-]*\s*:/u.test(next)) {   // 아래에 들여 쓴 키: 값 (한 단계 아래 표)
      const block = [];
      while (i + 1 < lines.length && (/^\s/.test(lines[i + 1]) || !lines[i + 1].trim())) block.push(lines[++i]);
      const sub = readYaml(block.join('\n'), strict);
      if (!sub) return null;
      for (const [k, v] of Object.entries(sub)) out[`${m[1]}.${k}`] = v;
      continue;
    }
    if (flow) {   // [a, b]
      value = flow[1].split(',').map((x) => scalar(x)).filter((x) => x !== '');
    } else if (!value.trim() && /^\s*-\s+/.test(lines[i + 1] || '')) {   // 아래 줄의 - a, - b
      value = [];
      const indent = (l) => l.match(/^\s*/)[0].length;
      const at = indent(lines[i + 1]);
      while (i + 1 < lines.length) {
        const l = lines[i + 1];
        if (/^\s*-\s+/.test(l) && indent(l) === at) value.push(scalar(l.replace(/^\s*-\s+/, '')));
        else if (l.trim() && indent(l) <= at) break;   // 빈 줄·더 들여 쓴 줄(항목의 이어진 줄)은 건너뛴다
        i += 1;
      }
    } else if (/^[|>][+-]?\s*$/.test(value.trim())) {   // 블록 글: 아래의 들여 쓴 줄들
      const fold = value.trim()[0] === '>';
      const block = [];
      while (i + 1 < lines.length && (/^\s/.test(lines[i + 1]) || !lines[i + 1].trim())) block.push(lines[++i]);
      const indent = Math.min(...block.filter((l) => l.trim()).map((l) => l.match(/^\s*/)[0].length), 99);
      const body = block.map((l) => l.slice(indent));
      value = (fold ? body.join(' ') : body.join('\n')).replace(/\s+$/, '');
    } else {
      value = scalar(value);
    }
    out[m[1]] = value;
  }
  return out;
}

/** 맨 앞 설정(frontmatter 원문)이 Lectern 슬라이드면 그 설정, 아니면 null */
export function readDeck(frontMatter) {
  if (!frontMatter) return null;
  const fm = readYaml(frontMatter);
  if (fm.marp !== true) return null;
  const size = String(fm.size || '16:9').trim();
  const [w, h] = Object.hasOwn(SIZES, size) ? SIZES[size] : SIZES['16:9'];
  const divider = Array.isArray(fm.headingDivider) ? Math.max(...fm.headingDivider) : Number(fm.headingDivider) || 0;
  // key: 앱이 만든 슬라이드의 표시 — 문서는 원시 HTML 로 같은 class·data 속성을 심을 수 있지만 그릴 때마다 새로 뽑는 이 값은 모른다
  const key = crypto.getRandomValues(new Uint32Array(2)).join('');
  return { id: ++deckSeq, key, w, h, style: typeof fm.style === 'string' ? fm.style : '', slideCss: {}, divider, fm };
}

/** 칸(pane)의 이 문서를 슬라이드로 그릴지 — Lectern 슬라이드이고 '문서로 보기'를 고르지 않았으면 */
export const slidesWanted = (pane, path) => !asDocument.has(`${pane.tab.id}:${path}`);

/** 주석 하나: 모든 줄이 Marp 지시어면 {local, spot}, 아니면 null (발표자 노트) */
function directivesOf(text) {
  const map = readYaml(text, true);
  if (!map || !Object.keys(map).length) return null;
  const local = {};
  const spot = {};
  for (const [key, value] of Object.entries(map)) {
    const name = key.startsWith('_') ? key.slice(1) : key;
    if (!LOCAL_SET.has(name) && !GLOBAL.has(name)) return null;
    if (!LOCAL_SET.has(name)) continue;   // 주석 속 전역 지시어(theme 등)는 읽지 않는다
    (key.startsWith('_') ? spot : local)[name] = value;
  }
  return { local, spot };
}

const COMMENT = /<!--([\s\S]*?)-->/g;
const DOC_MARK = /^\s*(?:도해|diagrams?)\s*[:：]|^\s*(?:모든\s*표|표|all\s+tables|tables?)\s*[:：]\s*(?:스타일|style)[\s:：=]/i;   // i18n-ok — '<!-- 도해: 스타일 8 · 색 2 -->' (D213), 표 스타일 줄 (D267 — 슬라이드는 쓰지 않지만 노트도 아니다)
const STYLE_BLOCK = /^\s*<style(\s+scoped)?\s*>([\s\S]*?)<\/style>\s*$/i;
const BG_FILTERS = { blur: '10px', brightness: '1.5', contrast: '2', grayscale: '1', 'hue-rotate': '180deg', invert: '1', opacity: '.5', saturate: '2', sepia: '1' };

/** html 블록이 주석만이면 그 글들, 아니면 null */
function commentsOnly(html) {
  const texts = [];
  const rest = html.replace(COMMENT, (_, body) => {
    texts.push(body);
    return '';
  });
  return texts.length && !rest.trim() ? texts : null;
}

// ---- markdown-it 규칙: 줄(---)마다 슬라이드로 감싼다 (markdown.js 가 등록 — env.deck 이 있을 때만) ----------------

const attr = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const cssValue = (v) => (typeof v === 'string' && SAFE_CSS.test(v) ? v.trim() : '');

function slideStyle(eff, deck) {
  const css = [`width:${deck.w}px`, `height:${deck.h}px`];
  const bg = cssValue(eff.backgroundColor);
  if (bg) css.push(`background-color:${bg}`);
  const fg = cssValue(eff.color);
  if (fg) css.push(`color:${fg}`, `--md-fg:${fg}`, `--md-heading:${fg}`, `--md-strong:${fg}`, `--md-link:${fg}`);   // 글자색이면 굵은 글·링크도 — 어두운 바탕에서 사라지지 않게
  const image = typeof eff.backgroundImage === 'string' ? eff.backgroundImage.trim() : '';
  if (image && !/url\s*\(/i.test(image) && SAFE_CSS.test(image)) css.push(`background-image:${image}`);   // 그라데이션
  for (const [key, prop] of [['backgroundPosition', 'background-position'], ['backgroundRepeat', 'background-repeat'], ['backgroundSize', 'background-size']]) {
    const v = cssValue(eff[key]);
    if (v) css.push(`${prop}:${v}`);
  }
  for (const [kind, size] of Object.entries(textSizes(deck.fm.text, eff.text))) css.push(`--t-${kind}:${size}pt`);
  const grid = gridOf(eff);
  if (grid) {
    css.push(`grid-template-areas:${grid.areas}`);
    if (grid.cols) css.push(`grid-template-columns:${grid.cols}`);
    if (grid.rows) css.push(`grid-template-rows:${grid.rows}`);
  }
  return css.join(';');
}

/** 이 장의 칸 배치 {areas, cols, rows} — layout 이름이나 grid 글자에서. 없으면 null */
function gridOf(eff) {
  const layout = String(eff.layout || '').trim();
  const preset = Object.hasOwn(LAYOUTS, layout) ? LAYOUTS[layout] : null;
  const areas = typeof eff.grid === 'string' && SAFE_AREA.test(eff.grid) ? eff.grid : preset?.[0];
  if (!areas) return null;
  const track = (value, fallback) => (typeof value === 'string' && SAFE_TRACK.test(value) ? value : fallback);
  const rows = areas.split('/').map((row) => row.trim());
  // 적지 않으면 열은 같은 폭, 줄은 제목 줄만 글 높이 — 그냥 두면 내용 폭으로 쪼그라든다
  const width = rows[0].split(/\s+/).length;
  return {
    areas: rows.map((row) => `'${row}'`).join(' '),
    cols: track(eff.cols, preset?.[1] || `repeat(${width}, minmax(0, 1fr))`),
    rows: track(eff.rows, preset?.[2] || rows.map((row) => (/^t(\s+t)*$/.test(row) ? 'auto' : 'minmax(0, 1fr)')).join(' ')),
  };
}

/** 칸의 닫는 줄 {close, unclosed(사이에 다음 칸의 머리 줄이 있다 — 닫는 줄을 빠뜨린 것)}. fences: 코드 블록 안의 ::: 는 건너뛴다 (닫지 않은 코드 블록이면 찾지 못한다) */
function closeOf(line, from, end, fences) {
  let fence = '';
  let unclosed = false;
  for (let n = from; n < end; n++) {
    const s = line(n);
    const f = fences ? /^(`{3,}|~{3,})(.*)$/.exec(s) : null;
    if (fence) {
      if (f && f[1][0] === fence[0] && f[1].length >= fence.length && !f[2].trim()) fence = '';
    } else if (f && !(f[1][0] === '`' && f[2].includes('`'))) fence = f[1];
    else if (s === ':::') return { close: n, unclosed };
    else if (/^:::\s+\S/.test(s)) unclosed = true;
  }
  return null;
}

/** ::: 이름 낱말…  부터 ::: 까지가 슬라이드의 칸이다 (markdown-it 블록 규칙 — Lectern 슬라이드에서만). 이름은 칸 자리, 낱말은 꾸밈 (card·kpi·accent…) */
export function cellRule(state, startLine, endLine, silent) {
  if (!state.env.deck && !state.env.cells) return false;
  const line = (n) => state.src.slice(state.bMarks[n] + state.tShift[n], state.eMarks[n]).trim();
  const m = /^:::\s+(\S.*)$/.exec(line(startLine));
  if (!m) return false;
  const { env } = state;
  if (env.cellMiss && env.cellMiss.end === endLine && startLine >= env.cellMiss.from) return false;   // 뒤에 닫는 줄이 없다고 이미 안다 (머리 줄이 수만 개여도 멈추지 않게)
  const found = closeOf(line, startLine + 1, endLine, true) ?? closeOf(line, startLine + 1, endLine, false);
  if (!found) {
    env.cellMiss = { from: startLine, end: endLine };
    return false;
  }
  const { close, unclosed } = found;
  if (silent) return true;
  const { name, words, size, at } = readCellHead(m[1]);
  const safe = /^[\p{L}\p{N}_-]+$/u.test(name) ? name : '';
  const open = state.push('lec_cell_open', 'div', 1);
  open.map = [startLine, close + 1];
  open.meta = { head: m[1] };
  open.attrSet('class', ['lec-cell', ...words, ...(at ? ['lec-at'] : [])].join(' '));
  open.attrSet('data-cell', safe);
  if (unclosed) open.attrSet('data-unclosed', '1');
  const css = [];
  if (at) css.push(`left:${at[0]}px`, `top:${at[1]}px`, `width:${at[2]}px`, `height:${at[3]}px`);
  else if (safe) css.push(`grid-area:${safe}`);
  if (size) css.push(`font-size:${size}pt`, `--t-sub:${size * 1.15}pt`, `--t-table:${size}pt`, `--t-box:${size}pt`, `--t-code:${size}pt`);   // 이 칸의 글자 크기 (pt)
  if (css.length) open.attrSet('style', css.join(';'));
  const max = state.lineMax;
  state.lineMax = close;
  state.md.block.tokenize(state, startLine + 1, close);
  state.lineMax = max;
  state.push('lec_cell_close', 'div', -1);
  state.line = close + 1;
  return true;
}

export function slideRule(state) {
  const deck = state.env.deck;
  if (!deck) return;
  const md = state.md;
  const offset = state.env.lineOffset || 0;
  const total = (state.src.match(/\n/g) || []).length + (state.src.endsWith('\n') ? 0 : 1);
  const slides = [];
  const lines = state.src.split('\n');
  const fresh = (start) => ({ tokens: [], start, local: {}, spot: {}, notes: [], css: [], warn: [], heads: [], skip: new Set() });
  let cur = fresh(0);
  const split = (end, next) => {
    cur.end = end;
    slides.push(cur);
    cur = fresh(next);
  };
  let inCell = false;
  for (const tok of state.tokens) {
    if (tok.type === 'lec_cell_open' || tok.type === 'lec_cell_close') inCell = tok.nesting > 0;
    if (tok.level === 0 && tok.type === 'hr') {
      split(tok.map[0], tok.map[1]);
      continue;
    }
    if (tok.level === 0 && tok.type === 'heading_open' && deck.divider && +tok.tag[1] <= deck.divider && cur.tokens.length) {
      split(tok.map[0], tok.map[0]);
    }
    if (tok.map && (tok.type === 'fence' || tok.type === 'html_block')) {   // 그 안의 ::: 는 칸 표시로 쓴 것이 아니다
      for (let n = tok.map[0]; n < tok.map[1]; n++) cur.skip.add(n);
    }
    if (tok.type === 'lec_cell_open') {
      cur.skip.add(tok.map[0]);
      cur.skip.add(tok.map[1] - 1);
      cur.heads.push(tok);
    }
    if (tok.type === 'fence' && openFence(lines, tok)) cur.warn.push({ text: t('코드 블록이 닫히지 않아 뒤의 글이 코드가 됐습니다 — 닫는 ``` 를 쓰세요'), n: tok.map[0] });
    if (tok.type === 'heading_open' && tok.markup === '-' && /^\s*-{3,}\s*$/.test(lines[tok.map[1] - 1] ?? '')) {
      cur.warn.push({ text: t('--- 바로 위에 글이 있어 구분 줄이 아니라 제목으로 읽었습니다 — 위에 빈 줄을 넣으세요'), n: tok.map[1] - 1 });
    }
    if (tok.type === 'html_block' && tok.level === (inCell ? 1 : 0)) {   // 칸 바로 안의 노트·지시어·<style> 도 장의 것
      const texts = commentsOnly(tok.content);
      if (texts) {
        for (const text of texts) {
          const dirs = directivesOf(text);
          if (dirs) {
            Object.assign(cur.local, dirs.local);
            Object.assign(cur.spot, dirs.spot);
          } else if (DOC_MARK.test(text)) {
            // 문서의 기본 도해 스타일·색 조합 (D213 — diagramstyles.js 의 docMarks 가 읽는다). 발표자 노트가 아니다
          } else if (text.trim()) {
            cur.notes.push(text.trim());
            const slip = commentSlip(text);
            if (slip) cur.warn.push({ text: slip, n: tok.map[0] });
          }
        }
        continue;
      }
      const open = openBlock(tok.content);
      if (open) cur.warn.push({ text: open, n: tok.map[0] });
      const style = STYLE_BLOCK.exec(tok.content);
      if (style) {   // 장별 CSS — scoped 면 이 장만, 아니면 문서 전체 (Marp 와 같다)
        if (style[1]) cur.css.push(style[2]);
        else deck.style += `\n${style[2]}`;
        continue;
      }
    }
    cur.tokens.push(tok);
  }
  cur.end = total;
  slides.push(cur);

  const html = (content) => {
    const tok = new state.Token('html_block', '', 0);
    tok.content = content;
    tok.block = true;
    return tok;
  };
  const out = [];
  let inherit = Object.fromEntries(LOCAL.filter((k) => k in deck.fm && k !== 'impress').map((k) => [k, deck.fm[k]]));
  slides.forEach((s, i) => {
    inherit = { ...inherit, ...s.local };
    const eff = { ...inherit, ...s.spot };
    for (const key of PER_SLIDE) delete inherit[key];
    const classes = String(eff.class || '').split(/\s+/).filter((c) => /^[\w-]+$/.test(c) && !c.startsWith('lec-'));
    if (eff.paginate === true) classes.push('lec-paginate');
    const grid = gridOf(eff);
    if (grid) classes.push('lec-grid');
    const missing = eff.layout && !Object.hasOwn(LAYOUTS, String(eff.layout).trim()) && typeof eff.grid !== 'string' ? ` data-layout-miss="${attr(eff.layout)}"` : '';
    const areas = grid ? ` data-areas="${attr([...new Set(grid.areas.replace(/'/g, ' ').trim().split(/\s+/))].filter((x) => x !== 't' && x !== '.').join(' '))}"` : '';
    const links = typeof eff.links === 'string' && eff.links.trim() ? ` data-links="${attr(eff.links)}"` : '';
    const spot = eff.impress !== undefined && eff.impress !== '' ? ` data-impress="${attr(eff.impress)}"` : '';   // html 로 전환의 그 장 자리 (impressexport.js 가 읽는다)
    const reading = deck.fm.reading === true ? ' data-reading="1"' : '';
    const css = `${deck.style}\n${Object.values(deck.slideCss).join('\n')}\n${slides.flatMap((x) => x.css).join('\n')}`;
    const whole = (text) => ({ text, line: s.start + 1 + offset });
    const warn = [
      ...s.warn.map((w) => ({ text: w.text, line: w.n + 1 + offset })),
      ...strayLines(lines, s.start, s.end, s.skip).map((w) => ({ text: w.text, line: w.n + 1 + offset })),
      ...s.heads.flatMap((tok) => cellSlips(tok.meta.head, css).map((text) => ({ text, line: tok.map[0] + 1 + offset }))),
      ...[s.local.text, s.spot.text, i === 0 ? deck.fm.text : ''].flatMap(textSlips).map(whole),
      ...gridSlips(eff).map(whole),
      ...impressSlips(eff.impress, i === 0 ? deck.fm.impress : undefined).map(whole),
    ];
    // > 를 JSON 이스케이프로: 값에 --> 나 </style> 이 있으면 DOMPurify 가 속성째 지운다 (주석 안의 속성 공격을 막는 규칙)
    const warned = warn.length ? ` data-warn="${attr(JSON.stringify(warn).replace(/[<>]/g, (c) => `\\u00${c.charCodeAt(0).toString(16)}`))}"` : '';
    if (s.css.length) deck.slideCss[i + 1] = s.css.join('\n');
    const a = s.start + 1 + offset;
    const b = Math.max(s.start + 1, s.end) + offset;
    const header = typeof eff.header === 'string' && eff.header.trim() ? `<header>${md.renderInline(eff.header)}</header>` : '';
    const footer = typeof eff.footer === 'string' && eff.footer.trim() ? `<footer>${md.renderInline(eff.footer)}</footer>` : '';
    const eyebrow = typeof eff.eyebrow === 'string' && eff.eyebrow.trim() ? `<div class="lec-eyebrow">${md.renderInline(eff.eyebrow)}</div>` : '';
    const bgUrl = /^\s*url\(\s*(['"]?)(.*?)\1\s*\)\s*$/i.exec(typeof eff.backgroundImage === 'string' ? eff.backgroundImage : '');
    const bgImg = bgUrl ? `<p><img src="${attr(bgUrl[2])}" alt="bg"></p>` : '';
    const wide = deck.w / deck.h > 1.5 ? '' : ' lec-43';   // 인쇄 쪽 크기 (base.css 의 @page)
    const skip = eff.hidden === true ? ` lec-hidden" data-hidden-label="${attr(t('숨긴 장 — 발표와 PDF 에서 빠집니다'))}` : '';   // pptx 의 숨긴 슬라이드 (D98)
    out.push(html(`<div class="lec-slide-wrap${wide}${skip}" data-key="${deck.key}" data-deck="${deck.id}" data-slide="${i + 1}" data-lines="${a}-${b}"`
      + ` style="--slide-w:${deck.w}px;--slide-h:${deck.h}px">`
      + `<div class="lec-slide-frame" style="aspect-ratio:${deck.w} / ${deck.h}">`
      + `<section class="lec-slide ${classes.join(' ')}" data-key="${deck.key}" data-page="${i + 1}"${missing}${areas}${links}${spot}${reading}${warned} style="${attr(slideStyle(eff, deck))}">${header}${eyebrow}${bgImg}\n`));
    // 문서의 HTML 은 장 안에서 닫는다: 남은 </section> 이 틀을 닫거나 닫지 않은 <div> 가 다음 장을 삼키지 않게 (Marp 의 <div> 묶음은 여러 블록에 걸쳐 있어 장째로)
    if (s.tokens.some((tok) => tok.type === 'html_block' || tok.children?.some((c) => c.type === 'html_inline'))) {
      const box = document.createElement('template');   // 그리지도 돌리지도 않는 틀 — 글은 뒤에서 문서 전체와 함께 DOMPurify 를 거친다
      setHtml(box, raw(md.renderer.render(s.tokens, md.options, state.env)));
      out.push(html(box.innerHTML));
    } else out.push(...s.tokens);
    out.push(html(`${footer}</section></div>${s.notes.length ? `<div class="lec-slide-notes">${md.utils.escapeHtml(s.notes.join('\n\n'))}</div>` : ''}</div>\n`));
  });
  state.tokens = out;
}

// ---- 그린 뒤 다듬기 (doc.js 가 화면 밖 무대에서 부른다) ------------------------------------------------------

/** 문서의 CSS 가 듣는 곳 — 칸·발표·무대·템플릿 미리보기. html 로 전환(impressexport.js)은 이 앞을 #impress 로 바꿔 담는다 */
export const DECK_SCOPE = ':is(#lec-panes, #lec-present, .lec-stage, .lec-tpl-view)';

/** 문서의 CSS 를 이 문서의 슬라이드 안에만 (csssafe.js). page: 그 장에만 (<style scoped>) */
const scopedCss = (css, id, page = 0) => confinedCss(css, `${DECK_SCOPE} [data-deck="${id}"]${page ? `[data-slide="${page}"]` : ''}`);

/** ![bg …](…) 의 낱말 → 배경 자리 */
function bgOptions(words) {
  const o = { side: '', split: '50%', fit: 'cover', size: '', vertical: false, filter: '' };
  for (const w of words) {
    const m = /^(left|right)(?::(\d+(?:\.\d+)?%))?$/i.exec(w);
    const f = /^(blur|brightness|contrast|grayscale|hue-rotate|invert|opacity|saturate|sepia)(?::([\d.]+(?:px|deg|%)?))?$/i.exec(w);
    if (f) o.filter += ` ${f[1].toLowerCase()}(${f[2] || BG_FILTERS[f[1].toLowerCase()]})`;
    if (m) {
      o.side = m[1].toLowerCase();
      if (m[2]) o.split = m[2];
    } else if (/^(contain|fit)$/i.test(w)) o.fit = 'contain';
    else if (/^cover$/i.test(w)) o.fit = 'cover';
    else if (/^auto$/i.test(w)) o.fit = 'none';
    else if (/^\d+(\.\d+)?%$/.test(w)) o.size = w;
    else if (/^vertical$/i.test(w)) o.vertical = true;
  }
  return o;
}

function moveBackgrounds(section) {
  const imgs = $$('img', section).filter((img) => /^bg(\s|$)/i.test(img.alt.trim()));
  if (!imgs.length) return;
  const first = bgOptions(imgs[0].alt.trim().split(/\s+/).slice(1));
  const box = document.createElement('div');
  box.className = `lec-slide-bg${first.side ? ` ${first.side}` : ''}${first.vertical ? ' vertical' : ''}`;
  if (first.side) {
    box.style.setProperty('--bg-split', first.split);
    section.classList.add(`lec-bg-${first.side}`);
    section.style.setProperty('--bg-pad', `${Math.round((parseFloat(section.style.width) * parseFloat(first.split)) / 100)}px`);
  }
  for (const img of imgs) {
    const o = bgOptions(img.alt.trim().split(/\s+/).slice(1));
    const p = img.parentElement;
    img.classList.remove('zoomable');
    img.classList.add('lec-bg-img');
    img.style.objectFit = o.fit;
    if (o.filter) img.style.filter = o.filter.trim();
    if (o.size) {
      img.style.objectFit = 'contain';
      img.style.width = o.size;
      img.style.height = o.size;
    }
    box.append(img);
    if (p && p.tagName === 'P' && !p.textContent.trim() && !p.querySelector(':not(br)')) p.remove();   // 빈 줄 없이 이어 쓴 ![bg] 사이의 <br> 만 남은 문단
  }
  section.prepend(box);
}

/** ![w:300 h:200](…) — 그림 크기 낱말을 대체 글에서 떼어 크기로 */
function sizeImages(section) {
  for (const img of $$('img:not(.lec-bg-img)', section)) {
    const words = img.alt.trim().split(/\s+/);
    const rest = [];
    for (const w of words) {
      const m = /^(w|width|h|height):(\d+(?:\.\d+)?)(px)?$/i.exec(w);
      if (m) img.style[m[1][0].toLowerCase() === 'w' ? 'width' : 'height'] = `${m[2]}px`;
      else if (w) rest.push(w);
    }
    if (rest.length !== words.filter(Boolean).length) img.alt = rest.join(' ');
  }
}

// ---- 넘침 맞춤 (D188) ----------------------------------------------------------------------------------
// 넘치면 ① 그림·다이어그램을 남은 높이로 줄이고, 차트는 줄이지 않고 그 높이로 다시 그린다 (그림을 줄이면 차트 글자까지 작아진다).
//   칸의 차트는 chartFloor(200px, 작은 칸은 칸의 3/4)까지만 (D240 — 글은 제 크기인데 차트만 납작해지지 않게)
// ② 그래도 넘치면 글을 바닥 크기까지 줄인다 — PowerPoint 의 '넘치면 글자 줄이기'. 장 제목은 그대로. 바닥에서도 코드가 넓으면 줄을 접는다.
//   차트가 있는 칸은 글을 먼저 TEXT_FIRST 까지만 줄이고, 그래도 넘치면 차트를 CHART_MIN 까지 줄인 뒤에 바닥까지 (D240 — 둘이 나눠 진다).
//   같은 줄의 같은 꾸밈 칸은 가장 많이 줄인 칸에 맞춘다 (카드마다 글자 크기가 다르지 않게)
// ③ 그래도 넘치면 잘리고 점검에 남는다

const SHRINK = ['sub', 'body', 'box', 'table', 'code'];
// 바닥 크기(pt) — 점검의 기준(checkSmall)과 같다. 읽는 자료(맨 앞 설정 reading: true)는 낮다
const FLOORS = { show: { sub: 16, body: 14, box: 14, table: 12, code: 12 }, reading: { sub: 14, body: 12, box: 12, table: 10, code: 10 } };
const CLIPPED = 'pre:not(.mermaid, .lec-chart, .diagram-error pre), .table-wrap';   // 안에서 옆으로 잘리는 것 (slidelint 의 checkClipped)
const CELL_STATE = new Set(['lec-cell-over', 'lec-cell-bad', 'lec-shrunk']);
const shrunk = new WeakMap();   // 글을 줄인 요소 → 줄이기 전의 style 속성
const refits = new WeakMap();   // 다시 그려 달라고 한 차트 → 횟수

const floorsOf = (section) => FLOORS[section.dataset.reading ? 'reading' : 'show'];

// 글 종류가 그 안에 있는지 — 없는 종류는 줄이지도 세지도 않는다 (칸 머리의 크기 낱말은 표·코드 크기도 정하므로, 세면 없는 표의 바닥까지 줄였다고 알렸다)
const KIND_OF = { sub: ':is(h3, h4, h5, h6)', box: 'blockquote', table: 'table, p.lec-source', code: 'pre:not(.mermaid, .lec-chart)' };

/** 요소가 물려받은 글자 크기(pt) — 본문은 그 요소의 글자 크기, 나머지는 scope 안에 있는 종류의 --t-* (pt·px 로 적은 것만. 다른 단위는 줄이지 않는다) */
function sizesOf(el, scope) {
  const st = getComputedStyle(el);
  const out = { body: parseFloat(st.fontSize) * 0.75 };
  for (const kind of SHRINK) {
    if (kind === 'body' || !scope.some((x) => x.matches(KIND_OF[kind]) || x.querySelector(KIND_OF[kind]))) continue;
    const m = /^\s*(\d+(?:\.\d+)?)(pt|px)\s*$/.exec(st.getPropertyValue(`--t-${kind}`));
    if (m) out[kind] = parseFloat(m[1]) * (m[2] === 'px' ? 0.75 : 1);
  }
  return out;
}

const sizeAt = (size, floor, k) => Math.min(size, Math.max(floor, size * k));   // 바닥 아래로는 줄이지 않고, 처음보다 키우지 않는다

function unshrink(el) {
  if (!shrunk.has(el)) return;
  const style = shrunk.get(el);
  if (style == null) el.removeAttribute('style');
  else el.setAttribute('style', style);
  shrunk.delete(el);
  el.classList.remove('lec-shrunk');
}

/** el 의 글을 k 배로. 칸이면 글자 크기도 그 칸에 (칸 머리의 크기 낱말이 style 에 있다). 칸 밖의 글은 lec-shrunk 가 --t-body 를 따르게 한다 */
function shrinkTo(el, base, floor, k, cell) {
  unshrink(el);
  if (k >= 0.995) return;
  shrunk.set(el, el.getAttribute('style'));
  el.classList.add('lec-shrunk');
  for (const [kind, size] of Object.entries(base)) {
    const pt = `${sizeAt(size, floor[kind], k).toFixed(2)}pt`;
    el.style.setProperty(`--t-${kind}`, pt);
    if (kind === 'body' && cell) el.style.fontSize = pt;
  }
}

/** 줄인 비율(%) — 가장 많이 준 종류의 것 */
const percentOf = (base, floor, k) => Math.round(Math.min(...Object.entries(base).map(([kind, size]) => sizeAt(size, floor[kind], k) / size)) * 100);

/**
 * targets 의 글을 넘치지 않는 가장 큰 배율로 줄인다. overOf: 넘친 px (아래·옆 가운데 큰 것). 줄인 배율 (1 이면 그대로).
 * 바닥 크기에서도 코드가 넓으면 그 코드의 줄을 접는다 (접으면 줄일 까닭이 없어질 수 있다).
 * 바닥 크기에서도 넘치면 바닥 크기로 둔다 — 다만 줄여도 넘침이 줄지 않으면(칸보다 넓은 그림 등) 줄이지 않는다
 */
function fitText(targets, overOf, base, floor, cell) {
  const start = overOf();
  if (start <= 1) return 1;
  const kinds = Object.keys(base).filter((kind) => base[kind] > floor[kind]);
  if (!kinds.length) return 1;
  const low = Math.min(...kinds.map((kind) => floor[kind] / base[kind]));
  const apply = (k) => targets.forEach((el) => shrinkTo(el, base, floor, k, cell));
  apply(low);
  let wrapped = false;
  if (overOf() > 1) {
    for (const pre of targets.flatMap((el) => (el.matches('pre') ? [el] : $$('pre', el)))) {
      if (pre.matches('.mermaid, .lec-chart') || pre.closest('.diagram-error') || pre.scrollWidth - pre.clientWidth <= 1) continue;
      pre.classList.add('lec-wrap');
      wrapped = true;
    }
  }
  const end = overOf();
  if (end > 1) {
    if (wrapped || end < start - 1) return low;
    apply(1);
    return 1;
  }
  apply(1);
  if (overOf() <= 1) return 1;   // 코드를 접기만 해도 맞는다
  let ok = low;
  let bad = 1;
  for (let i = 0; i < 8 && bad - ok > 0.005; i++) {
    const mid = (ok + bad) / 2;
    apply(mid);
    if (overOf() > 1) bad = mid;
    else ok = mid;
  }
  const k = Math.max(low, Math.floor(ok * 100) / 100);
  apply(k);
  return k;
}

/** 차트를 그 높이(슬라이드 px)로 다시 그려 달라고 한다 (charts.js) — 다 그리면 장을 다시 맞춘다. 같은 높이를 되풀이하지 않게 세 번까지 */
function refitChart(pre, want, section) {
  const h = Math.round(want);
  const was = Number(pre.dataset.fitHeight) || 0;
  const tries = refits.get(pre) || 0;
  if ((was && Math.abs(was - h) < 6) || tries >= 3) return;
  refits.set(pre, tries + 1);
  pre.dataset.fitHeight = String(h);
  pre.addEventListener('lec-chart-drawn', () => {
    if (section.isConnected) fitSlide(section);
  }, { once: true });
  pre.dispatchEvent(new Event('lec-chart-refit'));
}

/** 그림 하나를 높이 want 로 — 차트는 다시 그려 달라고도 한다 */
function shrinkFigure(el, want, section) {
  el.style.maxHeight = `${Math.round(want)}px`;
  el.classList.add('lec-fit');
  const chart = el.closest('pre.lec-chart');
  if (chart) refitChart(chart, want, section);
}

function unfitFigures(els) {
  for (const el of els) {
    el.style.maxHeight = '';
    el.classList.remove('lec-fit');
  }
}

/** 옆으로 넘친 px — 그 요소와, 그 안에서 옆으로 잘리는 코드·표 */
function sideOf(els) {
  let px = 0;
  for (const el of els) {
    px = Math.max(px, el.scrollWidth - el.clientWidth);
    for (const inner of $$(CLIPPED, el)) px = Math.max(px, inner.scrollWidth - inner.clientWidth);
  }
  return px > 1 ? px : 0;
}

/**
 * 칸마다: 그림·다이어그램·차트를 남은 높이에 맞추고, 그래도 넘치면 글을 줄이고, 그래도 넘치면 그 칸에 표시한다.
 * {overs: 넘친 칸들 [{cell, over(px), height(px), wide(옆으로 px)}], fitted: 글을 줄인 칸들 [{cell, n(%)}], wrapped: 코드 줄을 접은 칸들}
 */
function fitCells(section) {
  const cells = $$('.lec-cell', section);
  const floor = floorsOf(section);
  for (const cell of cells) {
    cell.classList.remove('lec-cell-over');
    unshrink(cell);
    for (const pre of $$('pre.lec-wrap', cell)) pre.classList.remove('lec-wrap');
    unfitFigures($$('.lec-fit', cell));
  }
  const scale = section.getBoundingClientRect().width / section.offsetWidth || 1;
  const height = (el) => el.getBoundingClientRect().height / scale;
  // 가운데 칸(center·kpi)도 safe center 라 넘친 것은 아래로만 간다 (base.css). 1px 은 반올림이다
  const downOf = (cell) => {
    const px = cell.scrollHeight - cell.clientHeight;
    return px > 1 ? px : 0;
  };
  const tops = [];
  for (const cell of cells) {
    let over = downOf(cell);
    if (over > 1) {
      const soft = chartFloor(cell);
      for (const el of $$(FIGS, cell).sort((x, y) => height(y) - height(x))) {
        const h = height(el);
        const want = Math.max(el.closest('pre.lec-chart') ? soft : 48, h - over - 2);   // 차트는 200px 아래로는 글을 먼저 줄인다 (D240)
        if (want >= h - 1) continue;
        shrinkFigure(el, want, section);
        over = downOf(cell);
        if (over <= 1) break;
      }
    }
    if (cell.parentElement !== section) continue;   // 칸 안의 칸은 바깥 칸을 따른다
    const base = sizesOf(cell, [cell]);
    const overOf = () => Math.max(downOf(cell), sideOf([cell]));
    const charts = $$(FIGS, cell).filter((x) => x.closest('pre.lec-chart'));
    if (!charts.length) {
      tops.push({ cell, base, k: fitText([cell], overOf, base, floor, true) });
      continue;
    }
    // D240: 차트가 있는 칸은 ② 글을 TEXT_FIRST 까지만 줄이고 ③ 그래도 넘치면 차트를 CHART_MIN 까지, ④ 그다음에 글을 바닥까지 —
    // 글을 바로 바닥까지 줄이면 차트 몇십 px 에 글이 18→14pt 가 됐다. 차트를 줄이면 다시 그려 장을 다시 맞춘다
    const mid = Object.fromEntries(Object.entries(base).map(([kind, size]) => [kind, Math.max(floor[kind], size * TEXT_FIRST)]));
    let k = fitText([cell], overOf, base, mid, true);
    if (downOf(cell) > 1) {
      for (const el of charts.sort((x, y) => height(y) - height(x))) {
        const h = height(el);
        const want = Math.max(CHART_MIN, h - downOf(cell) - 2);
        if (want >= h - 1) continue;
        shrinkFigure(el, want, section);
        if (downOf(cell) <= 1) break;
      }
    }
    if (overOf() > 1) k = fitText([cell], overOf, base, floor, true);
    tops.push({ cell, base, k });
  }
  const look = (cell) => [...cell.classList].filter((c) => !CELL_STATE.has(c)).sort().join(' ');
  for (const it of tops) {
    const k = Math.min(...tops.filter((o) => look(o.cell) === look(it.cell) && Math.abs(o.cell.offsetTop - it.cell.offsetTop) < 4).map((o) => o.k));
    if (k >= it.k) continue;
    shrinkTo(it.cell, it.base, floor, k, true);
    it.k = k;
  }
  const overs = [];
  for (const cell of cells) {
    const over = downOf(cell);
    const wide = cell.scrollWidth - cell.clientWidth;
    if (over > 1 || wide > 1) {
      cell.classList.add('lec-cell-over');
      overs.push({ cell, over: over > 1 ? Math.round(over) : 0, height: cell.clientHeight, wide: wide > 1 ? Math.round(wide) : 0 });
    }
  }
  const fitted = tops.filter((it) => it.k < 1).map((it) => ({ cell: it.cell, n: percentOf(it.base, floor, it.k) })).filter((it) => it.n < 100);
  const wrapped = tops.filter((it) => it.cell.querySelector('pre.lec-wrap')).map((it) => it.cell);
  return { overs, fitted, wrapped };
}

/** 칸 밖의 것 (장 제목·머리말·배경·칸은 빼고) */
const flowOf = (section) => [...section.children].filter((el) => !el.matches(':is(h1, h2), .lec-cell, header, footer, .lec-slide-bg, .lec-eyebrow, .lec-links, .lec-tag, .lec-slide-tags, style, script'));

/** 장 전체: 그림·다이어그램·차트를 남은 높이에 맞추고, 칸 없는 장은 그래도 넘치면 칸 밖의 글을 줄인다. {over: 남은 넘침(px), n: 줄인 비율(%), wrapped: 코드 줄을 접었는지} */
function fitFlow(section) {
  const flow = flowOf(section);
  const floor = floorsOf(section);
  for (const el of flow) {
    unshrink(el);
    for (const pre of el.matches('pre') ? [el] : $$('pre.lec-wrap', el)) pre.classList.remove('lec-wrap');
  }
  unfitFigures($$(FIGS, section).filter((el) => el.classList.contains('lec-fit') && !el.closest('.lec-cell')));
  let over = section.scrollHeight - section.clientHeight;
  if (over > 1) {
    const scale = section.getBoundingClientRect().width / section.offsetWidth || 1;   // 화면의 줄인 크기 → 슬라이드 크기
    const height = (el) => el.getBoundingClientRect().height / scale;
    const figs = $$(FIGS, section).filter((el) => !el.closest('.lec-slide-bg, header, footer') && height(el) > 40)
      .sort((x, y) => height(y) - height(x));
    const least = section.clientHeight * 0.3;
    for (const el of figs) {
      const h = height(el);
      const want = Math.max(least, h - over - 6);
      if (want >= h - 1) continue;
      shrinkFigure(el, want, section);
      over = section.scrollHeight - section.clientHeight;
      if (over <= 1) break;
    }
  }
  let n = 100;
  if (!section.classList.contains('lec-grid') && flow.length) {
    const base = sizesOf(section, flow);
    const k = fitText(flow, () => Math.max(section.scrollHeight - section.clientHeight, sideOf(flow), 0), base, floor, false);
    if (k < 1) n = percentOf(base, floor, k);
  }
  const wrapped = flow.some((el) => el.matches('pre.lec-wrap') || el.querySelector('pre.lec-wrap'));
  return { over: section.scrollHeight - section.clientHeight, n, wrapped };
}

const lineOf = (el) => parseInt(el.dataset.lines || '', 10) || 0;

/** 잘못 쓴 칸·배치를 찾는다 — 글이 말없이 사라지지 않게. 고칠 것들 [{text, line}] */
function checkSlide(section) {
  const out = [];
  const add = (text, el = section.closest('.lec-slide-wrap')) => out.push({ text, line: lineOf(el) });
  if (section.dataset.warn) out.push(...JSON.parse(section.dataset.warn));
  if (section.dataset.layoutMiss) add(t("배치 '{name}' 이(가) 없습니다", { name: section.dataset.layoutMiss }));
  const cells = $$('.lec-cell', section).filter((c) => !c.closest('.lec-cell .lec-cell') || c.parentElement === section);
  for (const cell of cells) {
    cell.classList.remove('lec-cell-bad');
    if (cell.dataset.unclosed) {
      cell.classList.add('lec-cell-bad');
      add(t("칸 {name} 의 닫는 ::: 가 빠졌습니다", { name: cell.dataset.cell }), cell);
    }
  }
  if (section.classList.contains('lec-grid')) {
    const areas = (section.dataset.areas || '').split(' ').filter(Boolean);
    const names = new Set();
    for (const cell of cells) {
      if (cell.classList.contains('lec-at')) continue;
      if (names.has(cell.dataset.cell)) add(t('칸 {name} 이(가) 두 번 나옵니다 — 칸 이름은 장마다 하나만 씁니다', { name: cell.dataset.cell }), cell);
      if (cell.offsetLeft + cell.offsetWidth > section.clientWidth + 1) add(t('칸 {name} 이(가) 슬라이드 밖으로 나갑니다', { name: cell.dataset.cell }), cell);   // 열 폭의 합이 넘칠 때
      names.add(cell.dataset.cell);
      if (!areas.includes(cell.dataset.cell)) {
        cell.classList.add('lec-cell-bad');
        add(t('칸 {name} 이(가) 배치에 없습니다 — 배치의 칸: {areas}', { name: cell.dataset.cell || '?', areas: areas.join(' ') }), cell);
      }
    }
    for (const area of areas) if (!names.has(area)) add(t('칸 {name} 이(가) 비어 있습니다', { name: area }));
    const stray = [...section.children].filter((el) => !el.matches('.lec-cell, h1, h2, header, footer, .lec-slide-bg, .lec-eyebrow, .lec-links, style, script'));
    if (stray.length) add(t('칸 밖에 글이 있습니다 — 칸 안으로 옮기세요'), stray[0]);
    if ($$(':scope > :is(h1, h2)', section).length > 1) add(t('이 장에 제목이 둘입니다 — 제목은 하나만 씁니다'));
  }
  checkPlaced(section, cells.filter((c) => c.classList.contains('lec-at')), add);
  checkSmall(section, add);
  checkCharts(section, add);
  checkContrast(section, add);
  checkClipped(section, add);
  checkDiagrams(section, add);
  checkImages(section, add);
  checkMarks(section, add);
  drawLinks(section, add);
  return out;
}

/** 넘치지 않게 글자를 줄이다 읽을 수 없게 되는 것을 알린다. 읽는 자료(맨 앞 설정 reading: true)는 기준이 낮다. HTML 장의 글은 보지 않는다 */
function checkSmall(section, add) {
  const min = floorsOf(section);
  const smallest = (els) => Math.round(Math.min(Infinity, ...els.map((el) => parseFloat(getComputedStyle(el).fontSize) * 0.75)) * 10) / 10;
  // 주·자료 줄(lec-source)은 표 글 크기로 그린다 — 표의 기준으로 본다
  const table = smallest($$(':scope > .table-wrap table, :scope > .lec-exhibit > .table-wrap table, .lec-cell table, p.lec-source', section));
  const body = smallest($$(':scope > :is(p, ul, ol), :scope > .lec-exhibit > p, .lec-cell :is(p, li)', section)
    .filter((el) => !el.closest('table, blockquote, pre, svg, .diagram-error') && !el.matches('.lec-source') && el.textContent.trim()));   // Mermaid 의 글은 그림이다. 그리지 못한 그림의 까닭은 따로 점검에 나온다
  if (table < min.table) add(t('표가 {n}pt 로 작습니다 (기준 {min}pt)', { n: table, min: min.table }));
  if (body < min.body) add(t('본문이 {n}pt 로 작습니다 (기준 {min}pt)', { n: body, min: min.body }));
}

/** 차트 글자 — 장 위에 보이는 크기로 잰다 (그림을 줄였으면 그만큼 작다. 줄인 그림은 가로세로 가운데 덜 줄어드는 쪽으로 맞춰 그려진다). 표와 같은 기준 */
function checkCharts(section, add) {
  const min = floorsOf(section).table;
  const scale = section.getBoundingClientRect().width / section.offsetWidth || 1;
  for (const svg of $$('pre.lec-chart > svg', section)) {
    const vb = (svg.getAttribute('viewBox') || '').split(/[\s,]+/).map(Number);
    const box = svg.getBoundingClientRect();
    if (!(vb[2] > 0 && vb[3] > 0) || !box.width || svg.closest('.lec-slide-bg')) continue;
    const k = Math.min(box.width / scale / vb[2], box.height / scale / vb[3]);
    const sizes = $$('text', svg).filter((el) => el.textContent.trim()).map((el) => parseFloat(getComputedStyle(el).fontSize)).filter((v) => v > 0);
    if (!sizes.length) continue;
    const pt = Math.round(Math.min(...sizes) * k * 0.75 * 10) / 10;
    if (pt < min) add(t('차트 글자가 {n}pt 로 작습니다 (기준 {min}pt)', { n: pt, min }), svg.closest('[data-lines]') || undefined);
  }
  checkNarrow(section, add);
}

// 좁은 차트 (D240): 장 위의 크기(슬라이드 px)가 이보다 작으면 축·막대를 읽기 어렵다. 범례는 그림의 이 비율을 넘으면 그래프 자리를 먹는다
const NARROW_H = 150;
const NARROW_W = 240;
/** 원·도넛 차트는 축이 없어 작아도 읽힌다 — 예제 대시보드의 도넛(폭 226px·높이 123px)이 멀쩡했다. 둘 다 이 아래일 때만 */
const NARROW_ROUND = 100;
const LEGEND_SHARE = 0.4;

/** 칸의 차트가 납작하거나 좁은지, 범례가 그림을 먹는지 — 글자 크기(checkCharts)와 따로 본다. 범례는 표시가 있는 Vega(-Lite)·Plotly 만 */
function checkNarrow(section, add) {
  const scale = section.getBoundingClientRect().width / section.offsetWidth || 1;
  for (const svg of $$('pre.lec-chart > svg', section)) {
    if (svg.closest('.lec-slide-bg') || !svg.closest('.lec-cell')) continue;   // 칸 없는 장의 차트는 장의 30% 아래로 줄지 않는다 (fitFlow)
    const box = svg.getBoundingClientRect();
    if (!box.width || !box.height) continue;
    const at = svg.closest('[data-lines]') || undefined;
    const [w, h] = [Math.round(box.width / scale), Math.round(box.height / scale)];
    const round = !!svg.querySelector('.mark-arc, .pielayer');   // Vega 의 arc 표시 · Plotly 의 pie
    const [minH, minW] = round ? [NARROW_ROUND, NARROW_ROUND] : [NARROW_H, NARROW_W];
    if (h < minH) add(t('차트가 납작합니다 (높이 {n}px, 기준 {min}px)', { n: h, min: minH }), at);
    else if (w < minW) add(t('차트가 좁습니다 (폭 {n}px, 기준 {min}px)', { n: w, min: minW }), at);
    const legend = svg.querySelector('.role-legend, g.legend');
    if (!legend) continue;
    const r = legend.getBoundingClientRect();
    const share = (r.width * r.height) / (box.width * box.height);
    if (share > LEGEND_SHARE) add(t('차트의 범례가 그림의 {n}% 를 차지합니다', { n: Math.round(share * 100) }), at);
  }
}

const LINK = /^\s*([\p{L}\p{N}_-]+?)\s*(<>|>|--)\s*([\p{L}\p{N}_-]+)\s*$/u;
const SVG = 'http://www.w3.org/2000/svg';

/** 칸 a 의 가운데에서 칸 b 의 가운데로 가는 선이 a 의 테두리를 나가는 곳 */
function edgeOf(a, b) {
  const [cx, cy] = [a.x + a.w / 2, a.y + a.h / 2];
  const [dx, dy] = [b.x + b.w / 2 - cx, b.y + b.h / 2 - cy];
  const k = Math.min(dx ? a.w / 2 / Math.abs(dx) : Infinity, dy ? a.h / 2 / Math.abs(dy) : Infinity);
  return [cx + dx * k, cy + dy * k];
}

/** 화살촉: 끝 tip 에서 from 쪽으로 */
function arrowHead(tip, from) {
  const size = 11;
  const len = Math.hypot(tip[0] - from[0], tip[1] - from[1]) || 1;
  const [ux, uy] = [(tip[0] - from[0]) / len, (tip[1] - from[1]) / len];
  const [bx, by] = [tip[0] - ux * size, tip[1] - uy * size];
  const head = document.createElementNS(SVG, 'polygon');
  head.setAttribute('points', `${tip[0]},${tip[1]} ${bx - uy * size * 0.5},${by + ux * size * 0.5} ${bx + uy * size * 0.5},${by - ux * size * 0.5}`);
  return head;
}

/** <!-- links: a>hub, b<>c, d--e --> — 칸 사이의 선. 칸의 글은 그대로 한 줄 편집이 된다. 칸의 자리가 정해진 뒤에 그린다 */
function drawLinks(section, add) {
  section.querySelector(':scope > .lec-links')?.remove();
  const spec = section.dataset.links;
  if (!spec) return;
  const svg = document.createElementNS(SVG, 'svg');
  svg.classList.add('lec-links');
  svg.setAttribute('width', String(section.offsetWidth));
  svg.setAttribute('height', String(section.offsetHeight));
  const boxOf = (name) => {
    const cell = $$('.lec-cell', section).find((c) => c.dataset.cell === name);
    return cell && { x: cell.offsetLeft, y: cell.offsetTop, w: cell.offsetWidth, h: cell.offsetHeight };
  };
  for (const part of spec.split(',').filter((x) => x.trim())) {
    const m = LINK.exec(part);
    if (!m) {
      add(t('선을 읽지 못했습니다: {text}', { text: part.trim() }));
      continue;
    }
    const [from, to] = [boxOf(m[1]), boxOf(m[3])];
    if (!from || !to) {
      add(t('선의 칸 {name} 이(가) 없습니다', { name: from ? m[3] : m[1] }));
      continue;
    }
    if (m[1] === m[3]) {
      add(t('선의 양쪽이 같은 칸입니다: {name}', { name: m[1] }));
      continue;
    }
    const [p, q] = [edgeOf(from, to), edgeOf(to, from)];
    const line = document.createElementNS(SVG, 'line');
    for (const [key, value] of [['x1', p[0]], ['y1', p[1]], ['x2', q[0]], ['y2', q[1]]]) line.setAttribute(key, String(value));
    svg.append(line);
    if (m[2] !== '--') svg.append(arrowHead(q, p));
    if (m[2] === '<>') svg.append(arrowHead(p, q));
  }
  section.prepend(svg);
}

/** 두 상자가 겹친 넓이 ÷ 작은 상자의 넓이 */
function overlap(a, b) {
  const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return w > 0 && h > 0 ? (w * h) / Math.max(1, Math.min(a.width * a.height, b.width * b.height)) : 0;
}

/** 자리 칸(at)은 글이 넘쳐도 서로 가릴 뿐 넘침으로 잡히지 않는다 — 겹침과 슬라이드 밖을 따로 본다 */
function checkPlaced(section, placed, add) {
  if (!placed.length) return;
  const slide = section.getBoundingClientRect();
  const heads = $$(':scope > :is(h1, h2)', section).map((h) => {
    const r = document.createRange();
    r.selectNodeContents(h);
    return r.getBoundingClientRect();
  });
  const boxes = placed.map((c) => c.getBoundingClientRect());
  placed.forEach((cell, i) => {
    const box = boxes[i];
    if (box.right > slide.right + 1 || box.bottom > slide.bottom + 1) add(t('칸 {name} 이(가) 슬라이드 밖으로 나갑니다', { name: cell.dataset.cell }), cell);
    if (heads.some((h) => overlap(box, h) > 0)) add(t('칸 {name} 이(가) 제목과 겹칩니다', { name: cell.dataset.cell }), cell);
    for (let j = i + 1; j < placed.length; j++) {
      if (overlap(box, boxes[j]) > 0.1) add(t('칸 {a} 과(와) 칸 {b} 이(가) 겹칩니다', { a: cell.dataset.cell, b: placed[j].dataset.cell }), cell);
    }
  });
}

/**
 * 넘치면 그림·다이어그램부터 남은 높이에 맞춰 줄이고(차트는 그 높이로 다시 그린다), 그래도 넘치면 글을 바닥 크기까지 줄인다 (D188).
 * 그래도 넘치면 틀에 '넘침' 표시 (글은 잘린다). 글을 줄인 장은 wrap.dataset.fitted 에 — 점검 목록에만 나오고 틀에 표시하지 않는다
 */
export function fitSlide(section) {
  const wrap = section.closest('.lec-slide-wrap');
  if (!wrap) return;
  const { overs, fitted, wrapped } = fitCells(section);
  const flow = fitFlow(section);
  const issues = checkSlide(section);
  for (const c of overs) {
    if (c.over) issues.push({ text: t('칸 {name} 이(가) {over}px 넘칩니다 (칸 높이 {height}px)', { name: c.cell.dataset.cell, over: c.over, height: c.height }), line: lineOf(c.cell) });
    if (c.wide) issues.push({ text: t('칸 {name} 이(가) 옆으로 {over}px 넘칩니다', { name: c.cell.dataset.cell, over: c.wide }), line: lineOf(c.cell) });
  }
  const over = flow.over;
  if (over > 1) issues.push({ text: t('아래가 {over}px 잘렸습니다', { over: Math.round(over) }), line: lineOf(wrap) });
  const notes = [];
  const byPercent = new Map();
  for (const it of fitted) byPercent.set(it.n, [...(byPercent.get(it.n) || []), it.cell]);
  for (const [n, cells] of byPercent) notes.push({ text: t('칸 {names} 의 글을 {n}% 로 줄였습니다', { names: cells.map((c) => c.dataset.cell).join('·'), n }), line: lineOf(cells[0]) });
  if (flow.n < 100) notes.push({ text: t('글을 {n}% 로 줄였습니다', { n: flow.n }), line: lineOf(wrap) });
  if (wrapped.length) notes.push({ text: t('칸 {names} 의 코드 줄을 접었습니다', { names: wrapped.map((c) => c.dataset.cell).join('·') }), line: lineOf(wrapped[0]) });
  if (flow.wrapped) notes.push({ text: t('코드 줄을 접었습니다'), line: lineOf(wrap) });
  if (notes.length) wrap.dataset.fitted = JSON.stringify(notes);
  else delete wrap.dataset.fitted;
  if (issues.length > 12) issues.splice(12, Infinity, { text: t('이 장에 {n}건이 더 있습니다', { n: issues.length - 12 }), line: lineOf(wrap) });   // 목록과 터미널로 보낼 글이 수백 줄이 되지 않게
  const frame = wrap.querySelector('.lec-slide-frame');
  wrap.classList.toggle('lec-over', issues.length > 0);
  if (issues.length) {
    frame.dataset.over = issues.length > 1 ? t('{text} 외 {n}건', { text: issues[0].text, n: issues.length - 1 }) : issues[0].text;
    wrap.dataset.issues = JSON.stringify(issues);
  } else {
    delete frame.dataset.over;
    delete wrap.dataset.issues;
  }
  if (section.isConnected && !section.closest('.lec-stage')) emit('deck-checked');
}

/** 구조 보기(slidetools.js)의 꼬리표 자리: 칸 머리 줄과 장의 주석 줄 — 글은 켤 때 넣는다 (꺼 둔 동안은 찾기·줄 단위에 들지 않게) */
function addTags(root, text) {
  const lines = text.split(/\r?\n/);
  const tag = (n) => {
    const el = document.createElement('span');
    el.className = 'lec-tag';
    el.dataset.tagLine = String(n);
    el.dataset.tag = lines[n - 1] ?? '';
    return el;
  };
  for (const cell of $$('.lec-cell[data-lines]', root)) cell.prepend(tag(parseInt(cell.dataset.lines, 10)));
  for (const wrap of $$('.lec-slide-wrap', root)) {
    const [a, b] = wrap.dataset.lines.split('-').map(Number);
    const strip = document.createElement('div');
    strip.className = 'lec-slide-tags';
    let fence = '';
    for (let n = a; n <= b; n++) {
      const s = lines[n - 1] ?? '';
      const f = /^\s*(`{3,}|~{3,})/.exec(s);
      if (f && (!fence || f[1][0] === fence)) fence = fence ? '' : f[1][0];
      else if (!fence && /^\s*<!--.*-->\s*$/.test(s)) strip.append(tag(n));
    }
    if (strip.children.length) wrap.prepend(strip);
  }
}

/** 렌더링 뒤 다듬기 (그림은 enhance 가 불러오기 시작한 뒤): 배경 그림, 그림 크기, style: CSS, 구조 보기 꼬리표 자리, 이 장부터 발표 버튼 */
export function prepareDeck(root, deck, text = '') {
  // 문서가 심은 슬라이드 틀·꼬리표는 앱의 것이 아니다 — 장 범위·점검 글·저장할 줄을 그것에서 읽지 않게 표시를 뗀다
  for (const el of $$('.lec-slide-wrap, .lec-slide', root)) {
    if (el.dataset.key !== deck.key) el.classList.remove('lec-slide-wrap', 'lec-slide');
  }
  for (const el of $$('.lec-tag, .lec-slide-tags, .lec-links', root)) el.remove();
  const addCss = (css, page = 0) => {
    const st = document.createElement('style');
    st.className = 'lec-deck-style';
    st.textContent = scopedCss(css, deck.id, page);
    root.prepend(st);
  };
  if (deck.style) addCss(deck.style);
  for (const [page, css] of Object.entries(deck.slideCss)) addCss(css, Number(page));
  addTags(root, text);
  for (const section of $$('.lec-slide', root)) {
    if (!section.classList.contains('lec-grid') && section.querySelector(':scope > .lec-at')) section.classList.add('lec-free');   // 자리 칸만 있는 장: 제목은 위에
    moveBackgrounds(section);
    sizeImages(section);
    for (const img of $$('img', section)) {
      img.loading = 'eager';   // 화면 밖 무대에서도 불러와야 넘침을 잴 수 있다
      if (!img.complete) {
        img.addEventListener('load', () => fitSlide(section), { once: true });
        img.addEventListener('error', () => fitSlide(section), { once: true });
      }
    }
  }
  for (const notes of $$('.lec-slide-notes', root)) notes.dataset.label = t('발표자 노트');
  for (const wrap of $$('.lec-slide-wrap', root)) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'lec-slide-play';
    btn.title = t('이 장부터 발표');
    btn.setAttribute('aria-label', btn.title);
    btn.innerHTML = '<svg aria-hidden="true"><use href="#i-play"/></svg>';
    wrap.querySelector('.lec-slide-frame').append(btn);
  }
}

/** 다이어그램·차트를 그린 뒤 (무대에 붙어 있어 크기를 잴 수 있을 때): Mermaid 를 키우고(차트는 charts.js 가 키워 그린다) 넘침을 맞춘다 */
export function fitDeck(root) {
  for (const svg of $$('.lec-slide pre.mermaid > svg', root)) {
    if (svg.dataset.zoomed) continue;   // 다시 그릴 때 옮겨 온 그림 (mermaid.js — D243)은 한 번만 키운다
    const natural = parseFloat(svg.style.maxWidth);
    if (!natural) continue;
    svg.dataset.natural = svg.style.maxWidth;
    svg.dataset.zoomed = '1';
    svg.style.maxWidth = `${Math.round(natural * SLIDE_ZOOM)}px`;
  }
  for (const section of $$('.lec-slide', root)) fitSlide(section);
}

// ---- 화면 폭에 맞춰 줄이기 ----------------------------------------------------------------------------

/** 슬라이드(1280×720 등)를 틀 폭에 맞춰 줄이는 배율 — 칸의 본문에 --slide-scale 로 */
export function applyScale(view) {
  const frame = view.querySelector(':scope > .lec-slide-wrap .lec-slide-frame');
  const section = frame?.querySelector('.lec-slide');
  if (!frame || !section || !section.offsetWidth) {
    view.style.removeProperty('--slide-scale');
    return;
  }
  view.style.setProperty('--slide-scale', String(frame.clientWidth / section.offsetWidth));
  emit('slide-scale', view);   // 상태줄의 '화면 N%' (slidetools.js, D240)
}

let resizer = null;

/** 칸에 그린 뒤: 배율을 정하고 폭이 바뀔 때마다 다시 */
export function showDeck(pane) {
  applyScale(pane.view);
  resizer ||= new ResizeObserver((entries) => {
    for (const e of entries) if (e.target.classList.contains('lec-deck')) applyScale(e.target);
  });
  resizer.observe(pane.view);
}

// ---- 상태줄: 슬라이드 ↔ 문서, 발표 -------------------------------------------------------------------------

/** 지금 화면 위쪽의 슬라이드 번호 (0부터) */
export function slideAtTop(pane = S.pane) {
  const wraps = $$(':scope > .lec-slide-wrap', pane.view);
  const box = pane.scroller.getBoundingClientRect();
  let found = 0;
  wraps.forEach((w, i) => {
    if (w.getBoundingClientRect().top <= box.top + box.height * 0.4) found = i;
  });
  return found;
}

function updateButtons() {
  const view = S.pane?.view;
  const marp = !!view?.classList.contains('lec-marp');
  const deck = marp && view.classList.contains('lec-deck');
  const toggle = $('#lec-st-slides');
  toggle.hidden = !marp;
  toggle.querySelector('span').textContent = deck ? t('문서로 보기') : t('슬라이드로 보기');
  toggle.title = deck ? t('보통 문서처럼 이어서 보기') : t('슬라이드로 보기 — Lectern 슬라이드 (marp: true)');
  $('#lec-st-present').hidden = !deck;
  $('#lec-st-pptx').hidden = !deck;
  $('#lec-st-html').hidden = !deck;
  emit('deck-shown', deck);
}

let keepLine = null;   // 슬라이드 ↔ 문서를 바꾼 뒤 같은 원문 줄을 화면 위에 두려고 {pane, line}

function toggleSlides() {
  const pane = S.pane;
  const path = pane?.current?.path;
  if (!pane?.view.classList.contains('lec-marp') || !path) return;
  const key = `${pane.tab.id}:${path}`;
  const top = pane.scroller.getBoundingClientRect().top;
  keepLine = { pane, line: lineOfY(marksOf(pane), top + 8, top) };
  if (asDocument.has(key)) asDocument.delete(key);
  else asDocument.add(key);
  emit('refresh-view', pane);
}

export function initSlides() {
  $('#lec-st-slides').addEventListener('click', toggleSlides);
  on('rendered', (pane) => {
    if (keepLine?.pane === pane) {
      const top = pane.scroller.getBoundingClientRect().top;
      const y = yOfLine(marksOf(pane), keepLine.line, top);
      if (y != null) pane.scroller.scrollTop += y - top - 8;
      keepLine = null;
    }
    if (pane === S.pane) updateButtons();
  });
  on('pane', updateButtons);
}
