#!/usr/bin/env python3
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs"
RAW_BASE = "https://raw.githubusercontent.com/sbuddharaju369/skillscan/main"
SCHEMA = "skillscan.registry/v1"
VERDICT_COLOR = {"PASS": "#16a34a", "WARN": "#d97706", "FAIL": "#dc2626"}

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>skillscan registry</title>
<style>
  :root { color-scheme: light dark; }
  body { font-family: ui-sans-serif, system-ui, sans-serif; max-width: 980px; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }
  h1 { font-size: 1.5rem; margin-bottom: 0.25rem; }
  table { border-collapse: collapse; width: 100%; font-size: 0.9rem; }
  th, td { text-align: left; padding: 0.5rem 0.6rem; border-bottom: 1px solid color-mix(in srgb, currentColor 15%, transparent); vertical-align: top; }
  .badge { color: #fff; border-radius: 999px; padding: 0.1rem 0.55rem; font-size: 0.75rem; font-weight: 600; }
  .chip { border: 1px solid color-mix(in srgb, currentColor 30%, transparent); border-radius: 999px; padding: 0 0.4rem; font-size: 0.72rem; margin-right: 0.2rem; white-space: nowrap; display: inline-block; margin-bottom: 0.15rem; }
  .dim { opacity: 0.6; font-size: 0.78rem; }
  code { background: color-mix(in srgb, currentColor 8%, transparent); padding: 0.05rem 0.3rem; border-radius: 4px; }
  .note { border: 1px solid color-mix(in srgb, currentColor 20%, transparent); border-radius: 8px; padding: 0.75rem 1rem; margin: 1rem 0; font-size: 0.85rem; }
  a { color: inherit; }
</style>
</head>
<body>
<h1>skillscan registry</h1>
<p class="dim">{summary}</p>
<div class="note">
  Every report is Ed25519-signed and reproducible from its pinned source commit.
  Verify any label yourself: <code>skillscan verify report.json --keydir keys</code>.<br>
  Machine feed: <a href="api/index.json"><code>api/index.json</code></a> &middot;
  per-skill: <code>api/report/&lt;slug&gt;.json</code> &middot;
  drift: <a href="api/changes.json"><code>api/changes.json</code></a>.<br>
  <b>Verdict semantics:</b> <span class="badge" style="background:#dc2626">FAIL</span> = risk finding
  (e.g. an undeclared credential+network pathway). <span class="badge" style="background:#d97706">WARN</span> = declaration gap
  &mdash; the skill works, but its manifest doesn&rsquo;t mention capabilities it has; declaring them
  (<code>capabilities: [...]</code> in frontmatter) closes the gap. FAIL is rare by design.
</div>
{changes_section}
<table>
<thead><tr><th>skill</th><th>verdict</th><th>capabilities (runtime)</th><th>declared</th><th>source</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<p class="dim">{footer}</p>
</body>
</html>
"""


def slug_of(path: Path) -> str:
    return path.name.replace(".skillscan.json", "")


def subdir_from_source(source: str) -> str:
    parts = Path(source).parts
    if len(parts) >= 3 and parts[0] == ".corpus":
        return "/".join(parts[2:])
    return "."


def build_index() -> dict:
    entries = []
    for p in sorted(REPORTS.glob("*.skillscan.json")):
        r = json.loads(p.read_text())
        slug = slug_of(p)
        entries.append(
            {
                "slug": slug,
                "name": r["skill"]["name"],
                "version": r["skill"]["version"],
                "type": r["skill"]["type"],
                "verdict": r["verdict"],
                "capabilities": r["capabilities"],
                "declared_capabilities": r["declared_capabilities"],
                "digest": r["digest"],
                "engine": r["engine"],
                "rules_version": r["rules_version"],
                "source_remote": r.get("source_remote"),
                "source_commit": r.get("source_commit"),
                "source_subdir": subdir_from_source(r.get("source", "")),
                "report_url": f"{RAW_BASE}/reports/{p.name}",
                "sig_url": f"{RAW_BASE}/reports/{p.name}.sig",
            }
        )
    revision = hashlib.sha256(
        "".join(e["digest"] for e in entries).encode()
    ).hexdigest()
    return {
        "registry": "skillscan",
        "schema": SCHEMA,
        "corpus_revision": "sha256:" + revision,
        "key_url": f"{RAW_BASE}/keys/signing-key.pub.pem",
        "reports": entries,
    }


def chips(caps, dim=False) -> str:
    if not caps:
        return '<span class="dim">—</span>'
    cls = "chip dim" if dim else "chip"
    return " ".join(f'<span class="{cls}">{c}</span>' for c in caps)


def render_changes_section() -> str:
    path = DOCS / "api" / "changes.json"
    if not path.exists():
        return ""
    events = json.loads(path.read_text()).get("changes", [])
    if not events:
        return ""
    items = []
    for e in events:
        if e.get("added"):
            items.append(
                f'<li><b>{e["slug"]}</b> added to the corpus '
                f'(verdict {e.get("verdict_to", "?")})</li>'
            )
        else:
            gained = ", ".join(e.get("gained_capabilities", [])) or "—"
            lost = ", ".join(e.get("lost_capabilities", [])) or "—"
            items.append(
                f'<li><b>{e["slug"]}</b>: {e.get("verdict_from", "?")} → '
                f'{e.get("verdict_to", "?")}, gained [{gained}], lost [{lost}]</li>'
            )
    return (
        '<div class="note"><b>Capability drift since last audit:</b>'
        f'<ul>{"".join(items)}</ul>'
        'Machine feed: <a href="api/changes.json"><code>api/changes.json</code></a></div>'
    )


def render_html(index: dict) -> str:
    rows = []
    for e in index["reports"]:
        color = VERDICT_COLOR[e["verdict"]]
        commit = e.get("source_commit") or ""
        remote = e.get("source_remote") or ""
        if commit and remote:
            src = f'<a href="{remote}/tree/{commit}">{commit[:10]}</a>'
        elif commit:
            src = commit[:10]
        else:
            src = '<span class="dim">—</span>'
        rows.append(
            f'<tr><td><a href="{e["report_url"]}"><b>{e["slug"]}</b></a>'
            f'<div class="dim">{e["name"]} {e["version"]}</div></td>'
            f'<td><span class="badge" style="background:{color}">{e["verdict"]}</span></td>'
            f'<td>{chips(e["capabilities"])}</td>'
            f'<td>{chips(e["declared_capabilities"], dim=True)}</td>'
            f'<td>{src}</td></tr>'
        )
    verdicts = [e["verdict"] for e in index["reports"]]
    summary = (
        f"{len(verdicts)} skills · "
        f"{verdicts.count('PASS')} PASS · "
        f"{verdicts.count('WARN')} WARN · "
        f"{verdicts.count('FAIL')} FAIL"
    )
    footer = (
        f"corpus revision {index['corpus_revision'][:19]}… · "
        f"engine {index['reports'][0]['engine'] if index['reports'] else '-'} · "
        "labels are informational; verify before trusting"
    )
    page = (
        PAGE.replace("{summary}", summary)
        .replace("{rows}", "\n".join(rows))
        .replace("{footer}", footer)
        .replace("{changes_section}", render_changes_section())
    )
    return page


def main() -> None:
    index = build_index()
    api = DOCS / "api"
    (api / "report").mkdir(parents=True, exist_ok=True)
    (api / "index.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    for p in sorted(REPORTS.glob("*.skillscan.json")):
        slug = slug_of(p)
        (api / "report" / f"{slug}.json").write_text(p.read_text())
    (DOCS / "index.html").write_text(render_html(index))
    print(f"site built: {DOCS}/index.html, {len(index['reports'])} reports indexed")


if __name__ == "__main__":
    main()
