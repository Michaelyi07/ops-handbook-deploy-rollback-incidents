"""G3: go-live checklist format and count check.

Asserts: at least 25 checkable `- [ ]` items; every item links back to the
handbook (back-link promise); checkbox syntax valid.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKLIST = ROOT / "docs" / "go-live-checklist.md"
MIN_ITEMS = 25

ITEM_RE = re.compile(r"^- \[ \] .+$", re.MULTILINE)


def main() -> None:
    text = CHECKLIST.read_text(encoding="utf-8")
    items = ITEM_RE.findall(text)
    errors = []
    if len(items) < MIN_ITEMS:
        errors.append(f"only {len(items)} checkable items, need >={MIN_ITEMS}")
    n_link = sum(1 for i in items if "ops-handbook.md#" in i)
    if n_link != len(items):
        errors.append(f"{len(items) - n_link} items missing handbook back-link")
    # invalid checkbox forms (e.g. "- [x]" source-side or "- []")
    bad = re.findall(r"^- \[[^\]xX ]?\]|^- \[[xX]\]", text, re.MULTILINE)
    if bad:
        errors.append(f"unexpected checked/invalid boxes in source: {bad[:3]}")

    print(f"G3 checklist: items={len(items)} (>= {MIN_ITEMS}) "
          f"with_backlink={n_link} errors={len(errors)}")
    for e in errors:
        print(f"  ERROR: {e}")
    if errors:
        sys.exit(1)
    print("G3 CHECKLIST_PASS")


if __name__ == "__main__":
    main()
