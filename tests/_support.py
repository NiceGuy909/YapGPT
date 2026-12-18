"""Test helpers shared by the adaptive-learning-tutor unit tests."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TUTOR = ROOT / "scripts" / "tutor.py"
BLOCK_RE = re.compile(r"^```json[ \t]+learning-data[ \t]*\r?\n(.*?)\r?\n```[ \t]*$", re.MULTILINE | re.DOTALL)


def run_cli(*args: str, cwd: Path | str = ROOT, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TUTOR), *map(str, args)],
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )


def ok_json(testcase: Any, *args: str, cwd: Path | str = ROOT, env: dict[str, str] | None = None) -> dict[str, Any]:
    cp = run_cli(*args, cwd=cwd, env=env)
    if cp.returncode != 0:
        testcase.fail(f"CLI failed ({cp.returncode}): {' '.join(map(str, args))}\nstdout={cp.stdout}\nstderr={cp.stderr}")
    try:
        return json.loads(cp.stdout)
    except json.JSONDecodeError as exc:
        testcase.fail(f"CLI did not emit JSON: {exc}\nstdout={cp.stdout}\nstderr={cp.stderr}")


def error_json(testcase: Any, *args: str, cwd: Path | str = ROOT, env: dict[str, str] | None = None) -> dict[str, Any]:
    cp = run_cli(*args, cwd=cwd, env=env)
    testcase.assertEqual(cp.returncode, 2, f"expected clean exit 2\nstdout={cp.stdout}\nstderr={cp.stderr}")
    testcase.assertNotIn("Traceback", cp.stderr)
    try:
        payload = json.loads(cp.stderr)
    except json.JSONDecodeError:
        testcase.fail(f"error output was not JSON: {cp.stderr}")
    testcase.assertEqual(payload.get("schema"), "tutor-error/v1")
    return payload


def write_learning(path: Path, data: dict[str, Any], intro: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = (intro.strip() + "\n\n" if intro.strip() else "") + "```json learning-data\n" + json.dumps(data, indent=2, ensure_ascii=False) + "\n```\n"
    path.write_text(text, encoding="utf-8")


def read_learning(path: Path) -> dict[str, Any]:
    match = BLOCK_RE.search(path.read_text(encoding="utf-8"))
    if not match:
        raise AssertionError(f"no learning-data block in {path}")
    value = json.loads(match.group(1))
    assert isinstance(value, dict)
    return value


def minimal_env(tmp: Path) -> dict[str, str]:
    return {
        "PATH": "",
        "HOME": str(tmp),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONIOENCODING": "utf-8",
    }


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("ADAPTIVE_TUTOR_LEARNER_DIR", None)
    if extra:
        env.update(extra)
    return env
