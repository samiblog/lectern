---
title: Insert
minutes: 12
group: basic
manual: 4.5
guide: 04
start: tutorial/insert-practice.md
files: [tutorial/insert-practice.md]
---

# Insert

Press **/** on the current line and the Insert window opens below it. Put in tables, callouts, footnotes, boxes and page breaks without remembering the markup.

## The Insert window

- [ ] Click the paragraph under 'Purchase plan' and press **/** — the Insert window opens below that line
  <!-- check: dom #lec-put -->
  <!-- show: #lec-btn-put -->
  <!-- hint: Same as **Insert** on the tab bar. Groups show as columns; move with **↑** **↓** **←** **→** -->
- [ ] Type `table` to filter, press **Enter**, then **Enter** on size `3x4` — a `Table 1. Title` caption goes above and a `Source:` line below. Change 'Title' in the caption to `Monthly volumes` and press **Enter**
  <!-- check: contains tutorial/insert-practice.md (^|\n)Table \d+\. -->
  <!-- hint: The size is columns x rows. After inserting, move between cells with **Tab** -->

## Callouts and footnotes

- [ ] Click the paragraph under 'Background', press **/**, type `important` and press **Enter** — `> [!IMPORTANT]` goes in and its content line opens. Write `Check freight before signing` and press **Enter**
  <!-- check: contains tutorial/insert-practice.md \[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\] -->
  <!-- hint: Typing filters by name — `call` shows all the callouts -->
- [ ] Click the paragraph under 'Background', open its editor with **F2**, and at the end of the sentence press **Ctrl+Alt+F** — a footnote mark goes in there and it asks for the text. Write `A sample outlook` and press **Enter**
  <!-- check: contains tutorial/insert-practice.md \[\^\d+\]: -->
  <!-- hint: Footnotes are numbered in order of appearance and their text gathers at the end of the document -->

## Dates, boxes and page breaks

- [ ] Open the paragraph under 'Open items' with **F2**, type ` due ` at the end and press **Ctrl+;** — a calendar opens with today picked. **Enter** puts it in as `YYYY-MM-DD`; **Enter** once more saves
  <!-- check: contains tutorial/insert-practice.md \d{4}-\d{2}-\d{2} -->
- [ ] Click the paragraph under 'Open items', press **/** and pick `box` — a box you read apart from the text goes in with a `Box 1.` title
  <!-- check: contains tutorial/insert-practice.md Box \d+\. -->
- [ ] In the same place press **/**, type `page` and choose **Page break** — a dotted line on screen, a new page in print and PDF
  <!-- check: contains tutorial/insert-practice.md page-break-after -->
  <!-- hint: The first column 'Recent' of the Insert window holds what you just inserted — **/** · **Enter** inserts the same again -->
