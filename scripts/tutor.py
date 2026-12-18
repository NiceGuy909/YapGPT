#!/usr/bin/env python3
"""CLI entry point for adaptive-learning-tutor repository and knowledge tools.

Optional tooling: the Skill remains usable without these scripts. Scripts only
perform mechanical discovery, extraction, validation and scheduling.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Allow execution as `python3 scripts/tutor.py` from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tutorlib import __version__  # noqa: E402
from tutorlib.common import (  # noqa: E402
    DEFAULT_BUDGET,
    MIN_BUDGET,
    TutorError,
    compact_json,
    fit_payload,
    format_text,
)
from tutorlib.knowledge import (  # noqa: E402
    build_knowledge_index,
    build_resume,
    compute_prerequisites,
    export_passport,
    init_workspace,
    validate_workspace,
)
from tutorlib.repo import (  # noqa: E402
    MAX_FILES_DEFAULT,
    acquire_repository,
    build_context,
    build_dependencies,
    build_map,
    build_snapshot,
    build_symbols,
    build_tests,
    get_index,
    git_context,
    search_files,
)
from tutorlib.retention import build_schedule  # noqa: E402


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def _budget(value: str) -> int:
    number = _positive_int(value)
    if number < MIN_BUDGET:
        raise argparse.ArgumentTypeError(f"must be at least {MIN_BUDGET}")
    return number


def _add_format(parser: argparse.ArgumentParser, budget: int = DEFAULT_BUDGET) -> None:
    parser.add_argument("--format", choices=("json", "text"), default="json", help="output format (default: json)")
    parser.add_argument("--budget", type=_budget, default=budget, help=f"maximum JSON output in UTF-8 characters (default: {budget})")


def _add_workspace(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--workspace", default=".", help="learning workspace where .learning/ lives (default: current directory)")
    parser.add_argument("--learner-dir", default=None, help="global learner directory (default: platform data directory or ADAPTIVE_TUTOR_LEARNER_DIR)")


def _add_repo(parser: argparse.ArgumentParser, *, cache: bool = True, max_files: bool = False) -> None:
    parser.add_argument("--repo", required=True, help="path to the repository to inspect")
    parser.add_argument("--workspace", default=".", help="workspace holding .learning/cache (default: current directory)")
    if cache:
        parser.add_argument("--no-cache", action="store_true", help="do not read or write the repository index cache")
        parser.add_argument("--refresh", action="store_true", help="ignore an existing cache entry and rebuild the index")
        if max_files:
            parser.add_argument("--max-files", type=_positive_int, default=MAX_FILES_DEFAULT, help="maximum files to index")


def _cache_context(args: argparse.Namespace) -> dict[str, Any]:
    options: dict[str, Any] = {
        "refresh": bool(getattr(args, "refresh", False)),
        "use_cache": not bool(getattr(args, "no_cache", False)),
    }
    if hasattr(args, "max_files"):
        options["max_files"] = args.max_files
    return {"_cache_options": options}


def _emit(payload: dict[str, Any], args: argparse.Namespace, keep_data: list[str] | None = None) -> None:
    text = fit_payload(payload, args.budget, keep_data=keep_data)
    if args.format == "text":
        sys.stdout.write(format_text(json.loads(text)))
    else:
        sys.stdout.write(text)


def _repo_search(args: argparse.Namespace) -> dict[str, Any]:
    repo, index, cache_info = get_index(args.repo, args.workspace, **_cache_context(args)["_cache_options"])
    matches, engine = search_files(
        repo,
        index,
        args.query,
        literal=args.literal,
        ignore_case=args.ignore_case,
        glob=args.glob,
        max_results=args.limit,
    )
    return {
        "schema": "repo-search/v1",
        "data": {
            "repo": {"name": index["repo"]["name"], "path": str(repo)},
            "query": args.query,
            "options": {"literal": args.literal, "ignore_case": args.ignore_case, "glob": args.glob},
            "engine": engine,
            "limit": args.limit,
            "matches": matches,
            "match_count": len(matches),
            "note": "Line matches only; results do not establish symbol resolution or semantic meaning.",
        },
        "_meta": {"cache": cache_info, "retrieval_level": "L2-targeted"},
    }


def _repo_git(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).expanduser()
    if not repo.exists() or not repo.is_dir():
        raise TutorError(f"repository path does not exist or is not a directory: {args.repo}")
    context = git_context(repo.resolve(), log_limit=args.log)
    detail = context.get("changed_files", [])[: args.changed_limit] if context.get("is_git_repo") else []
    payload = {
        "schema": "repo-git/v1",
        "data": {
            "repo": {"name": repo.resolve().name, "path": str(repo.resolve())},
            **context,
            "changed_files": detail,
            "changed_files_truncated": bool(context.get("is_git_repo")) and len(context.get("changed_files", [])) > len(detail),
            "note": context.get("note") or "Read-only Git inspection. Working-tree changes are never modified or discarded.",
        },
    }
    return payload


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tutor.py",
        description="Optional deterministic tools for the adaptive-learning-tutor Skill. No repository code is executed.",
    )
    parser.add_argument("--version", action="version", version=f"adaptive-learning-tutor {__version__}")
    groups = parser.add_subparsers(dest="group", required=True)

    repo = groups.add_parser("repo", help="repository acquisition and intelligence")
    repo_sub = repo.add_subparsers(dest="command", required=True)

    p = repo_sub.add_parser("acquire", help="use a local repository or shallow-clone a remote into a new directory")
    p.add_argument("source", help="existing local repository path or remote Git URL")
    p.add_argument("--dest", default=None, help="new, non-existing destination directory for a remote clone")
    p.add_argument("--name", default=None, help="optional repository name for output/cache labeling")
    _add_format(p, budget=4000)
    p.set_defaults(handler=lambda a: acquire_repository(a.source, a.dest, a.name), keep=["kind", "path", "name", "commit", "source_url"])

    p = repo_sub.add_parser("snapshot", help="L1 repository overview: languages, frameworks, manifests, structure")
    _add_repo(p, max_files=True)
    _add_format(p)
    p.set_defaults(handler=lambda a: build_snapshot(a.repo, a.workspace, _cache_context(a)), keep=["repo", "languages", "frameworks", "manifests", "stats", "test_overview"])

    p = repo_sub.add_parser("map", help="L1/L2 compact directory, boundary, entry-point and test map")
    _add_repo(p, max_files=True)
    _add_format(p)
    p.set_defaults(handler=lambda a: build_map(a.repo, a.workspace, _cache_context(a)), keep=["repo", "directories", "entry_points", "test_files"])

    p = repo_sub.add_parser("search", help="text/regex search across indexed files (ripgrep when available)")
    _add_repo(p, max_files=True)
    p.add_argument("query", help="regular expression, or literal text with --literal")
    p.add_argument("--glob", default=None, help="optional glob filter such as '*.py' or 'src/**'")
    p.add_argument("--literal", action="store_true", help="treat query as literal text")
    p.add_argument("--ignore-case", action="store_true", help="case-insensitive search")
    p.add_argument("--limit", type=_positive_int, default=50, help="maximum matches to return (default: 50)")
    _add_format(p, budget=6000)
    p.set_defaults(handler=_repo_search, keep=["repo", "query", "engine", "matches"])

    p = repo_sub.add_parser("symbols", help="find heuristically extracted function/class/type definitions")
    _add_repo(p, max_files=True)
    p.add_argument("symbol_query", nargs="?", default=None, help="optional case-insensitive name substring")
    p.add_argument("--kind", default=None, help="filter by kind such as function, class, type")
    p.add_argument("--file", dest="file_filter", default=None, help="filter by file path substring")
    p.add_argument("--limit", type=_positive_int, default=80, help="maximum symbols to return (default: 80)")
    _add_format(p, budget=8000)
    p.set_defaults(
        handler=lambda a: build_symbols(a.repo, a.workspace, _cache_context(a), a.symbol_query, a.kind, a.file_filter, a.limit),
        keep=["repo", "symbols", "total_matching"],
    )

    p = repo_sub.add_parser("context", help="L3 exact source context for a symbol plus textual references")
    _add_repo(p, max_files=True)
    p.add_argument("symbol", help="symbol name; exact matches are preferred")
    p.add_argument("--file", dest="file_filter", default=None, help="optional file path substring to disambiguate")
    p.add_argument("--before", type=int, default=2, help="lines before definition (default: 2)")
    p.add_argument("--after", type=int, default=None, help="extra lines after the heuristic block")
    p.add_argument("--no-refs", action="store_true", help="skip textual reference search")
    p.add_argument("--ref-limit", type=_positive_int, default=6, help="maximum references (default: 6)")
    _add_format(p, budget=8000)
    p.set_defaults(
        handler=lambda a: build_context(a.repo, a.workspace, _cache_context(a), a.symbol, a.file_filter, a.before, a.after, not a.no_refs, a.ref_limit),
        keep=["repo", "contexts", "references"],
    )

    p = repo_sub.add_parser("deps", help="manifest dependencies, framework indicators and heuristic import summary")
    _add_repo(p, max_files=True)
    p.add_argument("--file", dest="file_filter", default=None, help="filter declarations/manifests/imports by path substring")
    _add_format(p, budget=10000)
    p.set_defaults(handler=lambda a: build_dependencies(a.repo, a.workspace, _cache_context(a), a.file_filter), keep=["repo", "manifests", "declared", "frameworks"])

    p = repo_sub.add_parser("tests", help="discover test files, likely frameworks and suggested commands (never executed)")
    _add_repo(p, max_files=True)
    p.add_argument("--for", dest="for_path", default=None, help="source path for finding related tests")
    _add_format(p, budget=8000)
    p.set_defaults(handler=lambda a: build_tests(a.repo, a.workspace, _cache_context(a), a.for_path), keep=["repo", "test_files", "related_tests", "frameworks", "suggested_commands"])

    p = repo_sub.add_parser("git", help="read-only branch, status, changed-file and recent-commit context")
    _add_repo(p, cache=False)
    p.add_argument("--log", type=_positive_int, default=5, help="recent commits to show (max 20, default: 5)")
    p.add_argument("--changed-limit", type=_positive_int, default=100, help="maximum changed-file entries (default: 100)")
    _add_format(p, budget=6000)
    p.set_defaults(handler=_repo_git, keep=["repo", "branch", "head", "dirty", "changed_files", "recent_commits"])

    knowledge = groups.add_parser("knowledge", help="persistent Markdown learning state")
    k_sub = knowledge.add_subparsers(dest="command", required=True)

    p = k_sub.add_parser("init", help="create the project .learning workspace and global learner files without overwriting")
    _add_workspace(p)
    _add_format(p, budget=6000)
    p.set_defaults(handler=lambda a: init_workspace(a.workspace, a.learner_dir), keep=["workspace", "created"])

    p = k_sub.add_parser("validate", help="validate scope, session, graph, competency, preference and note records")
    _add_workspace(p)
    _add_format(p, budget=10000)
    p.set_defaults(handler=lambda a: validate_workspace(a.workspace, a.learner_dir), keep=["valid", "errors", "warnings"])

    p = k_sub.add_parser("index", help="build a compact index of Markdown knowledge notes (summaries only)")
    _add_workspace(p)
    _add_format(p, budget=8000)
    p.set_defaults(handler=lambda a: build_knowledge_index(a.workspace, a.learner_dir), keep=["entry_count", "entries"])

    p = k_sub.add_parser("prerequisites", help="topologically order missing mandatory prerequisites for a concept")
    _add_workspace(p)
    p.add_argument("concept", help="concept identifier declared in the dependency graph")
    _add_format(p, budget=8000)
    p.set_defaults(handler=lambda a: compute_prerequisites(a.workspace, a.learner_dir, a.concept), keep=["concept", "title", "missing_mandatory", "target_current_state"])

    p = k_sub.add_parser("resume", help="assemble compact continuation context from project/global state or an exported passport")
    _add_workspace(p)
    p.add_argument("--passport", default=None, help="resume from an exported Learning Passport Markdown file instead")
    _add_format(p, budget=6000)
    p.set_defaults(handler=lambda a: build_resume(a.workspace, a.learner_dir, a.budget, a.passport), passthrough=True)

    p = k_sub.add_parser("passport", help="export a portable Learning Passport Markdown handoff")
    _add_workspace(p)
    p.add_argument("--output", default=None, help="output path (default: .learning/exports/learning-passport.md)")
    _add_format(p, budget=4000)
    p.set_defaults(handler=lambda a: export_passport(a.workspace, a.learner_dir, a.output), keep=["path", "bytes", "objective", "next_action"])

    retention = groups.add_parser("retention", help="deterministic revision scheduling")
    r_sub = retention.add_subparsers(dest="command", required=True)

    p = r_sub.add_parser("schedule", help="calculate due/upcoming revisions from recorded competency states")
    _add_workspace(p)
    p.add_argument("--today", default=None, help="ISO date YYYY-MM-DD for deterministic scheduling (default: today)")
    p.add_argument("--write", action="store_true", help="also write .learning/retention/revision-queue.md")
    _add_format(p, budget=10000)
    p.set_defaults(handler=lambda a: build_schedule(a.workspace, a.learner_dir, a.today, a.write), keep=["date", "counts", "due", "queue_file"])

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        payload = args.handler(args)
        if getattr(args, "passthrough", False):
            # build_resume already applied the budget; print without re-trimming.
            if args.format == "text":
                sys.stdout.write(format_text(payload))
            else:
                sys.stdout.write(compact_json(payload) + "\n")
            return 0
        _emit(payload, args, getattr(args, "keep", None))
        return 0
    except TutorError as exc:
        sys.stderr.write(compact_json({"schema": "tutor-error/v1", "error": str(exc)}) + "\n")
        return 2
    except OSError as exc:
        sys.stderr.write(compact_json({"schema": "tutor-error/v1", "error": f"filesystem or process error: {exc}"}) + "\n")
        return 2
    except BrokenPipeError:
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
