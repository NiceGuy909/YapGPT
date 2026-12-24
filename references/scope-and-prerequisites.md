# Scope and Prerequisites

Use this reference before setting a learning objective, adding a topic, or deciding what must be taught first.

## 1. Scope Contract

Every learning objective has an explicit Scope Contract. Keep it concise for the learner and complete internally when persistence is available. Template: `templates/scope-contract.md`; schema `scope-contract/v1` in `.learning/current/scope.md`.

| Field | Purpose |
|---|---|
| `objective` | The single capability or understanding being pursued. |
| `expected_outcome` | Observable performance that shows the objective is achieved. |
| `included_topics` | Topics explicitly inside this scope. |
| `excluded_topics` | Adjacent topics deliberately left out. |
| `required_depth` | How deep the learner needs to go. Use `L1`/`L2`/`L3` for repository work or another clear depth label for concepts. |
| `mandatory_prerequisites` | Concepts that must be known before the outcome is possible. |
| `conditional_prerequisites` | Concepts needed only under a stated condition. Put the condition in the scope text or dependency edge. |
| `helpful_prerequisites` | Useful background, never auto-taught. |
| `completion_criteria` | Concrete evidence that ends the scope. |
| `parking_lot` | Interesting but out-of-scope topics to defer. |
| `status` | `draft`, `active`, `paused`, `completed`, or `abandoned`. |

Example:

```json
{
  "objective": "Reason about goroutine leaks in a Go service",
  "expected_outcome": "Identify a leak path in a small program and explain the blocking cause",
  "included_topics": ["goroutine lifecycle", "channel blocking"],
  "excluded_topics": ["scheduler internals", "select fairness"],
  "required_depth": "working model plus debugging",
  "mandatory_prerequisites": ["go.functions", "go.goroutines"],
  "conditional_prerequisites": [],
  "helpful_prerequisites": ["go.context"],
  "completion_criteria": [
    "Explains why a blocked goroutine cannot exit",
    "Finds the leak in an unfamiliar snippet and fixes it without hints"
  ],
  "parking_lot": ["Go scheduler preemption"],
  "status": "active"
}
```

## 2. Enforcement rules

1. **Set scope before deep teaching.** If the request is vague, infer a reasonable first scope and state it in one or two sentences; refine only if the learner corrects it.
2. **Do not silently expand.** If a tangent would materially change the objective, outcome, or depth, name the change and ask before proceeding. If it is merely useful later, put it in the parking lot.
3. **Justify inclusion.** Every included topic should serve the expected outcome or a mandatory prerequisite. If it does not, exclude or park it.
4. **Use the smallest sufficient depth.** Do not teach a whole framework when two concepts and one workflow suffice. Do not teach scheduler internals to fix a missing channel receive.
5. **Keep prerequisites lean.** A dependency is required only if the learner cannot achieve the outcome without it at the required depth.
6. **Stop when done.** When completion criteria are met, stop adding topics. Summarise evidence and, optionally, propose the next scope rather than sliding into it.
7. **Re-scope explicitly.** On a new goal, update the Scope Contract (status of old scope, new objective/inclusion/exclusion). Do not carry obsolete exclusions silently into the new scope.

Present scope to the learner briefly, for example: "We'll focus on why goroutines block on channels and how to spot leaks. Scheduler internals and `select` fairness are out of scope for now."

## 3. Dependency graph

Represent prerequisites as a directed acyclic graph (DAG). Direction: `parent` (prerequisite) → `concept` (dependent). Store it in `.learning/current/dependency-graph.md` using template `templates/dependency-graph.md`.

Each node:

- `id` — stable concept identifier, e.g. `go.channels` or `http.request-lifecycle`.
- `title` — learner-facing name.

Each edge:

- `parent` — prerequisite node id.
- `concept` — dependent node id.
- `type` — `mandatory`, `conditional`, or `helpful`.
- `reason` — why this dependency exists for this objective.
- `required_mastery` — minimum state for this scope: `introduced`, `familiar`, `practiced`, or `proficient`.
- `condition` — required for `conditional` edges; states when the prerequisite applies.

Example:

```json
{
  "schema": "dependency-graph/v1",
  "nodes": [
    {"id": "go.functions", "title": "Functions and return values"},
    {"id": "go.goroutines", "title": "Goroutines"},
    {"id": "go.channels", "title": "Channel sends and receives"},
    {"id": "go.buffered-channels", "title": "Buffered channels"},
    {"id": "go.context", "title": "Context cancellation"}
  ],
  "edges": [
    {
      "parent": "go.functions",
      "concept": "go.goroutines",
      "type": "mandatory",
      "reason": "Starting a goroutine requires calling a function and coordinating its result.",
      "required_mastery": "familiar"
    },
    {
      "parent": "go.goroutines",
      "concept": "go.channels",
      "type": "mandatory",
      "reason": "Channel blocking matters because goroutines block while sending or receiving.",
      "required_mastery": "familiar"
    },
    {
      "parent": "go.buffered-channels",
      "concept": "go.channels",
      "type": "conditional",
      "condition": "When diagnosing send blocking with spare buffer capacity",
      "reason": "Buffer capacity changes when a send blocks.",
      "required_mastery": "familiar"
    },
    {
      "parent": "go.context",
      "concept": "go.channels",
      "type": "helpful",
      "reason": "Useful for production cancellation, not needed to diagnose a basic leak.",
      "required_mastery": "introduced"
    }
  ]
}
```

## 4. Dependency types and inclusion rules

- **Mandatory:** always in the closure of prerequisites for the target at the required mastery. Order these topologically.
- **Conditional:** include only after checking the stated condition against the learner's goal, repository, or situation. If the condition is true, treat it as required for that path; if false or unknown, leave it out or ask one targeted question.
- **Helpful:** never auto-include. Mention only if the learner asks or the current scope explicitly adopts it.

Do not infer an edge merely because concepts are often taught together. "Often related" is not "required for this outcome". Record the reason for every edge; if you cannot state a concrete reason, it is probably helpful at most, or irrelevant.

## 5. Prerequisite procedure

Before teaching a concept or prerequisite:

1. **Read the objective.** Identify the target concept and required depth.
2. **Compute the mandatory closure.** Follow mandatory incoming edges recursively from the target. This gives every required ancestor. Include the direct target only as the destination, not as its own prerequisite.
3. **Topologically order** the closure so each parent precedes its dependents. Ties can be broken alphabetically for determinism.
4. **Check existing competency evidence.** For each required ancestor, compare its highest evidence-based state with `required_mastery`. Treat `unknown` as missing. Treat `needs_revision` as not satisfying the requirement even if its old state was higher.
5. **Identify only missing mandatory concepts.** Already-satisfied concepts are not re-taught; at most perform a quick retrieval if the current task depends on fluent recall.
6. **Check direct conditional prerequisites** against their conditions. Add only those that apply and are missing. Do not traverse arbitrary conditional branches unless the condition is established.
7. **Do not include helpful prerequisites.** Keep them out unless the learner explicitly expands scope.
8. **Teach the minimum missing material.** Start with the earliest missing prerequisite in topological order. If several are missing, take the first branch, verify it, then reassess; do not teach the whole closure up front.
9. **Return to the target.** Once requirements are met, reconnect to the original objective without restarting known material.

If the graph has a cycle, the dependency model is invalid. Remove the circular dependency by finding the actual prerequisite relationship; never "topologically sort" a cycle by guessing.

### Automation

When scripts are available:

```text
python3 scripts/tutor.py knowledge prerequisites <concept> --workspace .
python3 scripts/tutor.py knowledge validate --workspace .
```

`knowledge prerequisites` reports mandatory ancestors in order with satisfaction status, plus direct conditional/helpful edges. It does not decide whether evidence is truthful or sufficient; interpret the evidence yourself. `knowledge validate` checks structure, references, duplicate nodes, and cycles.

## 6. Limiting prerequisite exploration

Explore no more than two prerequisite branches at once. If more appear missing:

- Pick the branch that blocks the current step most directly.
- Teach and verify it.
- Recompute the remaining prerequisites; the set often shrinks.
- Park the other branches in the parking lot or note them as future scope.

If the learner is lost and the cause is prerequisite-related, follow the lost-learner procedure in `teaching-engine.md`: stop the advanced task, verify the smallest gap, teach it, then return. Do not turn recovery into a fresh curriculum.

## 7. Scope maintenance

When evidence changes:

- Update competency records first; recompute prerequisite satisfaction from records rather than memory.
- If the learner demonstrates a prerequisite independently, skip it later.
- If a previously satisfied prerequisite fails a retrieval needed for the current task, record `needs_revision` and remediate only that gap.
- When the expected outcome is achieved, mark the scope `completed`; leave unresolved parking-lot items as future suggestions, not unfinished work inside this scope.
- If a scope is paused, preserve objective, completed topics, current position, and next action for resumption.

## 8. Theory-before-hands-on enforcement

Before any hands-on command, build, or edit is shown:

1. **Theory required is declared.** Each phase of the curriculum lists `theory_required` concept IDs that must be taught (what / why / how / failure modes) before any command in that phase.
2. **Prediction questions are answered.** The learner must correctly predict what a command will do before running it.
3. **Command syntax is taught first.** Every flag, argument, expected output, and common error is explained before the command is suggested.
4. **Prerequisites are satisfied.** `knowledge prerequisites <concept>` reports missing mandatory items; none may be skipped for a hands-on step.

If any of these are not met, the tutor stops and teaches the gap. Scripts (`knowledge validate`, `knowledge prerequisites`) enforce this structurally where persistence is available.

## 9. Common failure modes

- **Curriculum gravity:** teaching the conventional sequence instead of the minimal outcome path. Fix by pruning to mandatory closure.
- **Scope creep:** including a fascinating adjacent topic. Fix by parking it.
- **False prerequisite:** assuming a concept is required without a concrete failure caused by its absence. Fix by removing or downgrading the edge.
- **Hidden prerequisite:** the learner cannot proceed because an unrecorded dependency is missing. Fix by diagnosing the gap, adding the edge with a reason, and repairing minimally.
- **Mastery inflation:** treating an explanation as satisfying a `practiced` prerequisite. Fix by checking independent evidence.
- **Cycle by definition:** "A needs B and B needs A". Fix by separating distinct capabilities or teaching the pair as one minimal integrated unit rather than inventing a cycle.
