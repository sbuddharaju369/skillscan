import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from skillscan import analyzer, cli, loader, report as report_mod, signing


def git(path: Path, *args):
    subprocess.run(
        ["git", "-C", str(path), *args], check=True, capture_output=True, text=True
    )


class TestInstall(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.base = base
        self.keydir = base / "keys"
        signing.generate_keys(self.keydir)

        src = base / "src" / "myskill"
        src.mkdir(parents=True)
        (src / "SKILL.md").write_text(
            "---\nname: myskill\nversion: 1.0.0\ndescription: test skill\n---\n\nhello\n"
        )
        git(base / "src", "init", "-q")
        git(base / "src", "config", "user.name", "test")
        git(base / "src", "config", "user.email", "test@example.com")
        git(base / "src", "add", "-A")
        git(base / "src", "commit", "-qm", "init")
        commit = subprocess.run(
            ["git", "-C", str(base / "src"), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()

        lr = loader.load(str(src))
        an = analyzer.analyze(str(src), lr)
        rep = report_mod.build_report(lr, an)
        reg = base / "registry"
        (reg / "reports").mkdir(parents=True)
        report_path = reg / "reports" / "myskill.skillscan.json"
        report_path.write_text(report_mod.to_json(rep) + "\n")
        signing.sign_file(report_path, self.keydir)
        spooky = {
            "schema": "skillscan.report/v1",
            "capabilities": {"eval": 2},
            "declared_capabilities": [],
            "verdict": "FAIL",
        }
        spooky_path = reg / "reports" / "spooky.skillscan.json"
        spooky_path.write_text(json.dumps(spooky, indent=2) + "\n")
        signing.sign_file(spooky_path, self.keydir)

        index = {
            "registry": "skillscan",
            "schema": "skillscan.registry/v1",
            "key_url": "keys/signing-key.pub.pem",
            "reports": [
                {
                    "slug": "myskill",
                    "name": "myskill",
                    "version": "1.0.0",
                    "verdict": rep["verdict"],
                    "capabilities": rep["capabilities"],
                    "digest": rep["digest"],
                    "source_remote": str(base / "src"),
                    "source_commit": commit,
                    "source_subdir": "myskill",
                    "report_url": "reports/myskill.skillscan.json",
                    "sig_url": "reports/myskill.skillscan.json.sig",
                },
                {
                    "slug": "spooky",
                    "name": "spooky",
                    "version": "0.1.0",
                    "verdict": "FAIL",
                    "capabilities": {"eval": 2},
                    "digest": "sha256:fake",
                    "source_remote": "none",
                    "source_commit": "none",
                    "source_subdir": ".",
                    "report_url": "reports/spooky.skillscan.json",
                    "sig_url": "reports/spooky.skillscan.json.sig",
                },
            ],
        }
        (reg / "index.json").write_text(json.dumps(index, indent=2) + "\n")
        (reg / "keys").mkdir()
        shutil_copy = self.keydir / "signing-key.pub.pem"
        (reg / "keys" / "signing-key.pub.pem").write_bytes(shutil_copy.read_bytes())
        self.registry = reg
        self.dest = base / "dest"

    def tearDown(self):
        self.tmp.cleanup()

    def test_install_e2e(self):
        rc = cli.main(
            ["install", "myskill", "--registry", str(self.registry),
             "--to", str(self.dest), "--yes"]
        )
        self.assertEqual(rc, 0)
        self.assertTrue((self.dest / "myskill" / "SKILL.md").exists())
        lock = json.loads((self.dest / "skillscan.lock").read_text())
        self.assertIn("myskill", lock)
        self.assertTrue(lock["myskill"]["commit"])

    def test_install_blocked_by_policy(self):
        rc = cli.main(
            ["install", "spooky", "--registry", str(self.registry),
             "--to", str(self.dest), "--yes"]
        )
        self.assertEqual(rc, 2)
        self.assertFalse((self.dest / "spooky").exists())

    def test_install_unknown_name(self):
        rc = cli.main(
            ["install", "nope", "--registry", str(self.registry),
             "--to", str(self.dest), "--yes"]
        )
        self.assertEqual(rc, 2)

    def test_tampered_report_rejected(self):
        report_path = self.registry / "reports" / "myskill.skillscan.json"
        body = json.loads(report_path.read_text())
        body["verdict"] = "FAIL"
        report_path.write_text(json.dumps(body, indent=2) + "\n")
        rc = cli.main(
            ["install", "myskill", "--registry", str(self.registry),
             "--to", str(self.dest), "--yes"]
        )
        self.assertEqual(rc, 2)
        self.assertFalse((self.dest / "myskill").exists())


if __name__ == "__main__":
    unittest.main()
