# Session State

Update incrementally after meaningful learning activity. `outstanding_confusion` must survive a lost-learner recovery so the original objective and position can be restored.

```json learning-data
{
  "schema": "session-state/v1",
  "workflow": "interactive-learning",
  "current_objective": "",
  "phase": "not-started",
  "completed_topics": [],
  "outstanding_confusion": null,
  "next_action": "",
  "last_activity": "",
  "updated_at": "1970-01-01"
}
```
