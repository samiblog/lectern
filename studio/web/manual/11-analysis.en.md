# Analysis

> Lectern Studio has two workspaces — the report space and the analysis space. F9 switches, Shift+F9 puts them side by side. In the analysis space you pick the series, equations and models kept in one workfile (`.equion`), then estimate and solve. The pages from 11.1 come from the bundled equion.

One workfile holds the data, equations, models, results, notes and history together. equion does the calculating and the writing; Studio shows each piece of the result in its own frame. The analysis screen looks the same whatever document style you choose; it only follows light or dark. Tables and charts sent to a report are drawn in that report's style.

## The two spaces

| To | Do this |
|---|---|
| Switch between report and analysis | **F9**, or **Report** · **Analysis** at the left of the tab bar |
| See them side by side — report left, analysis right | **Shift+F9**, or the side-by-side button next to them. Press again for one side |
| While side by side | **F9** only moves the focus to the other side. Drag the border to change the widths, or double-click it for half and half |

- Switching keeps your reading position in the report and the windows open in the analysis. Each project remembers the last space and windows and brings them back next time.
- Both spaces share the terminal. Opening a document (list, open document, search) returns to the report space.
- A narrow window switches instead of showing both. Separate windows have the report space only.

## What is where

| Place | What |
|---|---|
| Top line | **New workfile** · the action menus (data, estimate, model, analysis …) · the **Undo** and **Redo** buttons · the range and sample of the current file (click the sample to change it) · the number of stale results · **Manual** · **Ask Claude** |
| Left — workfile window | The workfiles of this project and the objects inside. What you made (groups, equations, VARs, models, scenarios, graphs, notes) comes first; series sit below as names in several columns. The bottom of the window describes the one you point at: meaning, unit and range. **Ctrl+B** hides the window |
| Middle — object windows | One window per object you open, lined up as tabs. The name, the **View** tabs and the **Actions** stay at the top of the window while the result scrolls below. Buttons that do not fit are under **More** |
| Below — output log | One command line per step. Steps made from the menus and steps made by the AI tool in the terminal are both kept, with who did them |
| Bottom — command line | For typing short commands instead of using the menus. Press **/** to go there |

## Pick objects, then act

Pick first, then decide what to do. equion says what is possible, so the menu depends on what you picked.

| To | Do this |
|---|---|
| See an object | Click it, or move with **↑ · ↓** and pause — it shows in the one **preview** window (its name is in italics), and the next object you click takes its place. The **view** buttons, or the number keys **1–9** on them, show it another way. Double-click or **Enter** keeps it as a window — so does starting an action in the preview or double-clicking its tab |
| See several together | **Ctrl+click** one by one or **Shift+click** for everything between, then double-click or **Enter** — one window for all (not a saved group; use Save as group in the context menu to keep it) |
| Act on the selection | The context menu — with two series: correlation, Granger causality, estimate an equation and so on. … after a name means a form opens |
| Rename | **Rename…** among the actions — the equations, models and solutions that use the name change with it, and so do the open windows. Tables already in a report can't find the old name, so send them again from the renamed window |
| Compare with last quarter's workfile | **Compare with another file…** in the file's window — a table of which series differ and since when, and what only one file has |
| Find among many series | **Ctrl+F** — a name or a word from the description. It filters the objects of expanded files too. The button at the right of the series heading offers **With descriptions**, **By name** and **Select all** |

When an equation or the data changes after estimating or solving, the result is marked **stale**. Nothing is recalculated behind your back — you decide. Click **2 stale** on the top line to see which results they are and why; **Recalculate all** runs them again in order, the same way as the first time.

## Arrange windows side by side

Split the middle with the button at the right of the tabs, or with **Ctrl+\\**. You can have one window, two side by side, two stacked, or four. When there is too little room you see only one, and the layout returns once there is room again. Drag the border between panes to resize them.

| To | Do this |
|---|---|
| Open an object in the next pane | **Ctrl+Enter** on the object, or **Open beside the current window** in the context menu. For an open window, click the pane, then the tab |
| Move between windows, close one | **Ctrl+Tab** · **Alt+1–9** · **Ctrl+W** |

## Edit values in a table

Pick series and choose **Edit values** from the context menu or the actions: a table of values opens as a window, with periods as rows and series as columns. Type into the cells as you would in Excel. Your edits stay on the screen until you press **Save** (`Ctrl+S`). They then go into the file together, and the output log keeps one line for them.

| To | Do this |
|---|---|
| Enter a new value | Just type a number in the cell. **Enter** moves down, **Tab** moves right |
| Change part of a value | **F2** · **Enter**, or double-click |
| Clear | **Delete** — the cell becomes missing (NA) |
| Paste from Excel | Select the first cell and press **Ctrl+V**. If several cells are selected and you copied one value, all of them get it |
| Copy to Excel | **Ctrl+C** — unrounded numbers. The context menu also copies periods and names |
| Add a new quarter or month | Type in the grey periods at the end; saving extends the file to that period |
| Make a new series, or put another series or expression alongside | **Add column…** — an unknown name makes a new series; an expression such as `dlog(Y)` is view-only |
| Fill downwards | Drag the dot at the corner of the selection — one cell repeats, evenly spaced numbers continue. **Ctrl+D** fills the selection with the value before it; for equal growth use **Fill down** in the context menu |
| Change a series' description or unit | The context menu of its column. It goes into the file as soon as you press Enter |
| Go to a period | **Ctrl+G** — `2019Q4` · `2019-4` · `2019` |
| Undo | **Ctrl+Z** — your unsaved cells first, one step at a time. When there are none left, press again to undo what you saved. **Discard edits** drops all unsaved cells |

- Cells look rounded but keep their full value. The line below shows the full value of the current cell, or the mean and sum of a selection.
- After saving, Studio tells you which estimates and solutions used those values and are now stale, with buttons to open them. You run them again yourself.
- If any cell is not a number, nothing is saved and that cell is marked red. You can save up to 1,000 cells at a time. Solution results and expression columns cannot be edited; the line below says why.
- If the AI tool in the terminal changes the same file meanwhile, your edits stay. If it changed the same cell, nothing is saved and the cell is marked; look at it and save again to write your value.
- A dot on the tab means there are unsaved cells. Studio asks before you close the window or the project, or quit.

## Edit a chart while you look at it

Open a graph and choose **Edit chart…** from its actions: the chart appears next to the fields. It follows every change you make, and goes into the file only when you press the save button. With series selected, **Save as graph…** opens the same form for a new graph. The x axis shows only the years. In a narrow window that becomes every 2 or 5 years, and a graph of two or three years shows its quarters or months. To read the value of each period, open the series and look at its table of values.

| To | Do this |
|---|---|
| Put a series with another unit on the right axis | In that series' row, set the axis to the right. Fields for the right axis title, range and scale appear |
| Show growth rates or an index, draw one series as bars | The value field — one for the whole graph, or one per series. For bars, the shape field in that series' row |
| Show part of the period, shade the forecast | The start and end fields, and the start of the forecast |
| Mark an event or a target with a line | One per line in the reference line field — `2020Q1=shock` is vertical, `2=target` horizontal |
| Go back to the automatic value | Clear the field or choose the automatic option. The field shows the automatic value in grey |
| Keep the original and make another | Change the name, then save |

- If a value is wrong, the reason appears above the chart and the last chart stays, dimmed.
- After you save, the chart you sent to a report turns **stale**. Choose **Resend** and the report gets the new look. Colours follow what you chose in the report.
- If the AI tool in the terminal changes or deletes the same graph while the form is open, a note above the chart says what changed. What you typed stays, and saving writes it. The button under the note starts again from the changed graph.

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
- Lines in the output log can be reused from the context menu — put on the command line, copy the command, show that result, undo the last step.
- **Copy all commands** copies only the commands that changed the file, in order. Use it to repeat the work with next quarter's data.

## When a calculation takes long

When you start something long, such as solving a large model or a simulation with many draws, a row appears above the output log. It shows what is running, how far it has come and how many seconds have passed, with a **Cancel** button.

- **Cancel** ends it shortly. The workfile stays as it was before you started, and the line you typed or the values in the form stay too, so you can change them and start again.
- You can look at other windows or write the report meanwhile. Another calculation in the same project waits for the first one, and each row has its own cancel button. While a calculation that saves its result to the file is running, the AI tool in the terminal cannot change that file and waits.
- Where the progress is not known, as when importing data or adjusting for the season, there is no bar, only the seconds.

## Undo what was done

If you changed an equation by mistake or deleted an object, press **Ctrl+Z** or the undo button on the top line. The workfile goes back to how it was before that step. Hover over the button to see what it will undo.

| What you want | How |
|---|---|
| Undo the last step | **Ctrl+Z** — one step further back each time. Typing `undo` on the command line works too |
| Redo what was undone | **Ctrl+Y** (or **Ctrl+Shift+Z**) — not possible once you do something new after undoing |
| See how far you went back | The output log — undone lines are struck through and left out of **Copy all commands** |

- Cells saved together in the table of values are undone together. If the step was made by the AI tool in the terminal, or typed there by you, Studio asks first. If the file changed in the meantime, nothing is undone and the new contents are read.
- Undoing does not change the tables in a report; one that no longer matches is marked **Stale**. Up to the last 50 steps and 30 days per workfile. The earlier states are kept on this PC only, so there is nothing to undo after you rename or move the file, or open it on another PC.

## Results into the report

**Send to document…** in a window sends the result shown to a report. Results already have the form of a Lectern document (heading, summary, captioned tables, charts without fixed colours), so they become a section of the report as they are.

| Where it goes | Saving |
|---|---|
| Below the current line of the open document | Saved right away. `Ctrl+Z` undoes it |
| At the cursor of the document being edited | You save it |
| To a new document… | You save it |

- With the two spaces side by side you can also drag. Drag **To report** on the bar of a piece over the report and a line shows where it will go. Dragging the **Send to document** button takes the whole result.
- To send a single piece, click **To report** on its bar, or choose it under **Send just one** at the bottom of the menu. Only the caption, the table and the source line go in. In the open document, caption numbers and heading levels are fitted to the place.
- **Copy** at the top of the window copies the same text as Markdown; **Copy** on a piece copies its values, ready for Excel cells. What you paste that way is not linked to the analysis.

## When a table in the report goes stale

A table or chart you send gets a source line right below it, and stays linked to the analysis.

`Source: consumption.equion · eq_c · revision 4`

The report never changes by itself. When you open the document, and when the workfile changes, Studio compares it with the analysis and only adds a mark at the end of the source line. If the values are the same, it is not stale even when the workfile was changed.

| Mark | Meaning | When clicked |
|---|---|---|
| Green dot | Matches the analysis | Open in the analysis |
| Stale — resend… | The values in the analysis changed | The cells that differ (old → new) and resending |
| Stale — recalculate… | The equation or data changed after estimating or solving | Open it in the analysis and calculate again. The mark then becomes the one above |
| No source | The workfile or the object is gone | The reason |
| Grey dot | Not compared yet (a calculation is running, or there is no equion) | The reason |

- **Resend** replaces only that table or chart with the current values and saves. A rewritten caption or source text, the column alignment and the chosen chart look are kept. `Ctrl+Z` undoes it.
- Click **Stale tables/charts 2/5** in the status bar for the list, and **Resend everything stale** to change them at once. Tables you edited by hand after sending are left alone and reported, so choose them one at a time.
- Numbers in the text do not change by themselves. If an old value from a resent table is still in the text, the status bar says **old values in text 1**. Click it to go to the line or change it to the current value; several can be changed at once. It also finds `0.9067` written as `0.91` and keeps the same number of digits. This list is gone when you close Studio.
- If a document has tables that differ from the analysis, the top of the export menu and the **PDF · Print** window say how many. You can still export.
- Right-click the table or the source line for **Open in the analysis** and **Unlink from the analysis**.

You may rewrite the source text freely. It stays linked even as `Source: Bank of Korea, author's estimates`. The link is an invisible comment at the end of that line (`<!-- equion … -->`), so just leave it in place when you edit the source. The comment does not go into print, PDF, html, Word or pptx. The result of a solve is linked too. A table that no view can show again gets only the source text.

In Lectern the same document shows the table and the source text, without marks.

## Follow-alongs

Work through the sample data of a made-up country from start to finish. Each part makes a new file, so you can begin anywhere, but starting with the first is easier.

> [!IMPORTANT]
> The follow-alongs make and change workfiles. Make an empty folder and open it with **Open folder** (Ctrl+O) — the installed sample folder is view-only. This manual is its own window, so keep it beside you.

- [Part 1 — a small macro model with quarterly data](follow-01-quarterly.md): from a new file to 2SLS, diagnostics, a model, scenarios and a forecast.
- [Part 2 — prices and unemployment with monthly data](follow-02-monthly.md): seasonality, Phillips curve, VAR, Granger causality. [Part 3 — long trends with annual data](follow-03-annual.md): cointegration, error correction, long-run forecast.
- [Part 4 — analysing in conversation with Claude](follow-04-with-claude.md): the working guide, talk and commands, what Claude keeps to.

Each step says what to do on the screen and what to type in the terminal. Either way the same workfile changes. The follow-alongs are in Korean.

## Pages of this chapter

<!-- 분석 쪽 -->

11.1 – 11.10 cover data, equations, models, analysis, reports and troubleshooting; 11.11 has the four follow-alongs; 11.12 is the equion manual with every command.

## The version of equion

equion comes with Studio, so you do not install it. The `equion` you type in the terminal is the same one.

| Case | What happens |
|---|---|
| You also installed equion yourself | Studio uses the bundled one. If yours is newer, the workfile window says so |
| A new equion is out | Install the Studio version that contains it |
| A file changed by a newer equion on another PC does not open | Update Studio |

## With AI tools

The AI tool in the terminal works on the same workfile with commands. **Ask {AI tool}** puts a request naming the file and objects of the current window into the terminal — it is sent only when you press Enter. The request has the tool read `equion guide` first, so nothing needs preparing. When it writes the report too, have it take results with `--cite`. A command such as `equion consumption.equion show eq_c --cite` puts a source line under each table, and those tables are linked to the analysis just like the ones you send from the screen.

To have the tool know equion all the time, match **Equion skill** under **Settings › AI tools**, 'Teach Lectern'. The rest is in [Teaching AI about Lectern](7.6-teaching-ai-about-lectern.en.md).

## When files change and when they do not

The only file Studio changes from the analysis space is the workfile you press **Run** or **Create** for, press **Save** for in the table of values (a series' description or unit: Enter), press **Undo** or **Redo** for, or press Enter for on the command line. A report changes only when you choose **Send to document**, drag something in, **Resend** or change old values, and only that document. Everything else is as in [When files change](10.2-when-files-change.en.md).

| Case | What happens |
|---|---|
| The AI tool in the terminal changes the file | The workfile window and open windows are read again |
| The file changes while you fill in a form | Running does nothing and tells you — **Read again**, then run |
| The file changes while you edit the table of values | The new values are read and your edits stay. If the same cell changed it is marked, and you press Save again to write yours |
| The file changes while you type a line, or just before you undo | Nothing is done and the new contents are loaded — look, then press again |
| Marks in a report and the status bar | The workfile is only read. A command written in a document is not run if it would change the file |
| A view-only project (samples) | Nothing is run, created, saved or undone and there is no command line — copy the folder and open the copy |
| Remote mode | Works only when `remote_terminal` is `true` in the remote settings. The home PC does the calculating. [Using it remotely](10.5-remote-use.en.md) |
| Not a workfile, or outside the project or hidden | Not opened |
