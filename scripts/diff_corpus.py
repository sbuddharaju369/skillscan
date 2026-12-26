#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skillscan.diff import SCHEMA, diff_reports


def previous_report(name: str):
    result = subprocess.run(
        ["git", "show", f"HEAD:reports/{name}"],
        capture_output=True, text=True, cwd=ROOT,
    )
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def main() -> None:
    changes = []
    for p in sorted((ROOT / "reports").glob("*.skillscan.json")):
        new = json.loads(p.read_text())
        slug = p.name.replace(".skillscan.json", "")
        old = previous_report(p.name)
        if old is None:
            changes.append(
                {
                    "slug": slug,
                    "added": True,
                    "to_commit": new.get("source_commit"),
                    "verdict_to": new.get("verdict"),
                }
            )
            continue
        if old == new:
            continue
        d = diff_reports(old, new, slug)
        if d["changed"]:
            changes.append(d)
    out = ROOT / "docs" / "api" / "changes.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps({"schema": SCHEMA, "changes": changes}, indent=2, sort_keys=True) + "\n"
    )
    print(f"drift feed: {len(changes)} change event(s) -> {out}")


if __name__ == "__main__":
    main()
