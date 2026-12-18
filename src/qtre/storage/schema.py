TABLES = {
    "snapshot": """
CREATE TABLE IF NOT EXISTS snapshot (
  content_hash   TEXT PRIMARY KEY,
  snapshot_id    TEXT NOT NULL,
  as_of          TEXT NOT NULL,
  calendar_id    TEXT NOT NULL
) STRICT""",
    "bar": """
CREATE TABLE IF NOT EXISTS bar (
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
    "open_quote": """
CREATE TABLE IF NOT EXISTS open_quote (
  content_hash   TEXT NOT NULL REFERENCES snapshot(content_hash),
  instrument_id  TEXT NOT NULL,
  session        TEXT NOT NULL,
  open_price     TEXT NOT NULL,
  currency       TEXT NOT NULL,
  tradable       INTEGER NOT NULL CHECK (tradable IN (0, 1)),
  source_id      TEXT NOT NULL,
  source_version TEXT NOT NULL,
  observed_at    TEXT NOT NULL,
  available_at   TEXT NOT NULL,
  ingested_at    TEXT NOT NULL,
  PRIMARY KEY (content_hash, instrument_id, session)
) STRICT""",
    "corporate_action": """
CREATE TABLE IF NOT EXISTS corporate_action (
  content_hash   TEXT NOT NULL REFERENCES snapshot(content_hash),
  action_id      TEXT NOT NULL,
  instrument_id  TEXT NOT NULL,
  kind           TEXT NOT NULL CHECK (kind IN ('split', 'dividend', 'delisting')),
  announced_at   TEXT NOT NULL,
  ex_session     TEXT NOT NULL,
  ratio          TEXT,
  cash_per_share TEXT,
  pay_session    TEXT,
  exit_cash_per_share TEXT,
  record_session TEXT,
  successor_id   TEXT,
  source_id      TEXT NOT NULL,
  source_version TEXT NOT NULL,
  observed_at    TEXT NOT NULL,
  available_at   TEXT NOT NULL,
  ingested_at    TEXT NOT NULL,
  PRIMARY KEY (content_hash, action_id)
) STRICT""",
    "membership": """
CREATE TABLE IF NOT EXISTS membership (
  content_hash   TEXT NOT NULL REFERENCES snapshot(content_hash),
  instrument_id  TEXT NOT NULL,
  valid_from     TEXT NOT NULL,
  valid_to       TEXT,
  status         TEXT NOT NULL CHECK (status IN ('listed', 'suspended', 'delisted')),
  reason         TEXT NOT NULL,
  source_id      TEXT NOT NULL,
  source_version TEXT NOT NULL,
  observed_at    TEXT NOT NULL,
  available_at   TEXT NOT NULL,
  ingested_at    TEXT NOT NULL,
  PRIMARY KEY (content_hash, instrument_id, valid_from)
) STRICT""",
    "symbol_history": """
CREATE TABLE IF NOT EXISTS symbol_history (
  content_hash   TEXT NOT NULL REFERENCES snapshot(content_hash),
  instrument_id  TEXT NOT NULL,
  ticker         TEXT NOT NULL,
  valid_from     TEXT NOT NULL,
  valid_to       TEXT,
  source_id      TEXT NOT NULL,
  source_version TEXT NOT NULL,
  observed_at    TEXT NOT NULL,
  available_at   TEXT NOT NULL,
  ingested_at    TEXT NOT NULL,
  PRIMARY KEY (content_hash, instrument_id, valid_from)
) STRICT""",
    "decision_trace": """
CREATE TABLE IF NOT EXISTS decision_trace (
  run_id         TEXT NOT NULL REFERENCES run(run_id),
  decision_at    TEXT NOT NULL,
  instrument_id  TEXT NOT NULL,
  feature_end_session TEXT,
  input_max_available_at TEXT,
  eligible       INTEGER NOT NULL CHECK (eligible IN (0, 1)),
  reason         TEXT NOT NULL CHECK (reason IN (
    'ok', 'insufficient_membership_history', 'missing_monthly_close', 'low_price',
    'insufficient_liquidity', 'incomplete_corporate_action',
    'missing_window_close', 'zero_variance')),
  score          TEXT,
  rank           INTEGER CHECK (rank IS NULL OR rank >= 1),
  selected       INTEGER NOT NULL CHECK (selected IN (0, 1)),
  portfolio_reason TEXT NOT NULL CHECK (portfolio_reason IN (
    'targets_formed', 'fewer_than_five_eligible', 'no_eligible', 'cash_control')),
  target_weight  TEXT,
  outcome        TEXT NOT NULL CHECK (outcome IN (
    'ORDER_CREATED', 'NOT_SELECTED', 'INELIGIBLE', 'PORTFOLIO_NOT_FORMED', 'ZERO_QUANTITY')),
  order_id       TEXT,
  input_keys     TEXT NOT NULL,
  PRIMARY KEY (run_id, decision_at, instrument_id),
  CHECK (selected = 0 OR (eligible = 1 AND rank IS NOT NULL)),
  CHECK (eligible = 1 OR (score IS NULL AND rank IS NULL AND selected = 0 AND outcome = 'INELIGIBLE')),
  CHECK (outcome <> 'INELIGIBLE' OR eligible = 0),
  CHECK ((outcome = 'ORDER_CREATED') = (order_id IS NOT NULL)),
  CHECK (outcome <> 'ORDER_CREATED' OR selected = 1)
) STRICT""",
    "fill_detail": """
CREATE TABLE IF NOT EXISTS fill_detail (
  run_id         TEXT NOT NULL,
  fill_id        TEXT NOT NULL,
  order_id       TEXT NOT NULL,
  instrument_id  TEXT NOT NULL,
  session        TEXT NOT NULL,
  side           TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
  quantity       INTEGER NOT NULL CHECK (quantity > 0),
  reference_price TEXT NOT NULL,
  reference_notional TEXT NOT NULL,
  notional_brl   TEXT NOT NULL,
  spread_cost    TEXT NOT NULL,
  slippage_cost  TEXT NOT NULL,
  fees           TEXT NOT NULL,
  cash_debit     TEXT,
  cash_credit    TEXT,
  basis_removed  TEXT,
  realized_pnl   TEXT,
  source_key     TEXT NOT NULL,
  input_available_at TEXT NOT NULL,
  model_id       TEXT NOT NULL,
  PRIMARY KEY (run_id, fill_id),
  FOREIGN KEY (run_id, order_id) REFERENCES orders(run_id, order_id),
  CHECK ((side = 'BUY' AND cash_debit IS NOT NULL AND cash_credit IS NULL)
      OR (side = 'SELL' AND cash_credit IS NOT NULL AND cash_debit IS NULL))
) STRICT""",
    "ledger_event": """
CREATE TABLE IF NOT EXISTS ledger_event (
  run_id         TEXT NOT NULL REFERENCES run(run_id),
  seq            INTEGER NOT NULL CHECK (seq >= 0),
  event_id       TEXT NOT NULL,
  session        TEXT NOT NULL,
  kind           TEXT NOT NULL,
  instrument_id  TEXT NOT NULL,
  quantity       INTEGER NOT NULL,
  cost_basis     TEXT NOT NULL,
  cash_delta     TEXT NOT NULL,
  cash_brl       TEXT NOT NULL,
  receivable_brl TEXT NOT NULL,
  basis_removed  TEXT,
  realized_pnl   TEXT,
  PRIMARY KEY (run_id, seq)
) STRICT""",
    "nav_detail": """
CREATE TABLE IF NOT EXISTS nav_detail (
  run_id         TEXT NOT NULL,
  session        TEXT NOT NULL,
  valued_at      TEXT NOT NULL,
  receivable_brl TEXT NOT NULL,
  positions_value_brl TEXT,
  missing_marks  TEXT NOT NULL,
  PRIMARY KEY (run_id, session),
  FOREIGN KEY (run_id, session) REFERENCES nav(run_id, session)
) STRICT""",
    "nav_mark": """
CREATE TABLE IF NOT EXISTS nav_mark (
  run_id         TEXT NOT NULL,
  session        TEXT NOT NULL,
  instrument_id  TEXT NOT NULL,
  quantity       INTEGER NOT NULL CHECK (quantity > 0),
  price          TEXT NOT NULL,
  source_key     TEXT NOT NULL,
  PRIMARY KEY (run_id, session, instrument_id),
  FOREIGN KEY (run_id, session) REFERENCES nav(run_id, session)
) STRICT""",
    "order_input": """
CREATE TABLE IF NOT EXISTS order_input (
  run_id         TEXT NOT NULL,
  order_id       TEXT NOT NULL,
  input_keys     TEXT NOT NULL,
  PRIMARY KEY (run_id, order_id),
  FOREIGN KEY (run_id, order_id) REFERENCES orders(run_id, order_id)
) STRICT""",
    "run": """
CREATE TABLE IF NOT EXISTS run (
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
CREATE TABLE IF NOT EXISTS orders (
  run_id         TEXT NOT NULL REFERENCES run(run_id),
  order_id       TEXT NOT NULL,
  instrument_id  TEXT NOT NULL,
  decision_at    TEXT NOT NULL,
  side           TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
  quantity       INTEGER NOT NULL CHECK (quantity > 0),
  PRIMARY KEY (run_id, order_id)
) STRICT""",
    "order_attempt": """
CREATE TABLE IF NOT EXISTS order_attempt (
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
CREATE TABLE IF NOT EXISTS fill (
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
CREATE TABLE IF NOT EXISTS nav (
  run_id         TEXT NOT NULL REFERENCES run(run_id),
  session        TEXT NOT NULL,
  cash           TEXT,
  nav            TEXT,
  status         TEXT NOT NULL CHECK (status IN ('OK', 'NAV_INCOMPLETO')),
  PRIMARY KEY (run_id, session),
  CHECK ((status = 'OK' AND nav IS NOT NULL AND cash IS NOT NULL) OR (status = 'NAV_INCOMPLETO' AND nav IS NULL))
) STRICT""",
    "experiment_log": """
CREATE TABLE IF NOT EXISTS experiment_log (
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
                f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} BEFORE {action} ON {table} "
                f"BEGIN SELECT RAISE(ABORT, 'append-only table: {table}'); END"
            )
    return statements


STATEMENTS = [*TABLES.values(), *_append_only_triggers()]
