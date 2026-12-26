import json
import subprocess
from pathlib import Path

TEXT_SUFFIXES = {
    ".md", ".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".sh", ".bash",
    ".json", ".yaml", ".yml", ".toml", ".txt", ".cfg", ".ini", ".env", ".rb", ".go",
}

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".DS_Store"}


def git_meta(root: Path) -> dict:
    def run(*args):
        try:
            result = subprocess.run(
                ["git", "-C", str(root), *args], capture_output=True, text=True
            )
            return result.stdout.strip() if result.returncode == 0 else ""
        except OSError:
            return ""

    return {
        "source_commit": run("rev-parse", "HEAD") or None,
        "source_remote": run("config", "--get", "remote.origin.url") or None,
    }


def detect_type(root: Path) -> str:
    if (root / "SKILL.md").is_file():
        return "skill"
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text())
        except json.JSONDecodeError:
            return "package"
        if "mcpServers" in data or data.get("type") == "mcp-server":
            return "mcp-server"
        return "package"
    for name in ("plugin.json", "manifest.json"):
        if (root / name).is_file():
            return "plugin"
    return "code"


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    lines = text.splitlines()
    out = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        out[key.strip()] = value.strip()
    return out


def parse_capabilities(value: str) -> list:
    if not value:
        return []
    value = value.strip().strip("[]")
    return [v.strip() for v in value.split(",") if v.strip()]


def iter_text_files(root: Path):
    if root.is_file():
        return [root]
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES:
            files.append(path)
    return files


def load(path: str) -> dict:
    root = Path(path)
    resolved = root.resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"no such path: {path}")
    files = iter_text_files(resolved)
    skill_type = detect_type(resolved) if resolved.is_dir() else "file"
    meta = {}
    git = git_meta(resolved if resolved.is_dir() else resolved.parent)
    skill_md = resolved / "SKILL.md" if resolved.is_dir() else resolved
    if skill_md.is_file():
        meta = parse_frontmatter(skill_md.read_text(errors="replace"))
    pkg = resolved / "package.json" if resolved.is_dir() else None
    if pkg and pkg.is_file():
        try:
            data = json.loads(pkg.read_text())
            meta.setdefault("name", data.get("name", ""))
            meta.setdefault("version", data.get("version", ""))
            meta.setdefault("description", data.get("description", ""))
        except json.JSONDecodeError:
            pass
    pyproject = resolved / "pyproject.toml" if resolved.is_dir() else None
    if pyproject and pyproject.is_file():
        try:
            import tomllib

            project = tomllib.loads(pyproject.read_text()).get("project", {})
            meta.setdefault("name", project.get("name", ""))
            meta.setdefault("version", project.get("version", ""))
            meta.setdefault("description", project.get("description", ""))
        except Exception:
            pass
    return {
        "type": skill_type,
        "name": meta.get("name", root.name),
        "version": meta.get("version", ""),
        "description": meta.get("description", ""),
        "declared_capabilities": parse_capabilities(meta.get("capabilities", "")),
        "root": str(root),
        "files": [str(f) for f in files],
        "source_commit": git["source_commit"],
        "source_remote": git["source_remote"],
    }
