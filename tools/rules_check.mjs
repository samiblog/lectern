// 규칙 시험 (브라우저 없이, 1초 안에): 줄 구조(lineops.js)·표 읽기(tabledata.js)·자동 이스케이프(html.js)의 표 점검과 임의의 문서, 자료 모음(tests/corpus).
// tests/test_rules.py 가 돌린다 — Node 가 없으면 건너뛰고, 같은 표 점검은 ui_edges 의 structure·data 가 페이지 안에서 돌린다.
//
//   node tools/rules_check.mjs

import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const load = (rel) => import(pathToFileURL(join(root, rel)).href);
const require = createRequire(import.meta.url);
globalThis.window = { markdownit: require(join(root, 'web/vendor/markdown-it/markdown-it.min.js')) };

let bad = 0;
const say = (name, problems, count) => {
  bad += problems.length;
  console.log(`${problems.length ? 'FAIL' : 'ok  '} ${name} (${count})`);
  for (const p of problems.slice(0, 8)) console.log(`     ${String(p).slice(0, 300)}`);
};
const cases = (file, m) => new Function('m', readFileSync(join(root, file), 'utf-8'))(m);
/** 저장소의 md 문서들 [[경로, 줄들]] */
const documents = (dirs) => {
  const out = [];
  const walk = (dir) => {
    for (const entry of readdirSync(join(root, dir), { withFileTypes: true })) {
      const rel = `${dir}/${entry.name}`;
      if (entry.isDirectory()) walk(rel);
      else if (entry.name.endsWith('.md')) out.push([rel, readFileSync(join(root, rel), 'utf-8').replace(/\r\n?/g, '\n').replace(/^\uFEFF/, '').split('\n')]);
    }
  };
  for (const dir of dirs) if (existsSync(join(root, dir))) walk(dir);
  return out;
};

const lineops = await load('web/js/lineops.js');
const slideops = await load('web/js/slideops.js');
const table = await load('web/js/tabledata.js');
const safe = await load('web/js/html.js');
const notes = await load('web/js/notesdata.js');
{
  const r = cases('tools/edges/askdata_cases.js', await load('web/js/askdata.js'));   // 물음과 풀이 (D235)
  say('물음의 글 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/clipdata_cases.js', await load('web/js/clipdata.js'));   // 근거함의 글 (D197)
  say('근거함의 글 표 점검', r.fails, r.n);
  say('근거함의 글 임의의 글', r.problems, r.runs);
}
{
  const r = cases('tools/edges/subtitle_cases.js', await load('web/js/subtitle.js'));   // 문서의 부제 (D266)
  say('문서의 부제 표 점검', r.fails, r.n);
  say('문서의 부제 임의의 글', r.problems, r.runs);
}
{
  const r = cases('tools/edges/tablemarks_cases.js', { ...await load('web/js/tablemarks.js'), ...lineops, ...await load('web/js/docops.js') });   // 표 스타일의 표시 줄 (D267)
  say('표 스타일 줄 표 점검', r.fails, r.n);
  say('표 스타일 줄 임의의 문서', r.problems, r.runs);
}
{
  const r = cases('tools/edges/doctree_cases.js', await load('web/js/doctree.js'));   // 문서의 마인드맵 (D262)
  say('문서의 나무 표 점검', r.fails, r.n);
  say('문서의 나무 임의의 문서', r.problems, r.runs);
}
{
  globalThis.TREE_FUZZ = process.env.LECTERN_TEST_FUZZ === 'all' ? 20000 : 1500;
  globalThis.TREE_EACH = process.env.LECTERN_TEST_FUZZ === 'all' ? 60 : 4;
  globalThis.TREE_DOCS = documents(['samples', 'web/help', 'docs', 'tests/corpus']);
  const r = cases('tools/edges/treeops_cases.js', await load('web/js/treeops.js'));   // 마인드맵에서 고치기 (D264)
  say('가지 옮기기 표 점검', r.fails, r.n);
  say('가지 옮기기 임의의 문서', r.problems, r.runs);
}
{
  const r = cases('tools/edges/mapzoom_cases.js', await load('web/js/mapzoom.js'));   // 마인드맵의 단계별 확대 (D265)
  say('마인드맵 확대 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/periodaxis_cases.js', await load('web/js/periodaxis.js'));   // 시계열 차트의 가로축 (D261)
  say('시계열 가로축 표 점검', r.fails, r.n);
  say('시계열 가로축 임의의 기간', r.problems, r.runs);
}
{
  const r = cases('tools/edges/lineops_cases.js', lineops);
  say('줄 구조 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/lineops_fuzz.js', lineops);
  say('줄 구조 임의의 문서', r.problems, r.runs);
}
{
  globalThis.DELETE_FUZZ_DOCS = process.env.LECTERN_TEST_FUZZ === 'all' ? 3000 : 250;   // D189 — 남은 줄의 종류·레벨·간격
  const r = cases('tools/edges/delete_fuzz.js', lineops);
  say('줄 지우기 뒤 남은 줄의 모양', r.problems, r.runs);
}
{
  globalThis.LINT_FUZZ_DOCS = process.env.LECTERN_TEST_FUZZ === 'all' ? 3000 : 200;   // D190 — md 문서 점검
  const r = cases('tools/edges/lint_cases.js', await load('web/js/doclint.js'));
  say('문서 점검 표 점검', r.fails, r.n);
  say('문서 점검 고치기 임의의 문서', r.problems, r.runs);
}
{
  const r = new Function('m', 'lo', readFileSync(join(root, 'tools/edges/slideops_cases.js'), 'utf-8'))(slideops, lineops);
  say('슬라이드 표 점검', r.fails, r.n);
}
{
  const r = new Function('lo', readFileSync(join(root, 'tools/edges/slideops_fuzz.js'), 'utf-8'))(lineops);
  say('슬라이드 줄 구조 임의의 편집', r.problems, r.runs);
}
{
  const r = cases('tools/edges/headstyle_cases.js', await load('web/js/headstyle.js'));
  say('md 문서 스타일 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/chartops_cases.js', await load('web/js/chartops.js'));
  say('차트 값 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/docops_cases.js', await load('web/js/docops.js'));
  say('문서 구성 요소 표 점검', r.fails, r.n);
}
{
  const r = new Function('d', 'lo', readFileSync(join(root, 'tools/edges/levels_cases.js'), 'utf-8'))(await load('web/js/docops.js'), lineops);
  say('레벨·줄 종류 표 점검', r.fails, r.n);
}
{
  const r = new Function('d', 'lo', readFileSync(join(root, 'tools/edges/kinds_cases.js'), 'utf-8'))(await load('web/js/docops.js'), lineops);
  say('구성 요소 바꾸기 표 점검', r.fails, r.n);
}
{
  const r = new Function('d', 'lo', readFileSync(join(root, 'tools/edges/kinds_fuzz.js'), 'utf-8'))(await load('web/js/docops.js'), lineops);
  say('줄 종류 바꾸기 임의의 문서', r.problems, r.runs);
}
{
  const r = new Function('d', 'lo', readFileSync(join(root, 'tools/edges/levels_fuzz.js'), 'utf-8'))(await load('web/js/docops.js'), lineops);
  say('레벨 바꾸기 임의의 문서', r.problems, r.runs);
}
{
  const r = new Function('m', 'd', readFileSync(join(root, 'tools/edges/inlinefmt_cases.js'), 'utf-8'))(await load('web/js/inlinefmt.js'), await load('web/js/docops.js'));
  say('문장 속 서식 표 점검', r.fails, r.n);
}
{
  const r = new Function('m', 'refs', readFileSync(join(root, 'tools/edges/textbox_cases.js'), 'utf-8'))(await load('web/js/docops.js'), await load('web/js/refs.js'));
  say('박스글 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/refs_cases.js', await load('web/js/refs.js'));
  say('참조·캡션·인용 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/activity_cases.js', await load('web/js/activitydata.js'));   // 한 일 (D218)
  say('한 일 표 점검', r.fails, r.n);
}
{
  const r = cases('studio/tests/data_cases.js', await load('studio/web/js/data.js'));   // Lectern Studio 의 분석 공간 (studio/DECISIONS.md S2)
  say('분석 공간 표 점검', r.fails, r.n);
}
{
  const r = cases('studio/tests/grid_cases.js', await load('studio/web/js/griddata.js'));   // 값 격자 (S6)
  say('값 격자 표 점검', r.fails, r.n);
}
{
  const refs = await load('web/js/refs.js');
  const r = new Function('m', 'core', readFileSync(join(root, 'studio/tests/source_cases.js'), 'utf-8'))(await load('studio/web/js/sourcedata.js'), { captionAt: refs.captionAt, SOURCE: lineops.SOURCE });   // 보고서로 보낸 표의 출처 (S5)
  say('보낸 표의 출처 표 점검', r.fails, r.n);
  globalThis.SOURCE_FUZZ_DOCS = process.env.LECTERN_TEST_FUZZ === 'all' ? 20000 : 1500;
  const z = cases('studio/tests/source_fuzz.js', await load('studio/web/js/sourcedata.js'));
  say('다시 보내기 임의의 문서', z.problems, z.runs);
}
{
  const r = cases('tools/edges/research_cases.js', await load('web/js/researchdata.js'));   // 리서치 지도 (D219)
  say('리서치 지도 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/impress_cases.js', await load('web/js/impresslayout.js'));
  say('html 로 전환의 장 자리 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/tabledata_cases.js', table);
  say('표 읽기 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/tablefit_cases.js', await load('web/js/tablefitplan.js'));
  say('표 열 너비 임의의 표 (D173)', r.fails, r.n);
}
{
  const r = cases('tools/edges/html_cases.js', safe);
  say('자동 이스케이프 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/notes_cases.js', notes);
  say('메모 글 표 점검', r.fails, r.n);
}
{
  const r = cases('tools/edges/hang_cases.js', await load('web/js/hang.js'));
  say('내어쓰기의 머리 글자 (D191)', r.fails, r.n);
}
{
  const r = cases('tools/edges/marklist_cases.js', await load('web/js/marklist.js'));
  say('글머리 글자 목록 (D192)', r.fails, r.n);
}

// 설명서·예제의 키 표기: 'Ctrl+`' 의 백틱이 코드 표시로 먹혀 'Ctrl+' 만 남지 않는지 (앱과 같은 Markdown 으로 그려 본다)
{
  const md = globalThis.window.markdownit({ html: true });
  const docs = [];
  const walk = (dir) => {
    for (const entry of readdirSync(join(root, dir), { withFileTypes: true })) {
      const rel = `${dir}/${entry.name}`;
      if (entry.isDirectory()) walk(rel);
      else if (entry.name.endsWith('.md')) docs.push(rel);
    }
  };
  walk('samples');
  walk('web/help');
  docs.push('README.md');
  const lost = [];
  for (const rel of docs) {
    const out = md.render(readFileSync(join(root, rel), 'utf-8'));
    for (const m of out.matchAll(/(Ctrl|Shift|Alt)\+(?=<\/|<code|\)|\s|\||<br|$)/gm)) lost.push(`${rel}: …${out.slice(Math.max(0, m.index - 30), m.index + 40).replace(/\n/g, ' ')}`);
  }
  say('설명서·예제의 키 표기', lost, docs.length);
}

// 자료 모음: 파일마다 같은 이름의 .expect.json 에 적은 대로 읽히는지
const corpus = join(root, 'tests/corpus');
const files = existsSync(corpus) ? readdirSync(corpus).filter((f) => /\.(csv|tsv)$/i.test(f)) : [];
const wrong = [];
for (const file of files) {
  const want = JSON.parse(readFileSync(join(corpus, file.replace(/\.\w+$/, '.expect.json')), 'utf-8'));
  const text = readFileSync(join(corpus, file), 'utf-8').replace(/\r\n?/g, '\n').replace(/^﻿/, '');
  const { rows, lines } = table.parseCsv(text, table.delimiterOf(text, file));
  const found = table.findRegions(rows, lines);
  const region = found.plain ? null : found.regions[found.best];
  const headers = region ? region.headers : rows[0];
  const body = region ? region.rows : rows.slice(1);
  const read = table.readTable(headers, body, { caption: region?.titles.join(' ') ?? '' });
  const got = {
    regions: found.regions.length, plain: found.plain, freq: read.freq, first: read.labels[0], last: read.labels.at(-1),
    points: read.labels.length, series: read.series.map((s) => s.name), units: [...new Set(read.series.map((s) => s.unit))],
  };
  for (const [key, value] of Object.entries(want)) {
    if (JSON.stringify(got[key]) !== JSON.stringify(value)) wrong.push(`${file} ${key}: ${JSON.stringify(got[key])} ≠ ${JSON.stringify(value)}`);
  }
}
say('자료 모음', wrong, files.length);
process.exit(bad ? 1 : 0);
