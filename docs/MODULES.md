# JS 모듈

`web/js/` 의 모듈이 하는 일. 새 모듈을 만들면 한 행을 더한다 (`tests/test_rules.py` 가 빠진 것과 남은 것을 잡는다).

| JS 모듈 | 역할 |
|---|---|
| bootguard.js | 시작 스크립트를 못 받으면 다시 불러옴 (D81 — 일반 스크립트, `data-boot` 를 단 것이 대상, 세 번 뒤 `#lec-boot-fail`) |
| main.js | 초기화, 툴바, 단축키 (발표 중이면 키를 모두 present.js 로) |
| store.js | 상태 `S` 와 이벤트 버스 (`on`/`emit`). 이벤트 목록이 파일 머리에 있음. `S.root`·`S.tree` 등은 선택된 탭의 값 |
| tabs.js | 프로젝트 탭 — 탭 막대, 폴더 열기(새 탭)·닫기·고르기·끌어 옮기기(`moveTab` → `/api/tab-move`, D163), 처음 고를 때 트리·마지막 문서, 서버의 탭 목록에 맞추기, 시작 화면 |
| panes.js | 문서 칸 — 문서 탭마다 하나를 겹쳐 두고 선택된 칸만 보임, 선택된 칸에 id 옮겨 달기 |
| solo.js | 독립창 (D95) — 주소의 `?solo=` 를 읽어 `solo` 로 알린다. 다른 모듈이 모두 읽으므로 아무것도 불러오지 않는다 |
| doctabs.js | 문서 탭 (D64·D67) — 문서 탭 줄과 오른쪽 끝 열린 문서 탭 목록(`listMenu`), 'open' 이벤트를 받아 여는 곳 정하기(`openTarget` — 열린 탭으로·새 탭·지금 탭, 두 번 누르기는 `openTwice` — 지금 탭에서 연 것을 새 탭으로), 새 탭(`openInNewTab` — 20개가 차면 가장 오래 안 본 탭), 닫기, 끌어 옮기기(`moveDocTab` — D163), Alt+1~8·Alt+9, 다음 실행에 되살리기(`restoreDocTabs`·`openDocs`) |
| tabdrag.js | 탭 끌어 옮기기 (D163) — 프로젝트 탭 막대·문서 탭 줄에서 같은 줄 안으로 (`dragTabs` — 6px 움직여야 끌기, 놓일 자리 막대, 줄 끝 스크롤, Esc 그만두기, 끈 뒤의 click 버림). 마우스로만 |
| nav.js | 화면 이동, 뒤로/앞으로 (D78 — 같은 문서 안에서 뛴 자리도: `noteJump`·`keepPlace`·`showPlace`), 다시 그리기 (칸마다), 탭을 처음 열 때 마지막 문서·위치 |
| doc.js | 문서 렌더링 후처리 (링크·이미지·표·코드·콜아웃·frontmatter) |
| markdown.js | markdown-it 설정, 수식 규칙, mermaid 코드 블록 |
| overview.js | 폴더 개요 화면 — 종류(문서·자료·코드·작업·모두, D233 — ovkinds.js)를 고르고, 맨 아래 마인드맵(foldermap.js) |
| tree.js | 사이드바 탭 바꾸기·트리·필터·우클릭 메뉴, 트리의 키(↑↓·→←·글자 — 코드·자료 목록과 같게, D169) |
| recent.js | 사이드바 '최근 변경' 탭 — '문서'·'코드'·'자료' 버튼, 문서(트리)와 코드·자료(GET /api/others/recent)를 섞어 최근 것부터 (D50) |
| others.js | 사이드바 파일 탭의 네 묶음 — 위에서부터 '문서'(트리)·'코드'·'자료'·'폴더'(한 번에 하나만 펼침)와 코드·자료·폴더의 탐색기 같은 목록 (GET /api/others 를 화면이 나눔, '폴더'는 문서·파일·코드를 합친 한 트리 — D169). Ctrl+Shift+E 의 `focusFiles`, 다른 탭의 파일 행 동작(`bindFileRows`)·파일 메뉴도 여기 |
| icons.js | 사이드바 목록의 파일 종류 아이콘 (확장자 → 종류, md·html 은 문서) |
| terminal.js | 오른쪽 터미널 — xterm.js(처음 열 때 불러옴), 탭마다 터미널 여러 개(`tab.terms`·고른 것 `tab.term` — 머리줄의 터미널 탭·+·×, 5개까지, D69 — 오른쪽에 둘 이상이면 위아래로 쌓은 칸 `term.pane`·경계·`tab.termWeights`, D137), 번호로 보내기(`pasteToTerminal` 의 `n` — Shift+숫자·메뉴의 숫자+누르기), 긴 폴링으로 출력·키 입력 보내기, 패널 열기·닫기·폭, 탭을 닫기 전에 묻기, 사용설명서 링크 `lectern:7.6#절` (D241 — 누르면 'manual-page') |
| spread.js | 모두 펼치기 (D73) — 문서 탭 줄 오른쪽 끝 ▦, `html.spread-on` 이면 `#lec-main` 이 격자·`#lec-panes` 는 display: contents 라 선택된 탭의 칸(`.sp-cell`)이 그대로 격자의 칸, 자리는 `layoutOf`(터미널은 오른쪽 아래 한 칸 — 오른쪽 패널 `#lec-term` 그대로), 칸 머리(`.sp-head`), 칸을 누르면 `selectDocTab`, 펼치면서 연 터미널만 끝낼 때 감춤 |
| tabtools.js | 탭 막대의 단추들 (D193) — 개요(프로젝트 개요)·바뀜 N(안 본 바뀐 문서의 수 `tab.changed`, 누르면 이 문서의 다음 바뀐 곳 → 다음 바뀐 문서)·한 일(이 프로젝트의 한 일 탭 — activity.js, D218)·스타일(md 문서 스타일 창)·내보내기(인쇄, PDF·html·Word 로 저장과 슬라이드의 pptx·html 로 전환을 한 메뉴로 — 있던 창을 연다. 따로 있던 [인쇄] 는 걷었다)·AI 요청(요청 글을 'term-paste' 로 터미널에, Enter 없이). 설명 풍선 `#lec-tabtip` — 단추에 이름을 적지 않고 올리면 바로 아래에 (title 을 `data-tip`·`aria-label` 로 옮긴다, 설명을 바꿀 때는 `setTip`). 독립창에는 프로젝트의 셋이 없다 |
| gather.js | 터미널 모음 — 툴바 버튼, 탭마다 칸 하나의 격자(문서 화면 위를 덮음), 칸으로 각 탭의 고른 터미널 화면을 옮겨 보이고 닫으면 되돌림(터미널이 여럿이면 칸 머리의 번호로 — D69), 칸 크게·이 프로젝트로·다시 시작, '실행 중' 표시 |
| editor.js | 편집 모드 (D54) — 칸 위를 덮는 CodeMirror 5 (처음 편집할 때 불러옴), 저장·그사이 바뀜 묻기·저장하지 않은 것 묻기 (nav 의 leave guard, 탭 닫기, POST /api/editing), 위치 잇기 (D55 — 아래 화면을 편집기의 지금 보는 곳에 맞춰 둠, 목차·모아 보기·검색에서 고르면 편집기가 그 줄로) |
| editsync.js | 위치 잇기의 계산 (D55) — 읽는 화면의 원문 줄 자리(md 의 data-lines·코드의 줄·html 의 제목), 줄 ↔ 화면 높이, 편집으로 늘거나 준 줄 옮기기 |
| codeview.js | 코드 읽기 화면 (D43) — 코드 파일을 줄 번호·언어 색(highlight.js)으로, 보는 동안 수정 시각을 보고 다시 그림, '편집기로 열기'·'전체 복사'. 자료 파일(csv·tsv·txt·log, D60)도 — UTF-16·CP949 로도 읽고, csv·tsv 는 csvview.js 의 표 |
| csvview.js | CSV 표 (D60) — 머리행 어림, 열마다 거르기(`matcherOf`)·머리행 정렬·통계 줄(`statsOf`), 행은 `tr.cv-line[data-line]`(원문 줄). 요약 줄·계산 열(`st.calcs`, 열 머리 메뉴 `columnMenu`)·표 영역(`pickRegion`·`drawRegions`·`markRange`)·지금 보이는 표(`shownTable`) — D86 |
| outline.js | 코드 화면의 목차 — 언어마다 클래스·함수·메서드·구분 주석, 설정 파일은 키·섹션 (줄 단위 규칙), 확장자 → 언어 |
| notes.js | 프로젝트 메모 (D92) — 탭 막대 '메모'·Alt+M 의 오른쪽 패널, 카드(제목·본문·할 일·색·고정), 저장과 합치기. `tab.notes`, 'new-note' 로 더한다 |
| notesdata.js | 메모의 글 (D92, DOM 없음) — `.lectern/notes.md` ↔ 메모 목록, 할 일 줄 다루기 (`parseNotes`·`writeNotes`·`toggleTask`) |
| activity.js | 한 일 (D218 — 0.113 까지의 업무 관리를 걷고 바꿈) — 문서 탭 하나의 화면 `activity` (path '' 이 프로젝트, '*' Lectern 에서 연 프로젝트 모두 — `nav.addRenderer` 로 등록한 `showActivity`). GET /api/activity 를 날마다 Claude 세션(제목·시각·요청 — [요청 보기]·[이어 하기]: `claude --resume <세션>` 을 'term-paste' 로, Enter 없이)과 그 세션이 만들고 고친 파일, 그 밖에 바뀐 파일(만듦·가져옴·고침)로. 기간(오늘·어제·이번 주·지난 주·이번 달·날 고르기)·거르기·[Markdown 으로 복사]·[AI 에 정리 요청]. 닫힌 프로젝트의 파일을 누르면 그 프로젝트를 탭으로 열고. 목차 패널에는 날짜. 툴바 [한 일]·Alt+W 는 모든 프로젝트, 탭 막대 [한 일] 은 이 프로젝트 (`openActivity`, 'activity' 이벤트). 읽기만 한다 |
| activitydata.js | 한 일의 계산 (D218, DOM 없음 — rules_check 가 Node 에서) — 기간(`rangeOf` — 이번 주는 월요일부터), 날마다 묶기(`group` — 세션은 그날의 요청·쓰기, 쓰기는 파일마다 하나, 세션 아래에 보인 파일은 그 밖에서 뺌, 복사해 온 파일은 가져옴), 거르기(`filterDays`·`matcher`) |
| research.js | 리서치 지도 (D219) — 머리 설정 `lectern: research` 인 문서가 리서치 하나. GET /api/research 를 탭마다(`tab.research`) 받아, 지도 문서를 보는 칸의 글 위에 지도 막대(`.rs-bar` — 질문·연결 n·빈 곳·[요청 ▾])를, 상태줄에 '리서치 n'(지금 문서를 가리키는 지도 — 거꾸로 연결)을. 요청 글은 단계마다(좁게·쌓기·깎기·결과물) `aitool.researchPrompt` 를 'term-paste' 로 — 탭 막대 AI 요청 메뉴도 `researchMenuItems`·`newResearchItem` 을 쓴다. 연결을 누르면 그 문서·근거함·폴더 개요로. 근거 (D220 — 담기가 리서치의 일부): 막대의 '근거 n'(그 리서치의 근거함 — `clipstore.boxesOf`, 하나면 펼치고 여럿이면 고르고 없으면 '여기에 담기' 로 근거함을 만들어 지금 리서치로), 요청 글에 근거함의 `@.lectern/clips/…` 도, 'clips' 를 듣고 근거 수를 다시. 지도는 읽기만 한다 |
| researchdata.js | 리서치 지도의 계산 (D219, DOM 없음 — rules_check 가 Node 에서) — 연결(`linksOf` — 경로마다 한 번, 밖은 빼고), 거꾸로 연결(`backlinksOf` — 한 문서를 여러 지도가), 요청 글의 `@경로`(`atPaths`), 빈 곳의 차례(`gapsOf`), 이름(`mapName`), 마인드맵의 나무(`mapTree` — D225: 가운데는 질문, 가지는 절 제목과 목록 항목, 항목의 연결은 지도가 읽은 연결과 맞추고, 연결 없는 하위 질문·빈 절 표시, 기록 절은 접음) |
| asks.js | 물음 (D235) — 읽다가 모르는 글에 단 `<mark class="ask">`. GET /api/explain 를 탭마다(`tab.explain` — 풀이 문서 `풀이.md`·`explanations.md` 의 `> 물음:` 줄) 받아 그린 물음에 ✓(class solved), 상태줄 '물음 n · 풀이 m'(`#lec-st-ask` — 지금 문서의 원문에서 `askdata.asksIn`) 과 그 메뉴. 요청 글은 `aitool.askPrompt` 를 'term-paste' 로 (풀이가 있는 것은 뺀다). 메뉴 항목 `askItems`(물음 하나 — wordpick·tree)·`docAskItems`(문서 하나 — tree·tabtools·상태줄). 지우기는 lineedit 의 'clear-marks' (color 'ask') |
| checked.js | 확인 (D236) — 읽고 납득한 문서를 '확인함' 으로. GET /api/checked 를 탭마다(`tab.checked` — `.lectern/checked.md` 의 적힌 문서와 지금 상태 ok·changed·missing) 받아 상태줄 '확인 전 · ✓ 확인함 · 확인 뒤 바뀜'(`#lec-st-checked`)과 그 메뉴, 사람이 누를 때만 POST /api/checked. 리서치 지도 막대의 '확인 m/n'(research.js 가 `followOf`·`checkOf`·`checkText` 로) |
| claims.js | 근거 층 (D237) — 주장-근거 표(머리행에 주장·근거 열)가 든 문서면 GET /api/claims 를 받아 주장 칸 끝에 근거 상태(.lec-claim — 글자 없이 CSS 로, 결과물에서는 걷음), 상태줄 '근거 m/n'(`#lec-st-claims`)과 상태마다 주장 목록·다시 볼 주장을 터미널에. 표시를 누르면 근거를 연다. 확인(D236)·근거 파일이 바뀌면 다시 |
| mindmap.js | 리서치 지도의 마인드맵 (D225) — 막대의 '마인드맵' 을 켜면(설정 `research_mindmap`) 막대 아래(`.rs-mm`)에 `researchdata.mapTree` 의 나무를 Markmap(`web/vendor/markmap` — markmap-view·d3, 처음 펼 때 불러온다)으로. 노드의 글은 `html` 로 짓고, 연결을 누르면 그 문서·글을 누르면 지도의 그 줄·동그라미는 접고 펼침. Ctrl+휠 확대·끌어 옮기기, 맞추기·닫기. 나무가 같으면 다시 그리지 않는다. 보기만 한다 |
| foldermap.js | 폴더 개요의 마인드맵 (D231) — 하위 폴더가 있는 폴더의 개요 맨 아래(`.ov-mm`)에 개요의 종류(D233 — `ovkinds.kindTree`: 문서는 사이드바 '문서' 트리, 자료·코드·모두는 문서 외 파일 트리, 작업은 형광펜·할 일이 있는 문서)의 그 폴더 아래를 mindmap.js 의 Markmap 으로. 잎 서른여섯까지 얕은 곳부터 형제 폴더를 함께 펼치고, 높이는 나무에 맞춘다(배율 1 까지, 칸에 맞춰 0.85 까지 줄임). 문서를 누르면 그 문서·폴더는 그 폴더의 개요·동그라미는 접고 펼침. 개요를 다시 그려도 같은 폴더면 요소를 옮겨 놓는다 (접고 펼친 것·확대 그대로). 설정 `overview_mindmap` — ✕ 로 끄고 '마인드맵으로 보기' 로 켠다. 보기만 한다 |
| folderpick.js | 원격 모드의 폴더 열기 창 (D234 — `tabs.chooseAndOpen` 이 원격 모드에서만 부른다): 열 수 있는 곳 안의 폴더를 `/api/remote/folders` 로 둘러보고(누르면 그 안으로·↑ 위로·맨 위는 열 수 있는 곳들), 경로 칸의 ▾ 는 최근에 연 폴더(`/api/recent`), '새 폴더' 는 지금 폴더 안에 하나(`/api/remote/folders/new`), '열기' 는 지금 폴더를 고른다. 처음 자리는 지금 프로젝트의 위 폴더 |
| ovkinds.js | 폴더 개요의 종류 (D233) — 머리의 단추 '문서 · 자료 · 코드 · 작업 · 모두'(`kindButtons`), 처음 종류는 사이드바에서 펼친 묶음(`kindOf` — `others.openSection`). 자료·코드·모두는 `others.overviewTree`(문서 외 파일 트리 — 제외 폴더는 뺀다), 작업은 `tree.loadMarks` 의 형광펜·할 일을 그 폴더 아래로 잘라 최근 변경·하위 폴더·이 폴더의 파일(작업은 문서마다의 줄 — 누르면 그 줄로)을 짓는다(`kindData`·`kindParts`). 마인드맵(foldermap.js)도 `kindTree`·`nodesAt` 를 쓴다. 보기만 |
| researchstart.js | 리서치 탭의 '새 리서치' 칸 (D224) — 목록 아래(`#lec-rs-start`): 질문 칸, AI 에 시작 요청(`researchPrompt('new')` + 질문 → 'term-paste'), 빈 지도로 시작…('new-doc' 의 research 종류 — newdialog·newdoc 이 머리 설정과 권하는 절 제목으로 새 문서 하나), 리서치가 없으면 세 단계, 예제 리서치 지도('open-sample')·사용설명서 7.5('manual-at') |
| datepick.js | 달력 입력 (D149) — 날짜 하나를 고르는 작은 달력(`pickDate` — 키보드, 빠른 단추, 점 찍을 날). 한 일의 '날 고르기'(D218), 한 줄 편집·전체 편집의 Ctrl+; 와 넣기 창의 '날짜' |
| charpick.js | 특수 문자 넣기 (D165) — 묶음마다 칸으로 보이고 하나를 고른다 (`pickChar` — 목록은 web/data/chars.json, 맨 위는 최근 넣은 것 `recent_chars`, 이름·초성으로 거르기, ←↑↓→·Enter·Esc). 넣는 것은 부른 쪽 (칸·편집 모드·넣기 창) |
| html.js | 자동 이스케이프 (D89, DOM 없음) — `html` 태그의 값은 글로 들어간다. 화면에 넣는 길은 `setHtml`·`addHtml`, 이미 안전한 HTML 은 `raw`, 결과는 `Safe`. 조각은 배열로 잇는다 |
| i18n.js | 화면 언어 (D46) — `t('한국어 문구', {값})` 와 index.html 글자 바꾸기(`translatePage`). 언어는 서버가 `<html lang>` 으로 준다 |
| help.js | 사용설명서(F1 — web/help/manual/ 의 문서 트리(D182)를 사이드바·문서 위를 덮는 읽기 화면이나 사용설명서 창으로, 왼쪽 문서 트리·찾기 칸, Ctrl+F 는 지금 문서 안)와 단축키 표(툴바 '?', Ctrl+/). 단축키 목록 `SHORTCUTS`. 쪽 번호로 열기 `openManualAt('7.6#절')` ('manual-page' — `--manual`·터미널 링크, 절 이름은 느슨하게 `headOf`), 'AI 에게 묻기'·'이 쪽을 AI 와 해 보기' (D241) |
| askai.js | AI 에게 사용법 묻기 (D241) — 요청 글에 붙일 지금 상황(`situation` — 판·모드·화면 언어, 읽는 쪽이나 문서의 종류, 상태줄 칩, 줄, 터미널), 묻기(`askPrompt`)·이 쪽을 해 보기(`tryPrompt`), 보낼 수 있는지(`canAsk` — 보기만인 프로젝트·원격의 꺼진 터미널은 아니다). 'term-paste' 로 넣는다 |
| watch.js | 1초 폴링으로 변경 반영 (모든 탭을 한 번에, 숨은 탭은 고를 때 다시 그림) |
| toc.js / find.js / palette.js | 목차(제목 아래에 표·그림 등 구성 요소, 종류 버튼) / 문서 안 찾기 / Ctrl+P (문서·코드 — 문서 탭 줄의 + 로 열면 새 탭에서, 맨 위에 '새 문서 만들기…', ':' 줄로 가기, '>' 명령 찾기 — D170) |
| commands.js | 명령 찾기(Ctrl+Shift+P — D170)의 목록: 이름·묶음·단축키·할 일. 여러 모듈의 동작을 모으므로 main.js 만 부르고 `palette.setCommands` 로 넘긴다 |
| fold.js | 제목을 눌러 절 접기·펴기, Ctrl+Shift+[ ] 현재 절, Ctrl+Alt+[ ] 모두 (D170) |
| wordpick.js | 읽는 화면에서 글을 고르고 서식 (D142) — 낱말 옮기기·넓히기(→·←·Shift+→·←·Home·End, 현재 줄의 → 는 첫 낱말), 고른 글의 서식 키(B·I·S·M·F, Ctrl+B 등 — 저장은 lineedit.formatShown), F2 로 같은 글을 고른 칸, 우클릭의 서식 상자(`wordMenu` — main.js 가 docmenu.js 에 잇는다) |
| spotlight.js | 현재 위치와 하이라이트 (D74·D75) — 현재 위치(`pane.here` 원문 줄, 삼각형 `.lec-here`, 누르기·↑·↓·스크롤 따라오기·'reveal'), 고른 줄(`anchor`·`focus` 원문 줄 — Insert·Ctrl+L·Shift+Enter, Shift+누르기·끌기·↑·↓), 고른 줄의 라이트인 줄 하이라이트(`dimmed` — D118), 장 하이라이트(한 장만 그대로, ↑·↓·PageUp·PageDown 으로 앞뒤 장). 그 밖은 칸에 겹친 덮개(`.lec-spot`)가 회색으로 덮는다. 키는 `spotKey`(main.js 의 keydown — Shift+→ `sendLit`·Shift+← `copyLitRef`·Ctrl+C `copyLitSource`), 상태줄 `#lec-st-lit`. `litAt(y)` 로 우클릭 메뉴가 하이라이트한 곳의 선택 상자를 띄운다 (docmenu.js 의 `litMenu` — 코드 화면도) |
| lineedit.js | 한 줄 편집 (D76) — 'line-edit' 이벤트·본문 두 번 누르기(`onDoubleClick`)로 시작, 할 일 체크 칸(`onTaskClick`), `lineSlot` 의 Range 내용을 떼고 `.lec-line-edit` 칸을 넣음, 앞뒤 표시 잠금(`splitText`·`splitCode`·`splitRow`), 저장(`replaceLines` — 원문을 새로 받아 그 범위만, 밀렸으면 `locateLines`), ↑↓ 이어서, 되돌리기·다시 하기(`undoLineEdit`·`redoLineEdit` — main.js 의 Ctrl+Z·Ctrl+Y, 기록은 파일마다). 편집 중에는 `pane.lineEdit` (nav.refreshView 가 다시 그리기를 미룸) |
| lineunits.js | 줄 단위 (D75) — 화면(md·코드 화면)의 원문 줄과 그 자리 (`collectUnits` — 줄마다 가장 안쪽 `[data-lines]` 블록, 여러 줄 블록은 `\n` 자리로 나눈 Range, 코드는 줄, 표의 구분 줄 등은 이웃에), `unitAt`·`indexOfLine`·`markOf` |
| textsize.js | 툴바의 글자 크기 − 100% + (설정 font_scale, CSS 변수 --md-scale = 배율 × 기준 1.1 — D47) |
| lineops.js | 줄 구조 편집의 계산 (D83, DOM 없음) — 원문 줄 배열 → 바뀐 줄 배열 또는 `{error}`: 새 줄(`planNew`·`insertLine`), 나누기·합치기(`splitLine`·`joinLine`), 복제(`duplicateLine`), 레벨(`indentItem`·`outdentItem`), 옮기기(`moveLines`), 지우기(`deleteLines`), 저장할 범위(`diffRange`) |
| linefind.js | 밀린 줄 찾기 (D76, DOM 없음) — `locateLines`: 그 자리, 아니면 앞뒤 300줄 안에서 같은 줄들이 하나뿐일 때 그 자리 |
| linenums.js | 줄 번호 (D80) — 툴바 `#lec-btn-lines`·Alt+L(설정 line_numbers), 칸마다 스크롤 상자에 덮개 `.lec-gutter`, `collectUnits` 의 단위마다 원문 줄 번호, md 문서만 |
| docwidth.js | 툴바의 문서 폭 [좁게][폭 100%][넓게] (D68 — 설정 doc_width, CSS 변수 --md-wide 를 md 본문과 슬라이드 보기(D240)의 max-width 에 곱함, '가득' = 칸 폭) |
| toolbarfit.js | 툴바를 한 줄에 (D230) — 폭 기준(@media)으로도 넘치면(원격 모드의 '원격' 표시·다른 글꼴) 넘치는 만큼만 fit-1 이름 빼기 → fit-2 좁히기 → fit-3 옆으로 넘기기, 폭이 바뀔 때마다 다시 잰다 (ResizeObserver) |
| tablefit.js | 표 열 너비 — 모든 열 맞추기(D173 — 열마다 가장 긴 낱말 폭부터, 후보 다섯: 표가 가장 낮아지게·열 평균 비례·그 제곱근·두 낱말 폭, table-layout: fixed)와 첫 열 넓히기(D68)를 그려 보고 나은 것 (10% 넘게 높은 것은 빼고, 옆 스크롤은 마지막 수단) (`fitTables(view)` — doc.js 가 바꿔 끼운 뒤, 표 상자의 ResizeObserver·text-size 로 다시, 단계마다 모든 표를 한꺼번에) |
| tablefitplan.js | 표 열 너비의 계산 (D173, DOM 없음) — 잰 값으로 열 폭 후보를 짓고(`plan`·`planAvg`·`planPair`·`scrollPlan`) 그려 잰 나쁨으로 고른다(`choose`). 규칙 시험 `tools/edges/tablefit_cases.js` 가 node 에서 임의의 표로 본다 |
| diffmark.js | 자동 새로고침 때 바뀐 블록 강조, 상태줄 '바뀐 곳' 버튼과 F7·Shift+F7 (D170) |
| search.js | 사이드바 '검색' 탭 — 맨 위에 이름이 맞는 파일(문서·코드·자료), 그 아래 문서·코드 본문 검색 (서버는 lectern/search.py) |
| pdfview.js | PDF 보기 (D201) — pdf.js(web/vendor/pdfjs)로 문서 칸에. 보이는 쪽만 그림·글 층·링크, 지금 쪽, 확대, 책갈피 목차, 찾기(pane.findProvider), 고른 글 담기(`pdfHere` — 담은 곳은 그 쪽), Shift+→ 로 `@경로 N쪽`. 보기만 |
| parts.js | 모아 보기 — 문서 탭 하나의 화면 (D196 — 화면 종류 `parts`, `nav.addRenderer` 로 등록한 `showParts`. 0.102 까지는 사이드바 탭). '문서 속 요소' / '문서 정보'(D62) / '파일 종류'(D50). 문서 속 요소는 범위(프로젝트·폴더)의 문서를 화면 밖에서 그려 목차와 같은 규칙(`toc.js` 의 `readParts`)으로 세고, 종류마다 문서별 묶음에 실제 요소(캡션·몸체·주·자료)를 옮겨 와 펼친다 — 묶음이 보일 때 (`fillGroup`). 할 일·링크·출처는 한 줄씩. 내용으로 거르기와 맞은 낱말 표시, '새 문서로'·'AI 에', 출처 줄로 그 문서의 그 자리로, 우클릭은 Claude용 위치·원문 복사·담기 (D61·D63), 목차 패널에 모은 것의 차례 |
| settings.js / position.js | 설정 창 (톱니, Ctrl+,) / 탭마다 마지막 문서·스크롤 위치 기록 |
| pathlink.js | 본문 속 경로 표기(`src/app.py:42`) 자동 링크 |
| resize.js | 사이드바·목차 폭 조절 (경계 끌기, 두 번 누르면 기본 — 설정 sidebar_width·toc_width) |
| htmldoc.js | html 문서 보기 — 스크립트 없는 같은 출처 iframe (css/frame.css 를 넣는다) |
| docmenu.js | 본문 우클릭 메뉴 (텍스트·원문·표·그림 복사, Claude용 위치, 담기·보내기 — D63·D65) |
| printdoc.js | 인쇄와 PDF로 저장 (D131), 'PDF·인쇄' 창 (D134 — 옵션: 글꼴·여백·쪽 머리·쪽 번호, 설정에 남김. 미리보기: 창의 `pdf_preview` 가 만든 PDF 를 `/pdf-preview/<토큰>.pdf` 로 iframe 의 PDF 보기에, 옵션을 바꾸면 다시 — 늦게 온 것은 버림. 저장은 그 토큰으로 미리 본 그대로, 인쇄는 미리 본 PDF 를). 인쇄 직전에 `#lec-print-page` 에 쪽 머리(문서 제목·날짜, CSS 글자로 막아서)와 여백 상자 글꼴, 슬라이드면 기본 쪽 크기를 슬라이드 크기로 적고, 늦게 불러오는 그림을 불러 둔다. 'PDF로 저장…' 은 창의 `save_pdf`(저장 대화상자 → WebView2 Page.printToPDF), '인쇄…' 는 인쇄 창. 설정 `print_font` 를 루트의 `data-print-font` 로 (양식은 `web/themes/print.css`) |
| basket.js | 담기·보내기 (D63·D65·D197) — 조각 만들기(`snippetOf`), 사이드바 '리서치' 탭(D220 — 리서치 지도마다 묶음 줄(`groupsOf`·`groupRow` — 누르면 지도, ● 는 지금 리서치 `hereResearch`, 우클릭 지도 열기·여기에 담기·새 근거함…), 그 아래 근거함과 조각, 끝에 분류 전 — 문서 목록처럼, D198), 근거함 우클릭 리서치에 붙이기…·떼기(`attachMenu` — 근거함 파일의 머리 줄만), 다른 근거함 고르기(`boxMenu` — 창은 boxpick.js), 보낼 곳 고르기 창(`#lec-insert` — 편집 중인 곳·새 문서·문서 탭에 열린 문서, 자리), Claude 에 맡기기 |
| clipdata.js | 근거함의 글 (D197, DOM 없음) — `.lectern/clips/<이름>.md` ↔ {title, note, items, research}, 리서치와의 짝은 머리 줄 `<!-- lectern-research path=… -->` (D220 — 없으면 분류 전), 그사이 바뀐 파일과 합치기(`mergeBox` — 제목·설명·리서치를 고쳤으면 내 것), 담은 글이 지금 원문에 그대로 있는지(`findPiece`) |
| askdata.js | 물음의 글 (D235, DOM 없음 — rules_check 가 Node 에서) — 원문의 물음 찾기(`asksIn` — 코드 블록·문장 속 코드 밖, 줄인 글과 맞출 글), 풀이의 「글」과 맞추기(`sameAsk` — '…' 로 줄였으면 앞부분), 풀이의 줄(`solvedLine`). 서버 `lectern/marks.py` 와 같은 규칙 |
| clipstore.js | 근거함의 상태와 저장 (D197) — `tab.clips`, 지금 근거함, 더하기·빼기(되돌리기)·옮기기·제목과 메모, 리서치의 근거함(`boxesOf` — D220, 새 근거함 `newBox(tab, title, research)`, 붙이기·떼기는 `editBox` 의 research, 지도 이름을 바꾸면 따라감 `renameSources`), `POST /api/clips` (409 면 합친다). 바뀌면 'clips' 이벤트. 조각과 원래 문서의 대조(`checkBox`, 'clips-state') |
| boxpick.js | 담을 근거함 고르기 창 (D199) — 거르기 칸과 목록(최근에 담은 것부터, 리서치의 근거함은 '리서치 이름 › 근거함 이름', 근거함이 아직 없는 리서치는 '이름 — 새 근거함' 줄 — D220), 없는 이름이면 새 근거함. Alt+Shift+C·우클릭·옮기기·복사가 함께 쓴다. 고르는 일만 |
| clipview.js | 펼친 근거함 (D197) — 문서 탭의 화면 `clips`. 담은 것을 카드마다 실제 모습으로, 제목·메모 칸, 원래 문서가 바뀌었는지 |
| rename.js | 이름 바꾸기 (D66) — 사이드바 파일의 우클릭 '이름 바꾸기…'·F2 (`rename` 이벤트), 이름을 묻는 창(`#lec-rename`), `POST /api/rename`, 바뀐 뒤 보던 문서 탭·뒤로 기록(`nav.renamePath`)·담은 조각을 새 이름으로 |
| newdoc.js | 새 문서 (D65·D105) — 처음 경로(`newDocGuess`), 만들기(`createDoc` — `/api/new-doc` 으로 묻고 `/api/save` create 로 `# 제목`과 스타일의 보기 머리글), 새 문서 탭의 md 문서 화면에서 바로 쓰기(`openCreated`) |
| inlinefmt.js | 문장 속 서식의 계산 (D141, DOM 없음) — 굵게·기울임·취소선·코드·형광펜·글자색을 감싸고 풀고 색을 차례로(`applyFormat`), 모두 풀기(`clearFormats`), 줄 통째(`wholeOf`·`wrapWhole`·`nextValue`), 칸 안에서 칠할 범위(`paintOf`). 칸의 키·우클릭은 lineedit.js, 줄 전체는 docops.js 의 `formatLines` |
| docops.js | 문서 구성 요소의 계산 (D107, DOM 없음) — 줄 종류(`setKind`), 제목 수준(`shiftHeadings`), 절 옮기기·지우기(`moveSection`·`deleteSection`) |
| chartops.js | 차트의 계산 (D115, DOM 없음) — 값 표로 읽고 쓰기(`readValues`·`writeValues`), 종류 바꾸기(`setChartKind`), 표에서 차트(`chartFromTable`). 차트의 데이터 (D136): 설정에서 표로(`chartData` — Vega-Lite·Vega·ECharts·Plotly), 긴 표 줄이기(`thinRows`), CSV 를 문서 안의 값으로(`csvRecords`·`inlineUrlData`). 표 점검은 tools/edges/chartops_cases.js |
| chartdata.js | 차트의 [표]·[복사] (D136) — 그린 차트에 단추(`addChartTools` — charts.js 가 그릴 때마다), 차트 아래 데이터 표(`.lec-chart-data`, 30행 넘으면 줄여서·모두 보기), 데이터 복사, CSV 차트의 '데이터를 문서 안으로 넣기'(CSV 를 읽어 `chart-inline` → lineedit.js 가 저장) |
| aitool.js | 쓰는 AI 도구 (D138, 설정 `ai_tool` — Claude Code·Codex·Antigravity·OpenCode·여럿) — 도구의 표(`AI_TOOLS`: 이름·지시 파일·개인 스킬 폴더·프로젝트 스킬 폴더·Lectern 요약을 넣는 개인 파일·이어 가기 명령 — 서버 `aistatus.py` 의 `TOOLS` 와 같게), 화면 문구에 끼우는 이름(`aiName`·`aiCli`), 멈춘 프로그램의 이어 가기 안내(`aiResume`), 터미널에 넣는 요청 글(다듬기 점검·내 문체·기획 메모·원문의 색 빼기 `uncolorPrompt` — 0.113.2). 이름이 든 글자는 settings.js 의 `applyAiNames` 가 채운다 |
| aisetup.js | {cli} 에 Lectern 알려 주기 (D159·D221) — 설정 창 'AI 도구'의 넣어 두는 넷(문서 규칙 — 작성 안내 요약·글쓰기 스타일·내 문체·스킬): 한눈에(넷의 지금 상태 — `overview`)·모두 맞추기 요청(`allPrompt` — 넷의 요청 글을 이어서)·새 판을 처음 켤 때 한 번의 알림(`checkAiNotice` — 토스트와 상태줄 `#lec-st-ai`, 설정 `ai_seen`), 넣을 곳 고르기(설정 `ai_scope_guide`·`ai_scope_skills`·`ai_style_where` — 기본은 개인 폴더, 글쓰기 스타일을 켜는 곳은 그 폴더), 바뀌는 파일(전체 경로와 새로 만듦·바꿈·그대로·한 값 적기), 지금 상태(`GET /api/ai-status` — 받는 동안은 '확인 중…'), 요청 글(`guidePrompt`·`skillsPrompt`·`writingStylePrompt` — 지금 상태를 알리고 물은 뒤 쓰게). Lectern 은 그 파일들을 쓰지 않는다 |
| rawview.js | 설정 원문 보기 (D160) — Lectern 설정(config.json)과 AI 도구에 건네는 것(작성 안내 요약·내 문체·글쓰기 스타일·스킬과 그 폴더의 파일·Claude Code 설정)을 원문 그대로 읽기만: 왼쪽 목록(`GET /api/raw/list`), 오른쪽 원문 줄(번호)과 서버가 끼운 설명 줄(번호 없이 흐린 `//` — 파일에는 없다, `GET /api/raw`), 경로 복사. 설정 창 '고급'의 '설정 원문 보기'와 AI 항목마다의 '원문 보기'가 연다(`openRaw` — 여럿이면 있는 것 가운데 앞의 것) |
| stylepick.js | 글쓰기 스타일 고르기 (D161) — 설정 창 '글쓰기 스타일'의 '스타일 고르기…': 왼쪽 목록(Lectern 에 든 넷·Claude Code 기본·개인 폴더의 내 스타일·새 스타일 만들기), 오른쪽 이런 글에·바뀌는 것·견본 둘(`/static/help/writing-styles.json` — 같은 요청을 스타일 없이와 그 스타일로 실제로 시킨 결과의 앞부분)·설치 상태·지금 듣는 스타일. '이 스타일로'는 설정 `ai_style` 을 바꾸고 설정 창으로 돌아간다 — 요청 글은 aisetup.js. 새 스타일 만들기 요청(`newStylePrompt` — web/help/new-style.md) |
| tablecopy.js | 표 복사 (D136) — 표 상자의 [복사] 단추(`addTableCopy` — doc.js), 탭으로 나눈 글과 HTML 표를 함께 클립보드에(`copyParts`·`tableData`·`copyTable` — docmenu.js 의 '표 복사'도) |
| putmenu.js | 넣기 창 (D109) — 구성 요소·파일을 고르거나 글을 묻는 작은 창 (`pick`·`askText`). 고르는 일만 하고 넣는 것은 lineedit.js |
| refs.js | 참조와 캡션의 계산 (D121, DOM 없음) — 캡션 번호 다시 매기기(`renumberCaptions` — lineedit 의 `withNumbers` 가 저장할 때, 참조 링크도), 상호 참조(`refTargets`·`refLink`), 문서 안 목차 줄(`tocKind` — markdown.js 가 빈 `nav.lec-doctoc` 로, doc.js 가 채움), 쪽 나눔 줄(`PAGE_BREAK`), 본문 인용(`referencesIn`·`citeOf`·`citedCount`). 표 점검은 tools/edges/refs_cases.js |
| vikeys.js | vi 키 (D122, 설정 `vi_keys` — 기본 꺼짐) — 글자 키를 같은 일의 기존 키로 바꿔 보내는 번역표(`viKey` — main.js 의 keydown, 현재 줄 = Normal·고른 줄 = Visual), 앞 글자·숫자 기다리기와 상태줄 `#lec-st-vi`, 담아 둔 줄(p·P → lineedit `putLinesHere`). 전체 편집의 vim 키맵은 editor.js |
| lineblock.js | 블록 펼치기 (D112·D115) — 화면 옆 패널에 수식·다이어그램·차트·머리 설정의 원문을 줄마다, 값이 문서 안에 있는 차트는 값 표로 (`openBlock`·`openFront`·`closeBlock`) |
| newdialog.js | 새 문서 만들기 창 (D105) — 제목과 스타일을 정해 선택된 폴더에. 최근 스타일이 처음 값 |
| deletedoc.js | 문서 삭제 (D104) — 트리의 문서 하나를 휴지통으로. 늘 묻고, 그 문서를 보던 칸을 닫는다 |
| snippet.js | 담은 조각 다듬기 (D63, DOM 없음) — 상대경로를 넣을 문서 기준으로(`rebase`), 각주 정의·이름(`noteDefs`), 제목 수준(`shiftHeadings`), 넣을 자리(`placeLine`·`levelAt`·`placeText`), 담은 곳 주석(`buildBody`) |
| theme.js | 문서 스타일 목록(THEMES)과 전환, 내 스타일(D53 — 3초마다 목록, 바탕 스타일 위에 #lec-user-css). 스타일 선택 목록도 이 표로 만들고, 설정 `theme_groups` 에 따라 용도별·분위기별·밝기별로 묶는다(GROUPINGS) |
| sideorder.js | 사이드바 목록의 차례 (D97): 폴더 먼저, 그 안은 이름순·시간순·형식순 (설정 side_sort) |
| slideops.js | 슬라이드의 원문 계산 (D96, DOM 없음): 칸 머리 줄·글자 크기 지시어, 장 더하기·복제·옮기기·지우기 |
| csssafe.js | 문서가 준 CSS 거르기 (D96): 브라우저 해석기로 읽고 정규화한 규칙만 슬라이드 틀 안에 가둔다 — 바깥 요청·앱을 건드리는 선택자·고정 위치를 뺀다 |
| slidelint.js | 슬라이드 점검의 앞단 (D96): 닫지 않은 주석·코드, 칸·구분 줄로 읽지 못한 줄, 지시어·칸 머리의 오타, 잘못된 격자, 바탕과 비슷한 글자, 옆으로 잘린 코드, 없는 그림 |
| slidetools.js | 슬라이드 도구 (D96): 상태줄의 구조 보기(숨은 줄 꼬리표)와 점검(넘침·잘못 쓴 칸 목록, 넘쳐서 글을 줄인 곳 — D188), 화면 N%(장을 줄여 보이는 비율과 크게 보는 길 — D240) |
| doclint.js | md 문서 점검의 계산 (D190, DOM 없음) — 원문 줄 → `[{line, group(A 깨진 틀·B 보고서의 틀·C 글버릇), code, args, fix?}]` (`lintDoc`). 문구는 code 로만 — 화면이 옮긴다. fix 는 그 줄이 점검할 때와 같을 때만 고친다. Lectern 슬라이드는 보지 않는다. 표 점검·임의 시험은 tools/edges/lint_cases.js |
| hang.js | 번호·글머리 글자로 시작하는 제목·문단·목록 항목의 내어쓰기 (D191) — 머리 글자 읽기(`hangPrefix`·`blockHang`)와 평균 폭 어림(`hangEm`), 그린 뒤 `lec-hang`·`--lec-hang` 달기(`markHangs`, 슬라이드는 하지 않음), 칸에서 잰 폭 `--lec-hang-fit`(`fitHangs`) |
| marklist.js | 글머리 글자 목록 (D192) — 줄 맨 앞의 □·ㅁ, ○·ㅇ, -, · 를 목록으로 읽는 markdown-it 플러그인(`marklistPlugin` — 블록 규칙과 수준), 머리 글자의 차례(`markOf`·`RANKS`). markdown.js·doclint.js 가 쓴다 |
| doccheck.js | md 문서 점검의 화면 (D190) — 상태줄의 '점검 N곳'과 목록(고르면 그 줄로, '고치기' 곁단추 → lineedit 의 'lint-fix', 터미널에 붙여 넣기), 목차의 표시, 없는 그림(자기 서버에 HEAD). 설정 `doc_check`·`doc_check_style` |
| slidegallery.js | 템플릿 갤러리 (D101) — 새로 만들기·새 장·템플릿 바꾸기가 쓰는 창. 템플릿을 실제 렌더러로 그려 미리 보여 주고 번호로도 고른다. 이벤트 `pick-template`·`ask-template-name` 으로 받는다 (import 순환을 피해서) |
| pptxdialog.js | pptx 로 전환 (D102) — 상태줄 버튼, pptx 스타일 고르기, `/api/pptx-export` 로 문서 옆에 새 pptx 를 만든다 |
| impressexport.js | html 로 전환 (D129) — 상태줄 버튼과 창(배치 고르기·배치 지도), 칸이 그린 장을 모아(그림·KaTeX 글꼴은 파일 안에, 앱 표시·스크립트·앱 안 링크는 떼고) impress.js 발표 html 을 짓는다. 파일의 CSP 는 impress.js 와 시작 줄의 해시만. `/api/html-export` 가 문서 옆에 쓴다 |
| htmlpack.js | html 한 파일로 담기 — impressexport 와 mdhtml 이 함께 쓴다: 같은 출처 그림은 data URI, 복제한 canvas 는 PNG, 스크립트·이벤트 속성·앱 표시를 떼고, 인터넷 링크는 새 창·프로젝트 안 링크는 글로(같은 파일의 #절 링크는 고를 때만 남김), 앱 화면과 같은 차례의 스타일 글(KaTeX 글꼴은 파일 안에) |
| mdhtml.js | md 문서를 html 한 파일로 (D144) — 내보내기 창의 'html 로 저장'. 칸이 그린 문서를 복제해 지금 화면 스타일 그대로, 종이에 나가지 않는 앱 표시(복사·차트 단추, 접기, 줄 번호, 맨 앞 설정 표)를 떼고 접은 절·박스글은 펴서. 스크립트 없는 CSP, 인쇄하면 보고서 양식(print.css 와 printdoc.pageCss 를 media=print 로) |
| layout.js | 지면 틀 (D145) — 틀 목록(`/api/layouts`), 문서의 맨 앞 설정(한국어 키 별칭), 틀의 뼈대를 DOMParser 로 채우기({{키}}·{{date:dot}}·{{a\|b}}·{{t:한\|영}}·{{body}}·{{toc}}·{{slot:이름}}, data-if·data-each, CSS 안의 {{css:식}}), 이름 있는 박스글을 자리로 옮기기, 캡션에 class caption. 늘 같은 바탕(base.css 의 종이 규칙을 뺀 것·기본 스타일·밝은 코드 색) 위에 _base.css 와 틀의 CSS 로 html 한 파일을 짓는다 — 내보내기 창이 html 로 저장하고, PDF 는 이 html 을 숨은 창이 찍는다 |
| impresslayout.js | html 로 전환의 장 자리 (D129, DOM 없음 — 규칙 시험) — 맨 앞 설정의 배치 방식(`readMode`), 장 주석의 `impress: x=… y=…`(`readSpot`), 격자·가로 한 줄(`layoutSteps`), 전체 보기(`overviewOf`) |
| headstyle.js | md 문서 스타일의 계산 (D103) — 머리글을 읽고, 지금 모양을 알아보고, 번호를 뗐다 붙인다. 절 링크도 함께. DOM 없음 |
| stylemaker.js | 내 스타일 만들기 창 (D211) — 지금 스타일을 바탕으로 글꼴·크기·색·목록 칸 열하나를 골라 미리 보고(:root 에 얹는 `#lec-stylemaker-preview`), `POST /api/styles/made` 로 저장. 이 창이 만든 스타일은 다시 열면 값을 불러와 물은 뒤 고쳐 쓰고, 손으로 쓴 스타일은 규칙을 옮겨 담아 새 이름으로. 글꼴은 이 PC 에 있는 것만(캔버스로 잼), 대비 4.5:1 알림 |
| mdstyle.js | md 문서 스타일 창 (D103) — 상태줄 버튼, 미리보기, 서술식과 개조식을 오갈 때 묻기. 저장은 lineedit 의 `md-headings` |
| slides.js | Lectern 슬라이드 (D59·D96) — 맨 앞 설정 marp: true 읽기(`readDeck`), markdown-it 규칙 `slideRule`(줄마다 `.lec-slide-wrap > .lec-slide-frame > section.lec-slide`, 주석 → Marp 지시어·발표자 노트), 다듬기(배경 그림·그림 크기·style: CSS 범위·▶), 넘침 맞추기(`fitSlide` — 그림을 줄이고 차트는 다시 그려 달라 하고, 그래도 넘치면 글을 바닥 크기까지 줄인다, D188), 칸 폭에 맞춘 배율(`--slide-scale`), 상태줄 '문서로 보기'·'발표' |
| present.js | 발표 모드 (D59) — `#lec-present` 에 슬라이드를 복제해 창 전체에, 넘기기·N 노트·F 전체 화면·Esc (키는 main.js 가 맨 먼저 `presentKey` 로) |
| tabledata.js | 표 읽기 (D86, DOM 없음) — 구분자 어림(`delimiterOf`)·RFC 4180 읽기(`parseCsv`)·숫자(`numberOf`)·값 없는 칸(`isMissing`)·시점(`parseTime`)·주기(`frequencyOf`)·시간 열(`findTimeColumn`)·단위(`unitInfo`)·표 → 계열(`readTable`)·표 영역(`findRegions`·`reshapeRegion`·`regionOfLines`)·계산 열(`calcValues`) |
| quickchart.js | 빠른 차트 (D86) — `#lec-chart` 창 (`openChart({title, headers, rows, caption})`, 움직이는 ECharts — 문서 속 차트와 따로), 표 요소 읽기(`domTable`) |
| charts.js | 차트 (D56) — `pre.lec-chart`(markdown.js 가 ```vega-lite·```vega·```echarts·```plotly·```dot 를 바꾼 자리)를 Vega-Lite·ECharts·Plotly·Graphviz 로 SVG 를 그려 넣음. 라이브러리는 처음 쓸 때 불러옴, 설정은 JSON(따옴표 없는 키 등도 — `parseSpec`, 함수는 안 됨), 색은 `mermaidTheme()`, 문서 폭을 따르는 것은 폭이 바뀌면 다시 그림, 슬라이드의 넘침 맞춤이 청한 높이(`data-fit-height`)로 다시 그림 (D188) |
| diagramstyles.js | 도해 스타일 (D212)·색 조합 (D213) — Mermaid·Graphviz 그림의 모양 번호표(`STYLES` 열)와 색 조합(`PALETTES` 여덟 — 번호는 바꾸지 않는다). 블록의 표시 줄('%% 스타일: N · 색: M', 차트는 '// 색: M') > 문서의 '<!-- 도해: … -->' (`docMarks`) > 설정 `diagram_style`·`diagram_colors`. 내 도해 스타일(11~)·내 색 조합(9~)을 바탕 번호 위의 정해진 값으로 짓는다(`setMyDiagrams` — D215, 요청 글 `makePrompt`). 표시 줄 쓰기(`setMark` — 번호와 이름, D214)·방향 바꾸기(`flipDirection`), 차트의 계열 색(`chartPalette`). 색은 `mermaidTheme()`, 번호는 Mermaid 설정(look·flowchart·themeCSS)·Graphviz 기본 속성·강조 표시(key·warn·muted)의 칠·단계 색·제목 상자(띠·줄)를 정한다. mermaid.js·charts.js 가 부르고, 고르기 창(diagrampick.js)·설정 창이 번호를 고른다 |
| diagrampick.js | 도해 고르기 창 (D214) — 그림 우클릭 '도해 스타일…'·'색 조합…'. 우클릭한 그 그림을 번호마다 작게 그려(칸의 원문은 `setMark` 로 그 번호의 줄을 적은 것) 나란히, 열 수·칸 높이는 그림의 비율에서. 누르거나 Enter 로 고르면 docmenu 가 넘긴 save 가 표시 줄 하나를 쓴다. docmenu 는 'diagram-pick' 을 알리기만 한다 (doc.js 가 docmenu 를 불러서 — import 순환). 견본 단추는 예제의 견본 문서. 내 도해 스타일 파일(/api/diagram-styles — D215)을 처음과 3초마다 받아 바뀌면 다시 그린다 ('my-diagrams'), 창의 '이 모양으로 내 도해 스타일 만들기…'. 칸이 모두 같거나 원문이 색·모양을 정했으면(`ownLook` — 몇째 줄의 무엇, 0.113.2) 창 위에 알림과 'AI 에 색 지정 빼기 요청' |
| mermaid.js / ui.js / status.js / util.js / api.js / project.js | 보조 |
