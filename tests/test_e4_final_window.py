"""E4 final-window guard: seal, single opening, chained log, static isolation."""

import ast
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qtre.validation.final_window import (FinalWindowError, FinalWindowGuard, create_seal,
                                          verify_access_log)
from qtre.validation.selection import AttemptRegistry

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def setup(base: Path):
    registry = AttemptRegistry()
    registry.register(strategy_id="momentum_12_2", params={}, sharpe_per_period=0.1, n_obs=4)
    registry.save(base / "attempts.jsonl")
    (base / "protocolo.md").write_text("protocolo\n")
    (base / "final_data_manifest.json").write_text('{"final":"manifest"}\n')
    create_seal(base / "seal.json", base_dir=base, protocol_docs=[base / "protocolo.md"],
                cuts={"final_start": "2025-03-01"}, registry_path=base / "attempts.jsonl",
                final_data_manifest=base / "final_data_manifest.json", now=NOW)
    return FinalWindowGuard(base / "seal.json", base / "access_log.jsonl", base)


class FinalWindowTests(unittest.TestCase):
    def test_sealed_window_opens_once_and_logs_the_chain(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            guard = setup(base)
            self.assertEqual(guard.open("final evaluation", NOW), base / "final_data_manifest.json")
            rows = verify_access_log((base / "access_log.jsonl").read_text())
            self.assertEqual([r["event"] for r in rows], ["opened"])
            with self.assertRaises(FinalWindowError):
                guard.open("again", NOW)
            rows = verify_access_log((base / "access_log.jsonl").read_text())
            self.assertEqual([r["event"] for r in rows], ["opened", "refused"])

    def test_opening_without_seal_is_refused(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            guard = FinalWindowGuard(base / "seal.json", base / "access_log.jsonl", base)
            with self.assertRaises(FinalWindowError):
                guard.open("no seal", NOW)
            rows = verify_access_log((base / "access_log.jsonl").read_text())
            self.assertEqual([r["event"] for r in rows], ["refused"])

    def test_new_attempt_after_seal_invalidates_it(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            guard = setup(base)
            registry = AttemptRegistry.load(base / "attempts.jsonl")
            registry.register(strategy_id="mean_reversion_zscore", params={"window": 20},
                              sharpe_per_period=0.2, n_obs=4)
            registry.save(base / "attempts.jsonl")
            with self.assertRaisesRegex(FinalWindowError, "new attempts"):
                guard.open("after new attempt", NOW)

    def test_changed_protocol_cuts_or_seal_are_refused(self):
        for target in ("protocolo.md", "seal.json", "final_data_manifest.json"):
            with self.subTest(target=target), TemporaryDirectory() as tmp:
                base = Path(tmp)
                guard = setup(base)
                path = base / target
                path.write_text(path.read_text().replace("protocolo", "outro").replace("final", "fin4l"))
                with self.assertRaises(FinalWindowError):
                    guard.open("tampered", NOW)

    def test_seal_is_write_once(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            setup(base)
            with self.assertRaises(FinalWindowError):
                create_seal(base / "seal.json", base_dir=base, protocol_docs=[], cuts={},
                            registry_path=base / "attempts.jsonl",
                            final_data_manifest=base / "final_data_manifest.json")

    def test_tampering_with_the_access_log_breaks_the_chain(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            guard = setup(base)
            guard.open("evaluation", NOW)
            with self.assertRaises(FinalWindowError):
                guard.open("again", NOW)
            log = base / "access_log.jsonl"
            lines = log.read_text().splitlines()
            first = json.loads(lines[0])
            first["reason"] = "rewritten"
            log.write_text("\n".join([json.dumps(first, sort_keys=True)] + lines[1:]) + "\n")
            with self.assertRaises(FinalWindowError):
                verify_access_log(log.read_text())
            with self.assertRaises(FinalWindowError):
                guard.open("after tamper", NOW)

    def test_development_code_never_imports_or_names_the_final_window(self):
        offenders = []
        for path in sorted((ROOT / "src" / "qtre").rglob("*.py")) + sorted((ROOT / "tools").glob("*.py")):
            if path.name == "final_window.py":
                continue
            tree = ast.parse(path.read_text(), filename=str(path))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""] + [a.name for a in node.names]
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    names = [node.value] if "final_test" in node.value else []
                if any("final_window" in n or "final_test" in n for n in names):
                    offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
