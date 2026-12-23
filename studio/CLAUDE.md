# Lectern Studio — 분석 공간 작업 지침

Lectern Studio 는 Lectern 전부에 **분석 공간**을 더한 판이다 (D256). 이 폴더에는 분석에 관한 것만 있다. 코어의 지침(맨 위 `CLAUDE.md`)이 먼저이고, 여기는 그 위에 더하는 것이다. 정한 까닭은 `studio/DECISIONS.md`.

## 지킬 것

1. **의존은 한 방향.** `studio/` 가 코어(`lectern/`·`web/js/`)를 부른다. 코어 파일에는 `studio` 도 `equion` 도 분석의 낱말도 적지 않는다 — `tests/test_editions.py` 가 잡는다. 코어에 필요한 자리는 이름 없이 낸다 (`extension.py`, `ext.js` 의 `addKeys`·`addStop`·`addOpener`·`addDocItems`·`addUnsaved`·`addExportNote`, `spaces.js` 의 `addSpace`, `help.js` 의 `addShortcuts`·`addChapter`).
2. **보고서에 쓰는 기능은 코어에.** 분석 공간이 있어야만 뜻이 서는 것만 여기에 둔다.
3. **할 일·폼·결과는 equion 이 보낸다.** 화면은 `engine.UI` 의 화면 낱말만 그린다. 특정 분석(추정법·검정 이름)을 화면 코드에 적지 않는다. 낱말을 늘릴 때는 `engine.UI`, `web/js/data.js` 의 `V2_UI`, 그리는 코드, equion 의 규약 문서를 함께 고친다.
4. **파일을 고치는 때는 넷뿐이다** — 사람이 '실행'·'만들기'를 누를 때(맨 위 줄의 '모두 다시 계산', 격자 열의 설명·단위를 적고 Enter 도 같은 일이다), 값 격자에서 '저장'(Ctrl+S)을 누를 때, '되돌리기'·'다시 하기'(Ctrl+Z·Ctrl+Y)를 누를 때(S8 — 이 화면에서 한 일이 아니면 묻고), 명령 줄에서 Enter 를 칠 때. 그 `.equion` 파일 하나만. 격자에 친 값은 저장할 때까지 화면에만 있다 (S6). 미리보기·제안·보기는 고치지 않는다 (`engine.changes_file` 이 가른다). 보기만 하는 프로젝트(D71)에서는 하지 않는다. 보고서(md)는 사람이 '문서로 보내기'(끌어다 놓기도)·'다시 보내기'·'옛 값 바꾸기'·'연결 끊기'를 고를 때만, 그 문서의 그 자리만, 코어의 저장 길(`insertLines`·`insertIntoDoc`·`replaceLines`)로 고친다 (S5).
5. **셸이 아니다.** 명령 줄의 글은 equion 의 요청 `line` 으로만 간다. 터미널에 넣는 것은 'AI 에게 맡기기' 하나고, Enter 는 누르지 않는다 (D51).
6. **equion 은 전체 경로로 띄운다** (D29). 인자는 코드가 정한다. 경로는 `resolve_inside` 를 거친다.
7. **결과는 Lectern 문서의 꼴**이다 (제목·요약·캡션이 붙은 표·색을 적지 않은 차트). 코어의 문서 렌더러로 그리고, 보고서로 그대로 옮긴다. **화면의 모양은 분석 공간의 것**이다 (S15) — 문서 스타일에서 따르는 것은 밝은지 어두운지뿐이다. 색은 `studio.css` 맨 위의 `--a-*` 에서만 가져오고, 결과 자리에 `md-body` 를 달지 않는다.
8. **문서에 적힌 명령은 믿지 않는다** (S5). 문서의 출처를 다시 볼 때는 `engine.look` 으로만 — equion 에 `readonly` 로 보내, 파일을 고치는 줄이면 equion 이 거절한다. 표시는 낡음을 알리기만 하고 문서를 고치지 않는다.
9. equion 저장소는 따로다. 고칠 것이 있으면 이 저장소에서 고치지 말고 그쪽과 맞춘다.

## 실행과 확인

```bat
python -m studio samples                       :: 창으로 (인자는 app.py 와 같다)
python -m studio --browser samples             :: 브라우저로
python -m pytest -q studio/tests               :: 단위 시험 (맨 위에서 python -m pytest 를 돌려도 함께 돈다)
python tools/ui_edges.py --studio -j 4         :: 분석 공간의 화면 점검 (studio/edges/)
python studio/build.py                         :: 함께 넣을 equion → dist\Lectern Studio → 설치 파일
python tools/ui_real.py --exe "dist\Lectern Studio\Lectern.exe" --studio   :: 실제 창 시험 (studio/real/)
```

개발 중에는 함께 든 equion 이 없으므로 `equion lectern install` 로 등록한 것을 쓴다. 화면 점검은 `EQUION_EXE`, PATH, 옆 저장소 `..\equion\.venv` 차례로 찾고 없으면 건너뛴다 — 판을 내기 전에는 건너뛴 묶음이 없어야 한다.

새 화면 점검은 `studio/edges/` 에 더하고 `tools/ui_edges.py` 의 `STUDIO_SUITES`·`AREAS` 에 적는다. 기능을 더하면 사람 시나리오도 (`scen_<판>.py`).

## 폴더

| 자리 | 무엇 |
|---|---|
| `__main__.py` | 진입점 — `extension.use(Studio())` 뒤 `app.main()` |
| `extension.py` | 코어의 꽂을 자리에 꽂는 것 |
| `engine.py` | equion 찾기(함께 든 것 → 등록), 작업 프로세스, 요청 거르기 |
| `routes.py` | HTTP 경로와 프로젝트마다 기억하는 상태의 꼴 |
| `i18n.py` | 서버 문구의 영어 |
| `components.toml` · `build.py` · `studio.spec` | 함께 넣는 equion 의 판, 짓기 |
| `web/js/` · `web/css/studio.css` · `web/lang/en.js` | 화면 (아래 표). 코어는 `/static/js/…` 로 부른다 |
| `web/manual/` | 설명서 11장의 첫 쪽 (한·영) |
| `tests/` · `edges/` · `real/` | 단위 시험 · 화면 점검 · 실제 창 시험 |

| JS 모듈 | 역할 |
|---|---|
| main.js | 진입 — 공간·단축키·설명서의 장·F6 의 자리·`.equion` 을 여는 법을 코어에 꽂고, 분석 공간의 키를 다룬다 |
| frame.js | 틀 — 맨 위 줄, 작업 파일 창, 객체 창 자리, 출력 기록과 명령 줄의 자리와 크기, 되살릴 상태(`save`) |
| engine.js | equion 과 주고받기, 프로젝트마다의 상태(`stateOf`) — 파일·객체·동작 목록 |
| files.js | 왼쪽 작업 파일 창 — 파일과 객체의 나무, 변수의 이름판(S11), 고르기(여럿), 오른쪽 메뉴, 거르기 |
| windows.js | 가운데 객체 창 — 열기·탭·보기 단추·할 일·실행·낡음·맨 위 줄의 조각·되살리기 |
| tiles.js | 바둑판 (S12) — 하나·좌우·위아래·넷, 창의 자리, 경계 끌기, 좁으면 하나로 |
| send.js | 창의 결과를 보고서로 (S13) — 문서로 보내기 메뉴, 조각마다의 '보고서로', 끌어다 놓을 자리 |
| grid.js | 값 격자의 창 (S6) — 칸 고르기·치기·되돌리기·복사와 붙여 넣기, 모아서 한 번에 저장, 밖에서 바뀐 것과 맞추기 |
| griddata.js | 값 격자의 계산 (DOM 없음) — 수 읽기·보이는 꼴·붙여 넣을 칸·고치던 칸 옮기기·기간 찾기·이어 채우기. `tests/grid_cases.js` |
| forms.js | 폼 — equion 이 보낸 칸을 그리고 적은 값을 돌려보낸다. 한 줄에 놓는 칸과 차트 미리보기 (S7) |
| blocks.js | equion 이 보낸 블록(md·list·buttons — 보기는 탭, 할 일은 한 줄)과 결과 md 그리기 |
| panels.js | 결과를 조각마다 틀에 (S15) — 이름과 값의 짝, 한 장으로 잇기, 조각의 복사, 줄에 들지 않는 단추의 '더 보기' |
| undo.js | 되돌리기 (S8) — 맨 위 줄의 두 단추와 키, 남이 한 일이면 묻기, 되돌려서 닫힌 창 다시 열기. 앞의 상태는 equion 이 둔다 |
| work.js | 하는 일 (S9) — 오래 걸리는 계산의 줄: 얼마나 왔는지와 그만두기. 일을 맡기는 곳은 모두 `doing` 을 거친다 |
| output.js | 출력 기록 — 한 일 한 줄씩, 다시 보기, 명령 모두 복사 |
| cmdline.js | 명령 줄 — 흐린 글자·제안·기록 창·설명서 |
| manual.js | 설명서 11장 — 첫 쪽과 equion 이 낸 쪽 |
| source.js | 보고서의 표·차트와 분석을 잇는다 (S5) — 자료 줄 끝의 표시, 상태줄, 다시 보내기, 분석에서 열기, 연결 끊기, 옛 값 바꾸기, 내보내기 전에 알리기. 독립창에서도 돈다 |
| sourcedata.js | 출처의 계산 (DOM 없음) — 표·차트 찾기, 지문, 주석 쓰기·읽기, 견주기, 바꿀 줄, 글에 남은 옛 값. `tests/source_cases.js`(표)·`source_fuzz.js`(임의의 문서) |
| data.js | DOM 없는 계산 — `tests/data_cases.js` 가 Node 에서 시험한다 |
| strings.js | 영어 문구를 넣는다 (맨 먼저 import) |

## API

토큰·주소·원격 검사는 코어가 먼저 한다 (`docs/ARCHITECTURE.md`). 원격 모드에서는 원격 터미널(`remote_terminal`)을 켠 때만 쓴다 — 아니면 `status` 가 까닭을 말하고 나머지는 403.

| 경로 | 본문 | 하는 일 |
|---|---|---|
| `GET /api/equion/status` | | 쓸 equion — `{ready, version, bundled, problem?, newer?}`. 작업 프로세스를 띄우지 않는다. `newer`: 따로 설치한 것이 더 새 판 |
| `POST /api/equion/call` | `{p, op, args, work?}` | equion 에 요청 하나 (`engine.OPS` 만) → `{result, equion, prompts, quick}`. 오류는 `{error, kind, code, detail, cells}` (`cells`: 값 고치기에서 틀린 칸들) — `input` 400 · `denied` 403 · `missing` 404 · `conflict`·`old`·`cancelled` 409 · `busy` 423 · 그 밖 500. `work`: 화면이 그 일에 붙인 표 — 진행을 묻고 멈출 때 쓴다 |
| `POST /api/equion/look` | `{p, path, text}` | 문서의 출처를 다시 본다 (S5) → `{result}`. `line` 을 `readonly` 로 보내 파일을 고치지 않는 줄만 한다 (아니면 403). 보기만 하는 프로젝트에서도 된다. 앞의 계산은 3초만 기다린다 (`busy`) |
| `GET /api/equion/progress` | `?p=&work=` | 그 일이 얼마나 왔나 (S9) → `{state, seconds, text, done, total}`. `state`: `waiting`(줄 서 있다) · `running` · `none`. `work` 없이 물으면 도는 일과 그 `work` (화면을 다시 불러왔을 때). 작업 프로세스를 띄우지 않는다 |
| `POST /api/equion/stop` | `{p, work}` | 그 일 그만두기 → `{state}`: `stopped` · `ended`(2초 안에 답이 없어 프로세스를 끊었다) · `none`(이미 끝났다). 파일은 반쯤 쓴 채 남지 않는다 |
| `GET·POST /api/equion/lines` | `{p, line, bad?}` | 명령 줄에서 친 줄 — 프로젝트마다 최근 50줄, 새것 먼저 |
| `POST /api/studio/state` | `{p, state}` | 그 프로젝트의 분석 공간이 열어 둔 것 (`routes.clean_state` 의 꼴만). 읽는 것은 프로젝트 정보의 `ext` |

## 알아 둘 함정

- 덮는 공간은 보고서 공간을 `visibility: hidden` 으로만 가린다 (`docs/PITFALLS.md` 의 화면 구조). 분석 공간에서 문서를 열거나 문서에 넣는 일은 먼저 `showSpace('doc')` — 나란히 볼 때는 그대로 둔다.
- Claude Code 안에서 `equion` 을 부르면 한 일이 'Claude' 로 남는다. 시험에서 사람의 일은 `CLAUDE*` 환경을 빼고 부른다 (`edges/kit.py` 의 `eq`), Claude 의 일은 `claude`.
- 되살릴 상태는 0.5초 모았다가 적는다. 점검에서 껐다 켤 때는 그만큼 기다린다.
- 문서의 출처가 묻는 것(`filesNow`·`namesNow`·`lookAt`)은 분석 공간의 `files`·`outlines` 를 바꾸지 않는다 — `files.js` 가 앞의 고친 차례와 견주어 창을 새로 그리므로, 먼저 바꾸면 그 일을 놓친다.
- 이어진 주석의 꼴(`<!-- equion path=… view=… item=… rev=… sum=… -->`)은 이미 나간 문서에 남는다. 바꾸면 옛 꼴도 읽는다.
- `studio.css` 에 `:has()` 안의 형제 선택자(`+` · `~`)를 쓰지 않는다 — 칸을 다시 그릴 때마다 크롬이 다시 따져 격자가 절반쯤 느려진다 (`scen_140` 의 속도 점검이 잡는다).
- 값 격자는 칸을 고를 때마다 보이는 줄을 다시 그린다 — 칸에 붙는 브라우저의 `click`·`dblclick` 은 오지 않으므로 `pointerdown` 에서 직접 센다.
- 폼의 칸이 없는 값(`h:…`)은 뜻을 보지 않고 돌려보낸다. 하나만 다르다 — 실행이 끝나면 `h:base` 를 빼고 다시 묻는다 (S7).
- equion 저장소의 작업 사본은 그쪽 세션이 고치는 중일 수 있다. 점검은 약속한 커밋을 따로 풀어 `EQUION_EXE` 로 준다.
- equion 의 `guide skill --path` 는 폴더가 아니라 `SKILL.md` 의 경로를 준다.
- `.equion` 의 이름을 바꾸거나 지우는 일은 코어의 길(사이드바)로 한다. 객체의 이름 바꾸기·지우기는 equion 의 동작으로.

## 마칠 때

- 정한 것은 `studio/DECISIONS.md`, 사람이 보는 것은 `web/manual/11-분석.md` 와 영어판, 새 문구는 `web/lang/en.js`(시험이 잡는다).
- 판 번호는 코어와 같다. `docs/HISTORY.md` 의 줄에 [코어]·[Studio] 를 나눠 적는다.
