---
title: Document check
minutes: 8
group: basic
manual: 4.9
start: tutorial/doc-check-practice.md
files: [tutorial/doc-check-practice.md, tutorial/quarterly-stocks.csv]
---

# Document check

The check in the status bar finds broken structure and numbers that do not match their data. Press **Fix** where there is one and fix the rest on the line yourself.

## See the check

- [ ] Press **Check N** in the status bar — each problem with its line number and a one-line explanation
  <!-- check: click #lec-st-lint -->
  <!-- show: #lec-st-lint -->
  <!-- hint: Sections with something to check get a ● next to their heading in the contents on the right -->

## Press Fix

- [ ] In the **Broken structure** group, press **Fix** next to 'The --- right under the text shows as a heading, not a rule' — a blank line goes in and it becomes a rule
  <!-- check: lacks tutorial/doc-check-practice.md months\.\n--- -->
  <!-- hint: Only items Lectern can fix for sure have **Fix**. One **Ctrl+Z** brings it back -->
- [ ] Press **Check** again and **Fix** 'The bullet differs from the item above, so the list splits in two' — it uses the bullet of the item above
  <!-- check: lacks tutorial/doc-check-practice.md \n\*\s -->

## Fix it yourself

- [ ] In the **Report structure** group, pick 'Skips a heading level' to go to that line, open it with **F2** and press **Ctrl+Alt+3** — heading 4 becomes heading 3. Save with **Enter**
  <!-- check: lacks tutorial/doc-check-practice.md \n####\s -->
  <!-- hint: Picking an item in the list makes its line the current line -->
- [ ] Pick the item in the **Number check** group — the May value `205` is not in the CSV of the 'Source:' line. On that row press **F2** — the first cell opens. **Tab** to the next cell, change it to `250` and press **Enter**
  <!-- check: lacks tutorial/doc-check-practice.md \|\s*205\s*\| -->
  <!-- hint: When a 'Source:' line points to a csv or Excel file, Lectern checks that the table's numbers are in that data. It checks again when the data file changes -->
- [ ] With nothing left to check, **Check** disappears from the status bar
  <!-- check: lint <= 0 -->
  <!-- hint: If something is left, press **Check** to see what remains -->
