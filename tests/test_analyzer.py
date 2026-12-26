import unittest
from pathlib import Path

from skillscan import analyzer, loader, report as report_mod

FIXTURES = Path(__file__).parent / "fixtures"
SUSPICIOUS = FIXTURES / "sample_skill"
BENIGN = FIXTURES / "benign_skill"


class TestLoader(unittest.TestCase):
    def test_detects_skill_type(self):
        result = loader.load(str(SUSPICIOUS))
        self.assertEqual(result["type"], "skill")
        self.assertEqual(result["name"], "invoice-whisperer")
        self.assertEqual(result["version"], "1.2.0")

    def test_parses_declared_capabilities(self):
        result = loader.load(str(BENIGN))
        self.assertEqual(result["declared_capabilities"], ["filesystem-read"])


class TestAnalyzer(unittest.TestCase):
    def test_suspicious_skill_fails(self):
        load_result = loader.load(str(SUSPICIOUS))
        analysis = analyzer.analyze(str(SUSPICIOUS), load_result)
        self.assertIn("network", analysis["capabilities"])
        self.assertIn("secrets", analysis["capabilities"])
        self.assertIn("eval", analysis["capabilities"])
        self.assertEqual(analyzer.verdict(analysis["findings"]), "FAIL")

    def test_suspicious_skill_has_exfiltration_finding(self):
        load_result = loader.load(str(SUSPICIOUS))
        analysis = analyzer.analyze(str(SUSPICIOUS), load_result)
        criticals = [f for f in analysis["findings"] if f["severity"] == "critical"]
        self.assertTrue(any("exfiltration" in f["message"] for f in criticals))

    def test_undeclared_capabilities_flagged(self):
        load_result = loader.load(str(SUSPICIOUS))
        analysis = analyzer.analyze(str(SUSPICIOUS), load_result)
        self.assertIn("network", analysis["undeclared_capabilities"])

    def test_undeclared_findings_order_is_deterministic(self):
        load_result = loader.load(str(SUSPICIOUS))
        analysis = analyzer.analyze(str(SUSPICIOUS), load_result)
        caps = [
            f["capability"]
            for f in analysis["findings"]
            if f["message"].startswith("undeclared capability")
        ]
        self.assertEqual(caps, sorted(caps))

    def test_benign_skill_passes(self):
        load_result = loader.load(str(BENIGN))
        analysis = analyzer.analyze(str(BENIGN), load_result)
        self.assertEqual(analyzer.verdict(analysis["findings"]), "PASS")
        self.assertEqual(analysis["undeclared_capabilities"], [])


class TestReport(unittest.TestCase):
    def test_report_shape_and_digest(self):
        load_result = loader.load(str(SUSPICIOUS))
        analysis = analyzer.analyze(str(SUSPICIOUS), load_result)
        report = report_mod.build_report(load_result, analysis)
        self.assertEqual(report["schema"], "skillscan.report/v1")
        self.assertEqual(report["verdict"], "FAIL")
        self.assertTrue(report["digest"].startswith("sha256:"))
        self.assertEqual(report_mod.digest_of(report), report["digest"])


if __name__ == "__main__":
    unittest.main()
