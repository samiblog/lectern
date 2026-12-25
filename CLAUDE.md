# Lectern — Claude Code 작업 지침

Lectern(렉턴, 독서대)은 Markdown을 중심으로 AI와 함께 작업하는 통합 리서치 환경(Integrated Research Environment)을 지향한다. 지금은 Windows용 로컬 앱이다. 장기 지향점은 마름모형 리서치 방법의 구조화이고 지금은 구현하지 않는다 (`docs/VISION.md`, D87). 지금의 중심은 Claude Code·Claude가 프로젝트 폴더에 만든 문서와 자료를 **기계가 아닌 사람이** 읽고 살피고 그 자리에서 고치는 것이다.
Lectern 의 핵심은 **Lectern 문서**다 — 보통 Markdown(`.md`)에 Lectern 이 더 읽는 표시(캡션·강조글·박스글·차트·도해 스타일 줄 등)를 더한 형식이고, Lectern 슬라이드(`marp: true`)·리서치 지도(`lectern: research`)도 그 갈래다. 다른 앱에서는 Lectern 의 표시가 글자로 남는다 (D246 — 설명서 1.2).
Lectern 문서(`.md`)와 HTML(`.html`) 문서, PDF 를 본다. HTML은 문서로 보기만 하고 스크립트는 돌리지 않는다 (D27). PDF 도 보기만 한다 — pdf.js 로 그리고 PDF 안의 스크립트는 돌리지 않는다 (D201). 문서 형식은 서버가 `scanner.DOC_TYPES`, 화면이 `util.js` 의 `isMd`·`isHtml`·`isPdf` 로 정한다 (형식을 더하면 둘 다).
구성: Python(pywebview 창 + Flask 로컬 서버, waitress 로 띄움 — D82) + 빌드 단계 없는 순수 JS(ES modules).

**두 판 (D256)**: 이 저장소 하나에서 **Lectern**(보고서 — 이 파일이 말하는 것)과 **Lectern Studio**(Lectern 전부 + 분석 공간)를 짓는다. 분석에 관한 것은 모두 `studio/` 에 있고 지침·결정·시험도 따로다 — 거기를 고치면 `studio/CLAUDE.md` 를 먼저 읽는다. 의존은 한 방향이다: `studio/` 가 코어(`lectern/`·`web/`·`app.py`)를 부르고, 코어는 `studio/` 도 분석도 모른다 (`tests/test_editions.py` 가 지킨다). 코어에는 꽂을 자리(`lectern/extension.py`·`web/js/ext.js`·`spaces.js`)만 있다. 보고서에 쓰는 기능은 늘 코어에 넣는다 — 두 판이 함께 갖는다. 같은 커밋·같은 버전으로 낸다.

현재 버전 0.146.0. 판마다 바뀐 것은 `docs/HISTORY.md`, 방향은 `docs/VISION.md`, 다음 할 일은 `docs/ROADMAP.md` 에서 고른다.

## 반드시 지킬 원칙

1. **파일은 사용자가 고를 때만, 그 파일만 바꾼다.** 앱이 스스로 사용자 파일을 만들거나 고치거나 지우지 않는다. 바꾸는 길은 아래의 것뿐이다 — **편집 모드(D54)**: 사용자가 저장할 때만 이미 있는 문서·코드·자료(csv·tsv·txt — D171) 파일 하나를 고친다 (`lectern/editing.py` — 문서·코드는 UTF-8 글만, 자료 파일은 원래 인코딩(UTF-8·UTF-16·CP949) 그대로, 줄바꿈·BOM 그대로, 그사이 바뀌었으면 묻기. log·엑셀은 보기만). 한 줄 편집(D76)과 줄 구조 편집(D83 — 줄 더하기·나누기·합치기·레벨·옮기기·지우기·복제)도 같은 저장 길(`/api/save`)로 사용자가 고른 줄과 그 번호 목록만 (할 일 체크 칸도 — `lineedit.replaceLines`). 표·그림을 더하고 옮기고 지우면 그 문서의 캡션 번호와 그 참조 링크도 같은 저장으로 (D121 — 번호가 차례대로였던 문서만, `refs.js`). md 문서 스타일(D103)도 이 길로 그 문서의 머리글과 절 링크만. 마인드맵에서 고치기(D264)도 이 길로 사용자가 고르거나 끈 가지의 줄들만. 표 스타일(D267)도 이 길로 사용자가 고른 표의 표시 줄이나 문서의 기본 줄 하나만. 부제(D266)도 이 길로 맨 앞 설정의 `부제:` 줄 하나만 (맨 앞 설정이 없던 문서면 그 묶음을 만들고, 비워서 남는 것이 없으면 걷는다). 도해 스타일·색 조합·방향(D212·D213)도 이 길로 사용자가 우클릭한 그림·차트 블록의 표시 줄 하나나 방향 글자만 (블록이 그대로일 때만). 새로 만드는 것은 새 Markdown 문서 하나뿐이다 (D63·D65 — 사용자가 새로 만들기·새 문서로 보내기에서 경로를 정할 때 `# 제목` 한 줄로, 새 Lectern 슬라이드면 머리 설정과 표지 한 장으로 — D96, 새 리서치 지도면(리서치 탭의 '빈 지도로 시작') 머리 설정 `lectern: research`·질문과 권하는 절 제목으로 — D224. `.md`, 이미 있는 폴더에, 같은 이름이 있으면 만들지 않음). 프로젝트 메모는 사용자가 메모를 쓸 때만 그 프로젝트의 `.lectern/notes.md` 하나에 쓴다 (D92 — `lectern/notes.py`, 경로는 고정, 링크면 쓰지 않음). 근거함은 사용자가 담거나 고칠 때만 `.lectern/clips/` 안에 근거함마다 md 하나로 쓰고 (리서치에 붙이고 뗄 때·리서치의 첫 근거함을 만들 때 그 파일 맨 위의 `<!-- lectern-research path=… -->` 한 줄도 — D220, 리서치 지도는 고치지 않는다), 지우기는 물은 뒤 휴지통으로만 (D197 — `lectern/clips.py`, 요청은 파일 이름만 고른다, 링크면 읽지도 쓰지도 않음). 확인 기록은 사용자가 상태줄의 '확인함으로'·'확인 표시 걷기' 를 누를 때만 `.lectern/checked.md` 하나에 그 문서의 줄 하나를 적거나 걷는다 (D236 — `lectern/checked.py`, 경로는 고정, 문서 자체에는 쓰지 않음, 사람이 적은 줄은 그대로, 링크면 쓰지 않음). 별표는 사용자가 왼쪽 목록의 우클릭 메뉴에서 '별표 달기'·'별표 떼기' 를 누를 때만 `.lectern/stars.md` 하나에 그 경로의 줄을 적거나 걷는다 (D260 — `lectern/stars.py`, 경로는 고정, 별표한 파일의 이름을 Lectern 에서 바꾸면 그 줄도, 문서 자체에는 쓰지 않음, 사람이 적은 줄은 그대로, 링크면 쓰지 않음). 'pptx 로 전환' 은 사용자가 누를 때 Lectern 슬라이드 옆에 새 pptx 하나를 만든다 (D102 — `lectern/pptxexport.py`, 덮어쓰지 않음). 'html 로 전환' 도 사용자가 만들기를 누를 때 Lectern 슬라이드 옆에 impress.js 발표 html 하나를 만든다 (D129 — 화면 `impressexport.js` 가 짓고 `lectern/htmlexport.py` 가 쓴다, 덮어쓰지 않음). 'PDF로 저장…' 은 사용자가 저장 대화상자에서 고른 경로에 PDF 하나를 쓴다 (D131 — 창의 WebView2 가 인쇄 창 없이 만들고 `lectern/pdfexport.py` 가 쓴다, 덮어쓸지는 Windows 대화상자가 묻는다, 프로그램 폴더 안에는 쓰지 않는다. 'PDF·인쇄' 창의 미리보기는 메모리에만 — D134). 내보내기 창의 'html로 저장…' 도 같은 길로 html 하나를 쓴다 (D144 — 화면 `mdhtml.js` 가 짓고 `pdfexport.save_html` 이 쓴다, 미리보기는 메모리에만). 'Word로 저장…' 도 같은 길로 docx 하나를 쓴다 (D146 — 스킬 `build_docx.py` 가 임시 폴더에서 만들어 메모리로 옮기고 `pdfexport.save_kept` 가 쓴다, `lectern/docxexport.py`). 지면 틀(D145)을 고르면 화면 `layout.js` 가 틀로 지은 html 을 쓰고, PDF 는 그 html 을 숨은 창이 찍는다 (`pdfexport.print_hidden`). '이 장을 템플릿으로 저장' 은 사용자가 고를 때 설정 폴더 `templates` 의 '내 템플릿' 묶음에 장 하나를 더한다 (D101 — `lectern/slidetemplates.py`, 있는 장을 고치거나 지우지 않음). '이 문서를 스타일로 만들기' 는 사용자가 고를 때 설정 폴더 `md-styles` 에 새 파일 하나를 만든다 (D103 — `lectern/mdstyles.py`, 덮어쓰지 않음). '내 스타일 만들기' 창은 사용자가 저장을 누를 때 설정 폴더 `styles` 에 CSS 하나를 만든다 (D211 — `styles.save_made`, 값은 정해진 변수 열하나만, 같은 이름이 있으면 만들지 않음). 고쳐 쓰는 것은 그 창이 만든 파일(머리 주석 `maker: lectern`)뿐이고, 물은 뒤, 그사이 바뀌었으면 쓰지 않는다 — 손이나 AI 로 쓴 스타일은 고치지 않는다. 이름 바꾸기는 사용자가 사이드바에서 고른 파일 하나를 같은 폴더 안에서만 (D66 — `editing.rename_file`, 덮어쓰지 않음). 문서 삭제는 사용자가 왼쪽 문서 목록에서 고른 문서 하나를 물은 뒤 휴지통으로만 보낸다 (D104 — `editing.delete_doc`, `lectern/trash.py`. 코드와 자료·PDF 는 지우지 않고, 휴지통이 없는 드라이브는 지우지 않는다). 그림은 사용자가 붙여 넣거나 끌어 넣을 때만 문서 옆 `문서이름-그림` 폴더에 새 파일 하나를 만든다 (D111 — `editing.save_image`, 덮어쓰지 않음). 폴더는 사용자가 이름을 정할 때만 하나 만든다 (D114 — `editing.make_folder`, 덮어쓰지 않음. 원격 모드의 폴더 열기 창에서는 열 수 있는 곳 안의 폴더에 — D234, `editing.folder_in`). 코드·자료 파일도 사용자가 '만들기'에서 이름을 정할 때만 빈 파일 하나를 만든다 (D177 — `editing.create_file`: 코드 확장자와 csv·tsv·txt 만, CSV 는 UTF-8 BOM 과 사용자가 적은 머리행만, 이미 있는 폴더에, 덮어쓰지 않음). 한 일(D218)은 읽기만 한다 — 기록을 따로 적지 않는다 (0.113 까지의 업무 관리 D124 — WORK.md 의 업무 카드 만들기·일정 더하기·상위에서 고치기 — 는 걷었다). '폴더' 묶음의 붙여 넣기는 사용자가 붙여 넣을 때만 Windows 클립보드의 파일·폴더(탐색기나 그 묶음에서 복사한 것)를 고른 폴더에 복사한다 (D203 — `lectern/fileclip.py`, 실제 복사는 Windows 의 SHFileOperationW, 이름이 겹치면 '- 복사본' 으로 덮어쓰지 않음, 탐색기의 잘라내기도 복사만, 링크는 건너뜀). 옮기기는 여전히 없다. 따라 해 보기의 연습 폴더(D242 — `lectern/practice.py`)는 사용자가 과정 창에서 '만들기'를 누를 때만 고른 자리에 예제의 복사본과 표시 파일 `.lectern/practice.json` 으로 만든다 (설치할 때 만들지 않는다, 같은 이름이 있으면 만들지 않는다). 과정을 시작하면 표시 파일이 있는 그 폴더에 없는 그 과정의 연습 파일만 채우고, '처음 상태로'는 묻고 그 과정이 쓰는 파일만 예제의 것으로 되돌린다. Lectern 프로그램 폴더 안(설치된 예제 등)의 파일은 이 예외로도 고치지 않고, 그 안을 프로젝트로 열면 터미널도 열지 않는다 (D71 — `paths.is_protected`). 디스크에 쓰는 것은 `%APPDATA%\Lectern\config.json` 과 그 옆 `cache` 폴더의 제목 기억뿐이다 (D140 — `lectern/titlecache.py`: 프로젝트마다 파일 하나에 문서의 제목과 슬라이드 여부만, 본문·요약은 적지 않는다. 지워도 다시 만들어진다. 그 옆 `styles`·`pptx-styles`·`templates`·`md-styles`·`layouts`·`docx-styles`·`diagram-styles` 폴더는 폴더 열기가 비어 있을 때 만들기만 한다 — 내 스타일·pptx 스타일·지면 틀·Word 양식·내 도해 스타일 파일은 읽기만 — 내 스타일은 '내 스타일 만들기' 의 예외만, D53·D102·D145·D146·D211·D215). **예외는 오른쪽 터미널(D38)이다**: 사용자가 직접 친 명령이 하는 일은 Lectern 이 한 것이 아니다. 대신 문서·링크·다른 기능이 셸로 명령을 보내는 길은 만들지 않는다 — 사용자가 우클릭 메뉴에서 고른 '{AI}로 보내기'(D248 — 0.129 까지는 복사 항목 옆의 '터미널' 단추, D51)와 사용자가 누른 보내기 키(문서의 Shift+→ — D97, 사이드바 목록의 행에서도 — D195)·단추(AI 요청 — D193, 모아 보기의 'AI 에' — D196)만 Ctrl+V 와 같은 길로, Enter 없이 넣는다 (D51). **Lectern Studio(D256)** 가 더하는 분석 공간이 파일을 고치는 길은 `studio/CLAUDE.md` 에 있다 — 거기서도 사람이 누르거나 칠 때만, 그 파일 하나만.
2. **로컬 전용.** 앱이 스스로 외부에 요청하지 않는다 (CDN·웹폰트·분석·업데이트 확인 모두 금지). html 문서도 같다 — 서버가 `/doc/*.html` 에 붙이는 CSP가 스크립트·연결·인터넷 CSS·글꼴을 막고 그림만 `external_images` 를 따르게 한다 (D27). JS 라이브러리는 `web/vendor/` 에 들어 있다 (pdf.js 는 처음 PDF 를 열 때 ES 모듈로 불러오고 글자표·글꼴·디코더도 그 안의 파일이다 — D201. impress.js 는 앱이 돌리지 않고 'html 로 전환' 의 결과 파일에 담기만 한다 — 그 파일도 그림·글꼴을 안에 넣고 CSP 로 바깥 요청을 막는다, D129). **예외는 문서 속 외부 이미지 하나뿐**이다: 설정 `external_images`(기본 켜짐)가 켜져 있으면 `http(s)` 이미지를 referrer 없이 불러오고, 실패·15초 초과면 링크로 바꾼다 (D19). `doc.js` 의 DOMPurify 훅이 모든 `src` 를 떼어 두었다가 허용된 이미지에만 다시 주고, 그 밖에 그림을 부르는 길(`srcset`·`poster`·표의 `background`·SVG `image` 의 href·style 과 SVG 속성의 `url()`·`image-set()`)은 지운다. 놓친 길은 서버가 `/` 에 붙이는 CSP(`img-src`, D20)가 막는다. `tools/ui_smoke.py` 가 외부 요청이 `<img>` 뿐인지 확인한다. 원격 모드(D229 — `--remote`)도 Lectern 은 `127.0.0.1` 에만 열고 바깥에 요청하지 않는다 — 다른 기기와 잇는 것은 사용자가 설치한 `cloudflared`(Cloudflare Tunnel)이고 Access 토큰의 서명도 그것이 본다. Lectern 은 요청마다 토큰 머리의 email·Host·POST 의 Origin 을 본다 (`lectern/remote.py`). 보기 전용 화면(`/view`, D269)은 읽기만 되는 다른 토큰을 받는다 — `server.py` 의 `VIEW_READS` 에 적은 경로만 된다.
3. **선택한 폴더와 그 하위만.** 서버는 프로젝트 밖 경로와 숨김 경로를 404로 막는다. 경로 검사는 반드시 `lectern/scanner.py` 의 `resolve_inside()` 를 거친다. 이 함수는 `resolve()` 전에 글자만으로 root 안인지 먼저 본다 — `\\서버\공유` 를 `resolve()` 하면 Windows 가 그 서버에 접속해 로그인 정보(NTLM)를 건넨다 (D29). 예외는 둘이다. 한 일(D218) — Lectern 에서 연 프로젝트(열린 탭과 config.json 의 `recent`·`projects`)의 파일 이름·만든 시각·고친 시각을 탭이 닫혀 있어도 트리와 같은 규칙(숨김·링크·제외 폴더는 뺀다)으로 훑고, 문서 제목은 제목 기억에서만 읽는다 (파일을 열지 않는다). Claude Code 의 기록 둘 — `~/.claude/history.jsonl`(요청 글·시각·띄운 폴더)과 `~/.claude/projects/<폴더>/*.jsonl`(세션 제목·사람이 친 요청·Claude 가 쓴 파일의 경로) — 에서 그 프로젝트(와 하위 폴더)에서 띄운 세션만 남기고 나머지 줄과 칸(답·도구 결과·붙여 넣은 내용)은 읽자마자 버린다. 설정 `activity_claude` 로 끈다 (`lectern/activity.py` — 프로젝트는 설정에서만 오고 요청은 그 가운데 하나를 고를 뿐, 기록의 자리는 코드에 고정, 읽기만). AI 설정의 지금 상태(D159) — 설정 창이 보이려고(와 새 판을 처음 켤 때 한 번 — 넣어 둔 것 가운데 맞출 것을 알리려고, D221) 사용자의 개인 폴더(홈)와 열린 프로젝트의 정해진 파일만 읽는다: Lectern 스킬 세 폴더가 Lectern 의 것과 같은지, 개인 규칙·지시 파일이 있고 'Lectern' 이 들었는지, 출력 스타일의 이름·머리, 설정 파일(settings.json·settings.local.json)의 `outputStyle` 값 하나 (`lectern/aistatus.py` — 경로는 코드의 표에 고정, 읽기만, 설정 파일의 다른 값은 버린다). '폴더' 묶음(D203) — 숨긴 파일을 보기만·복사만 하고 (`resolve_inside(…, hidden_ok=True)` — `/doc` 은 앱의 토큰을 붙인 요청만, 저장·이름 바꾸기·삭제는 그대로 막힘), 붙여 넣기의 원본은 사용자가 클립보드에 놓은 경로(프로젝트 밖일 수 있다)를 읽는다. 설정 원문 보기(D160)는 같은 자리의 파일(Claude Code 설정 파일 전체, 출력 스타일 폴더의 스타일, Lectern 스킬 세 폴더 안의 파일)과 Lectern 의 config.json·Lectern 에 든 스타일·스킬을 원문 그대로 읽기만 한다 (`lectern/rawfiles.py` — 목록의 id 로만 고르고, 스킬 폴더 안은 `resolve_inside`, 고치는 길은 없다). 원격 모드(D229)는 더 좁다 — 설정 `remote_roots` 안의 폴더(와 메인 폴더 `remote_home`·실행할 때 준 폴더)만 열고 (`state.open` → `remote.allowed`, Lectern 설정 폴더를 품는 폴더는 열지 않는다), 폴더 열기 창(D234)은 그 안의 폴더 이름만 트리처럼 숨김·링크·제외 폴더를 빼고 보인다 (`remote.browse`), 개인 폴더를 읽는 위의 예외(한 일의 Claude 기록·AI 설정의 지금 상태·설정 원문)와 집 PC 의 화면·클립보드에 닿는 일(탐색기·편집기·기본 앱·'폴더' 묶음의 복사·붙여 넣기)은 하지 않는다 (`server.py` 의 `pc_only`). 터미널은 설정 `remote_terminal` 일 때만. 원격 설정(`remote_*`)은 파일에서만 바꾼다.
4. **숨김 제외.** 이름이 `.`으로 시작 / Windows 숨김·시스템 속성 / 심볼릭 링크·정션 / 제외 폴더(`node_modules` 등) / 문서가 없는 폴더는 트리에 나오지 않는다. 제외 폴더는 사이드바 '자료' 목록에만 흐린 접힌 폴더로 나오고 펼칠 때 안을 읽는다 (D49 — 숨김은 거기에도 없다). 예외는 사이드바 '폴더' 묶음 — 숨김·링크(보이기만, 따라가지 않음)·빈 폴더까지 모두 보인다 (D203). html 은 앱 소스·빌드 폴더(`src`·`public`·`static`·`templates`·`web`·`www`·`frontend`·`out`) 안에서는 문서로 보지 않는다.
5. **코드 파일을 실행하지 않는다.** `os.startfile` 은 `.py`, `.js`, `.bat` 등을 실행해 버린다. 문서 속 링크는 `lectern/osutil.py` 의 `open_path()` 만 쓴다 (안전한 형식만 기본 앱, 나머지는 편집기나 탐색기). 프로그램은 이름만으로 띄우지 않는다 — Windows 는 현재 폴더에서 먼저 찾는데, `run.bat .`·탐색기 우클릭으로 띄우면 현재 폴더가 열린 프로젝트다 (D29). 터미널은 사용자가 친 명령만 돌린다 (D38) — 셸은 전체 경로로 띄우고, 셸에 글자를 보내는 API 는 사용자의 키 입력을 받는 `POST /api/term/input` 하나뿐이다 (우클릭 메뉴의 '{AI}로 보내기'도 이 길로, Enter 없이 — D51·D248. 독립창의 것은 메인 창에 맡겨 이 길로 — D95). `lectern-skill.exe` 는 스킬의 `scripts` 안 파일만 돌리는 별도 프로그램이다 (D99). 사용자가 시킨 Claude 와 사용자가 누른 'pptx 로 전환'(D102)·'Word로 저장'(D146) 만 부른다. `.html` 을 기본 브라우저로 여는 것은 'html 로 전환' 이 이번 실행에 만든 그 파일뿐이다 (D129 — `htmlexport.open_made`, 파일의 CSP 가 impress.js 와 시작 줄만 돌린다). Lectern Studio 의 작업 프로세스(equion)는 `studio/engine.py` 만 띄운다 (`studio/CLAUDE.md`).
6. **단순함 유지.** 레이아웃은 왼쪽 트리 하나 (툴바 아래 프로젝트 탭 막대, D34 — 문서 칸 위에는 그 프로젝트의 문서 탭 줄, 40개까지, D64·D67·D140. 오른쪽 터미널은 열 때만, D38 — 창이 세로로 길면 문서 아래에, D52. 툴바의 '터미널 모음'은 탭이 아니라 화면을 덮는 보기다, D40. 문서 탭 줄의 '모두 펼치기'는 선택된 프로젝트의 문서 칸들과 터미널을 창 전체 격자에 놓는 보기다 — 칸을 옮기지 않고 CSS 만, D73. 사용설명서(F1)·발표 모드(D59)도 같은 방식, D45 — 사용설명서(F1)와 예제 가이드(Shift+F1·예제 링크)는 따로 창(보기만, 하나씩, 다른 프로젝트를 골라도 숨지 않음)이 기본, D181. 메모는 오른쪽에서 문서 위를 덮는 패널이다, D92. 모아 보기는 사이드바 탭이 아니라 문서 탭 하나의 화면이다 — 문서 속 표·그림 등을 실제 모습으로 펼치고 보기만 한다, 사이드바 탭은 파일·최근 변경·검색·리서치 넷, D196·D220. 근거함도 문서 탭에 펼쳐 본다 — 조각마다 제목·메모, D197. 사이드바 리서치 탭은 리서치 지도마다 그 근거함의 목록(최근에 고친 리서치부터), 끝에 분류 전(문서 목록처럼 누르면 열림, ● 는 지금 근거함·지금 리서치), 목록 아래 새 리서치 칸, D198·D220·D224. 리서치 지도의 마인드맵은 지도 막대 아래에 펼치는 보기다 — 지도의 글을 그대로, D225. Lectern 문서는 문서 탭 줄의 '글 · 나란히 · 마인드맵' 으로 가지로 펼쳐 본다 — 파일은 하나, 새로 연 문서는 늘 글, 스타일 열여섯 가지, 가지를 고치고 옮기면 문서의 줄이 바뀐다, D262·D263·D264. 한 일도 문서 탭 하나의 화면이다 — 날마다 만들고 고친 파일과 Claude 세션, 이 프로젝트 또는 Lectern 에서 연 프로젝트 모두, D218 (0.113 까지의 업무 현황·업무 알림은 걷었다). 독립창은 프로젝트에 속한 별도 창이고 문서 탭 줄과 문서가 기본이다, D95. Lectern 슬라이드도 문서 칸에서 보고, 사람이 '새 창에서 열기'를 고르면 독립창의 하나인 슬라이드 창에서 별도 스타일로 본다, D96·D176. 탭 막대 오른쪽 끝에는 세 묶음의 아이콘 버튼 열둘 — 이 프로젝트의 '개요'·'모아 보기'(D196)·'바뀜'·'한 일'(D218), 지금 문서의 '넣기'·'편집'·'목차'·'스타일'·'내보내기', 'AI 요청'과 패널의 '메모'·'터미널', 이 순서로. 이름은 적지 않고 마우스를 올리면 버튼 아래에 이름과 설명이 뜬다. 넣기는 현재 줄 아래에 넣기 창, 목차·터미널은 오른쪽 패널을 보이고 감추고, 내보내기는 인쇄와 PDF·html·Word·pptx 로 내는 길의 메뉴를 ('PDF·인쇄' 창은 그 메뉴에서 — 따로 있던 '인쇄' 는 걷었다), AI 요청은 요청 글을 터미널에 넣는 메뉴를 연다 (Enter 없이 — D51), D135·D154·D193). 번들러·프레임워크(React, Vite 등)를 들이지 않는다. `docs/ROADMAP.md` 의 "하지 않기로 한 것"은 사용자가 다시 요청하기 전에는 넣지 않는다.

## 실행과 확인

```bat
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements-dev.txt

python app.py samples              :: 창으로 실행 (Lectern 창이 떠 있으면 그 창에 탭으로 넘기고 끝남)
python app.py --browser samples    :: 개발용: http://127.0.0.1:8765 를 일반 브라우저로 (dev.bat)
python app.py --debug samples      :: 창 + 개발자 도구 (F12, 기본 Ctrl+F 등도 켜짐). --browser 와 함께 떠 있는 창에 넘기지 않고 따로 뜬다
python -m studio samples           :: Lectern Studio 로 (인자는 app.py 와 같다)
python app.py --remote samples     :: 원격 모드: 창 없이 서버만 (127.0.0.1:8770) — Cloudflare Tunnel·Access 너머의 브라우저에서 (D229, 설정은 설정 폴더 안 remote\config.json)
python -m pytest -q                :: 단위 테스트 (Windows가 아니어도 돎)
python tools/ui_smoke.py           :: 화면 회귀 점검 (playwright 필요, 캡처는 ui-shots/)
python tools/ui_edges.py -j 4      :: 가장자리 점검 (tools/edges/ 와 studio/edges/ — 4개씩 동시에, 이름을 주면 그 묶음만, --changed 면 고친 파일에 닿는 것만, --studio 면 Studio 의 것만)
python tools/ui_real.py --exe dist\Lectern\Lectern.exe   :: 실제 창(WebView2) 시험 (tools/real/ — 판마다 real<판>.py, D187)
python tools/compare_outputs.py    :: 결과물 견주기 — 슬라이드를 화면·PDF·pptx·html 로 내어 장마다 나란히 (D247, 덱을 안 주면 기본 템플릿 묶음. pptx 그림은 PowerPoint 가 있을 때)
node tools/rules_check.mjs         :: 규칙 시험만 (브라우저 없이 1초 — pytest 에도 들어 있다)
build.bat                          :: 테스트 후 dist\Lectern\Lectern.exe, Inno Setup 이 있으면 dist\Lectern-버전-setup.exe
```

변경을 마치면 `pytest`(규칙 시험·JS 형 점검 포함, 약 1분)와 `python tools/ui_edges.py --changed`(고친 파일에 닿는 묶음만)를 돌린다. 판을 내기 전에는 `tools/ui_smoke.py` 와 `tools/ui_edges.py -j 4` 전체를 돌리고, 빌드한 뒤 `tools/ui_real.py --exe` 로 빌드본(설치한 뒤 설치본)을 본다 — 그 판의 실제 창 시험은 `tools/real/real<판>.py` 로 더한다 (가장자리 점검 10분쯤·ui_smoke 3분 — 실패한 묶음은 한 번 다시 돌려 '흔들린 점검'으로 따로 알린다. 시험의 짜임과 시간은 D175). master 에 올리면 GitHub Actions 가 pytest 를 돌린다 (`.github/workflows/tests.yml` — 화면 점검은 거기서 손으로 돌릴 때만). 새 화면 점검은 `ui_smoke` 가 아니라 `tools/edges/` 에 더한다.

**기능을 더하거나 고친 작업은 사람 시나리오 시험을 만들어 돌린다** (사용자 결정, 2026-12-17 — 단순 버그 수정에는 하지 않는다). 기능 점검(가장자리 점검 묶음)이 기능을 하나씩 본다면, 시나리오는 그 기능을 실제로 쓸 사람의 하루를 차례로 따라가며 이어 쓸 때 생기는 문제를 찾는다.
- `tools/edges/scen_<판>.py` (둘째부터 `scen_<판>b` …). 맨 위 설명에 누가 무엇을 하는 하루인지와 단계를 번호로 적고, 단계마다 `print('[n. …]')`.
- 넣을 것: 그 기능을 쓰는 실제 흐름, 함께 쓰이는 기능(보내기·탭·다시 불러오기·터미널 여럿·영어 화면·원격 모드 등 닿는 것), 일이 꼬이는 때(끊김·실패·긴 글·되돌리기·다른 프로젝트).
- AI 도구가 하는 일은 파일을 쓰거나 `harness.mini_ai`(Claude Code 흉내 — 붙여넣기 모드·Esc·고르는 창·Shift+Tab, 한 일을 `ai_events` 로 읽는다)로 흉내 낸다. 실제 AI 에 요청하지 않는다.
- 시나리오가 찾은 문제는 고치고, DECISIONS 의 그 항목에 '사람 시나리오에서 고친 것' 으로 적는다. `ui_edges.py` 의 SUITES·AREAS 에 등록한다.
Windows 고유 동작 가운데 숨김·시스템 속성, 정션, `\\서버` 경로는 pytest 가 Windows 에서 본다. 폴더 대화상자, 편집기 열기, WebView2 는 자동 테스트가 없으니 `docs/TESTING.md` 의 수동 점검표를 따른다.

## 폴더 구조

```
app.py                  진입점: 인자 처리, 서버 스레드, pywebview 창
skillrun.py             스킬 실행기 진입점 — lectern-skill.exe (D99, 스킬의 scripts 안 파일만 돌린다)
lectern/
  extension.py          꽂을 자리 (D256) — 다른 판이 경로·화면·스킬·터미널 PATH 를 더하는 곳. Lectern 판은 비어 있다
  state.py              열린 프로젝트들(탭마다 Project — 감시·변경 기록·스캔 캐시)·설정을 묶는 AppState
  instance.py           창 하나: 또 실행하면 이름 있는 파이프로 떠 있는 창에 폴더를 넘김
  server.py             Flask 라우트 (/api/*, /doc/*, /static/*)
  scanner.py            폴더 스캔, 숨김·제외 판정, resolve_inside()
  remote.py             원격 모드 — Access 토큰 머리의 email, 열 수 있는 폴더 remote_roots (D229 — app.py --remote. 요청 검사는 server.py 의 remote_check·pc_only), 폴더 열기 창의 목록 browse (D234)
  docinfo.py            제목·요약 추출 (트리 제목, 폴더 개요)
  titlecache.py         제목 기억 — 설정 폴더 cache\titles-….json (D140 — 다음 실행에 문서마다 파일을 열지 않고 트리를 그린다. 제목과 슬라이드 여부만)
  changes.py            ChangeLog(변경 순번 기록) + Watcher(watchdog / 폴링 대체)
  config.py             config.json 읽기·쓰기, 프런트에서 바꿀 수 있는 키 제한
  search.py             전체 본문 검색 — 문서·코드 (/api/search)
  marks.py              문서 속 형광펜과 열린 할 일, 물음과 풀이 문서 (/api/marks·/api/explain, D143·D235 — 사이드바 '작업'의 하위 묶음. 읽기만)
  trash.py              문서 삭제 — 파일 하나를 휴지통으로 (D104, 되살릴 수 없게 지우는 길은 없다)
  fileclip.py           '폴더' 묶음의 복사·붙여 넣기 — Windows 클립보드의 파일 목록(CF_HDROP)과 SHFileOperationW (D203 — 덮어쓰지 않음, 옮기기 없음)
  sheet.py              엑셀 보기 — xlsx·xlsm 의 시트 목록과 값을 zipfile·ElementTree 로 (/api/sheet, D77 — 보기만)
  editing.py            편집 모드 — 원문 주기·저장 (/api/source, /api/save, D54), 새 문서 만들기 (create, /api/new-doc, D63·D65)
  notes.py              프로젝트 메모 — .lectern/notes.md 하나 (/api/notes, D92)
  clips.py              근거함 — .lectern/clips/ 에 근거함마다 md 하나 (/api/clips, D197)
  activity.py           한 일 — 연 프로젝트의 파일 날짜와 Claude Code 의 요청·대화 기록에서 날마다 한 일 (/api/activity, D218 — 읽기만, 쓰는 것 없음)
  research.py           리서치 지도 — 머리 설정 lectern: research 인 문서의 질문·연결·빈 곳 (/api/research, D219 — 읽기만. 리서치는 문서를 소유하지 않고 링크로 가리킨다, 종합은 Claude)
  checked.py            확인 — .lectern/checked.md 하나에 읽고 확인한 문서마다 한 줄과 내용 지문 (/api/checked, D236 — 사람이 누를 때만 쓴다)
  stars.py              별표 — .lectern/stars.md 하나에 별표한 문서·폴더마다 한 줄 (/api/stars, D260 — 사람이 누를 때만 쓴다)
  claims.py             근거 층 — 주장-근거 표의 줄마다 근거의 상태 (/api/claims, D237 — 읽기만)
  numcheck.py           숫자 대조 — 표 아래 '자료:' 줄의 csv·엑셀과 표의 숫자 (/api/numcheck, D238 — 읽기만)
  aistatus.py           AI 설정의 지금 상태 — 개인 폴더·열린 프로젝트의 정해진 파일만 읽기만 (/api/ai-status, D159 — 스킬·규칙·출력 스타일·outputStyle 값)
  rawfiles.py           설정 원문 보기 — Lectern 설정과 AI 도구에 건네는 것을 원문 그대로, 열쇠마다의 설명 줄을 끼워 (/api/raw, D160 — 읽기만)
  mdstyles.py           Lectern 문서 스타일의 내 스타일 — 설정 폴더 md-styles (/api/md-styles, D103)
  mydiagrams.py         내 도해 스타일·내 색 조합 — 설정 폴더 diagram-styles\*.json 을 정해진 열쇠·범위만 걸러 읽기만 (/api/diagram-styles, D215 — 모양 11~·색 9~)
  slidetemplates.py     Lectern 슬라이드 템플릿 — 파일 하나가 묶음, 장 하나가 템플릿. 기본 묶음과 설정 폴더 templates (/api/slide-templates, D101)
  pptxexport.py         pptx 로 전환 — 설정 폴더 pptx-styles 목록, lectern-skill.exe 로 새 pptx (/api/pptx-styles, /api/pptx-export, D102)
  docxexport.py         Word로 저장 — 설정 폴더 docx-styles 의 Word 양식 목록, lectern-skill.exe 로 docx 를 만들어 메모리에 (/api/docx-styles, /api/export/docx, D146)
  styles.py             내 스타일 — 설정 폴더 styles\*.css 목록·머리 주석·인터넷 길 지우기 (/api/styles, /userstyle/*, D53)
  i18n.py               서버 문구의 언어 — t()·N_()·EN 사전, 설정 language(auto 는 Windows 표시 언어)
  osutil.py             링크 대상 열기 (기본 앱 / 편집기 / 탐색기)
  native.py             pywebview js_api — 폴더 대화상자, 창 제목, 독립창 열고 닫기, 발표 모드의 전체 화면, PDF로 저장의 저장 대화상자만
  pdfexport.py          PDF로 저장 (D131) — 창의 WebView2 에 Page.printToPDF, 고른 경로에 임시 파일로 써서 바꿔 끼움. 'html로 저장'(D144)도 같은 길, 지면 틀의 PDF 는 숨은 창이 찍는다 (D145)
  layouts.py            지면 틀 (D145) — web/layouts 와 설정 폴더 layouts 의 틀 목록·읽기, 스크립트·인터넷 길을 지움 (/api/layouts)
  windows.py            독립창 — 창 목록, 프로젝트를 고를 때 숨기고 보이기, 함께 닫기 (D95)
  terminal.py           오른쪽 터미널: 탭마다 셸 하나, 출력 버퍼·긴 폴링 (/api/term/*)
  conpty.py             Windows 의사 콘솔(ConPTY)을 ctypes 로 — 셸 하나를 작업 개체 안에서
  paths.py              리소스·설정 경로 (PyInstaller 대응)
web/
  index.html            앱 뼈대. vendor 스크립트 로드 후 js/main.js
  js/                   ES modules (아래 표)
  css/app.css           앱 UI 스타일
  css/frame.css         html 문서(iframe) 안에 넣는 찾기·바뀐 곳·우클릭 표시
  themes/               문서 본문 스타일: base.css + 스타일마다 <id>.css (목록은 theme.js 의 THEMES). print.css 는 인쇄·PDF 의 보고서 양식 (D131 — 화면 스타일과 상관없이)
  templates/            기본 템플릿 묶음 (ko·en — D101)
  layouts/              지면 틀 18가지 (D145 — html 하나가 틀 하나, _base.css 는 모든 틀의 바탕)
  help/manual/          사용설명서 (F1 — help.js 가 그린다, D182). 문서 63개의 트리 — 차례는 index.json(영어판 index.en.json 과 ….en.md), 이름 앞 번호가 트리의 자리. 고치면 `tools/manual_index.py` 로 길잡이 스킬의 색인을 다시 짓는다 (시험이 잡는다). 문서마다 '# 제목'·'> 요약' 한 줄·표 중심·갈림길만 흐름도
  help/styles.md        내 스타일을 만드는 AI 용 설명서 (D53 — 설정 창의 요청 글이 이 파일의 경로를 준다). 영어판은 styles.en.md
  help/slides.md        Lectern 슬라이드를 쓰는 AI 용 작성 안내 (D96 — 문법·배치·분량 기준. 영어판은 slides.en.md)
  help/writing.md       Lectern 에서 잘 보이는 문서를 쓰는 AI 용 작성 안내 (D57 — 설정 창 'Claude Code 에 Lectern 알려 주기'의 요청 글이 경로를 준다. 이름과 지시 파일(CLAUDE.md·AGENTS.md)은 설정 '쓰는 AI 도구'를 따른다 — D138, `aitool.js`). 영어판은 writing.en.md
  help/diagrams.md      도해 스타일·색 조합 안내 (D212·D213 — 모양 1~10·색 1~8, 표시 줄·문서의 기본 줄·강조 표시·제목 상자·방향. writing.md 가 가리킨다). 영어판은 diagrams.en.md
  help/diagram-styles.md  내 도해 스타일·내 색 조합을 만드는 AI 용 안내 (D215 — 그림 우클릭 '이 모양으로 내 도해 스타일 만들기…'의 요청 글이 경로를 준다. 파일 형식·정해진 값). 영어판은 .en.md
  help/layouts.md       지면 틀을 만드는 AI 용 작성 안내 (D145 — 설정 창 '지면 틀'의 요청 글이 경로를 준다). 영어판은 layouts.en.md
  help/research-writing.md  Claude Code 의 글쓰기용 출력 스타일 (D132 — 설정 창 '글쓰기 스타일'의 요청 글이 경로를 준다. 설치는 사용자가 시킬 때 Claude 가. Codex·Antigravity·OpenCode 는 그 프로젝트의 AGENTS.md 에 넣는 요청 글 — D138. 2판은 글 종류·개발자 글버릇·남의 글 다듬기 — D148). 영어판은 .en.md
  help/business-report.md·academic-writing.md·plain-explainer.md  글쓰기 스타일 셋 더 — 업무 보고·학술 글·쉬운 설명 (D161 — 목록·이런 글에·바뀌는 것·견본은 help/writing-styles.json, 고르기 창 stylepick.js. 공통 절 넷은 리서치 글쓰기와 같게 — tools/sync_writing_styles.py). 새 스타일 만들기 안내는 help/new-style.md. 영어판은 .en.md
  help/review.md        다듬기 점검 안내 (D148 — 문서 여백 우클릭 '다듬기 점검 요청'의 요청 글이 경로를 준다. 표를 먼저, 고친 것은 사람이 고른 뒤). 영어판은 .en.md
  help/voice.md         내 문체 노트 안내 (D148 — 문서 우클릭 '내 문체 견본으로 보내기'·설정 창 '내 문체'의 요청 글이 경로를 준다. 지킬 것·참고할 것·따라 하지 않을 것). 영어판은 .en.md
  js/lang/en.js         영어 사전 (한국어 문구 → 영어, JSON)
  data/chars.json       특수 문자 창의 목록 (D165 — charpick.js. 묶음마다 [글자, 한국어 이름, 영어 이름], Markdown 표시로 읽히는 ASCII·목록과 할 일을 흉내 내는 글자·맑은 고딕과 바탕에 없는 글자는 넣지 않는다 — 문서의 안정성이 먼저, tests/test_chars.py)
  manifest.json         원격 모드의 웹 앱 매니페스트 (D230 — 브라우저의 '앱 설치'. server.py 가 원격 모드에서만 링크를 넣는다), 아이콘은 icons/ (tools/make_icon.py --web)
  vendor/               외부 라이브러리 (tools/update_vendor.py 로만 갱신, 직접 수정 금지)
samples/                사람·AI 용 예제 프로젝트 (D57 — 설치 파일에 들어가고 '예제 열기'로 연다. 점검용 함정은 넣지 않는다. slides/ 는 Lectern 슬라이드 예제의 입구 — 기초, 상황별 모범 예제 10개와 만드는 과정, 복잡한 배치. 시험에서 나온 문서는 tests/corpus/slides — D96)
skills/                 AI 도구의 스킬 (D98 — 'Lectern 스킬'. pptx-to-lectern, lectern-to-pptx, lectern-guide(사용법 길잡이 — references/manual-index.md 는 tools/manual_index.py 가 짓는다, D241), lectern-report(보고서 쓰기 — D254, scripts/habits.py 는 글버릇 셈 — 읽기만), lectern-to-docx(D146 — lectern_md.py·figure_png.py 는 pptx 스킬의 것과 같은 파일. templates/ 는 지면 틀과 짝인 Word 양식 18가지와 index.json — D147, tools/make_docx_templates.py 가 짓고, 자리는 scripts/template_fill.py 가 채운다). SKILL.md 형식이라 Claude Code·Codex·Antigravity·OpenCode 가 함께 쓴다 — D138. 설치 파일에 들어가고 앱은 경로만 준다. 설치는 사용자가 시킬 때 Claude 가 물은 뒤 한다. 스크립트는 표준 라이브러리, PowerPoint·Pillow 는 있으면 쓴다. 설치 폴더의 lectern-skill.exe 로 돌아 Python 없이 된다 — D99)
assets/                 앱 아이콘 (lectern.svg → tools/make_icon.py → lectern.ico)
installer/              lectern.iss — Inno Setup 설치 파일 스크립트 (build.bat 이 씀)
tests/                  pytest. tests/corpus/ 는 표 읽기의 기준 자료, tests/fixture/ 는 화면 점검(ui_smoke)이 쓰는 점검용 프로젝트 (숨김·제외 케이스 포함 — 파일 이름·문장을 점검이 확인한다)
tools/                  update_vendor.py, ui_smoke.py, ui_edges.py(+ edges/ — 묶음마다 임시 프로젝트로 띄우는 가장자리 점검), ui_real.py(+ real/ — 빌드본·설치본의 실제 창 시험, D187), readme_shots.py(README 화면 그림), quiet_app.py(바깥 프로그램을 부르지 않는 점검용 앱), close_windows.py(점검이 띄운 탐색기·VS Code 창 닫기 — D100), make_sample_html.py(예제의 html 발표를 다시 만듦 — html 로 전환을 고치면, D129), make_docx_templates.py(Word 양식 18가지 — 양식을 고치면 이것을 고치고 다시 돌린다, D147), sync_writing_styles.py(글쓰기 스타일의 공통 절을 리서치 글쓰기에서 옮김 — D161), make_style_samples.py(글쓰기 스타일의 견본과 가린 비교 — 실제 Claude Code 로, 스타일을 고치면 다시 돌린다, D161), rules_check.mjs(규칙 시험), manual_index.py(길잡이 스킬의 설명서 색인 — D241), compare_outputs.py(결과물 견주기 — 템플릿이나 슬라이드 렌더러를 고치면, D247), types/(JS 형 — lectern.d.ts, 설정은 맨 위의 tsconfig.json), context_menu.py, make_icon.py, vendor-licenses/(패키지에 없는 라이선스 전문 — Viz.js 와 안에 든 Graphviz·Expat, zrender, d3)
studio/                 Lectern Studio 의 분석 공간 (D256) — studio/CLAUDE.md 를 먼저 읽는다. 서버(engine·routes·extension), 화면(web/), 시험(tests/·edges/·real/), 함께 넣는 equion 의 판(components.toml), 결정 기록(DECISIONS.md)
docs/                   VISION(방향 — 마름모형 리서치 방법), ARCHITECTURE, MODULES, PITFALLS, DECISIONS, ROADMAP, HISTORY, TESTING, MARIMO(걷은 marimo 화면의 원인 기록 — D70), images/(README 화면)
LICENSE                 MIT (공개 저장소 github.com/samiblog/lectern — 설치 파일은 Releases)
THIRD-PARTY-NOTICES.md  설치 파일에 든 오픈소스의 라이선스 전문. Python 의존성·web/vendor 를 바꾸면 함께 고친다
```

JS 모듈이 하는 일은 `docs/MODULES.md` 의 표에 있다.

## 코딩 규칙

- Python 3.10+ (3.12+ 권장), 타입 힌트, 표준 라이브러리 우선. 정션은 `DirEntry.is_junction`(3.12+) 대신 `st_reparse_tag` 로 판정하므로 3.10·3.11에서도 걸러진다.
- 새 Python 의존성은 꼭 필요할 때만. 넣으면 `requirements.txt` 와 `docs/DECISIONS.md` 에 이유를 남긴다. 사내망 설치는 wheel 반입이 필요하다는 점을 잊지 않는다. 버전은 `==` 로 고정하고, 요구사항 파일 첫 줄의 `coding: utf-8` 선언은 지우지 않는다 (D22: 없으면 한국어 Windows의 pip 24 이하가 한글 주석을 못 읽는다).
- JS는 전역을 쓰지 않는다. 예외는 vendor 전역(`markdownit`, `markdownItAnchor`, `markdownitFootnote`, `markdownitTaskLists`, `hljs`, `katex`, `DOMPurify`, `mermaid`, 터미널을 처음 열 때 불러오는 `Terminal`·`FitAddon`·`Unicode11Addon`, 처음 편집할 때 불러오는 `CodeMirror`, 차트가 있는 문서를 처음 그릴 때 불러오는 `vega`·`vegaLite`·`echarts`·`Plotly`·`Viz`)과 `window.pywebview`.
- 화면에 HTML 을 넣을 때는 `html.js` 의 `html` 태그와 `setHtml`·`addHtml` 을 쓴다 (D89 — 값은 저절로 이스케이프된다, `innerHTML` 을 바로 쓰면 시험이 잡는다). 조각을 `+`·`.join('')` 으로 잇지 않고 배열로 넘긴다. `raw()` 는 정화를 거친 HTML 에만.
- 앱의 데이터 모양은 `tools/types/lectern.d.ts` 에 적는다 (`tsc` 가 개발할 때만 읽는다). 새 import 순환을 만들지 않는다 (시험이 잡는다).
- 앱 DOM id는 `lec-` 접두사를 붙인다. 문서 제목 앵커 id와 겹치지 않게 하기 위해서다. 문서 안 요소는 `#lec-view` 범위 안에서만 찾는다.
- UI 문구는 한국어로 쓰고 `t()` 로 감싼다 (JS 는 `t('…')`, 템플릿 글자 안이면 `${t('…')}`, 값은 `t('문서 {n}개', { n })` — Python 은 `i18n.t`). 영어는 `web/js/lang/en.js`·`lectern/i18n.py` 의 `EN` 에 같이 넣는다 (`tests/test_i18n.py` 가 감싸지 않은 한국어와 빠진 영어를 잡는다, D46). 한국어 문구는 짧은 평서문. 오류 메시지는 무엇이 안 됐고 어떻게 하면 되는지 말한다 ('F5 를 누르면 다시 불러옵니다'처럼 — 'F5 로 다시 불러옵니다'는 저절로 되는 것처럼 읽힌다).
- 같은 것은 같은 이름으로 (v0.13.1 점검): Lectern 문서·Lectern 슬라이드·pptx 를 구분해 쓴다 — 'Lectern 문서'는 Lectern 의 Markdown 형식으로 쓴 문서이고 (영어 Lectern document, D246 — 0.127 까지는 'md 문서'), 'md' 는 파일 형식(확장자)을 말할 때만. 'Lectern 슬라이드'는 맨 앞 설정에 `marp: true` 인 Lectern 문서로 '발표 문서'로 부르지 않는다 (영어 Lectern slides) — 슬라이드와 견주는 자리의 'Lectern 문서'는 슬라이드가 아닌 것, 그림(이미지 아님 — 인터넷 그림), 강조글(콜아웃·인용 상자 — `> [!NOTE]`. 0.70 까지는 '박스글'이라 불렀다), 박스글(본문과 따로 읽는 글 상자 — `<!-- box -->`, D126. 안쪽 이름은 textbox, 강조글의 안쪽 이름은 box), 누르기(클릭 아님), 거르기, 장 하이라이트·하이라이트 해제, '자료' 목록(사이드바 '파일' 탭 안의 문서도 코드도 아닌 파일 — D48, 안쪽 이름은 others·files), 터미널 모음, 모아 보기, 근거함(담은 조각을 쌓는 곳 — 리서치의 근거, 안의 것은 조각, 담는 곳은 '지금 근거함', 리서치에 딸리지 않은 것은 '분류 전', D197·D220 — 0.113 까지는 담기함). 툴바의 Ctrl+P 버튼은 '문서 열기'(이름·제목으로 열기)이고, '검색'은 본문 검색, '문서에서 찾기'는 Ctrl+F 다. 말줄임은 '…' 한 글자.
- API를 추가·변경하면 `docs/ARCHITECTURE.md` 의 API 표를 같이 고친다. 설계 판단은 `docs/DECISIONS.md` 에 한 항목으로 남긴다.
- 단축키는 `help.js` 의 `SHORTCUTS` 하나에 적는다 (단축키 표와 설명서의 '단축키' 장이 이것으로 만들어진다). 묶음마다 단축키 표의 탭을 달고, 첫 탭 '자주 쓰는 것'(`FIRST_KEYS`)은 예제 가이드 15 의 스무 가지와 같게 둔다 (D157).

## 알아 둘 함정

`docs/PITFALLS.md` 에 영역별로 모았다. **그 영역을 고치기 전에 해당 절을 읽는다.**

| 고치는 곳 | 읽을 절 |
|---|---|
| 터미널·셸·`/api/term` | 터미널 |
| `lineedit`·`lineops`·`docops`·`chartops`·`lineblock`·`putmenu`·`slideops`·`headstyle`·`spotlight`·`editor`·`basket`·`notes`·뒤로 기록 | 한 줄 편집·줄 구조·편집 모드·보내기 |
| `csvview`·`tabledata`·`codeview`·`others`·`sheet.py` | 데이터 보기·코드 화면·파일 목록 |
| `panes`·`doctabs`·`tabs`·`spread`·`nav` | 화면 구조·칸·탭 |
| `doc`·`markdown`·`toc`·`parts`·`charts`·`slides`·`slidelint`·`slidegallery`·`csssafe`·`slidetools`·`htmldoc` | 문서 그리기 |
| 스타일·`t()`·`writing.md`·예제 | 스타일·문구·예제 |
| `server.py`·`scanner.py`·`config.py`·`app.py`·`index.html`·설치 | 서버·설정·설치 |

## 기능을 마칠 때

고칠 문서는 이것뿐이다. 그 밖의 문서는 그 내용이 틀려졌을 때만 고친다.

- 설계 판단이 있으면 `docs/DECISIONS.md` 에 한 항목.
- 사용자가 보는 것이 바뀌면 `web/help/manual/` 의 그 문서와 영어판(`….en.md`). 새 문구는 `web/js/lang/en.js` (시험이 잡는다).
- API 가 바뀌면 `docs/ARCHITECTURE.md` 의 API 표. 새 JS 모듈이면 `docs/MODULES.md` 의 한 행 (시험이 잡는다).
- 판을 낼 때만: `lectern/__init__.py` 의 버전, 이 파일의 현재 버전, `docs/HISTORY.md` 맨 위에 한 줄.
- 새 기능은 `docs/VISION.md` 의 어느 단계·구간을 돕는지 DECISIONS 항목에 적는다.
