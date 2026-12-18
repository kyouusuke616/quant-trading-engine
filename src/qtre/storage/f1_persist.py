from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping

from qtre.data.snapshot import Snapshot
from qtre.reporting.f1_trail import build_decision_trace, build_order_attempts
from qtre.storage.repository import Storage, StorageError

NAV_STATUS = {"COMPLETE": "OK", "NAV_INCOMPLETO": "NAV_INCOMPLETO"}


def persist_f1_result(storage: Storage, snapshot: Snapshot, result: Mapping[str, Any], *,
                      started_at: datetime) -> str:
    manifest = result["manifest"]
    if manifest["snapshot_hash"] != snapshot.content_hash:
        raise StorageError("result was not produced from this snapshot")
    run_id = manifest["run_id"]
    trace = build_decision_trace(result)
    attempts = build_order_attempts(result)
    orders = {order["order_id"]: order for order in result["orders"]}
    with storage.transaction():
        if not storage.has_snapshot(snapshot.content_hash):
            storage.insert_snapshot(snapshot)
        storage.insert_run(
            run_id=run_id, content_hash=snapshot.content_hash, config=manifest,
            code_commit=manifest["code_hash"],
            environment=f"python {manifest['python_version']}",
            started_at=started_at, seed=None,
            seed_reason="deterministic engine; no stochastic component",
        )
        for order in result["orders"]:
            storage.insert_order(
                run_id=run_id, order_id=order["order_id"], instrument_id=order["instrument_id"],
                decision_at=order["created_at"], side=order["side"].upper(),
                quantity=order["quantity"],
            )
        for row in trace:
            storage.insert_decision_trace(
                run_id=run_id, decision_at=datetime.fromisoformat(row["decision_at"]),
                instrument_id=row["instrument_id"], eligible=row["eligible"],
                reason=row["reason"], selected=row["selected"],
                portfolio_reason=row["portfolio_reason"], outcome=row["outcome"],
                input_keys=row["input_keys"], feature_end_session=row["feature_end_session"],
                input_max_available_at=(None if row["input_max_available_at"] is None
                                        else datetime.fromisoformat(row["input_max_available_at"])),
                score=row["score"], rank=row["rank"], target_weight=row["target_weight"],
                order_id=row["order_id"],
            )
        for row in attempts:
            storage.insert_order_attempt(
                run_id=run_id, order_id=row["order_id"], seq=row["seq"],
                at=datetime.fromisoformat(row["at"]), status=row["status"], reason=row["reason"],
                quantity=row["quantity"], filled=row["filled"], remaining=row["remaining"],
            )
        for row in attempts:
            if row["seq"] == 0:
                storage.insert_order_input(run_id=run_id, order_id=row["order_id"],
                                           input_keys=row["input_keys"])
        for fill in result["fills"]:
            order = orders[fill["order_id"]]
            storage.insert_fill(
                run_id=run_id, order_id=order["order_id"], filled_at=fill["executed_at"],
                price=fill["price"], quantity=fill["quantity"], cost=fill["fees"],
                slippage=fill["spread_cost"] + fill["slippage_cost"],
            )
        for fill in result["fills"]:
            storage.insert_fill_detail(run_id=run_id, fill=fill,
                                       side=orders[fill["order_id"]]["side"].upper())
        for seq, event in enumerate(result["ledger"]):
            storage.insert_ledger_event(run_id=run_id, seq=seq, row=event)
        for row in result["nav"]:
            storage.insert_nav(
                run_id=run_id, session=row["session"], status=NAV_STATUS[row["status"]],
                cash=row["cash_brl"], nav=row["nav_brl"],
            )
            storage.insert_nav_detail(run_id=run_id, row=row)
    return run_id
