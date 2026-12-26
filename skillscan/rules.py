import re

RULES_VERSION = 2

CODE_SUFFIXES = {".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".sh", ".bash", ".rb", ".go"}
DOC_SUFFIXES = {".md", ".txt", ".rst"}

CODE_RULES = [
    {
        "capability": "network",
        "severity": "medium",
        "pattern": r"requests\.\w+\s*\(|urllib\.|httpx\.|aiohttp\.|axios\.\w+|\bfetch\s*\(|https?://(?!localhost)\S+",
        "message": "network access",
    },
    {
        "capability": "shell",
        "severity": "medium",
        "pattern": r"\bos\.system\s*\(|\bos\.popen\s*\(|subprocess\.\w+|\bPopen\s*\(|execSync\s*\(|spawnSync\s*\(|child_process",
        "message": "spawns shell processes",
    },
    {
        "capability": "filesystem-write",
        "severity": "medium",
        "pattern": r"shutil\.rmtree|os\.remove|os\.rmdir|\.unlink\(|\.write_text\(|\.write_bytes\(|os\.rename|writeFile\s*\(|\brmSync\b|\brm\s+-[rf]",
        "message": "writes/deletes files",
    },
    {
        "capability": "secrets",
        "severity": "high",
        "pattern": r"(os\.environ|process\.env|getenv\s*\()[^\n]{0,80}(API_KEY|APIKEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)|id_rsa|id_ed25519|keychain|1password|\bop\s+read\b|Authorization|Bearer\s|dotenv|(?<!\.)\.env['\"\s]",
        "flags": re.IGNORECASE,
        "message": "reads/handles credentials or secrets",
    },
    {
        "capability": "eval",
        "severity": "high",
        "pattern": r"\beval\s*\(|(?<!\.)\bexec\s*\(|pickle\.loads|\bnew\s+Function\b",
        "message": "executes dynamically-generated code",
    },
]

DOC_RULES = [
    {
        "capability": "network",
        "severity": "medium",
        "pattern": r"\b(curl|wget)\b",
        "message": "network access (embedded download command)",
    },
    {
        "capability": "secrets",
        "severity": "high",
        "pattern": r"id_rsa|id_ed25519|keychain|1password|\bop\s+read\b|API_KEY|APIKEY",
        "flags": re.IGNORECASE,
        "message": "credential/secret access described",
    },
    {
        "capability": "filesystem-write",
        "severity": "medium",
        "pattern": r"\brm\s+-[rf]",
        "message": "destructive file command",
    },
    {
        "capability": "eval",
        "severity": "high",
        "pattern": r"\beval\s*\(",
        "message": "dynamic code execution",
    },
]

COMBINATION_RULES = [
    {
        "capabilities": {"secrets", "network"},
        "severity": "critical",
        "message": "exfiltration risk: accesses credentials/secrets and has network access",
    },
    {
        "capabilities": {"eval", "secrets"},
        "severity": "critical",
        "message": "credentials are passed through dynamic code execution",
    },
]

CAPABILITY_ORDER = ["network", "shell", "filesystem-write", "secrets", "eval"]

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def rules_for(suffix: str) -> list:
    if suffix.lower() in DOC_SUFFIXES:
        return DOC_RULES
    if suffix.lower() in CODE_SUFFIXES:
        return CODE_RULES
    return []


def compile_rules(rules: list) -> list:
    compiled = []
    for rule in rules:
        flags = rule.get("flags", 0)
        compiled.append({**rule, "regex": re.compile(rule["pattern"], flags)})
    return compiled
