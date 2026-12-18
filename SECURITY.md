# Security Policy

## Supported versions

YapGPT is an instruction-based Agent Skill plus optional local scripts. Security fixes are provided on the latest released version.

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |
| Older | No |

## Reporting a vulnerability

Please do not disclose security issues in public issues, discussions, or pull requests. Use GitHub's private vulnerability reporting for this repository if available, or contact the maintainer privately through the contact options on [NiceGuy909's GitHub profile](https://github.com/NiceGuy909). Include:

- A description of the issue and its impact.
- Steps to reproduce, with the affected command or Skill instruction.
- The Python version, operating system, and host agent behaviour if relevant.
- Any suggested mitigation.

You should receive an acknowledgement as soon as practical. Please allow time for a fix and release before public disclosure.

## Scope and design boundaries

The project's security model assumes repository content and agent inputs are untrusted:

- `scripts/tutor.py repo` utilities inspect files, manifests, and Git metadata as data. They never execute repository code, project scripts, package managers, builds, or tests.
- `repo acquire` only shallow-clones a public remote into a destination that must not already exist; it does not copy or modify an existing local repository.
- The optional scripts perform no network requests of their own (Git clone, when explicitly invoked, uses the host's `git` configuration and credentials).
- Persisted `.learning/` notes and exported Learning Passports may contain source excerpts or learner information. Treat them as sensitive as the repository and conversation they came from, and do not commit `.learning/` to version control.
- The Skill never asks to bypass host permissions, expand tool access, or install dependencies. If a host lacks file or script access, the documented fallback is manual work without persistence or scripts.

## Out of scope

- Vulnerabilities in third-party hosts, models, Git, ripgrep, or operating systems.
- Prompt-injection content embedded in untrusted repositories that a host agent fails to treat as untrusted data. Safer handling by the host is outside this project's control, but reports of Skill wording that encourages unsafe trust are welcome.
- Denial of service from intentionally enormous local directories beyond documented `--max-files` and budget limits, unless a practical guardrail is missing.
