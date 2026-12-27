#!/usr/bin/env python3
import difflib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skillscan import analyzer, loader

CORPUS = ROOT / ".corpus" / "agent-skills" / "skills"
OUT = ROOT / "outreach"
REPORTS = ROOT / "reports"

DECLARATIONS = {
    "autoreview": ["auth", "filesystem-write", "secrets", "shell"],
    "beam": ["shell"],
    "session-viewer": ["filesystem-write", "network", "shell"],
    "team-handoff": ["network", "secrets"],
}


def before_verdict(name):
    p = REPORTS / f"{name}.skillscan.json"
    return json.loads(p.read_text())["verdict"]


def declared_text(name, caps):
    original = (CORPUS / name / "SKILL.md").read_text()
    if "capabilities:" in original.split("---")[1]:
        return original, False
    lines = original.splitlines()
    out = []
    inserted = False
    for line in lines:
        out.append(line)
        if not inserted and line.startswith("description:"):
            out.append(f"capabilities: [{', '.join(caps)}]")
            inserted = True
    return "\n".join(out) + "\n", True


def after_verdict(name, text):
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / name
        shutil.copytree(CORPUS / name, dest)
        (dest / "SKILL.md").write_text(text)
        lr = loader.load(str(dest))
        an = analyzer.analyze(str(dest), lr)
        return analyzer.verdict(an["findings"])


def main():
    OUT.mkdir(exist_ok=True)
    patch_parts = []
    print(f"{'skill':<16}{'before':<8}{'after':<8}declaration")
    for name, caps in sorted(DECLARATIONS.items()):
        text, inserted = declared_text(name, caps)
        if not inserted:
            print(f"{name:<16}{'-':<8}{'-':<8}(already declares; skipped)")
            continue
        original = (CORPUS / name / "SKILL.md").read_text()
        diff = difflib.unified_diff(
            original.splitlines(keepends=True),
            text.splitlines(keepends=True),
            fromfile=f"a/skills/{name}/SKILL.md",
            tofile=f"b/skills/{name}/SKILL.md",
        )
        patch_parts.append("".join(diff))
        before = before_verdict(name)
        after = after_verdict(name, text)
        print(f"{name:<16}{before:<8}{after:<8}capabilities: [{', '.join(caps)}]")
    patch_path = OUT / "agent-skills-declarations.patch"
    patch_path.write_text("".join(patch_parts))
    print(f"\npatch written: {patch_path}")
    print("apply in a clone of openclaw/agent-skills with: git apply agent-skills-declarations.patch")


if __name__ == "__main__":
    main()
