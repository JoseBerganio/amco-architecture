# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Contract: every Python file is MIT-licensed and none carries old licence wording."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ("src", "tests", "scripts")
_OLD_WORDS = ("GP" + "L", "GNU General " + "Public")
FIX = "Run: python scripts/add_spdx_headers.py"


def _python_files():
    for folder in FOLDERS:
        yield from sorted((ROOT / folder).rglob("*.py"))


def test_every_python_file_carries_the_mit_header():
    offenders = []
    for path in _python_files():
        text = path.read_text(encoding="utf-8-sig")
        if not text.strip():
            continue
        head = [line.strip() for line in text.splitlines()[:5]]
        if (
            "# SPDX-FileCopyrightText: 2026 Jose Berganio" not in head
            or "# SPDX-License-Identifier: MIT" not in head
        ):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == [], f"Missing the MIT header: {offenders}. {FIX}"


def test_no_python_file_mentions_the_old_licence():
    offenders = [
        str(path.relative_to(ROOT))
        for path in _python_files()
        if any(word in path.read_text(encoding="utf-8-sig") for word in _OLD_WORDS)
    ]
    assert offenders == [], f"Old licence wording in: {offenders}. Rewrite by hand."