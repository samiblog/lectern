---
title: Fix what you pick
minutes: 10
group: ai
requests: 2
manual: 7.2
start: tutorial/pick-practice.md
files: [tutorial/pick-practice.md]
---

# Fix what you pick

Pick several lines or one table row, hand that place to the AI tool, and follow what it changed in Lectern.

## Setup

- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool (`claude` and so on) — if it is already running, this step passes at once
  <!-- check: busy -->
  <!-- show: #lec-btn-term -->

## Hand over several lines

- [ ] Click the first line of the 'Quotes received' list and press **Shift+↓** three times — four lines become picked lines. Then press **Shift+→** — their place, like `@…/pick-practice.md lines 7-10`, goes into the terminal
  <!-- check: paste pick-practice\.md lines \d+-\d+ -->
  <!-- hint: Shift+click or Shift+drag picks lines too. **Send to …** in the right-click menu of the picked lines does the same -->
- [ ] Then type `Shorten these four lines into one sentence. Keep the numbers.` and press **Enter** — when the AI edits, the document changes at once
  <!-- check: changed tutorial/pick-practice.md -->
- [ ] Click the document text once and press **F7** — it goes to what the AI changed and marks the changed lines for a moment. **Shift+F7** goes back
  <!-- check: key F7 -->
  <!-- hint: **Changed** on the tab bar also goes through other documents changed outside Lectern. If you do not like the change, ask in the terminal: "undo what you just changed" -->

## One table row

- [ ] Click row 'C' of the table and press **Shift+→** — just that row's place, like `@…/pick-practice.md line 20`, goes in
  <!-- check: paste pick-practice\.md line \d+ -->
- [ ] Then type `Check whether this row's total equals the quote plus freight, and fix it if it is wrong.` and press **Enter**
  <!-- check: contains tutorial/pick-practice.md 11,210 -->
  <!-- hint: 11,120 + 90 = 11,210. If the AI says nothing was wrong, ask it to check row 'C' again -->
- [ ] Find the changed row with **F7**, read it and press **Done**
