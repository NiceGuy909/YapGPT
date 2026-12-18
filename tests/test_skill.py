"""Tests for Skill metadata, discovery structure, progressive disclosure and portability."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ROOT  # noqa: E402


def frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return {}
    result: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, value = line.split(":", 1)
            result[key.strip()] = value.strip().strip('"').strip("'")
    return result


class SkillStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.skill_text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        cls.body = cls.skill_text.split("---", 2)[2]
        cls.refs = sorted((ROOT / "references").glob("*.md"))
        cls.templates = sorted((ROOT / "templates").glob("*.md"))

    def test_01_valid_skill_metadata(self) -> None:
        meta = frontmatter(self.skill_text)
        self.assertEqual(meta.get("name"), "adaptive-learning-tutor")
        self.assertRegex(meta.get("name", ""), r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertIn("description", meta)
        self.assertGreater(len(meta["description"]), 80)
        self.assertLessEqual(len(meta["description"]), 1024)
        self.assertEqual(meta.get("license"), "MIT")
        self.assertIn("compatibility", meta)

    def test_02_discovery_structure(self) -> None:
        self.assertTrue((ROOT / "SKILL.md").is_file())
        for directory in ("references", "templates", "scripts", "scripts/tutorlib", "tests", "docs", ".github/workflows"):
            self.assertTrue((ROOT / directory).is_dir(), directory)
        self.assertGreaterEqual(len(self.refs), 5)
        self.assertGreaterEqual(len(self.templates), 10)
        self.assertTrue((ROOT / "scripts" / "tutor.py").is_file())
        self.assertTrue((ROOT / "README.md").is_file())
        self.assertTrue((ROOT / "LICENSE").is_file())

    def test_03_primary_instructions_load(self) -> None:
        self.assertLess(len(self.body.splitlines()), 260)
        self.assertLess(len(self.body), 22000)
        for heading in ("Operating stance", "Route the request", "Load depth on demand", "Core rules", "Optional scripts", "Safety and integrity"):
            self.assertIn(heading, self.body)
        for phrase in ("one at a time", "Never make script execution a requirement", "Evidence", "fallback"):
            self.assertIn(phrase.lower(), self.body.lower())

    def test_04_supporting_files_can_be_located(self) -> None:
        referenced = set(re.findall(r"`((?:references|templates|docs)/[^`]+)`", self.body))
        files = [item for item in referenced if item.endswith(".md")]
        self.assertGreaterEqual(len(files), 6)
        for rel in files:
            self.assertTrue((ROOT / rel).is_file(), rel)
        # Every template and reference should be valid UTF-8 and non-trivial.
        for path in [*self.refs, *self.templates]:
            text = path.read_text(encoding="utf-8")
            self.assertGreater(len(text), 100, path.name)

    def test_05_progressive_disclosure(self) -> None:
        self.assertIn("Do not load every reference or all stored knowledge pre-emptively", self.body)
        self.assertIn("Load depth on demand", self.body)
        reference_chars = sum(len(path.read_text(encoding="utf-8")) for path in self.refs)
        self.assertGreater(reference_chars, len(self.body) * 3)
        # Each reference has a distinct focus rather than duplicating SKILL.md.
        names = [path.name for path in self.refs]
        self.assertEqual(
            names,
            [
                "competency-and-adaptation.md",
                "persistence-and-portability.md",
                "repository-intelligence.md",
                "scope-and-prerequisites.md",
                "teaching-engine.md",
            ],
        )
        # Deep details live in references, not the primary file.
        self.assertNotIn("Guided → assisted → independent practice", self.body)
        self.assertNotIn("scope-contract/v1", self.body)

    def test_06_no_dedicated_agent_or_host_dependency(self) -> None:
        combined = "\n".join([self.body, *(path.read_text(encoding="utf-8") for path in self.refs)]).lower()
        for forbidden in ("claude", "anthropic", "openai", "gemini", "teacher agent", "requires a specific model"):
            self.assertNotIn(forbidden, combined)
        self.assertIn("does not own the host", self.body.lower())
        self.assertIn("scripts are optional", self.body.lower())
        self.assertIn("without scripts", self.body.lower())

    def test_07_scope_contract_is_implemented(self) -> None:
        text = (ROOT / "references" / "scope-and-prerequisites.md").read_text(encoding="utf-8")
        for token in ("objective", "expected_outcome", "included_topics", "excluded_topics", "required_depth", "mandatory_prerequisites", "conditional_prerequisites", "helpful_prerequisites", "completion_criteria", "parking_lot", "status"):
            self.assertIn(token, text)
        for rule in ("Do not silently expand", "Park", "Stop when", "Ask before"):
            self.assertIn(rule.lower(), text.lower())

    def test_08_lost_learner_and_adaptation_are_implemented(self) -> None:
        teaching = (ROOT / "references" / "teaching-engine.md").read_text(encoding="utf-8").lower()
        for phrase in ("stop advancing", "locate the point", "classify the cause", "teach the minimum", "verify", "return", "do not restart"):
            self.assertIn(phrase, teaching)
        adapt = (ROOT / "references" / "competency-and-adaptation.md").read_text(encoding="utf-8").lower()
        for phrase in ("preference", "effectiveness", "one interaction", "explicit override", "progressive", "do not interrupt learning with constant feedback"):
            self.assertIn(phrase, adapt)

    def test_09_guided_to_independent_practice_is_implemented(self) -> None:
        teaching = (ROOT / "references" / "teaching-engine.md").read_text(encoding="utf-8")
        self.assertIn("Stage 1 — Guided", teaching)
        self.assertIn("Stage 2 — Assisted", teaching)
        self.assertIn("Stage 3 — Independent", teaching)
        self.assertIn("A correct answer with flawed reasoning is not independent mastery", teaching)
        self.assertIn("Progressive hints", teaching)

    def test_10_repetition_and_engineering_patterns(self) -> None:
        teaching = (ROOT / "references" / "teaching-engine.md").read_text(encoding="utf-8")
        for phrase in ("Recognition", "Retrieval", "Application", "full-length exercises only when they add meaningful learning value"):
            self.assertIn(phrase, teaching)
        for question in ("What is it?", "What problem does it solve?", "Why does it exist", "alternatives", "When should it not be used"):
            self.assertIn(question.lower(), teaching.lower())
        self.assertIn("Do not turn every lesson into a pattern catalogue", teaching)
        adapt = (ROOT / "references" / "competency-and-adaptation.md").read_text(encoding="utf-8")
        for token in ("MEMORISE", "UNDERSTAND", "LOOKUP"):
            self.assertIn(token, adapt)


if __name__ == "__main__":
    unittest.main()
