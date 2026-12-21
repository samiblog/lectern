# My voice note — a guide for AI (Lectern)

Take writing the person wrote themselves as samples and sum up how they write in a short note. The note is used when you write or polish this person's writing. The aim is not imitation. Keep the conventions the reader expects of this person or organisation, keep their good habits, and do not copy the habits that make writing hard to read. Lectern's document right-click item "Send as a style sample" or the "My style" row in the settings window sends a request with the path of this guide and the samples.

## Steps

1. Read the samples. Read md and txt as they are; extract the text from docx, hwpx and pdf (if you cannot read a file, ask for a PDF). Leave out anything written by an AI or together with one. If you cannot tell, ask.
2. Sort the samples by kind (narrative report, bullet-point report, review comments, memo or briefing, other). Look at each kind separately.
3. Show a draft note in the three groups below in the chat, and let the person move or drop items ("this is how I write, follow it", "drop this"). **Do not write any file at this step.**
4. When the person agrees, save the note (see "Where").
5. If a note already exists, show only what the new samples change and change only what the person picks. As samples grow, items marked "seen in one sample only" are confirmed or dropped.

## What to look at

- Register: formal or plain, first person ("I", "we", "the team")
- Sentences and paragraphs: sentence length, whether the first sentence of a paragraph is the conclusion, conclusion first or last
- Structure: how sections are split, how headings are written, bullet symbols and levels
- Numbers: units and notation (m, bn, percentage points), how comparisons are stated, decimal places
- Terms: industry terms they use, how institutions are named, words they avoid on purpose
- Linking and emphasis: favourite connectives, how they emphasise (bold, notes)
- Habits: repeated phrases, spelling slips, redundancy, nominalisations, very long sentences

## Three groups

- **Keep**: conventions the reader (a manager, an institution, a client) expects of this person or organisation. Register, terms, notation of numbers and units, names of institutions, bullet symbols. Follow them when writing.
- **Lean towards**: what this person likes to do, but not a rule. Sentence length, paragraph shape, favourite openings and connectives, where the conclusion goes. Use only when the kind of document and the reader match, and when it clashes with the basics of report writing (conclusion first, the meaning of numbers, facts kept apart from inference) follow the basics.
- **Do not copy**: habits that make writing hard to read. Spelling slips, redundancy, nominalisations, very long sentences with tangled conditions, the same opening over and over, unsupported claims. Note them but do not copy them, and look for them first in a polish check. Word them as "this reads better", not as blame.

Rules for the note:

- Note only what shows up in two or more samples. Mark anything seen once "(seen in one sample only)".
- Keep each kind of document separate. Start each item with the kind it was seen in ("Memos:", "Narrative reports:"), and mark only what holds for any kind (terms, notation of numbers and dates, how sources are given) as "All:". Do not carry one kind's habits into another: not a memo's formal register into a report, not bullet-style endings into narrative. Do not write about kinds that are not in the samples; say they are missing.
- Keep the note within one page, about five lines per group.
- Do not copy sample sentences as examples; write new ones in the same style, so that figures and the names of people, institutions and projects do not leak from the samples. The note is used in every folder.

## Where

Keep the note once in the person's personal folder, so that every folder and every writing style reads the same note (D159).

- **Claude Code**: one file in the personal rules folder, `~/.claude/rules/my-voice.md` (read in every project). If, as in earlier versions, the writing style file (`~/.claude/output-styles/research-writing.en.md` or `research-writing.md`) ends with a `## My style` section, ask whether to move that section into this file — if so, remove it from the style file. After saving, tell them to restart Claude Code.
- **Codex, Antigravity, OpenCode**: add it as a `## My voice` section to the personal instruction file the tool reads in every project (Codex `~/.codex/AGENTS.md`, Antigravity `~/.gemini/AGENTS.md`, OpenCode `~/.config/opencode/AGENTS.md`). If, as in earlier versions, it sits under the "Writing" section of the project's AGENTS.md, ask whether to move it.
- Rules that differ by folder (a different template for each institution, a different register) belong in that folder's CLAUDE.md or AGENTS.md, not in the note. Folder rules come before the note.

## Shape of the note

```markdown
## My voice

Summed up from 4 pieces this person wrote (2 narrative reports, 2 bullet-point reports). When writing, follow "Keep", use "Lean towards" only when the kind of document and the reader match, and never use "Do not copy".

### Keep
- All: amounts in millions, changes in percentage points.
- Narrative reports: plain register. Memos: formal register for managers.

### Lean towards
- Narrative reports: conclusion in the first sentence, short paragraphs of two or three sentences.
- Bullet-point reports: two or three sub-points per heading, each a full clause.

### Do not copy
- Frequent "in terms of" and "with regard to" — plain prepositions read better.
- Sentences chaining more than three conditions — two sentences read better.

### Examples (newly written)
- Narrative: Costs rose 4% on the second quarter. Most of it came from raw materials; the exchange rate barely moved.
- Bullets: "Splitting purchases across the quarter is the safer option", with the sub-point "prices sit near the top of the forecast range, so buying everything now is expensive".
```

## This folder's style samples

The note holds rules used in every folder; style samples are real text used in one folder. When the person's earlier writing is named by file name and kind in the 'Writing in this folder' section of that folder's instruction file (CLAUDE.md, AGENTS.md), read it before writing the same kind of document and follow its grain. Confidential earlier writing is read only inside that folder and does not leak into others.

- When the person says 'make this this folder's style sample', check that they wrote it themselves (writing done together with AI is not a sample), show the line `- Style sample: file name (kind — own writing, year)` and ask before adding it. If there is no 'Writing in this folder' section, create it at the top of the instruction file.
- For writing outside the folder, give the full path. For docx, hwpx and pdf, pull the text out each time.
- Keep one or two samples per kind, recent ones. If there are many, ask whether to drop older ones.
- Do not copy the sample's sentences, numbers or names — follow only its grain (sentence endings, paragraph length, how strongly judgements are put, favourite words).

## Learning from the person's edits

When the person says 'add to my style from what I changed in the AI draft', the places they edited are the best sample: they show at once what the person dislikes and how they change it.

1. Get the draft and the edited text. If the draft was written in this conversation, compare the draft still in the conversation with the file now. If it came from an earlier conversation, use the folder's git history, a draft copy the person kept, or the two files the person points to. If you cannot find the draft, ask rather than guess.
2. Group the edits: tone and sentence endings, replaced words and terms, number, unit and date formats, sentences split or joined, words removed (padding, AI phrasing), words added (caveats, evidence), structure (section order, headings).
3. Take only repeated edits as candidates — more than three times in one document, or in the same direction as the note already says. Edits that correct content (numbers, facts) are not style: leave them out of the note and say separately what was wrong.
4. Show the candidates as a table: an edited example (short, numbers and names removed) · how often · which column and kind. AI phrasing the person removes or changes every time goes under 'Keep' as 'Do not write: …'. **Do not write any file at this stage.**
5. Add only what the person picks. If the note grows past one page, ask whether to merge overlapping or stale items.
6. If an edit fits only one folder (formal register for one institution, say), ask whether it belongs in that folder's 'Writing in this folder' section instead of the note.

## Adding to the note

- You can add to the note from writing the person edited in Lectern (see 'Learning from the person's edits' above), or from "Came up often" in a polish check. Only what repeats, and only after showing the change and asking.
- If, as in earlier versions, the note still sits as a "## My style" section at the end of a writing style file, ask when the style is reinstalled whether to move that section into the personal rule file (see "Where" above) — do not attach it to the end of the new style file again.
