# Examples

The learner never has to choose a workflow or invoke scripts. These examples show how the Skill routes natural requests, what it records, and which optional commands help. Wording is illustrative; the host agent adapts to the learner.

## 1. Interactive Learning

**Learner:** "Teach me Python decorators. I get the syntax but not closures."

**Routing:** `interactive-learning`. The Skill first checks for existing records, then makes a small Scope Contract. It does not lecture through every detail of Python functions.

**Possible Scope Contract:**

- Objective: Understand and write decorators using closures
- Expected outcome: Write a timing decorator and explain the wrapper
- Included topics: functions as objects, closures, decorator syntax, wrappers
- Excluded topics: async decorators, class-based decorators
- Required depth: working model + independent implementation
- Mandatory prerequisites: functions as objects, closures
- Completion criteria: explains `*args/**kwargs` flow, writes and debugs a timing decorator independently
- Parking lot: class-based decorators

**Teaching loop:** Ask the learner to predict how assigning a function to a variable behaves, demonstrate a closure, elicit why the wrapper needs `*args, **kwargs`, then assign a guided timing-decorator exercise. After a correct independent implementation, record `applies_with_guidance`/`implements_independently` evidence appropriately; an initial explanation alone sets at most `familiar`, not `practiced`.

**Optional commands:**

```bash
python3 scripts/tutor.py knowledge init --workspace ./python-notes
python3 scripts/tutor.py knowledge validate --workspace ./python-notes
```

## 2. Repository Case Study

**Learner:** "Help me understand how this repository handles requests."

**Routing:** `repository-case-study` at L1 first. The Skill does not start by reading every file or proposing architecture changes.

**First move:** Use `repo snapshot` and `repo map` (if scripts are available) or host read tools manually to orient: languages, manifests, entry points, tests, top-level layout. Then scope one subsystem, for example "HTTP request routing in `src/server`" at L2.

```bash
python3 scripts/tutor.py repo snapshot --repo . --workspace .
python3 scripts/tutor.py repo map --repo . --workspace .
python3 scripts/tutor.py repo symbols handle_request --repo . --workspace .
python3 scripts/tutor.py repo context handle_request --repo . --file src/server --workspace .
```

**Teaching result:** Learner can trace the request flow, locate the relevant code, and explain one design decision with trade-offs. Repository notes are saved in `.learning/knowledge/repository-notes/` with `last_verified_commit` and uncertainties. If the learner wants just a file tour, L1 is enough; L3 is reserved for a concrete contribution task.

## 3. Practice

**Learner:** "Give me exercises on closures."

**Routing:** `practice`. The Skill chooses the stage on the ladder from evidence:

- **Stage 1 — Guided:** Complete a mostly filled example with one decision.
- **Stage 2 — Assisted:** Solve a new problem with progressive hints available.
- **Stage 3 — Independent:** Solve a fresh problem with no step-by-step structure.

**Example task (Stage 3):** "Write a `once(fn)` decorator that runs `fn` only once and returns the cached result on later calls. Show the test cases you would use." A correct answer with flawed reasoning (for example, not handling arguments or returning an inner function incorrectly) is not independent mastery; the Skill diagnoses the reasoning gap and records evidence honestly.

**Optional retention check:**

```bash
python3 scripts/tutor.py retention schedule --workspace . --today 2026-12-19
```

## 4. Contribution Readiness

**Learner:** "I want to add rate limiting to the API. Am I ready to work on this repo?"

**Routing:** `contribution-readiness`. The Skill verifies readiness from evidence rather than assuming repo familiarity equals contribution ability: language/tooling basics, build/test understanding, relevant subsystem knowledge via repository notes, and ability to locate/read/debug the target area.

**Example readiness check:**

- Can the learner explain the API request path and where middleware belongs? Evidence: independent explanation with code locations.
- Can they identify existing tests and state the command to run them (without the Skill executing them during discovery)? Evidence: accurate test map and prediction.
- Have they independently made an equivalent small change in a toy or real module? Evidence: `implements_independently` or `debugs_independently`.
- Gaps: e.g., unfamiliarity with the project's async context handling → teach that minimum before the contribution task.

**L3 targeted repository work:**

```bash
python3 scripts/tutor.py repo tests --repo . --for src/api/middleware.py --workspace .
python3 scripts/tutor.py repo context RateLimiter --repo . --file src/api --workspace .
```

## 5. Prerequisite Recovery (Lost Learner)

**Learner:** "Wait, I don't understand why the goroutine leaks even after we close the channel."

**Routing:** `lost-learner-recovery`. The Skill stops advancing. It locates the point of confusion (receivers vs senders, buffered vs unbuffered sends, missing cancellation), classifies the cause as conceptual/procedural/syntactic/prerequisite, checks evidence records, and teaches the smallest missing idea—for example, blocking semantics of an unbuffered send—before verifying and returning to the original leak task.

**Session state preserved:**

- Objective: reason about goroutine leaks in a Go service (unchanged)
- Outstanding confusion: "Why does an unbuffered send block before the receiver runs?"
- Next action: verify channel blocking with a prediction, then return to the leak task

```bash
python3 scripts/tutor.py knowledge prerequisites go.leaks --workspace . --learner-dir /path/to/global-learner
python3 scripts/tutor.py knowledge resume --workspace . --budget 6000
```

The prerequisite command returns only missing mandatory prerequisites in topological order, skipping concepts the learner already demonstrated. The Skill does not restart the entire Go module.

## 6. Revision and Portable Handoff

**Learner:** "Review what I learned last week. I'm switching to another agent on my laptop."

**Routing:** `revision`. The Skill checks due items from the revision schedule and uses the least intensive effective type: recognition for introduced items, retrieval for familiar/needs_revision items, application for practiced/proficient items. It avoids full-length re-teaching when a quick retrieval question is enough.

```bash
python3 scripts/tutor.py retention schedule --workspace . --write --today 2026-12-19
python3 scripts/tutor.py knowledge passport --workspace .
```

The exported `.learning/exports/learning-passport.md` includes human-readable sections and a `learning-passport/v1` JSON block. On the other machine (even without the project checkout), the receiving agent can use:

```bash
python3 scripts/tutor.py knowledge resume --passport learning-passport.md --budget 6000
```

The resumed context keeps the objective, session confusion, completed topics, competency distinctions, compact prerequisite graph, repository knowledge maps, resources, weaknesses, and revision queue, but never claims mastery from the passport alone. It asks for fresh evidence before raising any competency state.

## Host without scripts or file writes

**Learner:** "Teach me Big-O notation."

The agent loads `references/teaching-engine.md` only as needed, asks a diagnostic question, states a concise scope in conversation, teaches with examples and practice, and keeps an in-session record of evidence. It does not say it saved files or ran scripts. If the learner asks to resume later, it explains that persistence depends on the host and suggests enabling file writes or copying a Markdown summary into a file manually.
