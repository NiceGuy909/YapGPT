# Contributing to YapGPT

Thank you for improving YapGPT. The project is a portable Agent Skill (`adaptive-learning-tutor`) with an optional Python standard-library toolkit. Please keep it host-agnostic and dependency-light.

## Ways to contribute

- Report unclear or untested teaching behaviour, workflow routing problems, or portability gaps.
- Improve references, templates, and examples while keeping `SKILL.md` concise and selectively loaded.
- Fix bugs or add deterministic tests for scripts, validators, caching, budgets, and safety boundaries.
- Improve documentation for installation, usage, limitations, and performance.

## Ground rules

- Be respectful; follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- Do not add a dedicated agent persona, vendor/model dependency, required network access, or mandatory script execution. The Skill must remain usable without scripts and must not assume host identity or capabilities.
- Never execute untrusted repository code, project scripts, tests, or package managers inside repository-intelligence utilities. Suggested commands are output, not execution.
- Do not claim tokenizer-measured token savings. Report character counts and label `chars/4` estimates as approximate.
- Preserve user changes and never add destructive file operations without explicit confirmation.
- Keep the Python toolkit standard-library-only for supported Python versions (3.10+).

## Development setup

1. Fork and clone the repository.
2. Use Python 3.10 or newer. No package installation is needed.
3. Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

4. Optional syntax check:

```bash
python3 -m compileall -q scripts tests
```

## Making changes

- Open an issue for significant behaviour changes before implementing.
- Keep `SKILL.md` short; place detailed guidance in the appropriate file under `references/` and referenced templates in `templates/`.
- When changing persisted Markdown formats or JSON schemas, update the templates, validators, docs, and tests together. Keep earlier `*/v1` compatibility where practical.
- Add or update tests for every bug fix and feature. Tests must not rely on network access or third-party packages.
- Run the full suite before opening a pull request.
- Keep commits focused and explain the learner-visible or maintainer-visible reason in the pull request.

## Pull request checklist

- [ ] Tests pass locally (`python3 -m unittest discover -s tests -v`).
- [ ] `SKILL.md` remains concise and progressive disclosure is preserved.
- [ ] No host/model/vendor assumptions or new mandatory dependencies were introduced.
- [ ] Documentation is updated for user-visible changes.
- [ ] No untrusted repository code is executed by helpers, and no destructive actions were added.
- [ ] Performance claims distinguish measured character counts from approximate token estimates.

## Reporting security issues

Do not open a public issue for vulnerabilities or unsafe behaviour involving secrets or destructive actions. See [SECURITY.md](SECURITY.md).
