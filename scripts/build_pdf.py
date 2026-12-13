"""Export docs/ops-handbook.md to docs/ops-handbook.pdf.

Pipeline (offline, no third-party SDK): python-markdown -> single-file HTML
with A4 print CSS -> local Edge/Chrome headless --print-to-pdf. Prints the
PDF's sha256 so the exported version is checksum-documented.

Run: python scripts/build_pdf.py
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "ops-handbook.md"
OUT = ROOT / "docs" / "ops-handbook.pdf"

BROWSERS = [
    r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    r"C:/Program Files/Google/Chrome/Application/chrome.exe",
    r"C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
]

CSS = """
@page { size: A4; margin: 16mm 14mm; }
body { font-family: "Microsoft YaHei", "PingFang SC", sans-serif;
       font-size: 9.5pt; line-height: 1.55; color: #111; }
h1 { font-size: 17pt; border-bottom: 2px solid #345c8c; padding-bottom: 4px; }
h2 { font-size: 13pt; margin-top: 18px; border-left: 4px solid #345c8c;
     padding-left: 8px; }
h3 { font-size: 11pt; margin-top: 12px; }
h4 { font-size: 10pt; color: #345c8c; margin: 8px 0 4px; }
pre { background: #f5f7fa; border: 0.6px solid #ccd6e0; border-radius: 3px;
      padding: 6px 8px; font-size: 8.3pt; white-space: pre-wrap;
      word-break: break-word; page-break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 8.6pt; }
table { border-collapse: collapse; width: 100%; font-size: 8.8pt;
        page-break-inside: avoid; }
th, td { border: 0.6px solid #b9c4d2; padding: 3px 6px; text-align: left;
         vertical-align: top; }
th { background: #f2f5f9; }
blockquote { border-left: 3px solid #b9c4d2; margin: 6px 0; padding: 2px 10px;
             color: #444; background: #f8f9fb; }
"""


def build_html(md_text: str) -> str:
    body = markdown.markdown(
        md_text, extensions=["tables", "fenced_code"])
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<style>{CSS}</style></head><body>{body}</body></html>"""


def main() -> None:
    browser = next(p for p in BROWSERS if Path(p).exists())
    html = build_html(SRC.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="p3200-pdf-") as tmp:
        profile = Path(tmp) / "profile"
        html_path = Path(tmp) / "handbook.html"
        html_path.write_text(html, encoding="utf-8")
        cmd = [browser, "--headless", "--disable-gpu", "--no-first-run",
               f"--user-data-dir={profile}",
               f"--print-to-pdf={OUT}",
               "--no-pdf-header-footer",
               html_path.as_uri()]
        result = subprocess.run(cmd, capture_output=True, timeout=180)
        if result.returncode != 0 or not OUT.exists():
            raise SystemExit(f"print-to-pdf failed: {result.stderr[:400]}")
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    from pypdf import PdfReader

    pages = len(PdfReader(str(OUT)).pages)
    record = {"file": "docs/ops-handbook.pdf", "sha256": digest,
              "pages": pages, "source": "docs/ops-handbook.md"}
    (ROOT / "evidence" / "pdf_checksum.json").write_text(
        json.dumps(record, indent=1), encoding="utf-8")
    print(f"PDF exported: pages={pages} sha256={digest[:16]}...")
    print("PDF_EXPORT_PASS")


if __name__ == "__main__":
    main()
