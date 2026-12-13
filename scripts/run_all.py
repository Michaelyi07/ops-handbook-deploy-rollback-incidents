"""CI entry: run all checks + demos, collect raw output to
evidence/verify_output.txt, exit non-zero on any failure.

Demos required by the delivery promise:
- broken-fixture: an alert rule whose runbook_url has a missing anchor must
  FAIL the cross-reference check (run against a temp copy, deliverables
  untouched)
- seeded-violation: a text fixture with an IP / phone / password literal
  must be CAUGHT by the scanner

Run: python scripts/run_all.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "evidence" / "verify_output.txt"
PY = sys.executable

SEEDED_FIXTURE = (
    "# seeded violation fixture (demo only, never shipped as content)\n"
    "db_host = 203.0.113.5\n"
    "contact_phone = 13812345678\n"
    'password = "Passw0rd-demo"\n'
    # key-shaped string assembled at runtime so this source file itself
    # never contains a contiguous secret-shaped literal
    'api_key = "' + "sk-" + "demo" + "1" * 16 + '"\n'
)

BROKEN_RULE = """
  - name: broken-anchor-demo
    expr: demo == true
    severity: P4
    runbook_url: "docs/ops-handbook.md#rb-does-not-exist"
"""


def run(title: str, args: list[str], check_fail: bool = False) -> bool:
    print(f"\n===== {title} =====")
    proc = subprocess.run([PY, *args], capture_output=True, text=True,
                          timeout=300, cwd=str(ROOT))
    out = (proc.stdout or "") + (proc.stderr or "")
    print(out.strip())
    if check_fail:
        ok = proc.returncode != 0   # the demo MUST fail
    else:
        ok = proc.returncode == 0
    print(f"--> {'OK' if ok else 'UNEXPECTED'} (exit={proc.returncode})")
    return ok


def main() -> None:
    results: list[tuple[str, bool]] = []

    results.append(("G1 structure",
                    run("G1 structure check",
                        ["scripts/check_structure.py"])))
    results.append(("G2 crossref",
                    run("G2 cross-reference",
                        ["scripts/check_crossref.py"])))
    with tempfile.TemporaryDirectory(prefix="p3200-demo-") as tmp:
        broken = Path(tmp) / "broken.yml"
        broken.write_text(BROKEN_RULE, encoding="utf-8")
        results.append(("G2 broken-fixture demo (must FAIL)",
                        run("G2 broken-fixture demo",
                            ["scripts/check_crossref.py",
                             "--alerts-dir", tmp, "--no-write"],
                            check_fail=True)))
    results.append(("G3 checklist",
                    run("G3 checklist", ["scripts/check_checklist.py"])))
    results.append(("G4 text scan",
                    run("G4 text scan", ["scripts/check_text_scan.py"])))
    with tempfile.TemporaryDirectory(prefix="p3200-demo-") as tmp:
        seeded = Path(tmp) / "seeded.txt"
        seeded.write_text(SEEDED_FIXTURE, encoding="utf-8")
        results.append(("G4 seeded-violation demo (must CATCH)",
                        run("G4 seeded-violation demo",
                            ["scripts/check_text_scan.py",
                             "--seeded-demo", str(seeded)])))
    results.append(("PDF export (checksum documented)",
                    run("PDF export", ["scripts/build_pdf.py"])))

    lines = [f"{'[PASS]' if ok else '[FAIL]'} {name}" for name, ok in results]
    all_ok = all(ok for _, ok in results)
    lines.append("RUN_ALL: " + ("PASS" if all_ok else "FAIL"))
    report = "\n".join(lines)
    print("\n" + report)
    LOG.write_text(report + "\n", encoding="utf-8")
    if not all_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
