import unittest

from skillscan import policy


class TestPolicy(unittest.TestCase):
    def setUp(self):
        self.report = {"capabilities": {"network": 3, "secrets": 1}}

    def test_default_policy_blocks_eval_only(self):
        result = policy.evaluate({"capabilities": {"eval": 1}}, policy.DEFAULT_POLICY)
        self.assertFalse(result["allowed"])
        result = policy.evaluate(self.report, policy.DEFAULT_POLICY)
        self.assertTrue(result["allowed"])

    def test_deny_list_blocks(self):
        pol = {"deny": ["secrets"], "allow": []}
        result = policy.evaluate(self.report, pol)
        self.assertFalse(result["allowed"])
        self.assertTrue(any("secrets" in r for r in result["reasons"]))

    def test_allow_list_restricts(self):
        pol = {"allow": ["network"], "deny": []}
        result = policy.evaluate(self.report, pol)
        self.assertFalse(result["allowed"])
        self.assertTrue(any("secrets" in r for r in result["reasons"]))

    def test_empty_capabilities_always_pass(self):
        result = policy.evaluate({"capabilities": {}}, {"deny": ["eval"], "allow": ["network"]})
        self.assertTrue(result["allowed"])


if __name__ == "__main__":
    unittest.main()
