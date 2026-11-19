#!/usr/bin/env python3
"""Consistency checks for the applied-ai-audit repository.

Standard library only. Runs from any working directory: the repository root is
resolved from this file's location.

Checks:
  1. Each integration file is "---\\n" + frontmatter + "\\n---\\n" + "\\n" + the
     full prompt (prompts/applied-ai-audit.md), byte for byte, and its
     frontmatter is exactly the expected "key: value" lines, in order.
  2. No em dash (U+2014) in any text file of the repository.
  3. No UTF-8 BOM and no CR character in any text file.
  4. scripts/install.sh passes "bash -n".
  5. The prompt has exactly 7 pillar headings and 29 checklist bullets
     (5/5/5/4/4/3/3 per pillar).

Usage:
  python3 scripts/check_repo.py            run every check
  python3 scripts/check_repo.py --write    regenerate the three integration
                                           files from their current frontmatter
                                           and the prompt, then run every check

Exit status: 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import difflib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMPT = "prompts/applied-ai-audit.md"
INSTALLER = "scripts/install.sh"

# Integration file -> its complete frontmatter, as ordered "key: value" pairs.
# No other key is allowed.
INTEGRATIONS: dict[str, dict[str, str]] = {
    "integrations/claude-code/audit-ai.md": {
        "description": "Run a 7-pillar Applied AI and Database architecture audit on this codebase",
    },
    "integrations/cursor/applied-ai-audit.mdc": {
        "description": "Universal Applied AI and Database architectural audit checklist (invoke manually)",
        "alwaysApply": "false",
    },
    "integrations/copilot/audit-ai.prompt.md": {
        "mode": "ask",
        "description": "Audit codebase and database for Applied AI production readiness",
    },
}

EXPECTED_CHECKS_PER_PILLAR = [5, 5, 5, 4, 4, 3, 3]

EM_DASH = "\u2014"
BOM = b"\xef\xbb\xbf"
SKIP_DIRS = {".git", ".venv", "__pycache__", "node_modules"}
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf",
    ".zip", ".gz", ".tgz", ".woff", ".woff2", ".pyc",
}

KEY_VALUE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*): (.*)$")
PILLAR_HEADING = re.compile(r"^#### (\d+)\. ")
CHECK_BULLET = "- **"
DIFF_LINES = 20


class CheckError(Exception):
    """A check failed; the message explains why."""


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def read_text(relpath: str) -> str:
    """Read a repository file as UTF-8 without newline translation."""
    path = ROOT / relpath
    if not path.is_file():
        raise CheckError(f"{relpath}: file not found")
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CheckError(f"{relpath}: not valid UTF-8 ({exc})") from exc


def split_frontmatter(relpath: str, text: str) -> tuple[list[str], str]:
    """Return (frontmatter lines, body after the closing --- line)."""
    if not text.startswith("---\n"):
        raise CheckError(f'{relpath}: must start with "---" followed by a newline')
    # The first "---" line after line 1 closes the frontmatter. The prompt body
    # has its own "---" rules further down, which never come first.
    end = text.find("\n---\n", 3)
    if end == -1:
        raise CheckError(f'{relpath}: no closing "---" line for the frontmatter')
    block = text[4:end]
    lines = block.split("\n") if block else []
    return lines, text[end + len("\n---\n"):]


def parse_frontmatter(relpath: str, lines: list[str]) -> dict[str, str]:
    """Minimal "key: value" parser. Rejects anything else."""
    if not lines:
        raise CheckError(f"{relpath}: empty frontmatter")
    values: dict[str, str] = {}
    for number, line in enumerate(lines, start=2):
        match = KEY_VALUE.match(line)
        if not match:
            raise CheckError(f'{relpath}:{number}: malformed frontmatter line {line!r} (expected "key: value")')
        key, value = match.group(1), match.group(2).strip()
        if not value:
            raise CheckError(f"{relpath}:{number}: empty value for {key!r}")
        if key in values:
            raise CheckError(f"{relpath}:{number}: duplicate key {key!r}")
        values[key] = value
    return values


def first_diff_lines(expected: str, actual: str, actual_name: str) -> str:
    diff = difflib.unified_diff(
        expected.splitlines(keepends=True),
        actual.splitlines(keepends=True),
        fromfile=f"expected (blank line + {PROMPT})",
        tofile=f"{actual_name} (after frontmatter)",
        n=2,
    )
    lines = [line.rstrip("\n") for line in diff]
    shown = lines[:DIFF_LINES]
    if len(lines) > DIFF_LINES:
        shown.append(f"... ({len(lines) - DIFF_LINES} more diff lines)")
    return "\n".join(shown)


def check_integrations() -> list[str]:
    prompt = read_text(PROMPT)
    errors: list[str] = []
    for relpath, required in INTEGRATIONS.items():
        try:
            text = read_text(relpath)
            lines, body = split_frontmatter(relpath, text)
            values = parse_frontmatter(relpath, lines)
        except CheckError as exc:
            errors.append(str(exc))
            continue
        frontmatter_errors: list[str] = []
        for key, expected in required.items():
            if key not in values:
                frontmatter_errors.append(f"{relpath}: missing frontmatter key {key!r}")
            elif values[key] != expected:
                frontmatter_errors.append(f"{relpath}: {key} is {values[key]!r}, expected {expected!r}")
        for key in values:
            if key not in required:
                frontmatter_errors.append(
                    f"{relpath}: unexpected frontmatter key {key!r} (allowed: {', '.join(required)})"
                )
        expected_lines = [f"{key}: {value}" for key, value in required.items()]
        if not frontmatter_errors and lines != expected_lines:
            frontmatter_errors.append(
                f"{relpath}: frontmatter lines are {lines!r}, expected exactly {expected_lines!r}"
                " (check key order and trailing spaces)"
            )
        errors.extend(frontmatter_errors)
        expected_body = "\n" + prompt
        if body != expected_body:
            errors.append(
                f"{relpath}: content after the frontmatter differs from a blank line + {PROMPT}"
                " (run: python3 scripts/check_repo.py --write)\n"
                + first_diff_lines(expected_body, body, relpath)
            )
    return errors


def iter_repo_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            yield Path(dirpath) / name


def load_text_files() -> tuple[dict[str, bytes], list[str]]:
    """Return ({relpath: bytes} for text files, errors). Binary files are skipped."""
    files: dict[str, bytes] = {}
    errors: list[str] = []
    for path in iter_repo_files():
        if path.suffix.lower() in BINARY_SUFFIXES:
            continue
        data = path.read_bytes()
        if b"\x00" in data[:8192]:
            continue
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"{rel(path)}: not valid UTF-8 ({exc})")
            continue
        files[rel(path)] = data
    return files, errors


def check_em_dashes(files: dict[str, bytes]) -> list[str]:
    errors: list[str] = []
    for relpath, data in files.items():
        text = data.decode("utf-8")
        for number, line in enumerate(text.split("\n"), start=1):
            column = line.find(EM_DASH)
            if column != -1:
                count = line.count(EM_DASH)
                errors.append(f"{relpath}:{number}:{column + 1}: em dash (U+2014) x{count}; use a hyphen, colon, comma or parentheses")
    return errors


def check_bom_and_cr(files: dict[str, bytes]) -> list[str]:
    errors: list[str] = []
    for relpath, data in files.items():
        if data.startswith(BOM):
            errors.append(f"{relpath}: starts with a UTF-8 BOM")
        if b"\r" in data:
            line = data[: data.index(b"\r")].count(b"\n") + 1
            total = data.count(b"\r")
            errors.append(f"{relpath}:{line}: contains CR characters ({total} total); use LF line endings")
    return errors


def find_bash() -> str | None:
    """Locate bash. On Windows prefer Git for Windows' bash over the WSL launcher."""
    if os.name == "nt":
        git = shutil.which("git")
        if git:
            # git.exe lives in <Git>\cmd, <Git>\bin or <Git>\mingw64\bin.
            git_dir = Path(git).resolve().parent
            for git_root in (git_dir.parent, git_dir.parent.parent):
                for candidate in (git_root / "bin" / "bash.exe", git_root / "usr" / "bin" / "bash.exe"):
                    if candidate.is_file():
                        return str(candidate)
    return shutil.which("bash")


def check_installer_syntax() -> list[str]:
    if not (ROOT / INSTALLER).is_file():
        return [f"{INSTALLER}: file not found"]
    bash = find_bash()
    if not bash:
        return ["bash not found on PATH; it is needed to run 'bash -n scripts/install.sh'"]
    try:
        result = subprocess.run(
            [bash, "-n", INSTALLER],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [f"could not run {bash} -n {INSTALLER}: {exc}"]
    if result.returncode != 0:
        output = (result.stderr or result.stdout).strip()
        return [f"bash -n {INSTALLER} failed (exit {result.returncode}):\n{output}"]
    return []


def check_prompt_structure() -> list[str]:
    try:
        prompt = read_text(PROMPT)
    except CheckError as exc:
        return [str(exc)]
    pillars: list[int] = []
    per_pillar: list[int] = []
    bullets = 0
    for line in prompt.split("\n"):
        heading = PILLAR_HEADING.match(line)
        if heading:
            pillars.append(int(heading.group(1)))
            per_pillar.append(0)
        elif line.startswith(CHECK_BULLET):
            bullets += 1
            if per_pillar:
                per_pillar[-1] += 1
    errors: list[str] = []
    expected_pillars = list(range(1, len(EXPECTED_CHECKS_PER_PILLAR) + 1))
    if pillars != expected_pillars:
        errors.append(f"{PROMPT}: pillar headings are numbered {pillars}, expected {expected_pillars}")
    expected_total = sum(EXPECTED_CHECKS_PER_PILLAR)
    if bullets != expected_total:
        errors.append(f'{PROMPT}: {bullets} checklist bullets (lines starting "- **"), expected {expected_total}')
    if len(per_pillar) == len(EXPECTED_CHECKS_PER_PILLAR) and per_pillar != EXPECTED_CHECKS_PER_PILLAR:
        errors.append(f"{PROMPT}: checks per pillar are {per_pillar}, expected {EXPECTED_CHECKS_PER_PILLAR}")
    return errors


def write_integrations() -> list[str]:
    """Regenerate each integration file from its frontmatter and the prompt."""
    prompt = read_text(PROMPT)
    errors: list[str] = []
    for relpath in INTEGRATIONS:
        try:
            text = read_text(relpath)
            lines, _ = split_frontmatter(relpath, text)
            parse_frontmatter(relpath, lines)
        except CheckError as exc:
            errors.append(f"cannot regenerate: {exc}")
            continue
        new_text = "---\n" + "\n".join(lines) + "\n---\n\n" + prompt
        if new_text == text:
            print(f"  unchanged  {relpath}")
        else:
            (ROOT / relpath).write_bytes(new_text.encode("utf-8"))
            print(f"  rewrote    {relpath}")
    return errors


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(
        description="Check that the applied-ai-audit integrations, prompt and scripts are consistent.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="regenerate the integration files from their frontmatter and the prompt, then check",
    )
    args = parser.parse_args(argv)

    print(f"Repository: {ROOT}")
    if args.write:
        print(f"Regenerating integration files from {PROMPT}:")
        write_errors = write_integrations()
        if write_errors:
            for error in write_errors:
                print(f"  {error}")
            print("Regeneration failed; fix the frontmatter and run again.")
            return 1
    print()

    text_files, decode_errors = load_text_files()
    checks = [
        ("Integration files match the prompt (frontmatter + zero drift)", check_integrations),
        ("No em dash (U+2014) in text files", lambda: decode_errors + check_em_dashes(text_files)),
        ("No UTF-8 BOM and no CR in text files", lambda: check_bom_and_cr(text_files)),
        (f"bash -n {INSTALLER}", check_installer_syntax),
        ("Prompt has 7 pillars and 29 checks (5/5/5/4/4/3/3)", check_prompt_structure),
    ]

    failed = 0
    for title, check in checks:
        try:
            errors = check()
        except CheckError as exc:
            errors = [str(exc)]
        if errors:
            failed += 1
            print(f"FAIL  {title}")
            for error in errors:
                first, *rest = error.split("\n")
                print(f"      {first}")
                for line in rest:
                    print(f"          {line}")
        else:
            print(f"PASS  {title}")

    print()
    print(f"Scanned {len(text_files)} text files.")
    passed = len(checks) - failed
    if failed:
        print(f"{failed} of {len(checks)} checks failed, {passed} passed.")
        return 1
    print(f"All {len(checks)} checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
