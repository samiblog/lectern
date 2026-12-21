# Lectern 스킬

AI 도구가 쓰는 스킬 다섯 개가 들어 있습니다 (SKILL.md 형식 — Claude Code·Codex·Antigravity·OpenCode 가 함께 씁니다). 설치하면 그 도구에게 말로 시킬 수 있습니다.

| 스킬 | 하는 일 |
|---|---|
| `pptx-to-lectern` | pptx 를 Lectern 슬라이드로 옮긴다. pptx 를 참고해서 Lectern 문서를 슬라이드로 만든다 |
| `lectern-to-pptx` | Lectern 슬라이드를 스타일을 살려 pptx 로 만든다 |
| `lectern-to-docx` | Lectern 문서(보고서·연구 문서)를 Word(docx)로 만든다. 회사 Word 양식(.dotx)을 빌릴 수 있다 |
| `lectern-guide` | Lectern 사용법 길잡이. 사용설명서를 읽고 답하고, 그 쪽을 Lectern 의 설명서 창에 띄운다. 일을 마친 뒤 맞는 기능을 한 줄로 권한다 |
| `lectern-report` | 보고서 쓰기. 보고서·검토 의견서·메모·분석 결과를 설계도가 아닌 보고서로 쓴다 — 글 종류를 먼저 정하고, 이 폴더의 문체 견본을 따르고, 넘기기 전에 글버릇을 세어 고친다 |

## 설치

Lectern 이 저절로 설치하지 않습니다. 사용자가 시키면 AI 도구가 먼저 묻고, 허락하면 다섯 폴더를 제 개인 스킬 폴더로 복사합니다.

| 도구 | 개인 스킬 폴더 |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.agents/skills/` |
| Antigravity | `~/.gemini/config/skills/` |
| OpenCode | `~/.config/opencode/skills/` (`~/.claude/skills/` 도 읽습니다 — Claude Code 용으로 설치했으면 그대로 보입니다) |

Lectern 설정 창의 'Lectern 스킬'에서 요청 글을 복사하면 '쓰는 AI 도구'에 맞는 폴더가 적혀 나옵니다.

Python 을 따로 설치하지 않아도 됩니다. Lectern 설치 폴더의 `lectern-skill.exe` 에 Python, pywin32, Pillow 가 들어 있고 스킬은 이것으로 실행됩니다. PowerPoint 가 있으면 `.ppt`, 띄워 둔 발표, 쪽 그림도 씁니다.

PowerPoint 가 없어도 `.pptx` 파일을 옮기고 내보낼 수 있습니다. 도식은 그림 대신 칸으로 옮겨지고 EMF 그림은 빠집니다. 띄워 둔 발표, `.ppt`, DRM 파일은 PowerPoint 가 있어야 합니다.

`lectern-skill.exe` 를 못 찾으면 시스템의 `python`(3.10 이상)으로 실행됩니다. 이때는 `pip install pywin32 pillow` 까지 해야 위의 기능을 씁니다.

앱의 **pptx 로 전환** 버튼은 이 스킬 없이도 Lectern 슬라이드를 pptx 로 만듭니다. pptx 를 옮기거나 참고해 만드는 일은 스킬이 합니다. 앱의 **Word로 저장…** 도 스킬 없이 `lectern-to-docx` 의 스크립트를 부릅니다 — 스킬을 설치하면 Claude 에게 말로 시킬 수 있습니다 (여러 문서를 한꺼번에, 회사 양식 파일을 바로 주며).

## 프롬프트 예제

### Lectern 사용법 (길잡이)

Lectern 의 **AI 요청 › 사용법 묻기** 나 사용설명서의 **AI 에게 묻기** 를 누르면 지금 상황이 붙은 요청 글이 들어갑니다. 물음만 이어 쓰면 됩니다.

```text
슬라이드의 차트가 납작해. 어떻게 키워?
```

```text
이 보고서의 숫자가 자료와 맞는지 Lectern 에서 확인하는 법을 알려 주고, 필요한 '자료:' 줄은 네가 달아 줘.
```

```text
근거 층이 뭐야? 예제로 보여 줘.
```

### pptx → Lectern

```text
이 pptx 를 Lectern 슬라이드로 옮겨 줘: D:\자료\보고서.pptx
```

```text
지금 PowerPoint 에 띄워 둔 발표를 Lectern 슬라이드로 옮겨 줘. 결과는 D:\프로젝트\발표 폴더에 둬.
```

```text
D:\자료\보고서.pptx 를 일단 빨리 md 로만 뽑아 줘. 다듬는 건 나중에 할게.
```

```text
열어 둔 pptx 가 둘인데 '분기 보고' 쪽을 Lectern 슬라이드로 옮겨 줘.
```

```text
옮기면서 도식은 되도록 칸으로 살려 줘. 글을 고칠 수 있는 게 제일 중요해.
```

### pptx 를 참고해서 md 를 슬라이드로

```text
D:\양식\회사보고.pptx 를 참고해서 @시장-분석.md 내용을 Lectern 슬라이드로 만들어 줘.
```

```text
화면에 떠 있는 pptx 를 참고해서 @시장-분석.md 를 Lectern 슬라이드로 만들어 줘.
```

```text
D:\양식\회사보고.pptx 의 색과 표지만 참고해서 @주간보고.md 를 10장 안으로 슬라이드로 만들어 줘. 숫자는 그대로 써.
```

```text
화면의 pptx 양식으로 @시장-분석.md 를 슬라이드로 만들고, 다 되면 같은 양식의 pptx 로도 내보내 줘.
```

### pptx 스타일과 템플릿 만들기

```text
D:\양식\회사보고.pptx 로 '회사 보고' pptx 스타일과 템플릿 묶음을 만들어 줘.
```

```text
지금 PowerPoint 에 띄워 둔 발표를 '회사 보고' pptx 스타일로 등록해 줘.
```

```text
'회사 보고' 묶음에 표와 강조글이 있는 템플릿을 하나 더 만들어 줘.
```

### Lectern → pptx (역변환)

```text
@발표.md 를 스타일을 최대한 유지해서 pptx 로 만들어 줘.
```

```text
pptx 에서 옮겨 온 @보고서.md 를 고쳤어. 고친 쪽만 반영해서 다시 pptx 로 만들어 줘.
```

```text
@발표.md 를 D:\양식\회사보고.pptx 양식으로 pptx 를 만들어 줘.
```

```text
@발표.md 를 슬라이드 스타일 consulting 으로 pptx 로 내보내 줘.
```

```text
@보고서.md 를 전부 Lectern 모습으로 다시 만들어서 pptx 로 내 줘. 원본 쪽을 쓰지 마.
```

### 고치기

상태줄의 **점검**에서 **목록을 터미널에 붙여 넣기**를 누르면 고쳐 달라는 글이 들어갑니다. Enter 만 누르면 됩니다.

```text
5쪽은 그림 대신 칸으로 다시 짜 줘.
```

```text
pptx 로 내보낸 7쪽 표가 넘쳐. @발표.md 는 두고 pptx 만 고칠 방법을 알려 줘.
```

### Lectern 문서 → Word

```text
@reports/3분기-구리-구매-전략.md 를 Word 로 만들어 줘. 같은 폴더에 같은 이름으로.
```

```text
@보고서.md 를 우리 회사 양식 D:\양식\주간보고.dotx 로 Word 를 만들어 줘. 양식의 제목 스타일 이름이 '1.제목' 이면 styles.json 도 만들어 줘.
```

```text
reports 폴더의 Lectern 문서를 모두 Word 로 만들어서 reports/word 폴더에 둬. 그리지 못한 차트가 있으면 알려 줘.
```

### 보고서 쓰기

```text
data 폴더 자료로 3분기 구매 시점 검토 보고를 개조식 한 쪽으로 써서 reports 에 둬.
```

```text
지난글/2025-검토-의견.md 를 이 폴더의 문체 견본으로 등록해 줘. 앞으로 의견서는 그 결로 써.
```

```text
@reports/분석-결과.md 의 글버릇을 세고, 설계도처럼 쓴 곳을 보고서 글로 고쳐 줘. 분석 코드 이야기는 부록으로.
```

```text
방금 쓴 보고서를 내가 고쳤어. 내가 고친 것으로 내 문체를 보태 줘 — 되풀이된 것만 표로 먼저 보여 줘.
```

## 알아 둘 점

- 원본 pptx 는 고치지 않습니다. 띄워 둔 발표도 저장하거나 닫지 않습니다.
- 애니메이션은 md 로 옮기지 않습니다. 고치지 않은 쪽은 pptx 로 되돌릴 때 원본 그대로 돌아오고, 글만 고친 쪽은 원본 쪽에서 그 글만 바뀝니다. 칸이나 배치를 바꾼 쪽만 새로 만듭니다.
- `문서-변환기록.json` 과 `.pptx-work` 폴더를 지우면 되돌릴 때 원본 쪽을 쓸 수 없습니다.
- 암호가 걸린 파일은 먼저 풀어 주세요. DRM 파일은 PowerPoint 로 열어 띄워 두고 옮기세요.
