import unittest

from skillscan import diff


class TestDiff(unittest.TestCase):
    def setUp(self):
        self.old = {
            "skill": {"name": "demo"},
            "capabilities": {"network": 1},
            "verdict": "WARN",
            "digest": "sha256:aaa",
            "source_commit": "f" * 40,
        }
        self.new = {
            "skill": {"name": "demo"},
            "capabilities": {"network": 1, "secrets": 2},
            "verdict": "FAIL",
            "digest": "sha256:bbb",
            "source_commit": "e" * 40,
        }

    def test_gained_and_verdict_change(self):
        d = diff.diff_reports(self.old, self.new, slug="demo")
        self.assertEqual(d["gained_capabilities"], ["secrets"])
        self.assertEqual(d["lost_capabilities"], [])
        self.assertEqual(d["verdict_from"], "WARN")
        self.assertEqual(d["verdict_to"], "FAIL")
        self.assertTrue(d["changed"])

    def test_unchanged(self):
        d = diff.diff_reports(self.old, self.old, slug="demo")
        self.assertFalse(d["changed"])
        self.assertEqual(d["gained_capabilities"], [])
        self.assertEqual(d["lost_capabilities"], [])

    def test_lost_capability(self):
        d = diff.diff_reports(self.new, self.old, slug="demo")
        self.assertEqual(d["lost_capabilities"], ["secrets"])

    def test_render(self):
        out = diff.render(diff.diff_reports(self.old, self.new, slug="demo"))
        self.assertIn("secrets", out)
        self.assertIn("WARN -> FAIL", out)


if __name__ == "__main__":
    unittest.main()
