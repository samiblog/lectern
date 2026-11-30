// 새 리서치 (D224): 사이드바 리서치 탭의 목록 아래 빈 자리 — 무엇을 해야 할지 보이게.
// - 질문 칸과 두 단추: 'AI 에 시작 요청' 은 새 리서치 요청 글(aitool.researchPrompt('new'))에 적은 질문을 붙여 최근에 쓴 터미널에 넣는다 (Enter 없이 — D51).
//   '빈 지도로 시작…' 은 새 문서 만들기 창(리서치 지도 종류 — 자리와 제목은 사람이 정한다)으로, 머리 설정과 권하는 절 제목만 든 지도를 만든다.
// - 리서치가 하나도 없으면 세 단계(질문 → 담기 → 막대의 요청)를 펼치고, 있으면 접는다.
// - 예제 리서치 지도(예제 프로젝트 — 보기만)와 사용설명서 '리서치 지도' 로 바로 간다.

import { S, emit } from './store.js';
import { $, toast, dirname } from './util.js';
import { t, LANG } from './i18n.js';
import { aiName, researchPrompt } from './aitool.js';

// 예제 프로젝트의 리서치 지도 (설치 폴더의 samples — 영어판 예제도 이 지도를 쓴다)
const EXAMPLE = 'research/리서치-3분기-구리-구매.md';   // i18n-ok — 예제의 파일 이름
const MANUAL = () => (LANG === 'en' ? { file: '7.5-research-maps.en.md', anchor: '' } : { file: '7.5-리서치-지도.md', anchor: '' });   // i18n-ok — 설명서의 파일 이름

const qBox = () => /** @type {HTMLTextAreaElement} */ ($('#lec-rs-q'));
const question = () => qBox().value.replace(/\s+/g, ' ').trim();

/** 리서치 탭을 그릴 때마다 (basket.render) — tab: 지금 프로젝트, hasMaps: 리서치 지도가 있는지 */
export function renderStart(tab, hasMaps) {
  const box = $('#lec-rs-start');
  if (!box) return;
  box.hidden = !tab;
  if (!tab) return;
  box.classList.toggle('first', !hasMaps);
  $('#lec-rs-steps').hidden = hasMaps;
  const ask = $('#lec-rs-ask');
  ask.textContent = t('{ai} 에 시작 요청', { ai: aiName() });
  ask.title = tab.readonly ? t('보기만 하는 프로젝트입니다 — 내 프로젝트에서 시작합니다')
    : t('{ai} 에게 이 질문으로 리서치 지도를 만들어 달라는 요청을 터미널에 넣습니다 (Enter 는 누르지 않음) — 평가 기준·하위 질문을 먼저 보여 줍니다', { ai: aiName() });
  const blank = $('#lec-rs-blank');
  blank.title = tab.readonly ? t('보기만 하는 프로젝트입니다 — 내 프로젝트에서 시작합니다')
    : t('머리 설정과 권하는 절 제목(질문·평가 기준·하위 질문·답·산출물·기록)만 든 새 지도 문서 하나 — 자리와 제목은 다음 창에서 정합니다');
  ask.disabled = !!tab.readonly;
  blank.disabled = !!tab.readonly;
  $('#lec-rs-example').hidden = !S.samples;
  $('#lec-rs-example').title = t('예제 프로젝트의 리서치 지도 — 질문·평가 기준·하위 질문·답이 채워진 모습 (보기만)');
}

/** 질문 칸으로 (탭 위 + 의 '새 리서치…') */
export function focusStart() {
  const box = $('#lec-rs-start');
  if (!box || box.hidden) {
    toast(t('먼저 폴더를 여세요'));
    return;
  }
  box.scrollIntoView({ block: 'nearest' });
  qBox().focus();
}

/** 새 지도를 둘 폴더의 처음 값 — 가장 최근에 고친 지도의 폴더. 지도가 없으면 null (만들기 창이 research·리서치 폴더나 맨 위를 고른다) */
function mapFolder(tab) {
  const maps = (tab.research?.maps || []).filter((m) => !m.error).sort((a, b) => (b.mtime || 0) - (a.mtime || 0));
  return maps.length ? dirname(maps[0].path) : null;
}

function ask() {
  if (!S.tab || S.tab.readonly) return;
  emit('term-paste', researchPrompt('new') + question());
}

function blank() {
  const tab = S.tab;
  if (!tab || tab.readonly) return;
  emit('new-doc', { dir: mapFolder(tab), section: 'research', kind: 'research', question: question() });
}

export function initResearchStart() {
  $('#lec-rs-ask').addEventListener('click', ask);
  $('#lec-rs-blank').addEventListener('click', blank);
  $('#lec-rs-example').addEventListener('click', () => emit('open-sample', EXAMPLE));
  $('#lec-rs-manual').addEventListener('click', () => emit('manual-at', MANUAL()));
  qBox().addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {   // Enter 는 시작 요청, Shift+Enter 는 줄 바꿈
      e.preventDefault();
      ask();
    } else if (e.key === 'Escape' && qBox().value) {
      e.stopPropagation();
      qBox().value = '';
    }
  });
}
