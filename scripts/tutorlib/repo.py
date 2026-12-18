"""Deterministic repository intelligence for the adaptive-learning-tutor Skill.

The module performs mechanical discovery and extraction only. It never executes
repository code, project scripts, package managers, build tools or tests.
All semantic interpretations belong to the invoking LLM.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
import time
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from .common import (
    SCHEMA_VERSION,
    TOOL_VERSION,
    TutorError,
    atomic_write_json,
    clip_text,
    compact_json,
    git_env,
    read_text,
    run_process,
    utc_now_iso,
    which,
)

EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".learning",
    "node_modules",
    "vendor",
    "vendor_modules",
    "dist",
    "build",
    "out",
    "target",
    "coverage",
    "htmlcov",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    ".venv",
    "venv",
    "env",
    ".gradle",
    ".idea",
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".turbo",
    ".parcel-cache",
    ".cache",
    "Pods",
    "DerivedData",
    "obj",
    "bin",
}
EXCLUDED_FILE_PATTERNS = (
    "*.min.js",
    "*.min.css",
    "*.map",
    "*.pyc",
    "*.pyo",
    "*.class",
    "*.o",
    "*.obj",
    "*.a",
    "*.so",
    "*.dylib",
    "*.dll",
    "*.exe",
    "*.wasm",
    "*.png",
    "*.jpg",
    "*.jpeg",
    "*.gif",
    "*.webp",
    "*.ico",
    "*.svg",
    "*.pdf",
    "*.zip",
    "*.gz",
    "*.tgz",
    "*.tar",
    "*.jar",
    "*.war",
    "*.woff",
    "*.woff2",
    "*.ttf",
    "*.eot",
    "*.mp3",
    "*.mp4",
    "*.mov",
    "*.sqlite",
    "*.db",
)
LOCK_FILES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "Cargo.lock",
    "go.sum",
    "composer.lock",
    "Gemfile.lock",
    "Pipfile.lock",
    "uv.lock",
    "bun.lockb",
}
MAX_INDEX_FILE_BYTES = 512 * 1024
MAX_FILES_DEFAULT = 20000
MAX_READ_CHARS = 12000

LANGUAGE_BY_EXT = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".rb": "Ruby",
    ".php": "PHP",
    ".c": "C",
    ".h": "C",
    ".cc": "C++",
    ".cpp": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".hh": "C++",
    ".cs": "C#",
    ".swift": "Swift",
    ".scala": "Scala",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".lua": "Lua",
    ".sql": "SQL",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "CSS",
    ".sass": "CSS",
    ".md": "Markdown",
    ".mdx": "Markdown",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".xml": "XML",
    ".proto": "Protobuf",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".hs": "Haskell",
    ".clj": "Clojure",
    ".r": "R",
    ".pl": "Perl",
    ".zig": "Zig",
}
LANGUAGE_BY_NAME = {
    "Dockerfile": "Dockerfile",
    "Containerfile": "Dockerfile",
    "Makefile": "Make",
    "GNUmakefile": "Make",
    "CMakeLists.txt": "CMake",
    "Gemfile": "Ruby",
    "Rakefile": "Ruby",
    "Procfile": "Procfile",
}
INDEXED_LANGUAGES = {
    "Python",
    "JavaScript",
    "TypeScript",
    "Go",
    "Rust",
    "Java",
    "Kotlin",
    "Ruby",
    "PHP",
    "C",
    "C++",
    "C#",
    "Swift",
    "Scala",
    "Shell",
    "Vue",
    "Svelte",
    "Dart",
}
BRACE_LANGUAGES = {
    "JavaScript",
    "TypeScript",
    "Go",
    "Rust",
    "Java",
    "Kotlin",
    "PHP",
    "C",
    "C++",
    "C#",
    "Swift",
    "Scala",
    "Vue",
    "Svelte",
    "Dart",
}

MANIFEST_KINDS = {
    "package.json": "npm",
    "pyproject.toml": "python",
    "setup.py": "python",
    "setup.cfg": "python",
    "Pipfile": "pipenv",
    "go.mod": "go",
    "Cargo.toml": "cargo",
    "Gemfile": "bundler",
    "composer.json": "composer",
    "pom.xml": "maven",
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
    "Package.swift": "swiftpm",
    "pubspec.yaml": "pub",
    "mix.exs": "mix",
}

CONFIG_NAMES = {
    "Dockerfile",
    "Containerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
    "Makefile",
    "CMakeLists.txt",
    "tsconfig.json",
    "jsconfig.json",
    "vite.config.ts",
    "vite.config.js",
    "webpack.config.js",
    "rollup.config.js",
    "jest.config.js",
    "jest.config.ts",
    "vitest.config.ts",
    "pytest.ini",
    "tox.ini",
    "noxfile.py",
    ".editorconfig",
    ".gitignore",
    ".dockerignore",
    "ruff.toml",
    ".golangci.yml",
    ".eslintrc",
    ".eslintrc.js",
    ".eslintrc.json",
    "eslint.config.js",
    "prettier.config.js",
}
CONFIG_EXTENSIONS = {".toml", ".ini", ".cfg", ".yaml", ".yml", ".json"}
DOC_EXTENSIONS = {".md", ".mdx", ".rst", ".txt", ".adoc"}

TEST_FRAMEWORK_SIGNALS = {
    "pytest": "pytest",
    "unittest": "unittest",
    "jest": "Jest",
    "vitest": "Vitest",
    "mocha": "Mocha",
    "playwright": "Playwright",
    "@playwright/test": "Playwright",
    "cypress": "Cypress",
    "junit": "JUnit",
    "rspec": "RSpec",
    "phpunit": "PHPUnit",
    "go test": "go test",
    "cargo test": "cargo test",
    "dotnet test": ".NET test",
}

FRAMEWORK_SIGNALS = {
    "react": "React",
    "next": "Next.js",
    "vue": "Vue",
    "nuxt": "Nuxt",
    "svelte": "Svelte",
    "@angular/core": "Angular",
    "express": "Express",
    "fastify": "Fastify",
    "koa": "Koa",
    "nestjs": "NestJS",
    "@nestjs/core": "NestJS",
    "django": "Django",
    "flask": "Flask",
    "fastapi": "FastAPI",
    "starlette": "Starlette",
    "rails": "Ruby on Rails",
    "sinatra": "Sinatra",
    "laravel/framework": "Laravel",
    "symfony/framework-bundle": "Symfony",
    "spring-boot-starter-web": "Spring Boot",
    "spring-webmvc": "Spring MVC",
    "gin-gonic/gin": "Gin",
    "github.com/gin-gonic/gin": "Gin",
    "labstack/echo": "Echo",
    "github.com/labstack/echo": "Echo",
    "gofiber/fiber": "Fiber",
    "github.com/gofiber/fiber": "Fiber",
    "actix-web": "Actix Web",
    "axum": "Axum",
    "rocket": "Rocket",
    "tokio": "Tokio",
    "django-rest-framework": "Django REST Framework",
    "djangorestframework": "Django REST Framework",
    "sqlalchemy": "SQLAlchemy",
    "prisma": "Prisma",
    "@prisma/client": "Prisma",
    "typeorm": "TypeORM",
    "sequelize": "Sequelize",
    "mongoose": "Mongoose",
    "electron": "Electron",
    "tauri": "Tauri",
    "flask-restful": "Flask-RESTful",
    "androidx.core": "AndroidX",
    "swiftui": "SwiftUI",
}

# ---------------------------------------------------------------------------
# Process and paths


def _git(repo: Path, args: list[str], timeout: int = 20) -> Any:
    return run_process(["git", "-C", str(repo), "--no-optional-locks", *args], timeout=timeout)


def is_git_repo(repo: Path) -> bool:
    if not which("git"):
        return False
    try:
        result = _git(repo, ["rev-parse", "--is-inside-work-tree"])
    except TutorError:
        return False
    return result.returncode == 0 and result.stdout.strip() == "true"


def _validate_repo(repo: str | Path) -> Path:
    path = Path(repo).expanduser()
    if not path.exists():
        raise TutorError(f"repository path does not exist: {path}")
    if not path.is_dir():
        raise TutorError(f"repository path is not a directory: {path}")
    return path.resolve()


def _path_is_excluded(rel: str) -> bool:
    parts = rel.replace("\\", "/").split("/")
    if any(part in EXCLUDED_DIRS for part in parts[:-1]):
        return True
    name = parts[-1]
    if name in LOCK_FILES:
        return True
    return any(fnmatch.fnmatch(name, pattern) for pattern in EXCLUDED_FILE_PATTERNS)


def _language_for(path: Path) -> str | None:
    name = path.name
    # Handle names like Dockerfile.dev or Makefile.include.
    for prefix, language in LANGUAGE_BY_NAME.items():
        if name == prefix or name.startswith(prefix + "."):
            return language
    ext = path.suffix.lower()
    return LANGUAGE_BY_EXT.get(ext)


def _manifest_kind(path: Path) -> str | None:
    name = path.name
    if name in MANIFEST_KINDS:
        return MANIFEST_KINDS[name]
    if re.match(r"^requirements(?:[-_.].*)?\.txt$", name, re.IGNORECASE):
        return "pip"
    if name.endswith(".csproj"):
        return "nuget"
    if name == "Package.swift":
        return "swiftpm"
    return None


def _walk_files(repo: Path, max_files: int) -> list[str]:
    found: list[str] = []
    for current, dirs, files in os.walk(repo, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        for file_name in sorted(files):
            full = Path(current) / file_name
            if full.is_symlink() or not full.is_file():
                continue
            rel = full.relative_to(repo).as_posix()
            if _path_is_excluded(rel):
                continue
            found.append(rel)
            if len(found) >= max_files:
                return found
    return found


def list_repository_files(repo: Path, max_files: int = MAX_FILES_DEFAULT) -> tuple[list[str], bool]:
    """List inspectable files without executing anything. Returns (files, capped)."""
    capped = False
    files: list[str] = []
    if is_git_repo(repo) and which("git"):
        cp = _git(repo, ["ls-files", "-z", "--cached", "--others", "--exclude-standard"])
        if cp.returncode == 0:
            seen: set[str] = set()
            for raw in cp.stdout.split("\0"):
                if not raw:
                    continue
                rel = raw
                full = repo / rel
                if rel in seen or full.is_symlink() or not full.is_file():
                    continue
                if _path_is_excluded(rel):
                    continue
                seen.add(rel)
                files.append(rel)
            files.sort()
        else:
            files = _walk_files(repo, max_files + 1)
    else:
        files = _walk_files(repo, max_files + 1)
    if len(files) > max_files:
        files = files[:max_files]
        capped = True
    return files, capped


# ---------------------------------------------------------------------------
# Git state and fingerprints


def git_context(repo: Path, log_limit: int = 5) -> dict[str, Any]:
    if not is_git_repo(repo):
        return {"is_git_repo": False, "note": "Not a Git working tree (or git is unavailable)."}
    log_limit = max(1, min(log_limit, 20))
    branch_cp = _git(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    head_cp = _git(repo, ["rev-parse", "HEAD"])
    status_cp = _git(repo, ["status", "--porcelain=v1", "-z", "--untracked-files=all"])
    branch = branch_cp.stdout.strip() if branch_cp.returncode == 0 else None
    head = head_cp.stdout.strip() if head_cp.returncode == 0 else None
    status = status_cp.stdout if status_cp.returncode == 0 else ""
    changed: list[dict[str, str]] = []
    tokens = status.split("\0")
    index = 0
    while index < len(tokens):
        entry = tokens[index]
        index += 1
        if not entry or len(entry) < 4:
            continue
        code, rel = entry[:2], entry[3:]
        if code[0] in {"R", "C"} or code[1] in {"R", "C"}:
            # The next token is the source path of a rename/copy.
            if index < len(tokens):
                index += 1
        state = "untracked" if code == "??" else "conflicted" if "U" in code else "changed"
        changed.append({"path": rel, "code": code, "state": state})
    log_cp = _git(
        repo,
        ["log", f"-n{log_limit}", "--date=short", "--format=%h%x1f%ad%x1f%s"],
    )
    commits: list[dict[str, str]] = []
    if log_cp.returncode == 0:
        for line in log_cp.stdout.splitlines():
            parts = line.split("\x1f")
            if len(parts) == 3:
                commits.append({"commit": parts[0], "date": parts[1], "subject": parts[2]})
    return {
        "is_git_repo": True,
        "branch": branch,
        "head": head,
        "head_short": head[:8] if head else None,
        "dirty": bool(changed),
        "changed_files": changed,
        "recent_commits": commits,
    }


def _fingerprint_git(repo: Path) -> dict[str, Any]:
    head_cp = _git(repo, ["rev-parse", "HEAD"])
    head = head_cp.stdout.strip() if head_cp.returncode == 0 else ""
    status_cp = _git(repo, ["status", "--porcelain=v1", "-z", "--untracked-files=all"])
    status = status_cp.stdout if status_cp.returncode == 0 else ""
    tokens = status.split("\0")
    changed_paths: list[str] = []
    index = 0
    while index < len(tokens):
        entry = tokens[index]
        index += 1
        if not entry or len(entry) < 4:
            continue
        code, rel = entry[:2], entry[3:]
        if code[0] == "R" or code[1] == "R":
            if index < len(tokens):
                index += 1
        if rel not in changed_paths:
            changed_paths.append(rel)
    digest = hashlib.sha256()
    digest.update(b"git-v1\0")
    digest.update(head.encode("utf-8") + b"\0")
    digest.update(status.encode("utf-8"))
    for rel in sorted(changed_paths):
        full = repo / rel
        digest.update(b"\0file\0" + rel.encode("utf-8") + b"\0")
        if full.is_file() and not full.is_symlink():
            try:
                with full.open("rb") as handle:
                    while True:
                        chunk = handle.read(65536)
                        if not chunk:
                            break
                        digest.update(chunk)
            except OSError:
                digest.update(b"<unreadable>")
        else:
            digest.update(b"<absent>")
    return {
        "strategy": "git",
        "head": head or None,
        "dirty": bool(status),
        "changed_count": len(changed_paths),
        "fingerprint": digest.hexdigest(),
    }


def _fingerprint_files(repo: Path, files: list[str]) -> dict[str, Any]:
    digest = hashlib.sha256()
    digest.update(b"files-v1\0")
    for rel in files:
        full = repo / rel
        try:
            stat = full.stat()
        except OSError:
            continue
        digest.update(rel.encode("utf-8") + b"\0")
        digest.update(f"{stat.st_size}:{stat.st_mtime_ns}".encode("ascii") + b"\0")
    return {
        "strategy": "files",
        "head": None,
        "dirty": None,
        "changed_count": None,
        "fingerprint": digest.hexdigest(),
    }


# ---------------------------------------------------------------------------
# Symbol and import heuristics


def _patterns(*rows: tuple[str, str]) -> list[tuple[str, re.Pattern[str]]]:
    return [(kind, re.compile(pattern)) for kind, pattern in rows]


SYMBOL_PATTERNS: dict[str, list[tuple[str, re.Pattern[str]]]] = {
    "Python": _patterns(
        ("class", r"^\s*class\s+([A-Za-z_]\w*)\b"),
        ("function", r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\("),
    ),
    "JavaScript": _patterns(
        ("class", r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)"),
        ("function", r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\("),
        ("function", r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>"),
        ("type", r"^\s*(?:export\s+)?(?:type|enum)\s+([A-Za-z_$][\w$]*)\b"),
    ),
    "TypeScript": _patterns(
        ("class", r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)"),
        ("function", r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\("),
        ("function", r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:\([^)]*\)|<[^>]*>[^=]*=>|[A-Za-z_$][\w$]*\s*=>)"),
        ("interface", r"^\s*(?:export\s+)?interface\s+([A-Za-z_$][\w$]*)\b"),
        ("type", r"^\s*(?:export\s+)?(?:type|enum)\s+([A-Za-z_$][\w$]*)\b"),
    ),
    "Go": _patterns(
        ("function", r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*\("),
        ("type", r"^\s*type\s+([A-Za-z_]\w*)\s+(?:struct|interface)\b"),
        ("type", r"^\s*type\s+([A-Za-z_]\w*)\s+"),
    ),
    "Rust": _patterns(
        ("function", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:const\s+)?fn\s+([A-Za-z_]\w*)"),
        ("type", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:struct|enum|trait|union|type)\s+([A-Za-z_]\w*)"),
        ("module", r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z_]\w*)"),
    ),
    "Ruby": _patterns(
        ("class", r"^\s*class\s+([A-Z]\w*)"),
        ("module", r"^\s*module\s+([A-Z]\w*)"),
        ("function", r"^\s*def\s+(?:self\.)?([A-Za-z_]\w*[!?=]?)"),
    ),
    "PHP": _patterns(
        ("class", r"^\s*(?:abstract\s+|final\s+)?(?:class|interface|trait|enum)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:(?:public|private|protected|static|final|abstract)\s+)*function\s+&?\s*([A-Za-z_]\w*)\s*\("),
    ),
    "Shell": _patterns(
        ("function", r"^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\s*\)\s*\{"),
    ),
    "Swift": _patterns(
        ("type", r"^\s*(?:(?:public|private|fileprivate|internal|open|final)\s+)*(?:class|struct|enum|protocol|actor)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:(?:public|private|fileprivate|internal|open|override|static|class|mutating|async)\s+)*func\s+([A-Za-z_]\w*)"),
    ),
    "Kotlin": _patterns(
        ("type", r"^\s*(?:(?:public|private|internal|open|abstract|sealed|data|enum|inner)\s+)*(?:class|interface|object)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:(?:public|private|internal|protected|override|open|suspend|inline|operator|infix|tailrec|external)\s+)*fun\s+(?:<[^>]+>\s*)?(?:[A-Za-z_][\w.<>?]*\.)?([A-Za-z_]\w*)\s*\("),
    ),
    "Java": _patterns(
        ("type", r"^\s*(?:(?:public|private|protected|abstract|final|static|sealed|non-sealed)\s+)*(?:class|interface|enum|record|@interface)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:(?:public|private|protected|static|final|abstract|synchronized|native|default|strictfp)\s+)+(?:<[^>]+>\s+)?[\w<>\[\],.?]+\s+([A-Za-z_]\w*)\s*\([^;]*\)\s*(?:throws [^{]+)?\{"),
    ),
    "C#": _patterns(
        ("type", r"^\s*(?:(?:public|private|protected|internal|abstract|sealed|static|partial)\s+)*(?:class|interface|enum|record|struct)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:(?:public|private|protected|internal|static|virtual|override|abstract|async|sealed|extern|unsafe|partial)\s+)+[\w<>\[\],.?]+\s+([A-Za-z_]\w*)\s*\([^;]*\)\s*(?:where [^{]+)?\{"),
    ),
    "C": _patterns(
        ("type", r"^\s*(?:typedef\s+)?(?:struct|enum|union)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:static\s+|inline\s+|extern\s+)*[A-Za-z_][\w\s\*]*?\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*\{"),
    ),
    "C++": _patterns(
        ("type", r"^\s*(?:template\s*<[^>]*>\s*)?(?:class|struct|enum(?:\s+class)?|union)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:virtual\s+|static\s+|inline\s+|explicit\s+|constexpr\s+)*(?:[\w:<>~]+\s+)+([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:const\s*)?(?:noexcept\s*)?\{"),
    ),
    "Scala": _patterns(
        ("type", r"^\s*(?:(?:private|protected|final|sealed|abstract|case|implicit|lazy)\s+)*(?:class|object|trait|enum)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:(?:private|protected|override|final|implicit|inline|transparent)\s+)*def\s+([A-Za-z_]\w*)"),
    ),
    "Dart": _patterns(
        ("type", r"^\s*(?:(?:abstract|base|interface|final|sealed|mixin)\s+)*(?:class|mixin|enum|typedef)\s+([A-Za-z_]\w*)"),
        ("function", r"^\s*(?:[\w<>?,\s]+\s+)?([A-Za-z_]\w*)\s*\([^;]*\)\s*(?:async\s*)?\{"),
    ),
}
SYMBOL_PATTERNS["Vue"] = SYMBOL_PATTERNS["TypeScript"]
SYMBOL_PATTERNS["Svelte"] = SYMBOL_PATTERNS["TypeScript"]

_STATEMENT_WORDS = {
    "if",
    "for",
    "while",
    "switch",
    "catch",
    "return",
    "sizeof",
    "typeof",
    "else",
    "do",
    "try",
    "with",
    "new",
    "delete",
    "throw",
    "await",
    "case",
    "default",
}


def _find_block_end(lines: list[str], start: int, language: str) -> int:
    """Heuristically find the closing line (0-based) for a symbol definition."""
    limit = min(len(lines) - 1, start + 160)
    first = lines[start]
    if language == "Python":
        indent = len(first) - len(first.lstrip(" \t"))
        last = start
        for idx in range(start + 1, limit + 1):
            line = lines[idx]
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            cur = len(line) - len(line.lstrip(" \t"))
            if cur <= indent:
                break
            last = idx
        return last
    if language in BRACE_LANGUAGES:
        if "{" not in first:
            window = "\n".join(lines[start : min(start + 4, len(lines))])
            if "{" not in window:
                return start
        depth = 0
        seen = False
        quote: str | None = None
        escaped = False
        for idx in range(start, limit + 1):
            line = lines[idx]
            # Lightweight brace counter that ignores quoted strings.
            for char in line:
                if quote:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == quote:
                        quote = None
                    continue
                if char in {"'", '"', "`"}:
                    quote = char
                    continue
                if char == "/" and line.find("//") != -1:
                    # Stop at line comments for this heuristic scan.
                    pass
                if char == "{":
                    depth += 1
                    seen = True
                elif char == "}":
                    depth -= 1
                    if seen and depth <= 0:
                        return idx
            if "//" in line or "#" in line and language == "PHP":
                # The comment content was still scanned above; acceptable for a
                # heuristic, braces in comments are rare.
                pass
        return min(limit, start + 40) if not seen else limit
    if language == "Ruby":
        indent = len(first) - len(first.lstrip())
        for idx in range(start + 1, limit + 1):
            line = lines[idx]
            if line.strip() == "end" and len(line) - len(line.lstrip()) == indent:
                return idx
        return min(limit, start + 30)
    return start


def extract_symbols(rel: str, language: str, lines: list[str]) -> list[dict[str, Any]]:
    patterns = SYMBOL_PATTERNS.get(language, [])
    result: list[dict[str, Any]] = []
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//", "*", "/*")):
            continue
        for kind, pattern in patterns:
            match = pattern.match(line)
            if not match:
                continue
            name = match.group(1)
            if name in _STATEMENT_WORDS:
                break
            result.append(
                {
                    "name": name,
                    "kind": kind,
                    "file": rel,
                    "line": idx + 1,
                    "end_line": _find_block_end(lines, idx, language) + 1,
                    "language": language,
                }
            )
            break
    return result


def _strip_quotes(value: str) -> str:
    return value.strip().strip("'\"`")


def extract_imports(language: str, lines: list[str]) -> list[str]:
    imports: list[str] = []
    seen: set[str] = set()

    def add(value: str) -> None:
        value = value.strip().strip(";")
        if value and len(value) <= 200 and value not in seen:
            seen.add(value)
            imports.append(value)

    in_go_import = False
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "#", "*", "/*")):
            continue
        if language == "Python":
            m = re.match(r"^from\s+([.\w]+)\s+import\b", stripped)
            if m:
                add(m.group(1))
                continue
            m = re.match(r"^import\s+([.\w]+)", stripped)
            if m:
                for module in m.group(1).split(","):
                    add(module.strip().split(" as ")[0])
        elif language in {"JavaScript", "TypeScript", "Vue", "Svelte"}:
            for m in re.finditer(r"""(?:from\s+|require\s*\(\s*|import\s*\(\s*)['"]([^'"]+)['"]""", line):
                add(m.group(1))
        elif language == "Go":
            if re.match(r"^import\s*\($", stripped):
                in_go_import = True
                continue
            if in_go_import:
                if stripped.startswith(")"):
                    in_go_import = False
                    continue
                m = re.match(r'^(?:[.\w]+\s+)?"([^"]+)"', stripped)
                if m:
                    add(m.group(1))
                continue
            m = re.match(r'^import\s+(?:[.\w]+\s+)?"([^"]+)"', stripped)
            if m:
                add(m.group(1))
        elif language == "Rust":
            m = re.match(r"^(?:pub\s+)?use\s+([^;]+)", stripped)
            if m:
                add(m.group(1).split("::")[0].split(" as ")[0])
            m = re.match(r"^extern\s+crate\s+(\w+)", stripped)
            if m:
                add(m.group(1))
        elif language in {"Java", "Kotlin", "Scala", "Dart"}:
            m = re.match(r"^import\s+(?:static\s+)?([\w.*]+)", stripped)
            if m:
                add(m.group(1))
        elif language == "C#":
            m = re.match(r"^using\s+(?:static\s+)?([\w.]+)\s*;", stripped)
            if m:
                add(m.group(1))
        elif language in {"C", "C++"}:
            m = re.match(r'^#\s*include\s*[<"]([^>"]+)[>"]', stripped)
            if m:
                add(m.group(1))
        elif language == "Ruby":
            m = re.match(r"""^require(?:_relative)?\s+['"]([^'"]+)['"]""", stripped)
            if m:
                add(m.group(1))
        elif language == "PHP":
            m = re.match(r"^use\s+([\w\\]+)", stripped)
            if m:
                add(m.group(1))
        if len(imports) >= 200:
            break
    return imports


# ---------------------------------------------------------------------------
# Manifests and dependencies


def _line_for_near(text: str, needle: str) -> int | None:
    idx = text.find(needle)
    if idx < 0:
        return None
    return text.count("\n", 0, idx) + 1


def _split_spec(spec: str) -> tuple[str, str | None]:
    spec = spec.strip()
    if not spec:
        return "", None
    m = re.match(r"^([A-Za-z0-9_.@][A-Za-z0-9_./@-]*)(.*)$", spec)
    if not m:
        return spec, None
    version = m.group(2).strip() or None
    return m.group(1), version


def _python_requirement(line: str) -> dict[str, str | None] | None:
    raw = line.split("#", 1)[0].strip()
    if not raw or raw.startswith("-"):
        return None
    if " @ " in raw:
        name, version = raw.split(" @ ", 1)
        return {"name": name.strip(), "version": version.strip()}
    m = re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?\s*(.*)$", raw)
    if not m:
        return None
    return {"name": m.group(1), "version": m.group(2).strip() or None}


def parse_manifest(repo: Path, rel: str, ecosystem: str) -> list[dict[str, Any]]:
    full = repo / rel
    if full.is_symlink() or not full.is_file():
        return []
    try:
        if full.stat().st_size > 2 * 1024 * 1024:
            return []
        text = full.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    out: list[dict[str, Any]] = []

    def add(name: str, version: str | None, scope: str, line: int | None = None) -> None:
        name = name.strip()
        if not name:
            return
        record: dict[str, Any] = {
            "name": name,
            "version": version,
            "scope": scope,
            "ecosystem": ecosystem,
            "source": rel,
        }
        if line is not None:
            record["line"] = line
        out.append(record)

    name = Path(rel).name
    if name in {"package.json", "composer.json"}:
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return []
        if not isinstance(data, dict):
            return []
        sections = (
            [("dependencies", "runtime"), ("devDependencies", "dev"), ("peerDependencies", "peer")]
            if name == "package.json"
            else [("require", "runtime"), ("require-dev", "dev")]
        )
        for section, scope in sections:
            deps = data.get(section)
            if isinstance(deps, dict):
                for dep_name, version in deps.items():
                    add(str(dep_name), str(version), scope, _line_for_near(text, f'"{dep_name}"'))
    elif name == "go.mod":
        in_block = False
        for idx, line in enumerate(text.splitlines(), 1):
            stripped = line.split("//", 1)[0].strip()
            if stripped.startswith("require ("):
                in_block = True
                continue
            if in_block and stripped == ")":
                in_block = False
                continue
            if stripped.startswith("require ") and not stripped.endswith("("):
                stripped = stripped[len("require ") :].strip()
            elif not in_block:
                continue
            if not stripped:
                continue
            parts = stripped.split()
            if parts:
                add(parts[0], parts[1] if len(parts) > 1 else None, "runtime", idx)
    elif name == "Gemfile":
        for idx, line in enumerate(text.splitlines(), 1):
            stripped = line.split("#", 1)[0].strip()
            m = re.match(r"""^gem\s+['"]([^'"]+)['"](.*)$""", stripped)
            if m:
                version = None
                vm = re.search(r"""['"]([^'"]+)['"]""", m.group(2))
                if vm:
                    version = vm.group(1)
                group = re.search(r"group:\s*:(\w+)", stripped)
                add(m.group(1), version, group.group(1) if group else "runtime", idx)
    elif name == "pom.xml":
        for idx, line in enumerate(text.splitlines(), 1):
            pass
        # Maven dependencies are XML blocks; use a compact regex over the text.
        for m in re.finditer(r"<dependency>(.*?)</dependency>", text, re.DOTALL):
            block = m.group(1)
            artifact = re.search(r"<artifactId>\s*([^<]+?)\s*</artifactId>", block)
            group = re.search(r"<groupId>\s*([^<]+?)\s*</groupId>", block)
            version = re.search(r"<version>\s*([^<]+?)\s*</version>", block)
            scope_m = re.search(r"<scope>\s*([^<]+?)\s*</scope>", block)
            if artifact:
                full_name = f"{group.group(1) if group else ''}:{artifact.group(1)}".lstrip(":")
                add(
                    full_name,
                    version.group(1) if version else None,
                    scope_m.group(1) if scope_m else "runtime",
                    text.count("\n", 0, m.start()) + 1,
                )
    elif name in {"build.gradle", "build.gradle.kts"}:
        pattern = re.compile(
            r"""^\s*(implementation|api|compileOnly|runtimeOnly|testImplementation|testRuntimeOnly|annotationProcessor)\s*\(?\s*['"]([^'"]+)['"]"""
        )
        for idx, line in enumerate(text.splitlines(), 1):
            m = pattern.match(line)
            if m:
                spec = m.group(2)
                parts = spec.split(":")
                dep_name = ":".join(parts[:2]) if len(parts) >= 2 and not spec.startswith("http") else spec
                add(dep_name, parts[2] if len(parts) >= 3 else None, m.group(1), idx)
    elif name.endswith(".csproj"):
        for m in re.finditer(r'<PackageReference\s+Include="([^"]+)"(?:\s+Version="([^"]+)")?', text):
            add(m.group(1), m.group(2), "runtime", _line_for_near(text, m.group(1)))
        for m in re.finditer(r"<PackageReference\s+Include=\"([^\"]+)\"[^>]*>\s*<Version>([^<]+)</Version>", text):
            add(m.group(1), m.group(2), "runtime", _line_for_near(text, m.group(1)))
    elif name == "Cargo.toml":
        try:
            import tomllib  # Python 3.11+

            data = tomllib.loads(text)
            for section, scope in (("dependencies", "runtime"), ("dev-dependencies", "dev"), ("build-dependencies", "build")):
                deps = data.get(section)
                if isinstance(deps, dict):
                    for dep_name, value in deps.items():
                        version = None
                        if isinstance(value, str):
                            version = value
                        elif isinstance(value, dict):
                            version = value.get("version")
                        add(dep_name, str(version) if version is not None else None, scope, _line_for_near(text, dep_name))
        except Exception:
            for idx, line in enumerate(text.splitlines(), 1):
                m = re.match(r"^\s*([A-Za-z0-9_-]+)\s*=\s*(.*)$", line)
                if m and m.group(1) not in {"version", "name", "edition", "authors", "description", "license"}:
                    add(m.group(1), None, "runtime", idx)
    elif name == "pyproject.toml":
        try:
            import tomllib

            data = tomllib.loads(text)
            project = data.get("project", {})
            if isinstance(project, dict):
                for dep in project.get("dependencies", []) or []:
                    parsed = _python_requirement(str(dep))
                    if parsed:
                        add(parsed["name"], parsed["version"], "runtime", _line_for_near(text, parsed["name"]))
                optional = project.get("optional-dependencies", {})
                if isinstance(optional, dict):
                    for group, deps in optional.items():
                        for dep in deps or []:
                            parsed = _python_requirement(str(dep))
                            if parsed:
                                add(parsed["name"], parsed["version"], str(group), _line_for_near(text, parsed["name"]))
        except Exception:
            for idx, line in enumerate(text.splitlines(), 1):
                m = re.match(r"^\s*['\"]([A-Za-z0-9_.-]+)(.*?)['\"]\s*,?\s*$", line)
                if m:
                    add(m.group(1), m.group(2).strip() or None, "runtime", idx)
    elif name == "setup.py":
        # Never execute setup.py; read only literal requirement strings inside
        # install_requires lists. Other Python code is ignored.
        for block in re.finditer(r"install_requires\s*=\s*\[(.*?)\]", text, re.DOTALL):
            for literal in re.finditer(r"""['"]([^'"]+)['"]""", block.group(1)):
                parsed = _python_requirement(literal.group(1))
                if parsed:
                    add(parsed["name"], parsed["version"], "runtime", _line_for_near(text, parsed["name"]))
    elif ecosystem in {"pip", "python"}:
        for idx, line in enumerate(text.splitlines(), 1):
            parsed = _python_requirement(line)
            if parsed:
                add(parsed["name"], parsed["version"], "runtime", idx)
    return out


def parse_dependencies(repo: Path, manifests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    declarations: list[dict[str, Any]] = []
    for manifest in manifests:
        declarations.extend(parse_manifest(repo, manifest["path"], manifest["ecosystem"]))
    # De-duplicate identical declarations while preserving order.
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in declarations:
        key = compact_json(item)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def detect_frameworks(declarations: list[dict[str, Any]], rel_files: list[str]) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for dep in declarations:
        raw = dep["name"]
        candidates = {raw, raw.lower(), raw.split("/")[-1], raw.split(":")[-1], raw.split(":")[0]}
        if "/" in raw and raw.count("/") >= 1:
            # Keep the final two path components for Go modules.
            parts = raw.split("/")
            if len(parts) >= 2:
                candidates.add("/".join(parts[-2:]))
        for candidate in candidates:
            if candidate in FRAMEWORK_SIGNALS:
                name = FRAMEWORK_SIGNALS[candidate]
                found.setdefault(
                    name,
                    {"name": name, "evidence": f"declared dependency {raw} in {dep['source']}", "confidence": "heuristic"},
                )
                break
    # File indicators for frameworks that have no single manifest declaration.
    indicators = {
        "Django": ("manage.py",),
        "Next.js": ("next.config.js", "next.config.mjs", "next.config.ts"),
        "Vite": ("vite.config.js", "vite.config.ts"),
        "SvelteKit": ("svelte.config.js",),
        "Astro": ("astro.config.mjs", "astro.config.ts"),
        "Docker": ("Dockerfile", "compose.yaml", "docker-compose.yml"),
        "GitHub Actions": (".github/workflows/",),
    }
    for framework, hints in indicators.items():
        for rel in rel_files:
            if any(rel == hint or rel.startswith(hint) for hint in hints):
                found.setdefault(
                    framework,
                    {"name": framework, "evidence": f"file indicator {rel}", "confidence": "heuristic"},
                )
                break
    return sorted(found.values(), key=lambda item: item["name"])


# ---------------------------------------------------------------------------
# Repository index and cache


def _cache_path(repo: Path, workspace: Path) -> Path:
    key = hashlib.sha256(str(repo).encode("utf-8")).hexdigest()[:16]
    safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "-", repo.name or "repo")[:40]
    return workspace.resolve() / ".learning" / "cache" / "repo" / f"{key}-{safe_name}.json"


def _display_path(path: Path, workspace: Path) -> str:
    try:
        return path.resolve().relative_to(workspace.resolve()).as_posix()
    except ValueError:
        return str(path)


def _is_binary_file(full: Path) -> bool:
    try:
        with full.open("rb") as handle:
            chunk = handle.read(4096)
    except OSError:
        return True
    return b"\0" in chunk


def _build_index(
    repo: Path,
    files: list[str],
    capped: bool,
    fingerprint: dict[str, Any],
    max_files: int = MAX_FILES_DEFAULT,
) -> dict[str, Any]:
    language_counts: Counter[str] = Counter()
    language_bytes: Counter[str] = Counter()
    file_entries: list[dict[str, Any]] = []
    manifests: list[dict[str, Any]] = []
    symbols: list[dict[str, Any]] = []
    imports: dict[str, list[str]] = {}
    skipped_large = 0
    skipped_binary = 0
    symbols_capped = False
    total_bytes = 0
    max_symbols = 50000

    for rel in files:
        full = repo / rel
        try:
            stat = full.stat()
        except OSError:
            continue
        path_obj = Path(rel)
        language = _language_for(path_obj)
        total_bytes += stat.st_size
        file_entries.append({"path": rel, "language": language, "bytes": stat.st_size})
        if language:
            language_counts[language] += 1
            language_bytes[language] += stat.st_size
        manifest_kind = _manifest_kind(path_obj)
        if manifest_kind:
            manifests.append({"path": rel, "ecosystem": manifest_kind})
        if stat.st_size > MAX_INDEX_FILE_BYTES:
            skipped_large += 1
            continue
        needs_read = (
            manifest_kind is not None
            or language in INDEXED_LANGUAGES
            or (language in {"HTML", "JSON", "TOML", "YAML", "XML", "Markdown"} and stat.st_size <= 128 * 1024)
        )
        if not needs_read or _is_binary_file(full):
            if needs_read:
                skipped_binary += 1
            continue
        try:
            text = full.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            skipped_binary += 1
            continue
        lines = text.splitlines()
        if language in INDEXED_LANGUAGES:
            file_symbols = extract_symbols(rel, language, lines)
            if len(symbols) + len(file_symbols) > max_symbols:
                symbols.extend(file_symbols[: max(0, max_symbols - len(symbols))])
                symbols_capped = True
            else:
                symbols.extend(file_symbols)
            file_imports = extract_imports(language, lines)
            if file_imports:
                imports[rel] = file_imports

    declarations = parse_dependencies(repo, manifests)
    frameworks = detect_frameworks(declarations, files)
    language_stats = [
        {
            "language": language,
            "files": count,
            "bytes": language_bytes[language],
            "share": round(count / max(1, sum(language_counts.values())), 4),
        }
        for language, count in sorted(language_counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    index = {
        "schema": "repo-index/v1",
        "tool_version": TOOL_VERSION,
        "repo": {
            "path": str(repo),
            "name": repo.name,
        },
        "built_at": utc_now_iso(),
        "fingerprint": fingerprint,
        "file_count": len(file_entries),
        "total_bytes": total_bytes,
        "capped": capped,
        "skipped": {"large_files": skipped_large, "binary_or_unreadable": skipped_binary},
        "languages": language_stats,
        "files": file_entries,
        "manifests": manifests,
        "dependencies": declarations,
        "frameworks": frameworks,
        "symbols": symbols,
        "symbols_capped": symbols_capped,
        "imports": imports,
        "symbol_method": "heuristic-v1",
        "index_options": {"max_files": max_files},
    }
    return index


def get_index(
    repo: str | Path,
    workspace: str | Path = ".",
    refresh: bool = False,
    use_cache: bool = True,
    max_files: int = MAX_FILES_DEFAULT,
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    """Return (repo, index, cache_info). Cache failures never break inspection."""
    repo_path = _validate_repo(repo)
    workspace_path = Path(workspace).expanduser().resolve()
    cache_info: dict[str, Any] = {"enabled": bool(use_cache), "hit": False, "stale": False}
    cache_file = _cache_path(repo_path, workspace_path)
    cache_info["file"] = _display_path(cache_file, workspace_path)

    cached: dict[str, Any] | None = None
    cache_problem: str | None = None
    if use_cache and not refresh:
        if cache_file.exists():
            try:
                loaded = json.loads(cache_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and loaded.get("schema") == "repo-index/v1":
                    cached = loaded
                else:
                    cache_problem = "schema mismatch"
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                cache_problem = "unreadable or invalid cache"
    if cached is not None:
        cached_fp = (cached.get("fingerprint") or {}).get("fingerprint")
        cached_options = cached.get("index_options") if isinstance(cached.get("index_options"), dict) else {}
        if (
            cached.get("tool_version") == TOOL_VERSION
            and cached.get("repo", {}).get("path") == str(repo_path)
            and cached_options.get("max_files") == max_files
        ):
            try:
                current_fp = _fingerprint_git(repo_path) if is_git_repo(repo_path) else None
                files_for_cache: list[str] | None = None
                if current_fp is None:
                    files_for_cache, capped = list_repository_files(repo_path, max_files)
                    current_fp = _fingerprint_files(repo_path, files_for_cache)
                if current_fp["fingerprint"] == cached_fp:
                    cache_info.update({"hit": True, "fingerprint": current_fp["fingerprint"][:16]})
                    return repo_path, cached, cache_info
                cache_info["stale"] = True
            except (TutorError, KeyError, OSError):
                cache_info["stale"] = True
        else:
            cache_problem = cache_problem or "tool version or repository path changed"

    files: list[str] | None = None
    capped = False
    if is_git_repo(repo_path):
        fingerprint = _fingerprint_git(repo_path)
        files, capped = list_repository_files(repo_path, max_files)
    else:
        files, capped = list_repository_files(repo_path, max_files)
        fingerprint = _fingerprint_files(repo_path, files)
    index = _build_index(repo_path, files, capped, fingerprint, max_files)
    cache_info["fingerprint"] = fingerprint["fingerprint"][:16]
    cache_info["strategy"] = fingerprint["strategy"]
    if cache_problem:
        cache_info["note"] = cache_problem

    if use_cache:
        try:
            atomic_write_json(cache_file, index)
            cache_info["written"] = True
        except TutorError as exc:
            cache_info["written"] = False
            cache_info["note"] = f"cache not written: {exc}"
    return repo_path, index, cache_info


# ---------------------------------------------------------------------------
# Overviews, search and code context


def build_snapshot(repo_arg: str | Path, workspace: str | Path, cache: dict[str, Any]) -> dict[str, Any]:
    repo, index, cache_info = get_index(repo_arg, workspace, **_cache_flags(cache))
    files = [entry["path"] for entry in index["files"]]
    git = git_context(repo, log_limit=3)
    entry_points = _entry_points(repo, files, index)
    tests = _discover_tests(repo, files, index, for_path=None)
    docs = _doc_files(files)
    configs = _config_files(files, index)
    top_dirs: Counter[str] = Counter()
    for rel in files:
        top_dirs[rel.split("/", 1)[0] if "/" in rel else "."] += 1
    data = {
        "repo": {
            "name": index["repo"]["name"],
            "path": str(repo),
            "git": {
                "is_git_repo": git.get("is_git_repo"),
                "branch": git.get("branch"),
                "head": git.get("head"),
                "head_short": git.get("head_short"),
                "dirty": git.get("dirty"),
            },
        },
        "languages": index["languages"][:15],
        "frameworks": index["frameworks"][:20],
        "manifests": index["manifests"][:30],
        "entry_points": entry_points[:12],
        "top_level": [{"name": name, "files": count} for name, count in sorted(top_dirs.items(), key=lambda x: (-x[1], x[0]))[:25]],
        "test_overview": {
            "test_files": len(tests["test_files"]),
            "frameworks": tests["frameworks"],
            "suggested_commands": tests["suggested_commands"],
        },
        "documentation": docs[:15],
        "config_files": configs[:25],
        "stats": {
            "file_count": index["file_count"],
            "total_bytes": index["total_bytes"],
            "symbols_indexed": len(index["symbols"]),
            "capped": index["capped"],
            "skipped": index["skipped"],
            "symbol_method": index["symbol_method"],
        },
    }
    return {
        "schema": "repo-snapshot/v1",
        "data": data,
        "_meta": {"cache": cache_info, "retrieval_level": "L1-overview"},
    }


def _doc_files(files: list[str]) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    for rel in files:
        name = Path(rel).name
        lower = name.lower()
        if lower.startswith("readme") or lower in {"contributing.md", "changelog.md", "history.md", "architecture.md", "security.md"}:
            docs.append({"path": rel, "kind": "root-documentation"})
        elif rel.startswith("docs/") and Path(rel).suffix.lower() in DOC_EXTENSIONS:
            docs.append({"path": rel, "kind": "docs"})
    # Root docs before nested docs; keep deterministic.
    docs.sort(key=lambda item: (0 if "/" not in item["path"] else 1, item["path"]))
    return docs


def _config_files(files: list[str], index: dict[str, Any]) -> list[str]:
    manifest_paths = {item["path"] for item in index["manifests"]}
    configs: list[str] = []
    for rel in files:
        name = Path(rel).name
        suffix = Path(rel).suffix.lower()
        in_ci = rel.startswith(".github/workflows/") or rel in {".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile"}
        root_config = "/" not in rel and (name in CONFIG_NAMES or suffix in CONFIG_EXTENSIONS)
        if in_ci or root_config or (rel.startswith(".github/") and suffix in {".yml", ".yaml"}):
            if rel not in manifest_paths:
                configs.append(rel)
    return configs


def _entry_points(repo: Path, files: list[str], index: dict[str, Any]) -> list[dict[str, str]]:
    reasons: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(path: str, reason: str) -> None:
        if path not in seen:
            seen.add(path)
            reasons.append({"path": path, "reason": reason, "confidence": "heuristic"})

    names = {
        "main.py",
        "app.py",
        "manage.py",
        "wsgi.py",
        "asgi.py",
        "index.js",
        "index.ts",
        "index.tsx",
        "server.js",
        "server.ts",
        "app.js",
        "app.ts",
        "main.go",
        "main.rs",
        "lib.rs",
        "main.java",
        "main.c",
        "main.cpp",
        "program.cs",
    }
    for rel in files:
        name = Path(rel).name
        if name in names:
            add(rel, "conventional entry-point filename")
        elif re.match(r"^cmd/[^/]+/main\.go$", rel):
            add(rel, "Go cmd/<name>/main.go convention")
    package = repo / "package.json"
    if package.is_file() and not package.is_symlink():
        try:
            if package.stat().st_size <= 512 * 1024:
                data = json.loads(package.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    for field in ("main", "module", "bin"):
                        value = data.get(field)
                        values = [value] if isinstance(value, str) else list(value.values()) if isinstance(value, dict) else []
                        for candidate in values:
                            if isinstance(candidate, str):
                                rel = candidate.lstrip("./")
                                if rel in files:
                                    add(rel, f"package.json {field}")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            pass
    return reasons


def _test_path(rel: str) -> bool:
    lower = rel.lower()
    name = Path(rel).name.lower()
    if any(part in {"test", "tests", "__tests__", "spec", "specs", "e2e", "integration-tests"} for part in lower.split("/")[:-1]):
        return True
    patterns = (
        r"^test_.*\.py$",
        r"^.*_test\.py$",
        r"^.*\.test\.[cm]?[jt]sx?$",
        r"^.*\.spec\.[cm]?[jt]sx?$",
        r"^.*_test\.go$",
        r"^.*tests?\.(java|kt)$",
        r"^.*_spec\.rb$",
        r"^.*test\.php$",
        r"^.*Tests?\.cs$",
        r"^.*Tests?\.swift$",
        r"^test_.*\.(c|cc|cpp)$",
    )
    return any(re.match(pattern, name) for pattern in patterns)


def _discover_tests(repo: Path, files: list[str], index: dict[str, Any], for_path: str | None) -> dict[str, Any]:
    test_files = [rel for rel in files if _test_path(rel)]
    related: list[dict[str, Any]] = []
    if for_path:
        normalized = for_path.replace("\\", "/").lstrip("./")
        stem = Path(normalized).stem
        candidates = [stem]
        if stem.startswith("test_"):
            candidates.append(stem[5:])
        if stem.endswith("_test"):
            candidates.append(stem[:-5])
        for rel in test_files:
            if rel == normalized:
                continue
            test_stem = Path(rel).stem.lower()
            if any(candidate.lower() in {"", "index", "main", "__init__"} for candidate in candidates):
                continue
            if any(candidate.lower() in test_stem or test_stem in candidate.lower() for candidate in candidates):
                related.append({"path": rel, "basis": "filename similarity (heuristic)"})
        # Also find tests whose source mentions the target module stem.
        for rel in test_files:
            if any(item["path"] == rel for item in related):
                continue
            stem_l = stem.lower()
            if len(stem_l) < 3:
                continue
            full = repo / rel
            try:
                if full.stat().st_size > 512 * 1024 or full.is_symlink():
                    continue
                text = full.read_text(encoding="utf-8").lower()
            except (OSError, UnicodeDecodeError):
                continue
            if stem_l in text:
                related.append({"path": rel, "basis": "test content mentions source stem (heuristic)"})

    frameworks: list[str] = []
    declared_names = {dep["name"].lower().split("/")[-1] for dep in index["dependencies"]}
    for dep in index["dependencies"]:
        raw = dep["name"].lower()
        if raw in TEST_FRAMEWORK_SIGNALS:
            frameworks.append(TEST_FRAMEWORK_SIGNALS[raw])
        if raw.split("/")[-1] in TEST_FRAMEWORK_SIGNALS:
            frameworks.append(TEST_FRAMEWORK_SIGNALS[raw.split("/")[-1]])
    file_texts: list[str] = []
    signals = {
        "pytest": ("import pytest", "from pytest", "pytest"),
        "unittest": ("import unittest", "from unittest"),
        "Jest": ("jest.", "@jest/"),
        "Vitest": ("vitest", "from 'vitest'", 'from "vitest"'),
        "Go test": ("testing.T", "*testing.T"),
        "RSpec": ("RSpec.describe",),
        "JUnit": ("org.junit", "@Test"),
        "PHPUnit": ("PHPUnit",),
        "xUnit": ("[Fact]", "[Theory]"),
    }
    for rel in test_files[:300]:
        full = repo / rel
        try:
            if full.stat().st_size > 256 * 1024 or full.is_symlink():
                continue
            file_texts.append(full.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
    joined = "\n".join(file_texts)
    for label, needles in signals.items():
        if any(needle in joined for needle in needles):
            frameworks.append(label)
    # Commands are suggestions only; they are never executed by this toolkit.
    commands: list[str] = []
    package = repo / "package.json"
    if package.is_file() and not package.is_symlink():
        try:
            data = json.loads(package.read_text(encoding="utf-8"))
            scripts = data.get("scripts", {}) if isinstance(data, dict) else {}
            if isinstance(scripts, dict):
                if "test" in scripts:
                    commands.append("npm test")
                for script in ("test:unit", "test:integration", "e2e"):
                    if script in scripts:
                        commands.append(f"npm run {script}")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            pass
    if any(Path(item["path"]).name == "go.mod" for item in index["manifests"]):
        commands.append("go test ./...")
    if any(Path(item["path"]).name == "Cargo.toml" for item in index["manifests"]):
        commands.append("cargo test")
    if "pytest" in [f.lower() for f in frameworks] or any(dep["name"].lower() == "pytest" for dep in index["dependencies"]) or any(Path(rel).name in {"pytest.ini", "conftest.py"} or rel.endswith("/conftest.py") for rel in files):
        commands.append("python -m pytest")
    if any(Path(item["path"]).name == "pom.xml" for item in index["manifests"]):
        commands.append("mvn test")
    if any(item["ecosystem"] == "gradle" for item in index["manifests"]):
        commands.append("./gradlew test")
    if any(item["ecosystem"] == "bundler" for item in index["manifests"]):
        commands.append("bundle exec rspec")
    if "JUnit" in frameworks or "xUnit" in frameworks:
        commands.append("run the project's configured .NET/Java test task")
    # Deduplicate while preserving order.
    frameworks = list(dict.fromkeys(frameworks))
    commands = list(dict.fromkeys(commands))
    return {
        "test_files": test_files,
        "related_tests": related,
        "frameworks": frameworks,
        "suggested_commands": commands,
        "note": "Commands are suggestions only; the toolkit never executes tests or project scripts.",
    }


def search_files(
    repo: Path,
    index: dict[str, Any],
    query: str,
    *,
    literal: bool = False,
    ignore_case: bool = False,
    glob: str | None = None,
    max_results: int = 50,
) -> tuple[list[dict[str, Any]], str]:
    if not query:
        raise TutorError("search query must not be empty")
    max_results = max(1, min(max_results, 500))
    allowed: dict[str, dict[str, Any]] = {entry["path"]: entry for entry in index["files"]}
    matches: list[dict[str, Any]] = []
    engine = "python"

    def allowed_file(rel: str) -> bool:
        rel = rel[2:] if rel.startswith("./") else rel
        if rel not in allowed:
            return False
        if glob and not (fnmatch.fnmatch(rel, glob) or fnmatch.fnmatch(Path(rel).name, glob)):
            return False
        entry = allowed[rel]
        return entry.get("bytes", 0) <= MAX_INDEX_FILE_BYTES

    if which("rg") and index["file_count"] > 0:
        args = [
            "rg",
            "--json",
            "--line-number",
            "--column",
            "--color",
            "never",
            "--no-messages",
            "--max-count",
            "5",
            "--max-columns",
            "320",
            "--max-columns-preview",
            "--max-filesize",
            "512K",
        ]
        if literal:
            args.append("--fixed-strings")
        if ignore_case:
            args.append("--ignore-case")
        for excluded in ("node_modules", "vendor", ".git", "dist", "build", "target", ".venv", "venv", "__pycache__", ".learning"):
            args.extend(["--glob", f"!**/{excluded}/**"])
        if glob:
            args.extend(["--glob", glob])
        args.extend(["-e", query, "."])
        try:
            cp = run_process(args, cwd=repo, timeout=30)
        except TutorError:
            cp = None
        if cp is not None and cp.returncode in (0, 1):
            parsed: list[dict[str, Any]] = []
            for raw_line in cp.stdout.splitlines():
                try:
                    event = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue
                if event.get("type") != "match":
                    continue
                data = event.get("data", {})
                rel = (data.get("path") or {}).get("text", "")
                if rel.startswith("./"):
                    rel = rel[2:]
                if not allowed_file(rel):
                    continue
                line_no = data.get("line_number")
                text = (data.get("lines") or {}).get("text", "").rstrip("\r\n")
                submatches = data.get("submatches") or []
                column = (submatches[0].get("start", 0) + 1) if submatches else 1
                parsed.append(
                    {
                        "file": rel,
                        "line": line_no,
                        "column": column,
                        "text": clip_text(text, 240),
                    }
                )
            parsed.sort(key=lambda m: (str(m["file"]), m["line"] or 0, m["column"] or 0))
            matches = parsed[:max_results]
            engine = "ripgrep"
            return matches, engine

    # Python fallback: deterministic scan over the indexed files.
    try:
        pattern = re.compile(re.escape(query) if literal else query, re.IGNORECASE if ignore_case else 0)
    except re.error as exc:
        raise TutorError(f"invalid regular expression: {exc}") from exc
    for entry in index["files"]:
        rel = entry["path"]
        if not allowed_file(rel):
            continue
        if entry.get("language") not in INDEXED_LANGUAGES and "language" in entry:
            # The index stores docs/manifests too; allow text-like entries.
            if entry.get("language") not in {"Markdown", "JSON", "YAML", "TOML", "XML", "HTML", "Dockerfile", "Make", "CMake", "Procfile", "SQL", "Protobuf", None}:
                continue
        full = repo / rel
        try:
            if full.stat().st_size > MAX_INDEX_FILE_BYTES:
                continue
            text = full.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            for m in pattern.finditer(line):
                matches.append(
                    {
                        "file": rel,
                        "line": line_no,
                        "column": m.start() + 1,
                        "text": clip_text(line, 240),
                    }
                )
                if len(matches) >= max_results:
                    return matches, engine
    return matches, engine


def build_map(repo_arg: str | Path, workspace: str | Path, cache: dict[str, Any]) -> dict[str, Any]:
    repo, index, cache_info = get_index(repo_arg, workspace, **_cache_flags(cache))
    files = [entry["path"] for entry in index["files"]]
    dir_stats: dict[str, dict[str, Any]] = {}

    def add_dir(rel: str, language: str | None) -> None:
        parts = rel.split("/")
        for depth in range(1, min(len(parts), 3)):
            directory = "/".join(parts[:depth])
            stat = dir_stats.setdefault(directory, {"path": directory, "files": 0, "languages": Counter()})
            stat["files"] += 1
            if language:
                stat["languages"][language] += 1

    for entry in index["files"]:
        add_dir(entry["path"], entry.get("language"))

    def role_guess(path: str) -> str:
        name = path.split("/")[-1].lower()
        if name in {"tests", "test", "__tests__", "spec", "specs", "e2e"} or name.endswith("-tests"):
            return "tests"
        if name in {"docs", "doc", "documentation"}:
            return "documentation"
        if name in {"src", "lib", "app", "internal", "pkg", "packages", "cmd", "core", "services", "api", "server", "client", "web", "frontend", "backend"}:
            return "likely source / subsystem boundary"
        if name in {"scripts", "tools", "bin"}:
            return "tooling / automation"
        if name in {".github", "deploy", "deployment", "infra", "infrastructure", "terraform", "k8s", "helm", "docker"}:
            return "infrastructure / configuration"
        if name in {"examples", "example", "samples", "fixtures"}:
            return "examples / fixtures"
        return "directory (role not inferred)"

    directories: list[dict[str, Any]] = []
    for path, stat in sorted(dir_stats.items(), key=lambda item: (-item[1]["files"], item[0])):
        languages = [lang for lang, _ in sorted(stat["languages"].items(), key=lambda x: (-x[1], x[0]))[:4]]
        directories.append({"path": path, "files": stat["files"], "languages": languages, "role_guess": role_guess(path)})

    boundaries = [d for d in directories if d["role_guess"] == "likely source / subsystem boundary"][:20]
    tests = _discover_tests(repo, files, index, for_path=None)
    data = {
        "repo": {"name": index["repo"]["name"], "path": str(repo)},
        "directories": directories[:40],
        "likely_boundaries": boundaries,
        "entry_points": _entry_points(repo, files, index)[:15],
        "config_files": _config_files(files, index)[:20],
        "test_files": tests["test_files"][:20],
        "documentation": _doc_files(files)[:20],
        "conventions": {"symbol_extraction": index["symbol_method"], "role_guesses": "heuristic"},
    }
    return {
        "schema": "repo-map/v1",
        "data": data,
        "_meta": {"cache": cache_info, "retrieval_level": "L1-overview"},
    }


def build_symbols(
    repo_arg: str | Path,
    workspace: str | Path,
    cache: dict[str, Any],
    query: str | None = None,
    kind: str | None = None,
    file_filter: str | None = None,
    limit: int = 80,
) -> dict[str, Any]:
    repo, index, cache_info = get_index(repo_arg, workspace, **_cache_flags(cache))
    symbols = index["symbols"]
    total = len(symbols)
    if query:
        needle = query.lower()
        symbols = [s for s in symbols if needle in s["name"].lower()]
    if kind:
        symbols = [s for s in symbols if s["kind"] == kind]
    if file_filter:
        normalized = file_filter.replace("\\", "/")
        symbols = [s for s in symbols if normalized in s["file"]]
    symbols = sorted(symbols, key=lambda s: (s["file"], s["line"], s["name"]))
    limit = max(1, min(limit, 500))
    shown = symbols[:limit]
    data = {
        "repo": {"name": index["repo"]["name"], "path": str(repo)},
        "symbols": shown,
        "total_matching": len(symbols),
        "total_indexed": total,
        "method": index["symbol_method"],
        "note": "Symbol definitions use language-aware heuristics, not compiler-grade parsing.",
    }
    return {
        "schema": "repo-symbols/v1",
        "data": data,
        "_meta": {"cache": cache_info, "retrieval_level": "L2-targeted"},
    }


def build_context(
    repo_arg: str | Path,
    workspace: str | Path,
    cache: dict[str, Any],
    symbol: str,
    file_filter: str | None = None,
    before: int = 2,
    after: int | None = None,
    include_refs: bool = True,
    ref_limit: int = 6,
) -> dict[str, Any]:
    repo, index, cache_info = get_index(repo_arg, workspace, **_cache_flags(cache))
    if not symbol:
        raise TutorError("symbol must not be empty")
    candidates = [s for s in index["symbols"] if s["name"] == symbol]
    if not candidates:
        candidates = [s for s in index["symbols"] if symbol.lower() in s["name"].lower()]
    if file_filter:
        normalized = file_filter.replace("\\", "/")
        filtered = [s for s in candidates if normalized in s["file"]]
        if filtered:
            candidates = filtered
    if not candidates:
        raise TutorError(f"symbol not found in index: {symbol}" + (f" (file filter: {file_filter})" if file_filter else ""))
    before = max(0, min(before, 12))
    contexts: list[dict[str, Any]] = []
    seen_defs: set[tuple[str, int]] = set()
    for entry in sorted(candidates, key=lambda s: (s["file"], s["line"]))[:3]:
        key = (entry["file"], entry["line"])
        if key in seen_defs:
            continue
        seen_defs.add(key)
        full = repo / entry["file"]
        try:
            text = full.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise TutorError(f"cannot read {entry['file']}: {exc}") from exc
        lines = text.splitlines()
        start = max(0, entry["line"] - 1)
        end = entry.get("end_line") or entry["line"]
        end = max(start, min(len(lines) - 1, end - 1))
        if after is not None:
            end = max(start, min(len(lines) - 1, end + max(0, after)))
        end = min(end, start + 100)
        excerpt_start = max(0, start - before)
        excerpt = "\n".join(lines[excerpt_start : end + 1])
        contexts.append(
            {
                "symbol": entry["name"],
                "kind": entry["kind"],
                "file": entry["file"],
                "start_line": excerpt_start + 1,
                "end_line": end + 1,
                "definition_line": entry["line"],
                "code": excerpt,
                "method": "heuristic block boundaries; verify against source",
            }
        )
    refs: list[dict[str, Any]] = []
    if include_refs:
        try:
            found, engine = search_files(
                repo,
                index,
                re.escape(symbol),
                literal=False,
                max_results=ref_limit * 4,
            )
        except TutorError:
            found, engine = [], "python"
        defs = {(entry["file"], entry["definition_line"]) for entry in contexts}
        for match in found:
            if (match["file"], match["line"]) in defs:
                continue
            # Ignore definition-like lines; references are call/use context.
            if re.search(rf"\b(?:def|class|func|function|fn|struct|interface|type)\s+{re.escape(symbol)}\b", match["text"]):
                continue
            refs.append(match)
            if len(refs) >= ref_limit:
                break
    data = {
        "repo": {"name": index["repo"]["name"], "path": str(repo)},
        "contexts": contexts,
        "references": refs,
        "reference_note": "References are textual matches, not resolved compiler references.",
    }
    return {
        "schema": "repo-context/v1",
        "data": data,
        "_meta": {"cache": cache_info, "retrieval_level": "L3-exact-context"},
    }


def build_dependencies(
    repo_arg: str | Path,
    workspace: str | Path,
    cache: dict[str, Any],
    file_filter: str | None = None,
) -> dict[str, Any]:
    repo, index, cache_info = get_index(repo_arg, workspace, **_cache_flags(cache))
    declarations = index["dependencies"]
    if file_filter:
        normalized = file_filter.replace("\\", "/")
        declarations = [d for d in declarations if normalized in d["source"]]
    manifests = index["manifests"]
    if file_filter:
        manifests = [m for m in manifests if file_filter.replace("\\", "/") in m["path"]]
    # Summarize external imports heuristically, without claiming resolution.
    external_roots: Counter[str] = Counter()
    internal_lookup = {entry["path"]: entry["path"] for entry in index["files"]}
    internal_edges: list[dict[str, str]] = []
    for source, imports in index["imports"].items():
        if file_filter and file_filter.replace("\\", "/") not in source:
            continue
        for imported in imports:
            root = imported.split("/")[0] if not imported.startswith(".") else imported
            external_roots[root] += 1
            if imported.startswith("."):
                base = Path(source).parent
                for candidate in (
                    imported[2:] if imported.startswith("./") else imported,
                ):
                    resolved = (base / candidate).as_posix()
                    for ext in ("", ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".rb", ".php"):
                        if resolved + ext in internal_lookup:
                            internal_edges.append(
                                {
                                    "from": source,
                                    "to": resolved + ext,
                                    "import": imported,
                                    "basis": "relative import + path heuristic",
                                }
                            )
                            break
    data = {
        "repo": {"name": index["repo"]["name"], "path": str(repo)},
        "manifests": manifests[:40],
        "declared": declarations[:200],
        "declaration_total": len(declarations),
        "frameworks": index["frameworks"][:25],
        "import_summary": {
            "method": "heuristic import extraction",
            "top_roots": [{"root": root, "occurrences": count} for root, count in external_roots.most_common(20)],
            "internal_edges_sample": internal_edges[:25],
            "internal_edge_count_sample": len(internal_edges),
        },
        "verification_note": "Parsed manifests are declarative facts; framework and import relationships are heuristics.",
    }
    return {
        "schema": "repo-dependencies/v1",
        "data": data,
        "_meta": {"cache": cache_info, "retrieval_level": "L2-targeted"},
    }


def build_tests(
    repo_arg: str | Path,
    workspace: str | Path,
    cache: dict[str, Any],
    for_path: str | None = None,
) -> dict[str, Any]:
    repo, index, cache_info = get_index(repo_arg, workspace, **_cache_flags(cache))
    files = [entry["path"] for entry in index["files"]]
    discovered = _discover_tests(repo, files, index, for_path=for_path)
    data = {
        "repo": {"name": index["repo"]["name"], "path": str(repo)},
        "for_source": for_path,
        "test_files": discovered["test_files"][:80],
        "test_file_count": len(discovered["test_files"]),
        "related_tests": discovered["related_tests"][:30],
        "frameworks": discovered["frameworks"],
        "suggested_commands": discovered["suggested_commands"],
        "note": discovered["note"],
    }
    return {
        "schema": "repo-tests/v1",
        "data": data,
        "_meta": {"cache": cache_info, "retrieval_level": "L2-targeted"},
    }


def _cache_flags(cache: dict[str, Any]) -> dict[str, Any]:
    # CLI-provided cache control is transported under _cache_options.
    return cache.get("_cache_options", {})


# ---------------------------------------------------------------------------
# Acquisition


_REMOTE_RE = re.compile(r"^(?:https?://|ssh://|git://|file://|git@[^:]+:).+$")


def acquire_repository(source: str, dest: str | None = None, name: str | None = None) -> dict[str, Any]:
    """Acquire a local repository or clone a public remote into a new directory."""
    if not source:
        raise TutorError("source must not be empty")
    local_candidate = Path(source).expanduser()
    is_remote = (not local_candidate.exists()) and (bool(_REMOTE_RE.match(source)) or source.endswith(".git"))
    if not is_remote:
        repo = _validate_repo(source)
        git = git_context(repo, log_limit=1)
        return {
            "schema": "repo-acquire/v1",
            "data": {
                "kind": "local",
                "path": str(repo),
                "name": name or repo.name,
                "commit": git.get("head") if git.get("is_git_repo") else None,
                "branch": git.get("branch") if git.get("is_git_repo") else None,
                "source_url": None,
                "note": "Existing local repository used in place; nothing was copied or modified.",
            },
        }
    if not dest:
        raise TutorError("--dest is required when acquiring a remote repository")
    dest_path = Path(dest).expanduser()
    if dest_path.exists():
        raise TutorError(f"destination already exists; refusing to overwrite: {dest_path}")
    if not which("git"):
        raise TutorError("git is not available; cannot clone a remote repository")
    if dest_path.parent.exists() is False:
        raise TutorError(f"destination parent directory does not exist: {dest_path.parent}")
    default_name = name or source.rstrip("/").split("/")[-1].removesuffix(".git") or "repository"
    if not re.match(r"^[A-Za-z0-9_.-]+$", default_name):
        raise TutorError("repository name contains unsupported characters")
    command = [
        "git",
        "-c",
        "core.hooksPath=/dev/null",
        "clone",
        "--depth",
        "1",
        "--no-tags",
        "--",
        source,
        str(dest_path),
    ]
    cp = run_process(command, cwd=dest_path.parent, timeout=180)
    if cp.returncode != 0:
        # A failed clone may leave a partial directory; never delete it
        # automatically because that could remove user data.
        detail = clip_text(cp.stderr.strip() or cp.stdout.strip() or "git clone failed", 600)
        raise TutorError(f"clone failed (exit {cp.returncode}): {detail}")
    git = git_context(dest_path.resolve(), log_limit=1)
    result = {
        "schema": "repo-acquire/v1",
        "data": {
            "kind": "remote",
            "path": str(dest_path.resolve()),
            "name": default_name,
            "commit": git.get("head"),
            "branch": git.get("branch"),
            "source_url": source,
            "note": "Shallow clone created in a new directory; repository code was not executed.",
        },
    }
    return result
