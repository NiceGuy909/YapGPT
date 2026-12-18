# Performance and Benchmarks

This page reports **measured character counts** and illustrative timings for the optional toolkit. It intentionally does not claim tokenizer-measured token savings.

## Measurement method

- Environment: Linux, Python 3.14.4, standard library only, local machine, 2026-12-19.
- Repository measured: this YapGPT working tree. Commands were run from the repository root with `--workspace` pointing at a fresh temporary directory and `--no-cache` for the character benchmark, so no `.learning/` state was written into the repository.
- Commands:

```bash
# Targeted symbol context (default budget 8000)
python3 scripts/tutor.py repo context export_passport --repo . --workspace /tmp/yapgpt-bench --no-cache --budget 8000

# Full-file baseline for the containing source file
wc -m scripts/tutorlib/knowledge.py
```

- Baseline for each `context` row is the full UTF-8 character count of the source file containing the target symbol, read directly in Python (`len(text)`), not the number of bytes reported by `wc -c`.
- Output characters are `len(stdout)` of the CLI JSON response, including `_meta`.
- `chars / 4` is shown only as an explicitly approximate token estimate for intuition. It is not a tokenizer measurement and should not be presented as measured token savings.

## Targeted retrieval vs. full-file baseline

| Query | Targeted output chars | Full file | Full file chars | Character reduction | Approx tokens `chars/4` (targeted / full; not tokenizer-measured) |
| --- | ---: | --- | ---: | ---: | ---: |
| `repo context export_passport` | 1,218 | `scripts/tutorlib/knowledge.py` | 74,755 | 98.4% | ~305 / ~18,689 |
| `repo context extract_symbols` | 1,900 | `scripts/tutorlib/repo.py` | 76,551 | 97.5% | ~475 / ~19,138 |
| `repo context schedule_competencies` | 5,486 | `scripts/tutorlib/retention.py` | 8,492 | 35.4% | ~1,372 / ~2,123 |

Notes:

- The first two rows show large reductions because `context` returns only the target symbol's definition/excerpt and a few nearby references instead of an entire multi-thousand-line module.
- The `schedule_competencies` row is intentionally included as a counter-example: the function is large and has many relevant references in a smaller file, so the overhead of references and JSON metadata leaves only a 35.4% character reduction. Targeted retrieval is not guaranteed to be smaller for every query; the agent can narrow references with `--ref-limit`, skip them with `--no-refs`, or read the file directly.
- Character reduction is not equivalent to token or cost reduction. Actual token counts depend on the host tokenizer and on what the agent includes in its context window outside the tool output.

## Overview outputs

| Command | Output chars (budget 12000, no cache) | Share of all repository source/text bytes |
| --- | ---: | ---: |
| `repo snapshot` | 1,208 | 99.7% fewer |
| `repo map` | 1,257 | 99.6% fewer |

The comparison baseline here is the total size of repository files (352,404 bytes at measurement time, excluding `.git`, `.learning`, and caches). Snapshot/map are orientation summaries and are not substitutes for reading the source needed to answer a specific question; the comparison only illustrates that L1 orientation does not require loading the entire repository.

## Timing

Approximate wall-clock time per CLI invocation including Python startup, measured with `time.perf_counter()` around a subprocess call on the same machine:

| Scenario | Observed time |
| --- | ---: |
| `repo snapshot`, cold no-cache (including index build) | ~146 ms |
| `repo snapshot`, warm cache | ~119 ms |
| `repo map`, warm cache | ~103 ms |
| `repo context export_passport`, no-cache | ~136 ms |
| `repo context export_passport`, warm cache | ~110 ms |
| `repo context schedule_competencies`, no-cache | ~137 ms |
| `repo context extract_symbols`, no-cache | ~136 ms |

These are single local observations, not statistical benchmarks. Warm runs still verify the repository fingerprint (Git status and changed/untracked content hashes), so larger working trees with many dirty files will cost more. Timings vary by machine, filesystem, Git state, file count, and whether ripgrep is installed.

## Budget enforcement

Character budgets are deterministic and tested:

- `_meta.budget_chars` records the requested budget; output is compact JSON plus trailing newline.
- If a response exceeds the budget, optional fields are dropped largest-first, lists are shortened, and long strings are clipped, each recorded in `_meta.omissions`.
- Protected fields that alone exceed the budget produce exit code 2 and an error message stating approximately how many characters are required.
- `estimated_tokens_approx` is computed as `ceil(output_chars / 4)` and updated during fitting; it is explicitly labeled `approx tokens = chars/4; not tokenizer-measured`.

## Reproducing

Run the benchmark yourself from a clone (use a temporary workspace to avoid creating `.learning/` in the repo):

```bash
WS=$(mktemp -d)
python3 scripts/tutor.py repo context export_passport --repo . --workspace "$WS" --no-cache --budget 8000 | wc -m
python3 - <<'PY'
from pathlib import Path
print(len(Path('scripts/tutorlib/knowledge.py').read_text(encoding='utf-8')))
PY
```

Remember `wc -m` may count a trailing newline differently depending on locale; the benchmark script used Python `len(stdout)` for output and `len(text)` for the baseline.
