# Getting started

> From opening Lectern for the first time to opening a folder, reading and fixing documents, and handing work to AI tools — your first 30 minutes.

## The first 30 minutes

```mermaid
flowchart LR
  A["Open a folder<br>Ctrl+O"] --> B["Read documents<br>click · ↑↓"]
  B --> C["Fix a line<br>F2 · Enter"]
  C --> D["Hand to an AI tool<br>Ctrl+` · Shift+→"]
  D --> E["See the changes<br>F7"]
  E --> F["Export<br>PDF · Word"]
```

| Step | What to do | Keys | More |
|---|---|---|---|
| 1 | Open your work folder | **Ctrl+O** | [Project tabs](2.2-project-tabs.en.md) |
| 2 | Click a document in the sidebar and read it | **↑**·**↓** (current line) | [Current line and picking](3.1-current-line-and-picking.en.md) |
| 3 | Fix a line right where it is | **F2** or **Enter**, and **Enter** to save | [Choosing how to edit](4.1-choosing-how-to-edit.en.md) |
| 4 | Open the terminal and start an AI tool (Claude Code and others) | **Ctrl+\`** | [Terminal](7.1-terminal.en.md) |
| 5 | Send the location to fix to the AI tool | **Shift+→** | [Sending and requests](7.2-sending-and-requests.en.md) |
| 6 | Go through the places the AI tool changed | **F7** · **Shift+F7** | [Find and search](3.2-find-and-search.en.md) |
| 7 | Export to PDF or Word | **Print** in the tab bar | [Export](6-export.en.md) |

## Opening a folder

| Method | Where | Result |
|---|---|---|
| **Ctrl+O** · **+** in the tab bar | In Lectern | The chosen folder opens as a new project tab. If it is already open, Lectern goes to its tab |
| **∨** next to **+** | Tab bar | Recently used projects · Open samples |
| Right-click a folder, **Open with Lectern** | Windows Explorer | If Lectern is running, a new tab in that window |
| Start again | — | The tabs you left open, each at the document and position you were reading |

## The screen

| Area | What | More |
|---|---|---|
| Toolbar (top) | Sidebar · back, forward · Quick open · text size · document width · line numbers · style · section focus · settings · keyboard shortcuts · Activity · All terminals | [Toolbar](2.1-toolbar.en.md) |
| Tab bar | One tab per open project · at the right end, twelve icon buttons — Overview · Elements · Changed · Activity, Insert · Edit · Contents · Style · Export, AI requests · Notes · Terminal (hover to see the name) | [Project tabs](2.2-project-tabs.en.md) |
| Document tab row | Just above the text — the documents open in this project | [Document tabs](2.3-document-tabs.en.md) |
| Sidebar (left) | Files · Recent · Search · Research | [Sidebar](2.4-sidebar.en.md) |
| Main area (center) | Documents · folder overviews · code | [Reading](3-reading.en.md) |
| Contents (right) | The current document's headings and elements. When you open the terminal, the terminal takes this place | [Contents](2.5-contents.en.md) |
| Status bar (bottom) | Document path · modified time · changes · change watching | [Status bar](2.6-status-bar.en.md) |

## Where to learn

| What | How to open | When |
|---|---|---|
| User guide (this document) | **F1** — in its own window | To look up how a feature works |
| Keyboard shortcuts | **Ctrl+/** · **?** in the toolbar | To see just the keys quickly |
| Find a command | **Ctrl+Shift+P** | To type a name, find a feature and run it right away — its shortcut shows beside it |
| Lectern documents | [Lectern documents](1.2-lectern-documents.en.md) in this guide | The document format at the core of Lectern — to see how each mark looks in Lectern and in other apps |
| Example guide | **Shift+F1** — in its own window | To follow along with a real project |
| Tutorials | **Tutorials** on the start screen · the tab bar's **∨** | To learn by doing one task at a time in a practice folder — Lectern notices what you did |
| Tips | Automatically at startup · **Show tips** in Find a command | To pick up features one at a time — the next tip each start |

## Tips at startup

A moment after Lectern starts, one tip appears at the bottom right of the document area. Each start shows the next tip; the first one is the tutorials.

| Button | What it does |
|---|---|
| **See in the manual** | Opens the manual page about that tip |
| **Tutorials** | Opens the course for that feature (tips with a course only) |
| **Next tip** | Shows the next tip — the next start continues after it |
| **Show a tip at startup** | Turn it off and no tip appears from then on. Turn it back on in Settings › General |
| **×** · **Esc** | Close |

- No tip appears while a tutorial task card is open, or in a separate window.
- With tips off, **Show tips — one at a time** in Find a command (**Ctrl+Shift+P**) still shows them.

<!-- 하위 문서 -->
