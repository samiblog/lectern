// 마인드맵 스타일 (D263): 문서의 마인드맵 보기(docmap.js)를 어떤 모양으로 볼지 — 열여섯 가지를 미리 만들어 두고 고른다 (9~16 은 D268).
//
// - 바탕이 되는 것은 문서에서 물려받는다: 글꼴·바탕·글자색은 문서 스타일(밝은·어두운·내 스타일), 여러 색은 색 조합(D213 — 문서의 '<!-- 도해: 색 2 -->' > 설정).
//   여기서 정하는 것은 그 색을 어디에 얼마나 쓰는지 — 수준마다·가지마다의 글자·바탕·테두리·굵기와 선의 색·폭.
// - 글자와 그 바탕의 대비는 계산해서 지킨다 (글 4.5:1, 선 3:1 — legible). 어느 문서 스타일·색 조합과 만나도 읽힌다 (tools/edges/mapstyles.py 가 모두 잰다).
// - 문서에는 쓰지 않는다. 고른 것은 설정 docmap_style 하나 (모든 문서에). 번호는 바꾸지 않는다 — 새 스타일은 뒤에 붙인다 (config.DOCMAP_STYLES 가 수를 안다).

import { S } from './store.js';
import { palette, defaultColors, docMarks, mix, rgbOf } from './diagramstyles.js';
import { html } from './html.js';
import { t } from './i18n.js';

export const LINE = '#9a9a9a';   // '기본' 의 선·동그라미 — 폴더 개요의 마인드맵과 같은 회색 하나

// ---- 색 -------------------------------------------------------------------------------------------

const lum = (c) => {
  const [r, g, b] = (rgbOf(c) ?? [128, 128, 128]).map((v) => { const x = v / 255; return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
/** 두 색의 대비 (WCAG — 1~21) */
export function contrast(a, b) {
  const [x, y] = [lum(a), lum(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}
/** 바탕 on 위에서 대비가 min 이상이 될 때까지 c 를 검은색이나 흰색 쪽으로 */
function legible(c, on, min) {
  const to = contrast('#000000', on) > contrast('#ffffff', on) ? '#000000' : '#ffffff';
  for (let k = 1; k > 0; k -= 0.06) {
    const x = mix(c, to, k);
    if (contrast(x, on) >= min) return x;
  }
  return to;
}
const chroma = (c) => { const x = rgbOf(c) ?? [0, 0, 0]; return Math.max(...x) - Math.min(...x); };
const apart = (a, b) => { const [x, y] = [rgbOf(a) ?? [0, 0, 0], rgbOf(b) ?? [0, 0, 0]]; return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]); };

/** 문서 스타일과 색 조합 → 마인드맵이 쓰는 색 */
function colorsOf(c) {
  const p = palette(c);
  const strong = chroma(p.border) >= 40 ? p.border : p.title;
  const first = chroma(p.border) >= 40 ? p.border : p.dark ? '#58a6ff' : '#2f6fb3';
  const hues = p.series ?? [first, ...p.zones.filter((x) => apart(x, first) > 70)];
  // 수준의 색 — 위아래 수준이 서로 갈리고 튀지 않는 차례 (색 조합이 있으면 그 차례 그대로)
  const levels = p.series ? hues.slice(1) : [p.zones[1], p.zones[4], p.zones[2], p.zones[3]].filter((x) => apart(x, strong) > 60);
  return { dark: p.dark, bg: p.bg, text: p.text, title: p.title, line: p.line, strong, hues, levels };
}

/** 채운 상자 — 글자는 흰색과 진한 색 가운데 잘 읽히는 쪽, 모자라면 바탕을 더 진하게(옅게) */
function solid(c) {
  const fg = contrast('#ffffff', c) >= 3 || contrast('#ffffff', c) > contrast('#17202a', c) ? '#ffffff' : '#17202a';
  return { bg: legible(c, fg, 4.6), fg };
}
/** 옅게 칠한 상자 — 그 색 k 만큼, 글자는 그 색을 읽히게 */
function tint(c, on, k, text = c) {
  const bg = mix(c, on, k);
  return { bg, fg: legible(text, bg, 4.6) };
}

// ---- 스타일 표 -------------------------------------------------------------------------------------
// node(d, c, head, p): 수준 d(0 이 가운데)·가지 색 c·제목인지 → {bg, fg, bd(테두리), bar(왼쪽 띠), hl(형광펜 — 줄의 아래쪽만), r(모서리), weight, size, shadow}. 적지 않은 것은 문서 스타일 그대로.
// line(d, c, p)·width(d): 그 가지로 들어오는 선. canvas(p): 바탕 — 없으면 문서의 바탕. ink(p): 바탕이 문서와 다른 색일 때의 글자색 (모자라면 mapLook 이 더 읽히게)

const at = (list, d) => list[Math.min(d, list.length - 1)];
/** 문서의 바탕보다 조금 눌린 바탕 — 그 위의 카드·쪽지가 떠 보인다 */
const desk = (p) => mix(p.text, p.bg, p.dark ? 0.02 : 0.055);

const STYLES = [
  { key: 'plain', name: t('기본'), tip: t('문서와 가장 닮은 모양 — 회색 선, 제목만 굵게'),
    node: (d, c, head, p) => (head ? { fg: legible(p.title, p.canvas, 5.5) } : {}), line: () => LINE, width: () => 1.5 },
  { key: 'branch', name: t('가지별 색'), tip: t('큰 절마다 다른 색 — 어느 절의 글인지 선을 따라 보인다'),
    node: (d, c, head, p) => (d === 0 ? { ...solid(p.strong), weight: 700 } : head ? { fg: legible(c, p.canvas, 4.6), weight: d === 1 ? 700 : 600, size: at([0, 15.5, 14.5, 14], d) } : {}),
    line: (d, c, p) => legible(c, p.canvas, 3), width: (d) => at([3, 3, 2.2, 1.6, 1.3], d) },
  { key: 'level', name: t('수준별 색'), tip: t('깊이마다 다른 색의 상자 — 같은 색이면 같은 수준'),
    node: (d, c, head, p) => (d === 0 ? { ...solid(p.strong), weight: 700 } : d === 1 ? { ...solid(p.level(1)), weight: 700 } : { ...tint(p.level(d), p.canvas, d === 2 ? 0.22 : 0.15, head ? p.level(d) : p.text), ...(head ? { weight: 600 } : {}) }),
    line: (d, c, p) => legible(p.level(d), p.canvas, 3), width: (d) => at([2.4, 2.4, 1.8, 1.4], d) },
  { key: 'shade', name: t('농담'), tip: t('문서의 강조색 하나로 — 위 수준일수록 진하다. 흑백 인쇄·차분한 보고서에'),
    node: (d, c, head, p) => (d === 0 ? { ...solid(p.strong), weight: 700 } : d === 1 ? { ...tint(p.strong, p.canvas, 0.42), weight: 700 } : { ...tint(p.strong, p.canvas, at([0, 0, 0.2, 0.1, 0.05], d), p.text), ...(head ? { weight: 600 } : {}) }),
    line: (d, c, p) => legible(mix(p.strong, p.canvas, 0.6), p.canvas, 3), width: (d) => at([2.4, 2.4, 1.8, 1.4], d) },
  { key: 'zone', name: t('가지별 바탕'), tip: t('큰 절마다 옅은 바탕색 — 절끼리 한눈에 묶여 보인다'),
    node: (d, c, head, p) => (d === 0 ? { ...solid(p.strong), weight: 700 } : d === 1 && head ? { ...solid(c), weight: 700 } : { ...tint(c, p.canvas, head ? 0.26 : 0.12, p.text), ...(head ? { weight: 600 } : {}) }),
    line: (d, c, p) => legible(c, p.canvas, 3), width: (d) => at([2, 2, 1.5, 1.2], d) },
  { key: 'card', name: t('카드'), tip: t('점 찍힌 바탕 위의 흰 카드 — 가지 하나하나가 또렷하다'), dots: true,
    canvas: desk,
    node: (d, c, head, p) => {
      const bg = p.dark ? mix('#ffffff', p.bg, 0.07) : mix('#ffffff', p.bg, 0.75);
      if (d === 0) return { ...solid(p.strong), weight: 700, shadow: true };
      return { bg, fg: legible(head ? p.title : p.text, bg, 4.6), bd: head ? legible(p.strong, p.canvas, 3) : mix(p.line, p.canvas, 0.45), shadow: true, ...(head ? { weight: d === 1 ? 700 : 600 } : {}) };
    },
    line: (d, c, p) => legible(mix(p.line, p.canvas, 0.8), p.canvas, 3), width: () => 1.5 },
  { key: 'bold', name: t('굵기'), tip: t('색 없이 글자의 크기와 굵기로만 수준을 — 위 수준일수록 크고 굵다'),
    node: (d, c, head, p) => ({ weight: at([800, 800, 700, 500, 400], head ? d : Math.max(d, 3)), size: at([20, 17, 15, 14, 13], head ? d : Math.max(d, 3)), fg: legible(head ? p.title : p.text, p.canvas, 7) }),
    line: (d, c, p) => mix(p.text, p.canvas, 0.78), width: (d) => at([4, 4, 2.4, 1.4, 1], d) },
  { key: 'board', name: t('진한 바탕'), tip: t('어두운 바탕에 밝은 글 — 발표나 화면 공유에. 문서의 글은 그대로'),
    canvas: (p) => (p.dark ? mix(p.bg, '#000000', 0.5) : legible(mix(p.title, '#0d1218', 0.4), '#ffffff', 13)),
    node: (d, c, head, p) => (d === 0 ? { bg: '#ffffff', fg: legible(p.dark ? p.bg : p.canvas, '#ffffff', 7), weight: 700 } : head ? { fg: legible(mix(c, '#ffffff', 0.75), p.canvas, 5.5), weight: d === 1 ? 700 : 600, size: at([0, 15.5, 14.5, 14], d) } : { fg: '#e6ebf1' }),
    line: (d, c, p) => legible(mix(c, '#ffffff', 0.85), p.canvas, 3.2), width: (d) => at([2.6, 2.6, 2, 1.5, 1.2], d) },
  { key: 'trunk', name: t('굵은 줄기'), tip: t('줄기는 굵고 끝으로 갈수록 가늘다 — 보고서가 몇 갈래로 나뉘는지 먼저 보인다'),
    node: (d, c, head, p) => (d === 0 ? { ...solid(p.strong), weight: 800, size: 17, r: 14 } : head ? { fg: legible(c, p.canvas, 4.6), weight: at([0, 800, 700, 600], d), size: at([0, 16, 14.5, 14], d) } : {}),
    line: (d, c, p) => legible(d ? c : p.strong, p.canvas, 3), width: (d) => at([7, 7, 4.4, 2.4, 1.4], d) },
  { key: 'pill', name: t('둥근 테두리'), tip: t('바탕은 비우고 가지 색 테두리만 — 가볍고 글이 또렷하다'),
    node: (d, c, head, p) => (d === 0 ? { ...solid(p.strong), weight: 700, r: 16 } : { bg: p.canvas, fg: legible(head ? c : p.text, p.canvas, 4.6), bd: legible(head ? c : mix(c, p.canvas, 0.55), p.canvas, head ? 3 : 1.6), r: 13, ...(head ? { weight: d === 1 ? 700 : 600 } : {}) }),
    line: (d, c, p) => legible(c, p.canvas, 3), width: (d) => at([2, 2, 1.5, 1.2], d) },
  { key: 'bar', name: t('왼쪽 띠'), tip: t('글 왼쪽에 가지 색의 띠 — 색은 적게 쓰면서 어느 절인지 알린다'),
    node: (d, c, head, p) => (d === 0 ? { ...solid(p.strong), weight: 700, r: 2 } : { bg: mix(p.text, p.canvas, 0.05), fg: legible(head ? p.title : p.text, mix(p.text, p.canvas, 0.05), 5), bar: legible(c, p.canvas, 3), r: 2, ...(head ? { weight: d === 1 ? 700 : 600 } : {}) }),
    line: (d, c, p) => legible(mix(p.line, p.canvas, 0.8), p.canvas, 3), width: (d) => at([1.8, 1.8, 1.4, 1.2], d) },
  { key: 'marker', name: t('형광펜'), tip: t('제목에만 형광펜을 — 손으로 줄 친 자료처럼 제목부터 읽힌다'),
    node: (d, c, head, p) => {
      if (d === 0) return { ...solid(p.strong), weight: 700, r: 4 };
      if (!head) return {};
      const ink = p.dark ? p.text : p.title;
      let k = p.dark ? 0.42 : 0.34;   // 글자의 반은 바탕, 반은 형광 위에 놓인다 — 둘 다에서 읽히게 형광을 옅게 한다
      while (k > 0.12 && contrast(ink, mix(c, p.canvas, k)) < 4.6) k -= 0.03;
      const hl = mix(c, p.canvas, k);
      return { hl, fg: legible(ink, hl, 4.6), weight: d === 1 ? 700 : 600, size: at([0, 15.5, 14.5, 14], d) };
    },
    line: (d, c, p) => legible(LINE, p.canvas, 3), width: () => 1.4 },
  { key: 'note', name: t('쪽지'), tip: t('절마다 다른 색의 붙임쪽지 — 회의에서 함께 보며 이야기할 때'),
    canvas: desk,
    node: (d, c, head, p) => {
      const s = d === 0 ? solid(p.strong) : tint(c, '#ffffff', head ? 0.36 : 0.18, '#2a2f36');
      return { ...s, r: 2, shadow: true, ...(head ? { weight: d < 2 ? 700 : 600 } : {}) };
    },
    line: (d, c, p) => legible(mix(p.line, p.canvas, 0.8), p.canvas, 3), width: () => 1.4 },
  { key: 'ink', name: t('먹'), tip: t('검은 상자와 검은 선 — 흑백으로 인쇄하거나 복사해도 수준이 남는다'),
    node: (d, c, head, p) => {
      const ink = legible(p.text, p.canvas, 9);
      return !head && d ? {} : d < 2 ? { bg: ink, fg: legible(p.canvas, ink, 7), weight: 700, r: 0 } : { bg: p.canvas, fg: ink, bd: d === 2 ? ink : legible(mix(ink, p.canvas, 0.5), p.canvas, 3), weight: 600, r: 0 };
    },
    line: (d, c, p) => legible(p.text, p.canvas, 9), width: (d) => at([2.2, 2.2, 1.4, 1], d) },
  { key: 'leaf', name: t('내용 강조'), tip: t('제목은 작고 옅게, 글은 색 상자로 — 근거와 숫자를 훑을 때'),
    node: (d, c, head, p) => (d === 0 ? { fg: legible(p.title, p.canvas, 5.5), weight: 700, size: 14.5 } : head ? { fg: legible(mix(p.text, p.canvas, 0.6), p.canvas, 4.6), weight: 600, size: at([0, 13, 12.5], d) } : { ...tint(c, p.canvas, 0.24, p.text), weight: 500, r: 8 }),
    line: (d, c, p) => legible(mix(c, p.canvas, 0.7), p.canvas, 3), width: () => 1.3 },
  { key: 'paper', name: t('종이'), tip: t('누런 종이에 갈색 잉크 — 오래 읽어도 눈이 편하다'),
    canvas: (p) => (p.dark ? mix('#3b2f20', p.bg, 0.7) : '#f7efdf'), ink: (p) => (p.dark ? '#efe4d0' : '#3d3125'),
    node: (d, c, head, p) => {
      const brown = p.dark ? '#d9a066' : '#7d421c';
      if (d === 0) return { bg: mix(brown, p.canvas, 0.14), fg: legible(brown, mix(brown, p.canvas, 0.14), 5), bd: legible(brown, p.canvas, 3), weight: 700, r: 3 };
      return head ? { fg: legible(brown, p.canvas, 5), weight: d === 1 ? 700 : 600, size: at([0, 15.5, 14.5, 14], d) } : {};
    },
    line: (d, c, p) => legible(p.dark ? '#a5825a' : '#a07c52', p.canvas, 3), width: (d) => at([2.4, 2.4, 1.7, 1.2], d) },
];

/** 고를 수 있는 스타일 [{n, key, name, tip}] */
export const mapStyles = () => STYLES.map(({ key, name, tip }, i) => ({ n: i + 1, key, name, tip }));

/** 설정의 번호 (없는 번호면 1) */
export const mapStyle = () => (STYLES[Number(S.config.docmap_style) - 1] ? Number(S.config.docmap_style) : 1);

/** 이 문서의 색 조합 번호 — 문서의 기본 줄 > 설정 */
export const schemeOf = (lines) => docMarks(lines.join('\n')).colors || defaultColors();

/**
 * 스타일 n 을 지금 문서 스타일·색 조합 c 로 — {n, key, dots, canvas, vars, node(d, b, head), line(d, b), width(d), sig}.
 * b: 가지 번호 (0부터, 큰 절마다. 절에 들지 않는 글은 -1 — 회색)
 */
export function mapLook(n, c = 1) {
  const style = STYLES[n - 1] ?? STYLES[0];
  const p = /** @type {any} */ (colorsOf(c));
  p.canvas = style.canvas?.(p) ?? p.bg;
  p.hue = (i) => p.hues[((i % p.hues.length) + p.hues.length) % p.hues.length];
  p.level = (d) => p.levels[(d - 1) % p.levels.length];
  const colorOf = (b) => (b < 0 ? p.line : p.hue(b));
  const night = !p.dark && lum(p.canvas) < 0.2;   // 밝은 문서에 어두운 바탕 — 마인드맵 안에서 쓰는 앱의 색도 어두운 쪽으로
  const own = style.ink?.(p);   // 바탕이 문서와 다른 색 — 앱의 색도 그 위의 것으로
  const text = legible(own ?? p.text, p.canvas, 7);
  const soft = (k) => mix(own ? text : '#ffffff', p.canvas, k);
  const vars = {
    '--dm-canvas': p.canvas, '--markmap-circle-open-bg': p.canvas, '--dm-ring': legible(p.strong, p.canvas, 3),
    ...(night || own || style.key === 'board' ? { '--md-bg': p.canvas, '--md-fg': text, '--md-muted': mix(text, p.canvas, 0.78), '--ui-fg': text, '--ui-muted': mix(text, p.canvas, 0.78), '--ui-faint': mix(text, p.canvas, 0.62),
      '--ui-hover': soft(0.14), '--ui-border': soft(0.3), '--dm-ring': own ? text : '#ffffff' } : {}),
    ...(style.dots ? { '--dm-dot': mix(p.text, p.canvas, 0.2) } : {}),
  };
  return {
    n: STYLES.indexOf(style) + 1, key: style.key, dots: !!style.dots, canvas: p.canvas, text, vars,
    node: (d, b, head) => style.node(d, colorOf(b), head, p),
    line: (d, b) => style.line(d, colorOf(b), p),
    width: (d) => style.width(d),
    sig: JSON.stringify([style.key, p.dark, p.bg, p.text, p.title, p.line, p.strong, p.hues, p.levels]),
  };
}

/** 가지의 모양 → 인라인 CSS 변수 (값은 이 모듈이 계산한 색과 숫자뿐이다) */
export function nodeCss({ bg, fg, bd, bar, hl, r, weight, size, shadow }) {
  return [bar && `--n-bar:${bar}`, hl && `--n-hl:${hl}`, r != null && `--n-r:${r}px`, bg && `--n-bg:${bg}`, fg && `--n-fg:${fg}`, bd && `--n-bd:${bd}`, weight && `--n-w:${weight}`, size && `--n-s:${size}px`, shadow && '--n-sh:0 1px 3px rgb(0 0 0 / .18)'].filter(Boolean).join(';');
}

// ---- 미리보기 --------------------------------------------------------------------------------------

/** 고르는 칸의 작은 그림 — 실제와 같은 계산(mapLook)으로 그린 가지 여섯. 글은 막대로 */
export function thumb(n, c) {
  const look = mapLook(n, c);
  const W = 132;
  const H = 74;
  const nodes = [   // x, y(가운데), 폭, 수준, 가지, 제목인지, 부모
    { x: 8, y: 37, w: 28, d: 0, b: -1, head: true, up: -1 },
    { x: 50, y: 14, w: 26, d: 1, b: 0, head: true, up: 0 }, { x: 50, y: 38, w: 26, d: 1, b: 1, head: true, up: 0 }, { x: 50, y: 61, w: 26, d: 1, b: 2, head: true, up: 0 },
    { x: 92, y: 8, w: 32, d: 2, b: 0, head: false, up: 1 }, { x: 92, y: 21, w: 26, d: 2, b: 0, head: false, up: 1 }, { x: 92, y: 38, w: 32, d: 2, b: 1, head: false, up: 2 },
    { x: 92, y: 55, w: 28, d: 2, b: 2, head: false, up: 3 }, { x: 92, y: 67, w: 32, d: 2, b: 2, head: false, up: 3 },
  ];
  const lines = nodes.filter((x) => x.up >= 0).map(({ x, y, d, b, up }) => {
    const from = nodes[up];
    const x0 = from.x + from.w;
    const mid = (x0 + x) / 2;
    return html`<path d="M${x0} ${from.y}C${mid} ${from.y} ${mid} ${y} ${x} ${y}" fill="none" stroke="${look.line(d, b)}" stroke-width="${(look.width(d) * 0.75).toFixed(2)}"/>`;
  });
  const bars = nodes.map(({ x, y, w, d, b, head }) => {
    const s = look.node(d, b, head);
    const h = d === 0 ? 14 : d === 1 ? 11 : 9;
    const weight = s.weight ?? (head ? 700 : 400);
    const thick = (weight >= 700 ? 3.4 : weight >= 600 ? 2.8 : 1.9) * (s.size ? Math.min(1.25, s.size / 15) : 1);
    return [s.hl ? html`<rect x="${x + 1}" y="${y - 0.6}" width="${w - 2}" height="${h / 2}" fill="${s.hl}"/>` : '',
      s.bg || s.bd ? html`<rect x="${x}" y="${y - h / 2}" width="${w}" height="${h}" rx="${s.r == null ? 2.6 : Math.min(h / 2, s.r / 2)}" fill="${s.bg ?? 'none'}" stroke="${s.bd ?? 'none'}" stroke-width=".8"/>` : '',
      s.bar ? html`<rect x="${x}" y="${y - h / 2}" width="2.4" height="${h}" fill="${s.bar}"/>` : '',
      html`<rect x="${x + 3}" y="${(y - thick / 2).toFixed(2)}" width="${((w - 6) * (d === 2 ? 0.95 : 0.86)).toFixed(1)}" height="${thick.toFixed(2)}" rx="1" fill="${s.fg ?? look.text}"/>`];
  });
  const dots = look.dots ? Array.from({ length: 12 * 7 }, (_, i) => html`<circle cx="${6 + (i % 12) * 11}" cy="${6 + Math.floor(i / 12) * 11}" r=".7" fill="${look.vars['--dm-dot']}"/>`) : '';
  return html`<svg class="dm-thumb" viewBox="0 0 ${W} ${H}" aria-hidden="true"><rect width="${W}" height="${H}" fill="${look.canvas}"/>${dots}${lines}${bars}</svg>`;
}
