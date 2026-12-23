// 시계열 차트의 가로축 눈금 (D261) — 가로축의 값이 모두 연·분기·월이면 해만 눕히지 않고 보인다.
// 해가 많으면 2·5·10년마다, 해가 셋이 안 되는 짧은 자료는 원래 이름(2006Q1)을 겹치지 않는 만큼만.
// DOM 없는 계산이다 — 표 점검은 tools/edges/periodaxis_cases.js. Word 로 낼 때 스킬의 figure_png.py 도 이 파일을 읽는다
// (export 만 떼고 그대로 넣으므로 import 를 쓰지 않는다).

const YEAR = /^(\d{4})(년)?$/;
const QUARTER = /^(\d{4})(?:[-./ ]?Q([1-4])|(년) ?([1-4])분기)$/i;
const MONTH = /^(\d{4})(?:[-./ ]?M(\d{1,2})|[-./](\d{1,2})|(년) ?(\d{1,2})월)$/i;
const YEAR_STEPS = [1, 2, 5, 10, 20, 50, 100, 200];
const PART_STEPS = { 4: [1, 2], 12: [1, 2, 3, 6] };
const FEW_YEARS = 3;    // 해 이름이 이보다 적게 나오면 해만으로는 모자라다
const GAP = 12;         // 이웃한 이름 사이 (px)
const MOST = 16;        // 넓은 창에서도 이보다 많으면 빽빽하다
const TICK_GAP = 6;     // 이름 없는 눈금 사이 (px)

/** '2006Q1' → {year: 2006, part: 0, per: 4, ko: false}. 연·분기·월이 아니면 null. 숫자로 적은 값은 해로만 본다 */
export function periodOf(value) {
  const text = String(value ?? '').trim();
  let m = YEAR.exec(text);
  let out = null;
  if (m) out = { year: +m[1], part: 0, per: 1, ko: !!m[2] };
  else if (typeof value === 'number') return null;
  else if ((m = QUARTER.exec(text))) out = { year: +m[1], part: +(m[2] || m[4]) - 1, per: 4, ko: !!m[3] };
  else if ((m = MONTH.exec(text))) out = { year: +m[1], part: +(m[2] || m[3] || m[5]) - 1, per: 12, ko: !!m[4] };
  return out && out.year >= 1800 && out.year <= 2200 && out.part >= 0 && out.part < out.per ? out : null;
}

/** 글자의 폭 어림 (12px) — 한글은 넓게 */
const widthOf = (text, size) => [...String(text)].reduce((n, c) => n + (c.charCodeAt(0) > 0x2000 ? 1 : 0.6), 0) * size;

/** 이름을 놓았을 때 이웃과 겹치지 않는가 (ticks: [{x, text}] — 왼쪽부터) */
const fits = (ticks, size) => ticks.every((k, i) => !i || k.x - ticks[i - 1].x >= (widthOf(k.text, size) + widthOf(ticks[i - 1].text, size)) / 2 + GAP);

/**
 * 눈금을 정한다. values: 축의 값을 차례대로, at(값): 그 값의 가로 자리(px), size: 글자 크기.
 * → [{value, text}] (text 가 '' 면 눈금만). 모두 같은 주기의 기간이고 앞에서 뒤로 가는 것이 아니면 null
 */
export function periodTicks(values, at, size = 12) {
  const all = values.map((value) => ({ value, p: periodOf(value) }));
  if (all.length < 2 || all.some((k) => !k.p || k.p.per !== all[0].p.per)) return null;
  const order = (k) => k.p.year * k.p.per + k.p.part;
  if (all.some((k, i) => i && order(k) <= order(all[i - 1]))) return null;
  for (const k of all) k.x = at(k.value);
  if (all.some((k) => !Number.isFinite(k.x))) return null;

  // 해마다의 첫 기간. 맨 앞의 해가 중간부터면 그 해는 부르지 않는다 — 곧 다음 해가 와서 간격이 어긋난다
  const years = all.filter((k, i) => (i ? k.p.year !== all[i - 1].p.year : k.p.part === 0))
    .map((k) => ({ ...k, text: `${k.p.year}${k.p.ko ? '년' : ''}` }));   // i18n-ok (자료에 적힌 대로)
  const pick = (list, steps, unit) => {
    for (const step of steps) {
      const some = list.filter((k) => unit(k) % step === 0);
      if (some.length > 1 && some.length <= MOST && fits(some, size)) return some;
    }
    return null;
  };
  const per = all[0].p.per;
  const parts = per > 1 && years.length < FEW_YEARS
    && pick(all.map((k) => ({ ...k, text: String(k.value) })), PART_STEPS[per], (k) => k.p.part);
  if (parts) return parts.map(({ value, text }) => ({ value, text }));

  const base = years.length ? years : [{ ...all[0], text: String(all[0].value) }];
  const named = pick(base, YEAR_STEPS, (k) => k.p.year)
    || (fits([base[0], base.at(-1)], size) && base.length > 1 ? [base[0], base.at(-1)] : [base[0]]);
  // 이름을 건너뛴 해에도 자리가 있으면 눈금은 둔다
  const roomy = base.every((k, i) => !i || k.x - base[i - 1].x >= TICK_GAP);
  const names = new Set(named.map((k) => k.value));
  return (roomy ? base : named).map((k) => ({ value: k.value, text: names.has(k.value) ? k.text : '' }));
}

/** 차트를 쓴 사람이 가로축의 이름을 스스로 정했는가 (기울기 0 은 정한 것으로 치지 않는다 — 눕히지 말라는 뜻이라 이 축과 같다) */
function ownLabels(node, depth = 0) {
  if (!node || typeof node !== 'object' || depth > 12) return false;
  if (Array.isArray(node)) return node.some((n) => ownLabels(n, depth + 1));
  const own = (a) => !!a && typeof a === 'object' && (!!a.labelAngle || a.labels === false || ['values', 'labelExpr', 'format', 'formatType', 'encoding'].some((k) => a[k] != null));
  if (own(node.encoding?.x?.axis) || own(node.config?.axis) || own(node.config?.axisX)) return true;
  return ['layer', 'concat', 'hconcat', 'vconcat', 'spec'].some((k) => ownLabels(node[k], depth + 1));
}

/**
 * Vega-Lite 를 푼 Vega 설정(vg)의 가로축을 기간의 눈금으로 바꾼다. spec: 쓴 사람의 설정, view: vg 로 한 번 돌린 Vega 화면(축의 값과 자리를 읽는다).
 * 바꿨으면 true — 부르는 쪽이 다시 그린다
 */
export function periodAxes(spec, vg, view) {
  if (ownLabels(spec)) return false;
  let changed = false;
  const made = new Map();
  const ticksOf = (name) => {
    if (!made.has(name)) {
      let ticks = null;
      try {
        const scale = view.scale(name);
        if (typeof scale.bandwidth === 'function') ticks = periodTicks(scale.domain(), scale);
      } catch { /* 칸마다 따로 있는 축 — 그대로 둔다 */ }
      made.set(name, ticks);
    }
    return made.get(name);
  };
  const walk = (node) => {
    for (const axis of node.axes || []) {
      if (!['bottom', 'top'].includes(axis.orient) || axis.labels === false) continue;
      const ticks = ticksOf(axis.scale);
      if (!ticks) continue;
      const names = JSON.stringify(Object.fromEntries(ticks.map((k) => [String(k.value), k.text])));
      Object.assign(axis, { values: ticks.map((k) => k.value), labelAngle: 0, labelAlign: 'center', labelBaseline: axis.orient === 'top' ? 'bottom' : 'top', labelOverlap: true });
      const { labels = {}, ...rest } = axis.encode || {};
      axis.encode = { ...rest, labels: { ...labels, update: { ...labels.update, text: { signal: `(${names})[datum.value]` } } } };
      changed = true;
    }
    for (const m of node.marks || []) if (m.type === 'group') walk(m);
  };
  walk(vg);
  return changed;
}
