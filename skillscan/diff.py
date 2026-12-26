import json

SCHEMA = "skillscan.changes/v1"


def diff_reports(old: dict, new: dict, slug: str = None) -> dict:
    old_caps = set(old.get("capabilities", {}))
    new_caps = set(new.get("capabilities", {}))
    slug = slug or new.get("skill", {}).get("name", "")
    return {
        "slug": slug,
        "from_commit": old.get("source_commit"),
        "to_commit": new.get("source_commit"),
        "verdict_from": old.get("verdict"),
        "verdict_to": new.get("verdict"),
        "gained_capabilities": sorted(new_caps - old_caps),
        "lost_capabilities": sorted(old_caps - new_caps),
        "changed": old.get("digest") != new.get("digest"),
    }


def render(d: dict) -> str:
    fc = (d.get("from_commit") or "")[:12] or "-"
    tc = (d.get("to_commit") or "")[:12] or "-"
    gained = ", ".join(d["gained_capabilities"]) or "(none)"
    lost = ", ".join(d["lost_capabilities"]) or "(none)"
    lines = [
        f"DRIFT: {d['slug']}",
        f"  commit   {fc} -> {tc}",
        f"  verdict  {d.get('verdict_from')} -> {d.get('verdict_to')}",
        f"  gained   {gained}",
        f"  lost     {lost}",
        f"  changed  {'yes' if d['changed'] else 'no'}",
    ]
    return "\n".join(lines)
