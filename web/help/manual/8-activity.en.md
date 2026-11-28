# Activity

> The documents you created and edited and what you asked Claude to do, gathered by date. Lectern keeps no log of its own; it builds this each time from file dates and Claude Code's records.

Afterwards it is easy to forget which documents you made and what you asked Claude to do. Activity needs nothing written down in advance — from the day you first open it, earlier days show too.

## Where to open it

| Where | Scope |
|---|---|
| **Activity** in the tab bar | This project |
| Right-click a project tab, **Activity** | That project |
| **Activity** in the toolbar · **Alt+W** | All projects opened in Lectern — open tabs and recently opened folders |
| Find a command (**Ctrl+Shift+P**) **Activity — this project** · **Activity — all projects** | That scope |

Activity opens in one document tab. If it is already open, Lectern goes to that tab. Switch the scope with **This project** · **All projects** at the top.

## Period

| Button | Period |
|---|---|
| **Today** · **yesterday** | That one day |
| **This week** | From Monday of this week to today — the period it opens with |
| **Last week** | Monday to Sunday of last week |
| **This month** | From the 1st to today |
| **Pick a day…** | One day picked in the calendar |

The newest day is at the top. The contents panel on the right shows the days — click one to go to it.

## What a day shows

| Part | What |
|---|---|
| Claude session | One box for each Claude Code session started that day in the project (or its subfolders) |
| Session title | The name a person gave it (`/rename`) first, otherwise the title Claude Code gave it, otherwise the first prompt |
| Time · subfolder | From the first prompt that day to the last write. If it was started in a subfolder, that folder's name |
| **n prompts** | Click to show that day's prompts with their times — close with **Hide prompts** |
| Files under a session | Files that session wrote that day — **Created** · **Edited**. Files deleted or moved later are **Gone now** |
| **Other changed files** | Files that changed that day without the session writing them — written by a person or another program |
| Marks on other changed files | **Created** · **Brought in** (a copied file — created later than it was last edited) · **Edited** |
| Files that are not documents | Images · data · code are folded as **n other files** — click to show them |
| Next to a document name | The document's title |
| **Prompts only** | A session whose conversation Claude Code deleted — the prompts show; the title and written files are unknown |

With all projects, each day is split under project names.

## What you can do

| To do | How |
|---|---|
| Open a file | Click the file name — middle button · Ctrl+click opens a new document tab. A file of a closed project opens that project as a tab first |
| Come back to Activity | **Alt+←** |
| Filter | Type document names · titles · prompt text in the box at the top — only entries with every word. A prompt match is shown and marked |
| Continue a conversation | **Resume** on a session — puts `claude --resume <session>` into the most recently used terminal (Enter is not pressed) |
| Keep a log | **Copy as Markdown** — the visible record as a list of days · sessions · prompts · files |
| Draft a work log · weekly report | **Ask Claude Code to summarize** — puts a request to summarize and the visible record (files with full paths) into the terminal (Enter is not pressed). Claude does the writing |
| Read again | **F5** |

**Resume** is only on sessions started at the top of the current tab's project — the terminal opens in that folder. It shows only when the AI tool in settings is Claude Code.

## What it reads and what it does not

| Reads | From |
|---|---|
| File names · created times · edited times | Projects opened in Lectern — even when the tab is closed. Hidden items · links · excluded folders are left out as in the tree |
| Document titles | Title memory only — documents are not opened |
| Claude session titles · typed prompts · paths of files Claude wrote | Conversation files in `~/.claude/projects/<folder>/` — only sessions started in that project or its subfolders |
| Prompts of sessions whose conversation was deleted | `~/.claude/history.jsonl` |

| Does not read | |
|---|---|
| Claude's answers · tool results · pasted contents | Dropped as soon as they are read, even though the records hold them |
| Sessions started in other folders | Not shown |
| Keystrokes · terminal output | Not read |

Activity writes nothing — no log file, and no change to the project's files.

## Setting

**Use Claude records in Activity** under **AI tool** in the settings window — on by default. When off, Claude records are not read and only file dates show.

## Limits

| Limit | Why |
|---|---|
| A file shows only on the day it was last edited | A file keeps only its last edited time. What Claude edited shows under its session on each day |
| Deleted files show only if Claude wrote them | A deleted file leaves no date — those Claude wrote show as **Gone now** |
| Days older than about a month show prompts only | Claude Code deletes conversations after about 30 days — the prompt history lasts longer |
| Codex · Antigravity · OpenCode sessions | Not read yet — file dates only |
| Inside the Lectern program folder (examples) | Not shown |
| Slow drives | Skipped instead of waiting more than 8 seconds — press **F5** to read again |
| Projects with very many files | Up to the latest 3,000 |

## Work management was removed

The work management of 0.113 and earlier (WORK.md · work board · events · alerts) was removed. Existing WORK.md files stay as ordinary documents, and their `- [ ]` items gather in the sidebar under **Tasks** › **To-dos**.
