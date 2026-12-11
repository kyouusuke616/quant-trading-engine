# Trilha de decisão E1 (sintético) v1

Módulo: `src/qtre/reporting/decision_trail.py`; testes: `tests/test_e1_decision_trail.py`.

**Objetivo/hipótese:** cada data de decisão fica registrada com sinal (score), alvo, ordens, `available_at` do insumo e hash da configuração, de modo que adulteração ou look-ahead sejam detectáveis. Não altera motor, cálculos Decimal ou estratégia; apenas serializa saídas já produzidas.

**Formato:** JSONL canônico, uma entrada por `decision_at`, ativos ordenados por código, Decimals como string. Cada entrada traz `prev_hash` e `hash` = SHA-256(prev_hash + JSON canônico do corpo), com `schema`, `run_id`, `config_hash`, `seq`. `verify_jsonl` refaz a cadeia e rejeita: hash/ligação quebrados, sequência ou `decision_at` não crescente, `config_hash` diferente do esperado, `available_at > decision_at` e fill planejado na mesma data da decisão ou antes (next-open).

**Limitações:** só dados sintéticos, sem inferência sobre B3. A cadeia detecta edição parcial, não reescrita completa da cadeia por quem controla o arquivo (sem assinatura nem âncora externa). Não está integrada ao motor (`src/qtre/backtest/`): quem chama fornece as saídas, e o módulo não verifica que score/ordens coincidem com o motor (E1b faria a captura e comparação de equivalência). Motivos são strings livres, ainda sem enumeração contratual (E1a). Não cobre `order_attempts.jsonl` nem fills/ledger/NAV.
