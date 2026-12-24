// 마인드맵의 단계별 확대 (mapzoom.js, D265) — 표 점검. m: 모듈. tools/rules_check.mjs 가 돌린다
const { STEPS, stepFrom, readWheel, zoomAt } = m;
let n = 0;
const fails = [];
const eq = (got, want, what) => { n += 1; if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`${what}: ${JSON.stringify(got)} ≠ ${JSON.stringify(want)}`); };
const near = (got, want, what) => { n += 1; if (Math.abs(got - want) > 1e-9) fails.push(`${what}: ${got} ≠ ${want}`); };

// 단계
eq(stepFrom(1, 1), 1.1, '100% 다음은 110%');
eq(stepFrom(1, -1), 0.9, '아래는 90%');
eq(stepFrom(0.78, 1), 0.9, '맞춘 크기 78% 다음은 80% 가 아니라 90%');
eq(stepFrom(0.78, -1), 0.7, '아래는 70%');
eq(stepFrom(0.98, 1), 1.1, '98% 다음은 110%');
eq(stepFrom(1, 1, 3), 1.3, '세 칸');
eq(stepFrom(3, 1), 3, '끝에서 멈춘다');
eq(stepFrom(0.15, -1), 0.15, '작은 끝에서도');
eq(stepFrom(2.9, 1), 3, '끝 가까이');
eq(stepFrom(4, -1), 3, '범위 밖에서도 안으로');
for (const k of STEPS.slice(0, -1)) eq(stepFrom(stepFrom(k, 1), -1), k, `${k} 에서 올렸다 내리면 제자리`);
for (let i = 1; i < STEPS.length; i += 1) { n += 1; const r = STEPS[i] / STEPS[i - 1]; if (!(r > 1.04 && r < 1.35)) fails.push(`단계 ${STEPS[i - 1]} → ${STEPS[i]} 의 폭 ${r}`); }

// 휠 — 실제 창에서 잰 값 (한 칸 = deltaY 100, wheelDeltaY 120)
eq(readWheel({ deltaY: -100, wheelDeltaY: 120 }), { steps: 1 }, '한 칸 위로 — 한 단계 크게');
eq(readWheel({ deltaY: 100, wheelDeltaY: -120 }), { steps: -1 }, '아래로 — 작게');
eq(readWheel({ deltaY: 300, wheelDeltaY: -360 }), { steps: -3 }, '빠르게 돌려 세 칸이 한 번에');
eq(readWheel({ deltaY: -3000, wheelDeltaY: 3600 }), { steps: 4 }, '한 번에 넷까지만');
eq(readWheel({ deltaY: 33.3, wheelDeltaY: -120 }), { steps: -1 }, '한 칸에 한 줄로 설정한 컴퓨터');
eq(readWheel({ deltaY: 333, wheelDeltaY: -120 }), { steps: -1 }, '한 칸에 열 줄이어도 한 단계');
eq(readWheel({ deltaY: -3, deltaMode: 1 }), { steps: 1 }, '줄로 주는 브라우저');
eq(readWheel({ deltaY: 0, wheelDeltaY: 0 }), { steps: 0 }, '가로 휠');
eq(readWheel({ deltaY: -100, wheelDeltaY: 120, ctrlKey: true }), { steps: 1 }, 'Ctrl 을 눌러도 한 단계');
eq(readWheel({ deltaY: 5, wheelDeltaY: -120 }), { steps: -1 }, 'Ctrl 이 없으면 손가락 벌리기로 읽지 않는다');
{   // 터치패드로 두 손가락을 밀 때 — 칸이 딱 떨어지지 않는 값이 이어 온다. 부풀리지 않고 모은 만큼만
  const sum = { ticks: 0, at: 0 };
  let steps = 0;
  for (let i = 0; i < 20; i += 1) steps += readWheel({ deltaY: 58, wheelDeltaY: -70, timeStamp: i * 16 }, sum).steps;
  eq(steps, -11, '70씩 스무 번은 열한 칸');
  eq(readWheel({ deltaY: 2000, wheelDeltaY: -2410, timeStamp: 400 }, sum).steps, -4, '모은 것도 한 번에 넷까지만');
}
{
  const sum = { ticks: 0, at: 0 };
  const go = (d, at) => readWheel({ deltaY: d / 1.2, wheelDeltaY: -d, timeStamp: at }, sum).steps;
  eq([go(30, 0), go(30, 20), go(30, 40), go(30, 60), go(30, 80)], [0, 0, 0, -1, 0], '잘게 도는 휠은 모여서 한 칸');
  eq([go(-30, 100), go(-30, 110), go(-30, 120), go(-30, 130)], [0, 0, 0, 1], '방향을 바꾸면 처음부터');
  eq([go(30, 200), go(30, 210), go(30, 220), go(30, 900)], [0, 0, 0, 0], '쉬었다 돌리면 처음부터');
}
near(readWheel({ deltaY: -100 * Math.log(1.05), wheelDeltaY: 120, ctrlKey: true }).factor, 1.05, '손가락 벌리기는 손가락만큼');
near(readWheel({ deltaY: 100 * Math.log(1.05), wheelDeltaY: -120, ctrlKey: true }).factor, 1 / 1.05, '오므리기');

// 마우스가 가리키는 자리는 그대로
for (const [k, to] of [[1, 1.1], [0.78, 0.7], [2, 3]]) {
  const v = { x: 120, y: -40, k };
  const w = zoomAt(v, to, 300, 200);
  near((300 - w.x) / w.k, (300 - v.x) / v.k, `${k}→${to} 가로`);
  near((200 - w.y) / w.k, (200 - v.y) / v.k, `${k}→${to} 세로`);
}
return { n, fails };
