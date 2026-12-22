# Analysis

> Lectern Studio has two workspaces — the report space and the analysis space. F9 switches, Shift+F9 puts them side by side. In the analysis space you pick the series, equations and models kept in one workfile (`.equion`), then estimate and solve. The pages from 11.1 come from the bundled equion.

One workfile holds the data, equations, models, results, notes and history together. equion does the calculating and the writing; Studio draws the results the way it draws your report — tables and charts follow the document style and colour set you chose.

## The two spaces

| To | Do this |
|---|---|
| Switch between report and analysis | **F9**, or **Report** · **Analysis** at the left of the tab bar |
| See them side by side — report left, analysis right | **Shift+F9**, or the side-by-side button next to them. Press again for one side |
| Change the widths | Drag the border between them. Double-click for half and half |
| Move to the other side while side by side | **F9** — only the focus moves |

- Switching keeps your reading position in the report and the windows open in the analysis. Each project remembers the last space and windows and brings them back next time.
- Both spaces share the terminal. Opening a document (list, open document, search) returns to the report space.
- A narrow window switches instead of showing both. Separate windows have the report space only.

## What is where

| Place | What |
|---|---|
| Top line | **New workfile** · the action menus (data, estimate, model, analysis …) · the range and sample of the current file · **Manual** · **Ask Claude** |
| Left — workfile window | The workfiles of this project and the objects inside (series, groups, equations, models, scenarios, graphs, notes). **Ctrl+B** hides it |
| Middle — object windows | One window per object you open, lined up as tabs. Each has **view** buttons and **action** buttons, with the result below |
| Below — output log | One command line per step. Steps made from the menus and steps made by the AI tool in the terminal are both kept, with who did them |
| Bottom — command line | For typing short commands instead of using the menus. Press **/** to go there |

## Pick objects, then act

Pick first, then decide what to do. equion says what is possible, so the menu depends on what you picked.

| To | Do this |
|---|---|
| See an object | Double-click or **Enter** — a window opens. If it is open already, you go to it |
| See several together | **Ctrl+click** one by one or **Shift+click** for everything between, then double-click or **Enter** — one window for all (not a saved group; use Save as group in the context menu to keep it) |
| Act on the selection | The context menu — with two series: correlation, Granger causality, estimate an equation and so on. … after a name means a form opens |
| See it another way | The **view** buttons, or the number keys **1–9** on them |
| Find among many series | **Ctrl+F** — a name or a word from the description. It filters the objects of expanded files too |
| Move between windows | **Ctrl+Tab** · **Alt+1–9**; **Ctrl+W** closes |

When an equation or the data changes after estimating or solving, the result is marked **stale**. Nothing is recalculated behind your back — you decide.

## Command line and output log

Type something short like `ls CP c Y` and equion does what it means. New objects such as equations open in their own window; results that only show something go to a single 'result' window.

| Key | What it does |
|---|---|
| Enter | Runs the line. If equion cannot accept it, the text comes back with the reason above the line |
| Tab · → | Accepts the grey text — the rest of a command, series or equation name |
| ↑ · ↓ | Lines typed before. With the suggestions open, chooses in the list |
| Ctrl+Space | Opens the suggestions |
| Ctrl+R | History window — lines typed here and what was done to this file. Click to put one in the line, double-click to run it |
| F1 | Help for the command being typed |
| Esc | Closes the list; once more clears the line |

- While you type, the left above the line shows the form of the command and the part to type now, the right shows the command it will run. Lines that change the file are marked **Changes the file**.
- The command line is not a terminal. It takes equion commands only and writes to this file only. The last 50 lines per project are kept in the Studio settings.
- Lines in the output log can be reused from the context menu — put on the command line, copy the command, show that result.
- **Copy all commands** copies only the commands that changed the file, in order. Use it to repeat the work with next quarter's data.

## Results into the report

**Send to document…** in a window sends the result shown to a new document, or to the cursor of the document being edited. Results already have the form of a Lectern document (heading, summary, captioned tables, charts without fixed colours), so they become a section of the report as they are. You save the document yourself. **Copy** copies the same text as Markdown.

## Follow-alongs

Work through the sample data of a made-up country from start to finish. Each part makes a new file, so you can begin anywhere, but starting with the first is easier.

> [!IMPORTANT]
> The follow-alongs make and change workfiles. Make an empty folder and open it with **Open folder** (Ctrl+O) — the installed sample folder is view-only. This manual is its own window, so keep it beside you.

| No. | Follow-along | Data | What you will try |
|---|---|---|---|
| 1 | [A small macro model with quarterly data](follow-01-quarterly.md) | Quarterly | New file · unit root · 2SLS · diagnostics · model · replication · scenarios · forecast |
| 2 | [Prices and unemployment with monthly data](follow-02-monthly.md) | Monthly | Seasonality · Phillips curve · VAR · Granger causality · notes · frequency conversion |
| 3 | [Long trends and forecasts with annual data](follow-03-annual.md) | Annual | Descriptive statistics · cointegration · error correction · long-run forecast · comparing scenarios |
| 4 | [Analysing in conversation with Claude](follow-04-with-claude.md) | Quarterly | Working guide · talk and commands · what Claude keeps to |

Each step says what to do on the screen and what to type in the terminal. Either way the same workfile changes. The follow-alongs are in Korean.

## Pages of this chapter

<!-- 분석 쪽 -->

| Pages | What |
|---|---|
| 11.1 – 11.10 | Data · estimating and diagnosing equations · models and solving · analysis · notes and history · reports · troubleshooting |
| 11.11 | The four follow-alongs |
| 11.12 | The equion manual by command line — every command and option |

> [!NOTE]
> The pages of the bundled equion 0.12 are in Korean and describe the screen from before Studio. The calculations and the way to write equations are the same; only the names of places differ — read them with this table.

| In those pages | In Studio |
|---|---|
| The Equion tab in the sidebar and its list | The workfile window at the left of the analysis space (F9) |
| The Equion screen | The object windows in the middle |
| The group buttons at the top (view, data, estimate …) | The action menus in the top line |
| **+** at the top of the tab | **New workfile** |
| Equion file | Workfile |

## The version of equion

equion comes with Studio, so you do not install it. The `equion` you type in the terminal is the same one.

| Case | What happens |
|---|---|
| You also installed equion yourself | Studio uses the bundled one. If yours is newer, the workfile window says so |
| A new equion is out | Install the Studio version that contains it |
| A file changed by a newer equion on another PC does not open | Update Studio |

## With AI tools

The AI tool in the terminal works on the same workfile with commands. **Ask {AI tool}** puts a request naming the file and objects of the current window into the terminal — it is sent only when you press Enter. The request has the tool read `equion guide` first, so nothing needs preparing.

To have the tool know equion all the time, match **Equion skill** under **Settings › AI tools**, 'Teach Lectern'. The rest is in [Teaching AI about Lectern](7.6-teaching-ai-about-lectern.en.md).

## When files change and when they do not

The only file Studio changes from the analysis space is the workfile you press **Run** or **Create** for, or press Enter for on the command line. Everything else is as in [When files change](10.2-when-files-change.en.md).

| Case | What happens |
|---|---|
| The AI tool in the terminal changes the file | The workfile window and open windows are read again |
| The file changes while you fill in a form | Running does nothing and tells you — **Read again**, then run |
| The file changes while you type a line | It is not run and the new contents are loaded — press Enter again to run it |
| A calculation takes long | **Stop** — the file is never left half-written |
| A view-only project (samples) | Nothing is run or created and there is no command line — copy the folder and open the copy |
| Remote mode | Works only when `remote_terminal` is `true` in the remote settings. The home PC does the calculating. [Using it remotely](10.5-remote-use.en.md) |
| Not a workfile, or outside the project or hidden | Not opened |
