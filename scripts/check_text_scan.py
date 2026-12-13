"""G4: full-text scan for real IPs, passwords, names/ticket codes, phone
numbers across all deliverable text (handbook, checklist, cross-reference
table, alert stubs, README, and the PDF's extracted text).

Options:
  --seeded-demo FILE  run the scanner against a fixture seeded with
                      violations to prove it catches them (demo mode; the
                      fixture is expected to FAIL the scan)

Exit 1 on any hit in normal mode (fail-closed).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = [
    ROOT / "docs" / "ops-handbook.md",
    ROOT / "docs" / "go-live-checklist.md",
    ROOT / "docs" / "runbook-cross-reference.md",
    ROOT / "README.md",
    *sorted((ROOT / "alerts").glob("*.yml")),
]
PDF = ROOT / "docs" / "ops-handbook.pdf"

IPV4 = re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)")
PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
PW_ASSIGN = re.compile(
    r"(password|passwd|pwd)\s*[:=]\s*['\"]([^'\"\s]{4,})['\"]", re.IGNORECASE)
SECRET_SHAPE = re.compile(
    r"(?<![A-Za-z0-9_])(sk-|ghp_|gho_|github_pat_|AKIA)[A-Za-z0-9_\-]{8,}")
TICKET = re.compile("【S\\d-[A-Z]+-\\d+】")
LOCAL_PATH = re.compile(r"[CD]:[\\/](Users|WorkBuddyProjects|tmp)")


def scan_corpus(corpus: str) -> list[str]:
    hits = []
    if m := IPV4.findall(corpus):
        hits.append(f"ip_literal: {m[:3]}")
    if m := PHONE.findall(corpus):
        hits.append(f"phone_literal: {m[:3]}")
    pw = []
    for m in PW_ASSIGN.finditer(corpus):
        # Skip placeholder forms: psql variable ( :'var' ), env ($VAR/{var})
        before_quote = corpus[max(0, m.start(2) - 2):m.start(2)]
        if ":" in before_quote or "$" in m.group(2) or "{" in m.group(2):
            continue
        pw.append(m.group(2))
    if pw:
        hits.append(f"password_literal: {pw[:3]}")
    if m := SECRET_SHAPE.findall(corpus):
        hits.append(f"secret_shape: {m[:3]}")
    if m := TICKET.findall(corpus):
        hits.append(f"ticket_code: {m[:3]}")
    if m := LOCAL_PATH.findall(corpus):
        hits.append(f"local_machine_path: {m[:3]}")
    return hits


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeded-demo", type=Path, default=None)
    args = ap.parse_args()

    if args.seeded_demo:
        corpus = args.seeded_demo.read_text(encoding="utf-8")
        hits = scan_corpus(corpus)
        print(f"G4 scan (seeded fixture): hits={len(hits)}")
        for h in hits:
            print(f"  CAUGHT: {h}")
        if hits:
            print("G4 SEEDED_DEMO_PASS (scanner catches seeded violations)")
        else:
            print("G4 SEEDED_DEMO_FAIL (scanner missed violations)")
            sys.exit(1)
        return

    corpus_parts = []
    for f in TARGETS:
        if f.exists():
            corpus_parts.append(f.read_text(encoding="utf-8"))
    if PDF.exists():
        # fail-closed: the PDF's extracted text MUST be scanned; if pypdf
        # is unavailable that is an error, never a silent skip
        from pypdf import PdfReader

        corpus_parts += [page.extract_text() or ""
                         for page in PdfReader(str(PDF)).pages]
    corpus = "\n".join(corpus_parts)
    hits = scan_corpus(corpus)
    files = len(corpus_parts)
    print(f"G4 text scan: sources_scanned={files} chars={len(corpus)} "
          f"(includes PDF extracted text: {PDF.exists()}) hits={len(hits)}")
    for h in hits:
        print(f"  HIT: {h}")
    if hits:
        sys.exit(1)
    print("G4 TEXT_SCAN_PASS (zero hits)")


if __name__ == "__main__":
    main()
