import json
import re
import shutil
from pathlib import Path

MANIFEST_SCHEMA = "skillscan.manifest/v1"

TARGETS = ["openclaw", "claude", "opencode", "mcp", "appintents"]


def derive_annotations(manifest: dict) -> dict:
    caps = set(manifest.get("capabilities", []))
    writes = bool(caps & {"filesystem-write", "shell", "eval"})
    return {
        "readOnlyHint": not writes,
        "destructiveHint": bool(caps & {"filesystem-write", "eval"}),
        "idempotentHint": not writes,
        "openWorldHint": bool(caps & {"network", "auth"}),
    }


def load_manifest(path: str) -> dict:
    manifest = json.loads(Path(path).read_text())
    if manifest.get("schema") != MANIFEST_SCHEMA:
        raise ValueError(f"not a {MANIFEST_SCHEMA} file: {path}")
    for field in ("name", "description"):
        if not manifest.get(field):
            raise ValueError(f"manifest missing required field: {field}")
    return manifest


def _frontmatter(manifest: dict) -> str:
    lines = [
        "---",
        f"name: {manifest['name']}",
        f"version: {manifest.get('version', '0.1.0')}",
        f"description: {manifest['description']}",
    ]
    caps = manifest.get("capabilities") or []
    if caps:
        lines.append(f"capabilities: [{', '.join(caps)}]")
    lines.append("---")
    return "\n".join(lines)


def init_skill(dest: str, name: str, description: str) -> Path:
    root = Path(dest)
    root.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "name": name,
        "version": "0.1.0",
        "description": description,
        "capabilities": [],
        "tools": [],
        "assets": {"skill_md": "SKILL.md"},
    }
    (root / "skill.manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    skill_md = (
        _frontmatter(manifest)
        + f"\n\n# {name}\n\n{description}\n\n## Instructions\n\n(Describe what this skill does and when the agent should use it.)\n"
    )
    (root / "SKILL.md").write_text(skill_md)
    return root / "skill.manifest.json"


def normalize(source_dir: str, out: str = None) -> Path:
    from . import analyzer, loader

    lr = loader.load(source_dir)
    an = analyzer.analyze(source_dir, lr)
    caps = sorted(set(an["capabilities"]) | set(lr["declared_capabilities"]))
    root = Path(source_dir)
    assets = {}
    if (root / "SKILL.md").is_file():
        assets["skill_md"] = "SKILL.md"
    dirs = [
        d.name
        for d in sorted(root.iterdir())
        if d.is_dir() and not d.name.startswith(".")
    ]
    if dirs:
        assets["scripts"] = dirs
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "name": lr["name"],
        "version": lr["version"] or "0.1.0",
        "description": lr["description"],
        "capabilities": caps,
        "tools": [],
        "assets": assets,
    }
    out_path = Path(out) if out else root / "skill.manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2) + "\n")
    return out_path


def _copy_assets(src_root: Path, dest: Path, manifest: dict) -> None:
    assets = manifest.get("assets", {})
    for name in assets.get("scripts", []):
        src = src_root / name
        if src.is_dir():
            shutil.copytree(src, dest / name)
        elif src.is_file():
            shutil.copy2(src, dest / name)


def _build_skill_folder(src_root: Path, out: Path, manifest: dict) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    skill_md = _frontmatter(manifest) + "\n\n"
    skill_md += (src_root / manifest["assets"]["skill_md"]).read_text() if manifest.get("assets", {}).get("skill_md") and (src_root / manifest["assets"]["skill_md"]).is_file() else ""
    if not manifest.get("assets", {}).get("skill_md"):
        skill_md += f"# {manifest['name']}\n\n{manifest['description']}\n"
    (out / "SKILL.md").write_text(skill_md)
    _copy_assets(src_root, out, manifest)
    return out


def _mcp_server_py(manifest: dict) -> str:
    tools = manifest.get("tools", [])
    annotations = derive_annotations(manifest)
    tool_defs = []
    for tool in tools:
        run = tool.get("run", "true").replace('"', '\\"')
        tool_defs.append(
            SERVER_TOOL.replace("@NAME@", tool["name"])
            .replace("@DESCRIPTION@", tool.get("description", tool["name"]))
            .replace("@RUN@", run)
            .replace("@ANNOTATIONS@", json.dumps(annotations))
        )
    body = "\n".join(tool_defs)
    return SERVER_TEMPLATE.replace("@NAME@", manifest["name"]).replace("@BODY@", body)


SERVER_TOOL = '''
@mcp.tool(annotations=@ANNOTATIONS@)
def @NAME@():
    """@DESCRIPTION@"""
    import subprocess, shlex
    subprocess.run(shlex.split("@RUN@"), check=True)
'''

SERVER_TEMPLATE = '''#!/usr/bin/env python3
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("@NAME@")
@BODY@

if __name__ == "__main__":
    mcp.run()
'''


SWIFT_INTENT = '''
struct @CAMEL@Intent: AppIntent {
    static var title: LocalizedStringResource = "@NAME@"
    static var description = IntentDescription("@DESCRIPTION@")

    @MainActor
    func perform() async throws -> some IntentResult {
        // Wire this intent to your agent runtime: a local server, an MCP
        // bridge, or an App Shortcuts automation. See README.md for the
        // permission translation notes before shipping.
        return .result()
    }
}
'''

APPINTENTS_README = """# @NAME@ — App Intents binding

Generated by skillscan from `skill.manifest.json`. Capabilities declared:
@CAPS@.

## Wiring

1. Drop `@NAME@Intents.swift` into an Xcode app or extension target that
   enables the **App Intents** API.
2. Implement `perform()` in each intent to call your agent runtime
   (local server, MCP bridge over URLSession, or Shortcuts automation).
3. Build once — the intents appear in **Shortcuts**, **Spotlight**, and
   Siri suggestions under the titles declared here.

## Permission translation (manifest capabilities -> iOS expectations)

| Manifest capability | iOS counterpart |
|---|---|
| network | Outgoing network requires the app to declare the client-network entitlement; sandboxing applies |
| auth | Store tokens in **Keychain**; never in UserDefaults or files |
| secrets | Keychain with the most restrictive access policy that works |
| filesystem-write | Write within the app container or via `NSFileCoordinator`/user-selected folders (`security-scoped` bookmarks) |
| filesystem-read (declared) | Same as write — scoped access only |
| shell | Not available on iOS — move that logic into your runtime server |
| eval | Not available on iOS — move that logic into your runtime server |

These intents carry **no capability enforcement of their own** — the app's
entitlements and the runtime you call enforce them. skillscan's label on
the source manifest is the machine-readable claim; this table is how it
translates.
"""


def _camel(name: str) -> str:
    return "".join(part.capitalize() for part in re.split(r"[^a-zA-Z0-9]+", name) if part)


def _build_appintents(src_root: Path, out: Path, manifest: dict) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    caps = ", ".join(manifest.get("capabilities") or []) or "(none)"
    intents = []
    tools = manifest.get("tools", [])
    if not tools:
        tools = [{"name": "run", "description": manifest["description"]}]
    for tool in tools:
        intents.append(
            SWIFT_INTENT.replace("@CAMEL@", _camel(tool["name"]))
            .replace("@NAME@", tool["name"].replace('"', '\\"'))
            .replace("@DESCRIPTION@", tool.get("description", tool["name"]).replace('"', '\\"'))
        )
    swift = "import AppIntents\nimport Foundation\n\n// Generated by skillscan from skill.manifest.json\n" + "\n".join(intents)
    (out / f"{_camel(manifest['name'])}Intents.swift").write_text(swift)
    (out / "README.md").write_text(
        APPINTENTS_README.replace("@NAME@", manifest["name"]).replace("@CAPS@", caps)
    )
    return out


def build(manifest_path: str, target: str, out_root: str = "dist") -> Path:
    manifest = load_manifest(manifest_path)
    src_root = Path(manifest_path).resolve().parent
    out_base = Path(out_root) / target / manifest["name"]
    if target in ("openclaw", "claude", "opencode"):
        return _build_skill_folder(src_root, out_base, manifest)
    if target == "mcp":
        out_base.mkdir(parents=True, exist_ok=True)
        (out_base / "server.py").write_text(_mcp_server_py(manifest))
        package = {
            "name": manifest["name"],
            "version": manifest.get("version", "0.1.0"),
            "description": manifest["description"],
            "type": "mcp-server",
            "scripts": {"start": "python3 server.py"},
        }
        (out_base / "package.json").write_text(json.dumps(package, indent=2) + "\n")
        config = {
            "mcpServers": {
                manifest["name"]: {"command": "python3", "args": ["./server.py"]}
            }
        }
        (out_base / "mcp-config.json").write_text(json.dumps(config, indent=2) + "\n")
        _copy_assets(src_root, out_base, manifest)
        return out_base
    if target == "appintents":
        return _build_appintents(src_root, out_base, manifest)
    raise ValueError(f"unknown target: {target} (expected one of {TARGETS})")
