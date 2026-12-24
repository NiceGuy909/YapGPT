# Curriculum

Agent-readable curriculum for the current learning objective. Written once after Socratic intake and learner confirmation; updated only when the scope changes.

```json learning-data
{
  "schema": "curriculum/v1",
  "goal": "Not set",
  "timeframe": "Not set",
  "depth": "standard",
  "status": "draft",
  "workflow": "teach",
  "phases": [],
  "memorise_items": [],
  "understand_items": [],
  "lookup_items": [],
  "prefetched_context": [],
  "completion_criteria": [],
  "next_phase": 0,
  "updated_at": "1970-01-01"
}
```

## Goal

<one sentence describing what the learner will be able to do>

## Timeframe

<e.g. "2 evenings", "1 week", "as needed">

## Depth

surface | standard | deep

## Phases (in order)

Each phase has: topic, objective, evidence criterion (what independent demonstration looks like), estimated time, and whether it is mandatory.

### Phase 1: <topic>

- **Objective:** <what the learner will be able to do>
- **Evidence:** <independent demonstration criterion>
- **Estimated time:** <e.g. "30 min">
- **Mandatory:** yes/no
- **Context to prefetch:** <files, docs, examples needed>

### Phase 2: <topic>

...

## Cheatsheet (memorise / fluency items)

Items the learner needs fluent recall for. See `cheatsheet.md` for the full list.

- <item 1> — Remember
- <item 2> — Understand
- <item 3> — Look up

## Completion criteria

- <criterion 1>
- <criterion 2>

## Status

draft | in_progress | complete | parked
