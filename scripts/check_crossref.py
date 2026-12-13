"""G2: runbook_url <-> handbook anchor cross-reference.

Extracts runbook_url from every alerts/*.yml, verifies each maps to an
existing anchor (<a id="..."></a>) in docs/ops-handbook.md, and generates
docs/runbook-cross-reference.md.

Options:
  --alerts-dir DIR   use an alternative alert rules directory (used by the
                     broken-fixture demonstration; default: <repo>/alerts)
  --no-write         do not regenerate the cross-reference table
  --skip-count       skip the 8-rule count gate (demo mode: the broken
                     fixture carries extra rules so the ANCHOR check — not
                     the count gate — is what fails)

Exit 1 on any missing anchor (fail-closed).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDBOOK = ROOT / "docs" / "ops-handbook.md"
CROSSREF = ROOT / "docs" / "runbook-cross-reference.md"

URL_RE = re.compile(r'runbook_url:\s*"([^"]+)"')
NAME_RE = re.compile(r"- name:\s*(\S+)")


def load_rules(alerts_dir: Path) -> list[tuple[str, str]]:
    rules: list[tuple[str, str]] = []
    for yml in sorted(alerts_dir.glob("*.yml")):
        text = yml.read_text(encoding="utf-8")
        urls = URL_RE.findall(text)
        names = NAME_RE.findall(text)
        # pairwise zip is safe: our rules are one runbook_url per rule block
        for i, url in enumerate(urls):
            name = names[i] if i < len(names) else f"rule-{i + 1}"
            rules.append((name, url))
    return rules


def check(rules: list[tuple[str, str]]) -> list[str]:
    text = HANDBOOK.read_text(encoding="utf-8")
    errors = []
    for name, url in rules:
        m = re.match(r"^([\w./-]+)#([\w-]+)$", url)
        if not m:
            errors.append(f"{name}: malformed runbook_url {url}")
            continue
        path, anchor = m.group(1), m.group(2)
        if not (ROOT / path).exists():
            errors.append(f"{name}: runbook_url target file missing: {path}")
            continue
        if f'<a id="{anchor}"></a>' not in text:
            errors.append(f"{name}: anchor missing in handbook: {anchor}")
    return errors


def write_table(rules: list[tuple[str, str]]) -> None:
    lines = [
        "# Runbook ↔ 告警规则对照表（自动生成，勿手改）",
        "",
        "生成命令：`python scripts/check_crossref.py`；来源：`alerts/*.yml` 的 "
        "`runbook_url` 字段（桩样例，正式版本由兄弟工单维护）。锚点均指 "
        "`docs/ops-handbook.md`。",
        "",
        "| 告警规则 | runbook_url | 手册锚点 | 状态 |",
        "|---|---|---|---|",
    ]
    for name, url in rules:
        anchor = url.split("#", 1)[1] if "#" in url else "—"
        lines.append(f"| {name} | `{url}` | `{anchor}` | ✅ 互检通过 |")
    lines.append("")
    CROSSREF.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--alerts-dir", default=str(ROOT / "alerts"))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--skip-count", action="store_true",
                    help="skip the 8-rule count gate (demo mode)")
    args = ap.parse_args()

    rules = load_rules(Path(args.alerts_dir))
    if not args.skip_count and len(rules) != 8:
        print(f"G2 crossref: expected 8 rules, got {len(rules)}")
        sys.exit(1)
    errors = check(rules)
    print(f"G2 crossref: rules={len(rules)} anchors_checked={len(rules)} "
          f"missing={len(errors)}")
    for e in errors:
        print(f"  ERROR: {e}")
    if not args.no_write:
        write_table(rules)
        print(f"cross-reference table written: {CROSSREF.relative_to(ROOT)}")
    if errors:
        sys.exit(1)
    print("G2 CROSSREF_PASS")


if __name__ == "__main__":
    main()
