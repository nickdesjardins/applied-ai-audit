# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-19

### Added

- `prompts/applied-ai-audit.md`: the universal audit prompt. It is read-only, classifies the project's scope before judging it (Fix Now vs Scale Later), cites `file:line` evidence, and covers 7 pillars and 29 checks. Its output is a discovery summary, a findings table, a Phase A/B/C action plan and a database summary.
- `integrations/claude-code/audit-ai.md`: Claude Code slash command, run with `/audit-ai`.
- `integrations/cursor/applied-ai-audit.mdc`: Cursor rule (`alwaysApply: false`), run by referencing `@applied-ai-audit` in chat.
- `integrations/copilot/audit-ai.prompt.md`: GitHub Copilot prompt file (`mode: ask`), run with `/audit-ai` in Copilot Chat in VS Code.
- `scripts/install.sh`: installer for one, two or all three integrations (`--claude`, `--cursor`, `--copilot`, `--all`). It copies from a local clone, or downloads when piped through `curl | bash`. It supports `--ref`, `--dir` and `--force`, checks every file before writing, and never overwrites a file that differs from the version being installed without `--force`.
- `scripts/check_repo.py`: standard-library consistency checker. It verifies that each integration is its exact frontmatter plus the exact prompt, that no text file contains an em dash, a BOM or a CR, that `bash -n` accepts the installer, and that the prompt still has 7 pillars and 29 checks. `--write` regenerates the integrations after a prompt edit.
- GitHub Actions CI: the checker, ShellCheck, and installer smoke tests for the clone path and the piped `curl | bash` path (fresh install, unchanged rerun, skipped local edit, `--force`, failed downloads).

[1.0.0]: https://github.com/nickdesjardins/applied-ai-audit/releases/tag/v1.0.0
