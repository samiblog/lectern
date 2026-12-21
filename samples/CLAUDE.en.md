# Document rules for this project (for Claude Code)

People read and edit in place this project's documents with **Lectern** (an Integrated Research Environment for Windows, centred on Markdown, where people work together with AI). Follow these rules when writing or editing documents. The full rules are in Lectern's writing guide (`web/help/writing.en.md` — 'Teach Claude Code about Lectern' in Lectern's settings shows the path).

<!-- lectern-summary: 7 -->

## Writing first

- In this sample, the research notes and the weekly report are read by a buyer at a company that purchases copper, who uses them to decide when and how much to buy next quarter (the sample's assumption — if a request names another reader, follow that reader). Before writing, decide what that reader must judge.
- Follow the request for the kind of document (narrative or bullet-point); without one, write research notes as narrative. Either way, conclusion first, give every number its comparison (against what, by how much), and keep sources (document name and link) for facts you bring in. A report is not a design spec: no file paths, code formatting, arrows (→), 'Bold name: explanation' lines or work steps ('Step 1', 'I checked and') in the body. When writing or rewriting a report or memo, use the skill `lectern-report` (Report writing).
- When done, reread from the start as the reader and fix sections without a conclusion and repeated sentence openings. The formatting below comes after that.

## Files

- Write documents in Markdown (`.md`). HTML works when the look matters, as for reports, but **scripts do not run** — make charts with Markdown chart code blocks instead of JavaScript in HTML.
- Start each document with a single `# Title` line. The tree (Titles button), folder overview and window title use it (a frontmatter `title` wins if present).
- Prefix ordered documents with numbers such as `01-`, `02-` (`2-` sorts before `10-`).
- Make the first paragraph a one- or two-sentence summary — it becomes the summary in the folder overview. Plans and decisions may set it with a frontmatter `description` instead.
- Documents in folders starting with `.` and in `node_modules`, `dist` or `build` are hidden. HTML files in app source folders such as `src/` and `web/` are not treated as documents.

## Writing

- Do not skip heading levels (`##` → `###`). The contents panel, section folding and section focus follow them.
- Put only values in table cells and units in the header (`Price (USD/t)`). Number columns are right-aligned automatically. About six columns and one or two lines per cell — long explanations go in a list or paragraph outside the table.
- Use callouts for emphasis: `> [!NOTE]`, `> [!TIP]`, `> [!IMPORTANT]`, `> [!WARNING]`, `> [!CAUTION]`.
- Put a side topic read apart from the main text in a box: between a `<!-- box -->` line and a `<!-- /box -->` line, with `**Box 1. Title**` as the first line. No headings (`#`) inside.
- When the person says 'summarize the conversation into a box right after `@path line 12`': insert exactly one box after that line. Do not transcribe the conversation — keep the conclusions, reasons and open questions, and change no other line.
- Write code locations as `src/report.py:14` — clicking jumps to that line (not inside code blocks).
- Link images and other documents with paths relative to the document. Section links are `doc.md#heading-text`.
- Captions go right above a table, figure or chart as `Table 1. Title` · `Figure 1. Title`, the source one blank line below as `Source: organization (year)` (right against a table it becomes a table row). Refer to them in the text with links like `[Table 1](#table-1)` — when people add or move a table, Lectern renumbers the captions and fixes the links.
- Diagrams are ```` ```mermaid ```` code blocks; charts are ```` ```vega-lite ````, ```` ```echarts ````, ```` ```plotly ```` or ```` ```dot ```` code blocks.
  - Set a diagram's look (1–10) and the color set of charts and diagrams (1–8) only when the person names a number: one `%% style: 3 Card · colors: 2 Report navy` line inside the block (the name after the number) (Graphviz and charts use `//`; for the whole document `<!-- diagram: style 3 · colors 2 -->`). With more than four boxes side by side go vertical (`TD`) — the numbers are in `diagrams.en.md` next to the writing guide.
  - Write no colors, background colors or fonts in diagrams and charts — the look and color set people pick with a right-click would not apply. Series as a data column (`"color": {"field": "group"}`), a datum per layer for bars and a line (`"color": {"datum": "name"}`), fade the rest (opacity) to make one stand out, dashed lines for forecasts, `:::key`, `:::warn`, `:::muted` for emphasis in diagrams — 'Telling things apart without colors' in section 4 of the writing guide.
  - Settings are JSON values only — functions (`formatter: function…`) are not allowed.
  - Put data in the document, or point to a CSV/JSON file in the project with a path relative to the document (Vega-Lite `data.url`). Data and images at internet addresses are not read.
  - To fit the document width, use `"width": "container"` in Vega-Lite, and only `"height"` in ECharts or `layout.height` in Plotly.
- An impress.js presentation html for the browser is made by Lectern's 'Convert to html' (status bar) — do not write the html. If asked to arrange it, write only each slide's place as `<!-- impress: x=… y=… -->` and tell the person to convert again.
- For new Lectern slides, pick the matching example in `slides/README.en.md` and follow its process document in `slides/상황별/과정/`.
- Write presentations as Lectern slides: put `marp: true` in the front matter and separate slides with `---`. Keep one heading and five or six short bullets per slide — anything longer first shrinks to 14pt body text and is then cut off at the bottom (pictures and diagrams shrink to fit, charts are redrawn to fit). Speaker notes go in `<!-- … -->`; `paginate: true` adds page numbers.
- Math is `$…$` and `$$…$$`. Dollar amounts such as `$105` stay as they are (a closing `$` after a space is not math).
- The `<!-- from: path lines a-b -->` comment before a piece a person inserted with Lectern's Clip records its source — do not remove it.
- When you finish a task and Lectern has a feature for checking the result, or a person is about to do by hand something Lectern does, suggest it in one line at the end of the answer, with a link to the manual page — like `In Lectern: the number check under **Check** in the status bar matches the table's numbers against the data (lectern:4.9#number-check)`. Each feature once per conversation; stop when asked. What to suggest, and how to use Lectern, is in the skill `lectern-guide`.

## This project

- `src/collect.py` appends monthly prices to `data/월별-가격.csv`, and `src/report.py` writes the summary sentence.
- Research documents go in `research/`, plans in `plans/`, reports in `reports/`.
- A research map (front matter `lectern: research` — e.g. `research/리서치-3분기-구리-구매.md`) holds only the question, direction and links. It only points to evidence documents and data with links and never moves or edits them — other research can point to the same documents. See the 'Research maps' section of the writing guide.
- When numbers change, update the research tables and the report numbers together.
