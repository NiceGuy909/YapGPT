# YapGPT — Adaptive Learning Tutor Skill

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![Standard Library Only](https://img.shields.io/badge/stdlib-only-green.svg)](scripts/tutor.py)

YapGPT is a host-agnostic Agent Skill named `adaptive-learning-tutor` that turns a compatible AI coding agent into an adaptive, interactive, hands-on technical tutor. It teaches technical subjects, walks learners through unfamiliar repositories, and prepares developers to make open-source contributions — all through evidence-based practice rather than passive lecture.

It is deliberately not an app, a standalone agent, a model, or a host plugin. The Skill is a portable instruction file (`SKILL.md`) with selectively loaded references, Markdown templates, and an optional Python standard-library toolkit. If a host can read instructions and persist Markdown, it can use the core Skill.

## Three workflows

| Learner asks | Workflow | What happens |
|---|---|---|
| "Teach me X" | Teach | Socratic intake (why, goal, timeframe, depth), curriculum written to Markdown, context prefetched, then hands-on loop |
| "How does this repository work?" / "I want to contribute" | Repo | Reconnaissance (snapshot/map), then 80/20 curriculum of architecture, structure, design patterns, and technologies as a tree/DAG |
| "I'm lost" / stuck | Lost | Stop advancing, diagnose the exact gap, teach the minimum, verify, resume |

If the user says "I'm lost", "I don't get it", or shows repeated failure on the same step, the tutor routes implicitly to the `lost` workflow.

## Five mandatory rules (enforced before any hands-on)

1. **Theory before hands-on** — what / why / how / failure modes before any command appears.
2. **Teach all pieces** — complete dependency map before any step; no untaught assumptions.
3. **Pace adjustment** — prediction questions after every concept; stop and repair on wrong/hesitant answers; proceed when consistently correct.
4. **Commands taught first** — command template, every flag (meaning, arguments, expected output, common errors), learner predicts output before executing.
5. **Anti-tutorial-hell** — fading assistance (full example → partial template → blank page), independent checks, variation drills, blank page tests, error-first learning.

## Requirements

- A compatible host agent that can load an Agent Skill (`SKILL.md` plus supporting files). No particular host, model, or vendor is assumed.
- **Optional:** file read/write access for Markdown persistence in `.learning/` and a global learner directory.
- **Optional:** Python 3.10+ for the deterministic scripts in `scripts/`.
- **Optional:** Git and ripgrep (`rg`) for faster repository operations. Scripts are standard-library-only with no third-party dependencies.

Without scripts, the Skill still works from the Markdown references and templates. Without file persistence, the host keeps records in conversation and states the limitation.

## Installation

Clone the repository as `adaptive-learning-tutor` in the skill directory used by your host:

```bash
# OpenCode on Linux
mkdir -p ~/.config/opencode/skills
git clone https://github.com/NiceGuy909/YapGPT.git ~/.config/opencode/skills/adaptive-learning-tutor
```

The repository root is the Skill directory. Keep `SKILL.md`, `references/`, `templates/`, and `scripts/` together. Other hosts may use a different skills location — consult your host's documentation.

Verify the optional toolkit:

```bash
python3 /path/to/adaptive-learning-tutor/scripts/tutor.py --version
```

**Setup is automatic** — you do not need to run `knowledge init` before starting. When you begin a learning conversation, the agent:

1. Detects whether a `.learning/` workspace exists; if not, creates it (folders, Markdown templates, global learner files).
2. Prefetches topic context into `.learning/context/<topic>/` once.
3. Records state incrementally as you learn.

`knowledge init` and `knowledge validate` remain available as optional accelerators, not prerequisites.

## Quick start

Start a conversation naturally — no need to name the workflow or invoke scripts:

- "Teach me closures in JavaScript and make me solve problems with them."
- "Help me understand the request pipeline in this repository."
- "I'm preparing to fix an issue in this codebase; check whether I'm ready."
- "I keep getting confused by pointers. Can we back up?"
- "Give me practice questions for what I learned yesterday."
- "Review the concepts I'm likely to forget."

When scripts are available, the agent uses them to validate state, order prerequisites, schedule revision, and inspect repositories:

```bash
# In the project or learning workspace
python3 /path/to/adaptive-learning-tutor/scripts/tutor.py knowledge validate --workspace .
python3 /path/to/adaptive-learning-tutor/scripts/tutor.py knowledge resume --workspace .
python3 /path/to/adaptive-learning-tutor/scripts/tutor.py retention schedule --workspace .
```

```bash
# Inspect a repository without executing its code
python3 /path/to/adaptive-learning-tutor/scripts/tutor.py repo snapshot --repo /path/to/repo --workspace /path/to/learning-workspace
python3 /path/to/adaptive-learning-tutor/scripts/tutor.py repo map --repo /path/to/repo --workspace /path/to/learning-workspace
python3 /path/to/adaptive-learning-tutor/scripts/tutor.py repo context handle_request --repo /path/to/repo --workspace /path/to/learning-workspace
```

By default the CLI prints JSON with a `_meta.budget_chars` limit and an explicit list of any omissions. `--format text` renders a compact readable summary.

## Repository layout

```text
.
├── SKILL.md                  # Concise primary Skill instructions and routing
├── references/               # Selectively loaded deep guidance
├── templates/                # Markdown records with machine-readable JSON blocks
├── scripts/
│   ├── tutor.py              # Optional CLI
│   └── tutorlib/             # Standard-library implementation
├── tests/                    # unittest suite (no external test dependencies)
├── docs/                     # Architecture, scripts, portability, performance, examples
├── .github/                  # CI, issue templates, pull request template
├── README.md
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── SECURITY.md
├── CHANGELOG.md
└── LICENSE
```

## Persistence

When the host can write files:

- **Project state** lives in `<workspace>/.learning/`: Scope Contract (`current/scope.md`), session state (`current/session-state.md`), dependency graph (`current/dependency-graph.md`), curriculum (`current/curriculum.md`), competency registry (`competencies.md`), repository/concept notes (`knowledge/`), resource map (`resources/resource-map.md`), revision queue (`retention/revision-queue.md`), and exports (`exports/`).
- **Global learner state** lives in a separate user-level directory (default: `~/.local/share/adaptive-learning-tutor/learner` on Linux). Override with `--learner-dir` or `ADAPTIVE_TUTOR_LEARNER_DIR`.
- **Learning Passport** — `knowledge passport --workspace .` writes `.learning/exports/learning-passport.md`, separating explained, guided, independently demonstrated, and uncertain competencies. Another compatible agent can resume from that single file with `knowledge resume --passport <path>`.

Project and global states are kept separate and merged only for read-oriented summaries. Validation, prerequisite ordering, and scheduling are deterministic; judging understanding remains the agent's responsibility.

## Optional scripts

| Group | Commands | Purpose |
|---|---|---|
| `repo` | `acquire`, `snapshot`, `map`, `search`, `symbols`, `context`, `deps`, `tests`, `git` | Repository acquisition and read-only structural intelligence |
| `knowledge` | `init`, `validate`, `index`, `prerequisites`, `resume`, `passport` | Markdown workspace initialization, validation, indexing, ordering, recovery, export |
| `retention` | `schedule` | Deterministic revision scheduling from recorded evidence states |

See [`docs/scripts.md`](docs/scripts.md) for arguments, output schemas, caching, and examples.

The scripts never execute repository code, project scripts, tests, builds, or package managers. `repo acquire` only shallow-clones a public remote into a new destination when explicitly asked; existing local repositories are used in place.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The suite uses only the Python standard library and covers Skill metadata, scope/graph validation, prerequisite recovery, evidence and retention logic, repository intelligence and budgets, caching and invalidation, safety boundaries, and portability.

## Performance

Character budgets are enforced on actual compact JSON output (UTF-8 bytes). `_meta.estimated_tokens_approx` is only `output characters / 4`; it is **not** a tokenizer measurement or a claim of measured token savings.

A local illustrative benchmark compared targeted `repo context` output with reading the full source file containing the target symbol: `export_passport` produced 1,218 characters versus 74,755 for `scripts/tutorlib/knowledge.py` (98.4% fewer characters), and `extract_symbols` produced 1,900 characters versus 76,551 for `scripts/tutorlib/repo.py` (97.5% fewer). A cold no-cache context call took roughly 136–137 ms; warm calls took roughly 103–119 ms on the test machine. See [`docs/performance.md`](docs/performance.md) for methodology and caveats.

## Safety and limitations

- The Skill does not own or replace a host agent's identity, model, tools, or permissions. It cannot add capabilities a host lacks.
- Discovery never runs untrusted repository code. Suggested test commands are information, not automatic execution.
- Heuristic symbol, framework, manifest, and test detection can miss dynamic patterns or uncommon languages; outputs label uncertainty and limits.
- Repository caches are keyed by repository identity and invalidated from Git HEAD/status/content fingerprints (or file metadata for non-Git directories). They live under `.learning/cache/` and can be disabled.
- Character budgets are not semantic guarantees: trimming records exactly what was kept or omitted so the agent can fetch more.
- Persisted records are only as current as the evidence dates they contain. A passport is a handoff, not proof of mastery.
- No network access is required by the scripts; resource links in notes are references the agent may fetch only when the host allows it.

## Documentation

- [`docs/scripts.md`](docs/scripts.md) — CLI reference, schemas, caching, budgets
- [`docs/architecture.md`](docs/architecture.md) — Skill structure, data flow, module boundaries
- [`docs/portability.md`](docs/portability.md) — Host requirements, fallbacks, installation patterns
- [`docs/performance.md`](docs/performance.md) — Benchmark method, observed numbers, limitations
- [`docs/examples.md`](docs/examples.md) — Examples across the three workflows
- [`CHANGELOG.md`](CHANGELOG.md) — Release history

## Contributing

Contributions are welcome — bug reports, feature ideas, documentation improvements, and pull requests all help make YapGPT better for everyone.

1. Fork the repository and create a feature branch from `main`.
2. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
3. Make your changes, add or update tests, and run the test suite.
4. Submit a pull request with a clear description of the problem and your solution.

Report security concerns as described in [`SECURITY.md`](SECURITY.md).

## License

MIT License. See [`LICENSE`](LICENSE).