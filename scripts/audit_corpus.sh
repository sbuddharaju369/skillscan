#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
CORPUS=".corpus"
mkdir -p "$CORPUS" reports

fetch_repo() {
  local url="$1" name="$2"
  if [ ! -d "$CORPUS/$name/.git" ]; then
    echo "cloning $name"
    git clone --depth 1 "$url" "$CORPUS/$name"
  else
    git -C "$CORPUS/$name" pull --ff-only >/dev/null 2>&1 || echo "note: $name not updated"
  fi
}

audit() {
  local dir="$1" name="$2"
  python3 -m skillscan audit "$CORPUS/$dir" --json --out "reports/$name.skillscan.json" --sign >/dev/null || true
  echo "audited: $name"
}

fetch_repo https://github.com/modelcontextprotocol/servers mcp-servers
fetch_repo https://github.com/openclaw/agent-skills agent-skills

for s in filesystem fetch git everything memory sequentialthinking time; do
  audit "mcp-servers/src/$s" "$s"
done

for s in autoreview handoff crabbox beam proof-video agent-transcript behavior-validator readme-standard session-viewer team-handoff; do
  audit "agent-skills/skills/$s" "$s"
done

echo "corpus re-audit complete: $(ls reports/*.skillscan.json | wc -l | tr -d ' ') reports"
