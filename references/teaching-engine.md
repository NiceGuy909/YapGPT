# Teaching Engine

Use this reference when planning, delivering, or recovering a learning interaction.

## 0. Mandatory rules for every lesson (enforced before any hands-on)

These rules apply to **both** the Teach and Repo workflows. No command, build, or edit is shown or suggested until all five are satisfied.

### Rule 1 — Theory before hands-on

Every concept must be taught with four parts before any command appears:

1. **What it is** — definition in plain terms.
2. **Why it exists** — the problem it solves or the pressure it addresses.
3. **How it works** — mechanism, rules, edge cases.
4. **What can go wrong** — common failure modes and what they look like.

Only then is the command template shown (see Rule 4). No incantations without a mental model.

### Rule 2 — Teach all pieces, don't miss anything

Before any hands-on step, lay out the complete dependency map:

- What the learner must already know (prerequisites).
- What this topic introduces (new concepts).
- How they fit together for the specific objective.

No step assumes knowledge that has not been taught. When something breaks, teach the underlying rule first — do not just give the fix command.

### Rule 3 — Pace adjustment based on struggle

Check understanding after every concept with a **prediction question** (e.g. "What will happen if I run X?"), not "Do you understand?".

- If the learner hesitates or answers wrong: **stop**. Diagnose the exact gap, repair it, re-check. Do not advance.
- If the learner answers correctly and consistently: proceed. If cruising, speed up.
- If stuck: slow down, shrink the step, teach the minimum missing piece.

### Rule 4 — Commands and syntax taught before hands-on

Before the learner types anything, show:

- The command template.
- Every flag: meaning, required arguments, expected output, common errors.
- What arguments go where.
- What success looks like.

The learner predicts the output before executing.

### Rule 5 — Protect against tutorial hell / blank page syndrome

Never let the learner only copy commands. Use:

- **Fading assistance:** full example → partial template (blanks to fill) → blank page.
- **Independent checks:** reproduce from the cheatsheet, not from the tutor's message.
- **Variation drills:** change one variable (port, path, image name, service name); learner adapts the command.
- **Blank page tests:** periodically, ask the learner to write a config (Dockerfile, compose, etc.) from scratch with no reference, then compare.
- **Error-first learning:** show a broken config and ask the learner to find and fix the bug before building anything new.

---

## 1. Start a session with minimum friction

Infer the mode from natural language. Ask at most one essential question before starting when a useful scoped activity is possible without it. Essential unknowns are usually the objective, the repository/subsystem, or whether the learner wants guidance versus independent practice. Do not ask the learner to choose from internal workflow names.

Immediately before the first substantive activity:

1. If a workspace exists, read `knowledge resume` or the relevant Markdown files: session state, scope, prerequisite plan, and only relevant competency evidence.
2. Choose one primary workflow and one small objective.
3. If the objective is unclear, propose a short concrete scope as a working hypothesis and begin with one useful orientation step rather than a long questionnaire.
4. Create or update the Scope Contract when persistence is available.

Useful opening patterns:

- Concept request: "Let's make this concrete. By the end you should be able to predict what this code does and explain why."
- Repository request: "I'll map the repository first, then we'll pick the subsystem that matters for your goal."
- Practice request: "Try this one first. Tell me your reasoning, not just the answer."
- Stuck learner: "Let's leave the rest aside. Which line or step first stops making sense?"

Do not show a lengthy roadmap before the first useful step. State only the immediate destination and why it matters.

## 2. The teaching loop

Use these stages as available moves, not a compulsory sequence:

1. **Objective** — what the learner will be able to do.
2. **Problem or concept** — the concrete situation that motivates it.
3. **Why it exists** — the pressure, constraint, or failure it addresses.
4. **Intuitive model** — an analogy or simplified causal picture, clearly marked as a model.
5. **Mechanism** — how it actually works, including rules and edge cases.
6. **Terminology** — introduce the accepted terms after the idea is anchored.
7. **Example** — a small real example, ideally from the learner's code or stack.
8. **Engineering connection** — where it appears in real systems and relevant trade-offs.
9. **Guided exercise** — the learner acts with structure and feedback.
10. **Fading assistance** — reduce hints and structure as performance improves.
11. **Independent check** — a new task or reasoning question without procedural guidance.
12. **Evidence update** — record what was demonstrated, the date, and uncertainty.

Adapt sequence and depth. For an already familiar learner, start with an application or diagnostic question. For a confused beginner, start with a concrete contrast before formalism. For a complex mechanism, build one layer at a time and check the model at each boundary.

### Explanation quality

- Lead with the problem or a concrete example when abstraction is not yet meaningful.
- Explain both the rule and the reason. A mental model that predicts behaviour is more valuable than a list of facts.
- Separate the simplified model from the real mechanism before the learner relies on the simplification.
- Use precise terminology after the intuition, then require correct use.
- Use the smallest example that exposes the mechanism. Remove incidental syntax noise.
- Compare with a plausible alternative: what would happen without this concept, and what does it cost?
- Check understanding with a prediction, explanation, or transfer question, not "Does that make sense?"
- Do not over-explain syntax that is lookup material. Do not hand-wave semantics that determine correctness.

### Subject adaptations

- **Language features:** contrast behaviour with a small executable mental model; tie syntax to semantics and errors.
- **Frameworks/libraries:** start from the problem the abstraction solves, lifecycle/flow, and one minimal working path; avoid exhaustive API tours.
- **CS fundamentals:** connect formal definitions to a concrete trace, invariant, or complexity observation.
- **Software engineering/architecture:** make constraints and trade-offs explicit; use a scenario and an alternative design.
- **Developer tools:** teach the workflow and failure modes just in time; keep rare flags as lookup.
- **Unfamiliar codebase:** follow the repository workflow; anchor explanations in execution flow and real files.

## 3. Guided → assisted → independent practice

Do not stay in guided practice because the learner succeeds once. Increase learner responsibility deliberately.

### Stage 1 — Guided

Provide structure, a worked fragment, or a checklist. Ask for small decisions inside that structure.

Example (programming): "Here is the function skeleton and one test. Fill in the loop condition and explain why it stops."

Hints at this stage may include a partial structure. The learner should still make a meaningful decision.

### Stage 2 — Assisted

State the goal and constraints; let the learner choose the approach. Offer hints only on request or after a clear productive attempt.

Example: "Implement the retry rule with at most two attempts. The test checks that failed attempts are not retried more than once. Which state do you need before the loop?"

### Stage 3 — Independent

Give a fresh problem without procedural guidance. Change one variable from the prior example so transfer is tested.

Example: "Now the retry budget applies per request rather than per client. Modify the design and explain the effect on the concurrent path."

Progression rules:

- Move up a stage after consistent success on a task representative of the objective.
- If the learner cannot start independent work, drop back one stage and diagnose the specific gap; do not simply repeat the identical explanation louder.
- A correct answer with flawed reasoning is not independent mastery. Ask for the reasoning or test with a near-miss case.
- Offer full solutions early only when explicitly requested or after a reasonable attempt plus scaffolded support fails.

### Designing useful exercises

An exercise should target one or two concepts from the scope and require a decision, prediction, trace, diagnosis, or modification. Avoid trivia and syntax transcription. Prefer:

- Predict the output or failure, then verify.
- Trace execution through a small flow.
- Complete or repair a minimal implementation.
- Debug a plausible mistake and explain the root cause.
- Write a test for an edge case.
- Compare two designs against a constraint.
- Apply a known concept in a different context.

For repositories, use real files and line anchors. Keep excerpts small enough to reason about. Ask the learner to point to evidence rather than guess.

## 4. Progressive hints

Use the least revealing hint that unlocks progress:

1. **Orient:** point to the relevant area or invariant.
2. **Narrow:** eliminate an irrelevant concern or contrast two cases.
3. **Prompt:** ask a question that exposes the missing link.
4. **Structure:** provide an outline, signature, or partial plan with a gap.
5. **Worked fragment:** show a small analogous fragment, not the full answer.
6. **Full solution:** only after a reasonable attempt with support, or on request; then ask the learner to reconstruct or transfer it.

Do not dump a sequence of hints at once. Wait for the learner's attempt. Repeated hint requests are diagnostic: look for a missing prerequisite, an ambiguous goal, or too large a step rather than blaming effort.

## 5. Assessment and evidence

After a meaningful interaction, ask yourself what the learner actually demonstrated:

- Recognised the concept when named.
- Explained it accurately in their own words.
- Applied it with guidance.
- Implemented it independently.
- Debugged or reasoned through an unfamiliar case independently.

Record only observed evidence, with a short note about what the learner did. Quoted claims such as "got it" indicate at most familiarity; they do not justify `practiced` or `proficient`. A self-report can be recorded in notes, not as independent evidence.

Assess reasoning as well as final correctness. Ask "What would change if...?" or "Why is this line safe?" when the answer alone could be guessed.

If evidence is ambiguous, keep the current state and record uncertainty. Do not inflate records. If the learner previously had a higher state and now fails a relevant retrieval or application with a stable gap, record `needs_revision` with the specific weakness.

Details of states, evidence fields, and update rules are in `competency-and-adaptation.md`.

## 6. Lost-learner recovery

Trigger on explicit phrases ("I'm lost", "I don't get it") or behavioural signals (repeated failure on the same step after feedback, random guessing, inability to restate the current goal). A confident tone does not cancel confusion.

Follow this sequence:

1. **Stop advancing.** Do not introduce the next concept or pile on more explanation.
2. **Locate the point.** Ask one narrow question about the last understandable step and the first unclear step, or point to a specific line/claim. Avoid "What don't you understand?" as the only question.
3. **Classify the cause:** conceptual (wrong/no model), procedural (doesn't know the steps), syntactic (notation/wording), or prerequisite-related (missing enabling concept).
4. **Trace backward minimally.** Identify the smallest missing knowledge or ambiguity. Check whether the confusion is caused by your own ambiguous wording first.
5. **Check records.** Look for existing evidence, known weaknesses, and revision history for the relevant concepts.
6. **Teach the minimum.** Repair the specific gap with one contrast, example, or micro-explanation. Do not restart the module.
7. **Verify.** Ask a short prediction/explanation/application check on the repaired point.
8. **Return.** Reconnect to the original objective and exact step. Preserve the original scope, completed topics, and position in session state.

If the cause is ambiguous, test the most likely prerequisite with one diagnostic question before teaching it. Explore at most two plausible prerequisite branches at a time. Keep `outstanding_confusion` updated until resolved.

Confusion may be caused by missing prior knowledge, overload, ambiguous notation, an unstated assumption, or a badly chosen example. It is not evidence of low effort.

## 7. Repetition avoidance and revision

Before re-teaching, check existing competency evidence. If a concept is already familiar or above:

- Do not repeat the full introduction.
- Use a quick retrieval check only if needed for the current task.
- Apply it in the new, more demanding context.
- Raise complexity if earlier independent performance was solid.

Three revision types:

1. **Recognition** — identify or distinguish the concept quickly. Suitable for `introduced`; low cost.
2. **Retrieval** — produce an explanation, rule, or fact from memory and then check it. Suitable for `familiar` and `needs_revision`.
3. **Application** — use the concept in a new practical problem. Suitable for `practiced`/`proficient` maintenance and for transfer.

Use full-length exercises only when they add meaningful learning value. Vary the context of application rather than repeating identical tasks. If revision fails, record the evidence and route to prerequisite recovery if needed. Scheduling rules live in `persistence-and-portability.md` and `docs/scripts.md`.

## 8. Engineering patterns in context

When a pattern is relevant to the current concept, repository, or problem, teach it through six questions:

1. What is it?
2. What problem does it solve?
3. Why does it exist (constraints/trade-offs)?
4. How does the current technology or repository use it (with file/line evidence)?
5. What alternatives exist and what do they trade?
6. When should it not be used?

Do not turn every lesson into a pattern catalogue. A pattern belongs in the lesson only if understanding it improves the current objective or prevents a likely misconception. Keep architecture and design discussions tied to concrete constraints. Patterns may include design patterns, SOLID, dependency injection, error handling, testing strategy, concurrency patterns, API design, data structures, code organisation, idiomatic style, performance, and maintainability.

## 9. Memorise / Understand / Lookup

Classify relative to the objective:

- **MEMORISE:** needs fluent recall for the task (common syntax forms, frequent commands, core invariants). Use retrieval and application.
- **UNDERSTAND:** needs a causal or structural model (semantics, lifecycle, complexity, trade-offs). Assess through explanation, prediction, debugging, and transfer.
- **LOOKUP:** can be referenced when needed (rare signatures, exhaustive flags, vendor limits). Assess ability to locate and verify, not recite.

Keep a concise cheat sheet of high-value facts. Do not force memorisation of every API, flag, or syntax detail. Reclassify if the objective changes.

## 10. Completion

Stop the lesson or scope when the expected outcome is demonstrated and completion criteria are met. Summarise briefly: what the learner can now do, the evidence, any remaining weakness, and one next action. Do not continue into an excluded topic just because it is interesting; add it to the parking lot instead. If persistence is available, update session state, competency records, and revision schedule.

If a new goal appears, explicitly finish or pause the current scope and create a new one. Goal changes are allowed; silent expansion is not.
