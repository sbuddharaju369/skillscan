#!/usr/bin/env python3
import hashlib
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skillscan.signing import DEFAULT_KEYDIR, fingerprint

REPORTS = ROOT / "reports"
SITE = ROOT / "site"
DOCS = ROOT / "docs"
RAW_BASE = "https://raw.githubusercontent.com/sbuddharaju369/skillscan/main"
SCHEMA = "skillscan.registry/v2"

GITHUB_REPO_RE = re.compile(r"https://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$")


def slug_of(path: Path) -> str:
    return path.name.replace(".skillscan.json", "")


def subdir_from_source(source: str) -> str:
    parts = Path(source).parts
    if len(parts) >= 3 and parts[0] == ".corpus":
        return "/".join(parts[2:])
    return "."


def findings_counts(report: dict) -> dict:
    counts = {"critical": 0, "high": 0, "medium": 0}
    for f in report.get("findings", []):
        if f["severity"] in counts:
            counts[f["severity"]] += 1
    return counts


def fetch_repo_stats():
    cache = {}

    def stats(remote):
        if not remote:
            return None
        if remote in cache:
            return cache[remote]
        match = GITHUB_REPO_RE.match(remote)
        if not match:
            cache[remote] = None
            return None
        url = f"https://api.github.com/repos/{match[1]}/{match[2]}"
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "skillscan-site-build",
                "Accept": "application/vnd.github+json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as resp:
                data = json.loads(resp.read().decode())
            result = {
                "stars": data.get("stargazers_count"),
                "forks": data.get("forks_count"),
                "open_issues": data.get("open_issues_count"),
            }
        except Exception:
            result = None
        cache[remote] = result
        return result

    return stats


def build_index() -> dict:
    stats_for = fetch_repo_stats()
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
                "description": r["skill"]["description"],
                "verdict": r["verdict"],
                "capabilities": r["capabilities"],
                "declared_capabilities": r["declared_capabilities"],
                "undeclared_capabilities": r["undeclared_capabilities"],
                "findings_counts": findings_counts(r),
                "digest": r["digest"],
                "engine": r["engine"],
                "rules_version": r["rules_version"],
                "source_remote": r.get("source_remote"),
                "source_commit": r.get("source_commit"),
                "source_subdir": subdir_from_source(r.get("source", "")),
                "report_url": f"{RAW_BASE}/reports/{p.name}",
                "sig_url": f"{RAW_BASE}/reports/{p.name}.sig",
                "api_url": f"api/report/{slug}.json",
                "repo_stats": stats_for(r.get("source_remote")),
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
        "key_id": fingerprint(DEFAULT_KEYDIR) or "",
        "reports": entries,
    }


def bust_asset_cache() -> str:
    html_path = DOCS / "index.html"
    html = html_path.read_text()
    hashes = []
    for name in ("app.js", "style.css"):
        asset = DOCS / "assets" / name
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()[:10]
        hashes.append(digest)
        html = html.replace(f"assets/{name}", f"assets/{name}?v={digest}")
    build = hashlib.sha256("".join(hashes).encode()).hexdigest()[:10]
    html = html.replace("<body>", f'<body data-build="{build}">')
    html_path.write_text(html)
    return build


def main() -> None:
    index = build_index()
    api = DOCS / "api"
    (api / "report").mkdir(parents=True, exist_ok=True)
    (api / "index.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    for p in sorted(REPORTS.glob("*.skillscan.json")):
        slug = slug_of(p)
        (api / "report" / f"{slug}.json").write_text(p.read_text())

    if SITE.is_dir():
        shutil.copytree(SITE, DOCS, dirs_exist_ok=True)
    build = bust_asset_cache()
    print(
        f"site built: {len(index['reports'])} reports indexed, "
        f"static assets from site/ -> docs/ (build {build})"
    )


if __name__ == "__main__":
    main()
