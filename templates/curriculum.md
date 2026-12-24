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
  "updated_at": "1970-01-01",
  "theory_required": [],
  "anti_tutorial_hell": {
    "fading_assistance_steps": [],
    "blank_page_tests": [],
    "variation_drills": [],
    "error_first_exercises": []
  }
}
```

## Goal

<one sentence describing what the learner will be able to do>

## Timeframe

<e.g. "2 evenings", "1 week", "as needed">

## Depth

surface | standard | deep

## Theory required before any hands-on command

The following concepts must be taught (what / why / how / failure modes) before the learner runs any terminal or build command. Do not show commands until these are understood.

- <concept id> — <one-line definition> — <failure mode if misunderstood>

## Phases (in order)

Each phase has: topic, objective, evidence criterion (what independent demonstration looks like), estimated time, whether it is mandatory, theory_required concepts, prediction_questions, command_syntax, and anti_tutorial_hell steps.

### Phase 1: <topic>

- **Objective:** <what the learner will be able to do>
- **Evidence:** <independent demonstration criterion>
- **Estimated time:** <e.g. "30 min">
- **Mandatory:** yes/no
- **Theory required:** <concept ids that must be taught before this phase's commands>
- **Prediction questions:** <questions the learner must answer correctly before running commands>
- **Command syntax:** <command templates with every flag, argument, expected output, and common errors>
- **Context to prefetch:** <files, docs, examples needed>
- **Fading assistance:** <full example → partial template → blank page progression>
- **Blank page test:** <task the learner must complete from scratch without reference>
- **Variation drill:** <change one variable; learner adapts the command>
- **Error-first exercise:** <broken config the learner finds and fixes before building anything new>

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