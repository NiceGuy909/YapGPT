"""Persistent Markdown knowledge utilities for adaptive-learning-tutor.

Scripts validate structure and assemble compact continuation context. They do
not decide whether a learner understands a concept; that remains a semantic
judgement recorded with evidence by the invoking agent.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Iterable

from .common import (
    SCHEMA_VERSION,
    TOOL_VERSION,
    TutorError,
    atomic_write,
    atomic_write_json,
    clip_text,
    compact_json,
    fit_payload,
    parse_iso_date,
    parse_learning_blocks,
    pretty_json,
    read_learning_data,
    read_text,
    today_iso,
    utc_now_iso,
)
from .retention import schedule_competencies

SKILL_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_ROOT = SKILL_ROOT / "templates"

STATES = ("unknown", "introduced", "familiar", "practiced", "proficient", "needs_revision")
STATE_RANK = {"unknown": 0, "introduced": 1, "familiar": 2, "practiced": 3, "proficient": 4, "needs_revision": 1}
CONFIDENCE_RANK = {"low": 1, "medium": 2, "high": 3}
EVIDENCE_TYPES = (
    "recognizes",
    "explains",
    "applies_with_guidance",
    "implements_independently",
    "debugs_independently",
)
INDEPENDENT_EVIDENCE = {"implements_independently", "debugs_independently"}
TRAINING_EVIDENCE = {"recognizes", "explains", "applies_with_guidance"}
DEPENDENCY_TYPES = ("mandatory", "conditional", "helpful")
REQUIRED_MASTERY = ("introduced", "familiar", "practiced", "proficient")
WORKFLOWS = (
    "interactive-learning",
    "repository-case-study",
    "practice",
    "contribution-readiness",
    "prerequisite-recovery",
    "revision",
    "teach",
    "repo",
)
SCOPE_STATUSES = ("draft", "active", "paused", "completed", "abandoned")
PREFERENCE_KINDS = ("preference", "effectiveness")
RESOURCE_KINDS = ("official-docs", "official-tutorial", "textbook", "course", "repository", "article", "other")
RESOURCE_ACCESS = ("accessed", "not-accessed", "unavailable")
CONCEPT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]*$")


# ---------------------------------------------------------------------------
# Paths and defaults


def default_learner_dir() -> Path:
    override = os.environ.get("ADAPTIVE_TUTOR_LEARNER_DIR")
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "adaptive-learning-tutor" / "learner"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "adaptive-learning-tutor" / "learner"
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return base / "adaptive-learning-tutor" / "learner"


def resolve_workspace(workspace: str | Path) -> Path:
    path = Path(workspace).expanduser()
    if not path.exists():
        raise TutorError(f"workspace does not exist: {path}")
    if not path.is_dir():
        raise TutorError(f"workspace is not a directory: {path}")
    return path.resolve()


def resolve_learner_dir(learner_dir: str | Path | None) -> Path:
    return (Path(learner_dir).expanduser() if learner_dir else default_learner_dir()).resolve()


def project_root(workspace: Path) -> Path:
    return workspace / ".learning"


# ---------------------------------------------------------------------------
# Validation helpers


class _Report:
    def __init__(self) -> None:
        self.errors: list[dict[str, str]] = []
        self.warnings: list[dict[str, str]] = []
        self.files_checked: list[str] = []

    def error(self, file: str, path: str, message: str) -> None:
        self.errors.append({"file": file, "path": path, "message": message})

    def warn(self, file: str, path: str, message: str) -> None:
        self.warnings.append({"file": file, "path": path, "message": message})


def _require_str(data: dict[str, Any], key: str, file: str, report: _Report, *, allow_empty: bool = False, path: str = "") -> bool:
    value = data.get(key)
    p = f"{path}.{key}" if path else key
    if not isinstance(value, str):
        report.error(file, p, "must be a string")
        return False
    if not allow_empty and not value.strip():
        report.error(file, p, "must not be empty")
        return False
    return True


def _require_date(data: dict[str, Any], key: str, file: str, report: _Report, *, nullable: bool = False, path: str = "") -> bool:
    value = data.get(key)
    p = f"{path}.{key}" if path else key
    if value is None and nullable:
        return True
    try:
        parse_iso_date(value, key)
        return True
    except TutorError as exc:
        report.error(file, p, str(exc))
        return False


def _check_string_list(value: Any, file: str, path: str, report: _Report, *, allow_empty: bool = True) -> bool:
    if not isinstance(value, list):
        report.error(file, path, "must be a list of strings")
        return False
    ok = True
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            report.error(file, f"{path}[{index}]", "must be a non-empty string")
            ok = False
    if not allow_empty and not value:
        report.error(file, path, "must contain at least one item for an active record")
        ok = False
    return ok


def _validate_scope(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "scope-contract/v1":
        report.error(file, "schema", "expected scope-contract/v1")
        return
    for key in ("objective", "expected_outcome", "required_depth", "status"):
        _require_str(data, key, file, report)
    status = data.get("status")
    if isinstance(status, str) and status not in SCOPE_STATUSES:
        report.error(file, "status", f"must be one of: {', '.join(SCOPE_STATUSES)}")
    for key in ("included_topics", "excluded_topics", "mandatory_prerequisites", "conditional_prerequisites", "helpful_prerequisites"):
        _check_string_list(data.get(key), file, key, report)
    if "completion_criteria" not in data:
        report.error(file, "completion_criteria", "is required")
    else:
        _check_string_list(data.get("completion_criteria"), file, "completion_criteria", report)
    if "parking_lot" in data:
        _check_string_list(data.get("parking_lot"), file, "parking_lot", report)
    if data.get("objective") == "Not set":
        report.warn(file, "objective", "placeholder objective has not been set")
    if data.get("status") == "active" and not data.get("completion_criteria"):
        report.warn(file, "completion_criteria", "active scope has no completion criteria")


def _validate_session(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "session-state/v1":
        report.error(file, "schema", "expected session-state/v1")
        return
    if data.get("workflow") not in WORKFLOWS:
        report.error(file, "workflow", f"must be one of: {', '.join(WORKFLOWS)}")
    _require_str(data, "current_objective", file, report, allow_empty=True)
    _require_str(data, "phase", file, report)
    _check_string_list(data.get("completed_topics"), file, "completed_topics", report)
    confusion = data.get("outstanding_confusion")
    if confusion is not None and not isinstance(confusion, str):
        report.error(file, "outstanding_confusion", "must be null or a string")
    _require_str(data, "next_action", file, report, allow_empty=True)
    _require_str(data, "last_activity", file, report, allow_empty=True)
    _require_date(data, "updated_at", file, report)


def _cycle(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> list[str] | None:
    adjacency: dict[str, list[str]] = {node["id"]: [] for node in nodes if isinstance(node, dict) and isinstance(node.get("id"), str)}
    for edge in edges:
        parent = edge.get("parent") if isinstance(edge, dict) else None
        concept = edge.get("concept") if isinstance(edge, dict) else None
        if isinstance(parent, str) and isinstance(concept, str) and parent in adjacency and concept in adjacency:
            adjacency[parent].append(concept)
    color = {node: 0 for node in adjacency}
    stack: list[str] = []

    def dfs(node: str) -> list[str] | None:
        color[node] = 1
        stack.append(node)
        for nxt in sorted(adjacency[node]):
            if color.get(nxt, 0) == 0:
                found = dfs(nxt)
                if found:
                    return found
            elif color.get(nxt) == 1:
                start = stack.index(nxt)
                return stack[start:] + [nxt]
        stack.pop()
        color[node] = 2
        return None

    for node in sorted(adjacency):
        if color[node] == 0:
            found = dfs(node)
            if found:
                return found
    return None


def _validate_graph(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "dependency-graph/v1":
        report.error(file, "schema", "expected dependency-graph/v1")
        return
    nodes = data.get("nodes")
    edges = data.get("edges")
    if not isinstance(nodes, list):
        report.error(file, "nodes", "must be a list")
        nodes = []
    if not isinstance(edges, list):
        report.error(file, "edges", "must be a list")
        edges = []
    node_ids: set[str] = set()
    valid_nodes: list[dict[str, Any]] = []
    for index, node in enumerate(nodes):
        path = f"nodes[{index}]"
        if not isinstance(node, dict):
            report.error(file, path, "must be an object")
            continue
        ok = True
        if not isinstance(node.get("id"), str) or not CONCEPT_ID_RE.match(node.get("id", "")):
            report.error(file, f"{path}.id", "must be a concept identifier (lowercase letters, digits, . _ : -)")
            ok = False
        elif node["id"] in node_ids:
            report.error(file, f"{path}.id", f"duplicate node id: {node['id']}")
            ok = False
        else:
            node_ids.add(node["id"])
        if not isinstance(node.get("title"), str) or not node.get("title", "").strip():
            report.error(file, f"{path}.title", "must be a non-empty string")
            ok = False
        if ok:
            valid_nodes.append(node)
    seen_edges: set[tuple[str, str, str]] = set()
    for index, edge in enumerate(edges):
        path = f"edges[{index}]"
        if not isinstance(edge, dict):
            report.error(file, path, "must be an object")
            continue
        parent, concept = edge.get("parent"), edge.get("concept")
        if not isinstance(parent, str) or parent not in node_ids:
            report.error(file, f"{path}.parent", "must reference a declared node id")
        if not isinstance(concept, str) or concept not in node_ids:
            report.error(file, f"{path}.concept", "must reference a declared node id")
        dep_type = edge.get("type")
        if dep_type not in DEPENDENCY_TYPES:
            report.error(file, f"{path}.type", f"must be one of: {', '.join(DEPENDENCY_TYPES)}")
        _require_str(edge, "reason", file, report, path=path)
        if edge.get("required_mastery") not in REQUIRED_MASTERY:
            report.error(file, f"{path}.required_mastery", f"must be one of: {', '.join(REQUIRED_MASTERY)}")
        if dep_type == "conditional":
            if not isinstance(edge.get("condition"), str) or not edge.get("condition", "").strip():
                report.error(file, f"{path}.condition", "conditional prerequisites require a non-empty condition")
        if isinstance(parent, str) and isinstance(concept, str) and isinstance(dep_type, str):
            key = (parent, concept, dep_type)
            if key in seen_edges:
                report.warn(file, path, "duplicate dependency edge")
            seen_edges.add(key)
    found = _cycle(valid_nodes, [e for e in edges if isinstance(e, dict)])
    if found:
        report.error(file, "edges", "cycle detected: " + " -> ".join(found))


def _validate_competency_data(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "competency-registry/v1":
        report.error(file, "schema", "expected competency-registry/v1")
        return
    if data.get("scope") not in {"project", "global"}:
        report.error(file, "scope", "must be project or global")
    items = data.get("competencies")
    if not isinstance(items, list):
        report.error(file, "competencies", "must be a list")
        return
    ids: set[str] = set()
    for index, item in enumerate(items):
        path = f"competencies[{index}]"
        if not isinstance(item, dict):
            report.error(file, path, "must be an object")
            continue
        cid = item.get("id")
        if not isinstance(cid, str) or not CONCEPT_ID_RE.match(cid):
            report.error(file, f"{path}.id", "must be a concept identifier")
        elif cid in ids:
            report.error(file, f"{path}.id", f"duplicate competency id: {cid}")
        else:
            ids.add(cid)
        if not isinstance(item.get("title"), str) or not item.get("title", "").strip():
            report.error(file, f"{path}.title", "must be a non-empty string")
        state = item.get("state")
        if state not in STATES:
            report.error(file, f"{path}.state", f"must be one of: {', '.join(STATES)}")
        if item.get("confidence") not in CONFIDENCE_RANK:
            report.error(file, f"{path}.confidence", "must be low, medium or high")
        if not isinstance(item.get("revision_method"), str) or not item.get("revision_method", "").strip():
            report.error(file, f"{path}.revision_method", "must describe a recommended revision method")
        _check_string_list(item.get("weaknesses"), file, f"{path}.weaknesses", report)
        _require_date(item, "last_demonstrated", file, report, nullable=(state == "unknown"), path=path)
        evidence = item.get("evidence")
        if not isinstance(evidence, list):
            report.error(file, f"{path}.evidence", "must be a list")
            evidence = []
        types: list[str] = []
        for ev_idx, ev in enumerate(evidence):
            ev_path = f"{path}.evidence[{ev_idx}]"
            if not isinstance(ev, dict):
                report.error(file, ev_path, "must be an object")
                continue
            ev_type = ev.get("type")
            if ev_type not in EVIDENCE_TYPES:
                report.error(file, f"{ev_path}.type", f"must be one of: {', '.join(EVIDENCE_TYPES)}")
            else:
                types.append(ev_type)
            _require_date(ev, "date", file, report, path=ev_path)
            if "note" in ev and not isinstance(ev.get("note"), str):
                report.error(file, f"{ev_path}.note", "must be a string when present")
            if "source" in ev and not isinstance(ev.get("source"), str):
                report.error(file, f"{ev_path}.source", "must be a string when present")
        if state != "unknown":
            if not evidence:
                report.error(file, f"{path}.evidence", "a non-unknown state requires at least one evidence item")
            if state in {"practiced", "proficient"} and not (set(types) & INDEPENDENT_EVIDENCE):
                report.error(
                    file,
                    f"{path}.state",
                    f"state '{state}' requires independently demonstrated evidence "
                    "(implements_independently or debugs_independently)",
                )
            if state == "familiar" and not (set(types) & {"explains", "applies_with_guidance", "implements_independently", "debugs_independently"}):
                report.warn(file, f"{path}.evidence", "familiar state currently has recognition evidence only")


def _validate_preferences(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "teaching-preferences/v1":
        report.error(file, "schema", "expected teaching-preferences/v1")
        return
    prefs = data.get("preferences")
    if not isinstance(prefs, list):
        report.error(file, "preferences", "must be a list")
        prefs = []
    for index, item in enumerate(prefs):
        path = f"preferences[{index}]"
        if not isinstance(item, dict):
            report.error(file, path, "must be an object")
            continue
        for key in ("dimension", "value", "basis"):
            if not isinstance(item.get(key), str) or not item.get(key, "").strip():
                report.error(file, f"{path}.{key}", "must be a non-empty string")
        if item.get("confidence") not in CONFIDENCE_RANK:
            report.error(file, f"{path}.confidence", "must be low, medium or high")
        if item.get("kind") not in PREFERENCE_KINDS:
            report.error(file, f"{path}.kind", "must be preference (what the learner enjoys) or effectiveness (what improved performance)")
    overrides = data.get("overrides", [])
    if not isinstance(overrides, list):
        report.error(file, "overrides", "must be a list when present")
    else:
        for index, item in enumerate(overrides):
            path = f"overrides[{index}]"
            if not isinstance(item, dict):
                report.error(file, path, "must be an object")
                continue
            _require_str(item, "dimension", file, report, path=path)
            _require_str(item, "value", file, report, path=path)
            _require_date(item, "date", file, report, path=path)


def _validate_profile(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "learner-profile/v1":
        report.error(file, "schema", "expected learner-profile/v1")
        return
    _require_str(data, "display_name", file, report, allow_empty=True)
    _check_string_list(data.get("goals", []), file, "goals", report)
    if "notes" in data and not isinstance(data.get("notes"), str):
        report.error(file, "notes", "must be a string when present")
    _require_date(data, "updated_at", file, report)


def _validate_repository_map(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "repository-map/v1":
        report.error(file, "schema", "expected repository-map/v1")
        return
    if data.get("depth") not in {"L1", "L2", "L3"}:
        report.error(file, "depth", "must be L1, L2 or L3")
    for key in ("objective", "architecture_summary", "last_verified_commit"):
        _require_str(data, key, file, report, allow_empty=True)
    _require_date(data, "last_verified_date", file, report)
    for key in ("conventions", "test_notes", "uncertainties"):
        _check_string_list(data.get(key, []), file, key, report)
    files = data.get("important_files", [])
    if not isinstance(files, list):
        report.error(file, "important_files", "must be a list")
    else:
        for index, item in enumerate(files):
            path = f"important_files[{index}]"
            if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("role"), str):
                report.error(file, path, "must have string path and role")
    flows = data.get("execution_flows", [])
    if not isinstance(flows, list):
        report.error(file, "execution_flows", "must be a list")
    else:
        for index, item in enumerate(flows):
            path = f"execution_flows[{index}]"
            if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not isinstance(item.get("steps", []), list):
                report.error(file, path, "must have a string name and a steps list")
            else:
                for step_idx, step in enumerate(item.get("steps", [])):
                    if not isinstance(step, dict) or not isinstance(step.get("path", ""), str):
                        report.error(file, f"{path}.steps[{step_idx}]", "must be an object with a string path/description")


def _validate_resource_map(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "resource-map/v1":
        report.error(file, "schema", "expected resource-map/v1")
        return
    resources = data.get("resources")
    if not isinstance(resources, list):
        report.error(file, "resources", "must be a list")
        return
    for index, item in enumerate(resources):
        path = f"resources[{index}]"
        if not isinstance(item, dict):
            report.error(file, path, "must be an object")
            continue
        for key in ("name", "source", "location"):
            _require_str(item, key, file, report, path=path)
        _check_string_list(item.get("concepts_covered", []), file, f"{path}.concepts_covered", report)
        _check_string_list(item.get("coverage_gaps", []), file, f"{path}.coverage_gaps", report)
        if item.get("kind") not in RESOURCE_KINDS:
            report.error(file, f"{path}.kind", f"must be one of: {', '.join(RESOURCE_KINDS)}")
        if item.get("access_status") not in RESOURCE_ACCESS:
            report.error(file, f"{path}.access_status", f"must be one of: {', '.join(RESOURCE_ACCESS)}")
        _require_date(item, "accessed_date", file, report, nullable=True, path=path)


def _validate_passport(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "learning-passport/v1":
        report.error(file, "schema", "expected learning-passport/v1")
        return
    for key in ("generated_at", "project", "objective", "next_recommended_action"):
        _require_str(data, key, file, report, allow_empty=True)
    for key in ("completed_topics", "competencies", "revision_queue", "engineering_patterns", "repository_knowledge", "known_weaknesses"):
        if key not in data:
            report.error(file, key, "is required in a passport")
    if not isinstance(data.get("scope"), dict):
        report.error(file, "scope", "must be an object")
    if not isinstance(data.get("session"), dict):
        report.error(file, "session", "must be an object")
    if not isinstance(data.get("distinctions"), dict):
        report.error(file, "distinctions", "must be an object")


def _validate_curriculum(data: dict[str, Any], file: str, report: _Report) -> None:
    if data.get("schema") != "curriculum/v1":
        report.error(file, "schema", "expected curriculum/v1")
        return
    for key in ("goal", "timeframe", "depth", "status", "workflow"):
        _require_str(data, key, file, report)
    status = data.get("status")
    if isinstance(status, str) and status not in SCOPE_STATUSES:
        report.error(file, "status", f"must be one of: {', '.join(SCOPE_STATUSES)}")
    workflow = data.get("workflow")
    if isinstance(workflow, str) and workflow not in WORKFLOWS:
        report.error(file, "workflow", f"must be one of: {', '.join(WORKFLOWS)}")
    _check_string_list(data.get("phases"), file, "phases", report, allow_empty=True)
    _check_string_list(data.get("memorise_items"), file, "memorise_items", report, allow_empty=True)
    _check_string_list(data.get("understand_items"), file, "understand_items", report, allow_empty=True)
    _check_string_list(data.get("lookup_items"), file, "lookup_items", report, allow_empty=True)
    _check_string_list(data.get("prefetched_context"), file, "prefetched_context", report, allow_empty=True)
    _check_string_list(data.get("completion_criteria"), file, "completion_criteria", report, allow_empty=True)
    _check_string_list(data.get("theory_required"), file, "theory_required", report, allow_empty=True)
    anti = data.get("anti_tutorial_hell")
    if anti is not None and not isinstance(anti, dict):
        report.error(file, "anti_tutorial_hell", "must be an object when present")
    elif isinstance(anti, dict):
        for key in ("fading_assistance_steps", "blank_page_tests", "variation_drills", "error_first_exercises"):
            _check_string_list(anti.get(key), file, f"anti_tutorial_hell.{key}", report, allow_empty=True)
    next_phase = data.get("next_phase")
    if next_phase is not None and not isinstance(next_phase, int):
        report.error(file, "next_phase", "must be an integer when present")
    if data.get("goal") == "Not set":
        report.warn(file, "goal", "placeholder goal has not been set")


VALIDATORS = {
    "scope-contract/v1": _validate_scope,
    "session-state/v1": _validate_session,
    "dependency-graph/v1": _validate_graph,
    "competency-registry/v1": _validate_competency_data,
    "teaching-preferences/v1": _validate_preferences,
    "learner-profile/v1": _validate_profile,
    "repository-map/v1": _validate_repository_map,
    "resource-map/v1": _validate_resource_map,
    "learning-passport/v1": _validate_passport,
    "curriculum/v1": _validate_curriculum,
}
REQUIRED_PROJECT = {
    "current/scope.md": "scope-contract/v1",
    "current/dependency-graph.md": "dependency-graph/v1",
    "current/session-state.md": "session-state/v1",
    "current/curriculum.md": "curriculum/v1",
    "competencies.md": "competency-registry/v1",
}
REQUIRED_GLOBAL = {
    "profile.md": "learner-profile/v1",
    "competencies.md": "competency-registry/v1",
    "teaching-preferences.md": "teaching-preferences/v1",
}


def _validate_file(path: Path, label: str, report: _Report, expected_schema: str | None = None) -> dict[str, Any] | None:
    report.files_checked.append(label)
    try:
        text = path.read_text(encoding="utf-8")
        blocks = parse_learning_blocks(text)
    except (OSError, UnicodeDecodeError, TutorError) as exc:
        report.error(label, "", f"cannot parse learning-data: {exc}")
        return None
    if not blocks:
        if expected_schema:
            report.error(label, "learning-data", f"missing required {expected_schema} block")
        else:
            report.warn(label, "learning-data", "no machine-readable learning-data block")
        return None
    if len(blocks) > 1:
        report.error(label, "learning-data", "expected at most one learning-data block")
        return None
    data = blocks[0]
    schema = data.get("schema")
    if expected_schema and schema != expected_schema:
        report.error(label, "schema", f"expected {expected_schema}, got {schema!r}")
    validator = VALIDATORS.get(schema) if isinstance(schema, str) else None
    if validator is None:
        if expected_schema:
            report.error(label, "schema", f"no validator for {schema!r}")
        else:
            report.warn(label, "schema", f"unrecognised learning-data schema {schema!r}; skipped")
        return data
    validator(data, label, report)
    return data


def validate_workspace(workspace: str | Path, learner_dir: str | Path | None = None) -> dict[str, Any]:
    ws = resolve_workspace(workspace)
    ld = resolve_learner_dir(learner_dir)
    learning = project_root(ws)
    report = _Report()
    project_present = learning.is_dir()
    global_present = ld.is_dir()
    if not project_present:
        report.error(".learning", "", "project learning workspace is missing; initialize it or create the required Markdown files")
    else:
        for rel, expected in REQUIRED_PROJECT.items():
            path = learning / rel
            if not path.is_file():
                report.error(rel, "", "required file is missing")
            else:
                _validate_file(path, rel, report, expected)
        for path in sorted(learning.rglob("*.md")):
            rel = path.relative_to(learning).as_posix()
            if rel in REQUIRED_PROJECT or rel.startswith(("cache/", "exports/", "knowledge/_")):
                continue
            _validate_file(path, rel, report)
        exports = learning / "exports" / "learning-passport.md"
        if exports.is_file():
            _validate_file(exports, "exports/learning-passport.md", report, "learning-passport/v1")
    if global_present:
        for rel, expected in REQUIRED_GLOBAL.items():
            path = ld / rel
            if not path.is_file():
                report.error(f"global:{rel}", "", "required global learner file is missing")
            else:
                _validate_file(path, f"global:{rel}", report, expected)
        for path in sorted(ld.glob("*.md")):
            rel = path.name
            if rel in REQUIRED_GLOBAL:
                continue
            _validate_file(path, f"global:{rel}", report)
    else:
        report.warn("global", "", "global learner directory is unavailable or not initialized; continuing with project knowledge")
    return {
        "schema": "knowledge-validation/v1",
        "data": {
            "valid": not report.errors,
            "project_present": project_present,
            "global_present": global_present,
            "workspace": str(ws),
            "learner_dir": str(ld),
            "files_checked": report.files_checked,
            "error_count": len(report.errors),
            "warning_count": len(report.warnings),
            "errors": report.errors,
            "warnings": report.warnings,
        },
    }


# ---------------------------------------------------------------------------
# Initialization


def _create_from_template(source: Path, dest: Path, replacements: dict[str, str] | None = None) -> None:
    text = read_text(source)
    for old, new in (replacements or {}).items():
        text = text.replace(old, new)
    atomic_write(dest, text)


def init_workspace(workspace: str | Path, learner_dir: str | Path | None = None) -> dict[str, Any]:
    ws = resolve_workspace(workspace)
    ld = resolve_learner_dir(learner_dir)
    learning = project_root(ws)
    created: list[str] = []
    skipped: list[str] = []
    warnings: list[str] = []

    if not TEMPLATE_ROOT.is_dir():
        raise TutorError(f"templates directory not found beside scripts: {TEMPLATE_ROOT}")

    project_map = [
        ("current/scope.md", "scope-contract.md", None),
        ("current/dependency-graph.md", "dependency-graph.md", None),
        ("current/session-state.md", "session-state.md", None),
        ("current/curriculum.md", "curriculum.md", None),
        ("competencies.md", "competency-registry.md", None),
        ("retention/cheat-sheet.md", "cheat-sheet.md", None),
        ("retention/memorise-understand-lookup.md", "memorise-understand-lookup.md", None),
        ("retention/revision-queue.md", "revision-queue.md", None),
        ("resources/resource-map.md", "resource-map.md", None),
    ]
    try:
        for directory in ("context", "knowledge/concepts", "knowledge/engineering-patterns", "knowledge/repository-notes", "exports", "cache"):
            (learning / directory).mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise TutorError(f"project learning workspace is not writable at {learning}: {exc}") from exc
    for rel, template, replacements in project_map:
        dest = learning / rel
        if dest.exists():
            skipped.append(f"project:{rel}")
            continue
        try:
            _create_from_template(TEMPLATE_ROOT / template, dest, replacements)
            created.append(f"project:{rel}")
        except (OSError, TutorError) as exc:
            raise TutorError(f"cannot initialize {dest}: {exc}") from exc

    global_map = [
        ("profile.md", "learner-profile.md", None),
        ("competencies.md", "competency-registry.md", {'"scope": "project"': '"scope": "global"'}),
        ("teaching-preferences.md", "teaching-preferences.md", None),
        ("cheat-sheet.md", "cheat-sheet.md", None),
        ("revision-queue.md", "revision-queue.md", None),
    ]
    try:
        ld.mkdir(parents=True, exist_ok=True)
        for rel, template, replacements in global_map:
            dest = ld / rel
            if dest.exists():
                skipped.append(f"global:{rel}")
                continue
            _create_from_template(TEMPLATE_ROOT / template, dest, replacements)
            created.append(f"global:{rel}")
    except (OSError, TutorError) as exc:
        warnings.append(f"Global learner storage is unavailable ({exc}); project state was still initialized.")
    return {
        "schema": "knowledge-init/v1",
        "data": {
            "workspace": str(ws),
            "learner_dir": str(ld),
            "created": created,
            "skipped_existing": skipped,
            "warnings": warnings,
        },
    }


# ---------------------------------------------------------------------------
# Loading, merging, and prerequisite ordering


def _load_doc(path: Path, expected_schema: str, required: bool = False) -> dict[str, Any] | None:
    if not path.exists():
        if required:
            raise TutorError(f"required knowledge file is missing: {path}")
        return None
    data = read_learning_data(path, required=True)
    assert data is not None
    if data.get("schema") != expected_schema:
        raise TutorError(f"{path}: expected {expected_schema}, got {data.get('schema')!r}")
    return data


def _load_registry(path: Path, source: str, required: bool = False) -> list[dict[str, Any]]:
    data = _load_doc(path, "competency-registry/v1", required=required)
    if data is None:
        return []
    items = data.get("competencies")
    if not isinstance(items, list):
        raise TutorError(f"{path}: competencies must be a list")
    result: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            raise TutorError(f"{path}: every competency must be an object")
        copied = json.loads(json.dumps(item))
        copied["sources"] = [source]
        result.append(copied)
    return result


def _merge_evidence(existing: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in [*existing, *incoming]:
        if not isinstance(item, dict):
            continue
        key = compact_json({k: item.get(k) for k in ("type", "date", "note", "source")})
        if key not in seen:
            seen.add(key)
            merged.append(item)
    merged.sort(key=lambda item: (str(item.get("date", "")), str(item.get("type", ""))))
    return merged


def merge_competencies(project: list[dict[str, Any]], global_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    # Global first so project records win state ties and supply project context.
    for source_items in (global_items, project):
        for raw in source_items:
            item = json.loads(json.dumps(raw))
            cid = item["id"]
            if cid not in merged:
                item["sources"] = list(item.get("sources", []))
                merged[cid] = item
                continue
            current = merged[cid]
            current["evidence"] = _merge_evidence(current.get("evidence", []), item.get("evidence", []))
            current["weaknesses"] = list(dict.fromkeys([*current.get("weaknesses", []), *item.get("weaknesses", [])]))
            current["sources"] = list(dict.fromkeys([*current.get("sources", []), *item.get("sources", [])]))
            if STATE_RANK.get(item.get("state"), -1) >= STATE_RANK.get(current.get("state"), -1):
                current["state"] = item.get("state")
                current["revision_method"] = item.get("revision_method")
                current["title"] = item.get("title") or current.get("title")
            if CONFIDENCE_RANK.get(item.get("confidence"), 0) >= CONFIDENCE_RANK.get(current.get("confidence"), 0):
                current["confidence"] = item.get("confidence")
            dates = [d for d in (current.get("last_demonstrated"), item.get("last_demonstrated")) if isinstance(d, str)]
            if dates:
                current["last_demonstrated"] = max(dates)
    return sorted(merged.values(), key=lambda c: c["id"])


def load_competencies(workspace: str | Path, learner_dir: str | Path | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    ws = resolve_workspace(workspace)
    ld = resolve_learner_dir(learner_dir)
    project = _load_registry(project_root(ws) / "competencies.md", "project")
    global_items = _load_registry(ld / "competencies.md", "global") if ld.is_dir() else []
    return merge_competencies(project, global_items), project, global_items


def _max_rank(states: Iterable[Any]) -> int:
    return max((STATE_RANK.get(state, 0) for state in states), default=0)


def _topological_mandatory(nodes: list[dict[str, Any]], edges: list[dict[str, Any]], include: set[str]) -> list[str]:
    indegree = {node_id: 0 for node_id in include}
    adjacency: dict[str, list[str]] = {node_id: [] for node_id in include}
    for edge in edges:
        if edge.get("type") != "mandatory":
            continue
        parent, child = edge.get("parent"), edge.get("concept")
        if parent in include and child in include:
            adjacency[parent].append(child)
            indegree[child] += 1
    ready = sorted(node_id for node_id, degree in indegree.items() if degree == 0)
    order: list[str] = []
    while ready:
        node = ready.pop(0)
        order.append(node)
        for child in sorted(adjacency[node]):
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
                ready.sort()
    if len(order) != len(include):
        raise TutorError("dependency graph contains a cycle among mandatory prerequisites")
    return order


def compute_prerequisites(workspace: str | Path, learner_dir: str | Path | None, concept: str) -> dict[str, Any]:
    ws = resolve_workspace(workspace)
    ld = resolve_learner_dir(learner_dir)
    graph = _load_doc(project_root(ws) / "current" / "dependency-graph.md", "dependency-graph/v1", required=True)
    assert graph is not None
    report = _Report()
    _validate_graph(graph, "current/dependency-graph.md", report)
    if report.errors:
        raise TutorError("dependency graph is invalid: " + "; ".join(item["message"] for item in report.errors[:3]))
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    node_map = {node["id"]: node for node in nodes}
    if concept not in node_map:
        raise TutorError(f"concept is not declared in the dependency graph: {concept}")
    comps, _, _ = load_competencies(ws, ld)
    comp_map = {item["id"]: item for item in comps}
    reverse: dict[str, list[dict[str, Any]]] = {node["id"]: [] for node in nodes}
    for edge in edges:
        reverse[edge["concept"]].append(edge)

    # Collect the mandatory ancestor closure.
    mandatory_nodes: set[str] = {concept}
    stack = [concept]
    while stack:
        current = stack.pop()
        for edge in reverse.get(current, []):
            if edge.get("type") == "mandatory" and edge["parent"] not in mandatory_nodes:
                mandatory_nodes.add(edge["parent"])
                stack.append(edge["parent"])

    order = _topological_mandatory(nodes, edges, mandatory_nodes)
    required_by_node: dict[str, int] = {}
    reasons_by_node: dict[str, list[str]] = {}
    for edge in edges:
        if edge.get("type") == "mandatory" and edge["parent"] in mandatory_nodes and edge["concept"] in mandatory_nodes:
            parent = edge["parent"]
            required_by_node[parent] = max(required_by_node.get(parent, 0), STATE_RANK.get(edge["required_mastery"], 0))
            reason = f"{edge['parent']} -> {edge['concept']}: {edge['reason']}"
            reasons_by_node.setdefault(parent, [])
            if reason not in reasons_by_node[parent]:
                reasons_by_node[parent].append(reason)

    ordered: list[dict[str, Any]] = []
    for node_id in order:
        if node_id == concept:
            continue
        comp = comp_map.get(node_id)
        current_state = comp.get("state") if comp else "unknown"
        required_rank = required_by_node.get(node_id, STATE_RANK["familiar"])
        required_state = next((name for name, rank in STATE_RANK.items() if rank == required_rank and name != "needs_revision"), "familiar")
        satisfied = bool(comp) and current_state != "needs_revision" and STATE_RANK.get(current_state, 0) >= required_rank
        ordered.append(
            {
                "id": node_id,
                "title": node_map[node_id]["title"],
                "required_mastery": required_state,
                "current_state": current_state,
                "satisfied": satisfied,
                "reasons": reasons_by_node.get(node_id, []),
            }
        )

    def direct(edge_type: str) -> list[dict[str, Any]]:
        result = []
        for edge in reverse.get(concept, []):
            if edge.get("type") != edge_type:
                continue
            parent = edge["parent"]
            comp = comp_map.get(parent)
            state = comp.get("state") if comp else "unknown"
            result.append(
                {
                    "id": parent,
                    "title": node_map[parent]["title"],
                    "condition": edge.get("condition") if edge_type == "conditional" else None,
                    "reason": edge["reason"],
                    "required_mastery": edge["required_mastery"],
                    "current_state": state,
                    "satisfied": bool(comp) and state != "needs_revision" and STATE_RANK.get(state, 0) >= STATE_RANK.get(edge["required_mastery"], 0),
                }
            )
        return sorted(result, key=lambda item: item["id"])

    missing = [item for item in ordered if not item["satisfied"]]
    return {
        "schema": "prerequisite-plan/v1",
        "data": {
            "concept": concept,
            "title": node_map[concept]["title"],
            "target_current_state": comp_map.get(concept, {}).get("state", "unknown"),
            "mandatory_order": ordered,
            "missing_mandatory": missing,
            "satisfied_mandatory_count": len(ordered) - len(missing),
            "conditional_for_target": direct("conditional"),
            "helpful_for_target": direct("helpful"),
            "rules": [
                "Teach only the missing mandatory items, in the returned order.",
                "Conditional prerequisites are included only when their condition applies.",
                "Helpful prerequisites are optional; do not teach them automatically.",
                "Re-check evidence before teaching; the script does not decide understanding.",
            ],
        },
    }


# ---------------------------------------------------------------------------
# Knowledge index, resume, and passport


_STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "when", "what", "why", "how",
    "about", "over", "under", "your", "you", "are", "was", "were", "will", "can", "should",
    "have", "has", "not", "but", "its", "their", "they", "them", "than", "then", "also",
    "using", "use", "used", "learn", "learning", "understand", "understanding", "explain",
    "explains", "help", "want", "need", "know", "concept", "concepts", "topic", "topics",
}


def _tokens(text: str) -> set[str]:
    raw = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9_.+-]{2,}", text.lower())
    result: set[str] = set()
    for token in raw:
        if token in _STOPWORDS:
            continue
        result.add(token)
        for part in re.split(r"[._:/+-]+", token):
            if len(part) >= 3 and part not in _STOPWORDS:
                result.add(part)
    return result


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _parse_note_meta(text: str, rel: str) -> dict[str, Any]:
    title = ""
    summary_lines: list[str] = []
    headings: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            if heading:
                headings.append(heading)
                if not title and stripped.startswith("# "):
                    title = heading
            continue
        if not title and not stripped:
            continue
        if stripped and not summary_lines and not stripped.startswith(("<!--", "---", "|", ">")):
            summary_lines.append(stripped)
        elif summary_lines and not stripped:
            break
    try:
        blocks = parse_learning_blocks(text)
    except TutorError:
        blocks = []
    data = blocks[0] if len(blocks) == 1 else None
    concepts: list[str] = []
    if isinstance(data, dict):
        if isinstance(data.get("competencies"), list):
            for item in data["competencies"]:
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    concepts.append(item["id"])
        if isinstance(data.get("nodes"), list):
            for item in data["nodes"]:
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    concepts.append(item["id"])
        if isinstance(data.get("concept"), str):
            concepts.append(data["concept"])
    return {
        "title": title or Path(rel).stem.replace("-", " ").title(),
        "summary": clip_text(" ".join(summary_lines), 300),
        "headings": headings[:8],
        "schema": data.get("schema") if isinstance(data, dict) else None,
        "concepts": list(dict.fromkeys(concepts)),
        "last_verified": (
            data.get("last_verified_date") or data.get("updated_at") or data.get("generated_at")
            if isinstance(data, dict)
            else None
        ),
    }


def _knowledge_files(ws: Path, ld: Path) -> list[tuple[str, str, Path]]:
    files: list[tuple[str, str, Path]] = []
    learning = project_root(ws)
    if learning.is_dir():
        for path in sorted(learning.rglob("*.md")):
            rel = path.relative_to(learning).as_posix()
            if rel.startswith(("cache/", "exports/")):
                continue
            files.append(("project", rel, path))
    if ld.is_dir():
        for path in sorted(ld.glob("*.md")):
            files.append(("global", path.name, path))
    return files


def _scan_index_entries(ws: Path, ld: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    entries: list[dict[str, Any]] = []
    fingerprints: list[dict[str, Any]] = []
    for scope, rel, path in _knowledge_files(ws, ld):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            entries.append(
                {
                    "ref": f"{scope}:{rel}",
                    "scope": scope,
                    "path": rel,
                    "title": Path(rel).stem,
                    "summary": f"Unreadable: {exc}",
                    "schema": None,
                    "concepts": [],
                    "headings": [],
                    "last_verified": None,
                    "bytes": 0,
                    "sha256": "",
                }
            )
            continue
        meta = _parse_note_meta(text, rel)
        digest = _sha256_text(text)
        fingerprints.append({"ref": f"{scope}:{rel}", "sha256": digest, "bytes": len(text.encode("utf-8"))})
        entries.append(
            {
                "ref": f"{scope}:{rel}",
                "scope": scope,
                "path": rel,
                **meta,
                "bytes": len(text.encode("utf-8")),
                "sha256": digest,
            }
        )
    return entries, fingerprints


def _index_path(ws: Path) -> Path:
    return project_root(ws) / "knowledge" / "_index.json"


def load_or_build_index(ws: Path, ld: Path, refresh: bool = False) -> tuple[dict[str, Any], bool]:
    path = _index_path(ws)
    entries, fingerprints = _scan_index_entries(ws, ld)
    if not refresh and path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if (
                existing.get("schema") == "knowledge-index/v1"
                and existing.get("tool_version") == TOOL_VERSION
                and existing.get("fingerprints") == fingerprints
                and isinstance(existing.get("entries"), list)
            ):
                return existing, True
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            pass
    return {
        "schema": "knowledge-index/v1",
        "tool_version": TOOL_VERSION,
        "generated_at": utc_now_iso(),
        "entries": entries,
        "fingerprints": fingerprints,
    }, False


def build_knowledge_index(workspace: str | Path, learner_dir: str | Path | None = None) -> dict[str, Any]:
    ws = resolve_workspace(workspace)
    ld = resolve_learner_dir(learner_dir)
    index, _ = load_or_build_index(ws, ld, refresh=True)
    path = _index_path(ws)
    written = False
    warning = None
    if project_root(ws).is_dir():
        try:
            written = atomic_write_json(path, index)
        except TutorError as exc:
            warning = f"index not written: {exc}"
    else:
        warning = "project learning workspace is missing; index was not written"
    return {
        "schema": "knowledge-index-result/v1",
        "data": {
            "workspace": str(ws),
            "learner_dir": str(ld),
            "index_path": str(path),
            "written": written,
            "entry_count": len(index["entries"]),
            "warning": warning,
            "entries": [
                {
                    "ref": entry["ref"],
                    "title": entry["title"],
                    "schema": entry.get("schema"),
                    "concepts": entry.get("concepts", []),
                }
                for entry in index["entries"]
            ],
        },
    }


def _summarize_competency(item: dict[str, Any]) -> dict[str, Any]:
    evidence = item.get("evidence", []) if isinstance(item.get("evidence"), list) else []
    types = sorted({str(ev.get("type")) for ev in evidence if isinstance(ev, dict) and ev.get("type")})
    return {
        "id": item.get("id"),
        "title": item.get("title"),
        "state": item.get("state"),
        "confidence": item.get("confidence"),
        "last_demonstrated": item.get("last_demonstrated"),
        "evidence_types": types,
        "independently_demonstrated": bool(set(types) & INDEPENDENT_EVIDENCE),
        "weaknesses": item.get("weaknesses", []),
        "revision_method": item.get("revision_method"),
        "sources": item.get("sources", []),
    }


def _scope_brief(scope: dict[str, Any] | None) -> dict[str, Any]:
    if not scope:
        return {}
    return {
        "objective": scope.get("objective"),
        "expected_outcome": scope.get("expected_outcome"),
        "included_topics": scope.get("included_topics", []),
        "excluded_topics": scope.get("excluded_topics", []),
        "required_depth": scope.get("required_depth"),
        "completion_criteria": scope.get("completion_criteria", []),
        "parking_lot": scope.get("parking_lot", []),
        "status": scope.get("status"),
    }


def _relevant_notes(index: dict[str, Any], objective: str, extra_text: str = "", limit: int = 5) -> list[dict[str, Any]]:
    query = _tokens(" ".join([objective or "", extra_text]))
    if not query:
        return []
    scored: list[tuple[int, str, dict[str, Any]]] = []
    for entry in index.get("entries", []):
        path = entry.get("path", "")
        if not path.startswith("knowledge/") or path == "knowledge/_index.json":
            continue
        haystack = " ".join(
            [
                entry.get("title", ""),
                entry.get("summary", ""),
                " ".join(entry.get("headings", [])),
                " ".join(entry.get("concepts", [])),
                path,
            ]
        )
        overlap = query & _tokens(haystack)
        if not overlap:
            continue
        # Prefer shared concept identifiers and titles over incidental summary words.
        score = len(overlap) * 2
        score += 3 * len(query & _tokens(" ".join(entry.get("concepts", [])) + " " + entry.get("title", "")))
        scored.append((score, entry.get("ref", ""), entry))
    scored.sort(key=lambda row: (-row[0], row[1]))
    return [
        {
            "ref": entry["ref"],
            "title": entry.get("title"),
            "summary": entry.get("summary"),
            "concepts": entry.get("concepts", []),
            "schema": entry.get("schema"),
            "last_verified": entry.get("last_verified"),
        }
        for _, _, entry in scored[:limit]
    ]


def _read_optional(path: Path, schema: str) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = read_learning_data(path, required=False)
    except TutorError:
        return None
    if data and data.get("schema") == schema:
        return data
    return None


def _compact_summary_for_resume(item: dict[str, Any]) -> dict[str, Any]:
    summary = _summarize_competency(item)
    summary.pop("sources", None)  # merged provenance is already reflected in the passport record
    if not summary.get("weaknesses"):
        summary.pop("weaknesses", None)
    if summary.get("revision_method") == "Explain and apply it in a fresh example.":
        summary.pop("revision_method", None)
    return summary


def _compact_graph_for_resume(graph: Any) -> dict[str, Any]:
    """Keep the graph's structure without long prose reasons or mastery notes."""
    if not isinstance(graph, dict):
        return {}
    nodes = [
        {"id": node.get("id"), "title": node.get("title")}
        for node in graph.get("nodes", [])
        if isinstance(node, dict)
    ]
    edges: list[dict[str, Any]] = []
    for edge in graph.get("edges", []):
        if not isinstance(edge, dict):
            continue
        row: dict[str, Any] = {
            "parent": edge.get("parent"),
            "concept": edge.get("concept"),
            "type": edge.get("type"),
        }
        if edge.get("condition"):
            row["condition"] = edge.get("condition")
        edges.append(row)
    return {
        "nodes": nodes,
        "edges": edges,
        "note": "Compact graph from the passport; full reasons remain in the exported Markdown.",
    }


def _compact_queue_for_resume(queue: Any) -> list[dict[str, Any]]:
    """Keep actionable queue fields; drop priority arithmetic and explanatory basis."""
    if not isinstance(queue, list):
        return []
    keys = ("id", "state", "due_date", "priority", "weaknesses", "revision_method")
    compact: list[dict[str, Any]] = []
    for item in queue:
        if isinstance(item, dict):
            row = {key: item[key] for key in keys if key in item}
            if not row.get("weaknesses"):
                row.pop("weaknesses", None)
            compact.append(row)
    return compact


def resume_from_passport(passport_path: str | Path, budget: int = 6000) -> dict[str, Any]:
    path = Path(passport_path).expanduser().resolve()
    data = read_learning_data(path, required=True)
    if not data or data.get("schema") != "learning-passport/v1":
        raise TutorError(f"{path} is not a learning-passport/v1 document")
    comps = data.get("competencies", [])
    summary_comps = [_compact_summary_for_resume(item) for item in comps if isinstance(item, dict)]
    summary_comps.sort(key=lambda item: (STATE_RANK.get(item.get("state"), 0), item.get("id", "")))
    scope = dict(data.get("scope", {})) if isinstance(data.get("scope"), dict) else {}
    scope.pop("objective", None)  # duplicate of the top-level objective
    repo_knowledge = data.get("repository_knowledge", {})
    if isinstance(repo_knowledge, dict):
        repo_knowledge = dict(repo_knowledge)
        notes = repo_knowledge.get("notes")
        if isinstance(notes, list):
            repo_knowledge["notes"] = [
                note for note in notes if not (isinstance(note, dict) and not note.get("summary"))
            ]
    payload = {
        "schema": "learning-resume/v1",
        "data": {
            "initialized": True,
            "source": "exported-passport",
            "passport_path": str(path),
            "passport_generated_at": data.get("generated_at"),
            "objective": data.get("objective"),
            "scope": scope,
            "session": data.get("session", {}),
            "completed_topics": data.get("completed_topics", []),
            "competency_summaries": summary_comps,
            "prerequisites": _compact_graph_for_resume(data.get("prerequisites", {})),
            "distinctions": data.get("distinctions", {}),
            "engineering_patterns": data.get("engineering_patterns", []),
            "repository_knowledge": repo_knowledge,
            "resources": data.get("resources"),
            "known_weaknesses": data.get("known_weaknesses", []),
            "revision_queue": _compact_queue_for_resume(data.get("revision_queue", [])),
            "next_action": data.get("next_recommended_action"),
            "continuing_guidance": "Continue from next_action. Verify understanding with fresh evidence; do not assume mastery from the passport alone.",
        },
    }
    return payload


def build_resume(
    workspace: str | Path,
    learner_dir: str | Path | None = None,
    budget: int = 6000,
    passport: str | Path | None = None,
) -> dict[str, Any]:
    if passport:
        payload = resume_from_passport(passport, budget)
        text = fit_payload(
            payload,
            budget,
            keep_data=["initialized", "source", "objective", "next_action"],
        )
        return json.loads(text)

    ws = resolve_workspace(workspace)
    ld = resolve_learner_dir(learner_dir)
    learning = project_root(ws)
    if not learning.is_dir():
        payload = {
            "schema": "learning-resume/v1",
            "data": {
                "initialized": False,
                "persistence_available": False,
                "workspace": str(ws),
                "note": "No project learning workspace was found. Explain the limitation; continue with in-session context or create Markdown notes if the host can persist files.",
                "next_action": "Ask for the learning objective or repository, then create a Scope Contract when persistence is available.",
            },
        }
        return json.loads(fit_payload(payload, budget, keep_data=["initialized", "persistence_available", "note"]))

    scope = _load_doc(learning / "current" / "scope.md", "scope-contract/v1", required=False)
    session = _load_doc(learning / "current" / "session-state.md", "session-state/v1", required=False)
    graph = _load_doc(learning / "current" / "dependency-graph.md", "dependency-graph/v1", required=False)
    comps, _, _ = load_competencies(ws, ld)
    schedule = schedule_competencies(comps, today_iso())
    due = schedule["due"]
    index, index_hit = load_or_build_index(ws, ld, refresh=False)
    objective = (scope or {}).get("objective") or (session or {}).get("current_objective") or ""
    concept_terms = " ".join(item.get("id", "").replace(".", " ").replace(":", " ") for item in comps)
    scope_terms = " ".join((scope or {}).get("included_topics", []) or [])
    notes = _relevant_notes(index, objective, concept_terms + " " + scope_terms, limit=5)
    summaries = [_summarize_competency(item) for item in comps]
    # Put most relevant / least secure items first before the budget trimmer.
    summaries.sort(key=lambda item: (0 if item["state"] == "needs_revision" else 1, STATE_RANK.get(item["state"], 0), item["id"] or ""))
    session_brief = {}
    if session:
        session_brief = {
            key: session.get(key)
            for key in ("workflow", "phase", "current_objective", "completed_topics", "outstanding_confusion", "next_action", "last_activity", "updated_at")
        }
    payload = {
        "schema": "learning-resume/v1",
        "data": {
            "initialized": True,
            "persistence_available": True,
            "source": "project-learning-workspace",
            "workspace": str(ws),
            "objective": objective,
            "scope": _scope_brief(scope),
            "session": session_brief,
            "completed_topics": (session or {}).get("completed_topics", []),
            "competency_summaries": summaries,
            "prerequisites": {
                "node_count": len((graph or {}).get("nodes", [])),
                "edge_count": len((graph or {}).get("edges", [])),
                "note": "Use `knowledge prerequisites <concept>` for an ordered missing-prerequisite plan.",
            },
            "relevant_notes": notes,
            "revision_due": due,
            "next_action": (session or {}).get("next_action") or "Inspect the scope and continue the next unfinished teaching loop.",
            "continuing_guidance": "Resume from next_action. Do not repeat completed topics unless revision evidence calls for it. Ask for evidence before raising competency states.",
            "index": {"cache_hit": index_hit, "entries": len(index.get("entries", []))},
        },
    }
    text = fit_payload(
        payload,
        budget,
        keep_data=[
            "initialized",
            "persistence_available",
            "source",
            "objective",
            "next_action",
            "session",
            "scope",
            "revision_due",
            "relevant_notes",
        ],
    )
    return json.loads(text)


def _full_registry_items(path: Path, source: str) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = read_learning_data(path, required=True)
    if not data or data.get("schema") != "competency-registry/v1":
        return []
    items = data.get("competencies", [])
    result = []
    for item in items:
        if isinstance(item, dict):
            copied = json.loads(json.dumps(item))
            copied["sources"] = [source]
            result.append(copied)
    return result


def export_passport(
    workspace: str | Path,
    learner_dir: str | Path | None = None,
    output: str | Path | None = None,
) -> dict[str, Any]:
    ws = resolve_workspace(workspace)
    ld = resolve_learner_dir(learner_dir)
    learning = project_root(ws)
    if not learning.is_dir():
        raise TutorError("project learning workspace is missing; nothing to export")
    scope = _load_doc(learning / "current" / "scope.md", "scope-contract/v1", required=False)
    session = _load_doc(learning / "current" / "session-state.md", "session-state/v1", required=False)
    graph = _load_doc(learning / "current" / "dependency-graph.md", "dependency-graph/v1", required=False)
    comps, _, _ = load_competencies(ws, ld)
    profile = _read_optional(ld / "profile.md", "learner-profile/v1")
    prefs = _read_optional(ld / "teaching-preferences.md", "teaching-preferences/v1")
    resources = _read_optional(learning / "resources" / "resource-map.md", "resource-map/v1")
    schedule = schedule_competencies(comps, today_iso())
    index, _ = load_or_build_index(ws, ld, refresh=False)

    repo_maps: list[dict[str, Any]] = []
    for scope_name, rel, path in _knowledge_files(ws, ld):
        if scope_name != "project" or not rel.startswith("knowledge/repository-notes/"):
            continue
        data = _read_optional(path, "repository-map/v1")
        if data:
            repo_maps.append({"ref": rel, **data})
    resource_notes = [
        {"ref": entry["ref"], "title": entry["title"], "summary": entry["summary"]}
        for entry in index.get("entries", [])
        if entry.get("scope") == "project" and entry.get("path", "").startswith("knowledge/repository-notes/")
    ]

    def notes_under(prefix: str) -> list[dict[str, Any]]:
        return [
            {
                "ref": entry["ref"],
                "title": entry.get("title"),
                "summary": entry.get("summary"),
                "concepts": entry.get("concepts", []),
                "last_verified": entry.get("last_verified"),
            }
            for entry in index.get("entries", [])
            if entry.get("scope") == "project" and entry.get("path", "").startswith(prefix)
        ]

    explained: list[str] = []
    guided: list[str] = []
    independent: list[str] = []
    uncertain: list[str] = []
    for item in comps:
        cid = item["id"]
        evidence = item.get("evidence", []) if isinstance(item.get("evidence"), list) else []
        types = {ev.get("type") for ev in evidence if isinstance(ev, dict)}
        if types & INDEPENDENT_EVIDENCE:
            independent.append(cid)
        elif types & {"applies_with_guidance"}:
            guided.append(cid)
        elif types & {"recognizes", "explains"}:
            explained.append(cid)
        if item.get("state") in {"unknown", "needs_revision"}:
            uncertain.append(cid)
    known_weaknesses = [
        {"id": item["id"], "weaknesses": item.get("weaknesses", []), "revision_method": item.get("revision_method")}
        for item in comps
        if item.get("weaknesses")
    ]
    session_brief = {
        key: (session or {}).get(key)
        for key in ("workflow", "phase", "current_objective", "completed_topics", "outstanding_confusion", "next_action", "last_activity", "updated_at")
    }
    next_action = (session or {}).get("next_action") or "Choose the next smallest teaching activity toward the scope's expected outcome."
    payload = {
        "schema": "learning-passport/v1",
        "generated_at": utc_now_iso(),
        "project": ws.name,
        "objective": (scope or {}).get("objective") or (session or {}).get("current_objective") or "",
        "scope": _scope_brief(scope),
        "session": session_brief,
        "completed_topics": (session or {}).get("completed_topics", []),
        "competencies": comps,
        "distinctions": {
            "explained_or_recognised_only": sorted(explained),
            "practised_with_guidance_no_independent_evidence": sorted(guided),
            "demonstrated_independently": sorted(independent),
            "uncertain_or_needs_revision": sorted(uncertain),
            "note": "A topic listed as completed is not automatically mastered. Only independent evidence supports practised/proficient states.",
        },
        "prerequisites": {
            "nodes": (graph or {}).get("nodes", []),
            "edges": (graph or {}).get("edges", []),
        },
        "engineering_patterns": notes_under("knowledge/engineering-patterns/"),
        "repository_knowledge": {"maps": repo_maps, "notes": resource_notes},
        "known_weaknesses": known_weaknesses,
        "revision_queue": schedule["due"],
        "resources": resources.get("resources", []) if resources else [],
        "learner_profile": profile,
        "teaching_preferences": prefs,
        "next_recommended_action": next_action,
        "uncertainties": [
            "Unverified repository notes must be re-checked against the current commit.",
            "Competency states remain conditional on the evidence dates shown.",
            "External resources marked not-accessed or unavailable were not verified.",
        ],
    }
    passport_json = compact_json(payload)

    def res_lines(items: list[Any], empty: str = "None recorded.") -> list[str]:
        if not items:
            return [f"- {empty}"]
        return [f"- {item}" for item in items]

    md: list[str] = []
    md.append("# Learning Passport")
    md.append("")
    md.append(f"- **Generated:** {payload['generated_at']}")
    md.append(f"- **Project:** {payload['project']}")
    md.append(f"- **Objective:** {payload['objective'] or 'Not set'}")
    md.append(f"- **Status:** {(scope or {}).get('status', 'unknown')}")
    md.append("")
    md.append("This passport is a portable handoff. It separates what was explained from what was practised and independently demonstrated. It does not prove mastery without fresh evidence.")
    md.append("")
    md.append("## Scope and exclusions")
    md.append("")
    if scope:
        md.append(f"- **Expected outcome:** {scope.get('expected_outcome')}")
        md.append(f"- **Required depth:** {scope.get('required_depth')}")
        md.append("- **Included topics:**")
        md.extend("  " + line for line in res_lines(scope.get("included_topics", [])))
        md.append("- **Excluded topics:**")
        md.extend("  " + line for line in res_lines(scope.get("excluded_topics", [])))
        md.append("- **Completion criteria:**")
        md.extend("  " + line for line in res_lines(scope.get("completion_criteria", [])))
        md.append("- **Parking lot (out of current scope):**")
        md.extend("  " + line for line in res_lines(scope.get("parking_lot", [])))
    else:
        md.append("- No scope contract was found.")
    md.append("")
    md.append("## Current session")
    md.append("")
    if session:
        for key in ("workflow", "phase", "outstanding_confusion", "last_activity", "updated_at"):
            md.append(f"- **{key}:** {session.get(key)}")
        md.append("- **Completed topics:**")
        md.extend("  " + line for line in res_lines(session.get("completed_topics", [])))
    else:
        md.append("- No session state was found.")
    md.append("")
    md.append("## Competency distinctions")
    md.append("")
    md.append("### Explained or recognised only")
    md.append("")
    md.extend(res_lines(payload["distinctions"]["explained_or_recognised_only"]))
    md.append("")
    md.append("### Practised with guidance, no independent evidence")
    md.append("")
    md.extend(res_lines(payload["distinctions"]["practised_with_guidance_no_independent_evidence"]))
    md.append("")
    md.append("### Demonstrated independently")
    md.append("")
    md.extend(res_lines(payload["distinctions"]["demonstrated_independently"]))
    md.append("")
    md.append("### Uncertain or needing revision")
    md.append("")
    md.extend(res_lines(payload["distinctions"]["uncertain_or_needs_revision"]))
    md.append("")
    md.append("## Evidence ledger")
    md.append("")
    if comps:
        md.append("| Concept | State | Confidence | Last evidence | Evidence types | Sources |")
        md.append("|---|---|---|---|---|---|")
        for item in comps:
            evidence = item.get("evidence", []) if isinstance(item.get("evidence"), list) else []
            etypes = ", ".join(sorted({str(ev.get("type")) for ev in evidence if isinstance(ev, dict)})) or "none"
            md.append(
                f"| `{item['id']}` {item.get('title', '')} | {item.get('state')} | {item.get('confidence')} | "
                f"{item.get('last_demonstrated')} | {etypes} | {', '.join(item.get('sources', []))} |"
            )
    else:
        md.append("No competency records yet.")
    md.append("")
    md.append("### Evidence details")
    md.append("")
    if comps:
        for item in comps:
            md.append(f"#### `{item['id']}` — {item.get('title', '')}")
            for ev in item.get("evidence", []):
                note = f" — {ev.get('note')}" if ev.get("note") else ""
                md.append(f"- {ev.get('date')} — `{ev.get('type')}`{note}")
            if item.get("weaknesses"):
                md.append(f"- Weaknesses: {'; '.join(item['weaknesses'])}")
            md.append(f"- Recommended revision: {item.get('revision_method')}")
            md.append("")
    else:
        md.append("None recorded.")
        md.append("")
    md.append("## Prerequisites")
    md.append("")
    if graph and graph.get("nodes"):
        md.append("| Concept | Title |")
        md.append("|---|---|")
        for node in graph.get("nodes", []):
            md.append(f"| `{node.get('id')}` | {node.get('title')} |")
        md.append("")
        md.append("| Prerequisite | Requires | For | Type | Reason | Condition |")
        md.append("|---|---|---|---|---|---|")
        for edge in graph.get("edges", []):
            md.append(
                f"| `{edge.get('parent')}` | {edge.get('required_mastery')} | `{edge.get('concept')}` | "
                f"{edge.get('type')} | {edge.get('reason')} | {edge.get('condition') or '—'} |"
            )
    else:
        md.append("No dependency graph records yet.")
    md.append("")
    md.append("## Engineering patterns learned")
    md.append("")
    if payload["engineering_patterns"]:
        for note in payload["engineering_patterns"]:
            md.append(f"- **{note.get('title')}** ({note.get('ref')}): {note.get('summary')}")
    else:
        md.append("- None recorded.")
    md.append("")
    md.append("## Repository knowledge")
    md.append("")
    if repo_maps:
        for repo_map in repo_maps:
            md.append(f"### {repo_map.get('repo_name') or repo_map.get('ref')} ({repo_map.get('ref')})")
            md.append(f"- Objective: {repo_map.get('objective')}")
            md.append(f"- Depth: {repo_map.get('depth')}")
            md.append(f"- Verified commit: {repo_map.get('last_verified_commit')} on {repo_map.get('last_verified_date')}")
            md.append(f"- Architecture: {repo_map.get('architecture_summary')}")
            if repo_map.get("important_files"):
                md.append("- Important files:")
                for imp in repo_map["important_files"]:
                    md.append(f"  - `{imp.get('path')}` — {imp.get('role')}")
            if repo_map.get("execution_flows"):
                md.append("- Execution flows:")
                for flow in repo_map["execution_flows"]:
                    steps = " → ".join(str(s.get("path") or s.get("step") or s) for s in flow.get("steps", []))
                    md.append(f"  - {flow.get('name')}: {steps}")
            if repo_map.get("uncertainties"):
                md.append("- Uncertainties: " + "; ".join(repo_map["uncertainties"]))
            md.append("")
    if resource_notes:
        md.append("Repository notes:")
        for note in resource_notes:
            md.append(f"- `{note['ref']}` — {note['title']}: {note['summary']}")
    if not repo_maps and not resource_notes:
        md.append("- None recorded.")
    md.append("")
    md.append("## Known weaknesses")
    md.append("")
    if known_weaknesses:
        for weak in known_weaknesses:
            md.append(f"- `{weak['id']}`: {'; '.join(weak['weaknesses'])}. Revision: {weak['revision_method']}")
    else:
        md.append("- None recorded.")
    md.append("")
    md.append("## Revision queue")
    md.append("")
    if schedule["due"]:
        md.append("| Concept | State | Due | Days overdue | Revision type | Priority |")
        md.append("|---|---|---|---|---|---|")
        for due in schedule["due"]:
            md.append(
                f"| `{due['id']}` | {due['state']} | {due['due_date']} | {due['days_overdue']} | "
                f"{due['revision_type']} | {due['priority']} |"
            )
    else:
        md.append("- Nothing is due on the scheduling date.")
    md.append("")
    md.append("## Resources")
    md.append("")
    if payload["resources"]:
        for res in payload["resources"]:
            md.append(
                f"- **{res.get('name')}** ({res.get('kind')}; {res.get('access_status')}) — {res.get('source')}, "
                f"{res.get('location')}. Covers: {', '.join(res.get('concepts_covered', []))}. "
                f"Gaps: {', '.join(res.get('coverage_gaps', [])) or 'none recorded'}."
            )
    else:
        md.append("- None recorded.")
    md.append("")
    md.append("## Next recommended action")
    md.append("")
    md.append(next_action)
    md.append("")
    md.append("## Uncertainties and handoff rules")
    md.append("")
    md.extend(res_lines(payload["uncertainties"]))
    md.append("- Verify competency with fresh evidence before marking it mastered.")
    md.append("- Do not treat a completed topic as independent competence.")
    md.append("")
    md.append("## Machine-readable handoff")
    md.append("")
    md.append("```json learning-data")
    md.append(passport_json)
    md.append("```")
    md.append("")
    text = "\n".join(md)

    out_path = Path(output).expanduser() if output else learning / "exports" / "learning-passport.md"
    if not out_path.is_absolute():
        out_path = ws / out_path
    written = atomic_write(out_path, text)
    size = len(text.encode("utf-8"))
    return {
        "schema": "passport-export/v1",
        "data": {
            "path": str(out_path),
            "written": written,
            "bytes": size,
            "estimated_tokens_approx": (size + 3) // 4,
            "estimate_note": "approx tokens = chars/4; not tokenizer-measured",
            "objective": payload["objective"],
            "next_action": next_action,
            "competency_count": len(comps),
            "revision_due_count": len(schedule["due"]),
        },
    }
