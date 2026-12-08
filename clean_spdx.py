
#!/usr/bin/env python3
"""
AMCO SPDX Header Cleaner

Removes the standardized AMCO GPL-2.0-or-later header
from Python source files.

Safety:
- Dry-run by default.
- Only processes .py files.
- Requires the expected AMCO GPL header signature.
- Preserves shebangs and encoding declarations.
- Preserves original line endings.
- Skips headers containing recognized tooling directives.
- Does not modify files that fail validation.
"""

import argparse
import os
import re
from pathlib import Path


IGNORE_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    ".idea",
    ".vscode",
}

# The exact SPDX identifier used by the AMCO repository.
SPDX_MARKER = re.compile(
    rb"SPDX-License-Identifier:\s*GPL-2\.0-or-later",
    re.IGNORECASE,
)

# Require the expected AMCO/GPL header characteristics.
REQUIRED_HEADER_MARKERS = (
    b"Copyright",
    b"GNU General Public License",
    b"gnu.org/licenses",
)

# Preserve Python interpreter and tooling directives.
PROTECTED_DIRECTIVES = re.compile(
    rb"""
    \b(?:
        coding\s*[:=] |
        type:\s*ignore |
        noqa |
        pylint |
        pyright |
        mypy |
        ruff |
        isort |
        pragma: |
        coverage: |
        pyre |
        fmt: |
        cython
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

ENCODING_COOKIE = re.compile(
    rb"coding[:=]\s*[-\w.]+"
)


def line_content(line: bytes) -> bytes:
    """Return a line without its newline characters."""
    return line.rstrip(b"\r\n")


def get_preserved_prefix(lines: list[bytes]) -> int:
    """Identify shebang and Python encoding declaration lines."""
    preserved = set()

    if lines and lines[0].startswith(b"#!"):
        preserved.add(0)

    for index, line in enumerate(lines[:2]):
        if ENCODING_COOKIE.search(line):
            preserved.add(index)

    # The prefix must be contiguous.
    prefix = 0
    while prefix in preserved:
        prefix += 1

    return prefix


def strip_spdx_header(content: bytes):
    """
    Remove a validated leading AMCO GPL header.

    Returns:
        (updated_content, status)
    """
    lines = content.splitlines(keepends=True)

    if not lines:
        return content, "empty"

    prefix = get_preserved_prefix(lines)

    if prefix >= len(lines):
        return content, "no_header"

    first_line = line_content(lines[prefix])

    if not SPDX_MARKER.search(first_line):
        return content, "no_header"

    # Collect the contiguous leading Python comment block.
    end = prefix

    while end < len(lines):
        current = line_content(lines[end])

        if not current.lstrip().startswith(b"#"):
            break

        end += 1

    header_lines = lines[prefix:end]
    header = b"".join(header_lines)

    # Confirm this is the expected AMCO GPL header.
    if not all(marker in header for marker in REQUIRED_HEADER_MARKERS):
        return content, "unrecognized_header"

    # Never remove blocks containing recognized tooling directives.
    if PROTECTED_DIRECTIVES.search(header):
        return content, "protected_directive"

    # Remove the header and its separator blank lines.
    remainder = lines[end:]

    while remainder and not line_content(remainder[0]).strip():
        remainder.pop(0)

    updated = b"".join(lines[:prefix] + remainder)

    if updated == content:
        return content, "unchanged"

    return updated, "cleaned"


def process_directory(root: Path, dry_run: bool = True):
    cleaned = 0
    skipped = 0
    errors = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in IGNORE_DIRS
        )

        for filename in sorted(filenames):
            file_path = Path(dirpath) / filename

            if file_path.suffix.lower() != ".py":
                continue

            # Avoid modifying symlink targets.
            if file_path.is_symlink():
                continue

            try:
                original = file_path.read_bytes()
                updated, status = strip_spdx_header(original)

                if status == "cleaned":
                    cleaned += 1

                    if dry_run:
                        print(f"[DRY RUN] Would clean: {file_path}")
                    else:
                        file_path.write_bytes(updated)
                        print(f"[CLEANED] {file_path}")

                elif status in {
                    "protected_directive",
                    "unrecognized_header",
                }:
                    skipped += 1
                    print(f"[SKIPPED: {status}] {file_path}")

            except OSError as exc:
                errors += 1
                print(f"[ERROR] {file_path}: {exc}")

    mode = "Dry run complete" if dry_run else "Cleanup complete"

    print(f"\n{mode}")
    print(f"Files {'that would be ' if dry_run else ''}cleaned: {cleaned}")
    print(f"Files skipped: {skipped}")
    print(f"Errors: {errors}")


def main():
    parser = argparse.ArgumentParser(
        description="Safely remove AMCO GPL SPDX headers."
    )

    parser.add_argument(
        "root",
        nargs="?",
        default=".",
        help="Project root directory (default: current directory)",
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply changes instead of performing a dry run.",
    )

    args = parser.parse_args()

    root = Path(args.root).resolve()

    if not root.is_dir():
        parser.error(f"Not a valid directory: {root}")

    process_directory(root, dry_run=not args.apply)


if __name__ == "__main__":
    main()
