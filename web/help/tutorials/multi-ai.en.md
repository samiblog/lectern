---
title: Several AIs at once
minutes: 12
group: ai
requests: 2
manual: 7.1
start: tutorial/together-1.md
files: [tutorial/together-1.md, tutorial/together-2.md]
---

# Several AIs at once

Open two terminals with an AI tool in each and hand them different documents at the same time. All terminals shows which is still working.

## Two terminals

- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool (`claude` and so on) — if it is already running, this step passes at once
  <!-- check: busy -->
  <!-- show: #lec-btn-term -->
- [ ] Open a second terminal with **+** in the terminal header and start the AI tool there too
  <!-- check: terminals 2 -->
  <!-- check: busy 2 -->
  <!-- show: #lec-term-new -->
  <!-- hint: Two started in the same folder do not know each other's conversation. Do not hand the same file to both -->

## Different jobs

- [ ] In this document (together-1) click the table and press **Shift+1** — the table's place goes into terminal 1. Then type `Add one sentence starting with 'Summary:' under this table.` and press **Enter**
  <!-- check: paste-to 1 -->
  <!-- hint: Shift+number puts it into the terminal with that number. Do not wait; go straight on to the next step -->
- [ ] Open **together-2.md** in the tree, click its table and press **Shift+2** — it goes into terminal 2. Type the same request and press **Enter**
  <!-- check: open tutorial/together-2.md -->
  <!-- check: paste-to 2 -->

## On one screen

- [ ] Press **All terminals** in the toolbar (**Ctrl+Shift+\`**) — each open project gets a cell with its terminal, and the cell header says 'Running' or 'Idle'
  <!-- check: dom #lec-gather -->
  <!-- show: #lec-btn-gather -->
  <!-- hint: For a project with several terminals, the numbers (1 2) in the cell header choose which one shows. Double-click a cell header to enlarge just that cell -->
- [ ] Wait for both AIs to finish — once 'Summary:' is in both documents, this step passes
  <!-- check: contains tutorial/together-1.md Summary: -->
  <!-- check: contains tutorial/together-2.md Summary: -->
- [ ] Click the project tab to come back to the documents, follow both with **F7**, read them and press **Done**
