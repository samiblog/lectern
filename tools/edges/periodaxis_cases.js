// periodaxis.js 의 계산 점검 (D261 — rules_check.mjs 가 돌린다, m: periodaxis.js). 끝에서 {n, fails, runs, problems} 를 돌려준다.
const { periodOf, periodTicks } = m;
let n = 0;
const fails = [];
const eq = (got, want, name) => {
  n += 1;
  const show = (x) => JSON.stringify(x);
  if (show(got) !== show(want)) fails.push(`${name}: ${show(got)} ≠ ${show(want)}`);
};
const Q = (year, count, from = 0) => Array.from({ length: count }, (_, i) => `${year + Math.floor((i + from) / 4)}Q${((i + from) % 4) + 1}`);
const M = (year, count, from = 0) => Array.from({ length: count }, (_, i) => `${year + Math.floor((i + from) / 12)}M${((i + from) % 12) + 1}`);
const Y = (year, count) => Array.from({ length: count }, (_, i) => String(year + i));
/** width 를 고르게 나눈 자리 */
const place = (values, width) => { const at = new Map(values.map((v, i) => [v, ((i + 0.5) * width) / values.length])); return (v) => at.get(v); };
const names = (values, width) => periodTicks(values, place(values, width))?.filter((k) => k.text).map((k) => k.text).join(' ') ?? null;

// 읽는 기간의 꼴
const p = (v) => { const r = periodOf(v); return r && [r.year, r.part, r.per]; };
for (const v of ['2006Q3', '2006q3', '2006-Q3', '2006 Q3', '2006.Q3', '2006년 3분기', '2006년3분기']) eq(p(v), [2006, 2, 4], v);
for (const v of ['2006M3', '2006M03', '2006-03', '2006.3', '2006/03', '2006년 3월']) eq(p(v), [2006, 2, 12], v);
for (const v of ['2006', 2006, '2006년', ' 2006 ']) eq(p(v), [2006, 0, 1], String(v));
for (const v of ['2006Q5', '2006M13', '2006M0', '1799', '2201', '2006-03-15', '06Q1', 'Q1', '서울', '', null, 2006.3, 12, '20061', '2006S1']) eq(p(v), null, `기간이 아니다: ${v}`);

// 분기 · 월 · 연 — 해만, 많으면 건너뛴다
eq(names(Q(2006, 40), 700), '2006 2007 2008 2009 2010 2011 2012 2013 2014 2015', '분기 10년은 해마다');
eq(names(Q(2006, 80), 700), '2006 2008 2010 2012 2014 2016 2018 2020 2022 2024', '분기 20년은 2년마다');
eq(names(Q(1980, 180), 700), '1980 1985 1990 1995 2000 2005 2010 2015 2020', '분기 45년은 5년마다');
eq(names(M(2004, 240), 700), '2004 2006 2008 2010 2012 2014 2016 2018 2020 2022', '월 20년');
eq(names(Y(1965, 60), 700), '1965 1970 1975 1980 1985 1990 1995 2000 2005 2010 2015 2020', '연 60년');
eq(names(Y(2016, 8), 700), '2016 2017 2018 2019 2020 2021 2022 2023', '연 8년은 모두');
eq(names(Q(1980, 180), 1200), '1980 1985 1990 1995 2000 2005 2010 2015 2020', '넓어도 빽빽하지 않게 — 2년마다면 스물셋');
eq(names(Q(2006, 80, 2), 700), '2008 2010 2012 2014 2016 2018 2020 2022 2024 2026', '해의 중간에서 시작하면 다음 해부터');
eq(names(Q(2021, 12), 700), '2021 2022 2023', '3년이면 해만');
eq(names(Q(2006, 80).map((v) => v.replace(/Q(\d)/, '년 $1분기')), 700), '2006년 2008년 2010년 2012년 2014년 2016년 2018년 2020년 2022년 2024년', '한글로 적은 것은 한글로');
// 짧은 자료 — 원래 이름을, 들어가는 만큼
eq(names(Q(2022, 8), 700), Q(2022, 8).join(' '), '분기 여덟은 모두');
eq(names(Q(2022, 8), 300), '2022Q1 2022Q3 2023Q1 2023Q3', '좁으면 반년마다');
eq(names(M(2023, 18, 4), 700), '2023M5 2023M7 2023M9 2023M11 2024M1 2024M3 2024M5 2024M7 2024M9', '월 열여덟은 두 달마다');
eq(names(M(2023, 24), 300), '2023M1 2023M7 2024M1 2024M7', '월 스물넷, 좁으면 반년마다');
eq(names(M(2024, 5, 1), 500), '2024M2 2024M3 2024M4 2024M5 2024M6', '한 해 안의 다섯 달');
// 이름을 건너뛴 해의 눈금
eq(periodTicks(Q(2006, 80), place(Q(2006, 80), 700)).length, 20, '이름은 2년마다라도 눈금은 해마다');
eq(periodTicks(Y(1850, 170), place(Y(1850, 170), 700)).every((k) => k.text), true, '너무 촘촘하면 눈금도 이름 있는 것만');
// 손대지 않는 것
eq(names(['서울', '부산'], 700), null, '이름 축');
eq(names(['2006Q1', '합계'], 700), null, '기간이 아닌 것이 섞이면');
eq(names(['2006Q1', '2006'], 700), null, '주기가 섞이면');
eq(names(['2006M1', '2006M10', '2006M2'], 700), null, '글자 차례로 늘어선 달');
eq(names(['2006Q1'], 700), null, '하나뿐이면');
eq(periodTicks(Q(2006, 8), () => NaN), null, '자리를 모르면');
// 빠진 분기 — 그 해의 처음 있는 기간에
eq(periodTicks(Q(2006, 24).filter((v) => v !== '2008Q1'), place(Q(2006, 24), 700)).map((k) => k.value), ['2006Q1', '2007Q1', '2008Q2', '2009Q1', '2010Q1', '2011Q1'], '첫 분기가 빠진 해');

// 임의의 기간 · 길이 · 폭
const problems = [];
let seed = 20261223;
const rand = (k) => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed % k; };
const wide = (s) => [...s].length * 6.6;
let runs = 0;
for (; runs < 4000; runs += 1) {
  const make = [Q, M, Y][rand(3)];
  const count = 2 + rand(rand(4) ? 80 : 700);
  let values = make === Y ? Y(1800 + rand(300), Math.min(count, 100)) : make(1900 + rand(120), count, rand(12));
  if (!rand(5)) values = values.filter(() => rand(8));   // 군데군데 빠진 자료
  if (values.length < 2) continue;
  const width = 60 + rand(1400);
  const at = place(values, width);
  const got = periodTicks(values, at);
  const say = (why) => problems.push(`${why}: ${values[0]}~${values.at(-1)} (${values.length}) 폭 ${width} → ${JSON.stringify(got)?.slice(0, 120)}`);
  if (!got?.length) { say('눈금이 없다'); continue; }
  if (got.some((k) => !values.includes(k.value))) say('자료에 없는 값');
  if (got.some((k, i) => i && at(k.value) <= at(got[i - 1].value))) say('차례가 어긋났다');
  const named = got.filter((k) => k.text);
  if (!named.length) say('이름이 하나도 없다');
  if (named.some((k, i) => i && at(k.value) - at(named[i - 1].value) < (wide(k.text) + wide(named[i - 1].text)) / 2 + 6)) say('이름이 겹친다');
  if (named.some((k) => !String(k.value).startsWith(k.text.slice(0, 4)))) say('다른 해의 이름');
  if (width >= 300 && values.length > 1 && named.length < 2 && at(values.at(-1)) - at(values[0]) > 200 && periodOf(values.at(-1)).year - periodOf(values[0]).year > 2) say('넓은데 이름이 하나뿐');
  if (named.length > 16) say('너무 촘촘하다');
}
return { n, fails, runs, problems };
