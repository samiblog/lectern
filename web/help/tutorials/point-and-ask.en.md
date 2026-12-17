---
title: Point and ask
minutes: 10
group: ai
requests: 3
manual: 7.2
start: research/구리-시장-동향.md
files: [research/구리-시장-동향.md]
---

# Point and ask

Put the location of a table or paragraph into the terminal and write what to do with it. Put several places in a row, and use more than one terminal.

## Setup

- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool (`claude` and so on) — if it is already running, this step passes at once
  <!-- check: busy -->
  <!-- show: #lec-btn-term -->

## Put a location and keep typing

- [ ] Click the table in the first section and press **Shift+→** — its location, such as `@research/구리-시장-동향.md 12~17`, goes into the terminal
  <!-- check: paste ^@research/구리-시장-동향\.md \S -->
  <!-- hint: While words are selected Shift+→ extends the selection. Press **Esc** first -->
- [ ] Then type `If this table has no source line, add one below it.` and press **Enter** — the document changes when the AI edits it
  <!-- check: changed research/구리-시장-동향.md -->
- [ ] Put two places in a row — **Ctrl+Shift+→** on one paragraph, then again on another (focus stays in the document)
  <!-- check: pastes 2 -->
- [ ] Then type `Just tell me whether the numbers in these two places agree. Do not edit.` and press **Enter** — read the answer, then press **Done**

## From the menu

- [ ] Press **AI requests** in the tab bar and choose **Point to this document** — the document's location goes in
  <!-- check: paste ^@research/구리-시장-동향\.md\s*$ -->
  <!-- show: #lec-btn-ai -->
- [ ] Then type `Summarize this document in three lines. Do not edit the file.` and press **Enter** — read the answer, then press **Done**

## More than one terminal

- [ ] Press **+** in the terminal header to open a second terminal — keep the AI tool in 1 and use 2 for other work
  <!-- check: terminals 2 -->
  <!-- show: #lec-term-new -->
- [ ] Click a paragraph and press **Shift+2** — its location goes to terminal 2
  <!-- check: paste-to 2 -->
  <!-- hint: Shift+number puts it into that terminal. Shift+→ uses the most recent one -->
