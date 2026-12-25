// 문서 화면: md 원문을 받아 렌더링하고, 링크·이미지·표·코드 블록·콜아웃을 다듬는다.

import { html, raw, setHtml } from './html.js';
import { S, emit } from './store.js';
import { getText, openExternal } from './api.js';
import { renderMarkdown, splitFrontMatter } from './markdown.js';
import { renderMermaid, drawnMermaid } from './mermaid.js';
import { renderCharts, drawnCharts } from './charts.js';
import { docMarks } from './diagramstyles.js';
import { readDeck, slidesWanted, prepareDeck, fitDeck, showDeck } from './slides.js';
import { setToc, SOURCE, exhibitsIn } from './toc.js';
import { setupFolds, unfoldTo } from './fold.js';
import { fitTables } from './tablefit.js';
import { setDocSource, sameSource } from './docmenu.js';
import { snapshot, markChanges, clearChanges } from './diffmark.js';
import { linkPaths } from './pathlink.js';
import { setStatus } from './status.js';
import { paneOf } from './panes.js';
import { openLightbox } from './ui.js';
import { isViewable } from './icons.js';
import {
  $, $$, docUrl, isMd, isHtml, isPdf, toast, copyText, formatDateTime, findAnchor, dirname, newTabWanted, linkHow, linkTargets,
} from './util.js';
import { t } from './i18n.js';
import { viewing } from './viewmode.js';
import { captionAt, captionId } from './refs.js';
import { addTableCopy } from './tablecopy.js';
import { markHangs, fitHangs } from './hang.js';
import { subtitleOf, titleLine } from './subtitle.js';
import { styleTable } from './tablestyles.js';

const PURIFY = {
  SANITIZE_DOM: false,          // 제목 id(예: 'title', 'images')가 지워지지 않도록. document 를 가리는 img 의 name 은 훅에서 지운다 (D15)
  FORBID_TAGS: ['style', 'form'],
  // DOMPurify 기본 허용 URL 에 file: 과 드라이브 경로(c:/, c:%5C — markdown-it 이 \ 를 %5C 로 바꾼다)를 더한다.
  // 이런 링크·그림은 resolveRef 가 프로젝트 안이면 상대경로로 바꾸고 밖이면 막는다 (ROADMAP 2-2)
  // lectern: 은 사용설명서의 쪽 링크(D253 — 'lectern:4.9') — resolveRef 가 쪽 번호 꼴만 받고 나머지는 막는다
  ALLOWED_URI_REGEXP: /^(?:(?:(?:f|ht)tps?|mailto|tel|callto|sms|cid|xmpp|matrix|file|lectern):|[a-z]:(?:[\\/]|%5c)|[^a-z]|[a-z+.-]+(?:[^a-z+.\-:]|$))/i,
};

const MEDIA_TAGS = /^(IMG|SOURCE|VIDEO|AUDIO|TRACK|EMBED|INPUT)$/;
const SVG_NS = 'http://www.w3.org/2000/svg';
const SVG_IMAGE_TAGS = /^(image|feImage)$/;
// url(#id) 같은 문서 안 참조는 두고, 그 밖의 url()·image-set() 은 외부 요청이 될 수 있다.
// 따옴표를 붙인 url('#id') 도 문서 안 참조다 (Plotly 의 색 막대) — 따옴표를 '있어도 되는 것'으로 앞에 두면 따옴표 자리에서 '# 가 아님'이 되어 지웠다 (0.113.1)
const URL_REF = /url\s*\((?!\s*['"]?\s*#)|image-set\s*\(/i;
let purifyHookInstalled = false;

/**
 * HTML을 DOM에 넣는 순간 브라우저는 이미지를 내려받기 시작한다 (외부 주소 포함).
 * 그래서 정화 단계에서 src 를 data-src 로 옮겨 두고, fixImage 가 허용된 이미지에만 주소를 다시 준다.
 * (로컬 이미지는 항상, 외부 이미지는 설정 external_images 가 켜져 있을 때만)
 * 그 밖에 그림을 불러오는 길은 모두 지운다 — srcset·poster, 표의 background,
 * SVG image·feImage 의 href, style 과 SVG 속성(fill·mask·clip-path·marker 등)의 url()·image-set().
 * 여기서 놓친 길은 서버가 / 에 붙이는 CSP(img-src)가 막는다 (server.py content_security_policy).
 *
 * 앱 화면을 망가뜨리는 것도 지운다. <img name="querySelector"> 는 document.querySelector 를 가리고 (D15),
 * SVG 링크의 xlink:href 는 bindLink 가 보지 못해 누르면 앱 창이 그 주소로 떠나므로 href 로 옮긴다.
 */
function installPurifyHook() {
  if (purifyHookInstalled) return;
  purifyHookInstalled = true;
  window.DOMPurify.addHook('afterSanitizeAttributes', (node) => {
    if (typeof node.id === 'string' && node.id.startsWith('lec-')) node.removeAttribute('id');   // 앱의 요소인 척 — $('#lec-…') 가 문서의 것을 잡지 않게
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    if (MEDIA_TAGS.test(node.nodeName) && node.hasAttribute('src')) {
      node.setAttribute('data-src', node.getAttribute('src'));
      node.removeAttribute('src');
    }
    if (node.nodeName === 'IMG') node.removeAttribute('name');
    node.removeAttribute('srcset');
    node.removeAttribute('poster');
    node.removeAttribute('background');
    const isSvg = node.namespaceURI === SVG_NS;
    if (isSvg && node.nodeName === 'a' && node.hasAttribute('xlink:href')) {
      if (!node.hasAttribute('href')) node.setAttribute('href', node.getAttribute('xlink:href'));
      node.removeAttribute('xlink:href');
    }
    if (isSvg && SVG_IMAGE_TAGS.test(node.nodeName)) {
      for (const name of ['href', 'xlink:href']) {
        const value = node.getAttribute(name);
        if (value && !/^\s*(#|data:)/i.test(value)) node.removeAttribute(name);
      }
    }
    for (const { name, value } of [...node.attributes]) {
      if ((name === 'style' || isSvg) && (URL_REF.test(value) || value.includes('\\'))) node.removeAttribute(name);   // 이스케이프(u\\72l)는 해석기가 풀어 글자로 찾지 못한다
    }
  });
}

// 숫자 열 판정: 1,234 / -3.5% / $105 / 105.2달러 / 12억 / 1.2x / 30bp / '-'
const NUM_CELL = /^(?:[-+−]?(?:[$₩€¥£]\s?)?[-+−]?\d[\d,]*(?:\.\d+)?\s?(?:%p?|bp|원|달러|억|만|조|배|x|[kKmMbB])?|[-–—])$/;

// ---------------------------------------------------------------------------
// 경로 해석

/**
 * 절대경로(C:\proj\a.md, C:/proj/a.md, \\server\share\a.md, file:///C:/proj/a.md)가 문서가 든 탭의 프로젝트 안이면 상대경로로 (ROADMAP 2-2).
 * 절대경로가 아니면 null, 프로젝트 밖이면 outside (다른 탭에 열린 프로젝트도 밖이다). markdown-it 이 \ 를 %5C 로 바꿔 주므로 풀어서 본다.
 * 경로 비교는 Windows처럼 대소문자를 가리지 않는다. 실제로 열 수 있는지는 서버의 resolve_inside 가 다시 본다.
 */
function absoluteRef(href, tab) {
  let raw = href;
  try { raw = decodeURIComponent(href); } catch { /* 그대로 */ }
  const unc = raw.startsWith('\\\\');
  let s = raw.replace(/\\/g, '/');
  if (/^file:/i.test(s)) {
    s = s.replace(/^file:\/*/i, '');
    if (!/^[a-z]:\//i.test(s)) s = `//${s}`;   // file://server/share → //server/share
  } else if (!/^[a-z]:\//i.test(s) && !unc) {
    return null;
  }
  const at = s.indexOf('#');
  const hash = at >= 0 ? s.slice(at) : '';
  const full = (at >= 0 ? s.slice(0, at) : s).replace(/\?.*$/, '');
  const root = (tab.root || '').replace(/\\/g, '/').replace(/\/+$/, '');
  const low = full.toLowerCase();
  if (!root || (low !== root.toLowerCase() && !low.startsWith(`${root.toLowerCase()}/`))) return { kind: 'outside' };
  const path = full.slice(root.length + 1).replace(/\/+$/, '');
  return { kind: 'local', path, hash, isDir: full.endsWith('/') || path === '' || tab.dirs.has(path) };
}

/**
 * 문서 속 href/src 를 해석한다. tab: 문서가 든 탭 — 그 프로젝트 안(/doc/<탭 id>/…)만 local 이다.
 * '../<다른 id>/x' 처럼 다른 탭 프로젝트로 넘어가는 상대경로는 밖으로 본다.
 */
export function resolveRef(href, baseUrl, tab) {
  if (!href) return { kind: 'none' };
  if (href.startsWith('#')) return { kind: 'anchor', hash: href };
  if (/^data:/i.test(href)) return { kind: 'data' };
  const abs = absoluteRef(href, tab);
  if (abs) return abs;
  if (/^(https?:|mailto:)/i.test(href) || href.startsWith('//')) return { kind: 'external', url: href };
  const page = /^lectern:(\d+(?:\.\d+)*(?:#.*)?)$/.exec(href);   // 사용설명서의 쪽 (D253 — 예제 가이드가 'lectern:4.1' 로 쪽을 가리킨다. 터미널의 링크와 같은 꼴, D241)
  if (page) return { kind: 'manual', at: page[1] };
  if (/^[a-z][a-z0-9+.-]*:/i.test(href)) return { kind: 'blocked' };
  const base = `/doc/${tab.id}/`;
  let url;
  try {
    url = new URL(href.startsWith('/') ? `${base}${href.slice(1)}` : href, baseUrl);   // '/docs/a.md' = 프로젝트 루트 기준
  } catch {
    return { kind: 'blocked' };
  }
  if (url.origin !== location.origin || !url.pathname.startsWith(base)) return { kind: 'outside' };
  let path;
  try {
    path = url.pathname.slice(base.length).split('/').map(decodeURIComponent).join('/');
  } catch {
    return { kind: 'blocked' };
  }
  const isDir = path.endsWith('/') || path === '';
  return { kind: 'local', path: path.replace(/\/+$/, ''), hash: url.hash, isDir };
}

/** 문서 안의 앵커로 스크롤. 접힌 절 안이면 펴서 보여 준다. root 는 #lec-view 또는 html 문서(iframe)의 document */
export function scrollToAnchor(root, hash) {
  const el = findAnchor(root, hash);
  if (!el) return false;
  unfoldTo(el);
  el.scrollIntoView({ block: 'start' });
  return true;
}

const lineFromHash = (hash) => {
  const m = /^#L(\d+)/i.exec(hash || '');
  return m ? +m[1] : undefined;
};

// ---------------------------------------------------------------------------
// 렌더링 후 다듬기

/**
 * 문서 속 링크를 앱 안의 동작으로 바꾼다. tab: 문서가 든 탭. root 는 앵커(#id)를 찾을 곳 — html 문서면 iframe 의 document (htmldoc.js).
 * 링크는 보이는 칸(선택된 탭)에서만 누를 수 있으므로, 여는 동작은 선택된 탭에서 한다 ('open' → nav.js).
 */
export function bindLink(a, baseUrl, docPath, tab, root = null) {
  const r = resolveRef(a.getAttribute('href'), baseUrl, tab);
  const where = () => root || paneOf(a)?.view;
  // 우클릭 메뉴의 '링크 주소 복사'가 쓸 값: 인터넷 주소, 또는 프로젝트 기준 경로(#앵커 포함)
  const target = { external: r.url, local: `${r.path || ''}${r.hash || ''}`, anchor: `${docPath}${r.hash}` }[r.kind];
  a.dataset.lecHref = target || a.getAttribute('href');
  switch (r.kind) {
    case 'anchor':
      a.addEventListener('click', (e) => {
        e.preventDefault();
        emit('jump');   // 절 링크·각주 — 뒤로 기록에 (nav.js, D78)
        if (!scrollToAnchor(where(), r.hash)) toast(t('문서에서 해당 위치를 찾지 못했습니다'));
      });
      break;
    case 'external':
      // SVG <a> 의 target 은 읽기 전용 속성이라 대입하면 오류가 난다
      a.setAttribute('target', '_blank');
      a.setAttribute('rel', 'noopener noreferrer');
      a.classList.add('ext');
      a.title = r.url;
      if (a.ownerDocument !== document) {
        // html 문서(iframe sandbox)는 새 창을 열 수 없으므로 앱이 연다 (창 모드에서는 기본 브라우저로)
        a.addEventListener('click', (e) => {
          e.preventDefault();
          window.open(r.url, '_blank', 'noopener');
        });
      }
      break;
    case 'local':
      a.title = r.path || t('프로젝트 루트');
      if (r.isDir || tab.dirs.has(r.path)) {
        a.addEventListener('click', (e) => {
          e.preventDefault();
          emit('open', { type: 'overview', path: r.path });
        });
      } else if (isMd(r.path) || ((isHtml(r.path) || isPdf(r.path)) && tab.fileMap.has(r.path))) {   // PDF 는 Lectern 안에서 — '#page=12' 면 그 쪽 (D201)
        // html 은 트리에 보이는 문서일 때만 뷰어로 연다 (src 등 소스 폴더의 html 은 편집기로)
        a.dataset.lecOpen = '';   // 앱 안에서 연다 — 우클릭 '새 문서 탭에서 열기' (docmenu.js, D91)
        linkTargets.set(a, { type: 'doc', path: r.path, hash: r.hash });   // 우클릭 '새 창에서 열기' (D95)
        a.addEventListener('click', (e) => {
          e.preventDefault();
          if (r.path === docPath && r.hash && !newTabWanted(e)) {
            emit('jump');
            if (!scrollToAnchor(where(), r.hash)) toast(t('문서에서 해당 위치를 찾지 못했습니다'));
          } else {
            emit('open', { type: 'doc', path: r.path, hash: r.hash, ...linkHow(e) });   // Ctrl+누르기·가운데 버튼: 새 문서 탭 (D64)
          }
        });
      } else if (isViewable(r.path.split('/').pop())) {
        // 코드 파일·csv·txt: 읽기 화면의 그 줄로 (#L42) — 편집기는 우클릭 메뉴 (D43·D60)
        a.classList.add('file-link');
        a.dataset.lecOpen = '';
        linkTargets.set(a, { type: 'code', path: r.path, line: lineFromHash(r.hash) });
        a.addEventListener('click', (e) => {
          e.preventDefault();
          emit('open', { type: 'code', path: r.path, line: lineFromHash(r.hash), ...linkHow(e) });
        });
      } else {
        a.classList.add('file-link');
        a.addEventListener('click', (e) => {
          e.preventDefault();
          openExternal(r.path, lineFromHash(r.hash));
        });
      }
      break;
    case 'manual':
      a.title = t('사용설명서 {at} 를 엽니다', { at: r.at });
      a.addEventListener('click', (e) => {
        e.preventDefault();
        emit('manual-page', r.at);   // help.js — 쪽 번호로 (따로 창이 기본)
      });
      break;
    default:
      a.classList.add('link-off');
      a.title = t('프로젝트 폴더 밖이거나 열 수 없는 경로');
      a.addEventListener('click', (e) => {
        e.preventDefault();
        toast(t('프로젝트 폴더 밖의 경로는 열지 않습니다'));
      });
  }
}

const EXTERNAL_IMAGE_TIMEOUT_MS = 15000;   // 사내망에서 막힌 주소는 응답 없이 오래 걸릴 수 있다
// 불러오지 못한 외부 이미지. 자동 새로고침마다 다시 15초를 기다리거나 '바뀐 곳'으로 잡히지 않게 바로 링크로 둔다 (F5 로 다시 시도)
const failedImages = new Set();
export const forgetFailedImages = () => failedImages.clear();

/** 이미지 자리에 넣을 대체 표시. url 이 있으면 브라우저로 여는 링크가 된다. */
function imageStandIn(label, alt, url) {
  const el = /** @type {any} */ (document.createElement(url ? 'a' : 'span'));
  el.className = 'image-off';
  el.textContent = `${label}${alt ? `: ${alt}` : ''}`;
  if (url) {
    el.href = url;
    el.target = '_blank';
    el.rel = 'noopener noreferrer';
    el.title = url;
  }
  return el;
}

function makeZoomable(img) {
  img.classList.add('zoomable');
  img.addEventListener('click', () => openLightbox(img.cloneNode()));
}

function fixImage(img, baseUrl, stamp, tab, zoom = true) {
  const src = img.getAttribute('data-src');
  img.removeAttribute('data-src');
  const r = resolveRef(src, baseUrl, tab);
  if (r.kind === 'data') {
    img.src = src;
    return;
  }
  if (r.kind === 'local') {
    img.src = `${docUrl(tab, r.path)}?v=${stamp}`;   // 다시 그릴 때 바뀐 이미지가 보이도록
    img.loading = 'lazy';
    if (zoom) makeZoomable(img);
    return;
  }
  const isWebImage = r.kind === 'external' && /^(https?:)?\/\//i.test(r.url);
  if (!isWebImage) {
    img.replaceWith(imageStandIn(t('표시할 수 없는 그림'), img.alt));
    return;
  }
  if (S.config.external_images === false) {
    img.replaceWith(imageStandIn(t('인터넷 그림 (설정에서 꺼 둠)'), img.alt, r.url));
    return;
  }
  if (failedImages.has(r.url)) {
    img.replaceWith(imageStandIn(t('인터넷 그림을 불러오지 못했습니다'), img.alt, r.url));
    return;
  }
  // 외부 이미지: 문서 주소가 전달되지 않게 referrer 를 숨기고, 실패·시간 초과면 링크로 바꾼다
  img.referrerPolicy = 'no-referrer';
  img.classList.add('external');
  img.title = img.title || r.url;
  let settled = false;
  const fail = () => {
    if (settled) return;
    settled = true;
    failedImages.add(r.url);
    img.replaceWith(imageStandIn(t('인터넷 그림을 불러오지 못했습니다'), img.alt, r.url));
  };
  img.addEventListener('load', () => { settled = true; }, { once: true });
  img.addEventListener('error', fail, { once: true });
  setTimeout(() => { if (!settled && !(img.complete && img.naturalWidth)) fail(); }, EXTERNAL_IMAGE_TIMEOUT_MS);
  if (zoom) makeZoomable(img);
  img.src = r.url;
}

// ---- 모아 보기(parts.js)가 쓰는 것: 문서를 화면 밖에서 본문과 같은 규칙으로 읽고, 그림을 본문과 같은 규칙으로 불러온다 ----

/** md 렌더링 결과를 본문과 같은 규칙으로 정화한다 (그림 주소는 data-src 로 떼어 둔다 — 넣어도 내려받지 않는다) */
export function sanitizeHtml(markup) {
  installPurifyHook();
  return window.DOMPurify.sanitize(markup, PURIFY);
}

/** 화면 밖 조각의 콜아웃·표·코드 블록을 본문처럼 꾸민다 (목차·모아 보기가 같은 규칙으로 세게) */
export function prepareParts(root) {
  decorateAlerts(root);
  decorateTables(root);
  decorateCode(root);
  decorateSources(root);
}

/** 그림(img, data-src 에 문서 속 주소)을 docPath 문서 기준으로 불러온다 — 프로젝트 밖은 막고, 인터넷 그림은 설정을 따른다 */
export function loadImage(img, docPath, tab, { zoom = false } = {}) {
  fixImage(img, new URL(docUrl(tab, docPath), location.origin), Date.now(), tab, zoom);
}

/**
 * 모아 보기의 덩어리(root — 문서 docPath 에서 옮겨 온 조각, `.md-body`)를 본문처럼 다듬는다 (D196): 그림을 본문과 같은 규칙으로 불러오고(누르면 크게),
 * 링크를 잇고, 표에 [복사], 박스글의 접는 단추, 캡션·몸체·주·자료를 한 상자로. 다이어그램·차트는 부르는 쪽이 화면에 붙인 뒤에 그린다
 */
export function finishPart(root, docPath, tab) {
  const baseUrl = new URL(docUrl(tab, docPath), location.origin);
  for (const img of $$('img[data-src]', root)) fixImage(img, baseUrl, Date.now(), tab);
  for (const a of $$('a[href], area[href]', root)) bindLink(a, baseUrl, docPath, tab);
  for (const wrap of $$('.table-wrap', root)) if (!wrap.querySelector(':scope > .table-copy')) addTableCopy(wrap);
  decorateTextboxes(root);
  wrapExhibits(root);
}

/** 모아 보기의 덩어리에 다이어그램·차트를 그린 뒤 — 다이어그램 묶음을 그림의 본래 폭으로 (sizeExhibits) */
export const settlePart = (root) => sizeExhibits(root);

/** 문서 속 그림 주소가 가리키는 것 (같은 그림을 한 번만 보이려고): 프로젝트 안이면 경로, 인터넷이면 주소 */
export function imageKey(src, docPath, tab) {
  const r = resolveRef(src, new URL(docUrl(tab, docPath), location.origin), tab);
  return r.kind === 'local' ? r.path : r.kind === 'external' ? r.url : `${docPath}#${src}`;
}

/** 강조글 `> [!NOTE]` 등: 머리줄의 표시를 떼고 종류의 색 상자로 — 제목 줄('참고'·'팁' 등)은 붙이지 않는다 (종류는 색으로만, D72) */
function decorateAlerts(root) {
  for (const bq of $$('blockquote', root)) {
    const p = bq.firstElementChild;
    if (!p || p.tagName !== 'P') continue;
    const first = p.firstChild;
    if (!first || first.nodeType !== Node.TEXT_NODE) continue;
    const m = /^\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*/i.exec(first.nodeValue);
    if (!m) continue;
    const kind = m[1].toUpperCase();
    first.nodeValue = first.nodeValue.slice(m[0].length);
    if (!first.nodeValue) first.remove();   // 문단 줄바꿈(D93)이면 머리표 뒤가 <br> 이다 — 빈 글 노드를 먼저 치워야 그 줄이 지워진다
    if (p.firstChild?.nodeName === 'BR') p.firstChild.remove();
    if (p.firstChild?.nodeType === Node.TEXT_NODE) p.firstChild.nodeValue = p.firstChild.nodeValue.replace(/^\s+/, '');
    if (!p.textContent.trim() && !p.querySelector('img')) p.remove();
    bq.classList.add('alert', `alert-${kind.toLowerCase()}`);
  }
}

/** 짧은 열: 칸의 글이 모두 이만큼(글자) 안 — 보고서식 맞춤(D174)이면 가운데 */
const SHORT_CELL = 10;

/** 열마다 숫자 열(num — 오른쪽)과 짧은 열(short — 보고서식이면 가운데, D174)을 단다. 맞춤 표시(:---:)가 있는 칸은 그대로 */
function markColumns(table) {
  const rows = $$(':scope > tbody > tr', table);
  if (!rows.length) return;
  const cols = Math.max(...rows.map((r) => r.cells.length));
  for (let c = 0; c < cols; c++) {
    let filled = 0;
    let numeric = 0;
    let long = false;
    for (const r of rows) {
      const text = r.cells[c]?.textContent.trim();
      if (!text) continue;
      filled += 1;
      if (NUM_CELL.test(text)) numeric += 1;
      if ([...text].length > SHORT_CELL) long = true;
    }
    if (!filled) continue;
    const kind = numeric / filled >= 0.7 ? 'num' : long ? '' : 'short';
    if (!kind) continue;
    for (const r of $$(kind === 'num' ? ':scope > thead > tr, :scope > tbody > tr' : ':scope > tbody > tr', table)) {
      const cell = r.cells[c];
      if (cell && !cell.style.textAlign) cell.classList.add(kind);
    }
  }
}

/** 표를 상자로 감싼다. copy: 상자 오른쪽 위에 [복사] (D136 — 보는 문서만, Lectern 슬라이드는 빼고) */
function decorateTables(root, copy = false) {
  const deck = root.classList?.contains('lec-deck');
  for (const table of $$('table', root)) {
    if (table.closest('.front-matter')) continue;
    const wrap = document.createElement('div');
    wrap.className = 'table-wrap';
    table.replaceWith(wrap);
    wrap.append(table);
    markColumns(table);
    if (!deck && S.config?.table_align === 'report') table.classList.add('lec-report');   // 보고서식 맞춤 (D174 — 설정 '표 칸 맞춤')
    if (!deck) styleTable(table);   // 표 스타일 (D267)
    if (copy && !deck) addTableCopy(wrap);
  }
}

function decorateCode(root) {
  for (const pre of $$('pre', root)) {
    if (pre.matches('.mermaid, .lec-chart') || pre.closest('.front-matter')) continue;
    const code = pre.querySelector(':scope > code');
    if (!code) continue;
    code.classList.add('hljs');
    const lang = (/language-([\w+#.-]+)/.exec(code.className) || [])[1] || '';
    const box = document.createElement('div');
    box.className = 'code-block';
    pre.replaceWith(box);
    const tools = document.createElement('div');
    tools.className = 'code-tools';
    setHtml(tools, html`${lang ? html`<span class="code-lang">${lang}</span>` : ''}<button type="button" class="code-copy">${t('복사')}</button>`);
    box.append(tools, pre);
    tools.querySelector('button').addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      const ok = await copyText(code.textContent);
      btn.textContent = ok ? t('복사됨') : t('복사 실패');
      setTimeout(() => { btn.textContent = t('복사'); }, 1400);
    });
  }
}

/** 강조글·표·코드 블록 꾸미기만 (사용설명서 — help.js. 링크·그림은 부르는 쪽이 다룬다) */
/** 표·그림 바로 아래의 자료·주 줄은 작게 (D109) — 본문의 글이 아니라 그 표·그림에 딸린 줄이다 */
function decorateSources(root) {
  const hosts = [root, ...root.querySelectorAll('aside.lec-textbox, section.lec-slide, .lec-cell')];   // 박스글 안의 표·그림도 (D126), 슬라이드의 장·칸 안도
  for (const p of hosts.flatMap((host) => [...host.children]).filter((el) => el.tagName === 'P')) {   // root 는 문서 조각일 수 있다 (모아 보기) — :scope 가 없다
    const prev = p.previousElementSibling;
    if (!prev || !SOURCE.test(p.textContent)) continue;
    if (prev.matches('.table-wrap, table, figure, pre.lec-chart, pre.mermaid, .lec-source') || prev.querySelector?.(':scope > img')) p.classList.add('lec-source');
    else if (prev.tagName === 'P' && prev.previousElementSibling?.querySelector?.(':scope > img')) p.classList.add('lec-source');   // 그림, 캡션, 자료 차례
    if (p.classList.contains('lec-source')) breakSourceLines(p);
  }
}

/**
 * 빈 줄 없이 이어 쓴 '주: …' '자료: …' 줄은 새 줄에서 (2026-11-20) — Markdown 은 이어진 줄을 한 줄로 잇지만, 그 줄 자체가 '주:'·'자료:' 로 시작하면 따로 읽는 줄이다.
 * 긴 자료 글을 원문에서 감아 쓴 것은 그대로 잇는다. 줄바꿈 설정(md_breaks)이 이미 <br> 을 둔 곳은 그대로
 */
function breakSourceLines(p) {
  /** @type {Text[]} */
  const texts = [];
  const walk = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) if (n instanceof Text && n.data.includes('\n')) texts.push(n);
  for (const node of texts) {
    const parts = node.data.split('\n');
    /** @type {(string | Node)[]} */
    const out = [parts[0]];
    parts.slice(1).forEach((part, i) => {
      const broken = !i && !parts[0] && node.previousSibling?.nodeName === 'BR';
      out.push(!broken && SOURCE.test(part) ? document.createElement('br') : '\n', part);
    });
    if (out.some((x) => typeof x !== 'string')) node.replaceWith(...out);
  }
}

/**
 * 전시물 (2026-11-20 — 캡션과 주·자료): 캡션이 있는 표·그림·다이어그램·차트를 캡션·몸체·주·자료째 div.lec-exhibit 하나로 묶는다 — 원문은 그대로, 그릴 때만.
 * 캡션은 가운데·본문보다 크게, 주·자료는 몸체의 왼쪽 끝에서 (base.css). 묶음의 폭은 몸체를 따르고, 차트·다이어그램은 칸 폭으로 그린 뒤 sizeExhibits 가 줄인다.
 * 묶음에는 줄 범위(data-lines)가 없다 — 줄 단위·줄 번호·접기는 안의 블록을 그대로 본다. 슬라이드는 배경 그림을 옮긴 뒤에 (prepareDeck 다음)
 */
export function wrapExhibits(root) {
  for (const { kind, els, cap } of exhibitsIn(root)) {
    const box = document.createElement('div');
    box.className = `lec-exhibit lec-ex-${kind}`;
    cap.classList.add('lec-caption');
    els[0].before(box);
    box.append(...els);
  }
}

/**
 * 다이어그램의 묶음을 그림의 본래 폭으로 (Mermaid 는 max-width, Graphviz 는 width 속성 — pt 면 px 로) — 캡션·주·자료가 그림의 폭 안에 든다.
 * 차트(vega 등)는 칸 폭으로 그리므로 그대로, 슬라이드도 칸 폭 그대로. 화면 폭으로 잰 값이 아니라 인쇄·html 로 저장에서도 맞다
 */
function sizeExhibits(root) {
  if (root.classList.contains('lec-deck')) return;
  for (const box of root.querySelectorAll('.lec-exhibit.lec-ex-diagram')) {
    const svg = box.querySelector(':scope > :is(pre.mermaid, pre.lec-chart) svg:not(svg svg)');
    if (!svg) continue;
    const attr = svg.getAttribute('width') || '';
    const w = parseFloat(svg.style.maxWidth) || (/^[\d.]+(?:px|pt)?$/.test(attr) ? parseFloat(attr) * (attr.endsWith('pt') ? 4 / 3 : 1) : 0);
    if (w > 0) box.style.setProperty('--lec-ex-w', `${Math.ceil(w)}px`);
  }
}

/** 박스글 (D126): 접고 펴는 버튼을 제목 띠의 오른쪽에 단다 — 누르는 것은 fold.js 가 받는다. 글이 없는 버튼이라 찾기·복사에 들어가지 않는다 */
function decorateTextboxes(root) {
  for (const box of root.querySelectorAll('aside.lec-textbox')) {
    if (box.firstElementChild?.classList.contains('lec-textbox-fold')) continue;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'lec-textbox-fold';
    btn.title = t('박스글 접기·펴기');
    btn.setAttribute('aria-label', btn.title);
    btn.setAttribute('aria-expanded', 'true');
    box.prepend(btn);
  }
}

const hangWidths = new WeakMap();
let hangWatch = null;

/**
 * 칸의 폭이 바뀌면(창·문서 폭·글자 크기·모두 펼치기) 내어쓰기를 다시 잰다 (D191) — 양쪽 맞춤 스타일(보고서)은 첫 줄의 빈칸이 늘어나
 * 머리 글자 뒤 글의 자리가 폭마다 다르다. 한 프레임에 한 번
 * @param {HTMLElement} view
 */
function watchHangs(view) {
  hangWatch ||= new ResizeObserver((entries) => {
    for (const { target, contentRect } of entries) {
      const width = Math.round(contentRect.width);
      if (hangWidths.get(target) === width) continue;
      const first = !hangWidths.has(target);
      hangWidths.set(target, width);
      if (!first && target.querySelector('.lec-hang')) requestAnimationFrame(() => fitHangs(target));
    }
  });
  hangWatch.observe(view);
}

export function decorateBlocks(root) {
  decorateAlerts(root);
  decorateTables(root);
  decorateCode(root);
  decorateSources(root);
  decorateTextboxes(root);
  markHangs(root);
}

function frontMatterHtml(raw) {
  const entries = [];
  let simple = true;
  for (const line of raw.split(/\r?\n/)) {
    if (!line.trim()) continue;
    const m = /^([\p{L}\p{N}_.-]+(?: [\p{L}\p{N}_.-]+)*)\s*:\s*(.*)$/u.exec(line);   // 한국어 키도 ('작성 기관: …' — D266)
    if (m) entries.push([m[1], m[2]]);
    else if (entries.length && /^\s/.test(line)) entries[entries.length - 1][1] += `\n${line.trim()}`;
    else simple = false;
  }
  if (!simple || !entries.length) {
    return html`<details class="front-matter"><summary>${t('메타데이터')}</summary><pre>${raw}</pre></details>`;
  }
  const rows = entries.map(([k, v]) => {
    const value = v.replace(/^[|>]-?\s*\n?/, '').replace(/^(["'])(.*)\1$/s, '$2');
    return html`<tr><th>${k}</th><td>${value}</td></tr>`;
  });
  return html`<details class="front-matter"><summary>${t('메타데이터')}</summary><table>${rows}</table></details>`;
}

/**
 * 부제 (D266): 맨 앞 설정의 '부제:' 를 문서 제목 바로 아래에 작은 글로. 그 줄의 번호를 달아 다른 줄처럼 고르고 고친다 (lineedit.js).
 * 문서의 첫 제목이 '# 제목' 일 때만 — 슬라이드는 표지에 자리가 있다
 */
function putSubtitle(stage, text) {
  const lines = text.replace(/^\uFEFF/, '').split(/\r\n?|\n/);
  const sub = subtitleOf(lines);
  const at = sub?.text ? titleLine(lines) : 0;
  const h1 = at && stage.querySelector(`:scope > h1[data-lines^="${at}-"]`);
  if (!h1) return;
  const p = document.createElement('p');
  p.className = 'lec-subtitle';
  p.dataset.lines = `${sub.a}-${sub.b}`;
  p.textContent = sub.text;
  h1.after(p);
}

/** 머리 설정을 연 문서 (탭|경로) — 기본은 닫혀 있고 (D189), 사람이 열면 다시 그려도(자동 새로고침) 그 문서에서는 열린 채 */
const openFronts = new Set();

function keepFrontOpen(stage, key) {
  const fm = stage.querySelector(':scope > details.front-matter');
  if (!fm) return;
  fm.open = openFronts.has(key);
  fm.addEventListener('toggle', () => {
    if (fm.open) openFronts.add(key);
    else openFronts.delete(key);
  });
}

/**
 * 캡션 단락에 id 를 단다 — 상호 참조 '[표 3](#표-3)' 이 가는 곳 (D121, refs.js). 같은 id 가 이미 있으면(같은 이름의 제목 등) 두지 않는다.
 * 캡션 [{word, n, title, el}] 을 돌려준다 (표 목차·그림 목차)
 */
function markCaptions(root) {
  const caps = [];
  for (const p of $$('p', root)) {
    if (p.closest('li, td, th, nav')) continue;
    const c = captionAt(p.textContent);
    if (!c) continue;
    const id = captionId(c.word, c.n);
    if (!p.id && !root.querySelector(`[id="${CSS.escape(id)}"]`)) p.id = id;
    caps.push({ ...c, el: p });
  }
  return caps;
}

/** 문서 안의 목차 줄(markdown.js 의 docMarks)을 채운다 — 제목, 또는 표·그림 캡션의 링크. 문서 제목(맨 앞의 h1 하나)은 빼고 세 단계까지 */
function fillDocToc(root, caps) {
  const navs = $$('nav.lec-doctoc', root);
  if (!navs.length) return;
  const level = (h) => Number(h.tagName[1]);
  const heads = $$('h1, h2, h3, h4, h5, h6', root).filter((h) => h.id && !h.closest('nav'));
  const titles = heads.filter((h) => h.tagName === 'H1');
  const list = titles.length === 1 && heads[0] === titles[0] ? heads.slice(1) : heads;
  const top = list.length ? Math.min(...list.map(level)) : 1;
  for (const nav of navs) {
    const kind = nav.dataset.toc;
    const words = kind === 'tables' ? ['표', 'Table'] : ['그림', 'Figure'];   // i18n-ok (캡션 낱말)
    const items = kind === 'toc'
      ? list.filter((h) => level(h) <= top + 2).map((h) => ({ id: h.id, text: h.textContent.trim(), depth: level(h) - top }))
      : caps.filter((c) => words.includes(c.word) && c.el.id).map((c) => ({ id: c.el.id, text: c.el.textContent.trim(), depth: 0 }));
    const title = { toc: t('목차'), tables: t('표 목차'), figures: t('그림 목차') }[kind] ?? t('목차');
    setHtml(nav, [html`<div class="lec-doctoc-title">${title}</div>`, items.length
      ? html`<ul>${items.map((x) => html`<li class="d${x.depth}"><a href="#${x.id}">${x.text}</a></li>`)}</ul>`
      : html`<p class="lec-doctoc-none">${kind === 'toc' ? t('제목이 아직 없습니다') : t('번호가 붙은 캡션이 아직 없습니다')}</p>`]);
  }
}

function enhance(root, docPath, stamp, tab) {
  const baseUrl = new URL(docUrl(tab, docPath), location.origin);
  fillDocToc(root, markCaptions(root));   // 링크를 잇기 전에 — 목차의 링크도 문서 안 이동으로
  for (const img of $$('img[data-src]', root)) fixImage(img, baseUrl, stamp, tab);
  for (const a of $$('a[href], area[href]', root)) bindLink(a, baseUrl, docPath, tab);   // 이미지 맵의 area 도 링크
  decorateAlerts(root);
  decorateTables(root, true);
  decorateCode(root);
  decorateSources(root);
  decorateTextboxes(root);
}

// ---------------------------------------------------------------------------

export function showMissing(view, path, err) {
  view.className = 'md-body';
  const parent = dirname(path);
  const reason = err?.status === 404 ? t('문서가 없거나(삭제·이동) 숨김 경로에 있습니다.') : t('문서를 읽지 못했습니다: {error}', { error: err?.message || '' });
  setHtml(view, html`<div class="doc-missing"><h1>${path}</h1><p>${reason}</p>
    <p><button type="button" class="primary" data-parent="${parent}">${parent ? t('{folder} 폴더 개요 보기', { folder: parent }) : t('프로젝트 개요 보기')}</button></p></div>`);
  view.querySelector('button').addEventListener('click', () => emit('open', { type: 'overview', path: parent }));
}

/** 상태줄의 수정 시각 */
function showModified(pane, path) {
  const file = pane.tab.fileMap.get(path);
  setStatus({ path, info: file ? t('수정 {when}', { when: formatDateTime(file.mtime) }) : '' }, pane);
}

/** 파일의 글이 칸이 그린 것과 같은지 (자동 새로고침 — D94). 같으면 다시 그리지 않으니 수정 시각만 고친다 */
export async function sameAsShown(pane, path) {
  let text;
  try {
    text = await getText(docUrl(pane.tab, path));
  } catch {
    return false;   // 없어졌거나 읽지 못함 — 그 화면은 showDoc 이 그린다
  }
  if (!sameSource(pane, path, text)) return false;
  showModified(pane, path);
  return true;
}

// 읽던 줄 (보기 전용 — D269): 읽는 동안 위쪽에 글이 늘거나 줄어도 보던 줄이 그 높이에 있게 한다. 위치(px)만 되돌리면 그만큼 밀린다
const READ_BLOCKS = 'p, h1, h2, h3, h4, h5, h6, li, tr, pre';

/** 화면 위쪽부터 보이는 블록 몇 개 — 글, 같은 글 가운데 몇째인지, 높이 */
function readingAt(view, content) {
  const top = content.getBoundingClientRect().top;
  const all = $$(READ_BLOCKS, view).filter((el) => el.textContent.trim() && el.getClientRects().length);
  const at = all.findIndex((el) => el.getBoundingClientRect().bottom > top + 4);
  if (content.scrollTop <= 0 || at < 0) return [];   // 맨 위에서 읽는 중이면 맨 위 그대로 — 새로 쓴 첫머리가 보이게
  return all.slice(at, at + 8).map((el, k) => ({ text: el.textContent, nth: all.slice(0, at + k).filter((x) => x.textContent === el.textContent).length, y: el.getBoundingClientRect().top - top }));
}

/** 다시 그린 화면에서 그 줄을 같은 높이에. 그 블록이 고쳐졌으면 다음 블록으로 */
function holdReading(view, content, held) {
  const all = held.length ? $$(READ_BLOCKS, view) : [];
  for (const h of held) {
    const same = all.filter((el) => el.textContent === h.text);
    const el = same[Math.min(h.nth, same.length - 1)];
    if (!el?.getClientRects().length) continue;
    content.scrollTop += el.getBoundingClientRect().top - content.getBoundingClientRect().top - h.y;
    return;
  }
}

/**
 * 문서를 칸(pane)에 그린다. 프로젝트는 칸의 탭(pane.tab)이다 — 그리는 중에 다른 탭을 골라도 이 탭에 그린다.
 * - 화면 밖 무대(stage)에서 먼저 그린 뒤 한 번에 바꿔 끼워, 자동 새로고침 때 깜박임과 스크롤 튐을 막는다.
 * - 그 칸에서 더 나중에 시작한 렌더링이 있으면 결과를 버린다(false 반환).
 * @param {Pane} pane
 * @param {string} path
 * @param {ShowOptions} [options]
 */
export async function showDoc(pane, path, { hash = '', scrollTop } = {}) {
  const id = ++pane.renderId;
  const { view, scroller: content, tab } = pane;

  let text;
  try {
    text = await getText(docUrl(tab, path));
  } catch (err) {
    if (id !== pane.renderId) return false;
    showMissing(view, path, err);
    setDocSource(pane, null);
    clearChanges(pane);
    setToc(pane, null);
    setStatus({ path, info: '' }, pane);
    emit('rendered', pane);
    return true;
  }
  if (id !== pane.renderId) return false;

  installPurifyHook();
  // Lectern 슬라이드(맨 앞 설정에 marp: true — D59)는 슬라이드로. 상태줄의 '문서로 보기'를 골랐으면 보통 문서처럼
  const marp = readDeck(splitFrontMatter(text).frontMatter);
  const deck = marp && slidesWanted(pane, path) ? marp : null;
  const { html: markup, frontMatter } = renderMarkdown(text, { math: S.config.math !== false, deck, cells: !!marp });
  // 같은 문서를 다시 그리면(자동 새로고침) 바뀐 블록을 강조하려고 이전 화면을 기록해 둔다 — 그린 그림을 옮겨 쓰기(아래) 전에.
  // 슬라이드 ↔ 문서로 바꾼 것(D59)은 바뀐 곳이 아니다
  const sameDoc = pane.current?.type === 'doc' && pane.current.path === path && !$('.doc-missing', view)
    && view.classList.contains('lec-deck') === !!deck;
  const before = sameDoc ? snapshot(view) : null;
  const viewClass = `md-body${marp ? ' lec-marp' : ''}${deck ? ' lec-deck' : ''}`;
  const stage = document.createElement('article');
  stage.className = `${viewClass} lec-stage`;
  stage.style.width = `${content.clientWidth}px`;
  if (deck) stage.style.setProperty('--slide-scale', '1');   // 무대에서는 줄이지 않는다 — Mermaid 가 글자 크기를 제대로 잰다
  setHtml(stage, [frontMatter && !deck ? frontMatterHtml(frontMatter) : '', raw(window.DOMPurify.sanitize(markup, PURIFY))]);
  keepFrontOpen(stage, `${tab?.id ?? ''}|${path}`);
  if (!deck) putSubtitle(stage, text);
  document.body.append(stage);
  try {
    enhance(stage, path, Date.now(), tab);
    if (deck) prepareDeck(stage, deck, text);   // 배경 그림·그림 크기·style: CSS·구조 보기 꼬리표
    else markHangs(stage);   // 번호·글머리 글자로 시작하는 블록의 꺾인 줄을 그 글자 뒤에 (D191 — 슬라이드는 하지 않는다)
    wrapExhibits(stage);   // 캡션·몸체·주·자료를 한 상자로 — 배경 그림을 옮긴 뒤에
    for (const box of $$('.task-list-item-checkbox', stage)) box.disabled = false;   // 누르면 [ ] ↔ [x] 를 저장한다 (lineedit.js, D76 — 사용설명서·슬라이드는 표시만)
    const marks = docMarks(text);   // 문서의 기본 도해 스타일·색 조합 (D213 — '<!-- 도해: 스타일 8 · 색 2 -->')
    // 다시 그릴 때는 원문·색·크기가 같은 그림을 지금 화면에서 옮겨 쓴다 (D243 — 큰 슬라이드에서 고친 장만 새로 그린다)
    await renderMermaid(stage, marks, drawnMermaid(view));
    await renderCharts(stage, { tab, path, sanitize: sanitizeHtml, resolveRef, marks, reuse: drawnCharts(view) });   // ```vega-lite·```echarts·```dot (D56)
    sizeExhibits(stage);
    await linkPaths(stage, path, tab);   // 본문 속 `src/app.py:42` 같은 경로 표기를 링크로 (서버에 있는지 묻는다)
    if (deck) fitDeck(stage);   // 넘치는 슬라이드의 그림을 줄인다 (그린 뒤에 잰다)
  } finally {
    stage.remove();
  }
  if (id !== pane.renderId) return false;

  const top = typeof scrollTop === 'function' ? scrollTop() : scrollTop;   // 함수면 바꿔 끼우기 직전의 위치 (refreshView)
  const held = viewing && sameDoc && typeof scrollTop === 'function' ? readingAt(view, content) : [];
  view.className = viewClass;
  view.dataset.docPath = path;   // 장 하이라이트(spotlight.js)·접기(fold.js)가 어느 문서를 그렸는지 본다
  view.replaceChildren(...stage.childNodes);
  if (deck) showDeck(pane);   // 슬라이드를 칸 폭에 맞춰 줄인다 (스크롤 위치를 정하기 전에 — 높이가 달라진다)
  else view.style.removeProperty('--slide-scale');
  fitHangs(view);   // 내어쓰기를 이 칸의 글꼴로 잰 폭으로 (D191 — 접기 전에: 접힌 절은 잴 수 없다)
  watchHangs(view);
  setupFolds(view, path);   // 스크롤 위치를 정하기 전에: 접힌 절이 있으면 문서 높이가 다르다
  fitTables(view);          // 첫 열이 여러 줄로 감긴 표는 첫 열을 넓힌다 (D68 — 칸에 들어간 뒤의 폭으로 잰다)
  setDocSource(pane, path, text);
  setToc(pane, view);
  if (top != null) content.scrollTop = top;
  else if (!hash || !scrollToAnchor(view, hash)) content.scrollTop = 0;
  holdReading(view, content, held);
  markChanges(view, before, pane);

  if (tab.changed.delete(path)) emit('changed');
  showModified(pane, path);
  emit('rendered', pane);
  return true;
}
