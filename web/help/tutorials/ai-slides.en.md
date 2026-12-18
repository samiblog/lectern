---
title: Slides with AI
minutes: 12
group: ai
requests: 2
manual: 5.1
start: research/구리-시장-동향.md
---

# Slides with AI

Have the AI tool turn a research document into Lectern slides, find the overflowing slide with the check, and hand back just that slide.

## Setup

- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool (`claude` and so on) — if it is already running, this step passes at once
  <!-- check: busy -->

## Turn it into slides

- [ ] Right-click **구리 시장 동향** (the copper market document) in the tree on the left and choose **Ask to make Lectern slides** — a request to leave the original and make a new file in the same folder goes in. Do not press **Enter** yet
  <!-- check: paste Make\sa\sLectern\sslide\sdeck -->
  <!-- show: #lec-tree -->
  <!-- hint: The request also passes the path of the Lectern slides writing guide — the columns, layouts and amount per slide are there -->
- [ ] Then type `Name the file research/copper-deck.md, about five slides.` and press **Enter** — wait for it to be made
  <!-- check: changed research/copper-deck.md -->
  <!-- hint: It can take a few minutes. If the AI tool asks whether it may create the file, allow it -->
- [ ] Open the new **copper-deck.md** in the tree — it shows one slide at a time in the document pane
  <!-- check: open research/copper-deck.md -->

## Hand back one slide

- [ ] If **Check** is in the status bar, press it to see the overflowing slide. If not, pick the slide with the most text — once you have picked, press **Done**
- [ ] Right-click that slide and choose **Polish this slide** — a request with that slide's line range goes in. Press **Enter**
  <!-- check: paste Polish\sthe\sslide -->
  <!-- hint: **Split into two slides**, **Points into a table or chart** and **Title as the conclusion** in the same menu also change only that slide -->
- [ ] When the AI edits the slide, Lectern draws it again at once
  <!-- check: changed research/copper-deck.md -->
- [ ] Present with **Shift+F5** and end with **Esc**
  <!-- check: dom #lec-present -->
