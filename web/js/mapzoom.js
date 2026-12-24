// 마인드맵의 단계별 확대 (D265) — 문서의 마인드맵(docmap)·리서치 지도(mindmap)·폴더 개요(foldermap)가 함께 쓴다.
// Markmap 이 쓰는 d3 의 확대는 Ctrl 을 누른 휠 한 칸에 4배다 (터치패드의 손가락 벌리기에 맞춘 값). 그래서 휠은 여기서 받는다:
// - 문서의 마인드맵은 휠만으로 (Ctrl 을 눌러도 같다), 글 사이에 놓인 리서치 지도·폴더 개요의 마인드맵은 Ctrl+휠만 — 휠은 그 글을 스크롤한다.
// - 마우스 휠은 한 칸에 한 단계 (STEPS — 단추와 + − 키도 같은 단계). 잘게 도는 휠은 모아서 한 칸이 되면.
// - 터치패드의 손가락 벌리기는 단계 없이 손가락을 따라.
// - 마우스가 가리키는 자리는 그대로 두고 커지고 작아진다.

/** 확대의 단계 — 읽는 크기(50~150%)에서는 10% 씩 */
export const STEPS = [0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 1.7, 1.9, 2.2, 2.6, 3];
const NEAR = 1.04;      // 이보다 가까운 단계는 건너뛴다 — 맞춘 크기가 98% 이면 다음은 100% 가 아니라 110%
const QUIET = 300;      // 이만큼 쉬면 모으던 휠을 버린다 (ms)
export const STEP_MS = 130;

/** 배율 k 에서 dir(1 크게 · -1 작게) 쪽으로 n 단계 */
export function stepFrom(k, dir, n = 1) {
  let to = k;
  for (let i = 0; i < n; i += 1) {
    const now = to;
    to = dir > 0 ? STEPS.find((s) => s >= now * NEAR) ?? STEPS.at(-1) : STEPS.findLast((s) => s <= now / NEAR) ?? STEPS[0];
  }
  return to;
}

/**
 * 휠 하나가 뜻하는 것 — {steps}(+ 크게) 또는 {factor}(손가락 벌리기의 배율). sum: 잘게 도는 휠을 모으는 곳 {ticks, at}
 * 브라우저는 마우스 휠 한 칸을 wheelDeltaY 120 으로, 손가락 벌리기를 deltaY = -100·ln(배율) 과 한 칸짜리 wheelDeltaY 로 준다
 */
export function readWheel({ deltaY, deltaMode = 0, wheelDeltaY = 0, timeStamp = 0, ctrlKey = false }, sum = { ticks: 0, at: 0 }) {
  if (!deltaY) return { steps: 0 };
  const dir = deltaY < 0 ? 1 : -1;
  const ticks = Math.abs(wheelDeltaY || deltaY * (deltaMode ? 40 : 1.2)) / 120;
  if (ctrlKey && !deltaMode && Math.abs(deltaY) < 30 && (ticks >= 0.5 || !wheelDeltaY)) return { factor: Math.exp(-deltaY / 100) };
  if (ticks > 0.98 && Math.abs(ticks - Math.round(ticks)) < 0.02) {   // 마우스 휠은 칸이 딱 떨어진다
    sum.ticks = 0;
    return { steps: dir * Math.min(4, Math.round(ticks)) };   // 빠르게 돌리면 여러 칸이 한 번에 온다
  }
  if (timeStamp - sum.at > QUIET || Math.sign(sum.ticks) === -dir) sum.ticks = 0;
  sum.at = timeStamp;
  sum.ticks += dir * ticks;
  const steps = Math.trunc(sum.ticks + dir * 0.001);
  sum.ticks -= steps;
  return { steps: Math.max(-4, Math.min(4, steps)) || 0 };
}

/** 점 (px, py) 를 그 자리에 두고 배율을 k 로 */
export const zoomAt = (view, k, px, py) => ({ k, x: px - ((px - view.x) / view.k) * k, y: py - ((py - view.y) / view.k) * k });

/**
 * 확대하는 휠을 받는다. view: 지금(옮기는 중이면 가려는) 자리 {x, y, k} 또는 null, go(자리, ms): 그리로, plain(e): Ctrl 없이도 확대하는 휠인지
 * @param {HTMLElement} box
 * @param {{ svg: () => Element, view: () => ({ x: number, y: number, k: number } | null), go: (to: { x: number, y: number, k: number }, ms: number) => void, plain?: (e: WheelEvent) => boolean }} on
 */
export function bindWheelZoom(box, { svg, view, go, plain = () => false }) {
  const sum = { ticks: 0, at: 0 };
  box.addEventListener('wheel', (e) => {
    if (!e.ctrlKey && !plain(e)) return;
    e.preventDefault();      // 앱 화면 전체가 커지지 않게
    e.stopPropagation();
    const now = view();
    if (!now) return;
    const { steps = 0, factor = 0 } = readWheel(/** @type {any} */ (e), sum);
    const k = factor ? Math.min(STEPS.at(-1), Math.max(STEPS[0], now.k * factor)) : steps ? stepFrom(now.k, Math.sign(steps), Math.abs(steps)) : now.k;
    if (k === now.k) return;
    const r = svg().getBoundingClientRect();
    const inside = (v, size) => Math.min(size, Math.max(0, v));
    go(zoomAt(now, k, inside(e.clientX - r.left, r.width), inside(e.clientY - r.top, r.height)), factor ? 0 : STEP_MS);
  }, { passive: false });
}

/** 스스로 자리를 기억하지 않는 마인드맵(리서치 지도·폴더 개요)에 Ctrl+휠을 단다. moved: 사람이 바꾸었을 때 */
export function bindMapZoom(box, svg, moved) {
  let goal = null;
  const d3 = () => /** @type {any} */ (window).d3;
  bindWheelZoom(box, {
    svg: () => svg,
    view: () => (box.mm?.state?.data ? goal ?? d3().zoomTransform(svg) : null),
    go: (to, ms) => {
      moved();
      goal = to;
      const done = () => { if (goal === to) goal = null; };
      d3().select(svg).transition().duration(ms).call(box.mm.zoom.transform, d3().zoomIdentity.translate(to.x, to.y).scale(to.k)).on('end.lec interrupt.lec', done);
    },
  });
}
