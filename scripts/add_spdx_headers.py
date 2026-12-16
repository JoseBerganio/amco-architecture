# SPDX-FileCopyrightText: 2026 Jose Berganio
# SPDX-License-Identifier: MIT

"""Make every Python file under src/, tests/ and scripts/ carry the MIT SPDX header.

    python scripts/add_spdx_headers.py          # fix files
    python scripts/add_spdx_headers.py --check  # report only; exit 1 if a file would change

An old SPDX licence identifier is replaced. Other licence wording is only listed,
because rewriting prose safely needs a human.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ("src", "tests", "scripts")
COPYRIGHT = "# SPDX-FileCopyrightText: 2026 Jose Berganio"
LICENSE_ID = "# SPDX-License-Identifier: MIT"
_SPDX_LINE = re.compile(r"^#\s*SPDX-(?:License-Identifier|FileCopyrightText):")
_WORDS = ("GP" + "L", "GNU General " + "Public")


def _compliant(lines: list[str]) -> bool:
    head = [line.strip() for line in lines[:5]]
    return COPYRIGHT in head and LICENSE_ID in head


def _fixed(text: str) -> str:
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    shebang = [lines[0]] if lines and lines[0].startswith("#!") else []
    body = lines[len(shebang):]
    body = [line for line in body[:10] if not _SPDX_LINE.match(line)] + body[10:]
    if body and body[0].strip():
        body.insert(0, "")
    return eol.join([*shebang, COPYRIGHT, LICENSE_ID, *body]) + eol


def main(argv: list[str]) -> int:
    check = "--check" in argv
    changed: list[Path] = []
    review: list[str] = []
    for folder in FOLDERS:
        for path in sorted((ROOT / folder).rglob("*.py")):
            text = path.read_bytes().decode("utf-8-sig")
            if not text.strip():
                continue
            for number, line in enumerate(text.splitlines(), start=1):
                if any(word in line for word in _WORDS):
                    review.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()[:80]}")
            if _compliant(text.splitlines()):
                continue
            changed.append(path)
            if not check:
                path.write_bytes(_fixed(text).encode("utf-8"))
    verb = "would change" if check else "changed"
    print(f"{len(changed)} file(s) {verb}.")
    for path in changed:
        print(f"  {path.relative_to(ROOT)}")
    if review:
        print("Licence wording to review by hand:")
        print("\n".join(f"  {line}" for line in review))
    return 1 if (check and changed) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))