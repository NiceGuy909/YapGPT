# Repository Intelligence

Use this reference for "help me learn this repository", codebase explanations, bug investigation, and contribution preparation.

## 1. Objective and division of labour

The goal is not to summarise every file. It is to build an accurate, contribution-oriented mental model of the subsystem relevant to the learner's objective, at the minimum sufficient depth.

- **Scripts** perform mechanical discovery and extraction: acquire, snapshot, map, search, symbols, exact context, dependency parsing, test discovery, Git state, caching.
- **You** interpret architecture, explain mechanisms, design exercises, judge relevance, and decide when to move between retrieval levels.
- **Markdown files** preserve verified findings and learning state.

Never confuse an index or filename heuristic with semantic understanding. Verified facts include file contents at a commit, manifest declarations, and Git state. Frameworks, architectural roles, import resolution, and symbol boundaries from scripts may be heuristics; label them as such until checked.

## 2. Acquisition

Prefer an existing local checkout. When only a public URL is available and network + `git` are permitted, acquire it into a new directory; never clone into or overwrite an existing directory.

```text
python3 scripts/tutor.py repo acquire <local-path-or-url> [--dest ../new-dir] [--name repo-name]
```

Rules:

- Local paths are used in place; nothing is copied or modified.
- Remote acquisition shallow-clones (`--depth 1 --no-tags`) into a new destination and records source URL, branch, and commit.
- Never execute repository code during acquisition or inspection. Do not install dependencies, run setup scripts, build, or run tests automatically.
- If network is unavailable or denied, explain the limitation and work from available local files. Do not fabricate repository contents.
- If a clone fails after creating a partial directory, do not silently delete it; report the location and failure.

## 3. Depth levels

| Level | Purpose | Typical output |
|---|---|---|
| **L1 — Orientation** | Purpose, language distribution, frameworks, manifests, project layout, entry points, tests, docs, major boundaries. | Compact repository map, no deep implementation. |
| **L2 — Understanding** | Relevant subsystem, important files/symbols, execution flow, dependencies, tests, conventions. | File/line anchors and short explanations of interaction. |
| **L3 — Contribution depth** | Implementation details, debugging, modification points, test expectations, edge cases, conventions. | Exact source context and change plan for the target subsystem. |

Apply L3 only to the target subsystem unless the learner explicitly expands scope. Do not raise the whole repository to L3.

## 4. Exploration workflow

### Phase A — Reconnaissance (L1)

Use snapshot and map first:

```text
python3 scripts/tutor.py repo snapshot --repo <path> --workspace . --budget 5000
python3 scripts/tutor.py repo map --repo <path> --workspace . --budget 5000
python3 scripts/tutor.py repo git --repo <path>
```

Discover purpose (README/docs), languages, frameworks, dependency manifests, directory structure, entry points, architectural boundaries, test infrastructure, and working-tree state. Produce a compact mental map:

- What problem the project solves.
- Primary runtime path from entry point inward.
- Important boundaries: API, domain/core logic, persistence, UI, workers, infrastructure.
- Where tests and conventions live.
- What is uncertain.

Do not read whole large files when targeted extraction answers the question.

### Phase B — Scope

Choose the relevant subsystem and target depth. Create/update the Scope Contract:

- Objective and expected outcome.
- Included subsystem/paths and required depth.
- Excluded areas and topics.
- Mandatory/conditional/helpful prerequisites (technical and codebase-specific).
- Completion criteria (e.g. trace a request, propose a fix, implement and test a change).

If the learner only says "help me understand this repo", choose one representative flow and aim for L1/L2 orientation first. Do not silently turn it into a contribution-readiness course.

### Phase C — Targeted exploration (L2/L3)

Start from an entry point or user-visible behaviour and follow the flow. For each step, retrieve only what is needed:

```text
python3 scripts/tutor.py repo symbols <name-substring> --repo <path> --workspace . --budget 4000
python3 scripts/tutor.py repo context <symbol> --repo <path> --file <path-substring> --workspace . --budget 6000
python3 scripts/tutor.py repo search '<pattern>' --repo <path> --workspace . --budget 4000
python3 scripts/tutor.py repo deps --repo <path> --workspace . --budget 6000
python3 scripts/tutor.py repo tests --repo <path> --for <source-path> --workspace . --budget 4000
```

Investigate execution order, important functions/classes/interfaces, call sites, data shapes, error handling, configuration, tests, and conventions. Explain how components interact instead of listing files. For every significant claim, retain the path and line/symbol anchor.

When a script is unavailable, use the host's read/search tools with the same progressive discipline: list structure, search symbols, read only relevant ranges, record line numbers.

### Phase D — Practice

Before any command is suggested (build, test, run, git, etc.), the tutor must teach the command syntax per Rule 4 in `teaching-engine.md`:

- The command template.
- Every flag: meaning, required arguments, expected output, common errors.
- What arguments go where.
- What success looks like.

The learner predicts the output before executing.

Ask the learner to do meaningful work grounded in real code:

- Trace an execution path for a given input.
- Explain why a function or boundary exists.
- Predict behaviour or output for a variation.
- Locate the relevant test and explain what it guarantees.
- Diagnose a simplified or real bug.
- Modify behaviour in a small, testable change.
- Evaluate two implementation options against constraints.

Use the guided → assisted → independent ladder. Ask for reasoning and evidence from files. Do not solve the whole task before a reasonable attempt.

### Phase E — Contribution readiness

Treat contribution readiness as demonstrated capability, not a by-product of exploration. Recommend preparing a contribution only when the learner shows the relevant subset of:

1. Can locate a suitable issue or small improvement aligned with their goal.
2. Can reproduce current/unintended behaviour and cite evidence.
3. Can explain root cause at the relevant boundary.
4. Can propose a minimal design consistent with project conventions.
5. Can implement the change independently (or with minimal specific guidance) and explain choices.
6. Can add/adjust tests and run the relevant checks safely.
7. Can prepare a clear change description, with risks and verification.

If readiness is incomplete, identify the smallest missing evidence and practise that. If the host cannot access an issue tracker or run tests, state which parts can only be prepared, not completed.

## 5. Progressive retrieval and output budgets

Move between levels deliberately:

1. **Level 1 overview** — snapshot/map first. Use the smallest output that gives orientation.
2. **Level 2 targeted discovery** — search/symbols/deps/tests for specific names or paths.
3. **Level 3 exact context** — source excerpts with locations only for the relevant symbols/call sites.

Scripts return JSON with `_meta.budget_chars`, `_meta.truncated`, `_meta.omissions`, and `_meta.estimated_tokens_approx` (a `chars/4` approximation, not a tokenizer measurement). Output size is byte/character based; do not call it measured LLM token savings.

Rules for using budgeted output:

- If `truncated` is false, the result is complete within the requested limits.
- If `truncated` is true, inspect `omissions`. Never pretend missing items were reviewed.
- Narrow the query, raise the budget for the relevant call, or retrieve the next specific item rather than routinely raising budget to the maximum.
- When budget forces truncation of `code`, the excerpt ends with a visible marker and records `kept_chars`. Read the remaining lines from the source file if the exact context is needed for correctness.
- Preserve source locations in every explanation. A summary without anchors is not a substitute for verifying a critical implementation detail.

## 6. Script capabilities and semantics

Full CLI documentation is in `docs/scripts.md`.

### Snapshot (`repo snapshot`)

Returns: repository name/path; Git branch/head/dirty status; language distribution by file count and bytes; framework indicators; manifests; entry points (heuristic); top-level directory counts; test overview and suggested commands; docs/config files; file/byte counts; skipped large/binary counts; cache metadata.

Framework indicators come from declared dependencies and a few file names; treat them as hypotheses. A manifest being present does not mean the project uses every feature.

### Map (`repo map`)

Returns likely source/subsystem boundaries, important directories with file/language counts and role guesses (heuristic), entry points, configs, test files, docs. Use it to choose a path before reading code.

### Search (`repo search`)

Searches indexed files by regex (or `--literal` / `--ignore-case` / `--glob`). Uses ripgrep when available and falls back to Python scanning. Results contain `file`, `line`, `column`, truncated `text`. Search is textual: call sites and same-named symbols are not semantically resolved. Treat results as leads.

### Symbols (`repo symbols`)

Returns heuristic definitions: `name`, `kind`, `file`, `line`, `end_line`, `language`. Extraction is regex/indentation/brace based for common languages; it can miss macros, generated definitions, multiple declarations, nested functions, or unusual syntax. It is not compiler/LSP grade. If the toolchain provides a language server, use the script for discovery and the language-aware tool for precision.

### Context (`repo context`)

Finds the best matching definition (exact name preferred; optional `--file` filter), returns surrounding lines as `contexts` with `file`, `start_line`, `end_line`, `definition_line`, `code`. Also returns short textual `references`, excluding the definition line and definition-like lines. Reference matches are not resolved call graphs. Keep source locations and compare code to the commit/fingerprint when precision matters.

### Dependencies (`repo deps`)

Parses common manifests (`package.json`, `composer.json`, `go.mod`, `Gemfile`, `pom.xml`, Gradle, `.csproj`, `Cargo.toml`, `pyproject.toml`, requirements/Pipfile) into declarations with ecosystem, scope, source and line where available. Output is budget-limited. Framework detection and import edges are heuristic; parsed declarations are verified declarations, not evidence that the dependency is used in a particular code path.

### Tests (`repo tests`)

Discovers test-like files, related tests for a source path by filename/content heuristics, likely frameworks, and suggested commands. **It never runs tests or project scripts.** Before suggesting a learner run tests, consider environment, side effects, and permissions. Never claim a test passed unless it was actually run and observed.

### Git (`repo git`)

Read-only inspection: current branch, HEAD, dirty state, changed files with status codes, and recent commits. Commands use optional locks disabled and never reset/clean/checkout. Do not discard or overwrite user changes.

## 7. Cache and invalidation

Scripts cache a repository index under `<workspace>/.learning/cache/repo/`. Entries include schema/tool version, repository path, commit fingerprint, and changed-file content hashes (Git) or path/size/mtime fingerprint (non-Git).

- The second identical inspection should report `_meta.cache.hit: true` and reuse the cached index.
- Any branch/commit or working-tree content change invalidates the entry; a stale entry is replaced, never trusted.
- `--refresh` forces a rebuild; `--no-cache` avoids reading/writing the cache.
- Use a workspace outside the inspected repository when you do not want learning files inside it. The cache is excluded from scanning.
- If the cache directory is unwritable, inspection continues and reports the cache limitation. Caching is optional.
- Cached summaries can become stale relative to external facts not captured by source changes (e.g. documentation claims); code findings remain tied to the fingerprint. For `.learning/knowledge/repository-notes/*.md`, persist the verified commit/date and invalidate or re-verify when the repo changes.

## 8. Repository knowledge to preserve

When persistence is available, write a `repository-map/v1` record under `.learning/knowledge/repository-notes/` (template `templates/repository-map.md`) with:

- Objective and depth (L1/L2/L3).
- Repository name, verified commit and date.
- Architecture summary.
- Important files with roles.
- Execution flows as ordered steps with file/symbol anchors.
- Conventions, testing notes, uncertainties.
- Only verified facts; label hypotheses as uncertainties.

Keep it subsystem-scoped. Do not copy whole files or generated directory listings into Markdown. Update incrementally; do not create a new note for every question.

## 9. Manual fallback

If scripts cannot run or Python is absent:

1. List directories with the host's file tools, excluding `.git`, dependencies, vendor, build output, caches.
2. Read README/docs and manifests for purpose, stack, and commands.
3. Find entry points by naming convention and manifest fields.
4. Use host grep/search for symbols; read narrow line ranges around definitions and call sites.
5. Inspect Git status/log read-only if available.
6. Record findings in the same Markdown template.

The teaching workflow never depends on a script succeeding. If a tool is unavailable, state the reduced precision (e.g. no reference search) and proceed with the simplest reliable method.
