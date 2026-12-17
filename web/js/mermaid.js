// Mermaid 다이어그램: 필요할 때만 라이브러리를 불러오고, 오류가 나면 원문을 보여 준다.

import { html, setHtml } from './html.js';
import { styleOf, colorsOf, mermaidConfig, mermaidSource, decorateMermaid } from './diagramstyles.js';
import { openLightbox } from './ui.js';
import { t } from './i18n.js';

let loading = null;

// 라이브러리를 불러오기 전에는 문서 속 id="mermaid" 요소(예: '## Mermaid' 제목)가 window.mermaid 로 잡힌다.
// 그래서 전역이 있는지가 아니라 진짜 라이브러리인지를 본다.
const loaded = () => (typeof window.mermaid?.run === 'function' ? window.mermaid : null);

function ensureMermaid() {
  if (loaded()) return Promise.resolve(loaded());
  if (!loading) {
    loading = new Promise((resolve, reject) => {
      const fail = () => { loading = null; reject(new Error(t('mermaid 로드 실패'))); };
      const s = document.createElement('script');
      s.src = '/static/vendor/mermaid/mermaid.min.js';
      s.onload = () => (loaded() ? resolve(loaded()) : fail());
      s.onerror = fail;
      document.head.append(s);
    });
  }
  return loading;
}

function showSource(node, message) {
  const box = document.createElement('div');
  box.className = 'diagram-error';
  if (node.dataset.lines) box.dataset.lines = node.dataset.lines;   // 본문 우클릭 메뉴의 원문 복사용
  setHtml(box, html`<p>${message}</p><pre><code>${node.dataset.source ?? node.textContent}</code></pre>`);
  node.replaceWith(box);
}

let drawing = Promise.resolve();   // 그리기 줄 (renderMermaid)

// 다시 그릴 때 그대로 쓰기 (D243): 그린 그림마다 그때의 원문·도해 스타일·색 조합·설정(문서 스타일의 색이 든 mermaidConfig)을
// 적어 두고, 칸을 다시 그릴 때 같은 것이 있으면 Mermaid 를 다시 돌리지 않고 그 그림을 옮겨 쓴다 (doc.js 의 showDoc)
const drawnKeys = new WeakMap();   // 그린 pre.mermaid → 열쇠

function drawKey(source, marks) {
  return keyOf(source, styleOf(source, 'mermaid', marks), colorsOf(source, 'mermaid', marks));
}
const keyOf = (source, style, colors, config = mermaidConfig(style, colors)) => `${style}|${colors}|${JSON.stringify(config)}\n${source}`;

/** 칸(view)에 이미 그린 Mermaid 그림 — 열쇠 → 그림들. 다시 그릴 때 renderMermaid 에 넘긴다 */
export function drawnMermaid(view) {
  const out = new Map();
  for (const n of view.querySelectorAll('pre.mermaid.mermaid-ok')) {
    const key = drawnKeys.get(n);
    if (!key) continue;
    if (!out.has(key)) out.set(key, []);
    out.get(key).push(n);
  }
  return out;
}

/**
 * 새로 그릴 블록 자리에 같은 열쇠의 그림을 복제해 놓는다 — 화면의 것은 그대로 두어(다시 그리는 동안 빈자리가 생기지 않게) 바꿔 끼울 때
 * 사라진다. 블록의 class·줄 범위는 새 것으로. 놓았으면 true
 */
function reuse(node, reusable, marks) {
  const key = drawKey(node.textContent, marks);
  const old = reusable?.get(key)?.shift();
  if (!old) return false;
  const copy = /** @type {HTMLElement} */ (old.cloneNode(true));
  const svg = /** @type {SVGSVGElement|null} */ (copy.querySelector(':scope > svg'));
  if (!svg) return false;
  delete svg.dataset.zoomed;   // 슬라이드의 키움(slides.js 의 fitDeck)은 새 화면에서 다시 한다
  if (svg.dataset.natural) svg.style.maxWidth = svg.dataset.natural;
  for (const a of [...copy.attributes]) if (a.name === 'class' || (a.name.startsWith('data-') && !['data-source', 'data-diagram-style', 'data-diagram-colors'].includes(a.name))) copy.removeAttribute(a.name);
  for (const a of node.attributes) if (a.name === 'class' || (a.name.startsWith('data-') && a.name !== 'data-source')) copy.setAttribute(a.name, a.value);
  copy.classList.add('mermaid-ok');
  copy.addEventListener('click', () => openLightbox(svg.cloneNode(true)));
  drawnKeys.set(copy, key);
  node.replaceWith(copy);
  return true;
}

/** 도해 스타일 번호별로 묶어 그린다 — 원문에 강조 표시의 classDef 를 붙이고, 그린 뒤 다듬는다 (diagramstyles.js) */
async function drawGroups(mermaid, nodes, marks) {
  const groups = new Map();   // '모양|색' → 그 그림들
  for (const n of nodes) {
    const style = styleOf(n.dataset.source, 'mermaid', marks);
    const colors = colorsOf(n.dataset.source, 'mermaid', marks);
    n.textContent = mermaidSource(n.dataset.source, style, colors);   // 강조 표시의 classDef 를 붙인 것 — 원문 파일은 그대로
    const key = `${style}|${colors}`;
    if (!groups.has(key)) groups.set(key, { style, colors, nodes: [] });
    groups.get(key).nodes.push(n);
  }
  for (const { style, colors, nodes: group } of groups.values()) {
    const config = mermaidConfig(style, colors);
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      ...config,   // theme, themeVariables (문서 스타일의 색 + 색 조합) + 그 번호의 look·flowchart·themeCSS
      suppressErrorRendering: true,
      fontFamily: '"Segoe UI", "Malgun Gothic", "Noto Sans KR", sans-serif',
    });
    try {
      await mermaid.run({ nodes: group, suppressErrors: true });
    } catch (e) {
      console.warn('mermaid', e);
    }
    for (const n of group) {
      const svg = n.querySelector('svg');
      if (!svg) continue;
      n.dataset.diagramStyle = String(style);
      n.dataset.diagramColors = String(colors);
      // 다시 쓰는 열쇠는 그린 그 값으로 — 그리기를 마친 뒤에 다시 셈하면, 그 사이에 바뀐 설정이 옛 그림에 붙는다 (D243 — 사람 시나리오)
      drawnKeys.set(n, keyOf(n.dataset.source, style, colors, config));
      try {
        decorateMermaid(svg, style, colors);
      } catch (e) {
        console.warn('diagram style', e);
      }
    }
  }
}

/**
 * root 안의 pre.mermaid 를 SVG로 바꾼다. root는 화면(문서 트리)에 붙어 있어야 크기 계산이 된다.
 * marks: 문서의 기본 도해 스타일·색 조합 {style, colors} (D213 — '<!-- 도해: 스타일 8 · 색 2 -->', 0 이면 설정)
 */
export async function renderMermaid(root, marks = null, reusable = null) {
  const nodes = [...root.querySelectorAll('pre.mermaid:not(.mermaid-ok)')].filter((n) => !reuse(n, reusable, marks));
  if (!nodes.length) return;
  for (const n of nodes) n.dataset.source = n.textContent;

  let mermaid;
  try {
    mermaid = await ensureMermaid();
  } catch {
    nodes.forEach((n) => showSource(n, t('다이어그램 라이브러리를 불러오지 못해 원문을 표시합니다')));
    return;
  }

  // 도해 스타일(D212)마다 따로 그린다 — 번호마다 initialize (그때마다 기본 설정에서 다시 시작한다).
  // initialize 는 전역이므로 다른 칸·설정 창의 미리보기와 섞이지 않게 차례로 (drawing)
  const job = drawing.then(() => drawGroups(mermaid, nodes, marks));
  drawing = job.catch(() => {});
  await job;

  for (const n of nodes) {
    const svg = n.querySelector('svg');
    if (!svg) {
      showSource(n, t('Mermaid 문법 오류가 있어 원문을 표시합니다'));
      continue;
    }
    n.classList.add('mermaid-ok');
    n.title = t('누르면 크게 봅니다');
    n.addEventListener('click', () => openLightbox(svg.cloneNode(true)));
  }
}
