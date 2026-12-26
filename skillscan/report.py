import hashlib
import json

from . import __version__
from .rules import RULES_VERSION

SCHEMA = "skillscan.report/v1"

SEV_ICONS = {"critical": "!!", "high": "!", "medium": "~", "low": "-"}
VERDICT_COLORS = {"PASS": "\033[32m", "FAIL": "\033[31m", "WARN": "\033[33m"}
RESET = "\033[0m"
BOLD = "\033[1m"


def build_report(load_result: dict, analysis: dict) -> dict:
    report = {
        "schema": SCHEMA,
        "engine": f"skillscan {__version__}",
        "rules_version": RULES_VERSION,
        "skill": {
            "name": load_result["name"],
            "version": load_result["version"],
            "type": load_result["type"],
            "description": load_result["description"],
        },
        "source": load_result["root"],
        "source_commit": load_result.get("source_commit"),
        "source_remote": load_result.get("source_remote"),
        "files_scanned": analysis["files_scanned"],
        "capabilities": analysis["capabilities"],
        "declared_capabilities": analysis["declared_capabilities"],
        "undeclared_capabilities": analysis["undeclared_capabilities"],
        "findings": analysis["findings"],
        "verdict": None,
        "digest": None,
    }
    from .analyzer import verdict

    report["verdict"] = verdict(analysis["findings"])
    report["digest"] = digest_of(report)
    return report


def digest_of(report: dict) -> str:
    body = {k: v for k, v in report.items() if k != "digest"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


def to_json(report: dict) -> str:
    return json.dumps(report, indent=2, sort_keys=True)


def render(report: dict) -> str:
    skill = report["skill"]
    lines = []
    lines.append(f"{BOLD}SKILLSCAN NUTRITION LABEL{RESET}")
    lines.append(
        f"  skill      {skill['name']} {skill['version']} ({skill['type']})"
    )
    lines.append(f"  source     {report['source']} ({report['files_scanned']} files scanned)")
    lines.append(f"  engine     {report['engine']} (rules v{report['rules_version']})")
    if report.get("source_commit"):
        lines.append(f"  commit     {report['source_commit']}")
    color = VERDICT_COLORS[report["verdict"]]
    lines.append(f"  verdict    {color}{BOLD}{report['verdict']}{RESET}")
    lines.append("")
    lines.append(f"{BOLD}  CAPABILITIES (derived from code){RESET}")
    if report["capabilities"]:
        for cap, count in report["capabilities"].items():
            lines.append(f"    {cap:<18} {count} hit(s)")
    else:
        lines.append("    (none detected)")
    declared = report["declared_capabilities"]
    lines.append(f"  declared     {', '.join(declared) if declared else '(none)'}")
    undeclared = report["undeclared_capabilities"]
    if undeclared:
        lines.append(f"  {BOLD}undeclared{RESET}   {', '.join(undeclared)}")
    lines.append("")
    lines.append(f"{BOLD}  FINDINGS{RESET}")
    if report["findings"]:
        for f in report["findings"]:
            icon = SEV_ICONS[f["severity"]]
            loc = f"{f['file']}:{f['line']}" if f["file"] else "(whole skill)"
            count = f" ({f['hits']} hits)" if f.get("hits", 1) > 1 else ""
            tag = " [in tests]" if f.get("in_tests") else ""
            lines.append(f"    [{icon} {f['severity'].upper():<8}] {f['message']}{count}{tag}")
            lines.append(f"        at {loc}")
            if f["snippet"]:
                lines.append(f"        {f['snippet']}")
    else:
        lines.append("    (clean)")
    lines.append("")
    lines.append(f"  digest     {report['digest']}")
    return "\n".join(lines)
