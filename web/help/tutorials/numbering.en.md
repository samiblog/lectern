---
title: Numbers and references
minutes: 8
group: basic
manual: 4.6
start: tutorial/numbering-practice.md
files: [tutorial/numbering-practice.md]
---

# Numbers and references

Insert a table and undo it, and the caption numbers and the links that point to them change together. Cross-references and contents go in from the Insert window too.

## Numbers follow

- [ ] Click the first paragraph of 'Stocks', press **/**, pick `table` and size `2x3` — the new table becomes Table 1, the old Tables 1 and 2 become 2 and 3, and the links in the text change with them. Close the caption editor with **Esc**
  <!-- check: contains tutorial/numbering-practice.md \[Table 3\]\(#table-3\) -->
  <!-- hint: Numbers change only in documents numbered in order — numbers people set by hand, like `Table 2-1`, are left alone -->
- [ ] Click the **Table 3** link in the first paragraph — it goes to the price table
  <!-- check: click #lec-view a[href^="#"] -->
- [ ] Press **Ctrl+Z** — the new table goes away and the numbers and links are back as they were
  <!-- check: lacks tutorial/numbering-practice.md Table 3\. -->
  <!-- hint: Inserting, moving or deleting and the renumbering that follows are one save, so one **Ctrl+Z** undoes them -->

## Cross-references and contents

- [ ] Click the paragraph under 'Open items', press **/**, type `cross` and choose **Cross-reference** → **Figure 1** — a `[Figure 1](#figure-1)` link goes in
  <!-- check: contains tutorial/numbering-practice.md \[Figure 1\]\(#figure-1\) -->
  <!-- hint: Pick a caption or a section in the cross-reference window. When the numbers change, this link changes with them -->
- [ ] Click the summary paragraph at the top, press **/**, type `contents` and choose **Contents** — a `[TOC]` line goes in and the section list is drawn on screen
  <!-- check: contains tutorial/numbering-practice.md \[TOC\] -->
  <!-- hint: **List of tables** and **List of figures** are in the same group -->
