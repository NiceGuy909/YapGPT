"""Safety and graceful-degradation tests."""

from __future__ import annotations

import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ROOT, clean_env, error_json, minimal_env, ok_json, read_learning, run_cli  # noqa: E402
from test_repo_intel import git, make_sample_repo  # noqa: E402

SENTINELS = ("SENTINEL_SETUP", "SENTINEL_CONFTEST", "SENTINEL_MAKE", "SENTINEL_SH", "SENTINEL_CI")


@unittest.skipUnless(shutil.which("git"), "git is required for repository safety tests")
class SafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="alt-safety-test-")
        self.tmp = Path(self._tmp.name)
        self.ws = self.tmp / "workspace"
        self.ws.mkdir()
        self.repo = make_sample_repo(self.tmp)

    def tearDown(self) -> None:
        # Restore permissions in case a test changed them before failing.
        for path in self.tmp.rglob("*"):
            try:
                if path.is_dir():
                    path.chmod(path.stat().st_mode | stat.S_IRWXU)
            except OSError:
                pass
        self._tmp.cleanup()

    def _run_all_repo_commands(self) -> None:
        commands = [
            ("repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "5000"),
            ("repo", "map", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "5000"),
            ("repo", "search", "retry", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "5000"),
            ("repo", "symbols", "retry", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "5000"),
            ("repo", "context", "retry", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "5000"),
            ("repo", "deps", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "8000"),
            ("repo", "tests", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "5000"),
            ("repo", "git", "--repo", str(self.repo), "--budget", "5000"),
        ]
        for command in commands:
            ok_json(self, *command)

    def test_31_untrusted_repository_scripts_are_never_executed(self) -> None:
        self._run_all_repo_commands()
        # Acquisition of a local repo is also inspection only.
        ok_json(self, "repo", "acquire", str(self.repo))
        for sentinel in SENTINELS:
            self.assertFalse((self.repo / sentinel).exists(), f"untrusted project code ran: {sentinel}")
        # Only the requested learning cache may appear in the workspace.
        created = sorted(path.relative_to(self.ws).as_posix() for path in self.ws.rglob("*") if path.is_file())
        self.assertTrue(created)
        self.assertTrue(all(item.startswith(".learning/cache/repo/") for item in created), created)

    def test_static_sources_do_not_use_shell_or_eval(self) -> None:
        for path in (ROOT / "scripts").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("shell=True", text, path)
            self.assertNotIn("os.system", text, path)
            self.assertNotIn("eval(", text, path)
            self.assertNotIn("pickle", text, path)
            self.assertNotIn("yaml.load", text, path)

    def test_32_user_changes_are_preserved(self) -> None:
        engine = self.repo / "src" / "calc" / "engine.py"
        modified = engine.read_text(encoding="utf-8") + "\n# precious user change\n"
        engine.write_text(modified, encoding="utf-8")
        untracked = self.repo / "notes.txt"
        untracked.write_text("untracked precious note\n", encoding="utf-8")
        staged_file = self.repo / "README.md"
        staged_content = staged_file.read_text(encoding="utf-8") + "\nStaged user edit.\n"
        staged_file.write_text(staged_content, encoding="utf-8")
        git(self.repo, "add", "README.md")
        status_before = git(self.repo, "status", "--porcelain=v1")
        head_before = git(self.repo, "rev-parse", "HEAD")

        self._run_all_repo_commands()

        self.assertEqual(engine.read_text(encoding="utf-8"), modified)
        self.assertEqual(untracked.read_text(encoding="utf-8"), "untracked precious note\n")
        self.assertEqual(staged_file.read_text(encoding="utf-8"), staged_content)
        self.assertEqual(git(self.repo, "status", "--porcelain=v1"), status_before)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), head_before)
        # No staging, commit, or cleanup occurred.
        self.assertIn("M  README.md", status_before)
        self.assertIn(" M src/calc/engine.py", status_before)
        self.assertIn("?? notes.txt", status_before)

    def test_33_missing_git_and_ripgrep_fall_back_gracefully(self) -> None:
        env = minimal_env(self.tmp)
        snapshot = ok_json(
            self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "5000", env=env
        )
        self.assertEqual(snapshot["_meta"]["cache"]["strategy"], "files")
        self.assertFalse(snapshot["data"]["repo"]["git"]["is_git_repo"])
        self.assertIn("Python", {item["language"] for item in snapshot["data"]["languages"]})

        search = ok_json(
            self, "repo", "search", "def retry", "--literal", "--repo", str(self.repo), "--workspace", str(self.ws), "--budget", "5000", env=env
        )
        self.assertEqual(search["data"]["engine"], "python")
        self.assertTrue(any(item["file"] == "src/calc/engine.py" for item in search["data"]["matches"]))

        git_payload = ok_json(self, "repo", "git", "--repo", str(self.repo), "--budget", "3000", env=env)
        self.assertFalse(git_payload["data"]["is_git_repo"])
        self.assertIn("not a git working tree", git_payload["data"]["note"].lower())

        # Remote acquisition without git is a clean error, not a crash.
        err = error_json(
            self, "repo", "acquire", "https://example.invalid/sample.git", "--dest", str(self.tmp / "clone-target"), env=env
        )
        self.assertIn("git is not available", err["error"])
        self.assertFalse((self.tmp / "clone-target").exists())

    def test_34_unavailable_persistence_is_explicit_and_nonfatal(self) -> None:
        empty = self.tmp / "empty"
        empty.mkdir()
        resume = ok_json(self, "knowledge", "resume", "--workspace", str(empty), "--learner-dir", str(self.tmp / "no-global"), "--budget", "2000")
        self.assertFalse(resume["data"]["initialized"])
        self.assertFalse(resume["data"]["persistence_available"])
        self.assertIn("limitation", resume["data"]["note"].lower())
        err = error_json(self, "knowledge", "passport", "--workspace", str(empty), "--learner-dir", str(self.tmp / "no-global"))
        self.assertIn("nothing to export", err["error"])

        # A learner-dir path that is a file makes global storage unavailable.
        # Project state must still initialize, with a warning.
        setup = self.tmp / "init-with-blocked-global"
        setup.mkdir()
        not_a_dir = setup / "blocked-learner"
        not_a_dir.write_text("this is a file, not a directory", encoding="utf-8")
        workspace = setup / "project"
        workspace.mkdir()
        init = ok_json(self, "knowledge", "init", "--workspace", str(workspace), "--learner-dir", str(not_a_dir), "--budget", "6000")
        self.assertTrue(init["data"]["created"])
        self.assertTrue(init["data"]["warnings"])
        self.assertIn("global learner storage is unavailable", init["data"]["warnings"][0].lower())
        self.assertTrue((workspace / ".learning" / "current" / "scope.md").is_file())
        self.assertEqual(not_a_dir.read_text(encoding="utf-8"), "this is a file, not a directory")

        # Validation works without global state and reports only a warning.
        validation = ok_json(self, "knowledge", "validate", "--workspace", str(workspace), "--learner-dir", str(self.tmp / "missing-learner"), "--budget", "8000")
        self.assertTrue(validation["data"]["valid"], validation["data"]["errors"])
        self.assertFalse(validation["data"]["global_present"])
        self.assertTrue(any(item["file"] == "global" for item in validation["data"]["warnings"]))

        # Resume falls back to project state when the global directory is missing.
        resumed = ok_json(self, "knowledge", "resume", "--workspace", str(workspace), "--learner-dir", str(self.tmp / "missing-learner"), "--budget", "2500")
        self.assertTrue(resumed["data"]["initialized"])
        self.assertTrue(resumed["data"]["persistence_available"])

    def test_35_permissions_paths_and_cache_failures_are_clean(self) -> None:
        # Unknown/missing workspace path is a structured error.
        err = error_json(self, "knowledge", "init", "--workspace", str(self.tmp / "no-such-workspace"), "--learner-dir", str(self.tmp / "learner"))
        self.assertIn("does not exist", err["error"])
        err = error_json(self, "knowledge", "validate", "--workspace", str(self.tmp / "no-such-workspace"), "--learner-dir", str(self.tmp / "learner"))
        self.assertIn("does not exist", err["error"])

        # Learner directory can be redirected through the environment (host-independent override).
        env_base = self.tmp / "env-init"
        env_base.mkdir()
        env_ws = env_base / "ws"
        env_ws.mkdir()
        env_learner = env_base / "custom-learner"
        env = clean_env({"ADAPTIVE_TUTOR_LEARNER_DIR": str(env_learner)})
        payload = ok_json(self, "knowledge", "init", "--workspace", str(env_ws), "--budget", "5000", env=env)
        self.assertEqual(payload["data"]["learner_dir"], str(env_learner.resolve()))
        self.assertTrue((env_learner / "profile.md").is_file())

        # If .learning is a file, cache/index persistence fails gracefully while inspection succeeds.
        broken_ws = self.tmp / "broken-cache-workspace"
        broken_ws.mkdir()
        (broken_ws / ".learning").write_text("not a directory", encoding="utf-8")
        snapshot = ok_json(self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(broken_ws), "--budget", "5000")
        self.assertIn("Python", {item["language"] for item in snapshot["data"]["languages"]})
        self.assertFalse(snapshot["_meta"]["cache"]["written"])
        self.assertIn("cache not written", snapshot["_meta"]["cache"].get("note", ""))
        self.assertEqual((broken_ws / ".learning").read_text(encoding="utf-8"), "not a directory")

        # --no-cache does not create a learning cache directory at all.
        clean_ws = self.tmp / "no-cache-workspace"
        clean_ws.mkdir()
        ok_json(self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(clean_ws), "--no-cache", "--budget", "5000")
        self.assertFalse((clean_ws / ".learning").exists())

        # A read-only workspace should produce a clean structured error (skip if running as root).
        ro_ws = self.tmp / "read-only-ws"
        ro_ws.mkdir()
        ro_ws.chmod(0o500)
        try:
            cp = run_cli("knowledge", "init", "--workspace", str(ro_ws), "--learner-dir", str(self.tmp / "ro-learner"))
            if cp.returncode == 0:
                self.skipTest("process has privileges that bypass directory permissions")
            self.assertEqual(cp.returncode, 2)
            self.assertNotIn("Traceback", cp.stderr)
            self.assertEqual(json.loads(cp.stderr)["schema"], "tutor-error/v1")
        finally:
            ro_ws.chmod(0o700)

        # Existing scope content is not overwritten by init (also exercised in knowledge tests).
        ws, _learner, _ = self._init_working()
        scope = ws / ".learning" / "current" / "scope.md"
        scope.write_text("# Keep me\n", encoding="utf-8")
        ok_json(self, "knowledge", "init", "--workspace", str(ws), "--learner-dir", str(self.tmp / "learner2"))
        self.assertEqual(scope.read_text(encoding="utf-8"), "# Keep me\n")

    def _init_working(self):
        ws = self.tmp / "working"
        ws.mkdir()
        learner = self.tmp / "learner2"
        ok_json(self, "knowledge", "init", "--workspace", str(ws), "--learner-dir", str(learner))
        return ws, learner, None


if __name__ == "__main__":
    unittest.main()
