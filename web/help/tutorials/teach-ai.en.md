---
title: Teach the AI about Lectern
minutes: 8
group: ai
requests: 1
manual: 7.6
start: CLAUDE.en.md
---

# Teach the AI about Lectern

For an AI tool to write documents that look right in Lectern, put the document rules, writing style and skills in place first. See what is in place, read this folder's instruction file, and ask whether the AI really knows.

## What is in place

- [ ] Open settings with **Ctrl+,** and click **AI tool** on the left — the **At a glance** table shows the state of the four things you put in place
  <!-- check: dom #lec-aiov -->
  <!-- show: #lec-btn-settings -->
  <!-- hint: Each is **Up to date**, **To update** (an older version or different) or missing. This course puts nothing in place -->
- [ ] Click **Document rules** in the At a glance table — it goes to that block, which shows where to put it (all folders · this folder) and which files change
  <!-- check: click #lec-aiov .ai-go -->
  <!-- hint: To put one in place, hand the block's request to the AI tool and it shows and asks before writing. Lectern does not write these files -->
- [ ] Press **View settings source** at the bottom of the settings window — the files given to the AI tool, read-only, as they are. Look around and press **Esc**
  <!-- check: dom #lec-raw -->
  <!-- show: #lec-settings-raw -->

## This folder's instruction file

- [ ] Close settings and open **CLAUDE.en.md** — the English translation of this folder's CLAUDE.md, which the AI tool reads: this folder's readers and document rules
  <!-- check: open CLAUDE.en.md -->
  <!-- hint: Claude Code reads CLAUDE.md; Codex, Antigravity and OpenCode read the same from AGENTS.md -->
- [ ] Open the terminal (**Ctrl+\`**) and start your AI tool — if it is already running, this step passes at once
  <!-- check: busy -->

## Ask what it knows

- [ ] Press **Put request** — a request asking how it was told to write table captions and sources goes into the terminal. Read it and press **Enter** yourself
  <!-- put: Where and how were you told to write table captions and sources in this folder? Tell me which file you read it in. Do not change any files. -->
  <!-- check: paste captions\sand\ssources -->
- [ ] Compare the answer with the rule in CLAUDE.md (the caption right above the table as `Table 1. Title`, the source one blank line below as `Source:`) and press **Done** — if it thinks otherwise, it is time to put **Document rules** in place under **AI tool** in settings
