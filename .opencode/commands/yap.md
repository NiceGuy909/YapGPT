# /yap — Adaptive Learning Tutor

Invoke the YapGPT adaptive-learning-tutor skill. Loads `SKILL.md` from the skill directory and routes to one of three workflows:

- `teach` — Socratic intake → scoped curriculum → prefetched context → hands-on learning loop
- `repo` — repository learning / contribution readiness (80/20 curriculum, architecture + patterns + technologies)
- `lost` — implicit; triggered when the user says they are lost; diagnose gap → teach minimum → verify → resume

Usage:
- `/yap teach <topic>` — start learning a topic with Socratic goal-setting
- `/yap repo <path|url>` — learn how a repository works and prepare to contribute
- `/yap lost` — you're stuck; diagnose and repair the smallest gap

The skill is host-agnostic: it needs only instructions and optional Markdown persistence. Python 3.10+, Git, and ripgrep enhance it when available.
