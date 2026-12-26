import json
import tempfile
import unittest
from pathlib import Path

from skillscan import analyzer, cli, loader, transpile

FIXTURES = Path(__file__).parent / "fixtures"
SUSPICIOUS = FIXTURES / "sample_skill"


class TestNormalize(unittest.TestCase):
    def test_normalize_derives_capabilities(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "manifest.json"
            transpile.normalize(str(SUSPICIOUS), str(out))
            manifest = json.loads(out.read_text())
            self.assertEqual(manifest["schema"], transpile.MANIFEST_SCHEMA)
            for cap in ("network", "secrets", "eval"):
                self.assertIn(cap, manifest["capabilities"])


class TestBuild(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        manifest_path = transpile.init_skill(
            str(self.root / "src"), "greeter", "A polite greeter skill"
        )
        manifest = json.loads(manifest_path.read_text())
        manifest["tools"] = [
            {"name": "say_hello", "description": "print a greeting", "run": "echo hello"}
        ]
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        self.manifest_path = manifest_path

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_openclaw_yields_honest_label(self):
        out = transpile.build(str(self.manifest_path), "openclaw", str(self.root / "dist"))
        skill_md = (out / "SKILL.md").read_text()
        self.assertIn("name: greeter", skill_md)
        lr = loader.load(str(out))
        an = analyzer.analyze(str(out), lr)
        self.assertEqual(analyzer.verdict(an["findings"]), "PASS")

    def test_build_mcp_emits_server(self):
        out = transpile.build(str(self.manifest_path), "mcp", str(self.root / "dist"))
        server = (out / "server.py").read_text()
        self.assertIn("FastMCP", server)
        self.assertIn("def say_hello", server)
        config = json.loads((out / "mcp-config.json").read_text())
        self.assertIn("greeter", config["mcpServers"])

    def test_build_rejects_unknown_target(self):
        with self.assertRaises(ValueError):
            transpile.build(str(self.manifest_path), "blackberry", str(self.root / "dist"))


if __name__ == "__main__":
    unittest.main()
