# Equion

> Install equion (a program for estimating equations and solving systems of equations) and register it with Lectern, and an Equion tab appears in the sidebar. You work in the Equion view with forms, and the AI tool in the terminal works with the command line, on the same `.equion` file. From 8.1 on, this chapter is the manual that the installed equion supplies.

One `.equion` file holds the data, equations, models, results and history together. equion does the computing and writes the file; Lectern draws the results it gets back the same way as the document body — tables and charts follow the diagram style and colour scheme you chose.

## Pages in this chapter

The pages from 8.1 on come from the **installed equion**, not from Lectern. When you update equion, this chapter changes to that version's features and screens, and Lectern needs no reinstall. Without equion, or without the registration, only this first page shows.

<!-- Equion 쪽 -->

| Group | What |
|---|---|
| In Lectern | Using the Equion tab and view — new file · data · estimating and diagnostics · models and solving · analysis · memos and history · working with Claude · reports · when something goes wrong. Each page ends with 'the same in the terminal' |
| Follow-alongs | From start to finish with the example data 'virtual country' — a quarterly model · monthly prices and unemployment · an annual long-run forecast · a conversation with Claude. Each step gives where to click and the matching command |
| Manual | equion's command-line manual — every command and option |

Links in these pages open the page in this window; documents not installed with equion (installation, command-line reference and so on) open the same version on GitHub in your default browser. The Equion pages are in Korean (also on the English screen).

## Installing and registering

| To do | How |
|---|---|
| Install equion | Run equion's Windows setup file (samiblog.cloud/equion — Download). Lectern does not install equion |
| Register with Lectern | The setup file's **Register with Lectern** box (on by default). If you installed it another way, type `equion lectern install` in the terminal — it writes one registration file in the settings folder |
| Check | Restart Lectern — **Equion** appears at the end of the sidebar tabs. `equion lectern status` shows the registration |
| Remove the registration | `equion lectern uninstall` — the tab goes away. Uninstalling an equion installed with its setup file removes the registration too |

- The install order does not matter. If you installed equion afterwards, restart Lectern once (in remote mode, restart the remote-mode task too).
- If the registration file is wrong or equion was removed, the tab still shows, with the reason and the command that fixes it.
- Updating equion needs no new registration — the setup file installs in the same place and rewrites the registration.

## Matching versions

equion decides what the screens show (the start view · form fields · previews · notices · request texts) and Lectern only draws them. So updating equion alone usually brings its new features and screens.

| Lectern | equion | What you get |
|---|---|---|
| 0.135 or later | 0.11.1 or later | Every page of this chapter · **Equion skill** in the AI tools settings |
| 0.135 or later | 0.10.1 – 0.11.0 | Only the follow-alongs and the manual in this chapter (no 'In Lectern' pages) |
| 0.134 or later | 0.11 or later | New files are made with cards · a file picker · a preview |
| 0.131 – 0.133 | Any | The older screens — a new file asks for path · title · data at once |
| Any | 0.10.0 | No manual — update equion |

## Telling AI tools about equion

To let the AI tool in the terminal work with equion, sync the **Equion skill** under **Settings › AI tools** › 'Tell {AI tool} about Lectern' (it is part of Sync all). The skill comes from the installed equion, so when an update changes it, its row turns **different** and a notice appears. See [Teaching your AI about Lectern](7.6-teaching-ai-about-lectern.en.md).

**Ask Claude** in the Equion view starts its request by having the AI read `equion guide` (the guide of the installed version), so it works without the skill too.

## What Lectern does and does not do

| Case | What Lectern does |
|---|---|
| The AI tool in the terminal changes the file | Rereads the Equion list and view — the overview or object you were looking at shows the new content; a run result stays and you are told |
| The file changes while you fill a form | Running does nothing and tells you — run again after **Reload** |
| A computation takes long | **Stop** in the form — the file is never left half written |
| Remote mode | The Equion tab exists only when `remote_terminal` is `true` in the remote settings — on and off together with the terminal. The equion on the home PC does the computing. [Using it remotely](11.5-remote-use.en.md) |
| A view-only project (the examples) | No running or creating — copy the folder and open the copy |
| Files other than `.equion`, paths outside the project or hidden | Not opened |

The only file Lectern changes from the Equion view is the `.equion` file you pressed **Run** · **Create** on — [When files change](11.2-when-files-change.en.md).
