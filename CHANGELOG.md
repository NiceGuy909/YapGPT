# Changelog

All notable changes to YapGPT (`adaptive-learning-tutor`) are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-19

Initial public release.

### Added

- Portable Agent Skill `adaptive-learning-tutor` with concise `SKILL.md` and selectively loaded references for teaching, scope/prerequisites, competency/adaptation, repository intelligence, and persistence/portability.
- Six inferred workflows: Interactive Learning, Repository Case Study, Practice, Contribution Readiness, Prerequisite Recovery, and Revision.
- Markdown templates for Scope Contract, dependency graph, session state, competency registry, learner profile, teaching preferences, repository map, resource map, revision queue, cheat sheet, and MEMORISE/UNDERSTAND/LOOKUP classification.
- Optional standard-library Python 3.10+ CLI `scripts/tutor.py` with `repo`, `knowledge`, and `retention` command groups.
- Read-only repository intelligence: acquisition (existing local path or shallow clone of a public remote), L1 snapshot, L1/L2 map, literal/regex search, heuristic symbols, symbol context with references, dependency/manifest inspection, test discovery, and Git context. Repository code and project tests are never executed.
- Git and file-metadata cache fingerprinting with cache hit reporting and invalidation.
- Markdown workspace initialization without overwriting existing files, deterministic validation, note indexing, DAG prerequisite ordering with cycle detection, competency summaries, resurrection/resume context, Learning Passport export and passport-based resume.
- Deterministic spaced-revision scheduling with due/upcoming queues and optional queue file writing.
- Character-budgeted JSON output with explicit omission records, protected-content errors for impossible budgets, and approximate token estimates labeled as `chars/4` rather than tokenizer measurements.
- Test suite using `unittest` only, covering metadata/structure, scope and prerequisites, competency/evidence/retention, indexing/resume/passport, repository intelligence, caching, budgets, safety, and portability.
- Documentation, GitHub Actions CI, issue templates, pull request template, contributing guide, code of conduct, security policy, and MIT license.
