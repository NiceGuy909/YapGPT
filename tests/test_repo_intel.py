"""Repository intelligence tests: acquisition, snapshot, map, search, context, tests, Git, cache, budgets."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import ROOT, ok_json, run_cli, error_json  # noqa: E402


def git(repo: Path, *args: str) -> str:
    cp = subprocess.run(
        ["git", "-C", str(repo), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if cp.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {cp.stderr}")
    return cp.stdout.strip()


def make_sample_repo(base: Path) -> Path:
    repo = base / "sample-repo"
    files = {
        "README.md": "# Sample Repo\n\nA tiny service used to test repository tutoring.\n\n## Usage\n\nRun the tests after inspection.\n",
        "pyproject.toml": (
            "[project]\nname = \"sample\"\nversion = \"0.1.0\"\n"
            "dependencies = [\n  \"fastapi>=0.100\",\n  \"pytest>=8\",\n]\n"
        ),
        "requirements-dev.txt": "pytest>=8\nhttpx>=0.27\n",
        "package.json": json.dumps(
            {
                "name": "sample-web",
                "main": "web/app.ts",
                "scripts": {"test": "jest", "test:unit": "jest src"},
                "dependencies": {"express": "^4.18.0"},
                "devDependencies": {"jest": "^29.0.0"},
            },
            indent=2,
        )
        + "\n",
        "pytest.ini": "[pytest]\ntestpaths = tests\n",
        "Dockerfile": "FROM python:3.12-slim\nWORKDIR /app\n",
        ".github/workflows/ci.yml": "name: CI\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: touch SENTINEL_CI\n",
        "src/calc/__init__.py": "from .engine import Engine, add, retry\n\n__all__ = [\"Engine\", \"add\", \"retry\"]\n",
        "src/calc/engine.py": (
            '"""Calculation helpers."""\n\n'
            "MAX_RETRIES = 2\n\n\n"
            "def add(a, b):\n"
            '    """Return the sum of two numbers."""\n'
            "    return a + b\n\n\n"
            "def retry(operation, attempts=MAX_RETRIES):\n"
            '    """Call operation until it succeeds or attempts run out."""\n'
            "    last_error = None\n"
            "    for _ in range(attempts):\n"
            "        try:\n"
            "            return operation()\n"
            "        except ValueError as exc:\n"
            "            last_error = exc\n"
            "    raise last_error\n\n\n"
            "class Engine:\n"
            "    def run(self, operation):\n"
            "        return retry(operation)\n"
        ),
        "src/calc/main.py": (
            "from calc.engine import Engine, retry\n\n\n"
            "def main():\n"
            "    return Engine().run(lambda: 1)\n\n\n"
            "if __name__ == \"__main__\":\n"
            "    main()\n"
        ),
        "tests/test_engine.py": (
            "import pytest\n"
            "from calc.engine import add, retry\n\n\n"
            "def test_add():\n"
            "    assert add(1, 2) == 3\n\n\n"
            "def test_retry_returns_first_success():\n"
            "    assert retry(lambda: 1) == 1\n"
        ),
        "web/app.ts": (
            "export interface Greeting {\n  message: string;\n}\n\n"
            "export function greet(name: string): Greeting {\n"
            "  return { message: `Hello ${name}` };\n}\n\n"
            "export class Greeter {\n"
            "  greet(name: string): Greeting {\n"
            "    return greet(name);\n"
            "  }\n"
            "}\n"
        ),
        "web/package.json": json.dumps({"name": "web", "dependencies": {"react": "^19.0.0"}}, indent=2) + "\n",
        "scripts/run.sh": "#!/bin/sh\ntouch SENTINEL_SH\n",
        "setup.py": "from pathlib import Path\nPath('SENTINEL_SETUP').write_text('executed')\n",
        "conftest.py": "from pathlib import Path\nPath('SENTINEL_CONFTEST').write_text('executed')\n",
        "Makefile": "test:\n\ttouch SENTINEL_MAKE\n",
    }
    for rel, content in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    os.chmod(repo / "scripts" / "run.sh", 0o755)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "tutor-tests@example.invalid")
    git(repo, "config", "user.name", "Tutor Tests")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Initial sample repository")
    return repo


@unittest.skipUnless(shutil.which("git"), "git is required for repository tests")
class RepositoryIntelligenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="alt-repo-test-")
        self.tmp = Path(self._tmp.name)
        self.workspace = self.tmp / "workspace"
        self.workspace.mkdir()
        self.repo = make_sample_repo(self.tmp)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_16_acquire_local_and_remote_without_overwrite(self) -> None:
        local = ok_json(self, "repo", "acquire", str(self.repo), "--budget", "4000")
        self.assertEqual(local["data"]["kind"], "local")
        self.assertEqual(Path(local["data"]["commit"]), Path(git(self.repo, "rev-parse", "HEAD")))
        self.assertEqual(local["data"]["path"], str(self.repo.resolve()))

        bare = self.tmp / "remote-origin" / "sample.git"
        bare.parent.mkdir()
        cp = subprocess.run(["git", "clone", "-q", "--bare", str(self.repo), str(bare)], capture_output=True, text=True)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        dest = self.tmp / "cloned-sample"
        remote_url = bare.as_uri()
        remote = ok_json(self, "repo", "acquire", remote_url, "--dest", str(dest), "--budget", "4000")
        self.assertEqual(remote["data"]["kind"], "remote")
        self.assertEqual(remote["data"]["source_url"], remote_url)
        self.assertEqual(remote["data"]["commit"], git(self.repo, "rev-parse", "HEAD"))
        self.assertTrue((dest / "src" / "calc" / "engine.py").is_file())
        self.assertFalse((dest / "SENTINEL_SETUP").exists())

        # Existing destination must never be overwritten.
        existing = self.tmp / "existing-dest"
        existing.mkdir()
        (existing / "keep.txt").write_text("user data", encoding="utf-8")
        err = error_json(self, "repo", "acquire", bare.as_uri(), "--dest", str(existing))
        self.assertIn("refusing to overwrite", err["error"].lower())
        self.assertEqual((existing / "keep.txt").read_text(encoding="utf-8"), "user data")

        # Remote acquisition without --dest is rejected cleanly.
        error_json(self, "repo", "acquire", bare.as_uri())

    def test_17_snapshot_structure_and_facts(self) -> None:
        payload = ok_json(self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "8000")
        data = payload["data"]
        self.assertEqual(payload["schema"], "repo-snapshot/v1")
        languages = {item["language"]: item for item in data["languages"]}
        self.assertIn("Python", languages)
        self.assertIn("TypeScript", languages)
        manifest_paths = {item["path"] for item in data["manifests"]}
        self.assertIn("pyproject.toml", manifest_paths)
        self.assertIn("package.json", manifest_paths)
        framework_names = {item["name"] for item in data["frameworks"]}
        self.assertTrue({"FastAPI", "Express", "React", "Docker", "GitHub Actions"} <= framework_names, framework_names)
        self.assertIn("pytest", data["test_overview"]["frameworks"])
        self.assertTrue(any("python -m pytest" == cmd for cmd in data["test_overview"]["suggested_commands"]))
        self.assertEqual(data["repo"]["git"]["branch"], "main")
        self.assertFalse(data["repo"]["git"]["dirty"])
        self.assertEqual(data["stats"]["symbol_method"], "heuristic-v1")

    def test_18_map_boundaries_entries_docs(self) -> None:
        payload = ok_json(self, "repo", "map", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "8000")
        data = payload["data"]
        dirs = {item["path"] for item in data["directories"]}
        self.assertIn("src", dirs)
        self.assertIn("tests", dirs)
        self.assertIn("src/calc", dirs)
        boundary_paths = {item["path"] for item in data["likely_boundaries"]}
        self.assertIn("src", boundary_paths)
        entries = {item["path"] for item in data["entry_points"]}
        self.assertIn("src/calc/main.py", entries)
        self.assertIn("README.md", {item["path"] for item in data["documentation"]})
        self.assertIn(".github/workflows/ci.yml", set(data["config_files"]))
        self.assertIn("tests/test_engine.py", set(data["test_files"]))

    def test_19_search_and_symbols(self) -> None:
        search = ok_json(self, "repo", "search", "def retry", "--literal", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertIn(search["data"]["engine"], {"ripgrep", "python"})
        self.assertTrue(search["data"]["matches"])
        top = search["data"]["matches"][0]
        self.assertEqual(top["file"], "src/calc/engine.py")
        self.assertIn("def retry", top["text"])
        self.assertGreaterEqual(top["line"], 1)
        self.assertGreaterEqual(top["column"], 1)

        scoped = ok_json(self, "repo", "search", "greet", "--repo", str(self.repo), "--workspace", str(self.workspace), "--glob", "*.ts", "--ignore-case", "--budget", "5000")
        self.assertTrue(scoped["data"]["matches"])
        self.assertTrue(all(m["file"].endswith(".ts") for m in scoped["data"]["matches"]))

        symbols = ok_json(self, "repo", "symbols", "retry", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertTrue(any(item["name"] == "retry" and item["file"] == "src/calc/engine.py" and item["kind"] == "function" for item in symbols["data"]["symbols"]))
        ts = ok_json(self, "repo", "symbols", "Greeter", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertTrue(any(item["name"] == "Greeter" and item["kind"] == "class" for item in ts["data"]["symbols"]))
        iface = ok_json(self, "repo", "symbols", "Greeting", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertTrue(any(item["name"] == "Greeting" and item["kind"] == "interface" for item in iface["data"]["symbols"]))

    def test_20_code_context_with_locations_and_references(self) -> None:
        source_lines = (self.repo / "src" / "calc" / "engine.py").read_text(encoding="utf-8").splitlines()
        def_line = next(i for i, line in enumerate(source_lines, 1) if line.startswith("def retry("))
        payload = ok_json(self, "repo", "context", "retry", "--repo", str(self.repo), "--file", "engine.py", "--workspace", str(self.workspace), "--budget", "7000")
        data = payload["data"]
        self.assertTrue(data["contexts"])
        ctx = data["contexts"][0]
        self.assertEqual(ctx["file"], "src/calc/engine.py")
        self.assertEqual(ctx["definition_line"], def_line)
        self.assertLessEqual(ctx["start_line"], def_line)
        self.assertGreaterEqual(ctx["end_line"], def_line)
        self.assertIn("def retry(operation", ctx["code"])
        self.assertIn("raise last_error", ctx["code"])
        self.assertTrue(all(isinstance(ref["line"], int) for ref in data["references"]))
        self.assertTrue(any(ref["file"] != "src/calc/engine.py" and "retry" in ref["text"] for ref in data["references"]))
        error_json(self, "repo", "context", "definitely_missing_symbol", "--repo", str(self.repo), "--workspace", str(self.workspace))

    def test_21_tests_deps_and_no_execution(self) -> None:
        payload = ok_json(self, "repo", "tests", "--repo", str(self.repo), "--for", "src/calc/engine.py", "--workspace", str(self.workspace), "--budget", "6000")
        data = payload["data"]
        self.assertIn("tests/test_engine.py", data["test_files"])
        self.assertTrue(any(item["path"] == "tests/test_engine.py" for item in data["related_tests"]))
        self.assertIn("pytest", data["frameworks"])
        self.assertIn("python -m pytest", data["suggested_commands"])
        self.assertIn("npm test", data["suggested_commands"])
        self.assertIn("never executes", data["note"].lower())

        deps = ok_json(self, "repo", "deps", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "10000")
        declared = {item["name"]: item for item in deps["data"]["declared"]}
        self.assertIn("fastapi", declared)
        self.assertEqual(declared["fastapi"]["source"], "pyproject.toml")
        self.assertIn("express", declared)
        self.assertIn("pytest", declared)
        self.assertEqual(deps["data"]["import_summary"]["method"], "heuristic import extraction")
        self.assertIn("heuristic", deps["data"]["verification_note"].lower())

        for sentinel in ("SENTINEL_SETUP", "SENTINEL_CONFTEST", "SENTINEL_MAKE", "SENTINEL_SH", "SENTINEL_CI"):
            self.assertFalse((self.repo / sentinel).exists(), sentinel)

    def test_22_git_state_is_read_only(self) -> None:
        payload = ok_json(self, "repo", "git", "--repo", str(self.repo), "--budget", "5000")
        data = payload["data"]
        self.assertTrue(data["is_git_repo"])
        self.assertEqual(data["branch"], "main")
        self.assertEqual(data["head"], git(self.repo, "rev-parse", "HEAD"))
        self.assertFalse(data["dirty"])
        self.assertEqual(data["recent_commits"][0]["subject"], "Initial sample repository")

        engine = self.repo / "src" / "calc" / "engine.py"
        engine.write_text(engine.read_text(encoding="utf-8") + "\n# user edit\n", encoding="utf-8")
        (self.repo / "notes.txt").write_text("untracked user note\n", encoding="utf-8")
        dirty = ok_json(self, "repo", "git", "--repo", str(self.repo), "--budget", "5000")
        states = {item["path"]: item["state"] for item in dirty["data"]["changed_files"]}
        self.assertTrue(dirty["data"]["dirty"])
        self.assertEqual(states.get("src/calc/engine.py"), "changed")
        self.assertEqual(states.get("notes.txt"), "untracked")
        self.assertIn("# user edit", engine.read_text(encoding="utf-8"))
        self.assertEqual((self.repo / "notes.txt").read_text(encoding="utf-8"), "untracked user note\n")

    def test_23_24_cache_reuse_invalidation_and_stale_detection(self) -> None:
        first = ok_json(self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        cache1 = first["_meta"]["cache"]
        self.assertFalse(cache1["hit"])
        self.assertTrue(cache1["written"])
        self.assertTrue(Path(cache1["file"]).is_file() if Path(cache1["file"]).is_absolute() else (self.workspace / cache1["file"]).is_file())

        second = ok_json(self, "repo", "symbols", "retry", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertTrue(second["_meta"]["cache"]["hit"])

        engine = self.repo / "src" / "calc" / "engine.py"
        original = engine.read_text(encoding="utf-8")
        engine.write_text(original + "\n# cache invalidation edit\n", encoding="utf-8")
        stale = ok_json(self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertFalse(stale["_meta"]["cache"]["hit"])
        self.assertTrue(stale["_meta"]["cache"]["stale"])

        fresh = ok_json(self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertTrue(fresh["_meta"]["cache"]["hit"])

        # A new commit also invalidates the entry.
        git(self.repo, "add", "src/calc/engine.py")
        git(self.repo, "commit", "-q", "-m", "Modify engine for cache test")
        after_commit = ok_json(self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertFalse(after_commit["_meta"]["cache"]["hit"])
        self.assertTrue(after_commit["_meta"]["cache"]["stale"])

        # --no-cache neither reads nor writes a hit; --refresh forces a miss.
        no_cache = ok_json(self, "repo", "symbols", "retry", "--repo", str(self.repo), "--workspace", str(self.workspace), "--no-cache", "--budget", "5000")
        self.assertFalse(no_cache["_meta"]["cache"]["enabled"])
        self.assertFalse(no_cache["_meta"]["cache"]["hit"])
        refreshed = ok_json(self, "repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.workspace), "--refresh", "--budget", "5000")
        self.assertFalse(refreshed["_meta"]["cache"]["hit"])

    def test_25_output_budgets_are_enforced_and_explicit(self) -> None:
        for budget in (1400, 2400):
            cp = run_cli("repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", str(budget))
            self.assertEqual(cp.returncode, 0, cp.stderr)
            self.assertLessEqual(len(cp.stdout.encode("utf-8")), budget)
            payload = json.loads(cp.stdout)
            self.assertTrue(payload["_meta"]["truncated"])
            self.assertTrue(payload["_meta"]["omissions"])
            self.assertEqual(payload["_meta"]["budget_chars"], budget)
            self.assertIn("approx tokens", payload["_meta"]["estimate_note"])
            self.assertIn("repo", payload["data"])
            self.assertIn("_meta", payload)

        ctx_cp = run_cli("repo", "context", "retry", "--repo", str(self.repo), "--file", "engine.py", "--workspace", str(self.workspace), "--budget", "1100")
        self.assertEqual(ctx_cp.returncode, 0, ctx_cp.stderr)
        self.assertLessEqual(len(ctx_cp.stdout.encode("utf-8")), 1100)
        ctx = json.loads(ctx_cp.stdout)
        self.assertTrue(ctx["_meta"]["truncated"])
        self.assertTrue(any("code" in item.get("path", "") and item.get("text_truncated") for item in ctx["_meta"]["omissions"]))
        self.assertIn("truncated to fit budget", ctx["data"]["contexts"][0]["code"])

        # A budget too small for protected core fields fails explicitly instead of overflowing silently.
        too_small = run_cli("repo", "snapshot", "--repo", str(self.repo), "--workspace", str(self.workspace), "--budget", "250")
        self.assertEqual(too_small.returncode, 2)
        self.assertIn("increase --budget", too_small.stderr)
        self.assertNotIn("Traceback", too_small.stderr)

    def test_acquire_local_missing_path_is_clean_error(self) -> None:
        err = error_json(self, "repo", "acquire", str(self.tmp / "does-not-exist"))
        self.assertIn("does not exist", err["error"])

    def test_snapshot_nongit_repository_and_git_context(self) -> None:
        plain = self.tmp / "plain"
        (plain / "src").mkdir(parents=True)
        (plain / "src" / "app.py").write_text("def hello():\n    return 'hi'\n", encoding="utf-8")
        payload = ok_json(self, "repo", "snapshot", "--repo", str(plain), "--workspace", str(self.workspace), "--budget", "5000")
        self.assertEqual(payload["data"]["repo"]["git"]["is_git_repo"], False)
        self.assertEqual(payload["_meta"]["cache"]["strategy"], "files")
        git_payload = ok_json(self, "repo", "git", "--repo", str(plain), "--budget", "3000")
        self.assertFalse(git_payload["data"]["is_git_repo"])


if __name__ == "__main__":
    unittest.main()
