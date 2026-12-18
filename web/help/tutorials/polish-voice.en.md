---
title: Polish and your voice
minutes: 12
group: ai
requests: 2
manual: 7.4
guide: 14
start: tutorial/polish-practice.md
files: [tutorial/polish-practice.md]
---

# Polish and your voice

For text you wrote, the AI first lists mistakes and hard-to-read places in a table, and changes only what you pick. What to keep and which habits to drop in your writing goes into a voice note.

## Setup

- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool (`claude` and so on) — if it is already running, this step passes at once
  <!-- check: busy -->

## Polish check

- [ ] On the tab bar press **AI requests** → **Ask for a polish check** — a request to read the polish check guide and check this text goes into the terminal. Press **Enter**
  <!-- check: paste polish\scheck\sguide -->
  <!-- show: #lec-btn-ai -->
  <!-- hint: The same item is in the right-click menu of the document margin. Pick a few lines and right-click for **Ask for a polish check of this range** -->
- [ ] When the AI shows what to fix in a table, read it and answer with the numbers to fix, like `fix only 1 and 3` — only those change
  <!-- check: changed tutorial/polish-practice.md -->
  <!-- hint: The table splits mistakes (spelling, spacing) from hard-to-read places (long sentences, repeated words). You can also say fix them all -->
- [ ] Follow the changes with **F7**, read them and press **Done**

## Your voice

- [ ] **AI requests** again → **Send as a style sample** — a request to make a voice note from this text as a sample goes in. Do not press **Enter** yet
  <!-- check: paste voice\snote\sguide -->
  <!-- show: #lec-btn-ai -->
- [ ] Then type `Do not save the note in my personal folder; write it to tutorial/voice-draft.md instead.` and press **Enter** — for practice, the note stays in the practice folder
  <!-- check: changed tutorial/voice-draft.md -->
  <!-- hint: For real use, save it as the guide says, in your personal folder's note (for Claude Code `~/.claude/rules/내-문체.md`), so every conversation reads it. If the AI shows what it found before saving, answer 'write it as is' -->
- [ ] Open **voice-draft.md** — it is split into what to keep, what to refer to and what not to copy. Read it and press **Done**
  <!-- open: tutorial/voice-draft.md -->
