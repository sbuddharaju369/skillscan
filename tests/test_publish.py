import json
import tempfile
import unittest
from pathlib import Path

from skillscan import cli


class TestPrivateRegistry(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.reg = self.base / "registry"
        self.skill = self.base / "myskill"
        self.skill.mkdir()
        (self.skill / "SKILL.md").write_text(
            "---\nname: My Internal Skill\nversion: 2.1.0\ndescription: internal tooling\n---\n\nDoes internal things.\n"
        )
        (self.skill / "run.sh").write_text("#!/bin/sh\necho hello\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_registry_init_publish_install_roundtrip(self):
        rc = cli.main(["registry", "init", str(self.reg)])
        self.assertEqual(rc, 0)
        self.assertTrue((self.reg / "index.json").exists())
        self.assertTrue((self.reg / "keys" / "signing-key.pem").exists())

        rc = cli.main(["publish", str(self.skill), "--registry", str(self.reg)])
        self.assertEqual(rc, 0)
        slug = "my-internal-skill"
        self.assertTrue((self.reg / "reports" / f"{slug}.skillscan.json").exists())
        self.assertTrue((self.reg / "reports" / f"{slug}.skillscan.json.sig").exists())
        self.assertTrue((self.reg / "packages" / slug / "SKILL.md").exists())
        index = json.loads((self.reg / "index.json").read_text())
        self.assertEqual(len(index["reports"]), 1)
        self.assertEqual(index["reports"][0]["slug"], slug)
        self.assertEqual(index["reports"][0]["version"], "2.1.0")

        dest = self.base / "dest"
        rc = cli.main(["install", slug, "--registry", str(self.reg), "--to", str(dest), "--yes"])
        self.assertEqual(rc, 0)
        installed = dest / slug
        self.assertTrue((installed / "SKILL.md").exists())
        self.assertTrue((installed / "run.sh").exists())
        lock = json.loads((dest / "skillscan.lock").read_text())
        self.assertIn(slug, lock)

    def test_republish_replaces_entry(self):
        cli.main(["registry", "init", str(self.reg)])
        cli.main(["publish", str(self.skill), "--registry", str(self.reg)])
        cli.main(["publish", str(self.skill), "--registry", str(self.reg)])
        index = json.loads((self.reg / "index.json").read_text())
        self.assertEqual(len(index["reports"]), 1)

    def test_publish_requires_initialized_registry(self):
        rc = cli.main(["publish", str(self.skill), "--registry", str(self.base / "nope")])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
