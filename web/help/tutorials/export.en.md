---
title: Export
minutes: 10
group: basic
manual: 6
guide: [12, 13]
start: reports/3분기-구리-구매-전략.md
---

# Export

Send the same Lectern document as a PDF, one html file or Word, whichever suits the reader. The source is always the one Lectern document; exports are made fresh each time.

## html

- [ ] Press **Export** on the tab bar — the ways to print and save as PDF, html and Word show as a menu
  <!-- check: click #lec-btn-export -->
  <!-- show: #lec-btn-export -->
- [ ] Choose **Save as html…** — the Export window opens with a preview on the right
  <!-- check: dom #lec-print -->
  <!-- hint: **Format** at the top left switches between PDF and print, one html file and Word. **Layout** offers 18 page layouts -->
- [ ] Press **Save as html…** at the bottom of the window and choose where to save — inside the practice folder, such as `tutorial`, is good
  <!-- check: event exported-html -->
  <!-- show: #lec-print-html -->
  <!-- hint: The current screen style, with figures, charts and math inside one file. The reader opens it in a browser. Closing the save dialog writes nothing -->

## PDF and Word

- [ ] **Export** again → **Save as PDF…** — look at the A4 report preview and save with **Save as PDF…** at the bottom of the window
  <!-- check: event exported-pdf -->
  <!-- show: #lec-btn-export -->
  <!-- hint: Change the font, margins or page header and the preview follows. In remote mode (a browser) the menu says **Print / Save as PDF…** and the browser's print window opens — then **Skip** this step -->
- [ ] **Export** again → **Save as Word…** — it makes a docx people can edit; save with **Save as Word…** at the bottom of the window
  <!-- check: event exported-docx -->
  <!-- hint: Put your organization's Word template (.dotx · .docx) in the template folder and it shows at the bottom of the **Word template** list. Word does not need to be installed -->
- [ ] Open what you saved — PDFs open in Lectern too, html and Word by double-clicking them in Explorer. Look them over and press **Done**
