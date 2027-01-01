"""가장자리 점검: ui_smoke 에 없는 동작 — 문서에 적은 조합·실패 길·경쟁 상태·줄 구조 편집·데이터 보기를 실제 키로 본다.

tools/edges/ 의 묶음마다 임시 프로젝트·설정으로 서버를 따로 띄워 돌린다 (studio/edges/ 의 묶음은 Lectern Studio 로 — D256). 준비는 ui_smoke 와 같다 (playwright).

    python tools/ui_edges.py              :: 모두
    python tools/ui_edges.py structure    :: 이름이 맞는 것만
    python tools/ui_edges.py --studio     :: Lectern Studio 의 묶음만
    python tools/ui_edges.py --changed    :: 고친 파일에 닿는 것만 (master 와 다른 파일, 커밋 전 것도)
    python tools/ui_edges.py -j 4         :: 4개씩 동시에 (묶음마다 서버·임시 폴더가 따로라 부딪히지 않는다 — 40분 → 10분쯤)

동시에 돌리면 묶음의 출력은 그 묶음이 끝날 때 한 덩어리로 찍는다. 지난 실행의 묶음별 시간(ui-shots/edges/times.json)으로 긴 묶음부터 넣는다.
--changed 로 돌리면 무작위 시험(tab_fuzz)은 씨앗을 모두 쓴다 (LECTERN_TEST_FUZZ=all — 전체 실행에서는 씨앗 하나).
실패한 묶음은 한 번 다시 돌린다 (동시에 돌렸어도 다시 돌릴 때는 하나씩). 종료 코드: 0 모두 통과, 1 두 번 모두 실패한 묶음이 있음, 3 흔들린 묶음만 있음 (다시 돌리니 통과).
실패하면 그때의 화면이 ui-shots/edges/ 에 남는다 (harness.py). 느린 PC·CI 에서는 LECTERN_TEST_SLOW=2 로 대기 시간을 늘린다.
"""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import close_windows

ROOT = Path(__file__).resolve().parents[1]
SUITES = ['viewonly', 'scen_146', 'scen_146b', 'deckguard', 'slidecheck', 'templates', 'mdstyle', 'docedit', 'slideedit', 'sample_decks', 'reading', 'frames', 'lines', 'combos', 'structure', 'data', 'data_wide', 'hostile', 'input', 'notes', 'variety', 'refresh', 'solo', 'solo_cases', 'sample_lines', 'slides', 'sidebar', 'refs_vi', 'textbox', 'pickkeys', 'impress', 'impress_scenarios', 'termfont', 'printpdf', 'closeall', 'chartdata', 'termstack', 'aitool', 'fastopen', 'inlinefmt', 'wordpick', 'sidekinds', 'exporthtml', 'layouts', 'exportdocx', 'export_scenarios', 'export_more', 'writingreq', 'keys_tidy', 'put_settings', 'scen_levels', 'scen_put', 'change_kinds', 'keys_tabs', 'scen_088', 'view_keys', 'aiscope', 'stylepick', 'focus_tabs', 'enter_chars', 'tab_trap', 'tab_fuzz', 'sidekeys', 'scen_093', 'dataedit', 'scen_094', 'scen_093_094', 'tablewidth', 'tablealign', 'scen_tables', 'linebreaks', 'toolbar_fit', 'newfiles', 'termreattach', 'labels', 'settings_term', 'scen_096', 'helpwindow', 'refwindows', 'exhibit', 'slidefit', 'scen_slidefit', 'wrapdrag', 'doclint', 'scen_100', 'hang', 'marklist', 'scen_101', 'scen_101b', 'tabtools', 'partsview', 'sidesend', 'scen_103', 'scen_103b', 'clipboxes', 'scen_104', 'scen_104b', 'scen_104c', 'pdfview', 'scen_105', 'scen_105b', 'scen_105c', 'pdfreal', 'officetabs', 'folderall', 'scen_107', 'scen_107b', 'scen_108', 'dockinds', 'otherkinds', 'tocnarrow', 'imageview', 'listlevels', 'stylemaker', 'scen_111', 'scen_111b', 'diagramstyles', 'diagramcolors', 'scen_112', 'scen_112b', 'diagrampick', 'scen_113', 'mydiagrams', 'scen_113b', 'scen_113c', 'chartcolors', 'scen_1131', 'scen_1131b', 'owncolors', 'scen_1132', 'scen_1132b', 'activity', 'scen_114', 'research', 'scen_115', 'scen_116', 'aiteach', 'scen_teach', 'scen_teach_b', 'research_start', 'scen_research_start', 'scen_research_start_b', 'scen_research_start_c', 'scen_117', 'remote', 'scen_118', 'scen_118b', 'foldermap', 'ovkinds', 'remotefolders', 'asks', 'checked', 'claims', 'numcheck', 'scen_123', 'scen_123b', 'termcompose', 'scen_124', 'scen_124b', 'slidezoom', 'scen_125', 'askai', 'scen_126', 'tutor', 'presenttools', 'sorter', 'bigdeck', 'scen_127', 'scen_127b', 'tutor2', 'tips', 'scen_128', 'scen_128b', 'scen_129', 'menusize', 'scen_130', 'scen_136', 'stars', 'scen_142b', 'periodaxis', 'docmap', 'mapstyles', 'scen_143', 'scen_143b', 'scen_143c', 'scen_143d', 'docmapall', 'mapedit', 'scen_144', 'scen_144b', 'scen_144c', 'scen_1441', 'subtitle', 'scen_145', 'tablestyles', 'scen_145b']
# Lectern Studio 의 묶음 (studio/edges/ — D256): 분석 공간. equion 이 이 PC 에 등록되어 있어야 돈다 (없으면 건너뛴다)
STUDIO_SUITES = ['scen_147', 'scen_147b', 'spaces', 'files', 'names', 'windows', 'tiles', 'forms', 'cmdline', 'aichapter', 'scen_138', 'scen_138b', 'sources', 'sourcelinks', 'drag', 'oldvalues', 'scen_139', 'scen_139b', 'grid', 'gridfill', 'scen_140', 'chartform', 'scen_140b', 'undo', 'scen_140c', 'progress', 'scen_140d', 'scen_140e', 'scen_140f', 'scen_141', 'scen_141b', 'topbar', 'scen_141c', 'look', 'scen_142', 'scen_1421']
SUITES += STUDIO_SUITES
# 고친 파일 → 돌릴 묶음. 맞는 것이 없는 web/·lectern/ 파일은 AREA_OTHER
AREAS = [
    (r'web/themes/.*\.css|web/js/(marklist|hang)\.js', ['listlevels', 'scen_111']),   # 목록의 수준 (D210)
    (r'web/js/(stylemaker|theme|settings|commands)\.js|lectern/styles\.py|web/css/app\.css|web/index\.html', ['stylemaker', 'scen_111', 'scen_111b']),   # 내 스타일 만들기 (D211)
    (r'web/js/(diagramstyles|diagrampick|mermaid|charts|docmenu|settings|theme)\.js|lectern/(config|mydiagrams)\.py', ['diagramstyles', 'diagramcolors', 'scen_112', 'scen_112b', 'diagrampick', 'scen_113', 'mydiagrams', 'scen_113b', 'scen_113c', 'chartcolors', 'scen_1131', 'scen_1131b', 'owncolors', 'scen_1132', 'scen_1132b']),   # 도해 스타일·색 조합·고르기 창 (D212·D213·D214), 차트의 색 조합 (D216)
    (r'web/js/(codeview|icons|others|editor|nav)\.js|web/css/app\.css', ['imageview']),   # 그림 보기 (D209)
    (r'web/js/(toc|main|terminal|pdfview)\.js|web/css/app\.css', ['tocnarrow']),   # 좁은 창의 목차 단추 (D208)
    (r'web/js/(aisetup|stylepick)\.js|lectern/aistatus\.py|web/help/(writing-styles\.json|new-style.*|business-report.*|academic-writing.*|plain-explainer.*)', ['aiscope', 'aitool', 'stylepick']),
    (r'web/js/(watch|search)\.js', ['refresh', 'reading', 'hostile', 'aiscope', 'focus_tabs']),
    (r'web/js/(tabtools|tabs|diffmark|work|printdoc|watch)\.js|web/css/app\.css|web/index\.html', ['tabtools']),   # 탭 막대의 프로젝트 단추와 내보내기 (D193)
    (r'web/js/(parts|toc|doc|doctabs|nav|basket|watch|overview|tablefit|charts|mermaid)\.js|web/css/app\.css|web/index\.html', ['partsview', 'scen_103', 'scen_103b', 'scen_1131b']),   # 모아 보기 화면 (D196)
    (r'web/js/(tree|others|icons|settings|overview|basket|lineedit|api)\.js|lectern/(config|rawfiles)\.py|web/index\.html|web/css/app\.css', ['officetabs', 'dockinds', 'otherkinds']),
    (r'web/js/(others|tree|newdialog|commands|tabs|codeview|editor|api)\.js|lectern/(scanner|server|fileclip)\.py|web/css/app\.css', ['folderall', 'newfiles', 'docedit', 'keys_tidy', 'scen_096', 'scen_107', 'scen_107b']),   # '폴더' 묶음의 모든 것·복사·붙여 넣기·만들기 (D203)   # 문서의 하위 묶음 고르기·오피스 (D202)
    (r'web/js/(pdfview|find|doc|docmenu|nav|tree|icons|basket|clip\w+|snippet)\.js|web/vendor/pdfjs/|lectern/(scanner|docinfo|server|editing)\.py|web/css/app\.css', ['pdfview', 'scen_105', 'scen_105b', 'scen_105c', 'pdfreal']),   # PDF 보기 (D201)
    (r'web/js/(clip\w+|boxpick|basket|snippet|docmenu|doctabs|nav|doc|toc|rename|watch|parts)\.js|lectern/(clips|notes|editing)\.py|web/css/app\.css', ['clipboxes', 'scen_104', 'scen_104b', 'scen_104c']),   # 근거함 (D197)
    (r'web/js/(tree|others|terminal|spotlight|help)\.js', ['sidesend']),   # 사이드바 목록의 행에서 터미널로 (D195)
    (r'web/css/app\.css|web/index\.html|web/js/lang/en\.js|web/js/(textsize|docwidth|theme|spotlight)\.js', ['toolbar_fit']),
    (r'web/js/(viewmode|viewbar|bootguard|nav|tabs|doctabs|position|api|main|docmenu|doc|util|present|find|toc)\.js|lectern/(server|state|remote)\.py|web/index\.html|web/css/app\.css', ['viewonly', 'scen_146', 'scen_146b']),   # 보기 전용 화면 (D269)
    (r'web/js/toolbarfit\.js|web/manifest\.json', ['toolbar_fit', 'remote']),   # 툴바 맞추기·앱 설치 (D230)
    (r'web/js/(newdialog|newdoc|others|tree|commands)\.js|lectern/editing\.py|lectern/server\.py', ['newfiles']),
    (r'web/js/(terminal|commands)\.js', ['termreattach']),
    (r'web/js/(tree|others|palette|search|recent|parts|doctabs)\.js', ['labels']),
    (r'web/js/(settings|terminal|ui)\.js', ['settings_term']),
    (r'web/js/(newdialog|terminal|settings|doctabs|lineedit)\.js|lectern/editing\.py', ['scen_096']),
    (r'web/js/(help|solo|doctabs|main|commands|tabs|util)\.js|lectern/windows\.py|lectern/server\.py|web/help/manual', ['helpwindow', 'refwindows']),
    (r'web/js/(charpick|datepick)\.js|web/data/chars\.json', ['enter_chars']),
    (r'web/js/(doc|toc|tablefit|slides|lineedit|charts|mermaid|mdhtml|layout|parts)\.js|web/themes/(base|print)\.css|web/layouts/.*', ['exhibit']),   # 전시물 — 캡션과 주·자료 (2026-11-20)
    (r'web/js/(markdown|lineops|docops|lineedit|doclint|doccheck|toc|parts|doc|mdhtml|aisetup)\.js|web/themes/(base|print)\.css|skills/lectern-to-docx/scripts/.*|web/help/writing.*|lectern/aistatus\.py',
     ['scen_117']),   # 표에 붙여 쓴 주·자료 (D227)·캡션 (D228) — 사람 시나리오
    (r'lectern/(remote|server|state|config|activity)\.py|app\.py|tools/quiet_app\.py|web/js/(api|ui|tree|others|tabs|docmenu|codeview|pptxdialog|aisetup|settings|main|store|folderpick)\.js|web/index\.html|web/css/app\.css',
     ['remote', 'scen_118', 'scen_118b']),   # 원격 모드 (D229) — 원격 사용자의 하루·서버의 문 (사람 시나리오)
    (r'web/js/(terminal|printdoc|newdoc|basket|notes|rename|deletedoc|pdfview|csvview|editor|lineedit)\.js|lectern/(editing|clips|notes|trash|pdfexport|docxexport)\.py|tools/edges/harness\.py',
     ['scen_118']),
    (r'web/js/(slides|slidetools|charts)\.js|web/themes/base\.css', ['slidefit', 'scen_slidefit']),   # 슬라이드의 넘침 맞춤 (D188)
    (r'web/js/(slides|slidetools|charts|docwidth|toc|doctabs|present|terminal)\.js|web/themes/base\.css|web/css/app\.css|web/index\.html|web/templates/.*|web/help/slides(\.en)?\.md',
     ['slidezoom', 'scen_125']),   # 슬라이드 보기의 화면 N%·문서 폭과 차트 자리 (D240)와 그 시나리오
    (r'web/js/(askai|help|tabtools|commands|terminal|doctabs|aisetup|settings)\.js|lectern/(aistatus|config|instance|terminal)\.py|app\.py|web/help/manual|web/help/writing(\.en)?\.md|skills/.*|web/index\.html|web/css/app\.css',
     ['askai', 'scen_126']),   # AI 에게 사용법 묻기 · 설명서를 쪽 번호로 · 기능 권하기 (D241)와 그 시나리오
    (r'web/js/(tutor|tutordata|store|api|nav|tabs|commands|terminal|askai|asks|doccheck|spotlight|lineedit|wordpick|checked|tabtools)\.js|lectern/(practice|config|server|i18n)\.py|web/help/tutorials/.*|samples/.*|web/index\.html|web/css/app\.css',
     ['tutor', 'scen_127']),   # 따라 해 보기 (D242) — 과정마다 처음부터 끝까지. 과정이 기대는 화면(현재 줄·점검·물음·터미널)을 고치면 함께. 시나리오는 첫날
    (r'web/js/(tutor|tutordata|tips|help|notes|doctabs|doclint|lineedit|settings|main|api)\.js|web/help/(tips\.json|tutorials/.*)|lectern/(practice|remote|config|server)\.py', ['scen_128', 'scen_128b']),   # 0.128 의 시나리오 — 새 판을 받은 날(설명서 쪽 끝 · 다시 불러와 이어 하기 · 가이드 상태줄 · 팁 끄기)과 영어 화면 · 원격의 팁 (D244 · D245)
    (r'web/js/(tips|main|commands|help|tutor|settings|api)\.js|web/help/(tips\.json|manual/.*)|lectern/config\.py|web/index\.html|web/css/app\.css', ['tips']),   # 시작할 때 팁 (D245)
    (r'web/js/(tutor|tutordata|help|notes|basket|clipstore|clipview|csvview|pdfview|putmenu|refs|doclint|doccheck|numcheck|lineedit|sorter|slidetools|slidegallery|present|printdoc|palette|activity|gather|aisetup|settings|terminal|tabtools|doctabs)\.js|lectern/(practice|server|numcheck|activity|windows)\.py|web/help/tutorials/.*|samples/guide/.*|web/index\.html',
     ['tutor2']),   # 따라 해 보기 2차 (D244) — 새 과정 14개를 끝까지 · 설명서 쪽 끝과 가이드 상태줄의 입구. 과정이 기대는 화면을 고치면 함께
    (r'web/js/(present|solo|slides|store|api|main)\.js|lectern/windows\.py|web/index\.html|web/css/app\.css', ['presenttools']),   # 발표 도구·발표자 화면·창끼리 맞추기 (D243)
    (r'web/js/(sorter|present|slideops|lineedit|slides|docmenu|aitool|commands|main)\.js|web/index\.html|web/css/app\.css', ['sorter']),   # 장 모아 보기·장 우클릭의 AI 요청 (D243)
    (r'web/js/(doc|mermaid|charts|chartdata|slides|markdown|present|sorter)\.js', ['bigdeck']),
    (r'web/js/(sorter|present|slideops|lineedit|slides|docmenu|aitool|doc|mermaid|charts|solo)\.js|lectern/windows\.py', ['scen_127b']),   # 슬라이드 1차의 시나리오 — 고치고 리허설하는 하루   # 큰 슬라이드의 열기·다시 그리기(바뀌지 않은 그림은 다시 쓴다) (D243)
    (r'web/js/(doclint|doccheck|refs|headstyle|lineops|ui|toc|commands)\.js|lectern/config\.py', ['doclint', 'scen_100']),   # md 문서 점검 (D190)
    (r'web/js/(hang|doc|help|mdhtml|layout|lineedit|markdown)\.js|web/themes/.*', ['hang', 'scen_101']),   # 번호·글머리 글자의 내어쓰기 (D191)
    (r'web/js/(marklist|hang|markdown|doclint|doccheck|lineedit|lineops|lineunits)\.js|web/themes/(base|print)\.css', ['marklist', 'scen_101', 'scen_101b']),   # 글머리 글자 목록 (D192)
    (r'web/js/(line\w+|spotlight)\.js|lectern/editing\.py', ['linebreaks', 'tab_trap', 'tab_fuzz', 'enter_chars', 'docedit', 'slideedit', 'structure', 'lines', 'refresh', 'sample_lines', 'slides', 'textbox', 'pickkeys', 'termstack', 'inlinefmt', 'wordpick', 'tablealign', 'wrapdrag', 'scen_100']),
    (r'web/js/(line\w+|spotlight|vikeys|editor|docops|docmenu|wordpick|main|others|tree)\.js', ['keys_tidy', 'scen_levels', 'change_kinds', 'scen_088', 'view_keys', 'tablealign']),
    (r'web/js/(inlinefmt|wordpick)\.js', ['inlinefmt', 'wordpick', 'docedit', 'pickkeys', 'reading', 'sidekinds', 'wrapdrag']),
    (r'web/js/(slide\w+|present|theme|csssafe)\.js|web/themes/.*', ['slides', 'slidecheck', 'deckguard', 'sample_decks', 'reading', 'textbox', 'impress', 'impress_scenarios', 'printpdf', 'tablewidth', 'tablealign', 'scen_tables']),
    (r'web/js/impress\w+\.js|lectern/htmlexport\.py|web/vendor/impress/.*', ['impress', 'impress_scenarios']),
    (r'samples/slides/.*|web/help/slides.*', ['sample_decks']),
    (r'web/js/project\.js|lectern/(scanner|docinfo|titlecache|state)\.py', ['fastopen', 'refresh', 'reading', 'sidebar', 'focus_tabs']),
    (r'web/js/(basket|boxpick|clipstore|clipdata)\.js', ['clipboxes', 'research', 'scen_116']),   # 근거함 — 리서치의 일부 (D220)
    (r'web/js/(sideorder|tree|others)\.js|lectern/marks\.py', ['sidebar', 'sidekinds', 'sidekeys', 'scen_108']),   # '작업' 묶음 (D204)
    (r'web/js/(asks|askdata|inlinefmt|wordpick|lineedit|docops|tree|aitool|tabtools|htmlpack|mdhtml)\.js|lectern/(marks|server|state)\.py|web/themes/(base|print)\.css|web/help/explain.*|web/index\.html',
     ['asks']),   # 물음과 풀이 (D235)
    (r'web/js/(checked|research|asks|askdata|main)\.js|lectern/(checked|editing|server)\.py|web/index\.html|web/css/app\.css', ['checked', 'research']),   # 확인 (D236)
    (r'web/js/(claims|checked|clipdata|clipview|clipstore|mdhtml|main)\.js|lectern/(claims|research|checked|server)\.py|web/themes/(base|print)\.css|web/index\.html|web/css/app\.css',
     ['claims', 'clipboxes']),   # 근거 층 (D237)
    (r'web/js/(doccheck|doclint)\.js|lectern/(numcheck|sheet|research|server)\.py', ['numcheck', 'doclint']),   # 숫자 대조 (D238)
    (r'web/js/(asks|askdata|checked|claims|doccheck|doclint|research|clipview|clipdata|wordpick|lineedit|tree)\.js|lectern/(marks|checked|claims|numcheck|research)\.py',
     ['scen_123', 'scen_123b']),   # 따라잡기 시나리오 — 물음·확인·근거 층·숫자 대조 (D235~D238)
    (r'web/js/(tree|others|palette|commands|diffmark|fold|main|help)\.js|lectern/config\.py|web/index\.html', ['sidekeys', 'scen_093', 'scen_093_094']),
    (r'web/js/(activity|activitydata|datepick)\.js|lectern/(activity|titlecache)\.py', ['activity', 'scen_114', 'scen_116']),   # 한 일 (D218)
    (r'web/js/(ext|spaces|main|store|ui|util|html|terminal|help)\.js|lectern/(extension|server|state)\.py|web/index\.html', ['spaces', 'scen_138b']),   # 꽂을 자리와 작업 공간 (D256) — Studio 판으로 본다
    (r'studio/web/js/(strings|main|frame)\.js|studio/(extension|__main__|__init__|routes|i18n)\.py|studio/web/css/studio\.css|studio/web/lang/en\.js', STUDIO_SUITES),
    (r'studio/web/js/(send|source|sourcedata)\.js|web/js/(ext|printdoc|tabtools)\.js', ['drag', 'oldvalues', 'sources', 'sourcelinks', 'scen_139', 'scen_141c']),   # 보내기와 끌어다 놓기 (S13)
    (r'studio/web/js/(files|windows|tiles|frame)\.js|studio/routes\.py', ['scen_147', 'scen_147b']),   # 미리보기 창 (S16)
    (r'studio/web/js/(tiles|windows|frame|data)\.js|studio/routes\.py', ['tiles', 'windows']),   # 객체 창을 나란히 (S12)
    (r'studio/web/js/(files|engine|data)\.js|studio/engine\.py', ['files', 'names', 'windows', 'forms', 'cmdline', 'scen_138', 'scen_138b', 'scen_140f']),   # 작업 파일 창 (S2 · 변수의 이름판 S11)
    (r'studio/web/js/(windows|blocks|grid|griddata|data)\.js', ['topbar', 'scen_141c']),   # 맨 위 줄 · 이름 바꾸기 · 견주기 (S13)
    (r'studio/web/js/(panels|blocks|windows|send|cmdline|files)\.js|web/js/(charts|theme|tablecopy)\.js', ['look', 'windows', 'drag', 'scen_142']),   # 분석 화면의 모양 (S15)
    (r'web/js/(periodaxis|charts)\.js|skills/lectern-to-(docx|pptx)/scripts/figure_png\.py', ['periodaxis', 'scen_1421']),   # 시계열 차트의 가로축 (D261)
    (r'studio/web/js/(windows|blocks)\.js', ['windows', 'forms', 'scen_138', 'scen_138b']),
    (r'studio/web/js/(source|sourcedata|engine|windows)\.js|studio/engine\.py|web/js/(lineedit|refs|docmenu|claims|mdhtml|ext)\.js|web/themes/print\.css|skills/lectern-to-(docx|pptx)/scripts/.*',
     ['sources', 'sourcelinks', 'scen_139', 'scen_139b', 'scen_140e']),   # 보고서로 보낸 표의 출처 (S5)
    (r'studio/web/js/(grid|griddata|windows|engine|data)\.js|studio/engine\.py|web/js/(ext|editor|tabs)\.js', ['grid', 'gridfill', 'scen_140', 'scen_141b']),   # 값 격자 (S6)
    (r'studio/web/js/(forms|windows|engine|data|blocks)\.js|studio/engine\.py|web/js/charts\.js', ['chartform', 'scen_140b']),   # 차트 고치기 (S7)
    (r'studio/web/js/(undo|windows|output|grid|main|data)\.js|studio/engine\.py', ['undo', 'scen_140c']),   # 되돌리기 (S8)
    (r'studio/web/js/(work|windows|engine|cmdline|forms)\.js|studio/(engine|routes)\.py', ['progress', 'scen_140d']),   # 진행과 멈춤 (S9)
    (r'studio/web/js/forms\.js', ['forms', 'scen_138']),
    (r'studio/web/js/(cmdline|output)\.js', ['cmdline', 'scen_138']),
    (r'studio/web/js/manual\.js|studio/web/manual/.*|web/js/(aisetup|help|solo)\.js|lectern/aistatus\.py', ['aichapter']),   # Studio 의 설명서 장 · equion 스킬
    (r'web/js/aisetup\.js|lectern/aistatus\.py|skills/lectern-report/|web/help/(writing|research-writing|business-report|academic-writing|plain-explainer).*|web/help/manual/7\.3-.*', ['scen_136', 'aiscope', 'askai']),   # 보고서 쓰기 스킬 · 요약 7 · 이 폴더의 글 (D254)
    (r'web/js/(research|researchdata)\.js|lectern/(research|docinfo)\.py|web/help/writing.*', ['research', 'scen_115', 'scen_116', 'aiteach', 'scen_teach', 'scen_teach_b']),   # 리서치 지도 (D219)
    (r'web/js/(research|researchdata|researchstart|mindmap|basket|newdialog|newdoc|tabs|help|spotlight)\.js|lectern/(research|config|paths|state|server)\.py|web/vendor/markmap/.*|web/css/app\.css|web/index\.html',
     ['research_start', 'scen_research_start', 'scen_research_start_b', 'scen_research_start_c']),   # 최근에 쓴 프로젝트 (D223)·새 리서치 칸 (D224)·마인드맵 (D225)
    (r'web/js/(docmap|doctree|mindmap|markdown|refs|marklist|lineops|docops|inlinefmt|spotlight|lineunits|fold|find|spread|doctabs|editor|toc|main)\.js|web/vendor/markmap/.*|web/index\.html|web/css/app\.css|lectern/config\.py',
     ['docmap', 'scen_143', 'scen_143b', 'scen_143c', 'scen_143d', 'docmapall']),   # 문서의 마인드맵 보기 (D262)와 그 시나리오
    (r'web/js/(mapzoom|docmap|mindmap|foldermap)\.js', ['scen_1441', 'docmap', 'foldermap', 'research_start', 'mapedit']),   # 마인드맵의 단계별 확대 (D265)
    (r'web/js/(mapedit|treeops|docmap|doctree|lineedit|marklist|lineops|refs)\.js|web/css/app\.css', ['mapedit', 'docmap', 'scen_144', 'scen_144b', 'scen_144c']),   # 마인드맵에서 고치기 (D264)와 그 시나리오
    (r'web/js/(subtitle|doc|lineedit|lineunits|spotlight|putmenu|docmap|doctree|mapedit|layout|mdhtml)\.js|web/themes/(base|print|academic|book|newsprint)\.css|web/css/app\.css', ['subtitle', 'scen_145']),   # 부제 (D266)와 그 시나리오
    (r'web/js/(tablemarks|tablestyles|tablepick|markdown|doc|lineedit|lineops|docops|doctree|docmap|doclint|mdhtml|layout|settings|theme)\.js|web/themes/.*|web/css/app\.css|web/index\.html|lectern/(config|docxexport)\.py|skills/lectern-to-docx/.*', ['tablestyles', 'scen_145b']),   # 표 스타일 (D267)와 그 시나리오
    (r'web/js/(mapstyles|docmap|diagramstyles|theme)\.js|web/themes/.*|web/css/app\.css|lectern/config\.py', ['mapstyles', 'scen_143', 'scen_143d']),   # 마인드맵 스타일 (D263)
    (r'web/js/(foldermap|ovkinds|overview|mindmap|tree|others|project|watch|nav)\.js|web/vendor/markmap/.*|web/css/app\.css|lectern/(config|server|scanner|marks)\.py', ['foldermap', 'ovkinds']),   # 폴더 개요의 마인드맵 (D231)·종류 (D233)
    (r'web/js/(folderpick|tabs|api|main)\.js|lectern/(remote|server|state|scanner|editing)\.py|web/index\.html|web/css/app\.css', ['remotefolders']),   # 원격 모드의 폴더 열기 창 (D234)
    (r'web/js/(refs|vikeys|editor|settings|help)\.js|web/vendor/codemirror/keymap/.*', ['refs_vi', 'textbox', 'docedit', 'reading', 'termfont', 'printpdf', 'aitool', 'aiscope', 'tablealign']),
    (r'web/js/(aitool|tabtools|aisetup)\.js|lectern/aistatus\.py|web/help/(writing|diagrams)', ['owncolors', 'aiscope', 'tabtools', 'scen_1132', 'scen_1132b']),
    (r'web/js/(aisetup|settings|main)\.js|lectern/(aistatus|config)\.py|web/index\.html|samples/CLAUDE.*|tools/(edges/harness|real/realwin)\.py|web/help/manual/7\.6-.*', ['aiteach', 'scen_teach', 'scen_teach_b']),   # 알려 주기 — 한눈에·모두 맞추기·입구·새 판의 알림 (D221)   # 원문의 색 빼기 요청·요약의 판 (0.113.2)
    (r'web/js/(markdown|doc|fold)\.js', ['textbox', 'reading', 'docedit', 'hostile', 'tablewidth', 'tablealign', 'scen_tables', 'chartcolors']),
    # 2026-11-19 조사 — 표에 없어 기본 묶음만 돌던 모듈 (그 모듈을 실제로 쓰는 묶음으로)
    (r'web/js/(notes|notesdata)\.js', ['notes', 'variety', 'hostile']),
    (r'web/js/editsync\.js', ['docedit', 'refresh', 'combos']),
    (r'web/js/rawview\.js', ['aiscope']),
    (r'web/js/rename\.js', ['docedit', 'hostile', 'combos']),
    (r'web/js/(docwidth|textsize)\.js', ['tablewidth', 'scen_tables', 'combos', 'variety']),
    (r'web/js/(parts|snippet)\.js', ['reading', 'hostile', 'aitool', 'input']),
    (r'web/js/overview\.js', ['reading', 'hostile']),
    (r'web/js/outline\.js', ['data', 'frames', 'reading', 'focus_tabs']),
    (r'web/js/(pathlink|position)\.js', ['reading', 'hostile', 'lines']),
    (r'web/js/(stars|others|tree|recent|search|rename|ovkinds|tabs|store)\.js|lectern/(stars|server|config)\.py|web/index\.html|web/css/app\.css', ['stars', 'scen_142b']),   # 별표 (D260)
    (r'web/js/recent\.js', ['sidebar', 'sidekinds', 'hostile', 'combos']),
    (r'web/js/(resize|status|bootguard|mermaid)\.js', ['reading', 'combos', 'variety', 'slides']),
    (r'web/js/(api|store|util|html|i18n)\.js', ['reading', 'combos', 'hostile', 'docedit', 'structure', 'refresh', 'variety', 'keys_tabs']),
    (r'web/js/(tablefit|tablefitplan|mdhtml|doc|tablecopy)\.js|web/themes/base\.css', ['tablewidth', 'tablealign', 'scen_tables', 'reading', 'chartdata', 'exporthtml', 'printpdf']),
    (r'web/js/(csvview|tabledata|quickchart|codeview|charts)\.js|lectern/sheet\.py', ['data', 'data_wide', 'hostile', 'chartdata', 'dataedit', 'scen_094']),
    (r'web/js/(editor|icons|lineedit|spotlight)\.js|lectern/editing\.py', ['dataedit', 'scen_094', 'docedit', 'data_wide']),
    (r'web/js/(chartdata|chartops|tablecopy)\.js', ['chartdata']),
    (r'web/js/(htmldoc|nav|find|toc)\.js', ['frames', 'reading', 'hostile', 'refresh', 'textbox', 'focus_tabs']),
    (r'web/js/solo\.js|lectern/(windows|native)\.py', ['solo', 'solo_cases']),
    (r'web/js/(headstyle|mdstyle)\.js', ['mdstyle', 'docedit']),
    (r'web/js/(deletedoc|newdialog|newdoc|docops|putmenu|lineblock|chartops)\.js|lectern/trash\.py', ['docedit', 'slideedit', 'textbox', 'pickkeys']),
    (r'web/js/(slidegallery|pptxdialog)\.js|web/templates/.*|lectern/(slidetemplates|pptxexport)\.py|skills/lectern-to-pptx/.*', ['templates']),
    (r'web/js/(slidegallery|slideops|lineedit|docmenu|spotlight|slides)\.js|web/templates/.*|lectern/slidetemplates\.py|web/index\.html', ['scen_129']),   # 0.129 의 시나리오 — 템플릿 분류 · 앞에 새 장 · 장 모양 (D247)
    (r'web/js/(ui|docmenu|lineedit|wordpick|spotlight|tree|others|parts|basket|tabtools|aitool|sorter|toc|tabs)\.js|web/css/app\.css|web/index\.html', ['menusize', 'scen_130']),   # 0.130 의 시나리오 — 우클릭 메뉴 정리 · 우클릭으로 새 장 (D248)
    (r'samples/.*', ['sample_lines']),
    (r'web/js/(tabs|doctabs|tabdrag|panes|tree|others|main|terminal|gather|spread)\.js', ['combos', 'structure', 'hostile', 'solo', 'solo_cases', 'termfont', 'closeall', 'termstack', 'aitool', 'fastopen', 'focus_tabs', 'reading', 'frames', 'tab_trap', 'tab_fuzz']),
    (r'web/js/ui\.js|lectern/terminal\.py', ['termstack', 'aitool', 'termreattach']),
    (r'web/js/(terminal|main|settings|spotlight)\.js|web/index\.html|web/css/app\.css|lectern/config\.py', ['termcompose', 'scen_124', 'scen_124b']),   # 터미널 입력창 (D239)과 그 시나리오
    (r'lectern/(terminal|conpty)\.py|tools/edges/harness\.py', ['scen_124', 'scen_124b']),   # AI 도구 흉내(MINI_AI)가 harness 에
    (r'web/js/help\.js|web/index\.html|web/help/manual', ['keys_tabs']),
    (r'web/js/(putmenu|settings|theme|vikeys|printdoc|work|main)\.js|web/index\.html|lectern/config\.py', ['put_settings', 'scen_put', 'change_kinds', 'aiscope']),
    (r'web/js/(aitool|basket)\.js|lectern/config\.py|web/index\.html', ['aitool', 'reading', 'combos', 'aiscope']),
    (r'web/js/(printdoc|docmenu)\.js|lectern/pdfexport\.py|web/help/(research-)?writing.*', ['printpdf', 'exporthtml', 'layouts', 'exportdocx', 'export_scenarios', 'export_more']),
    (r'lectern/docxexport\.py|skills/lectern-to-docx/.*', ['exportdocx', 'export_scenarios', 'export_more']),
    (r'web/js/(docmenu|aitool|settings)\.js|web/help/(review|voice|research-writing).*|web/index\.html|lectern/state\.py', ['writingreq', 'aiscope']),
    (r'web/js/(mdhtml|htmlpack|layout)\.js', ['exporthtml', 'layouts', 'impress', 'impress_scenarios']),
    (r'web/layouts/.*|lectern/layouts\.py|web/help/layouts.*', ['layouts']),
    (r'tools/edges/harness\.py', SUITES),
    (r'studio/edges/kit\.py', STUDIO_SUITES),
    (r'(?:tools|studio)/edges/(\w+)\.py', None),
]
AREA_OTHER = ['reading', 'combos', 'hostile']


def changed_files() -> list[str]:
    def git(*args):
        return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8').stdout.split('\n')
    return sorted({f for f in git('diff', '--name-only', 'master') + git('ls-files', '--others', '--exclude-standard') if f})


def suites_for(files: list[str]) -> list[str]:
    """고친 파일에 닿는 묶음 — 파일이 걸리는 줄을 모두 합친다 (처음 맞는 줄에서 멈추면 doc.js 처럼 두 줄에 걸리는 파일의 뒤 줄이 빠졌다)"""
    want: set[str] = set()
    for f in files:
        hit = False
        for pattern, names in AREAS:
            m = re.fullmatch(pattern, f)
            if m:
                hit = True
                want |= {m.group(1)} if names is None and m.group(1) in SUITES else set(names or [])
        if not hit and f.startswith(('web/', 'lectern/', 'studio/web/')):
            want |= set(AREA_OTHER)
    return [s for s in SUITES if s in want]


def main() -> int:
    before = close_windows.snapshot()
    try:
        return run_suites(sys.argv[1:])
    finally:
        close_windows.close_new(before)


TIMES = ROOT / 'ui-shots' / 'edges' / 'times.json'   # 지난 실행의 묶음별 시간 (동시에 돌릴 때 긴 묶음부터)


def jobs_of(args: list[str]) -> tuple[int, list[str]]:
    """-j N (-jN) 을 떼어 낸다"""
    jobs, rest, i = 1, [], 0
    while i < len(args):
        a = args[i]
        if a == '-j' and i + 1 < len(args) and args[i + 1].isdigit():
            jobs, i = int(args[i + 1]), i + 2
            continue
        if re.fullmatch(r'-j\d+', a):
            jobs = int(a[2:])
        else:
            rest.append(a)
        i += 1
    return max(1, jobs), rest


def run_suites(args: list[str]) -> int:
    jobs, args = jobs_of(args)
    changed = args == ['--changed']
    want = suites_for(changed_files()) if changed else STUDIO_SUITES if args == ['--studio'] else args or SUITES
    unknown = [a for a in want if a not in SUITES]
    if unknown:   # 목록에 없는 이름은 돌지 않는다 — 말없이 '모두 통과'로 끝나지 않게
        print(f'모르는 묶음: {unknown} — tools/ui_edges.py 의 SUITES 에 더하세요', flush=True)
        return 1
    if changed:
        print('고친 파일에 닿는 묶음:', want or '없음', flush=True)
        os.environ.setdefault('LECTERN_TEST_FUZZ', 'all')   # 고친 곳을 볼 때는 무작위 시험을 넓게
    names = [n for n in SUITES if n in want]
    try:
        times = json.loads(TIMES.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        times = {}
    if jobs > 1:
        names.sort(key=lambda n: -times.get(n, 60))   # 긴 묶음부터 — 끝이 고르게
        print(f'{len(names)}묶음을 {jobs}개씩 동시에', flush=True)
        with ThreadPoolExecutor(jobs) as ex:
            first = list(ex.map(lambda n: (n, run_suite(n, quiet=True, times=times)), names))
    else:
        first = [(n, run_suite(n, times=times)) for n in names]
    try:
        TIMES.parent.mkdir(parents=True, exist_ok=True)
        TIMES.write_text(json.dumps(times, ensure_ascii=False, indent=1), encoding='utf-8')
    except OSError:
        pass
    failed, flaky = [], []
    for name, ok in first:
        if ok:
            continue
        # 실패하면 한 번 다시 돌려 '가끔 실패'를 가른다 — 통과로 치지는 않고 따로 알린다 (흔들린 점검은 고칠 것이다). 다시 돌릴 때는 하나씩
        print(f'--- {name}: 다시 돌립니다', flush=True)
        (flaky if run_suite(name) else failed).append(name)
    if flaky:
        print(f'\n흔들린 점검 (실패했다가 다시 돌리니 통과): {flaky}')
        if os.environ.get('GITHUB_ACTIONS'):
            print(f'::warning title=흔들린 화면 점검::{", ".join(flaky)}')
    print(f'\n실패한 점검: {failed}' if failed else '\n모두 통과' if not flaky else '\n두 번 모두 실패한 점검은 없음')
    return 1 if failed else FLAKY if flaky else 0


FLAKY = 3   # 종료 코드: 흔들린 점검만 있다 (실패는 1)
LIMIT = 1200   # 묶음 하나의 한도(초) — 시험 서버가 뜨다가 굳으면 전체가 끝없이 기다린다 (2027-01-01 에 2시간 40분). 넘으면 실패로 치고 다시 돌린다


def run_suite(name: str, quiet: bool = False, times: dict | None = None) -> bool:
    """묶음 하나. quiet 이면 출력을 모았다가 끝날 때 한 덩어리로 (동시에 돌릴 때 섞이지 않게)"""
    if not quiet:
        print(f'\n=== {name} ===', flush=True)
    started = time.time()
    cmd = [sys.executable, str(ROOT / ('studio' if name in STUDIO_SUITES else 'tools') / 'edges' / f'{name}.py')]
    if quiet:
        try:
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=LIMIT)
            code, out = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired as e:
            code, out = 1, f'{e.stdout or ""}{e.stderr or ""}\n{LIMIT}초 안에 끝나지 않아 멈췄습니다\n'
        sys.stdout.write(f'\n=== {name} ===\n{out}')
    else:
        try:
            code = subprocess.run(cmd, cwd=ROOT, timeout=LIMIT).returncode
        except subprocess.TimeoutExpired:
            code = 1
            print(f'{LIMIT}초 안에 끝나지 않아 멈췄습니다', flush=True)
    took = time.time() - started
    if times is not None and code == 0:
        times[name] = round(took)
    print(f'--- {name}: {"통과" if code == 0 else "실패"} ({took:.0f}초)', flush=True)
    return code == 0


if __name__ == '__main__':
    sys.exit(main())
