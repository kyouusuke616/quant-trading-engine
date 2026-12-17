TABLES = {
    "snapshot": """
CREATE TABLE snapshot (
  content_hash   TEXT PRIMARY KEY,
  snapshot_id    TEXT NOT NULL,
  as_of          TEXT NOT NULL,
  calendar_id    TEXT NOT NULL
) STRICT""",
    "bar": """
CREATE TABLE bar (
  content_hash   TEXT NOT NULL REFERENCES snapshot(content_hash),
  instrument_id  TEXT NOT NULL,
  session        TEXT NOT NULL,
  open           TEXT NOT NULL,
  high           TEXT NOT NULL,
  low            TEXT NOT NULL,
  close          TEXT NOT NULL,
  volume_shares  INTEGER NOT NULL,
  volume_brl     TEXT NOT NULL,
  currency       TEXT NOT NULL,
  source_id      TEXT NOT NULL,
  source_version TEXT NOT NULL,
  observed_at    TEXT NOT NULL,
  available_at   TEXT NOT NULL,
  ingested_at    TEXT NOT NULL,
  PRIMARY KEY (content_hash, instrument_id, session)
) STRICT""",
    "run": """
CREATE TABLE run (
  run_id         TEXT PRIMARY KEY,
  content_hash   TEXT NOT NULL REFERENCES snapshot(content_hash),
  config_json    TEXT NOT NULL,
  config_sha256  TEXT NOT NULL,
  code_commit    TEXT NOT NULL,
  environment    TEXT NOT NULL,
  seed           INTEGER,
  seed_reason    TEXT,
  started_at     TEXT NOT NULL,
  CHECK (seed IS NOT NULL OR seed_reason IS NOT NULL)
) STRICT""",
    "orders": """
CREATE TABLE orders (
  run_id         TEXT NOT NULL REFERENCES run(run_id),
  order_id       TEXT NOT NULL,
  instrument_id  TEXT NOT NULL,
  decision_at    TEXT NOT NULL,
  side           TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
  quantity       INTEGER NOT NULL CHECK (quantity > 0),
  PRIMARY KEY (run_id, order_id)
) STRICT""",
    "order_attempt": """
CREATE TABLE order_attempt (
  run_id         TEXT NOT NULL,
  order_id       TEXT NOT NULL,
  seq            INTEGER NOT NULL CHECK (seq >= 0),
  at             TEXT NOT NULL,
  status         TEXT NOT NULL CHECK (status IN ('PENDING', 'FILLED', 'EXPIRED', 'CANCELLED')),
  reason         TEXT NOT NULL,
  quantity       INTEGER NOT NULL,
  filled         INTEGER NOT NULL CHECK (filled >= 0),
  remaining      INTEGER NOT NULL CHECK (remaining >= 0),
  PRIMARY KEY (run_id, order_id, seq),
  FOREIGN KEY (run_id, order_id) REFERENCES orders(run_id, order_id),
  CHECK (filled + remaining = quantity)
) STRICT""",
    "fill": """
CREATE TABLE fill (
  run_id         TEXT NOT NULL,
  order_id       TEXT NOT NULL,
  filled_at      TEXT NOT NULL,
  price          TEXT NOT NULL,
  quantity       INTEGER NOT NULL CHECK (quantity > 0),
  cost           TEXT NOT NULL,
  slippage       TEXT NOT NULL,
  PRIMARY KEY (run_id, order_id, filled_at),
  FOREIGN KEY (run_id, order_id) REFERENCES orders(run_id, order_id)
) STRICT""",
    "nav": """
CREATE TABLE nav (
  run_id         TEXT NOT NULL REFERENCES run(run_id),
  session        TEXT NOT NULL,
  cash           TEXT,
  nav            TEXT,
  status         TEXT NOT NULL CHECK (status IN ('OK', 'NAV_INCOMPLETO')),
  PRIMARY KEY (run_id, session),
  CHECK ((status = 'OK' AND nav IS NOT NULL AND cash IS NOT NULL) OR (status = 'NAV_INCOMPLETO' AND nav IS NULL))
) STRICT""",
    "experiment_log": """
CREATE TABLE experiment_log (
  entry_id       INTEGER PRIMARY KEY,
  run_id         TEXT REFERENCES run(run_id),
  kind           TEXT NOT NULL CHECK (kind IN ('HIPOTESE', 'TENTATIVA', 'SPLIT', 'BASELINE')),
  payload_json   TEXT NOT NULL,
  registered_at  TEXT NOT NULL
) STRICT""",
}


def _append_only_triggers() -> list[str]:
    statements = []
    for table in TABLES:
        for action in ("UPDATE", "DELETE"):
            statements.append(
                f"CREATE TRIGGER {table}_no_{action.lower()} BEFORE {action} ON {table} "
                f"BEGIN SELECT RAISE(ABORT, 'append-only table: {table}'); END"
            )
    return statements


STATEMENTS = [*TABLES.values(), *_append_only_triggers()]
