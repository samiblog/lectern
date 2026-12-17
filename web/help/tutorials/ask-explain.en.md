---
title: Questions and explanations
minutes: 10
group: ai
requests: 1
manual: 3.10
start: tutorial/ask-practice.md
files: [tutorial/ask-practice.md, 풀이.md]
---

# Questions and explanations

Mark words you do not know as questions, ask the AI tool for plain explanations, and when you understand, remove the marks and record that you checked the document.

## Setup

- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool (`claude` and so on) — if it is already running, this step passes at once
  <!-- check: busy -->

## Mark questions

- [ ] Double-click `backwardation` in 'Market note' and press **?** — a dotted underline and ? appear on the word
  <!-- check: contains tutorial/ask-practice.md <mark class="ask"> -->
  <!-- hint: **?** is Shift+/. Right-click **Mark as question** does the same -->
- [ ] Mark one more word (say `premium`) — the status bar shows **Questions 2**
  <!-- check: asks >= 2 -->
  <!-- show: #lec-st-ask -->

## Get explanations

- [ ] Press **Questions 2** in the status bar and choose **Send this document's questions to …** — when the request is in the terminal, press **Enter**
  <!-- check: paste explanation guide -->
  <!-- show: #lec-st-ask -->
- [ ] The AI writes explanations into the explanations file at the top of the project — explained questions turn from ? to ✓
  <!-- check: changed 풀이.md -->
- [ ] Choose **Open the explanations file** from the questions menu in the status bar and read them
  <!-- check: open 풀이.md -->

## When you have read them

- [ ] Press **Alt+←** to come back and choose **Remove explained questions…** — only the marks go, the text stays
  <!-- check: lacks tutorial/ask-practice.md class="ask" -->
- [ ] Press **Not checked** in the status bar and choose **Mark as checked** — a record that you read and understood it
  <!-- check: text #lec-st-checked Checked -->
  <!-- show: #lec-st-checked -->
