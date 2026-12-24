# Portability Guide

YapGPT (`adaptive-learning-tutor`) is designed to work with any compatible Agent Skill host. No host, model, vendor, or dedicated teacher agent is assumed. The Skill acts through whatever reading, writing, conversation, and tool capabilities the host exposes, and degrades explicitly when something is missing.

## What a host needs

**Minimum for the core Skill:**

- Ability to load instructions from a Skill directory (`SKILL.md`, with `references/` and `templates/` available when requested).
- A conversational agent loop that can ask questions, explain, and respond to a learner.

**Helpful, but optional:**

- File read/write for Markdown persistence (`.learning/` and a global learner directory).
- Shell/process execution for the optional Python scripts.
- Python 3.10+ (standard library only).
- Git for repository context/clone and cache fingerprinting (falls back to metadata fingerprints when unavailable or for non-Git directories).
- ripgrep (`rg`) for faster search (Python search fallback is built in).
- Network access only when the host explicitly retrieves documentation or when `repo acquire` is asked to clone a public remote.

## Capability matrix and fallbacks

| Capability | Present | Absent |
| --- | --- | --- |
| Skill files readable | Follow `SKILL.md`; load references selectively | Cannot run the Skill |
| File persistence | Store state in `.learning/` and global learner dir; resume later; export passport | Keep the same structures in conversation; state that persistence is limited; do not claim files were written |
| Python scripts | Deterministic init/validate/index/order/schedule/export and repo intelligence | Use references/templates manually; carefully inspect repository with host's read tools; never make script execution a requirement |
| Git | Branch/HEAD/status/diff/commit context; content-aware cache fingerprint | Repository tools report non-Git status; metadata fingerprint is used; all commands still work on plain directories |
| ripgrep | Fast JSON search results | Built-in Python line search with the same filters |
| External retrieval | Prefer official docs/tutorials/textbooks; record resource access/gaps honestly | Rely on existing knowledge, label uncertainty where freshness matters, never invent citations or claim access |
| Write permission denied | Report the limitation and continue in-session | Never attempt permission bypass or destructive workaround |

## Installing in different hosts

A host typically discovers Skills by a directory under a configured skills root, with `SKILL.md` at its root and frontmatter `name: adaptive-learning-tutor`. Keep the repository folder named `adaptive-learning-tutor` (or otherwise ensure the host maps the folder correctly) and keep `references/`, `templates/`, and `scripts/` beside `SKILL.md`.

Example layout for OpenCode on Linux:

```text
~/.config/opencode/skills/adaptive-learning-tutor/
├── SKILL.md
├── references/
├── templates/
├── scripts/
└── ...
```

For other hosts, use their documented skill/instruction directory and loading conventions. Some hosts support symlinking the clone into their skills directory; others copy or import `SKILL.md` bundles. No host-specific plugin, database, server, or package install is required. If a host only loads a single `SKILL.md`, the primary instructions still define the complete method; references, templates, and scripts remain useful when readable from the Skill directory or when paths are adjusted for the host's layout.

**Setup is automatic** — the agent creates `.learning/` and global learner files on the first learning turn. `knowledge init` is optional and available if you want to explicitly initialize or validate the workspace, but it is not a prerequisite for starting.

Scripts locate templates relative to their own file (`scripts/tutorlib/knowledge.py` → `../../templates`), so they can be run from any working directory:

```bash
python3 /path/to/adaptive-learning-tutor/scripts/tutor.py knowledge validate --workspace /path/to/project
```

## Persistence portability

- Learning records are plain Markdown with a single fenced `json learning-data` block. Any editor or agent can read them; no YAML or database parser is needed.
- Global learner state defaults to platform data locations:
  - Linux: `${XDG_DATA_HOME:-~/.local/share}/adaptive-learning-tutor/learner`
  - macOS: `~/Library/Application Support/adaptive-learning-tutor/learner`
  - Windows: `%LOCALAPPDATA%\adaptive-learning-tutor\learner`
- Override globally with the `ADAPTIVE_TUTOR_LEARNER_DIR` environment variable or per command with `--learner-dir`.
- To move progress to another machine or agent, run `knowledge passport --workspace .` and hand over `.learning/exports/learning-passport.md`. The receiving agent can run `knowledge resume --passport <file>` without the original workspace. The passport separates explained, guided, independent, and uncertain competencies; it is a handoff, not proof of mastery.
- If two agents share a project workspace, update records atomically/incrementally rather than holding long-lived unsaved state. The scripts use atomic temporary-file replacement and refuse to overwrite unrelated existing files during `knowledge init`.

## Repository portability

- `repo` commands accept any local directory; Git is optional.
- `repo acquire` uses local paths in place and only shallow-clones a public remote when given a non-existing `--dest`. Behind restricted networks without Git access, ask the user for a local clone instead.
- Cache files live under `<workspace>/.learning/cache/repo/` and can be excluded from version control (the project's `.gitignore` excludes `.learning/`). `--no-cache` avoids writing them; `--refresh` rebuilds them.
- Symbol extraction, framework detection, manifest parsing, and test discovery are heuristic and language-dependent. The agent must interpret results and verify with targeted file reads when accuracy matters.

## Instruction-level portability

- `SKILL.md` does not name a specific model, vendor, or agent persona, and does not assume tool names beyond optional relative script invocations.
- The Skill never claims to have executed something the host cannot execute. If the host cannot run scripts or write files, the agent says so and continues with in-session structure and manual repository reading.
- Safety rules apply in every host: no executing untrusted repository code/tests during discovery, no silent scope expansion, no fabricated source locations or citations, and no claiming measured token savings from character budgets.
