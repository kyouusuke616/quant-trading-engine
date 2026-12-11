import json
import unittest
from decimal import Decimal

from qtre.reporting.decision_trail import (
    AssetDecision, DecisionTrail, OrderRecord, TrailError, config_hash, verify_jsonl,
)

CFG = {"top_n": 1, "cost_bps": "5"}


def _trail() -> DecisionTrail:
    t = DecisionTrail("run-1", CFG)
    t.record("2024-01-02T18:00:00", [
        AssetDecision("DDDD3", True, "SELECTED", Decimal("0.0300"), Decimal("1"),
                      "2024-01-02T17:30:00",
                      (OrderRecord("DDDD3", "BUY", Decimal("100"), "2024-01-03"),)),
        AssetDecision("AAAA3", False, "INELIGIBLE", None, Decimal("0"), None),
        AssetDecision("CCCC3", False, "SUSPENDED", None, Decimal("0"), "2024-01-02T09:00:00"),
        AssetDecision("BBBB3", False, "LATE_DATA", None, Decimal("0"), "2024-01-02T17:59:00"),
    ])
    t.record("2024-01-03T18:00:00", [
        AssetDecision("DDDD3", True, "SELECTED", Decimal("0.0250"), Decimal("1"),
                      "2024-01-03T17:30:00"),
    ])
    return t


class DecisionTrailTest(unittest.TestCase):
    def test_manual_oracle(self):
        t = _trail()
        e = t.entries[0]
        self.assertEqual([a["asset"] for a in e["assets"]],
                         ["AAAA3", "BBBB3", "CCCC3", "DDDD3"])
        d = e["assets"][3]
        self.assertEqual((d["score"], d["target_weight"], d["reason"]), ("0.0300", "1", "SELECTED"))
        self.assertEqual(d["orders"][0]["quantity"], "100")
        self.assertEqual(e["prev_hash"], "0" * 64)
        self.assertEqual(t.entries[1]["prev_hash"], e["hash"])
        self.assertEqual(e["config_hash"], config_hash(CFG))
        self.assertEqual(verify_jsonl(t.to_jsonl(), config_hash(CFG)), 2)

    def test_deterministic(self):
        self.assertEqual(_trail().to_jsonl(), _trail().to_jsonl())

    def test_tamper_detected(self):
        lines = _trail().to_jsonl().splitlines()
        e = json.loads(lines[0])
        e["assets"][3]["score"] = "0.9000"
        bad = "\n".join([json.dumps(e)] + lines[1:]) + "\n"
        with self.assertRaisesRegex(TrailError, "hash mismatch"):
            verify_jsonl(bad)

    def test_dropped_entry_detected(self):
        lines = _trail().to_jsonl().splitlines()
        with self.assertRaisesRegex(TrailError, "broken chain"):
            verify_jsonl(lines[1] + "\n")

    def test_config_change_detected(self):
        with self.assertRaisesRegex(TrailError, "config hash"):
            verify_jsonl(_trail().to_jsonl(), config_hash({"top_n": 2}))

    def test_lookahead_rejected(self):
        t = DecisionTrail("r", CFG)
        with self.assertRaisesRegex(TrailError, "look-ahead"):
            t.record("2024-01-02T18:00:00", [AssetDecision(
                "X", True, "SELECTED", "1", "1", "2024-01-02T18:00:01")])

    def test_same_day_fill_rejected(self):
        t = DecisionTrail("r", CFG)
        with self.assertRaisesRegex(TrailError, "next-open"):
            t.record("2024-01-02T18:00:00", [AssetDecision(
                "X", True, "SELECTED", "1", "1", None,
                (OrderRecord("X", "BUY", "1", "2024-01-02"),))])

    def test_forged_future_timestamp_with_rehash_detected(self):
        # Rewriting a single entry consistently still fails the semantic replay.
        t = DecisionTrail("r", CFG)
        e = t.record("2024-01-02T18:00:00", [AssetDecision("X", True, "S", "1", "1", None)])
        e["assets"][0]["input_available_at"] = "2024-01-05T00:00:00"
        import hashlib
        body = {k: v for k, v in e.items() if k not in ("hash", "prev_hash")}
        c = json.dumps(body, sort_keys=True, separators=(",", ":"))
        e["hash"] = hashlib.sha256(("0" * 64 + c).encode()).hexdigest()
        with self.assertRaisesRegex(TrailError, "future available_at"):
            verify_jsonl(json.dumps(e, sort_keys=True, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    unittest.main()
