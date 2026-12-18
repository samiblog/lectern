---
title: Line editing
minutes: 10
group: basic
manual: 4.2
guide: 08
start: tutorial/line-edit-practice.md
files: [tutorial/line-edit-practice.md]
---

# Line editing

Edit a line right where you read it, and add, move and delete lines. Every change is saved at once and Ctrl+Z brings it back.

## Edit in place

- [ ] Click the first line of 'A paragraph to edit' and press **F2** — the line becomes a text box
  <!-- check: dom #lec-view .lec-line-edit -->
  <!-- hint: Pressing **Enter** on the line opens the box too -->
- [ ] Add `(draft)` at the end and press **Enter** — it is saved to the file right away
  <!-- check: contains tutorial/line-edit-practice.md \(draft\) -->
  <!-- hint: Press **End** in the box to go to the end of the line -->
- [ ] Press **Ctrl+Z** to undo — the file is saved without `(draft)`
  <!-- check: lacks tutorial/line-edit-practice.md \(draft\) -->

## Working with lines

- [ ] On 'Stocks have fallen for three months.' press **Shift+Enter** — a new line opens below. Type `The outlook comes next week.` and press **Enter**
  <!-- check: contains tutorial/line-edit-practice.md The outlook comes next week -->
- [ ] Click `First task` in 'A list to reorder' and press **Alt+↑** twice — the first press shows a band, the second moves the line
  <!-- check: contains tutorial/line-edit-practice.md - First task\n- Third task -->
  <!-- hint: Keys that change the file take two presses so slips do nothing. While the band shows, repeated keys act at once -->
- [ ] Click `You can delete this line.` and press **Delete** twice — the line is gone
  <!-- check: lacks tutorial/line-edit-practice.md You can delete this line -->
- [ ] **Ctrl+Z** also undoes line changes one at a time — try it, then press **Done**

## Formatting

- [ ] Double-click `word` in 'A sentence to format' and press **B** — it turns bold
  <!-- check: contains tutorial/line-edit-practice.md \*\*word\*\* -->
  <!-- hint: With text selected the letter keys **B** · **I** · **M** act at once. **Ctrl+B** is for inside the text box -->
