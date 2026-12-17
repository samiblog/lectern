---
title: Check with AI
minutes: 8
group: ai
requests: 1
manual: 4.9
start: tutorial/check-practice.md
files: [tutorial/check-practice.md]
---

# Check with AI

When the status bar check finds broken structure, fix one yourself and hand the whole list to the AI tool.

## Setup

- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool (`claude` and so on) — if it is already running, this step passes at once
  <!-- check: busy -->

## See the check

- [ ] Press **Check N** in the status bar — each problem with its line number and a one-line explanation
  <!-- check: click #lec-st-lint -->
  <!-- show: #lec-st-lint -->
- [ ] Find the **callout type typo** (`NOTES`) — press **Fix** at the right of the item, or go to the line and fix `NOTES` to `NOTE` with **F2**
  <!-- check: lacks tutorial/check-practice.md \[!NOTES\] -->
  <!-- hint: Items Lectern can fix for sure have **Fix** on the right. Ctrl+Z once brings it back -->

## Hand over the list

- [ ] Press **Check** again and choose **Paste the list into the terminal** at the bottom — when the request is in, press **Enter**
  <!-- check: paste check-practice\.md -->
- [ ] When the AI fixes the file the check runs again and disappears from the status bar
  <!-- check: changed tutorial/check-practice.md -->
  <!-- check: open tutorial/check-practice.md -->
  <!-- check: lint <= 0 -->
  <!-- hint: If some remain, paste the list again. The AI also fixes what Lectern does not, such as table cell counts -->
- [ ] Follow the AI's changes with **F7** (next change), then press **Done**
