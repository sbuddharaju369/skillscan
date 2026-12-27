import json
import re
import urllib.request
from pathlib import Path

DEFAULT_REGISTRY = (
    "https://raw.githubusercontent.com/sbuddharaju369/skillscan/main/docs/api/index.json"
)

CONFIG_PATHS = [Path("skillscan.config.json"), Path.home() / ".skillscan" / "config.json"]


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", (name or "").lower()).strip("-") or "skill"


def load_config() -> dict:
    for path in CONFIG_PATHS:
        if path.exists():
            try:
                return json.loads(path.read_text())
            except json.JSONDecodeError:
                pass
    return {}


def resolve_registry(ref: str = None) -> str:
    config = load_config()
    registries = config.get("registries", {})
    ref = ref or "default"
    if ref in registries:
        return registries[ref]
    if ref == "default":
        return DEFAULT_REGISTRY
    if ref.startswith(("http://", "https://")) or Path(ref).exists():
        return ref
    known = ", ".join(sorted(registries)) or "(none configured)"
    raise FileNotFoundError(f"unknown registry {ref!r}; configured: {known}")


def _fetch_http(url: str) -> bytes:
    with urllib.request.urlopen(url) as resp:
        return resp.read()


class Registry:
    def __init__(self, base: str):
        self.base = base
        self.local_root = None
        if not base.startswith(("http://", "https://")):
            self.local_root = Path(base).resolve()

    def resolve(self, ref: str) -> str:
        if self.local_root and not str(ref).startswith(("http://", "https://")):
            return str(self.local_root / ref)
        return ref

    def fetch_bytes(self, ref: str) -> bytes:
        if self.local_root and not str(ref).startswith(("http://", "https://")):
            return Path(self.resolve(ref)).read_bytes()
        return _fetch_http(ref)

    def fetch_json(self, ref: str) -> dict:
        return json.loads(self.fetch_bytes(ref).decode())

    def index(self) -> dict:
        if self.local_root:
            return self.fetch_json("index.json")
        return self.fetch_json(self.base)

    def key_bytes(self, index: dict) -> bytes:
        return self.fetch_bytes(index.get("key_url", ""))

    def find(self, name: str) -> dict:
        entries = self.index().get("reports", [])
        for e in entries:
            if e["slug"] == name or e["name"] == name:
                return e
        return None
