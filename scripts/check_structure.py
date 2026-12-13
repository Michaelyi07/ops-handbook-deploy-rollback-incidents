"""G1: structure check for the ops handbook.

Asserts (fail-closed, exit 1):
- 8 incident runbooks, each containing the four labeled subsections
  (Symptoms / Troubleshooting commands / Remediation / Escalation criteria)
  and at least one executable command block
- 6 daily-ops items, each with the four stages (前置检查/步骤/验证/回滚)
- section 1-6 present, anchors present
- command blocks use placeholders only: no IPv4 literals, no real-looking
  domains outside the allowlist (*.example.internal / *.example.com),
  no literal password assignments
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDBOOK = ROOT / "docs" / "ops-handbook.md"

RB_IDS = ["rb-disk-full", "rb-db-conn-exhaustion", "rb-replication-lag",
          "rb-redis-memory", "rb-queue-backlog", "rb-5xx-spike",
          "rb-cert-expiry", "rb-backup-failure"]
SECTIONS = ["Symptoms", "Troubleshooting commands", "Remediation",
            "Escalation criteria"]
OPS_STAGES = ["前置检查", "步骤", "验证", "回滚"]
DOMAIN_ALLOWLIST = re.compile(
    r"^([a-z0-9.-]+\.)*(example\.internal|example\.com)$")
IPV4 = re.compile(
    r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)")
PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
PW_LITERAL = re.compile(
    r"password\s*[:=]\s*['\"](?![:$\{])([^'\"\s]{4,})['\"]", re.IGNORECASE)
# Domains are only flagged in URL / connection contexts, so script and cert
# file names (deploy.sh, chain.crt, access.log...) never match.
URL_DOMAIN = re.compile(
    r"(?:://|@[a-z]*|connect\s)"
    r"([a-z0-9][a-z0-9.-]*\.[a-z]{2,})", re.IGNORECASE)
FILE_EXT_SKIP = (".sh", ".py", ".crt", ".log", ".yml", ".json", ".md",
                 ".conf", ".pem", ".key")


def main() -> None:
    text = HANDBOOK.read_text(encoding="utf-8")
    errors: list[str] = []

    # Section 1-6 present with anchors
    for anchor in ["env-overview", "daily-ops", "incident-runbooks",
                   "data-recovery", "go-live", "oncall-escalation"]:
        if f'<a id="{anchor}"></a>' not in text:
            errors.append(f"missing anchor {anchor}")

    # Runbooks: 8 ids, each with 4 subsections + >=1 command block
    for rb in RB_IDS:
        if f'<a id="{rb}"></a>' not in text:
            errors.append(f"missing runbook anchor {rb}")
            continue
        start = text.index(f'<a id="{rb}"></a>')
        end = min([text.index(f'<a id="{n}"></a>') for n in RB_IDS
                   if text.find(f'<a id="{n}"></a>') > start]
                  + [text.index("## 4.")])
        block = text[start:end]
        for sec in SECTIONS:
            if f"#### {sec}" not in block:
                errors.append(f"{rb}: missing subsection '{sec}'")
        n_cmds = len(re.findall(r"```(?:bash|shell)\n", block))
        if n_cmds < 1:
            errors.append(f"{rb}: no executable command block")

    # Daily ops: 6 items x 4 stages
    ops = re.findall(r"### 2\.\d [^\n]+", text)
    if len(ops) != 6:
        errors.append(f"daily ops items = {len(ops)}, expected 6")
    ops_span = text[text.index("## 2. 日常运维"):text.index("## 3. ")]
    for stage in OPS_STAGES:
        count = ops_span.count(f"**{stage}")
        if count < 6:
            errors.append(f"daily ops stage '{stage}' found {count}/6")

    # Command blocks: placeholders only, no real IP/phone/password/domain
    cmd_blocks = re.findall(r"```(?:bash|shell)\n(.*?)```", text,
                            re.DOTALL)
    joined = "\n".join(cmd_blocks)
    if IPV4.search(joined):
        errors.append(f"IP literal in command blocks: {IPV4.findall(joined)[:3]}")
    if PHONE.search(joined):
        errors.append("phone literal in command blocks")
    pw_hits = []
    for m in PW_LITERAL.finditer(joined):
        # psql variable syntax ( :'var' ) and env forms ($VAR, {var}) are
        # placeholders, not literals.
        before_quote = joined[max(0, m.start(1) - 2):m.start(1)]
        if ":" in before_quote or "$" in m.group(1) or "{" in m.group(1):
            continue
        pw_hits.append(m.group(0))
    if pw_hits:
        errors.append(f"literal password assignment in command blocks: {pw_hits[:2]}")
    joined_norm = re.sub(r"\{[a-z_]+\}", "env", joined, flags=re.IGNORECASE)
    for host in URL_DOMAIN.findall(joined_norm):
        if host.lower().endswith(FILE_EXT_SKIP):
            continue
        if host.lower().endswith(("example.internal", "example.com")):
            continue
        errors.append(f"non-allowlist domain in commands: {host}")

    print(f"G1 structure: runbooks={len(RB_IDS)} ops_items={len(ops)} "
          f"cmd_blocks={len(cmd_blocks)} errors={len(errors)}")
    for e in errors:
        print(f"  ERROR: {e}")
    if errors:
        sys.exit(1)
    print("G1 STRUCTURE_PASS")


if __name__ == "__main__":
    main()
