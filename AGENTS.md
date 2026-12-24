# YapGPT — Adaptive Learning Tutor

Turn any compatible AI coding agent into an adaptive, hands-on technical tutor.

## How to invoke

Use the `/yap` command (or type `yap` if your agent does not support slash commands):

- `/yap teach <topic>` — Socratic goal-setting → scoped curriculum → prefetched context → hands-on learning
- `/yap repo <path|url>` — repository learning / contribution readiness (80/20 curriculum)
- `/yap lost` — diagnose and repair the smallest knowledge gap, then resume

## What YapGPT is

A portable Agent Skill named `adaptive-learning-tutor`. It is not an app, model, or plugin. It works through the host agent's existing capabilities. Core behaviour needs only instructions and optional Markdown persistence.

## Three workflows

| Workflow | When to use | What happens |
|---|---|---|
| `teach` | "I want to learn X" | Socratic intake (why, goal, timeframe, depth), curriculum written to Markdown, context prefetched, then hands-on loop |
| `repo` | "How does this codebase work?" / "I want to contribute" | 80/20 curriculum of architecture, structure, design patterns, technologies; organized as tree/DAG; minimal setup for hands-on learning |
| `lost` | "I'm lost" / stuck | Stop, diagnose the exact gap, teach the minimum, verify, resume |

## Skill directory

```
SKILL.md                  # Primary instructions and routing
references/               # Selectively loaded deep guidance
templates/                # Markdown records (scope contract, curriculum, cheatsheet, etc.)
scripts/                  # Optional Python 3.10+ CLI (standard library only)
```

## Installation

Clone into your agent's skill directory, e.g. for OpenCode:

```bash
mkdir -p ~/.config/opencode/skills
git clone https://github.com/NiceGuy909/YapGPT.git ~/.config/opencode/skills/adaptive-learning-tutor
```

Then invoke `/yap` in your agent. Other agents: place the `SKILL.md` and supporting files where your agent discovers skills, and add a `/yap` command pointing at `SKILL.md`.

**Setup is automatic** — the agent creates the `.learning/` workspace and global learner files on the first learning turn. You do not need to run `knowledge init` before starting; it remains available as an optional accelerator if you want to explicitly initialize or validate.

## Optional toolkit

Python 3.10+ scripts (standard library only):

```bash
python3 scripts/tutor.py knowledge validate --workspace .
python3 scripts/tutor.py repo snapshot --repo /path/to/repo --workspace /path/to/learning-workspace
python3 scripts/tutor.py retention schedule --workspace .
```

See `docs/scripts.md` for the full CLI reference.

## Design goals

- Light and low token usage: one observe-and-think cycle per user turn after prefetching
- No overthinking on simple steps; guidance stays concise
- Curriculum is agent-readable Markdown; learner confirms before teaching begins
- Cheatsheet auto-generated for memorization/fluency items
- Repository context prefetched so user↔tutor turns stay fast

## Five mandatory rules (enforced before any hands-on)

1. **Theory before hands-on** — what / why / how / failure modes before any command.
2. **Teach all pieces** — complete dependency map before any step; no untaught assumptions.
3. **Pace adjustment** — prediction questions after every concept; stop and repair on wrong/hesitant.
4. **Commands taught first** — template, every flag, expected output, common errors before typing.
5. **Anti-tutorial-hell** — fading assistance, independent checks, variation drills, blank page tests, error-first learning.
