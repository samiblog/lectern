---
title: Ask how to use
minutes: 5
group: ai
requests: 1
manual: 7.8
start: README.en.md
---

# Ask how to use

Ask your AI tool about Lectern's features. It reads the manual, answers, and opens that page in Lectern.

## Setup

- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool (`claude` and so on) — if it is already running, this step passes at once
  <!-- check: busy -->

## Ask

- [ ] Press **AI requests** in the tab bar and choose **Ask how to use Lectern** at the top — a request with the current situation goes in
  <!-- check: paste question about using Lectern -->
  <!-- show: #lec-btn-ai -->
  <!-- hint: The terminal header menu and 'Ask the AI how to use Lectern' in the command palette (Ctrl+Shift+P) do the same -->
- [ ] Then type what you want to know, such as `If I move a table, does its number change?`, and press **Enter**
  <!-- check: key Enter -->
- [ ] The AI answers and opens that manual page. If no window opened, click the `lectern:` link at the end of the answer
  <!-- check: event manual-page|help-jump -->
  <!-- hint: Text like `lectern:4.6` in Lectern's terminal opens that manual page when clicked -->

## Hand it over

- [ ] If the answer ends with "Shall I do this?", say yes — it says what it will make and where before creating files. Read this, then press **Done**
- [ ] **Try this page with the AI** at the end of a manual page asks the AI to show that feature with an example — try it later, then press **Done**
