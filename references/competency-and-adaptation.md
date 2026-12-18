# Competency and Adaptation

Use this reference when recording evidence, deciding whether to re-teach, or adapting teaching style.

## 1. Competency states

| State | Meaning | Minimum evidence expectation |
|---|---|---|
| `unknown` | No useful evidence; omitted from records in practice. | None. |
| `introduced` | Has encountered the idea with support; can recognise it when prompted. | Recognition or an explanation with heavy support. |
| `familiar` | Can explain the idea or use it in a familiar situation with little help. | Accurate explanation or guided application. |
| `practiced` | Can implement/apply it successfully with reasonable independence. | At least one independently implemented or independently debugged task. |
| `proficient` | Can apply, debug, and reason independently across varied or unfamiliar cases. | Multiple independent evidence types/contexts; can explain trade-offs and transfer. |
| `needs_revision` | Previously learned, but recent evidence shows a gap, forgetting, or fragile understanding. | A failed retrieval/application or observed misconception, with the weakness recorded. |

States are evidence summaries, not permanent labels. `needs_revision` records a current problem; it does not erase history. For prerequisite satisfaction, `needs_revision` never satisfies a requirement, regardless of the old state.

## 2. Evidence types

Record concrete demonstrations in `evidence`:

- `recognizes` — identifies the concept or distinguishes it from a distractor.
- `explains` — gives an accurate causal/structural explanation in their own words.
- `applies_with_guidance` — uses it correctly with hints, scaffold, or structure.
- `implements_independently` — builds or modifies it correctly with no procedural guidance.
- `debugs_independently` — diagnoses or reasons through an unfamiliar failing case without procedural guidance.

Each evidence item has a `type`, ISO `date`, optional `note`, and optional `source` (for example a file or exercise). The note should record what the learner actually did and any important limitation.

“Understood”, “makes sense”, or repeating your explanation back verbatim is not independent evidence. It can at most support `introduced`/`familiar` when paired with an accurate paraphrase. Never mark `practiced` or `proficient` solely because the learner says they understand or because the lesson was delivered.

## 3. Updating a record

Use this procedure after a meaningful check, not after every message:

1. **Describe the observation.** What did the learner do, with how much help, and what remained weak?
2. **Classify the strongest evidence type.** Do not upgrade because of time spent or content covered.
3. **Choose the state.** Use the lowest state supported by the evidence. Promotion requires the minimum independent evidence above; a single correct answer may be insufficient for `proficient`.
4. **Update the date.** `last_demonstrated` is the most recent evidence date.
5. **Set confidence.** `low`, `medium`, or `high` reflects strength/recency/consistency of evidence, not learner personality.
6. **Record weaknesses.** Be specific and observable, e.g. "confuses buffered send blocking when buffer is full".
7. **Write a revision method.** A concrete action, e.g. "Trace two channel scenarios and predict which send blocks".
8. **Set revision timing.** Leave scheduling to the deterministic scheduler or manual state rule; never let the scheduler decide understanding.

If evidence conflicts, prefer the most recent independent demonstration for the current weak spot and record `needs_revision` if the gap is meaningful. Do not lower unrelated concepts.

A failed retrieval does not always mean regression. If it is the first struggle after strong independent evidence, record the failure note and a short review; set `needs_revision` when the failure indicates a real, relevant gap or repeated fragility.

## 4. Repetition avoidance

Before teaching a known concept again:

- Check the registry and source of evidence.
- If the learner is `familiar` or above and the current task only needs the concept, do not repeat the full explanation. Apply it in the new context.
- If fluency matters and the evidence is old or low-confidence, start with a brief retrieval check instead of a lecture.
- If the learner succeeds, raise task complexity or combine it with another concept.
- If the learner fails, follow lost-learner recovery and determine the exact gap before re-teaching.

Match revision intensity to purpose:

| Revision type | Use when | Example |
|---|---|---|
| Recognition | `introduced`, quick reactivation | "Which of these two operations blocks?" |
| Retrieval | `familiar`, maintenance, `needs_revision` | "Explain from memory why this send blocks, then check." |
| Application | `practiced`/`proficient` maintenance, transfer | "Modify this pipeline so cancellation cannot leave a sender stuck." |

Avoid full-length exercises for concepts with strong independent evidence unless the exercise adds a new context or meaningful integration. Avoid testing the same concept repeatedly in one session after independent success.

## 5. Adaptation model

The system learns how this learner learns effectively from interaction outcomes. Do not ask the learner to pick a learning style during setup.

Track two distinct records:

- **Preference** (`kind: "preference"`): what the learner says they enjoy or want.
- **Effectiveness** (`kind: "effectiveness"`): what observations show improved understanding, transfer, or retention.

A preference can guide presentation, but it is not proof of learning effectiveness. For example, a learner may prefer abstract explanations while repeatedly performing better after a concrete example; record the preference and the effectiveness observation separately. Allow explicit overrides immediately.

### Dimensions to observe

- Concrete-first versus abstraction-first explanations.
- Preferred representation: code, diagrams in text, analogies, formal rules, worked examples.
- Desired information density and pace.
- Amount of guidance versus independent exploration.
- Hint threshold and hint style.
- Revision preference and tolerance for spaced checks.
- Recurring difficulty patterns and successful/unsuccessful teaching strategies.

### Confidence and evidence

Record confidence as `low`, `medium`, or `high` and include a basis/observation. Start low. Increase only after repeated observations in different contexts. Never make a permanent adaptation from one interaction. Explicit overrides are high-priority instructions for the current learning relationship.

Use this rough evidence discipline:

- One observation → tentative hypothesis only; do not persist as an effectiveness rule unless useful as low-confidence note.
- Repeated success across at least two relevant interactions → medium confidence.
- Consistent success across contexts with an alternative failing or underperforming → high confidence.

### Adaptive responses

- Abstract explanation fails repeatedly → switch to a concrete example, trace, or contrast before returning to formalism.
- Rapid independent mastery → skip redundant explanation, raise complexity, use transfer/design tasks.
- Repeated hint requests → diagnose missing prerequisites, overload, or an unclear goal; shrink the step.
- Struggle during implementation → provide a smaller executable slice, a test, or a structural outline rather than a longer lecture.
- Improving independent performance → reduce scaffolding progressively.
- Learner asks for a different format or pace → follow the explicit override now; record it and later observe effectiveness.

Do not interrupt learning with constant feedback surveys. Infer from performance and use at most an occasional lightweight check when genuinely needed. If the host cannot persist preferences, adapt within the conversation and say no more.

## 6. Engineering patterns and knowledge classification

Teach patterns contextually when they clarify the current problem. Record the pattern with the repository or concept it served, not as an isolated essay. Use the six cues in `teaching-engine.md` and note trade-offs and when not to use it.

Classify facts relative to the objective:

- **MEMORISE:** needs fluent recall for current work; practise retrieval/application.
- **UNDERSTAND:** needs a causal/structural model; test explanation, prediction, debugging.
- **LOOKUP:** can be referenced; test locating and verifying, not recitation.

Update classification when the objective changes. Keep only high-value recall items in the cheat sheet and queue; move rare details to lookup notes.

## 7. Record examples

```json
{
  "id": "go.channels.blocking",
  "title": "Unbuffered channel send/receive blocking",
  "state": "practiced",
  "evidence": [
    {
      "type": "explains",
      "date": "2026-12-19",
      "note": "Explained why an unbuffered send waits for a receiver.",
      "source": "interactive-learning"
    },
    {
      "type": "implements_independently",
      "date": "2026-12-19",
      "note": "Fixed a leak by adding a receiver and verified both goroutines can exit."
    }
  ],
  "last_demonstrated": "2026-12-19",
  "confidence": "medium",
  "weaknesses": ["Has not yet reasoned about buffered sends when capacity is full"],
  "revision_method": "Predict blocking for two buffered-channel scenarios, then test with a small program."
}
```

A record with only `explains` evidence must not claim `practiced` or `proficient`; `knowledge validate` rejects that inconsistency. Validation checks structure and evidence constraints, not the truth of the observation.
