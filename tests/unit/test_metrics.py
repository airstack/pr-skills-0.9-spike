import unittest

from aos.plugins.capture.metrics import profile


class Attribution(unittest.TestCase):
    def test_late_start_multiple_writes_and_missing_parent(self):
        change = {
            "schema": 1,
            "kind": "change",
            "source": "fleet",
            "id": "call",
            "bytes": 10,
        }
        start = {
            "schema": 1,
            "kind": "start",
            "parent": "missing",
            "id": "call",
            "route": "effects",
            "op": "post",
            "entry": "direct",
        }
        result = profile(
            [change, dict(change, bytes=15), dict(change, id="unknown"), start]
        )
        groups = result["fleet_writes_by_route"]
        child = groups["child/direct/effects/post"]
        self.assertEqual(
            (child["writes"], child["writing_calls"], child["bytes"]), (2, 1, 25)
        )
        self.assertEqual(groups["unattributed"]["bytes"], 10)
        self.assertEqual(child["equal_summaries"], 0)
