---
title: Viewing data
minutes: 8
group: basic
manual: 3.6
start: research/구리-시장-동향.md
files: [tutorial/practice-report.pdf]
---

# Viewing data

See a CSV as a table you can filter, sort and count, and read and clip a PDF inside Lectern.

## CSV table

- [ ] Click the **Other files** header in the sidebar and open **월별-가격.csv** in the `data` folder — it shows as a table with a header row
  <!-- check: view code data/월별-가격.csv -->
  <!-- show: #lec-others-head -->
  <!-- hint: Links in documents and paths like `data/월별-가격.csv:5` open in Lectern too -->
- [ ] Type `>10000` in the box under the **가격** (price) header — only the months above ten thousand dollars stay
  <!-- check: text .csv-filter>th>input >\s*=?\s*\d -->
  <!-- hint: `!text` excludes and `10..20` is a range. **Clear filters** brings everything back -->
- [ ] Click the **가격** header — each click goes ascending → descending → original order
  <!-- check: click #lec-view .csv-head th[data-col] -->
- [ ] Turn on **Stats** above the table — count, sum, mean, min and max for the rows that remain
  <!-- check: dom #lec-view .csv-stats -->
  <!-- show: #lec-view .csv-stats-toggle -->
  <!-- hint: If it is already on, this step passes at once. Turning it off hides it in every CSV and Excel table -->

## PDF

- [ ] In the same **Other files** list, open **practice-report.pdf** in the `tutorial` folder — pages are drawn one by one and you can select the text
  <!-- check: open tutorial/practice-report.pdf -->
  <!-- hint: PDFs are in the 'Other files' list by default. To put them in 'Documents', right-click the **Documents** header and turn PDF on -->
- [ ] Press **Ctrl+F** and look for `stock` — it searches the PDF's text
  <!-- check: find stock -->
- [ ] Close the find bar with **Esc**, drag to select a sentence on the second page and press **Alt+C** — the text goes into the evidence box, with the page as its source
  <!-- check: clipped -->
  <!-- hint: Right-clicking the selection and choosing **Clip selected text** does the same -->
- [ ] Click the **Documents** header in the sidebar to go back
  <!-- check: group docs -->
  <!-- show: #lec-docs-head -->
