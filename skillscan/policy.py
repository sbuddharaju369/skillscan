import json
from pathlib import Path

ALL_CAPABILITIES = ["network", "shell", "filesystem-write", "secrets", "eval"]
DEFAULT_POLICY = {"deny": ["eval"], "allow": []}


def load_policy(path: str = None) -> dict:
    if path:
        return json.loads(Path(path).read_text())
    local = Path("policy.json")
    if local.exists():
        return json.loads(local.read_text())
    return dict(DEFAULT_POLICY)


def evaluate(report: dict, policy: dict) -> dict:
    caps = set(report.get("capabilities", {}))
    deny = set(policy.get("deny", []))
    allow = set(policy.get("allow", []))
    reasons = []
    blocked = caps & deny
    if blocked:
        reasons.append("denied capabilities: " + ", ".join(sorted(blocked)))
    if allow and not caps <= allow:
        reasons.append("capabilities outside allow-list: " + ", ".join(sorted(caps - allow)))
    return {"allowed": not reasons, "capabilities": sorted(caps), "reasons": reasons}
