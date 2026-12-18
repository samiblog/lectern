// AI 에게 사용법 묻기 (D241): 지금 상황을 붙인 요청 글을 터미널에 넣는다 — 길잡이 스킬(skills/lectern-guide)이 설명서를 읽고 답하고,
// 그 쪽을 Lectern 에 띄운다 (`Lectern.exe --manual` · 터미널의 `lectern:` 링크 — app.py·help.js·terminal.js).
// 스킬을 설치하지 않았어도 되게 스킬 폴더와 설명서 폴더의 경로를 함께 준다. 넣기만 한다 — Enter 는 사람이 (D51).
// 입구: 탭 막대 'AI 요청' 메뉴, 명령 찾기, 사용설명서의 'AI 에게 묻기'·'이 쪽을 AI 와 해 보기'.
import { S, emit } from './store.js';
import { remoteMode } from './api.js';
import { solo } from './solo.js';
import { $ } from './util.js';
import { LANG, t } from './i18n.js';

const SKILL = 'lectern-guide';
const version = () => document.querySelector('meta[name="lec-version"]')?.content || '';
const sep = () => S.sep || '\\';

/** 요청 글을 넣을 터미널이 있는지 — 보기만 하는 프로젝트(예제)와 터미널을 끈 원격에는 없다. 사용설명서 창은 보기만이지만 메인 창의 터미널이 받는다 */
export const canAsk = () => !!S.tab && !(solo?.help ? S.tab.viewOnly : S.tab.readonly) && !(remoteMode() && !S.remote?.terminal);

/** 상태줄에 보이는 것 가운데 물음에 쓸 만한 것 — 점검 · 화면 N% · 물음 · 확인 · 근거 · 리서치 */
const STATUS = ['#lec-st-check', '#lec-st-zoom', '#lec-st-lint', '#lec-st-ask', '#lec-st-checked', '#lec-st-claims', '#lec-st-research'];

function statusText() {
  return STATUS.map((sel) => $(sel)).filter((b) => b && !b.hidden && b.offsetParent).map((b) => b.textContent.trim()).filter(Boolean);
}

/** 지금 문서의 종류와 보기 */
function docText() {
  const pane = S.pane;
  const cur = pane?.current;
  if (!cur || S.view?.type === 'overview' || cur.type === 'overview') return t('폴더 개요');
  if (!cur.path) return '';
  const view = pane.view;
  const kind = cur.type === 'code' ? t('코드')
    : view?.classList.contains('lec-deck') ? t('Lectern 슬라이드 — 슬라이드로 보기')
      : view?.classList.contains('lec-marp') ? t('Lectern 슬라이드 — 문서로 보기')
        : S.tab?.fileMap?.get(cur.path)?.research ? t('리서치 지도')
          : /\.pdf$/i.test(cur.path) ? 'PDF'
            : /\.(csv|tsv|xlsx?|txt)$/i.test(cur.path) ? t('자료')
              : /\.html?$/i.test(cur.path) ? t('HTML 문서') : t('Lectern 문서');
  const editing = pane.editor ? t(' · 전체 편집 중') : '';
  return `${cur.path} (${kind}${editing})`;
}

function terminalText() {
  const cls = document.documentElement.classList;   // terminal.js 가 단다
  if (!cls.contains('term-on')) return t('닫힘');
  return cls.contains('term-bottom') ? t('아래') : t('오른쪽');
}

/** 지금 상황 한 줄 — 판 · 화면 · 문서 · 상태줄 · 줄 · 터미널 (사용설명서 창이면 읽는 쪽) */
export function situation({ page = '' } = {}) {
  const parts = [`Lectern ${version()}`];
  parts.push(remoteMode() ? t('원격 (브라우저)') : solo ? t('따로 창') : t('창'));
  parts.push(LANG === 'en' ? 'English' : t('한국어 화면'));
  if (page) parts.push(t('사용설명서의 {page} 쪽을 읽는 중', { page }));
  else {
    const doc = docText();
    if (doc) parts.push(t('문서: {doc}', { doc }));
    const status = statusText();
    if (status.length) parts.push(t('상태줄: {items}', { items: status.join(', ') }));
    const line = $('#lec-st-here');
    if (line && !line.hidden && line.textContent.trim()) parts.push(t('줄: {line}', { line: line.textContent.trim() }));
  }
  if (!solo) parts.push(t('터미널: {where}', { where: terminalText() }));
  return parts.join(' · ');
}

function guideText() {
  const skill = `${S.skillsDir}${sep()}${SKILL}${sep()}SKILL.md`;
  return t('{skill} 스킬이 있으면 그 스킬대로 해 줘. 없으면 {path} 를 읽고 그대로 따라 해 (설명서 폴더: {manual}).',
    { skill: SKILL, path: skill, manual: S.manualDir || '' });
}

/** 'AI 에게 사용법 묻기' — 물음은 사람이 이어 쓴다 */
export function askPrompt({ page = '' } = {}) {
  return `${t('Lectern 사용법을 물을게.')} ${guideText()} ${t('짐작하지 말고 설명서를 읽고 짧게 답한 뒤, 가장 맞는 쪽 하나를 Lectern 에 띄워 줘.')}\n`
    + `${t('지금 상황')}: ${situation({ page })}\n${t('물음:')} `;
}

/** '이 쪽을 AI 와 해 보기' — 설명서 한 쪽의 기능을 사례로 */
export function tryPrompt(doc) {
  const name = doc.num ? `${doc.num} ${doc.title}` : doc.title;
  const path = `${S.manualDir || ''}${sep()}${doc.file}`;
  return `${t("Lectern 설명서의 '{name}' 쪽({path})을 읽고, 그 기능을 사례로 보여 줘.", { name, path })} ${guideText()} `
    + `${t("예제를 연습 폴더에 복사해 보일지, 내 프로젝트(지금 폴더)로 보일지 먼저 물어봐. 파일을 만들거나 고치기 전에는 무엇을 어디에 할지 말하고 물어봐.")}\n`
    + `${t('지금 상황')}: ${situation({ page: doc.num || doc.title })}\n${t('더 할 말')}: `;
}

/** 요청 글을 터미널에 — 메인 창이면 그 탭의 터미널, 따로 창이면 메인 창이 받는다 (terminal.js, D95) */
export function ask(text) {
  emit('term-paste', text);
}
