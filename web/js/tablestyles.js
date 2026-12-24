// 표 스타일 (D267): Lectern 문서의 표를 어떤 모양으로 보일지 — 열 가지를 미리 만들어 두고 번호로 고른다.
//
// - 번호는 줄·바탕·간격만 정한다. 색은 문서 스타일을 따른다 (밝은·어두운·내 스타일, 지면 틀) — base.css 의 table.lec-ts 가 문서 스타일의
//   글자색·바탕색·제목색·링크색을 섞어 쓴다. 종이('PDF·인쇄')에서는 보고서 양식의 먹색이다 (print.css).
// - 차례: 그 표의 표시 줄 > 문서의 기본 줄 > 설정 table_style (표시 줄은 tablemarks.js). 1 은 문서 스타일이 그리던 표 그대로다.
// - 번호는 바꾸지 않는다 — 새 스타일은 뒤에 붙인다 (tablemarks.TABLE_NAMES·config.TABLE_STYLES·스킬 build_docx.py 의 TABLE_LOOKS 가 수를 안다).
// - Lectern 슬라이드의 표는 슬라이드 스타일이 그린다 — 여기 것은 쓰지 않는다.

import { S } from './store.js';
import { TABLE_NAMES } from './tablemarks.js';
import { t } from './i18n.js';

const TEXT = [
  [t('기본'), t('문서 스타일이 정한 표 그대로')],
  [t('세 줄'), t('위·머리행 아래·맨 아래의 가로줄 셋만 — 논문과 학술 보고서의 표')],
  [t('줄무늬'), t('한 줄 걸러 옅은 바탕 — 행이 많거나 옆으로 긴 표를 줄 따라 읽기 좋다')],
  [t('진한 머리행'), t('제목색으로 채운 머리행에 흰 글자 — 발표용·제안서의 또렷한 표')],
  [t('옅은 머리행'), t('옅게 칠한 머리행과 가는 줄 — 본문 사이에서 튀지 않는 보고서의 표')],
  [t('격자'), t('칸마다 테두리 — 공문서·서식처럼 칸을 채워 읽는 표')],
  [t('첫 열 강조'), t('첫 열을 칠하고 굵게 — 항목마다 여러 값을 견주는 표')],
  [t('합계 강조'), t('합계·총계·소계·평균 행을 굵게 칠한다 — 결산·예산처럼 합이 중요한 표')],
  [t('넓은 간격'), t('줄 없이 넓은 간격 — 몇 줄 안 되는 요약 표')],
  [t('촘촘하게'), t('작은 글자와 좁은 간격 — 행과 열이 많은 부록의 표')],
];

/** 번호마다 그린 견본 — 예제 가이드 창에서 연다 */
export const TABLE_SAMPLE = 'guide/도해-스타일-예제/표-스타일-견본.md';   // i18n-ok (파일 이름)

/** 고를 수 있는 스타일 [{n, key, name, tip}] */
export const tableStyles = () => TABLE_NAMES.map(([key], i) => ({ n: i + 1, key, name: TEXT[i][0], tip: TEXT[i][1] }));

/** 설정의 기본 번호 (없는 번호면 1) */
export const defaultTable = () => (TABLE_NAMES[Number(S.config?.table_style) - 1] ? Number(S.config.table_style) : 1);

const SUM = /^(?:합|총|소|누)?\s*계$|^(?:총합|총액|전체|평균|합산)(?:\s*[(（].*)?$|^(?:합계|총계|소계|누계|계)\s*[(（].*$|^(?:grand\s+|sub-?)?totals?(?:\s*\(.*)?$|^(?:sum|average|mean|overall)(?:\s*\(.*)?$/i;   // i18n-ok (표의 글)
/** 합계·평균 행의 첫 칸인지 */
export const isSum = (text) => SUM.test(String(text ?? '').trim());

/** 표 하나를 번호 n 의 모양으로 — 번호가 없거나 틀리면 설정의 것. 그린 번호를 돌려준다 */
export function styleTable(table, n = Number(table.dataset.ts)) {
  const now = TABLE_NAMES[n - 1] ? n : defaultTable();
  for (const c of [...table.classList]) if (/^lec-ts(?:-|$)/.test(c)) table.classList.remove(c);
  table.parentElement?.classList.toggle('lec-ts-wrap', now > 1);
  if (now === 1) return now;
  table.classList.add('lec-ts', `lec-ts-${TABLE_NAMES[now - 1][0]}`);
  for (const row of table.tBodies[0]?.rows ?? []) row.classList.toggle('lec-sum', isSum(row.cells[0]?.textContent));
  return now;
}
