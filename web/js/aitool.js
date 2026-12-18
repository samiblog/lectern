// 터미널에서 쓰는 AI 도구 (D138): 화면의 이름과 요청 글이 따르는 표. 설정 ai_tool (설정 창의 '쓰는 AI 도구') —
// claude(Claude Code, 기본) | codex(Codex CLI) | antigravity(Antigravity CLI) | opencode(OpenCode) | any(여럿 — 이름을 정하지 않고 'AI').
// Lectern 은 이 도구들을 실행하지 않는다 — 사용자가 터미널에서 띄운다. 여기는 이름·지시 파일·스킬 폴더·이어 가기 명령뿐이고,
// 터미널에 무엇이 도는지 찾지도 않는다 (D69). 붙여 넣기가 네 도구에서 같은 까닭은 terminal.js 의 pasteText.

import { S, emit } from './store.js';
import { t } from './i18n.js';

/**
 * name: 짧은 이름('Codex로 보내기'), cli: 프로그램 이름, file: 프로젝트 지시 파일, skills: 개인 스킬 폴더, projectSkills: 프로젝트 스킬 폴더,
 * rules: Lectern 작성 안내 요약을 넣는 개인 파일 (D159 — Claude Code 는 개인 규칙 폴더의 한 파일, 다른 도구는 개인 지시 파일의 한 절),
 * resume: 하던 대화를 잇는 명령. 경로는 각 도구의 공식 문서로 확인했다 (2026-11-17 — 서버 aistatus.py 의 TOOLS 와 같게, 시험이 견준다)
 */
export const AI_TOOLS = {
  claude: { name: 'Claude', cli: 'Claude Code', file: 'CLAUDE.md', skills: '~/.claude/skills', projectSkills: '.claude/skills', rules: '~/.claude/rules/lectern.md', resume: 'claude --continue' },
  // Codex 의 개인 스킬은 ~/.agents/skills (~/.codex/skills 는 옛 자리), 개인 지시 파일은 ~/.codex/AGENTS.md (AGENTS.override.md 가 있으면 그것만 읽힌다)
  codex: { name: 'Codex', cli: 'Codex', file: 'AGENTS.md', skills: '~/.agents/skills', projectSkills: '.agents/skills', rules: '~/.codex/AGENTS.md', resume: 'codex resume --last' },
  antigravity: { name: 'Antigravity', cli: 'Antigravity', file: 'AGENTS.md', skills: '~/.gemini/config/skills', projectSkills: '.agents/skills', rules: '~/.gemini/AGENTS.md', resume: 'agy --continue' },
  opencode: { name: 'OpenCode', cli: 'OpenCode', file: 'AGENTS.md', skills: '~/.config/opencode/skills', projectSkills: '.agents/skills', rules: '~/.config/opencode/AGENTS.md', resume: 'opencode --continue' },   // ~/.claude/skills 도 읽는다
};

/** 고른 도구: 'claude'·'codex'·'antigravity'·'opencode'·'any' */
export const aiTool = () => (S.config?.ai_tool === 'any' || S.config?.ai_tool in AI_TOOLS ? S.config.ai_tool : 'claude');

/** 고른 도구의 표 — 여럿(any)이면 null */
export const aiInfo = () => AI_TOOLS[aiTool()] ?? null;

/** 짧은 이름: 'Claude'·'Codex'·'Antigravity'·'OpenCode', 여럿이면 'AI' */
export const aiName = () => aiInfo()?.name ?? 'AI';

/** 프로그램 이름: 'Claude Code'·'Codex'·'Antigravity'·'OpenCode', 여럿이면 'AI 도구' */
export const aiCli = () => aiInfo()?.cli ?? t('AI 도구', { alt: true });   // 영어는 문장 속 꼴 'your AI tool' — 설정 창 분류 이름은 보통 꼴 'AI tool'

/**
 * 우클릭 메뉴의 '{ai}로 보내기' (D248 — 0.129 까지 복사 항목 옆에 있던 '터미널' 단추를 대신한다): text(위치 '@경로 a~b행 ' 등)를
 * 최근에 쓴 터미널에 Enter 없이 넣는다 (D51·D194). 숫자 키를 누른 채 고르면 그 번호의 터미널에 (D137 — ui.js 가 term-target 을 단다).
 * 원격에서 터미널이 꺼져 있으면 ui.js 가 뺀다 (send)
 * @param {string} text
 * @param {Partial<MenuItem & object>} [more] hint 등
 * @returns {MenuItem}
 */
export const sendItem = (text, more = {}) => ({ label: t('{ai}로 보내기', { ai: aiName() }), tip: t('최근에 쓴 터미널에 (Enter 는 누르지 않음) — 숫자 키를 누른 채 고르면 그 번호의 터미널에'),
  send: true, action: () => emit('term-paste', text), ...more });

/**
 * 다듬기 점검 요청 (D148): ref 는 '@경로' 또는 '@경로 12~30행'. 순서·등급·건드리지 않을 것은 안내(web/help/review.md)가 정한다 —
 * 표를 먼저 보이고, 고치는 것은 사람이 고른 뒤. 문서 우클릭(docmenu.js)이 터미널에 Enter 없이 넣는다 (D51)
 */
export const reviewPrompt = (ref) => t('Lectern 의 다듬기 점검 안내({guide})를 읽고, 내가 쓴 {ref} 를 점검해 줘. 고치기 전에 표로 먼저 보여 줘.', { guide: S.reviewGuide, ref });

/**
 * 슬라이드 한 장의 요청 (D243 — 장 우클릭): ref 는 '@경로 12~30행' (그 장의 줄). 슬라이드 안내(S.slidesGuide)를 읽게 하고 그 장만 고치게 한다.
 * kind: polish(다듬기) · split(두 장으로) · visual(요점을 표·차트로) · headline(제목을 결론으로). 터미널에 Enter 없이 (D51)
 */
export const slidePrompt = (kind, ref) => {
  const ask = {
    polish: () => t('{ref} 장을 다듬어 줘 — 글을 줄이고 요점을 앞에 두고, 내용과 숫자는 그대로.', { ref }),
    split: () => t('{ref} 장이 너무 많으니 두 장으로 나눠 줘 — 장 사이에 --- 줄을 쓰고 둘째 장에도 제목을 달아.', { ref }),
    visual: () => t('{ref} 장의 요점을 표나 차트로 바꿔 줘 — 숫자의 흐름이면 차트, 견주는 것이면 표. 숫자는 그대로.', { ref }),
    headline: () => t("{ref} 장의 제목을 그 장이 말하는 결론 한 문장으로 바꿔 줘 (예: '매출 추이' → '매출이 3년째 늘었다'). 제목만 고쳐.", { ref }),
  }[kind]();
  const guide = S.slidesGuide ? t('Lectern 슬라이드 안내({guide})를 따르고, 그 장 밖은 고치지 마.', { guide: S.slidesGuide }) : t('그 장 밖은 고치지 마.');
  return `${ask} ${guide}`;
};

/**
 * 물음을 풀어 달라는 요청 (D235): asks 는 [{path, line, text}] (풀이가 없는 것만 — asks.js 가 고른다), file 은 풀이 문서 (프로젝트 맨 위).
 * 쓰는 법(쉬운 말, 새 어려운 말을 쓰지 않기, 출처, 같은 말은 한 절, '> 물음:' 줄의 꼴)은 안내(web/help/explain.md)가 정한다 — 문서 본문과 물음 표시는 고치지 않는다
 */
export const askPrompt = (asks, file) => [
  t('Lectern 의 풀이 안내({guide})를 읽고, 아래 물음을 {file} 에 풀어 줘. 문서 본문과 물음 표시는 고치지 마.', { guide: S.explainGuide, file }),
  ...asks.map((a) => `@${a.path} ${t('{a}행', { a: a.line })} 「${a.text}」`),
].join('\n');

/**
 * 내 문체 노트 요청 (D148): refs 는 견본의 '@경로'. 비었으면 사람이 견본을 이어서 적는다 (설정 창).
 * 세 칸(지킬 것·참고할 것·따라 하지 않을 것)과 저장할 곳은 안내(web/help/voice.md)가 정한다 — 저장하기 전에 보이고 묻는다
 */
export const voicePrompt = (refs = '') => (refs
  ? t('Lectern 의 내 문체 안내({guide})를 읽고, 내가 직접 쓴 {refs} 를 견본으로 내 문체 노트를 만들거나 보태 줘. 저장하기 전에 무엇을 찾았는지 먼저 보여 줘.', { guide: S.voiceGuide, refs })
  : t('Lectern 의 내 문체 안내({guide})를 읽고, 내가 직접 쓴 글을 견본으로 내 문체 노트를 만들어 줘. 저장하기 전에 무엇을 찾았는지 먼저 보여 줘. 견본: ', { guide: S.voiceGuide }));

/**
 * 원문의 색 빼기 요청 (0.113.2): 원문이 정한 색·모양은 사람이 고른 색 조합·도해 스타일(D212·D213)보다 먼저라 그대로 남는다.
 * ref 는 '@경로 12~20행'(그림 하나 — 고르기 창) 이나 '@경로'(문서 전체 — AI 요청 메뉴). 나누는 법은 작성 안내 4장의 '색 없이 나누는 법'
 */
export const uncolorPrompt = (ref, key = 'colors') => (key === 'style'
  ? t("Lectern 작성 안내({guide}) 4장을 읽고, {ref} 그림에 원문이 정한 모양·색(classDef·style·%%{init}%%·fillcolor 같은 것)을 빼 줘 — 내가 Lectern 에서 도해 스타일을 골라도 그것이 남는다. 강조는 :::key·:::warn·:::muted(Graphviz 는 class=\"key\")로 바꾸고, 블록 안의 표시 줄(스타일·색 번호)과 글은 그대로 둬. 고친 뒤 무엇을 바꿨는지 한두 줄로 알려 줘.", { guide: S.writingGuide, ref })
  : t("Lectern 작성 안내({guide}) 4장의 '색 없이 나누는 법'을 읽고, {ref} 의 그림·차트에 원문이 정한 색을 빼 줘 — 내가 Lectern 에서 색 조합을 골라도 그 색이 남는다. 색으로 나누던 것은 그 표대로(계열은 데이터의 열이나 층마다 datum, 강조는 투명도, 전망은 점선, 도해의 강조는 :::key·:::warn·:::muted) 바꾸고, 블록 안의 표시 줄(스타일·색 번호)과 데이터는 그대로 둬. 색 자체에 뜻이 있는 것(증가 빨강·감소 파랑 같은)은 빼기 전에 물어봐. 고친 뒤 무엇을 바꿨는지 한두 줄로 알려 줘.", { guide: S.writingGuide, ref }));

/**
 * 바꿔 쓰기 요청 (D155): ref 는 '@경로 12~18행'. 글을 다시 써야 하는 바꾸기(문단 셋을 표로, 표를 글로 풀어)는 규칙으로 할 수 없어 AI 에게 맡긴다 —
 * 바꿀 모양은 사람이 이어서 적고 Enter 를 누른다 (요청 글은 Enter 없이 — D51). 바꾸기 창의 '이 줄에 맞는 것'
 */
export const rewritePrompt = (ref) => t('Lectern 작성 안내({guide})를 따라 {ref} 를 다른 구성 요소로 바꿔 써 줘. 내용과 숫자는 그대로 두고 모양만 바꾸고, 고치기 전에 바꾼 모양을 먼저 보여 줘. 바꿀 모양: ', { guide: S.writingGuide, ref });

/**
 * 리서치 지도의 요청 글 (D219). map: 지도의 '@경로', links: 연결된 것의 '@경로' 들 (있는 것만, 지도에 나온 차례 — Lectern 이 고르거나 줄이지 않는다).
 * 지도의 형식과 Claude 가 지킬 것(문서를 옮기지 않고 링크로, 바뀐 질문은 날짜·까닭과 함께, 쓰기 전에 보여 주기)은 작성 안내의 '리서치 지도' 절이 정한다.
 * ': ' 으로 끝나는 것은 사람이 이어 적는다 (Enter 는 사람이 — D51)
 */
export function researchPrompt(kind, map = '', links = []) {
  const guide = S.writingGuide;
  const all = links.length ? links.join(' ') : t('(아직 연결된 것이 없습니다)');
  switch (kind) {
    case 'new': return t("Lectern 작성 안내({guide})의 '리서치 지도' 절을 읽고, 이 프로젝트에 리서치 지도를 하나 만들어 줘 — 머리 설정에 lectern: research 와 question. 하위 질문·평가 기준·잠정 목차를 제안하고, 만들기 전에 먼저 보여 줘. 질문: ", { guide });
    case 'frame': return t("Lectern 작성 안내({guide})의 '리서치 지도' 절을 읽고, {map} 의 질문으로 하위 질문·평가 기준·잠정 목차를 지도에 써 줘. 있던 것은 지우지 말고, 쓰기 전에 먼저 보여 줘.", { guide, map });
    case 'reframe': return t("{map} 의 핵심 질문을 바꾸려고 해. 머리 설정의 question 과 질문 절을 고치고, 바뀐 질문은 날짜와 까닭을 남겨 줘 (지난 질문은 지우지 말고). 하위 질문 가운데 맞춰 볼 것도 알려 줘. 바꿀 질문: ", { map });
    case 'gather': return t('{map} 의 하위 질문 하나를 조사해 줘. 모은 자료와 분석은 프로젝트에 파일로 두고, 지도의 그 하위 질문 아래에 링크로 이어 줘 — 다른 리서치가 가리키는 파일은 옮기거나 고치지 마. 수치는 코드로 계산해. 조사할 하위 질문: ', { map });
    case 'check': return t('{map} 에 연결된 요약·메모가 원문과 맞는지 표본으로 대조해 줘 — 맞음·다름·확인 못 함을 표로 먼저 보여 주고, 고치는 것은 내가 고른 뒤에. 연결된 것: {links}', { map, links: all });
    case 'recalc': return t('{map} 의 답과 연결된 문서에 나온 수치를 자료에서 코드로 다시 계산해 맞는지 표로 보여 줘. 고치는 것은 내가 고른 뒤에. 연결된 것: {links}', { map, links: all });
    case 'synth': return t("Lectern 작성 안내({guide})의 '리서치 지도' 절을 읽고, {map} 의 질문에 답해 줘. 연결된 것을 모두 읽어: {links}. 하위 질문마다 답과 근거 링크를 지도의 답 절에 쓰고, 근거가 모자란 하위 질문은 따로 알려 줘. 쓰기 전에 먼저 보여 줘.", { guide, map, links: all });
    case 'claims': return t('{map} 의 답에서 주장마다 근거를 표로 만들어 줘 — 머리행은 「주장 | 구분 | 근거」, 구분 칸은 사실·해석·가정 가운데 하나, 근거 칸은 연결된 문서의 링크([글](경로)). 근거가 없거나 약한 주장도 빼지 말고 근거 칸에 (출처 필요) 로. 연결된 것: {links}', { map, links: all });
    case 'counter': return t("{map} 의 결론을 뒤집을 수 있는 근거와 시나리오를 따로 찾아 줘 — 지금 결론에 동조하지 말고. 찾은 것은 파일로 두고 지도에 '반대 시나리오' 로 링크해 줘. 연결된 것: {links}", { map, links: all });
    case 'report': return t("Lectern 작성 안내({guide})를 따라 {map} 의 질문과 답을 엮어 보고서를 새 문서로 써 줘 — 근거는 연결된 것에서 ({links}). 다 쓰면 지도의 산출물 절에 링크해 줘. 함께 엮을 다른 리서치 지도가 있으면 여기에 더한다: ", { guide, map, links: all });
    case 'retro': return t('{map} 의 리서치를 돌아봐 줘 — 처음 질문과 바뀐 질문, 틀렸거나 빗나간 것과 그 까닭, 다음에 다르게 할 것. 지도의 기록 절에 쓰기 전에 먼저 보여 줘.', { map });
    default: return '';
  }
}

/** 하던 대화를 잇는 법 — 멈춘 프로그램을 다시 시작한 뒤의 안내 (terminal.js) */
export function aiResume() {
  const one = aiInfo();
  const say = (x) => t('{cli} 는 {command} 로 이어 갑니다', { cli: x.cli, command: x.resume });
  return one ? say(one) : Object.values(AI_TOOLS).map(say).join(', ');
}

/** 문서를 Lectern 슬라이드로 바꿔 달라는 요청 글 (한 줄 — D96). 원본은 그대로 두고 같은 폴더에 만든다 (상대 경로가 살아 있게). 사이드바 문서 행·탭 막대 'AI 요청' */
export function slideRequest(path) {
  const ask = t('@{path} 를 Lectern 슬라이드로 만들어 주세요. 원본은 고치지 말고 같은 폴더에 새 파일로 만드세요.', { path });
  return S.slidesGuide ? `${ask} ${t('작성 방법은 {path} 를 읽으세요.', { path: S.slidesGuide })}` : ask;
}
