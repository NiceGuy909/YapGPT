# Scripts Reference

`scripts/tutor.py` is an optional deterministic CLI for the `adaptive-learning-tutor` Skill. It has no third-party dependencies and runs on Python 3.10+. If Python is unavailable in the host, the Skill still works by following `SKILL.md`, the references, and the Markdown templates manually.

The scripts never decide whether a learner understands something. They validate structure, order prerequisites, compute revision schedules, inspect repository files as read-only data, cache indexes, and enforce output budgets. Semantic teaching decisions belong to the invoking agent.

## Invocation

```bash
python3 scripts/tutor.py [--version] <group> <command> [options]
```

Groups:

- `repo` — repository acquisition and intelligence
- `knowledge` — persistent Markdown learning state
- `retention` — deterministic revision scheduling

Every command supports `--format {json,text}` and `--budget N`. The default format is JSON. JSON output uses compact UTF-8 and has the shape:

```json
{
  "schema": "repo-snapshot/v1",
  "data": { "...": "command payload" },
  "_meta": {
    "budget_chars": 12000,
    "truncated": false,
    "omissions": [],
    "estimate_note": "approx tokens = chars/4; not tokenizer-measured",
    "estimated_tokens_approx": 1234
  }
}
```

## Budgets and omissions

- `--budget` is the maximum JSON output in UTF-8 characters, including the trailing newline. Minimum accepted value is `240`; command defaults are typically 4000–12000.
- If output exceeds the budget, `_meta.truncated` becomes `true` and `_meta.omissions` records exactly what was removed:
  - `{"path": "data", "dropped_keys": [...]}` for optional top-level fields dropped largest-first.
  - `{"path": "data.<field>", "kept": N, "original": M}` for shortened lists.
  - `{"path": "...", "kept_chars": N, "original_chars": M, "text_truncated": true}` for clipped long strings, which include a visible ` … [truncated to fit budget]` marker.
- Protected fields are retained; if protected content alone cannot fit, the command exits with code 2 and a `tutor-error/v1` JSON error suggesting a larger budget.
- `estimated_tokens_approx` is an explicit `chars/4` approximation, not a tokenizer measurement. Do not present it as measured token savings.
- `--format text` renders a compact human summary; JSON-mode budget guarantees are defined on JSON output.

## Errors and exit codes

- `0` — success
- `2` — expected user-facing error (`TutorError` or argument error), reported as a `tutor-error/v1` JSON object on stderr (for example `{"schema":"tutor-error/v1","error":"..."}`) or argparse usage text
- Unexpected internal failures are not hidden.

## `repo` — repository intelligence

All repository commands take `--repo PATH` and read files as data. They never execute repository code, project scripts, package managers, builds, or tests. Optional flags common to indexed commands:

- `--workspace PATH` — workspace holding `.learning/cache/repo/` (default: current directory)
- `--no-cache` — neither read nor write the repository index cache
- `--refresh` — ignore a cached index and rebuild it
- `--max-files N` — cap indexed files (default 2000)

### `repo acquire SOURCE [--dest DIR] [--name NAME]`

- If `SOURCE` is an existing local directory, returns `"kind": "local"` with its resolved path, branch, and HEAD. Nothing is copied or modified.
- Otherwise, treats `SOURCE` as a public remote URL (HTTPS, SSH, Git, `file://`, or `user@host:path` style ending in `.git`) and requires `--dest` pointing to a **new, non-existing** directory. Performs `git clone --depth 1` and reports `"kind": "remote"`, the destination, branch, and commit. Destructive or overwriting clone operations are refused.
- No authentication prompt is attempted (`GIT_TERMINAL_PROMPT=0`).

### `repo snapshot`

L1 overview: repository name/path/Git summary, top languages by file/byte share, heuristic framework indicators, manifest paths, entry points, top-level layout, test overview, documentation list, config files, and indexing statistics. Default budget: 12000.

### `repo map`

Compact L1/L2 map: directory groups, file boundaries/exports/imports heuristics, entry points, documentation pages, test files, config files, and language/framework summary. Default budget: 12000.

### `repo search QUERY [--literal] [--ignore-case] [--glob GLOB] [--limit N]`

Searches indexed text files for a regular expression (or literal text with `--literal`). Uses `rg --json` when ripgrep is available, otherwise a deterministic Python matcher. Returns path, line number, column, and matched line preview; skips binary/large/ignored paths. Default budget: 6000.

### `repo symbols [SYMBOL_QUERY] [--kind KIND] [--file SUBSTRING] [--limit N]`

Returns heuristically extracted function, class, type, and similar definitions with file, line, enclosing context, and signature. Exact or substring filtering is case-insensitive. Heuristics are labeled `heuristic-v1` and can miss dynamic or generated definitions. Default budget: 8000.

### `repo context SYMBOL [--file SUBSTRING] [--before N] [--after N] [--no-refs] [--ref-limit N]`

L3 targeted retrieval: locates the best matching symbol (exact name preferred), extracts its definition block plus surrounding lines, and adds up to `--ref-limit` textual references. `--no-refs` skips the reference search. Long code can be clipped only with an explicit omission record and visible marker. Default budget: 8000.

### `repo deps [--file SUBSTRING]`

Parses common manifests and imports heuristically: declared dependencies by ecosystem, manifest lists, detected frameworks with evidence/confidence, and an import summary. Python `setup.py` is parsed only for literal requirement strings; it is never executed. Default budget: 10000.

### `repo tests [--for PATH]`

Discovers likely test files, heuristic test frameworks, and suggested commands. Commands are **suggestions only** and are never executed. With `--for`, prioritizes tests related to a source path. Default budget: 8000.

### `repo git [--log N] [--changed-limit N]`

Read-only Git context: branch, HEAD, dirty state, short status, changed files, and recent commits. Reports non-Git directories cleanly. Default budget: 6000.

### Repository index and cache

- Indexed commands share a repository index cached at `<workspace>/.learning/cache/repo/<sha256(repo)[:16]>-<name>.json`.
- The cache key and fingerprint include `--max-files` and tool version/index options, so different caps do not collide.
- For Git repositories the fingerprint uses HEAD, porcelain status, and hashes of changed/untracked content. For non-Git directories it uses path, size, and mtime metadata.
- `_meta.cache` reports `enabled`, `hit`, `stale`, `file`, `fingerprint`, `strategy`, and whether it was `written`. Stale entries are rebuilt. `--no-cache` never reads or writes; `--refresh` forces a rebuild.
- Ignored directories include `.git`, `.hg`, `.svn`, `.learning`, `node_modules`, `vendor`, `dist`, `build`, `target`, coverage/cache directories, and similar generated locations. Large or binary files are skipped from symbol extraction.

## `knowledge` — persistent Markdown state

Common options: `--workspace PATH` (default `.`) and `--learner-dir PATH` (default platform data directory or `ADAPTIVE_TUTOR_LEARNER_DIR`).

Markdown records contain one fenced block:

````markdown
# Human-readable notes

```json learning-data
{
  "schema": "scope-contract/v1"
}
```
````

The JSON block is authoritative for machine checks; surrounding Markdown remains readable and editable. No YAML parser is required.

### `knowledge init`

Creates the project `.learning/` tree and global learner files from `templates/` without overwriting anything that already exists. Returns created and skipped paths plus any warning if global storage is unavailable. Project files include:

- `.learning/current/scope.md`
- `.learning/current/dependency-graph.md`
- `.learning/current/session-state.md`
- `.learning/competencies.md`
- `.learning/retention/cheat-sheet.md`
- `.learning/retention/memorise-understand-lookup.md`
- `.learning/retention/revision-queue.md`
- `.learning/resources/resource-map.md`
- empty `.learning/knowledge/{concepts,engineering-patterns,repository-notes}/`, `exports/`, `cache/`

Global files (default platform data directory or `--learner-dir`): `profile.md`, `competencies.md` (`"scope": "global"`), `teaching-preferences.md`, `cheat-sheet.md`, `revision-queue.md`.

### `knowledge validate`

Deterministically validates known project/global records, schemas, dates, allowed values, cross-references, and JSON structure. Reports errors and warnings with file paths and JSON paths. Exits 0 with `valid: false` for document-level problems; exits 2 for unreadable/invalid root workspace or CLI errors. Validation is structural, not pedagogical.

### `knowledge index`

Scans Markdown notes under `.learning/` (excluding `cache/`, `exports/`, and `_index.json`) and the global learner directory to build a compact summary index at `.learning/knowledge/_index.json`: title, summary, headings, concepts, schema, and last-verified metadata. Index entries contain summaries only, not full note bodies. Reports cache hit/miss and invalidates when note fingerprints change.

### `knowledge prerequisites CONCEPT`

Reads the dependency graph, checks evidence from merged project/global competencies, and returns the minimal missing mandatory prerequisite set in topological order for `CONCEPT`. Conditional prerequisites are included only when their recorded condition applies; helpful prerequisites are informational and never forced. Filters out prerequisites whose recorded state already meets `required_mastery`. Invalid graphs (including cycles) are rejected during validation or command execution.

### `knowledge resume [--passport PATH]`

Without `--passport`, assembles compact continuation context from the project workspace and global learner state: objective, scope brief, current session, completed topics, prioritized competency summaries, prerequisite counts, relevant note summaries, due revisions, next action, and guidance. If no project workspace exists, returns `initialized: false` and a fallback note.

With `--passport`, resumes from an exported `learning-passport/v1` Markdown file, even when the original workspace no longer exists. The passport is compacted (for example, graph prose and queue priority math are dropped, redundant fields removed) to preserve portability. Default budget: 6000.

### `knowledge passport [--output PATH]`

Exports `.learning/exports/learning-passport.md` by default. Contains human-readable sections for scope/exclusions, session, competency distinctions (explained/recognised, guided, independently demonstrated, uncertain/needs revision), evidence ledger, known weaknesses, revision queue, repository knowledge, resources, engineering patterns, and a `learning-passport/v1` JSON block. Exits 2 if project learning state is missing. Default budget: 4000 (budget applies to CLI JSON report, not the passport file itself).

## `retention` — revision scheduling

### `retention schedule [--today YYYY-MM-DD] [--write]`

Loads merged competencies and computes a deterministic revision schedule using recorded states, confidence, weaknesses, and `last_demonstrated` dates. Returns due items, upcoming items, skipped entries with reasons, and a rendered queue. `--write` also updates `.learning/retention/revision-queue.md`; if the project workspace is missing, it reports `written: false` and a note instead of creating files silently. Default budget: 10000.

Base intervals (days): introduced 1, familiar 3, practiced 7, proficient 21, needs_revision 1. Multipliers: confidence low 0.6 / medium 1.0 / high 1.25; any recorded weakness multiplies by 0.75; result rounds and is at least 1 day. Priority rises with overdue days, lower states, lower confidence, and weaknesses. Revision type maps introduced → recognition, familiar/needs_revision → retrieval, practiced/proficient → application. Scheduling never changes competency states; evidence updates are semantic decisions recorded by the agent.

## Related docs

- [Architecture](architecture.md)
- [Portability](portability.md)
- [Performance](performance.md)
- [Examples](examples.md)
