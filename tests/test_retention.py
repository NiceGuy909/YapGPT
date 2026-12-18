"""Tests for deterministic spaced-revision scheduling and queue writing."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _support import ROOT, error_json, ok_json, read_learning, write_learning  # noqa: E402
from tutorlib.knowledge import init_workspace  # noqa: E402
from tutorlib.retention import schedule_competencies  # noqa: E402

TODAY = "2026-01-10"


def comp(cid: str, state: str, last: str | None, confidence: str = "medium", weaknesses: list[str] | None = None) -> dict:
    kinds = {
        "introduced": ["recognizes"],
        "familiar": ["explains"],
        "practiced": ["explains", "implements_independently"],
        "proficient": ["explains", "implements_independently", "debugs_independently"],
        "needs_revision": ["explains"],
    }.get(state, ["recognizes"])
    return {
        "id": cid,
        "title": cid.replace(".", " ").title(),
        "state": state,
        "evidence": [{"type": kind, "date": last or TODAY} for kind in kinds],
        "last_demonstrated": last,
        "confidence": confidence,
        "weaknesses": weaknesses or [],
        "revision_method": "Apply it in a fresh task.",
    }


class RetentionUnitTests(unittest.TestCase):
    def test_state_intervals_types_and_due_calculation(self) -> None:
        items = [
            comp("x.introduced", "introduced", TODAY),
            comp("x.familiar", "familiar", "2026-01-05"),
            comp("x.practiced", "practiced", "2026-01-04"),
            comp("x.proficient", "proficient", "2025-12-20"),
            comp("x.revision", "needs_revision", "2026-01-09", confidence="low", weaknesses=["Still confuses blocking cases"]),
            {"id": "x.unknown", "title": "Unknown", "state": "unknown", "evidence": [], "last_demonstrated": None, "confidence": "low", "weaknesses": [], "revision_method": "n/a"},
            {"id": "x.missing-date", "title": "Missing", "state": "familiar", "evidence": [], "last_demonstrated": None, "confidence": "medium", "weaknesses": [], "revision_method": "n/a"},
        ]
        result = schedule_competencies(items, TODAY)
        due = {item["id"]: item for item in result["due"]}
        upcoming = {item["id"]: item for item in result["upcoming"]}
        self.assertEqual(set(due), {"x.familiar", "x.proficient", "x.revision"})
        self.assertEqual(set(upcoming), {"x.introduced", "x.practiced"})
        self.assertEqual(due["x.familiar"]["interval_days"], 3)
        self.assertEqual(due["x.familiar"]["due_date"], "2026-01-08")
        self.assertEqual(due["x.familiar"]["days_overdue"], 2)
        self.assertEqual(due["x.familiar"]["revision_type"], "retrieval")
        self.assertEqual(due["x.familiar"]["priority"], "medium")
        self.assertEqual(due["x.proficient"]["interval_days"], 21)
        self.assertEqual(due["x.proficient"]["due_date"], "2026-01-10")
        self.assertEqual(due["x.proficient"]["days_overdue"], 0)
        self.assertEqual(due["x.proficient"]["revision_type"], "application")
        self.assertEqual(due["x.proficient"]["priority"], "low")
        self.assertEqual(due["x.revision"]["revision_type"], "retrieval")
        self.assertEqual(due["x.revision"]["priority"], "high")
        self.assertEqual(upcoming["x.introduced"]["interval_days"], 1)
        self.assertEqual(upcoming["x.introduced"]["due_date"], "2026-01-11")
        self.assertEqual(upcoming["x.introduced"]["revision_type"], "recognition")
        self.assertEqual(upcoming["x.practiced"]["due_date"], "2026-01-11")
        self.assertEqual(upcoming["x.practiced"]["revision_type"], "application")
        # Highest priority overdue item first.
        self.assertEqual([item["id"] for item in result["due"]], ["x.revision", "x.familiar", "x.proficient"])
        self.assertEqual(result["skipped"], [{"id": "x.missing-date", "reason": "last_demonstrated is missing"}])
        self.assertNotIn("x.unknown", {item["id"] for item in result["due"] + result["upcoming"]})

    def test_confidence_and_weakness_adjust_interval(self) -> None:
        result = schedule_competencies(
            [
                comp("low.conf", "familiar", "2026-01-08", confidence="low"),
                comp("high.weak", "familiar", "2026-01-08", confidence="high", weaknesses=["one gap"]),
                comp("high.conf", "familiar", "2026-01-08", confidence="high"),
            ],
            TODAY,
        )
        by_id = {item["id"]: item for item in result["due"] + result["upcoming"]}
        self.assertEqual(by_id["low.conf"]["interval_days"], 2)       # 3 * 0.6 = 1.8 -> 2
        self.assertEqual(by_id["high.weak"]["interval_days"], 3)      # 3 * 1.25 * 0.75 = 2.8125 -> 3
        self.assertEqual(by_id["high.conf"]["interval_days"], 4)      # 3 * 1.25 = 3.75 -> 4
        self.assertEqual(by_id["low.conf"]["due_date"], "2026-01-10")
        self.assertEqual(by_id["high.conf"]["due_date"], "2026-01-12")

    def test_schedule_does_not_mutate_input(self) -> None:
        items = [comp("x.familiar", "familiar", "2026-01-05")]
        before = json.dumps(items, sort_keys=True)
        schedule_competencies(items, TODAY)
        self.assertEqual(json.dumps(items, sort_keys=True), before)


class RetentionCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="alt-retention-test-")
        self.tmp = Path(self._tmp.name)
        self.ws = self.tmp / "workspace"
        self.ws.mkdir()
        self.learner = self.tmp / "learner"
        init_workspace(self.ws, self.learner)
        write_learning(
            self.ws / ".learning" / "current" / "scope.md",
            {
                "schema": "scope-contract/v1",
                "objective": "Review Go concurrency",
                "expected_outcome": "Select the right review task",
                "included_topics": ["goroutines", "channels"],
                "excluded_topics": [],
                "required_depth": "working",
                "mandatory_prerequisites": [],
                "conditional_prerequisites": [],
                "helpful_prerequisites": [],
                "completion_criteria": ["All due items reviewed"],
                "parking_lot": [],
                "status": "active",
            },
            "# Scope",
        )
        items = [
            comp("go.introduced", "introduced", TODAY),
            comp("go.familiar", "familiar", "2026-01-05", confidence="medium"),
            comp("go.practiced", "practiced", "2026-01-04", confidence="medium"),
            comp("go.proficient", "proficient", "2025-12-20", confidence="medium"),
            comp("go.revision", "needs_revision", "2026-01-09", confidence="low", weaknesses=["Still confuses blocking cases"]),
        ]
        write_learning(
            self.ws / ".learning" / "competencies.md",
            {"schema": "competency-registry/v1", "scope": "project", "competencies": items},
            "# Competencies",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_schedule_json_and_write_queue_without_changing_states(self) -> None:
        comp_path = self.ws / ".learning" / "competencies.md"
        before = comp_path.read_bytes()
        payload = ok_json(
            self,
            "retention", "schedule", "--workspace", str(self.ws), "--learner-dir", str(self.learner),
            "--today", TODAY, "--budget", "9000",
        )
        data = payload["data"]
        self.assertEqual(data["date"], TODAY)
        self.assertEqual(data["counts"], {"due": 3, "upcoming": 2, "skipped": 0})
        self.assertEqual([item["id"] for item in data["due"]], ["go.revision", "go.familiar", "go.proficient"])
        self.assertEqual(data["queue_file"]["requested"], False)
        self.assertFalse((self.ws / ".learning" / "retention" / "revision-queue.md").read_text(encoding="utf-8").startswith("# Revision Queue\n\nGenerated"))
        self.assertEqual(comp_path.read_bytes(), before)

        written = ok_json(
            self,
            "retention", "schedule", "--workspace", str(self.ws), "--learner-dir", str(self.learner),
            "--today", TODAY, "--write", "--budget", "9000",
        )
        self.assertTrue(written["data"]["queue_file"]["written"])
        queue_path = self.ws / ".learning" / "retention" / "revision-queue.md"
        self.assertTrue(queue_path.is_file())
        text = queue_path.read_text(encoding="utf-8")
        self.assertIn("# Revision Queue", text)
        self.assertIn("Generated deterministically for **2026-01-10**", text)
        self.assertIn("go.revision", text)
        self.assertIn("retrieval", text)
        self.assertIn("go.familiar", text)
        self.assertIn("go.proficient", text)
        self.assertIn("go.introduced", text)
        # State files are untouched; only the generated queue changes.
        self.assertEqual(comp_path.read_bytes(), before)
        validation = ok_json(self, "knowledge", "validate", "--workspace", str(self.ws), "--learner-dir", str(self.learner), "--budget", "9000")
        self.assertTrue(validation["data"]["valid"], validation["data"]["errors"])

        future = ok_json(
            self,
            "retention", "schedule", "--workspace", str(self.ws), "--learner-dir", str(self.learner),
            "--today", "2026-02-01", "--budget", "9000",
        )
        self.assertEqual(future["data"]["counts"]["due"], len(future["data"]["upcoming"]) + future["data"]["counts"]["due"])
        self.assertGreater(future["data"]["counts"]["due"], 0)

    def test_schedule_output_budget(self) -> None:
        # Add enough records that the full schedule exceeds a small budget.
        items = []
        for index in range(30):
            items.append(comp(f"go.topic-{index:02d}", "needs_revision", "2026-01-09", confidence="low", weaknesses=["gap"]))
        write_learning(
            self.ws / ".learning" / "competencies.md",
            {"schema": "competency-registry/v1", "scope": "project", "competencies": items},
            "# Competencies",
        )
        cp = __import__("subprocess").run(
            [sys.executable, str(ROOT / "scripts" / "tutor.py"), "retention", "schedule", "--workspace", str(self.ws), "--learner-dir", str(self.learner), "--today", TODAY, "--budget", "1800"],
            stdout=__import__("subprocess").PIPE, stderr=__import__("subprocess").PIPE, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertLessEqual(len(cp.stdout.encode("utf-8")), 1800)
        payload = json.loads(cp.stdout)
        self.assertTrue(payload["_meta"]["truncated"])
        self.assertTrue(payload["_meta"]["omissions"])
        self.assertTrue(any(item["path"] == "data.due" and "kept" in item for item in payload["_meta"]["omissions"]))
        self.assertLessEqual(len(payload["data"]["due"]), 30)
        self.assertGreater(payload["data"]["counts"]["due"], len(payload["data"]["due"]))

    def test_invalid_today_and_uninitialized_workspace(self) -> None:
        err = error_json(self, "retention", "schedule", "--workspace", str(self.ws), "--learner-dir", str(self.learner), "--today", "2026-13-40")
        self.assertIn("today", err["error"])
        empty = self.tmp / "empty-workspace"
        empty.mkdir()
        payload = ok_json(self, "retention", "schedule", "--workspace", str(empty), "--learner-dir", str(self.tmp / "none"), "--today", TODAY, "--write", "--budget", "5000")
        self.assertEqual(payload["data"]["counts"], {"due": 0, "upcoming": 0, "skipped": 0})
        self.assertFalse(payload["data"]["queue_file"]["written"])
        self.assertIn("not written", payload["data"]["queue_file"]["note"])


if __name__ == "__main__":
    unittest.main()
