"""Shared utilities for the adaptive-learning-tutor scripts.

Only the Python standard library is required. These helpers do not make
pedagogical decisions; they handle serialization, budgets, dates and safe
filesystem writes.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Iterable, Sequence

TOOL_VERSION = "0.1.0"
SCHEMA_VERSION = "1.0"
MIN_BUDGET = 240
DEFAULT_BUDGET = 12000

_LEARNING_BLOCK = re.compile(
    r"^```json[ \t]+learning-data[ \t]*\r?\n(.*?)\r?\n```[ \t]*$",
    re.MULTILINE | re.DOTALL,
)
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TutorError(Exception):
    """Expected, user-facing failure. The CLI turns this into exit code 2."""


def parse_iso_date(value: Any, field: str = "date") -> _dt.date:
    if not isinstance(value, str) or not _ISO_DATE.match(value):
        raise TutorError(f"{field} must be an ISO date in YYYY-MM-DD form")
    try:
        return _dt.date.fromisoformat(value)
    except ValueError as exc:
        raise TutorError(f"{field} is not a valid calendar date: {value}") from exc


def today_iso() -> str:
    return _dt.date.today().isoformat()


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def compact_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def pretty_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise TutorError(f"file not found: {path}") from exc
    except UnicodeDecodeError as exc:
        raise TutorError(f"file is not UTF-8 text: {path}") from exc
    except OSError as exc:
        raise TutorError(f"cannot read {path}: {exc}") from exc


def parse_learning_blocks(text: str) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for raw in _LEARNING_BLOCK.findall(text):
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise TutorError(f"invalid JSON in learning-data block: {exc.msg}") from exc
        if not isinstance(value, dict):
            raise TutorError("a learning-data block must contain a JSON object")
        blocks.append(value)
    return blocks


def read_learning_data(path: Path, required: bool = False) -> dict[str, Any] | None:
    text = read_text(path)
    blocks = parse_learning_blocks(text)
    if not blocks:
        if required:
            raise TutorError(f"{path} has no ```json learning-data``` block")
        return None
    if len(blocks) > 1:
        raise TutorError(f"{path} has more than one learning-data block")
    return blocks[0]


def atomic_write(path: Path, text: str) -> bool:
    """Write UTF-8 text atomically. Return False when content is unchanged."""
    path = Path(path)
    try:
        if path.exists() and path.is_file() and path.read_text(encoding="utf-8") == text:
            return False
    except (OSError, UnicodeDecodeError):
        pass
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
    except OSError as exc:
        raise TutorError(f"cannot write {path}: {exc}") from exc
    return True


def atomic_write_json(path: Path, payload: Any) -> bool:
    return atomic_write(path, pretty_json(payload) + "\n")


def clip_text(text: str, limit: int, marker: str = " … [clipped]") -> str:
    text = text.replace("\r", "").replace("\n", " ")
    if limit <= 0 or len(text) <= limit:
        return text
    keep = max(0, limit - len(marker))
    return text[:keep] + marker


def _json_size(payload: Any) -> int:
    # +1 for the trailing newline emitted by the CLI.
    return len(compact_json(payload).encode("utf-8")) + 1


def _list_paths(value: Any, path: tuple[Any, ...] = ()) -> Iterable[tuple[tuple[Any, ...], list[Any]]]:
    if path and path[0] == "_meta":
        return
    if isinstance(value, list):
        if len(value) >= 2:
            yield path, value
        return
    if isinstance(value, dict):
        for key, child in value.items():
            if path == () and key == "_meta":
                continue
            yield from _list_paths(child, path + (key,))


def _get_at(root: Any, path: tuple[Any, ...]) -> Any:
    node = root
    for key in path:
        node = node[key]
    return node


def _string_paths(value: Any, path: tuple[Any, ...] = ()) -> Iterable[tuple[tuple[Any, ...], str]]:
    if path and path[0] == "_meta":
        return
    if isinstance(value, str):
        yield path, value
        return
    if isinstance(value, list):
        for index, child in enumerate(value):
            yield from _string_paths(child, path + (index,))
    elif isinstance(value, dict):
        for key, child in value.items():
            if path == () and key == "_meta":
                continue
            yield from _string_paths(child, path + (key,))


def _set_at(root: Any, path: tuple[Any, ...], value: Any) -> None:
    node = root
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value


def _record_omission(meta: dict[str, Any], path: str, kept: int, original: int) -> None:
    omissions = meta.setdefault("omissions", [])
    for item in omissions:
        if item.get("path") == path and "kept" in item:
            item["kept"] = kept
            return
    omissions.append({"path": path, "kept": kept, "original": original})


def fit_payload(
    payload: dict[str, Any],
    budget: int = DEFAULT_BUDGET,
    keep_data: Sequence[str] | None = None,
) -> str:
    """Serialize compact JSON within a UTF-8 character budget.

    Shrinking is deterministic and records every loss in `_meta.omissions`:
    optional top-level `data` keys not named in `keep_data` are dropped first
    (largest first), then lists are shortened from the end, then long strings
    are clipped with a visible marker. Raises TutorError when the protected
    content itself cannot fit. `budget` counts UTF-8 characters of the JSON
    output plus its trailing newline; it is not a tokenizer measurement.
    """
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < MIN_BUDGET:
        raise TutorError(f"budget must be an integer of at least {MIN_BUDGET} characters")

    work = copy.deepcopy(payload)
    meta = work.setdefault("_meta", {})
    if not isinstance(meta, dict):
        raise TutorError("internal error: _meta must be an object")
    meta["budget_chars"] = budget
    meta["truncated"] = False
    meta["omissions"] = []
    meta["estimate_note"] = "approx tokens = chars/4; not tokenizer-measured"
    keep = set(keep_data or [])

    def finalize() -> tuple[int, str]:
        # Include the approximate token field in the measured size and iterate
        # until its digit count is stable. The estimate is chars/4, not a
        # tokenizer measurement.
        text = compact_json(work) + "\n"
        estimate = (len(text.encode("utf-8")) + 3) // 4
        for _ in range(4):
            meta["estimated_tokens_approx"] = estimate
            text = compact_json(work) + "\n"
            updated = (len(text.encode("utf-8")) + 3) // 4
            if updated == estimate:
                break
            estimate = updated
        return len(text.encode("utf-8")), text

    size, text = finalize()
    if size <= budget:
        return text
    meta["truncated"] = True

    # Stage 1: drop optional top-level data fields, largest first, only until
    # the result fits. Kept (`keep_data`) fields are never dropped here.
    data = work.get("data")
    if isinstance(data, dict):
        optional = sorted(
            ((len(compact_json(value).encode("utf-8")), key) for key, value in data.items() if key not in keep),
            key=lambda row: (-row[0], row[1]),
        )
        dropped_keys: list[str] = []
        drop_record: dict[str, Any] | None = None
        for _, key in optional:
            if size <= budget:
                return text
            data.pop(key)
            dropped_keys.append(key)
            if drop_record is None:
                drop_record = {"path": "data", "dropped_keys": []}
                meta["omissions"].append(drop_record)
            drop_record["dropped_keys"] = list(dropped_keys)
            size, text = finalize()
        if size <= budget:
            return text

    # Stage 2: shorten lists from the end, choosing the largest list each
    # round. Lists in dropped optional fields are already gone.
    originals: dict[tuple[Any, ...], int] = {}
    while True:
        size, text = finalize()
        if size <= budget:
            return text
        recorded_paths = {item.get("path") for item in meta["omissions"] if "kept" in item}
        candidates: list[tuple[int, tuple[Any, ...], list[Any], int]] = []
        for path, items in _list_paths(work):
            originals.setdefault(path, len(items))
            keep_count = max(1, len(items) // 2)
            if keep_count >= len(items):
                continue
            encoded = len(compact_json(items).encode("utf-8"))
            reduction = encoded - len(compact_json(items[:keep_count]).encode("utf-8"))
            path_text = ".".join(str(p) for p in path)
            # Do not trim a tiny nested list when the new omission record would
            # cost more characters than the trim saves.
            if path_text not in recorded_paths:
                record_cost = len(compact_json({"path": path_text, "kept": keep_count, "original": originals[path]}).encode("utf-8")) + 1
                if reduction <= record_cost:
                    continue
            candidates.append((encoded, path, items, reduction))
        if not candidates:
            break
        candidates.sort(key=lambda row: (-row[0], tuple(str(p) for p in row[1])))
        _, path, items, _reduction = candidates[0]
        keep_count = max(1, len(items) // 2)
        _set_at(work, path, items[:keep_count])
        _record_omission(meta, ".".join(str(p) for p in path), keep_count, originals[path])

    # Stage 3: a single code excerpt or long text value cannot be shortened by
    # list trimming. Clip the largest long strings, leaving a visible marker.
    marker = " … [truncated to fit budget]"
    while True:
        size, text = finalize()
        if size <= budget:
            return text
        candidates_strings: list[tuple[int, tuple[Any, ...]]] = []
        for path, value in _string_paths(work):
            if path and path[0] == "data" and len(value) >= 120:
                candidates_strings.append((len(value), path))
        if not candidates_strings:
            break
        candidates_strings.sort(key=lambda row: (-row[0], tuple(str(p) for p in row[1])))
        _, path = candidates_strings[0]
        value = _get_at(work, path)
        keep_chars = max(40, len(value) // 2)
        clipped = value[:keep_chars] + marker
        _set_at(work, path, clipped)
        record_path = ".".join(str(p) for p in path)
        updated = False
        for item in meta["omissions"]:
            if item.get("path") == record_path and "kept_chars" in item:
                item["kept_chars"] = len(clipped)
                updated = True
                break
        if not updated:
            meta["omissions"].append(
                {
                    "path": record_path,
                    "kept_chars": len(clipped),
                    "original_chars": len(value),
                    "text_truncated": True,
                }
            )

    size, text = finalize()
    if size > budget:
        raise TutorError(
            f"protected content needs about {size} characters; "
            f"increase --budget (current {budget})"
        )
    return text


def git_env() -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
            "LC_ALL": "C",
            "LANG": "C",
        }
    )
    return env


def run_process(
    args: Sequence[str],
    cwd: Path | None = None,
    timeout: int = 30,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            list(args),
            cwd=str(cwd) if cwd is not None else None,
            env=env if env is not None else git_env(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise TutorError(f"executable not found: {args[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise TutorError(f"command timed out after {timeout}s: {args[0]}") from exc


def which(executable: str) -> bool:
    import shutil

    return shutil.which(executable) is not None


def format_text(payload: dict[str, Any]) -> str:
    """Small generic text renderer for agents and terminals."""
    lines: list[str] = []
    schema = payload.get("schema", "tutor-output")
    lines.append(str(schema))
    for key, value in payload.items():
        if key in {"schema", "_meta"}:
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            lines.append(f"{key}: {value}")
        elif isinstance(value, list):
            lines.append(f"{key}: {len(value)} item(s)")
            for item in value[:10]:
                lines.append(f"  - {compact_json(item)}")
            if len(value) > 10:
                lines.append(f"  … {len(value) - 10} more (use JSON output for all)")
        elif isinstance(value, dict):
            lines.append(f"{key}:")
            for subkey, subvalue in value.items():
                rendered = compact_json(subvalue)
                lines.append(f"  {subkey}: {clip_text(rendered, 300)}")
    return "\n".join(lines) + "\n"
