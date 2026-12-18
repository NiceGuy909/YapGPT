# Competency Registry

Record evidence, not self-report. A claim of “understood” is not independent evidence and must never produce `practiced` or `proficient`. `needs_revision` means stored evidence suggests forgetting or a demonstrated gap. Dates are ISO `YYYY-MM-DD`.

State ladder: unknown → introduced → familiar → practiced → proficient, with `needs_revision` as a flag state that outranks its old state for prerequisite checks.

Evidence types: `recognizes`, `explains`, `applies_with_guidance`, `implements_independently`, `debugs_independently`.

```json learning-data
{
  "schema": "competency-registry/v1",
  "scope": "project",
  "competencies": []
}
```
