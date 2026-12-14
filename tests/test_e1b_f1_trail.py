"""E1b: decision_trace / order_attempts derived from F1 results (synthetic only)."""

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import unittest

from qtre.backtest import run_f1, run_f1_monthly
from qtre.data.snapshot import parse_snapshot
from qtre.reporting.f1_trail import (
    TrailContractError, build_decision_trace, build_order_attempts, to_jsonl,
    trail_manifest, verify_trail,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
FIRST = datetime(2025, 1, 31, 20, 7, tzinfo=timezone.utc)
DECISIONS = tuple(datetime(2025, m, d, 20, 7, tzinfo=timezone.utc) for m, d in ((1, 31), (2, 28), (3, 31)))


def _load(name):
    return json.loads((EXAMPLES / name).read_text())


def _texts(result):
    return to_jsonl(build_decision_trace(result)), to_jsonl(build_order_attempts(result))


def _known(row, decision_at):
    return datetime.fromisoformat(row["available_at"].replace("Z", "+00:00")) <= decision_at


class F1TrailTests(unittest.TestCase):
    def setUp(self):
        self.payload = _load("synthetic_f1_monthly_v1.json")
        self.result = run_f1_monthly(parse_snapshot(self.payload), decision_ats=DECISIONS)

    def test_manual_oracle_from_contract_example(self):
        trace = build_decision_trace(self.result)
        attempts = build_order_attempts(self.result)
        self.assertEqual((len(trace), len(attempts)), (15, 30))
        row = next(r for r in trace if r["decision_at"] == FIRST.isoformat() and r["instrument_id"] == "SYN-001")
        self.assertEqual((row["eligible"], row["reason"], row["selected"], row["outcome"], row["order_id"]),
                         (True, "ok", True, "ORDER_CREATED", "O-SYN-001"))
        self.assertEqual(row["portfolio_reason"], "targets_formed")
        self.assertLessEqual(datetime.fromisoformat(row["input_max_available_at"]), FIRST)
        created, filled = [a for a in attempts if a["order_id"] == "O-SYN-001"]
        self.assertEqual((created["seq"], created["status"], created["reason"], created["at"]),
                         (0, "PENDING", "awaiting_open", FIRST.isoformat()))
        # contrato-f1-sintetico.md fixes the first fill at 329 shares.
        self.assertEqual((filled["seq"], filled["status"], filled["reason"], filled["quantity"],
                          filled["filled"], filled["remaining"]), (1, "FILLED", "complete", 329, 329, 0))

    def test_ranks_follow_score_then_instrument(self):
        for decision_at in {r["decision_at"] for r in build_decision_trace(self.result)}:
            rows = [r for r in build_decision_trace(self.result) if r["decision_at"] == decision_at]
            ranked = sorted(rows, key=lambda r: r["rank"])
            scores = [Decimal(r["score"]) for r in ranked]
            self.assertEqual(scores, sorted(scores, reverse=True))
            self.assertEqual([r["rank"] for r in ranked], list(range(1, len(rows) + 1)))

    def test_trail_is_read_only_and_deterministic(self):
        before = deepcopy(self.result)
        first = _texts(self.result)
        self.assertEqual(self.result, before)
        self.assertEqual(first, _texts(self.result))
        again = run_f1_monthly(parse_snapshot(self.payload), decision_ats=DECISIONS)
        for key in ("orders", "fills", "ledger", "nav", "order_states"):
            self.assertEqual(again[key], self.result[key])
        self.assertEqual(again["manifest"]["run_id"], self.result["manifest"]["run_id"])
        self.assertEqual(first, _texts(again))

    def test_verify_accepts_clean_trail_and_manifest_hashes(self):
        trace, attempts = _texts(self.result)
        manifest = trail_manifest(self.result)
        self.assertEqual(manifest["run_id"], self.result["manifest"]["run_id"])
        verify_trail(trace, attempts, self.result, manifest)

    def test_tampering_is_rejected(self):
        trace, attempts = _texts(self.result)
        manifest = trail_manifest(self.result)
        lines = trace.splitlines()
        row = json.loads(lines[0])
        row["score"] = "9.99"
        forged = "\n".join([json.dumps(row, sort_keys=True, separators=(",", ":"))] + lines[1:]) + "\n"
        with self.assertRaisesRegex(TrailContractError, "hash mismatch"):
            verify_trail(forged, attempts, self.result, manifest)
        with self.assertRaisesRegex(TrailContractError, "differs from the result"):
            verify_trail(forged, attempts, self.result)  # no manifest: replay still catches it
        alines = attempts.splitlines()
        arow = json.loads(alines[1])
        arow["filled"] -= 1
        with self.assertRaisesRegex(TrailContractError, "balance"):
            verify_trail(trace, "\n".join([alines[0], json.dumps(arow, sort_keys=True), *alines[2:]]) + "\n",
                         self.result)

    def test_timestamp_and_enumeration_violations_rejected(self):
        trace, attempts = _texts(self.result)
        row = json.loads(trace.splitlines()[0])
        row["input_max_available_at"] = "2025-02-01T00:00:00+00:00"
        with self.assertRaisesRegex(TrailContractError, "after decision_at"):
            verify_trail(json.dumps(row) + "\n", attempts, self.result)
        row = json.loads(trace.splitlines()[0])
        row["reason"] = "free text"
        with self.assertRaisesRegex(TrailContractError, "enumeration"):
            verify_trail(json.dumps(row) + "\n", attempts, self.result)
        bad = deepcopy(self.result)
        bad["signals"] = (replace(bad["signals"][0], reason="made_up"),) + bad["signals"][1:]
        with self.assertRaisesRegex(TrailContractError, "made_up"):
            build_decision_trace(bad)
        arow = json.loads(attempts.splitlines()[1])
        arow["at"] = FIRST.isoformat()
        with self.assertRaisesRegex(TrailContractError, "not after decision_at"):
            verify_trail(trace, json.dumps(arow) + "\n", self.result)

    def test_future_data_does_not_change_trace_bytes(self):
        """Contraprova: corrupting everything with available_at > decision_at leaves the first decision intact."""
        payload = _load("synthetic_f1_v1.json")
        baseline = run_f1(parse_snapshot(payload), decision_at=FIRST)
        changed, touched = deepcopy(payload), 0
        for table in ("bars", "opens"):
            for row in changed[table]:
                if not _known(row, FIRST):
                    touched += 1
                    for key in ("open_price",):
                        if key in row:
                            row[key] = 777
        for row in changed["actions"]:
            if not _known(row, FIRST):
                touched += 1
                row["ratio"] = 7
        self.assertGreater(touched, 0)
        after = run_f1(parse_snapshot(changed), decision_at=FIRST)
        self.assertEqual(to_jsonl(build_decision_trace(after)).replace(after["manifest"]["run_id"], "R"),
                         to_jsonl(build_decision_trace(baseline)).replace(baseline["manifest"]["run_id"], "R"))

    def test_cancelled_order_is_a_terminal_attempt(self):
        payload = _load("synthetic_f1_v1.json")
        for row in payload["opens"]:
            if row["instrument_id"] == "SYN-001":
                row["tradable"] = False
        result = run_f1(parse_snapshot(payload), decision_at=FIRST)
        attempts = [a for a in build_order_attempts(result) if a["order_id"] == "O-SYN-001"]
        self.assertEqual([(a["seq"], a["status"], a["reason"], a["filled"]) for a in attempts],
                         [(0, "PENDING", "awaiting_open", 0), (1, "CANCELLED", "split_requires_new_order", 0)])
        verify_trail(*_texts(result), result)

    def test_ineligible_signal_is_not_selected(self):
        result = run_f1(parse_snapshot(_load("synthetic_f1_v1.json")), decision_at=FIRST)
        dropped = replace(result["signals"][0], eligible=False, score=None, reason="low_price")
        forged = {**result, "signals": (dropped,) + result["signals"][1:]}
        row = next(r for r in build_decision_trace(forged) if r["instrument_id"] == dropped.instrument_id)
        self.assertEqual((row["eligible"], row["score"], row["rank"], row["selected"], row["reason"]),
                         (False, None, None, False, "low_price"))
        self.assertEqual(row["outcome"], "ORDER_CREATED")  # order still exists in this forged result
        orders = tuple(o for o in result["orders"] if o["instrument_id"] != dropped.instrument_id)
        row = next(r for r in build_decision_trace({**forged, "orders": orders})
                   if r["instrument_id"] == dropped.instrument_id)
        self.assertEqual(row["outcome"], "INELIGIBLE")

    def test_controls(self):
        cash = run_f1_monthly(parse_snapshot(self.payload), decision_ats=DECISIONS, control_id="cash")
        self.assertEqual(_texts(cash), ("", ""))
        equal = run_f1_monthly(parse_snapshot(self.payload), decision_ats=DECISIONS, control_id="equal_weight")
        trace = build_decision_trace(equal)
        verify_trail(*_texts(equal), equal)
        ids = [r["instrument_id"] for r in trace if r["decision_at"] == FIRST.isoformat()]
        self.assertEqual([r["rank"] for r in trace[:len(ids)]], list(range(1, len(ids) + 1)))
        self.assertEqual(ids, sorted(ids))


SESSION = "2025-01-31"


def _adverse_payload():
    """Monthly fixture plus SYN-006 (no bar: suspended), SYN-007 (late bar), SYN-008 (low price)."""
    payload = _load("synthetic_f1_monthly_v1.json")
    for table in ("symbols", "memberships", "bars", "opens"):
        for row in [r for r in payload[table] if r["instrument_id"] == "SYN-005"]:
            for new in ("SYN-006", "SYN-007", "SYN-008"):
                clone = deepcopy(row)
                clone["instrument_id"] = new
                if "ticker" in clone:
                    clone["ticker"] = new.replace("SYN-", "SYN")
                payload[table].append(clone)
    payload["bars"] = [b for b in payload["bars"]
                       if not (b["instrument_id"] == "SYN-006" and b["session"] == SESSION)]
    for bar in payload["bars"]:
        if bar["instrument_id"] == "SYN-007" and bar["session"] == SESSION:
            bar["available_at"], bar["ingested_at"] = "2025-02-01T00:05:00Z", "2025-02-01T00:06:00Z"
        if bar["instrument_id"] == "SYN-008" and bar["session"] == SESSION:
            for key in ("open", "high", "low", "close"):
                bar[key] = 1.5
    return payload


def _rows(result):
    return {r["instrument_id"]: r for r in build_decision_trace(result)}


class AdverseTrailTests(unittest.TestCase):
    """Contraprova: selecionado, inelegível, suspenso e dado tardio apontam para suas input_keys."""

    def setUp(self):
        self.payload = _adverse_payload()
        self.result = run_f1(parse_snapshot(self.payload), decision_at=FIRST)
        self.rows = _rows(self.result)

    def test_each_reason_and_outcome(self):
        got = {i: (r["eligible"], r["reason"], r["outcome"], r["selected"]) for i, r in self.rows.items()}
        for ident in ("SYN-001", "SYN-002", "SYN-003", "SYN-004", "SYN-005"):
            self.assertEqual(got[ident], (True, "ok", "ORDER_CREATED", True))
        self.assertEqual(got["SYN-006"], (False, "missing_monthly_close", "INELIGIBLE", False))  # suspended
        self.assertEqual(got["SYN-007"], (False, "missing_monthly_close", "INELIGIBLE", False))  # late
        self.assertEqual(got["SYN-008"], (False, "low_price", "INELIGIBLE", False))
        self.assertTrue(all(r["portfolio_reason"] == "targets_formed" for r in self.rows.values()))
        verify_trail(*_texts(self.result), self.result)

    def test_input_keys_point_to_the_cause(self):
        month_end = lambda ident: f"bar:{ident}:{SESSION}"  # noqa: E731
        self.assertIn(month_end("SYN-001"), self.rows["SYN-001"]["input_keys"])
        self.assertIn(month_end("SYN-008"), self.rows["SYN-008"]["input_keys"])  # price that failed the filter
        for ident in ("SYN-006", "SYN-007"):  # the month-end bar is exactly what was not known
            self.assertNotIn(month_end(ident), self.rows[ident]["input_keys"])
            self.assertTrue(self.rows[ident]["input_keys"])
            self.assertIsNone(self.rows[ident]["score"])
            self.assertIsNone(self.rows[ident]["rank"])
            self.assertLessEqual(datetime.fromisoformat(self.rows[ident]["input_max_available_at"]), FIRST)

    def test_late_bar_content_cannot_change_the_trace(self):
        changed = deepcopy(self.payload)
        for bar in changed["bars"]:
            if bar["instrument_id"] == "SYN-007" and bar["session"] == SESSION:
                bar.update(open=50, high=51, low=49, close=50)  # would be eligible and top-ranked if used
        after = run_f1(parse_snapshot(changed), decision_at=FIRST)
        norm = lambda r: to_jsonl(build_decision_trace(r)).replace(r["manifest"]["run_id"], "R")  # noqa: E731
        self.assertEqual(norm(after), norm(self.result))
        self.assertEqual(after["orders"], self.result["orders"])

    def test_late_bar_becomes_known_at_the_next_decision(self):
        later = datetime(2025, 2, 28, 20, 7, tzinfo=timezone.utc)
        trace = build_decision_trace(run_f1_monthly(parse_snapshot(self.payload), decision_ats=DECISIONS[:2]))
        row = next(r for r in trace if r["decision_at"] == later.isoformat() and r["instrument_id"] == "SYN-007")
        self.assertEqual(row["reason"], "ok")  # the late close is known by the Feb decision
        self.assertIn(f"bar:SYN-007:{SESSION}", row["input_keys"])


if __name__ == "__main__":
    unittest.main()
