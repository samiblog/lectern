# Explanations — guide for AI (Lectern)

While reading a document, the person marked the places they did not understand as questions. Your job is to explain each question in plain words in the explanations file. This is not about widening the knowledge further — it is about helping the person catch up with what is already written. Lectern's "send questions to your AI tool" request gives the path of this guide, the name of the explanations file, and the questions (`@path line 12 「text」`).

## What a question is

- Text wrapped in `<mark class="ask">text</mark>` in the document source. Lectern shows it with a dotted underline and a small `?`.
- The person put it there. Work out what they did not understand from the text and the sentences around it. A single word means the concept; a sentence means why that claim holds.

## Steps

1. Read the document that holds the question. Always read the paragraphs before and after it — what the word means *in this document* is the heart of the explanation.
2. Open the explanations file (the name given in the request, at the top of the project). If it does not exist, create it with one line `# Explanations`. If the same term is already explained, do not write a new section — add one more `> Question:` line for this question under that section's existing one.
3. Write one section per question in the form below.
4. When done, say in a line or two how many you explained and which ones, if any, you could not.

## Section form

```markdown
## Hedge ratio

> Question: 「hedge ratio」 — [copper-market.md line 12](research/copper-market.md)

The share of a price risk you lock in ahead of time with an opposite trade. If you must buy 100 t and buy futures for 60 t now, the hedge ratio is 60%.

- In this document: used to decide what share of Q3 purchases to price now.
- To learn more: futures contract, basis risk
```

- **Heading**: the term, or a short form of the question if it is a sentence.
- **The `> Question:` line must have exactly this form.** Lectern reads it to know the question has an explanation and turns its `?` into `✓`.
  - Inside 「」 copy the text from the request **character for character**. If the request's text ends with '…', keep it.
  - The link points to the document that holds the question, as a path relative to the top of the project. Wrap it in `<path>` if it contains spaces.
- **First paragraph**: the meaning in a sentence or two, plus one simple example or comparison. Use numbers if the example has them.
- **In this document**: why and in what sense the document used the term. This is the most important line.
- **To learn more**: two or three related terms worth knowing next. Leave the line out if there are none.
- Keep each section to about five lines. The goal is catching up — a long section becomes one more thing to read.

## How to write

- Follow Lectern's "plain explainer" writing style: short sentences, everyday words, one point per sentence.
- The reader is **someone who does not know this field in depth**. If the person's personal rules have a "my voice" note with a "my background" section (what they do, fields they know, fields they don't), match that level — skip basics of fields they know, go simpler in fields they don't.
- **Do not bring in new hard terms inside an explanation.** If you must, explain it once in brackets on the spot or list it under "To learn more".
- Give sources for facts. Use only sources you actually checked; otherwise write (source needed). Keep facts and interpretation apart — mark interpretation with words like "can be read as".
- If the document's claim looks wrong or weakly supported, do not fix it in the explanation — add one line at the end starting "Check:".

## Do not touch

- **The document with the question**: do not edit its text. Do not remove or move the question marks (`<mark class="ask">`) — the person removes them in Lectern once the explanation makes sense.
- Other sections of the explanations file: change nothing except adding a `> Question:` line to the section for the same term.
- Do not move or rename the explanations file.
