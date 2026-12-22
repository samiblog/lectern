---
title: Activity and resume
minutes: 8
group: ai
requests: 1
manual: 8
guide: 11
start: research/구리-시장-동향.md
---

# Activity and resume

A few days later it is hard to remember what you made and what you asked the AI to do. Activity shows each day's work from file dates and Claude Code's history, and lets you pick up a conversation where you left off.

## See your activity

- [ ] Press **Activity** on the tab bar — files made and changed in this project and Claude sessions, day by day, newest first
  <!-- check: view activity -->
  <!-- show: #lec-btn-activity -->
  <!-- hint: Nothing needs to be written down ahead of time — it is built each time you look. **Activity** in the toolbar (**Alt+W**) covers every project opened in Lectern -->
- [ ] On today's Claude session, press **N prompts** — the prompts of that session unfold with their times
  <!-- check: click #lec-view .act-toggle -->
  <!-- hint: If there is no session, do one of the earlier AI courses first (such as AI first steps). You may also **Skip** this step -->

## Resume

- [ ] End the AI tool in the terminal — for Claude Code type `/exit` and press **Enter**. When you are back at the shell, press **Done**
  <!-- hint: Instead of ending it, you can open a new terminal with **+** in the terminal header -->
- [ ] On that session in Activity, press **Resume** — a `claude --resume …` command goes into the terminal. Press **Enter**
  <!-- check: paste ^claude\s--resume\s\S+ -->
  <!-- hint: **Resume** is only on Claude Code sessions started in this project (when 'AI tool' in settings is Claude Code or several) -->
- [ ] When the session is back, type `Tell me in one line what you did last. Do not change any files.` and press **Enter** — see whether it remembers
  <!-- check: busy -->
- [ ] Read the answer and press **Done**
