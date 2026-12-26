#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
OUT = ROOT / "emails"
RAW_BASE = "https://raw.githubusercontent.com/sbuddharaju369/skillscan/main"

TEMPLATE = """To: (maintainer contact for __REMOTE__)
Subject: skillscan label for __NAME____VERSION__ — __VERDICT__ — reproducible audit + how to improve it

Hi,

I run skillscan [1], an open-source, reproducible auditor that produces
signed "nutrition labels" for agent skills. Before circulating audit
results more widely, I wanted to give you a direct heads-up: your skill
was audited as follows.

  skill:        __NAME____VERSION__
  source:       __REMOTE____REMOTE_PATH__ at commit __COMMIT__
  verdict:      __VERDICT__
  capabilities: __CAPS__
  declared:     __DECLARED__

  findings (high/critical):
__FINDINGS__

What __VERDICT__ means: WARN is a *declaration gap* — the skill does its
job, but its manifest doesn't mention capabilities the audit found
(e.g. filesystem-write for a tool that writes files). It is not an
accusation, and it closes with a one-line fix:

    ---
    capabilities: [__CAPS__]
    ---

in your SKILL.md frontmatter. The next audit will show them as declared
and the verdict becomes PASS. (skillscan can derive this for you:
`skillscan normalize <dir>` emits a manifest from existing code.)
FAIL is reserved for risk findings — and we re-check any disputed
finding against its file:line evidence before it stands.

Everything is reproducible — check my work:

    git clone __REMOTE__
    git checkout __COMMIT__
    python3 -m skillscan audit __SUBDIR__
    python3 -m skillscan verify report.json --keydir keys

Label:      __REPORT_URL__
Corpus:     https://github.com/sbuddharaju369/skillscan
Policy:     https://github.com/sbuddharaju369/skillscan/blob/main/DISCLOSURE.md

Happy to re-audit on any change, correct any mistake, and update the
label the same day.

— Shiva
[1] https://github.com/sbuddharaju369/skillscan
"""


def subdir_from_source(source: str) -> str:
    parts = Path(source).parts
    if len(parts) >= 3 and parts[0] == ".corpus":
        return "/".join(parts[2:])
    return "."


def top_findings(report: dict, limit: int = 4) -> str:
    lines = []
    for f in report.get("findings", []):
        if f["severity"] in ("critical", "high"):
            lines.append(f"    - [{f['severity']}] {f['message']}")
        if len(lines) >= limit:
            break
    return "\n".join(lines) or "    - (none at high/critical)"


def render_email(report: dict, report_name: str) -> str:
    caps_list = ", ".join(report["capabilities"])
    caps = caps_list or "(none)"
    declared = ", ".join(report["declared_capabilities"]) or "(none)"
    version = f" {report['skill']['version']}" if report["skill"]["version"] else ""
    subdir = subdir_from_source(report.get("source", ""))
    remote_path = f"/{subdir}" if subdir != "." else ""
    text = (
        TEMPLATE.replace("__NAME__", report["skill"]["name"])
        .replace("__VERSION__", version)
        .replace("__VERDICT__", report["verdict"])
        .replace("__CAPS__", caps if report["capabilities"] else " ")
        .replace("__DECLARED__", declared)
        .replace("__REMOTE__", report.get("source_remote") or "(unknown remote)")
        .replace("__REMOTE_PATH__", remote_path)
        .replace("__SUBDIR__", subdir)
        .replace("__COMMIT__", report.get("source_commit") or "(unknown)")
        .replace("__FINDINGS__", top_findings(report))
        .replace("__REPORT_URL__", f"{RAW_BASE}/reports/{report_name}")
    )
    return text


def main() -> None:
    OUT.mkdir(exist_ok=True)
    written = []
    for p in sorted(REPORTS.glob("*.skillscan.json")):
        r = json.loads(p.read_text())
        if r["verdict"] == "PASS":
            continue
        slug = p.name.replace(".skillscan.json", "")
        out_path = OUT / f"{slug}.md"
        out_path.write_text(render_email(r, p.name))
        written.append(out_path.name)
    print(f"disclosure drafts written to {OUT}/:")
    for name in written:
        print(f"  - {name}")


if __name__ == "__main__":
    main()
