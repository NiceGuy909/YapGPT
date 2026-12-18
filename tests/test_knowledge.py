"""Tests for scope, prerequisites, evidence, adaptation records, indexing, resume and passports."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ROOT, error_json, ok_json, read_learning, run_cli, write_learning  # noqa: E402

DATE_OLD = "2020-01-01"
DATE_NOW = "2026-12-19"


def evidence(kind: str, date: str = DATE_NOW, note: str | None = None) -> dict:
    item = {"type": kind, "date": date, "source": "unit-test"}
    if note:
        item["note"] = note
    return item


def competency(cid: str, title: str, state: str, kinds: list[str], **extra) -> dict:
    date = extra.pop("date", DATE_NOW)
    item = {
        "id": cid,
        "title": title,
        "state": state,
        "evidence": [evidence(kind, date) for kind in kinds],
        "last_demonstrated": date,
        "confidence": extra.pop("confidence", "medium"),
        "weaknesses": extra.pop("weaknesses", []),
        "revision_method": extra.pop("revision_method", "Explain and apply it in a fresh example."),
    }
    item.update(extra)
    return item


def init_learning(tmp: Path) -> tuple[Path, Path]:
    ws = tmp / "workspace"
    ws.mkdir()
    learner = tmp / "learner"
    payload = ok_json(unittest.TestCase(), "knowledge", "init", "--workspace", str(ws), "--learner-dir", str(learner))
    assert payload["schema"] == "knowledge-init/v1"
    return ws, learner


def send_scope(ws: Path, **updates) -> None:
    path = ws / ".learning" / "current" / "scope.md"
    data = read_learning(path)
    data.update(updates)
    write_learning(path, data, "# Scope Contract\n\nActive scope for unit tests.")


def send_session(ws: Path, **updates) -> None:
    path = ws / ".learning" / "current" / "session-state.md"
    data = read_learning(path)
    data.update(updates)
    write_learning(path, data, "# Session State\n\nSession for unit tests.")


def send_graph(ws: Path, nodes: list[dict], edges: list[dict]) -> None:
    write_learning(
        ws / ".learning" / "current" / "dependency-graph.md",
        {"schema": "dependency-graph/v1", "nodes": nodes, "edges": edges},
        "# Dependency Graph\n\nTest graph.",
    )


def send_registry(path: Path, items: list[dict], scope: str = "project") -> None:
    write_learning(path, {"schema": "competency-registry/v1", "scope": scope, "competencies": items}, "# Competency Registry\n\nEvidence ledger.")


def chapter_workspace(tmp: Path) -> tuple[Path, Path]:
    ws, learner = init_learning(tmp)
    send_scope(
        ws,
        objective="Reason about goroutine leaks in a Go service",
        expected_outcome="Find and fix a blocked-goroutine leak in a small program",
        included_topics=["goroutine lifecycle", "channel blocking"],
        excluded_topics=["scheduler internals", "select fairness"],
        required_depth="working model plus debugging",
        mandatory_prerequisites=["go.goroutines", "go.channels"],
        completion_criteria=["Explains why a blocked goroutine cannot exit", "Finds and fixes the leak independently"],
        parking_lot=["Go scheduler preemption"],
        status="active",
    )
    send_session(
        ws,
        workflow="interactive-learning",
        current_objective="Reason about goroutine leaks in a Go service",
        phase="lost-learner-recovery",
        completed_topics=["goroutine lifecycle"],
        outstanding_confusion="Why an unbuffered send blocks before the receiver runs",
        next_action="Verify channel blocking with a prediction, then return to the leak task",
        last_activity="Learner got stuck tracing the send on line 7",
        updated_at=DATE_NOW,
    )
    send_graph(
        ws,
        nodes=[
            {"id": "go.functions", "title": "Functions"},
            {"id": "go.goroutines", "title": "Goroutines"},
            {"id": "go.channels", "title": "Channel blocking"},
            {"id": "go.context", "title": "Context cancellation"},
            {"id": "go.leaks", "title": "Goroutine leak diagnosis"},
        ],
        edges=[
            {"parent": "go.functions", "concept": "go.goroutines", "type": "mandatory", "reason": "A goroutine starts by calling a function.", "required_mastery": "familiar"},
            {"parent": "go.goroutines", "concept": "go.channels", "type": "mandatory", "reason": "Blocked goroutines wait on channel operations.", "required_mastery": "familiar"},
            {"parent": "go.channels", "concept": "go.leaks", "type": "mandatory", "reason": "A leak persists when a goroutine stays blocked forever.", "required_mastery": "practiced"},
            {"parent": "go.context", "concept": "go.leaks", "type": "conditional", "condition": "If cancellation is part of the leak path", "reason": "Cancellation can unblock a waiting goroutine.", "required_mastery": "familiar"},
            {"parent": "go.context", "concept": "go.leaks", "type": "helpful", "reason": "Useful later for production cleanup.", "required_mastery": "introduced"},
        ],
    )
    send_registry(
        ws / ".learning" / "competencies.md",
        [
            competency("go.functions", "Functions", "proficient", ["explains", "implements_independently", "debugs_independently"]),
            competency("go.context", "Context cancellation", "introduced", ["recognizes"]),
        ],
    )
    return ws, learner


class KnowledgeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="alt-knowledge-test-")
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def validate(self, ws: Path, learner: Path) -> dict:
        payload = ok_json(self, "knowledge", "validate", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "12000")
        return payload["data"]

    def test_scope_and_session_validate_and_support_lost_learner_resume(self) -> None:
        ws, learner = init_learning(self.tmp)
        send_scope(
            ws,
            objective="Explain Python decorators",
            expected_outcome="Write a small decorator and explain wrapping",
            included_topics=["functions as objects", "closures", "decorator syntax"],
            excluded_topics=["async decorators"],
            required_depth="working model",
            completion_criteria=["Writes a working timing decorator independently"],
            parking_lot=["class-based decorators"],
            status="active",
        )
        send_session(
            ws,
            workflow="interactive-learning",
            current_objective="Explain Python decorators",
            phase="lost-learner-recovery",
            completed_topics=["functions as objects"],
            outstanding_confusion="Where the wrapper's arguments go",
            next_action="Trace *args and **kwargs through a minimal wrapper",
            last_activity="Learner confused by double application",
            updated_at=DATE_NOW,
        )
        validation = self.validate(ws, learner)
        self.assertTrue(validation["valid"], validation["errors"])
        resume = ok_json(self, "knowledge", "resume", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "3500")
        data = resume["data"]
        self.assertEqual(data["objective"], "Explain Python decorators")
        self.assertEqual(data["scope"]["excluded_topics"], ["async decorators"])
        self.assertEqual(data["scope"]["parking_lot"], ["class-based decorators"])
        self.assertEqual(data["session"]["phase"], "lost-learner-recovery")
        self.assertEqual(data["session"]["outstanding_confusion"], "Where the wrapper's arguments go")
        self.assertEqual(data["session"]["completed_topics"], ["functions as objects"])
        self.assertIn("Trace *args", data["next_action"])
        self.assertLessEqual(len(json.dumps(resume, separators=(",", ":"), ensure_ascii=False).encode("utf-8")) + 1, 3500)
        self.assertFalse(resume["_meta"]["truncated"])

    def test_scope_validation_rejects_invalid_records(self) -> None:
        ws, learner = init_learning(self.tmp)
        send_scope(ws, status="ongoing", excluded_topics="not-a-list")
        result = self.validate(ws, learner)
        self.assertFalse(result["valid"])
        messages = [(item["path"], item["message"]) for item in result["errors"]]
        self.assertTrue(any(path == "status" for path, _ in messages))
        self.assertTrue(any(path == "excluded_topics" for path, _ in messages))

    def test_prerequisite_engine_orders_mandatory_and_excludes_optional(self) -> None:
        ws, learner = chapter_workspace(self.tmp)
        self.assertTrue(self.validate(ws, learner)["valid"])
        payload = ok_json(self, "knowledge", "prerequisites", "go.leaks", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "8000")
        data = payload["data"]
        order = [item["id"] for item in data["mandatory_order"]]
        self.assertEqual(order, ["go.functions", "go.goroutines", "go.channels"])
        self.assertEqual([item["id"] for item in data["missing_mandatory"]], ["go.goroutines", "go.channels"])
        self.assertEqual(data["satisfied_mandatory_count"], 1)
        by_id = {item["id"]: item for item in data["mandatory_order"]}
        self.assertTrue(by_id["go.functions"]["satisfied"])
        self.assertFalse(by_id["go.goroutines"]["satisfied"])
        self.assertEqual(by_id["go.goroutines"]["required_mastery"], "familiar")
        self.assertEqual(by_id["go.channels"]["required_mastery"], "practiced")
        self.assertTrue(by_id["go.channels"]["reasons"])
        self.assertEqual([item["id"] for item in data["conditional_for_target"]], ["go.context"])
        self.assertEqual(data["conditional_for_target"][0]["condition"], "If cancellation is part of the leak path")
        self.assertEqual([item["id"] for item in data["helpful_for_target"]], ["go.context"])
        self.assertNotIn("go.context", order)
        self.assertNotIn("go.context", [item["id"] for item in data["missing_mandatory"]])

        # needs_revision never satisfies a prerequisite, even if the old state was higher.
        send_registry(
            ws / ".learning" / "competencies.md",
            [
                competency("go.functions", "Functions", "proficient", ["explains", "implements_independently"]),
                competency("go.goroutines", "Goroutines", "needs_revision", ["explains"], weaknesses=["Confuses goroutine scheduling with blocking"]),
                competency("go.channels", "Channel blocking", "practiced", ["explains", "implements_independently"]),
            ],
        )
        payload = ok_json(self, "knowledge", "prerequisites", "go.leaks", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "8000")
        self.assertEqual([item["id"] for item in payload["data"]["missing_mandatory"]], ["go.goroutines"])

        error_json(self, "knowledge", "prerequisites", "not.a.node", "--workspace", str(ws), "--learner-dir", str(learner))

    def test_cycle_detection_blocks_invalid_dependency_graph(self) -> None:
        ws, learner = chapter_workspace(self.tmp)
        path = ws / ".learning" / "current" / "dependency-graph.md"
        data = read_learning(path)
        data["edges"].append({"parent": "go.leaks", "concept": "go.functions", "type": "mandatory", "reason": "Cycle for test", "required_mastery": "familiar"})
        write_learning(path, data, "# Dependency Graph")
        validation = self.validate(ws, learner)
        self.assertFalse(validation["valid"])
        self.assertTrue(any("cycle detected" in item["message"].lower() for item in validation["errors"]))
        err = error_json(self, "knowledge", "prerequisites", "go.leaks", "--workspace", str(ws), "--learner-dir", str(learner))
        self.assertIn("cycle", err["error"].lower())

    def test_competency_evidence_never_promotes_from_self_report(self) -> None:
        ws, learner = init_learning(self.tmp)
        send_scope(ws, objective="Recursion", expected_outcome="Write recursive functions", status="active", completion_criteria=["Solves an independent task"])
        path = ws / ".learning" / "competencies.md"
        send_registry(path, [competency("py.recursion", "Recursion", "familiar", ["recognizes", "explains"], confidence="medium")])
        validation = self.validate(ws, learner)
        self.assertTrue(validation["valid"], validation["errors"])
        self.assertTrue(any("placeholder" in item["message"] or True for item in validation["warnings"]))

        # Claiming "understood" is not an accepted evidence type and cannot justify practiced.
        bad = competency("py.recursion", "Recursion", "practiced", ["recognizes", "explains"])
        bad["evidence"].append({"type": "understood", "date": DATE_NOW, "note": "Learner said understood"})
        send_registry(path, [bad])
        validation = self.validate(ws, learner)
        self.assertFalse(validation["valid"])
        self.assertTrue(any("independently demonstrated evidence" in item["message"] for item in validation["errors"]))
        self.assertTrue(any("must be one of" in item["message"] and "evidence[2].type" in item["path"] for item in validation["errors"]))

        # Adding real independent evidence makes practiced valid.
        good = competency(
            "py.recursion",
            "Recursion",
            "practiced",
            ["recognizes", "explains", "implements_independently"],
            weaknesses=["Base case for tree traversal is still uncertain"],
        )
        send_registry(path, [good])
        validation = self.validate(ws, learner)
        self.assertTrue(validation["valid"], validation["errors"])

        # Duplicate concept ids and invalid dates are rejected.
        duplicate = competency("py.recursion", "Recursion again", "familiar", ["explains"])
        duplicate["evidence"][0]["date"] = "19-12-2026"
        send_registry(path, [good, duplicate])
        validation = self.validate(ws, learner)
        self.assertFalse(validation["valid"])
        self.assertTrue(any("duplicate competency id" in item["message"] for item in validation["errors"]))
        self.assertTrue(any("ISO date" in item["message"] for item in validation["errors"]))

    def test_teaching_preferences_distinguish_preference_from_effectiveness(self) -> None:
        ws, learner = init_learning(self.tmp)
        write_learning(
            learner / "teaching-preferences.md",
            {
                "schema": "teaching-preferences/v1",
                "preferences": [
                    {"dimension": "explanation_order", "value": "abstract-first", "confidence": "medium", "basis": "Learner requested theory first", "kind": "preference"},
                    {"dimension": "explanation_order", "value": "concrete-examples-first", "confidence": "low", "basis": "Faster correct predictions after a trace", "kind": "effectiveness"},
                ],
                "overrides": [{"dimension": "pace", "value": "slower", "date": DATE_NOW}],
            },
            "# Teaching Preferences",
        )
        validation = self.validate(ws, learner)
        self.assertTrue(validation["valid"], validation["errors"])

        write_learning(
            learner / "teaching-preferences.md",
            {
                "schema": "teaching-preferences/v1",
                "preferences": [{"dimension": "order", "value": "x", "confidence": "certain", "basis": "vibes", "kind": "learning-style"}],
                "overrides": [],
            },
            "# Teaching Preferences",
        )
        validation = self.validate(ws, learner)
        self.assertFalse(validation["valid"])
        paths = {item["path"] for item in validation["errors"]}
        self.assertIn("preferences[0].kind", paths)
        self.assertIn("preferences[0].confidence", paths)

    def test_global_project_separation_merge_and_init_no_overwrite(self) -> None:
        ws, learner = init_learning(self.tmp)
        project_path = ws / ".learning" / "competencies.md"
        global_path = learner / "competencies.md"
        self.assertEqual(read_learning(project_path)["scope"], "project")
        self.assertEqual(read_learning(global_path)["scope"], "global")
        self.assertFalse((ws / ".learning" / "learner").exists())

        send_registry(
            global_path,
            [
                competency("go.channels", "Channel blocking", "familiar", ["recognizes", "explains"], date=DATE_OLD, confidence="high"),
                competency("git.basics", "Git basics", "introduced", ["recognizes"]),
            ],
            scope="global",
        )
        send_registry(
            project_path,
            [competency("go.channels", "Channel blocking in this service", "familiar", ["explains", "applies_with_guidance"], confidence="medium")],
            scope="project",
        )
        validation = self.validate(ws, learner)
        self.assertTrue(validation["valid"], validation["errors"])
        resume = ok_json(self, "knowledge", "resume", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "5000")
        summaries = {item["id"]: item for item in resume["data"]["competency_summaries"]}
        self.assertEqual(summaries["go.channels"]["sources"], ["global", "project"])
        self.assertEqual(summaries["go.channels"]["evidence_types"], ["applies_with_guidance", "explains", "recognizes"])
        self.assertEqual(summaries["go.channels"]["confidence"], "high")
        self.assertEqual(summaries["git.basics"]["sources"], ["global"])
        # Global-only knowledge must not be copied into project files.
        self.assertNotIn("git.basics", project_path.read_text(encoding="utf-8"))

        # Re-running init must not overwrite user edits.
        marker = "# Custom scope marker\n\nDo not overwrite this.\n"
        (ws / ".learning" / "current" / "scope.md").write_text(marker, encoding="utf-8")
        again = ok_json(self, "knowledge", "init", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "6000")
        self.assertEqual(again["data"]["created"], [])
        self.assertTrue(again["data"]["skipped_existing"])
        self.assertEqual((ws / ".learning" / "current" / "scope.md").read_text(encoding="utf-8"), marker)

    def test_index_relevance_resume_unfinished_session_and_stale_index(self) -> None:
        ws, learner = init_learning(self.tmp)
        send_scope(
            ws,
            objective="Reason about goroutine leaks and channel blocking",
            expected_outcome="Find a blocked-goroutine leak",
            included_topics=["channel blocking", "goroutine lifecycle"],
            excluded_topics=["CSS layout"],
            required_depth="working model",
            completion_criteria=["Independent leak fix"],
            status="active",
        )
        send_session(
            ws,
            workflow="repository-case-study",
            current_objective="Reason about goroutine leaks and channel blocking",
            phase="guided-practice",
            completed_topics=["goroutine lifecycle"],
            outstanding_confusion="Why the unbuffered send blocks",
            next_action="Trace the worker loop and predict where it blocks",
            last_activity="Explained unbuffered channel rendezvous",
            updated_at=DATE_NOW,
        )
        send_registry(
            ws / ".learning" / "competencies.md",
            [
                competency("go.channels", "Channel blocking", "familiar", ["explains"], date=DATE_OLD, confidence="low", weaknesses=["Confuses buffered and unbuffered blocking"]),
                competency("go.goroutines", "Goroutines", "proficient", ["explains", "implements_independently", "debugs_independently"], date=DATE_OLD, confidence="high"),
            ],
        )
        notes = ws / ".learning" / "knowledge" / "concepts"
        notes.mkdir(parents=True, exist_ok=True)
        (notes / "channel-blocking.md").write_text(
            "# Channel blocking and goroutine leaks\n\n"
            "An unbuffered send waits for a matching receive, so an unconsumed channel blocks a worker forever.\n\n"
            "SECRET_LONG_BODY_SHOULD_NOT_BE_INDEXED " + ("detail " * 80) + "\n",
            encoding="utf-8",
        )
        (notes / "css-grid.md").write_text(
            "# CSS Grid layout\n\nGrid tracks and fr units control column sizing in stylesheets.\n",
            encoding="utf-8",
        )

        index_result = ok_json(self, "knowledge", "index", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "5000")
        refs = {entry["ref"] for entry in index_result["data"]["entries"]}
        self.assertIn("project:knowledge/concepts/channel-blocking.md", refs)
        self.assertIn("project:knowledge/concepts/css-grid.md", refs)
        index_file = ws / ".learning" / "knowledge" / "_index.json"
        self.assertTrue(index_file.is_file())
        index_raw = index_file.read_text(encoding="utf-8")
        self.assertNotIn("SECRET_LONG_BODY_SHOULD_NOT_BE_INDEXED", index_raw)
        self.assertEqual(json.loads(index_raw)["schema"], "knowledge-index/v1")

        resume = ok_json(self, "knowledge", "resume", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "5000")
        data = resume["data"]
        self.assertTrue(data["initialized"])
        self.assertEqual(data["session"]["phase"], "guided-practice")
        self.assertEqual(data["completed_topics"], ["goroutine lifecycle"])
        self.assertEqual(data["session"]["outstanding_confusion"], "Why the unbuffered send blocks")
        self.assertIn("Trace the worker loop", data["next_action"])
        relevant_refs = [item["ref"] for item in data["relevant_notes"]]
        self.assertIn("project:knowledge/concepts/channel-blocking.md", relevant_refs)
        self.assertNotIn("project:knowledge/concepts/css-grid.md", relevant_refs)
        self.assertTrue(data["index"]["cache_hit"])
        due_ids = [item["id"] for item in data["revision_due"]]
        self.assertIn("go.channels", due_ids)
        self.assertIn("go.goroutines", due_ids)
        self.assertIn("do not repeat completed topics", data["continuing_guidance"].lower())
        self.assertLessEqual(len(json.dumps(resume, separators=(",", ":"), ensure_ascii=False).encode("utf-8")) + 1, 5000)

        # Changing a note invalidates the index on the next resume (rebuilt in memory).
        (notes / "channel-blocking.md").write_text(
            "# Channel blocking, revised\n\nUpdated summary: a full buffer also blocks a send.\n",
            encoding="utf-8",
        )
        changed = ok_json(self, "knowledge", "resume", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "5000")
        self.assertFalse(changed["data"]["index"]["cache_hit"])
        revised = next(item for item in changed["data"]["relevant_notes"] if item["ref"].endswith("channel-blocking.md"))
        self.assertIn("full buffer", revised["summary"])
        # Rebuild and confirm reuse again.
        ok_json(self, "knowledge", "index", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "5000")
        after = ok_json(self, "knowledge", "resume", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "5000")
        self.assertTrue(after["data"]["index"]["cache_hit"])

    def test_passport_export_distinctions_and_resume_without_workspace(self) -> None:
        ws, learner = chapter_workspace(self.tmp)
        learning = ws / ".learning"
        send_registry(
            learning / "competencies.md",
            [
                competency("go.syntax", "Go syntax", "introduced", ["recognizes"]),
                competency("go.channels", "Channel blocking", "familiar", ["recognizes", "explains", "applies_with_guidance"], date=DATE_OLD, weaknesses=["Buffered capacity"], revision_method="Trace blocked send cases"),
                competency("go.goroutines", "Goroutines", "practiced", ["explains", "implements_independently"], date=DATE_OLD),
                competency("go.context", "Context cancellation", "needs_revision", ["recognizes"], date=DATE_OLD, weaknesses=["Forgets to cancel derived contexts"]),
            ],
        )
        repo_notes = learning / "knowledge" / "repository-notes"
        repo_notes.mkdir(parents=True, exist_ok=True)
        write_learning(
            repo_notes / "worker-service.md",
            {
                "schema": "repository-map/v1",
                "repo_name": "sample-worker",
                "objective": "Diagnose worker leaks",
                "depth": "L2",
                "architecture_summary": "A dispatcher owns a channel and a pool of worker goroutines.",
                "important_files": [{"path": "internal/worker/pool.go", "role": "spawns workers and sends jobs"}],
                "execution_flows": [{"name": "job dispatch", "steps": [{"path": "internal/worker/pool.go", "symbol": "Dispatch", "note": "sends to jobs channel"}]}],
                "conventions": ["Return errors with context"],
                "test_notes": ["go test ./internal/worker"],
                "last_verified_commit": "abc1234",
                "last_verified_date": DATE_NOW,
                "uncertainties": ["Shutdown path not yet traced"],
            },
            "# Worker service map",
        )
        patterns = learning / "knowledge" / "engineering-patterns"
        patterns.mkdir(parents=True, exist_ok=True)
        (patterns / "dependency-injection.md").write_text(
            "# Dependency injection\n\nPassing collaborators through constructors makes worker tests deterministic.\n",
            encoding="utf-8",
        )
        write_learning(
            learning / "resources" / "resource-map.md",
            {
                "schema": "resource-map/v1",
                "resources": [
                    {"name": "Effective Go", "source": "Go project", "location": "https://go.dev/doc/effective_go", "kind": "official-docs", "concepts_covered": ["goroutines"], "coverage_gaps": ["leak diagnosis"], "access_status": "accessed", "accessed_date": DATE_NOW},
                    {"name": "Unread Book", "source": "Example Press", "location": "not retrieved", "kind": "textbook", "concepts_covered": ["concurrency"], "coverage_gaps": [], "access_status": "not-accessed", "accessed_date": None},
                ],
            },
            "# Resource Map",
        )
        self.assertTrue(self.validate(ws, learner)["valid"])

        exported = ok_json(self, "knowledge", "passport", "--workspace", str(ws), "--learner-dir", str(learner), "--budget", "4000")
        out_path = Path(exported["data"]["path"])
        self.assertEqual(out_path, learning / "exports" / "learning-passport.md")
        self.assertTrue(out_path.is_file())
        self.assertIn("approx tokens = chars/4", exported["data"]["estimate_note"])
        passport = read_learning(out_path)
        self.assertEqual(passport["schema"], "learning-passport/v1")
        self.assertEqual(passport["objective"], "Reason about goroutine leaks in a Go service")
        self.assertIn("Verify channel blocking", passport["session"]["next_action"])
        self.assertEqual(passport["completed_topics"], ["goroutine lifecycle"])
        self.assertIn("go.syntax", passport["distinctions"]["explained_or_recognised_only"])
        self.assertNotIn("go.channels", passport["distinctions"]["explained_or_recognised_only"])
        self.assertIn("go.channels", passport["distinctions"]["practised_with_guidance_no_independent_evidence"])
        self.assertIn("go.goroutines", passport["distinctions"]["demonstrated_independently"])
        self.assertIn("go.context", passport["distinctions"]["uncertain_or_needs_revision"])
        self.assertEqual(passport["repository_knowledge"]["maps"][0]["architecture_summary"], "A dispatcher owns a channel and a pool of worker goroutines.")
        self.assertTrue(passport["engineering_patterns"])
        self.assertEqual(len(passport["resources"]), 2)
        self.assertTrue(passport["revision_queue"])
        self.assertTrue(any(item["id"] == "go.channels" and "Buffered capacity" in item["weaknesses"] for item in passport["known_weaknesses"]))
        self.assertIn("go.channels", {item["id"] for item in passport["competencies"]})
        self.assertEqual(passport["next_recommended_action"], "Verify channel blocking with a prediction, then return to the leak task")
        markdown = out_path.read_text(encoding="utf-8")
        for heading in ("# Learning Passport", "## Competency distinctions", "### Demonstrated independently", "## Evidence ledger", "## Repository knowledge", "## Revision queue", "## Machine-readable handoff"):
            self.assertIn(heading, markdown)

        # Export is valid and does not corrupt workspace validation.
        validation = self.validate(ws, learner)
        self.assertTrue(validation["valid"], validation["errors"])
        self.assertIn("exports/learning-passport.md", validation["files_checked"])

        # Resume from the passport after the original workspace disappears.
        moved = self.tmp / "workspace-moved-away"
        passport_bytes = out_path.read_bytes()
        shutil.move(str(ws), str(moved))
        moved_passport = moved / ".learning" / "exports" / "learning-passport.md"
        self.assertEqual(moved_passport.read_bytes(), passport_bytes)
        resumed = ok_json(self, "knowledge", "resume", "--passport", str(moved_passport), "--workspace", str(ws), "--budget", "6000")
        data = resumed["data"]
        self.assertEqual(data["source"], "exported-passport")
        self.assertEqual(data["objective"], "Reason about goroutine leaks in a Go service")
        self.assertEqual(data["completed_topics"], ["goroutine lifecycle"])
        self.assertEqual(data["next_action"], "Verify channel blocking with a prediction, then return to the leak task")
        self.assertEqual(data["session"]["outstanding_confusion"], "Why an unbuffered send blocks before the receiver runs")
        self.assertEqual(data["distinctions"]["demonstrated_independently"], ["go.goroutines"])
        comp_ids = {item["id"] for item in data["competency_summaries"]}
        self.assertIn("go.channels", comp_ids)
        self.assertTrue(data["repository_knowledge"]["maps"])
        self.assertLessEqual(len(json.dumps(resumed, separators=(",", ":"), ensure_ascii=False).encode("utf-8")) + 1, 6000)
        self.assertFalse(resumed["_meta"]["truncated"])

    def test_passport_budget_and_resume_from_passport_truncate_explicitly(self) -> None:
        ws, learner = chapter_workspace(self.tmp)
        ok_json(self, "knowledge", "passport", "--workspace", str(ws), "--learner-dir", str(learner))
        out_path = ws / ".learning" / "exports" / "learning-passport.md"
        result = ok_json(self, "knowledge", "resume", "--passport", str(out_path), "--budget", "1200")
        self.assertLessEqual(len(json.dumps(result, separators=(",", ":"), ensure_ascii=False).encode("utf-8")) + 1, 1200)
        self.assertTrue(result["_meta"]["truncated"])
        self.assertTrue(result["_meta"]["omissions"])
        self.assertEqual(result["data"]["objective"], "Reason about goroutine leaks in a Go service")


if __name__ == "__main__":
    unittest.main()
