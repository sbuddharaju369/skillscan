import re
from pathlib import Path

from .loader import iter_text_files
from .rules import CAPABILITY_ORDER, COMBINATION_RULES, SEVERITY_ORDER, compile_rules, rules_for

MAX_FILE_BYTES = 1024 * 1024

TEST_FILE_RE = re.compile(r"(^test_|_test\.|\.test\.|\.spec\.|^test-|_spec\.)", re.IGNORECASE)


def is_test_file(path: Path) -> bool:
    return bool(TEST_FILE_RE.search(path.name))


def scan_file(path: Path) -> list:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return []
        text = path.read_text(errors="replace")
    except OSError:
        return []
    compiled = compile_rules(rules_for(path.suffix))
    in_tests = is_test_file(path)
    findings = []
    for rule in compiled:
        first = None
        hits = 0
        for lineno, line in enumerate(text.splitlines(), start=1):
            if rule["regex"].search(line):
                hits += 1
                if first is None:
                    first = (lineno, line.strip()[:120])
        if first is not None:
            severity = rule["severity"]
            if in_tests and SEVERITY_ORDER[severity] > SEVERITY_ORDER["medium"]:
                severity = "medium"
            findings.append(
                {
                    "file": str(path),
                    "line": first[0],
                    "capability": rule["capability"],
                    "severity": severity,
                    "message": rule["message"],
                    "snippet": first[1],
                    "hits": hits,
                    "in_tests": in_tests,
                }
            )
    return findings


def analyze(root: str, load_result: dict) -> dict:
    files = iter_text_files(Path(root))
    findings = []
    for f in files:
        findings.extend(scan_file(f))
    runtime_findings = [f for f in findings if not f.get("in_tests")]
    hits = {}
    for finding in runtime_findings:
        hits[finding["capability"]] = hits.get(finding["capability"], 0) + finding.get("hits", 1)
    derived = set(hits)
    declared = set(load_result.get("declared_capabilities", []))
    undeclared = derived - declared
    for combo in COMBINATION_RULES:
        active = combo["capabilities"] - declared
        if active and active.issubset(undeclared):
            findings.append(
                {
                    "file": "",
                    "line": 0,
                    "capability": "+".join(sorted(combo["capabilities"])),
                    "severity": combo["severity"],
                    "message": combo["message"],
                    "snippet": "",
                }
            )
    for cap in sorted(undeclared):
        findings.append(
            {
                "file": "",
                "line": 0,
                "capability": cap,
                "severity": "high",
                "message": f"undeclared capability '{cap}' (not listed in manifest)",
                "snippet": "",
            }
        )
    findings.sort(key=lambda f: SEVERITY_ORDER[f["severity"]])
    capabilities = {
        cap: hits[cap] for cap in CAPABILITY_ORDER if cap in hits
    }
    return {
        "files_scanned": len(files),
        "capabilities": capabilities,
        "declared_capabilities": sorted(declared),
        "undeclared_capabilities": sorted(undeclared),
        "findings": findings,
    }


def verdict(findings: list) -> str:
    severities = {f["severity"] for f in findings}
    if "critical" in severities or "high" in severities:
        return "FAIL"
    if "medium" in severities or "low" in severities:
        return "WARN"
    return "PASS"
