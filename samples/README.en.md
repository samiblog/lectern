# Lectern samples — start here

An example project for looking around Lectern. Think of it as a **copper market research automation** project done together with Claude Code: code (`src/`), data (`data/`), research documents (`research/`), plans (`plans/`) and reports (`reports/`). The `guide/` folder explains how to use Lectern (in Korean).

> [!TIP]
> Click a document in the tree on the left to read it here. Click an entry in the contents on the right to jump to that section. **F1** opens the user guide (in English when the language is English), **Ctrl+/** the keyboard shortcuts, and **Shift+F1** brings you back to these samples from anywhere. Chapters of the user guide link to the matching sample documents.

## What to try

1. Click the `plans` folder name — the folder overview lists each document with its title, summary and modified time.
2. Press **Ctrl+P**, type `동향` and press Enter — quick open by name, title or path.
3. Open [the research document](research/구리-시장-동향.md): tables with right-aligned numbers, a figure, callouts, a footnote and a chart that reads `data/월별-가격.csv`. The dotted underlines are **questions** marked while reading — click 'Questions 2 · explained 1' in the status bar; [풀이.md](풀이.md) holds the explanation (in Korean).
4. In the sidebar, click the **Code** header to open that group (only one group is open at a time — click **Documents** to go back), open `src` and click `report.py` — line numbers, language colors, and functions in the contents.
5. Right-click a table and choose **Copy location** — in your own project, paste it into Claude Code in the terminal (**Ctrl+\`** — the key left of 1).
6. Edit mode (**Ctrl+E**, then **Ctrl+S** to save and **Esc** to close) works in your own projects and in a copy of this folder — the samples themselves are view-only (see the note below).
7. Look at the chart guide [guide/07-차트.md](guide/07-차트.md) — Vega-Lite, ECharts, Plotly and Graphviz code blocks.
8. Line editing [guide/08-한-줄-편집.md](guide/08-한-줄-편집.md) — fix lines in place and save at once: pick lines with **Shift+↑ ↓**, move and delete them, insert elements with **/** and change them with **.**, keep writing past the last line, and select words to make them bold or highlighted (**B**, **M**)
9. Lectern slides: start with the guide [guide/09-Lectern-슬라이드.md](guide/09-Lectern-슬라이드.md), a detailed Lectern document that is not slides (in Korean) — skeleton, cells, layouts, text size, directives, editing, checking, presenting and converting to pptx — then the samples [slides/README.en.md](slides/README.en.md): basics, model decks by situation and complex layouts
10. vi keys [guide/10-vi-키.md](guide/10-vi-키.md) (in Korean) — optional: vi keys for reading (j·k·V·dd·yy·p·o·i·u) and the vi mode of the full editor (:w·:q)
11. Activity [guide/11-한-일.md](guide/11-한-일.md) (in Korean) — the documents you created and edited and what you asked Claude, by date (Alt+W): finding when you made a document, resuming a conversation, drafting a log or weekly report
    - Research map example [research/리서치-3분기-구리-구매.md](research/리서치-3분기-구리-구매.md) (in Korean) — one question as a map: see links and gaps in the bar above it, put requests for Claude into the terminal by stage, see it at a glance with **Mind map** on the bar; open the data and the status bar's 'Research n' takes you back to the map, and clipped pieces become that research's evidence (sidebar Research tab — start new research there too)
12. Reports and PDF [guide/12-보고서와-PDF.md](guide/12-보고서와-PDF.md) (in Korean) — example requests for the writing style, and a [sample report](reports/3분기-구리-구매-전략.md) written by Claude to save as PDF
13. Exporting — html, page layouts and Word [guide/13-내보내기-html-틀-Word.md](guide/13-내보내기-html-틀-Word.md) (in Korean) — the same text in 18 page layouts (research report, government report, equity research…), as one html file, or as Word with your company template; three [sample documents](guide/내보내기-예제/연구보고서.md) to try
14. Report writing [guide/14-보고서-글쓰기.md](guide/14-보고서-글쓰기.md) (in Korean) — writing to the kind of document without developer habits: four writing styles (Research writing, Business report, Academic writing, Plain explanation) chosen with samples, and bullet-point and narrative samples; a polish check of your own writing on a [practice report](guide/글쓰기-예제/연습-구매-계획-검토.md); a style note from your own writing
15. Keyboard shortcuts, step by step [guide/15-단축키-따라-하기.md](guide/15-단축키-따라-하기.md) (in Korean) — opening, reading, picking, copying, sending to Claude, line editing, line structure and formatting from the keyboard, tried on a [practice document](guide/단축키-연습/연습-문서.md), with the twenty keys to learn first
16. Equion follow-alongs [guide/16-Equion-따라하기.md](guide/16-Equion-따라하기.md) (in Korean) — when equion is installed: build an equation model from start to finish with the example data 'virtual country' — a quarterly model, monthly prices and unemployment, an annual long-run forecast, a conversation with Claude. The follow-alongs themselves are in chapter 8 'Equion' of the manual (F1), supplied by the installed equion

## For AI (Claude Code)

[CLAUDE.en.md](CLAUDE.en.md) is the set of rules Claude Code follows when writing documents here (Korean: [CLAUDE.md](CLAUDE.md)). To give your own project the same rules, use **Teach Claude Code about Lectern** → **Copy request for Claude Code** in the settings (Ctrl+,) and paste it into Claude Code. Claude Code reads Lectern's writing guide and writes the rules where you chose — by default all folders (one personal rule file), or that project's CLAUDE.md with Only this folder.

> [!NOTE]
> These samples live inside Lectern's program folder, so they are **view-only** — this tab has no terminal, edit mode, new documents or renaming (so that no commands run and no files change next to the program files). To edit them or try Claude Code with them, copy this folder elsewhere (for example to Documents) and open the copy. All numbers are examples. To reopen them, use **∨** (recent folders) on the tab bar → **Open samples**, or **Open samples** on the start screen.
