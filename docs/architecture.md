# Architecture

YapGPT is a portable Agent Skill, not an application. Its root directory is the installable Skill `adaptive-learning-tutor`. The design keeps instructions small at load time, moves details into selectively loaded references, and treats automation as optional deterministic support for an agent that makes semantic teaching decisions.

## Layers

1. **Primary instructions (`SKILL.md`)**
   - Frontmatter: `name`, `description`, `license`, `compatibility`, and project/version metadata.
   - Concise operating stance, workflow routing table, depth-on-demand map, core rules, optional script summary, and safety/integrity rules.
   - No host identity, model, vendor, or tool assumptions. The Skill explicitly acts through the host's existing capabilities.

2. **Selective references (`references/`)**
   - `teaching-engine.md` — twelve-step teaching loop, guided → assisted → independent practice ladder, progressive hints, lost-learner recovery, engineering pattern questions, repetition reduction, MEMORISE/UNDERSTAND/LOOKUP.
   - `scope-and-prerequisites.md` — Scope Contract fields, DAG dependency model, mandatory/conditional/helpful prerequisites, topological order, cycle rules, minimal remediation, parking lot.
   - `competency-and-adaptation.md` — evidence types, states, confidence, merged global/project semantics, adaptation from effectiveness versus preference, explicit overrides, revision and motivation rules.
   - `repository-intelligence.md` — L1/L2/L3 depth levels, progressive retrieval, working with scripts or manually, contribution readiness, safety during repository inspection.
   - `persistence-and-portability.md` — `.learning/` layout, global learner directory, record formats, maintenance, resume/export, resources, portability and capability fallbacks.

3. **Templates (`templates/`)**
   - Markdown files with human-readable headings and one fenced `json learning-data` block each.
   - Cover Scope Contract, dependency graph, session state, competency registry (project/global), learner profile, teaching preferences, repository map, resource map, revision queue, cheat sheet, and MEMORISE/UNDERSTAND/LOOKUP classification.
   - `knowledge init` copies templates without overwriting user edits.

4. **Optional deterministic toolkit (`scripts/`)**
   - `tutor.py` parses CLI arguments, selects command functions, applies output formatting, and enforces budgets.
   - `tutorlib/common.py` — errors, ISO dates, JSON helpers, learning-block parsing, atomic writes, budget fitting (`fit_payload`), process helpers with a sanitized Git environment, text formatting.
   - `tutorlib/repo.py` — read-only repository acquisition, file walking/exclusions, manifest parsing, framework heuristics, symbol extraction, imports, fingerprinting/caching, snapshot/map/search/symbols/context/deps/tests/git.
   - `tutorlib/knowledge.py` — path resolution, initialization, validators, registries merging, DAG/topological prerequisite computation, note indexing, resume assembly, passport export, compact passport resume.
   - `tutorlib/retention.py` — deterministic schedule computation and revision-queue rendering.
   - No third-party packages; Python standard library only.

5. **Tests (`tests/`)**
   - `unittest` only. `tests/_support.py` provides repo/temp helpers and CLI invocation.
   - `test_skill.py` checks metadata, progressive disclosure, host-neutral wording, templates/references presence, required instructional concepts.
   - `test_repo_intel.py` covers local/remote acquire, snapshot/map/search/symbols/context/deps/tests/git, budgets, cache hit/refresh/no-cache, and Python `setup.py` non-execution.
   - `test_knowledge.py` covers scope, DAG/cycles, lost-learner resume, competency validation/merging, evidence/adaptation, index relevance/invalidation, passport export/distinctions, resume without workspace, and passport compaction.
   - `test_retention.py` covers scheduling determinism, intervals/priorities, queue output, and write behavior.
   - `test_safety.py` covers non-execution, path/cache guards, missing-workspace/global failures, atomic/no-overwrite behavior, and budget errors.

6. **Documentation and community files**
   - `README.md`, `docs/`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CHANGELOG.md`, `LICENSE`, `.github/` CI and templates.

## Data flow

```text
Learner message
    │
    ▼
Host agent + SKILL.md ──routes──▶ one of six workflows
    │                                │
    │ loads only needed reference    │
    ▼                                ▼
Markdown state in .learning/ ◀── records/evidence from teaching
    │
    ├─ knowledge validate/index/prerequisites/resume/passport (optional)
    ├─ retention schedule (optional)
    └─ repo snapshot/map/search/symbols/context/deps/tests/git (optional)
    │
    ▼
Host agent teaches, asks for evidence, updates records
```

- **Global versus project state:** global learner files live outside the repository/workspace (platform data dir, `--learner-dir`, or `ADAPTIVE_TUTOR_LEARNER_DIR`). Project records live under `<workspace>/.learning/`. Reads merge global and project competencies with project records taking precedence for state ties and attaching provenance. Global facts are never copied into project files implicitly.
- **Repository intelligence flow:** `repo acquire` (if needed) → `snapshot`/`map` at L1 → narrow Scope Contract → targeted `search`/`symbols`/`context`/`deps`/`tests` at L2/L3. Scripts return facts with locations and heuristic labels; the agent interprets them.
- **Caching flow:** indexed commands compute a repository fingerprint (Git HEAD + status + changed/untracked content hashes, or file metadata for non-Git trees), load a matching cache if present, otherwise rebuild and write atomically. Omission and budget handling happen at output time, so raw cached data stays reusable for different budgets.
- **Persistence and handoff:** `knowledge init` seeds records; agent updates the Markdown; `knowledge passport` exports a single Markdown file with a machine-readable JSON block; `knowledge resume --passport` reconstructs a compact continuation context elsewhere.

## Design boundaries

- Deterministic scripts never grade understanding, infer mastery, or decide what to teach. They validate, extract, order, schedule, and summarize.
- Budget fitting is deterministic and loss-transparent: optional fields drop first (largest first), then lists shorten with omission records, then long strings clip with a visible marker, and finally protected-content overflow raises an actionable error.
- Safety is structural: repository discovery parses text as data; `setup.py` is never executed; test commands are suggestions; clones require an explicit non-existing destination; file writes are atomic and initialization never overwrites existing files.
- Host portability is achieved by keeping the core in plain Markdown and making any tool use capability-dependent with documented fallbacks.

## Versioning and schema

- Skill metadata and CLI `--version`: `0.1.0`.
- Persisted JSON blocks use versioned `schema` names (`scope-contract/v1`, `dependency-graph/v1`, `session-state/v1`, `competency-registry/v1`, `learning-passport/v1`, and others). Changing an incompatible format should introduce a new schema name and migration notes in `CHANGELOG.md`.
- Git commit and generated timestamps appear only in output/report metadata, never as a dependency for validation.
