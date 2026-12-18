"""Deterministic spaced-revision scheduling.

This module calculates when recorded competencies are due for revision and
which revision type is appropriate. It never decides whether a learner
understands a concept and never changes competency states.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from .common import (
    TutorError,
    atomic_write,
    parse_iso_date,
    today_iso,
    utc_now_iso,
)

BASE_INTERVAL_DAYS = {
    "introduced": 1,
    "familiar": 3,
    "practiced": 7,
    "proficient": 21,
    "needs_revision": 1,
}
CONFIDENCE_FACTOR = {"low": 0.6, "medium": 1.0, "high": 1.25}
STATE_PRIORITY = {"needs_revision": 20, "introduced": 12, "familiar": 8, "practiced": 4, "proficient": 1}
CONFIDENCE_PRIORITY = {"low": 5, "medium": 2, "high": 0}
REVISION_TYPE = {
    "introduced": "recognition",
    "familiar": "retrieval",
    "practiced": "application",
    "proficient": "application",
    "needs_revision": "retrieval",
}


def schedule_competencies(competencies: list[dict[str, Any]], today: str) -> dict[str, Any]:
    today_date = parse_iso_date(today, "today")
    due: list[dict[str, Any]] = []
    upcoming: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []

    for item in competencies:
        cid = item.get("id", "<unknown>")
        state = item.get("state")
        if state == "unknown":
            continue
        base = BASE_INTERVAL_DAYS.get(state)
        if base is None:
            skipped.append({"id": str(cid), "reason": f"unsupported state {state!r}"})
            continue
        last_raw = item.get("last_demonstrated")
        if not isinstance(last_raw, str):
            skipped.append({"id": str(cid), "reason": "last_demonstrated is missing"})
            continue
        try:
            last_date = parse_iso_date(last_raw, "last_demonstrated")
        except TutorError as exc:
            skipped.append({"id": str(cid), "reason": str(exc)})
            continue
        confidence = item.get("confidence") if item.get("confidence") in CONFIDENCE_FACTOR else "low"
        factor = CONFIDENCE_FACTOR[confidence]
        weaknesses = item.get("weaknesses", []) if isinstance(item.get("weaknesses"), list) else []
        interval_float = base * factor
        if weaknesses:
            # Weaknesses shorten the interval but never below one day.
            interval_float *= 0.75
        interval_days = max(1, int(math.floor(interval_float + 0.5)))
        due_date = last_date.toordinal() + interval_days
        days_until = due_date - today_date.toordinal()
        import datetime as _dt

        due_iso = _dt.date.fromordinal(due_date).isoformat()
        priority_score = (
            max(0, -days_until)
            + STATE_PRIORITY.get(state, 0)
            + CONFIDENCE_PRIORITY[confidence]
            + min(9, 3 * len(weaknesses))
        )
        if priority_score >= 25:
            priority = "high"
        elif priority_score >= 12:
            priority = "medium"
        else:
            priority = "low"
        record = {
            "id": item.get("id"),
            "title": item.get("title"),
            "state": state,
            "confidence": confidence,
            "last_demonstrated": last_raw,
            "interval_days": interval_days,
            "due_date": due_iso,
            "days_overdue": max(0, -days_until),
            "days_until_due": max(0, days_until),
            "revision_type": REVISION_TYPE[state],
            "priority": priority,
            "priority_score": priority_score,
            "weaknesses": weaknesses,
            "revision_method": item.get("revision_method"),
            "basis": (
                f"base {base}d x confidence {confidence} ({factor})"
                + (f" x 0.75 for {len(weaknesses)} recorded weakness(es)" if weaknesses else "")
                + f" = {interval_days}d"
            ),
        }
        if days_until <= 0:
            due.append(record)
        else:
            upcoming.append(record)

    due.sort(key=lambda item: (-item["priority_score"], item["due_date"], str(item["id"])))
    upcoming.sort(key=lambda item: (item["due_date"], -item["priority_score"], str(item["id"])))
    return {
        "date": today,
        "due": due,
        "upcoming": upcoming,
        "skipped": skipped,
        "counts": {"due": len(due), "upcoming": len(upcoming), "skipped": len(skipped)},
        "rules": {
            "base_interval_days": BASE_INTERVAL_DAYS,
            "confidence_factor": CONFIDENCE_FACTOR,
            "weakness_factor": 0.75,
            "note": "A deterministic scheduling heuristic from stored records, not a judgement of understanding.",
        },
    }


def _render_queue(schedule: dict[str, Any]) -> str:
    lines = [
        "# Revision Queue",
        "",
        f"Generated deterministically for **{schedule['date']}**. The scheduler does not decide understanding or change competency states.",
        "",
        "Use recognition, retrieval, or application tasks as indicated. Full-length exercises are optional and should add meaningful value.",
        "",
        "## Due now",
        "",
    ]
    if schedule["due"]:
        lines.append("| Concept | Title | State | Due | Days overdue | Revision type | Priority | Basis |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for item in schedule["due"]:
            lines.append(
                f"| `{item['id']}` | {item.get('title', '')} | {item['state']} | {item['due_date']} | "
                f"{item['days_overdue']} | {item['revision_type']} | {item['priority']} | {item['basis']} |"
            )
    else:
        lines.append("Nothing is due.")
    lines.extend(["", "## Upcoming", ""])
    if schedule["upcoming"]:
        lines.append("| Concept | Due | Revision type | Priority |")
        lines.append("|---|---|---|---|")
        for item in schedule["upcoming"][:30]:
            lines.append(f"| `{item['id']}` | {item['due_date']} | {item['revision_type']} | {item['priority']} |")
        if len(schedule["upcoming"]) > 30:
            lines.append(f"\n… {len(schedule['upcoming']) - 30} more upcoming records omitted from this table.")
    else:
        lines.append("No upcoming revisions scheduled.")
    lines.extend(
        [
            "",
            "## How to use",
            "",
            "- **Recognition:** quick identify/recall check, not a full explanation.",
            "- **Retrieval:** answer or reason from memory, then check.",
            "- **Application:** apply the concept in a new practical context.",
            "- If retrieval or application fails, record the evidence and route to the smallest missing prerequisite or remedial concept.",
            "",
        ]
    )
    return "\n".join(lines)


def build_schedule(
    workspace: str | Path,
    learner_dir: str | Path | None,
    today: str | None = None,
    write: bool = False,
) -> dict[str, Any]:
    # Imported lazily to keep retention usable as a pure scheduling module.
    from .knowledge import load_competencies, project_root, resolve_learner_dir, resolve_workspace

    ws = resolve_workspace(workspace)
    ld = resolve_learner_dir(learner_dir)
    day = today or today_iso()
    parse_iso_date(day, "today")
    comps, _, _ = load_competencies(ws, ld)
    schedule = schedule_competencies(comps, day)
    write_info: dict[str, Any] = {"requested": write, "written": False}
    if write:
        learning = project_root(ws)
        if not learning.is_dir():
            write_info["note"] = "project learning workspace is missing; queue was not written"
        else:
            queue_path = learning / "retention" / "revision-queue.md"
            try:
                write_info["path"] = str(queue_path)
                write_info["written"] = atomic_write(queue_path, _render_queue(schedule))
            except TutorError as exc:
                write_info["note"] = f"queue not written: {exc}"
    return {
        "schema": "retention-schedule/v1",
        "data": {
            "workspace": str(ws),
            "date": day,
            "counts": schedule["counts"],
            "due": schedule["due"],
            "upcoming": schedule["upcoming"],
            "skipped": schedule["skipped"],
            "rules": schedule["rules"],
            "queue_file": write_info,
            "note": "Scheduling is deterministic. Competency changes require new evidence interpreted by the agent.",
        },
    }
