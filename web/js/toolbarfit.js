// 툴바를 한 줄에 (D230): app.css 의 폭 기준(@media)은 Windows 글꼴과 PC 의 툴바에 맞춘 것이다.
// 원격 모드의 '원격' 표시, 다른 글꼴(안드로이드·삼성 덱스), 터미널 모음의 수로 그래도 넘치면 넘치는 만큼만 단계마다 줄인다 —
// fit-1 단추 이름을 빼고 아이콘만, fit-2 묶음 사이를 좁히고 스타일 위·아래 단추를 감춘다, fit-3 옆으로 넘겨 본다 (마지막 수단 — 잘리지는 않게).
// 툴바나 그 안의 묶음이 폭을 바꿀 때마다 줄이지 않은 데서부터 다시 잰다 (넓어지면 이름이 돌아온다).

const LEVELS = ['fit-1', 'fit-2', 'fit-3'];

/** 넘치지 않을 때까지 한 단계씩 — 같은 프레임 안에서 재고 바꾸므로 깜박이지 않는다 */
function fit(bar) {
  bar.classList.remove(...LEVELS);
  let n = 0;
  while (n < LEVELS.length && bar.scrollWidth > bar.clientWidth + 1) bar.classList.add(LEVELS[n++]);
}

export function initToolbarFit() {
  const bar = document.getElementById('lec-toolbar');
  if (!bar || typeof ResizeObserver !== 'function') return;
  let queued = false;
  // 다음 프레임에 한 번만 — 줄인 결과로 묶음의 폭이 바뀌어 다시 불려도 같은 단계가 나오면 더 바뀌지 않는다
  const ro = new ResizeObserver(() => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; fit(bar); });
  });
  ro.observe(bar);
  for (const el of bar.children) ro.observe(el);   // '원격' 표시가 나타나고, 터미널 모음의 수·스타일 목록이 바뀔 때
}
