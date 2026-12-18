# Persistence, Portability and Resources

Use this reference when saving learning state, resuming, transferring context, mapping resources, or handling missing host capabilities.

## 1. Storage model

Markdown is the authoritative, portable format. Optional scripts parse a single fenced block per file:

````markdown
```json learning-data
{ "schema": "competency-registry/v1", "...": "..." }
```
````

Keep human explanation around the block. The JSON block is structured metadata, not a hidden database. Never store secrets or unrelated user data.

### Project workspace

```text
<project>/.learning/
├── current/
│   ├── scope.md                 # scope-contract/v1
│   ├── dependency-graph.md      # dependency-graph/v1
│   └── session-state.md         # session-state/v1
├── competencies.md              # competency-registry/v1, scope project
├── knowledge/
│   ├── _index.json              # generated note index; safe to delete
│   ├── concepts/                # concept notes and summaries
│   ├── engineering-patterns/    # pattern notes tied to real problems
│   └── repository-notes/        # repository-map/v1 and subsystem notes
├── retention/
│   ├── cheat-sheet.md
│   ├── memorise-understand-lookup.md
│   └── revision-queue.md        # generated on request, or maintained manually
├── resources/
│   └── resource-map.md          # resource-map/v1
├── exports/
│   └── learning-passport.md     # portable handoff, generated on request
└── cache/
    └── repo/                    # regenerable Git/content-aware index cache
```

`<project>` is the learning workspace: usually the repository being studied, or another directory if the learner wants notes kept outside it. Project state includes repository architecture, subsystem findings, project-specific competency applications, conventions, tests, scope, and session.

### Global learner knowledge

Default location:

- Linux: `${XDG_DATA_HOME:-~/.local/share}/adaptive-learning-tutor/learner`
- macOS: `~/Library/Application Support/adaptive-learning-tutor/learner`
- Windows: `%LOCALAPPDATA%\adaptive-learning-tutor\learner`
- Override: `ADAPTIVE_TUTOR_LEARNER_DIR` or CLI `--learner-dir`

```text
<learner-dir>/
├── profile.md                # learner-profile/v1 (minimal; no sensitive data)
├── competencies.md           # competency-registry/v1, scope global
├── teaching-preferences.md   # teaching-preferences/v1
├── cheat-sheet.md            # concise high-value recall
└── revision-queue.md         # optional global queue
```

Global state contains general competencies, observed teaching effectiveness, preferences, recurring difficulties, cross-project cheat sheets, and revision items. Do not put repository architecture or project-only facts here. Do not duplicate a global competency into project state merely for convenience; add a project record only when it carries project-specific application or evidence.

When project and global registries share a concept id, `knowledge` tools merge them in memory: evidence is combined, the higher evidence-supported state wins (project wins ties), confidence takes the stronger value, and the latest demonstration date is kept. The source lists remain attached.

### Initialize and validate

```text
python3 scripts/tutor.py knowledge init --workspace . [--learner-dir PATH]
python3 scripts/tutor.py knowledge validate --workspace . [--learner-dir PATH]
```

`init` never overwrites existing files; it reports `created` and `skipped_existing`. It creates the required records from `templates/` and empty knowledge directories. If the global directory is unwritable, project state is still created and a warning is returned.

Sensitive projects: do not create `.learning/` inside a repository if committing notes would leak private information or violate policy. Use an external workspace/cache directory and ask before changing version-control configuration.

## 2. Knowledge maintenance

- Update files incrementally at meaningful milestones, not after every message.
- Keep one concept per note when a note is needed; avoid creating a file for a single short exchange.
- Summarise rather than copying large sources. Preserve file/line anchors and commit ids for repository facts.
- Separate observed facts from inferred assumptions. Put assumptions under `uncertainties`.
- Record evidence dates; invalidate or re-verify repository notes when source at the recorded commit changes.
- Retrieve only what the current objective needs: `knowledge resume` selects session/scope, competency summaries, due items, and relevant note summaries via index scoring. It does not dump all knowledge files.
- When an index exists, it is reused only if the current Markdown files' hashes and sizes still match. Otherwise it is rebuilt and cached. Index entries contain title/summary/schema/concepts, not full note bodies.
- Never overwrite unrelated user files. Generated files (`_index.json`, queue, passport) are safe to regenerate; user-authored notes are not.

## 3. Session recovery

When resuming without a passport:

1. Read `.learning/current/session-state.md` and `scope.md` (or run `knowledge resume`).
2. Retrieve only relevant competency records and due revisions (the resume output includes summaries and queue).
3. Load relevant note summaries; open a full note only if its summary is relevant.
4. Identify the last meaningful activity, unresolved confusion, and `next_action`.
5. Continue from that point. Do not restart completed topics unless revision evidence requires it.
6. Verify retained understanding with a fresh check when the state is old or confidence is low.

`knowledge resume` returns `initialized: false` with guidance when no project workspace exists. Do not fail the learning interaction; continue in-session and explain the persistence limitation.

Example:

```text
python3 scripts/tutor.py knowledge resume --workspace . --budget 6000
```

If the project has no state but a Learning Passport exists, resume from the passport:

```text
python3 scripts/tutor.py knowledge resume --passport /path/to/learning-passport.md --budget 5000
```

## 4. Learning Passport

Export on request or before handing off to another agent:

```text
python3 scripts/tutor.py knowledge passport --workspace . [--output exports/learning-passport.md]
```

The exported Markdown contains human sections plus one compact `learning-passport/v1` JSON block. It is self-contained enough for another compatible tutor to continue. It records:

- Objective, scope, exclusions, completion criteria, parking lot, status.
- Session phase, completed topics, outstanding confusion, last activity, next action.
- Competencies with state, confidence, evidence details/dates, sources, weaknesses, revision method.
- Clear distinctions:
  - explained/recognised only,
  - practised with guidance but no independent evidence,
  - demonstrated independently,
  - uncertain or needs revision.
- Prerequisite nodes/edges.
- Engineering-pattern note summaries.
- Repository maps/notes and last-verified commit.
- Known weaknesses, revision queue, resources and access status.
- Uncertainties and handoff rules.

Completed topics are listed separately from independent competence. A recipient agent must re-check evidence and use fresh tasks before promoting competency. The passport contains evidence summaries and note references; if it references repository notes not embedded in full, transfer those Markdown files too or let the receiving agent inspect the repository at the recorded commit.

Portability requires no host-specific field. Keep any host-specific installation notes in docs, not in the passport.

## 5. Resource alignment

When web/research tools are permitted and available, map resources to specific concepts and depth:

1. Official documentation.
2. Official tutorials.
3. Established textbooks.
4. Reputable courses.
5. Real-world repositories.
6. Technical articles.

Record in `.learning/resources/resource-map.md` (`resource-map/v1`): name, source/publisher, location or URL, kind, relevant section/chapter, concepts covered, depth, coverage gaps, and access status (`accessed`, `not-accessed`, or `unavailable`) with accessed date if any.

Rules:

- Use a section, not "read the whole book/course", unless the learner explicitly wants the whole resource.
- Use resources for gaps and verification; supplement them with targeted teaching and practice.
- Never claim to have accessed or consulted a resource you did not retrieve.
- Without browsing, use existing knowledge and mark current/version-sensitive claims as unverified. Do not invent citations.
- A resource marked `not-accessed` is a recommendation, not evidence of content.

## 6. Revision scheduling

The scheduler in `retention schedule` is deterministic and only recommends timing/type from stored states, confidence, and weaknesses. It never changes states or decides understanding.

```text
python3 scripts/tutor.py retention schedule --workspace . --today 2026-12-19 --write
```

The queue output is budgeted JSON; `--write` also renders `.learning/retention/revision-queue.md`. Without scripts, use the base intervals in `docs/scripts.md` or rely on the due items already present in session state. Do not mechanically interrupt a productive session for every due item; integrate revision when it serves the current objective.

## 7. Scripts, capabilities and fallbacks

Before using scripts:

1. Locate this Skill directory; scripts live in `scripts/`.
2. Check that `python3` (or `python`) exists and can run `scripts/tutor.py --version`.
3. Check optional tools: `git` for Git/acquire features, `rg` for faster search (Python search fallback exists).
4. Check whether the host permits executing scripts and writing the workspace/cache.

Fallback matrix:

| Unavailable capability | Behaviour |
|---|---|
| Scripts / Python | Use host read/search/write tools and the Markdown templates; order prerequisites manually; schedule revisions from dates. All teaching rules remain in force. |
| Git | Inspect existing files only; no commit/branch cache key. Note reduced Git intelligence. |
| ripgrep | Scripts fall back to Python regex search over indexed files. |
| Network / clone permission | Use a local checkout; otherwise explain the limitation. Never pretend a remote repo was inspected. |
| Project write access | Keep state in conversation; state that persistence is unavailable. Optionally ask for a writable external workspace. |
| Global learner directory | Continue with project state or in-session state; do not fail the lesson. |
| Web/research tools | Use existing knowledge; mark version-sensitive facts as unverified and do not fabricate sources. |
| Tool execution permission | Do not bypass it. Ask the learner to run scripts/commands only if appropriate; never claim you ran them. |

Scripts are optional accelerators, not a runtime requirement of the Skill.

## 8. Host independence

The Skill is a directory containing `SKILL.md`, references, templates, docs, scripts and tests. Its name/id is portable (`adaptive-learning-tutor`). Host-specific discovery locations, tool names, and permission models are not embedded in teaching logic.

When installing into a host:

- Place or symlink the directory so its `SKILL.md` is discoverable under the ID `adaptive-learning-tutor` (some hosts use `skills/<id>/SKILL.md`, others `.opencode/skills/<id>/` or `.agents/skills/<id>/`).
- If the host requires a different frontmatter key, keep `name` and `description` intact and adapt only the host-specific metadata documented in `docs/portability.md`.
- Pass workspace/learner paths explicitly when the host's working directory differs from the learning workspace.

Never assume the host's tools, model, filesystem layout, network, or permission policy. Probe through available capabilities and state limitations.

## 9. Portability and integrity checklist

Before ending a session where persistence is available:

- Scope and session state reflect the real current objective, position, and next action.
- New evidence is recorded with dates and types; states do not exceed evidence.
- Prerequisites still missing are recorded; parking lot holds deferred topics.
- Revisions scheduled or noted; cheat sheet updated only with high-value recall items.
- Repository findings include verified commit/paths and label uncertainties.
- If handing off, export a fresh passport and confirm the JSON block parses (`knowledge validate`).
