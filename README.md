# Quant Trading Research Engine (QTRE)

**English** · [Português](#português)

## English

### What it is
QTRE is a **data-integrity-first** research engine for Brazilian (B3) equities: versioned, SHA-256-identified, point-in-time snapshots (each record has `observed_at`, `available_at`, `ingested_at`), a causal momentum 12-2 signal, a next-open execution engine with costs and Decimal accounting, an independent replay, and a causal audit.

> **Status:** everything runs on **synthetic fixtures** (5 fictitious assets, a handful of decisions). There is **no validated backtest on B3 data, no trained ML model, and no profitability claim.** The results demonstrate software mechanics only.

Reference: [technical specification](docs/especificacao-tecnica.md), [roadmap](docs/roadmap-competencias.md), [project status](docs/status-projeto.md), [short summary](docs/resumo-curto.md).

### Install
Python 3.10+. The core and its tests use only the standard library; no install is needed.

```bash
git clone <repo-url> quant-trading-engine && cd quant-trading-engine
make setup   # optional: creates .venv with pinned dev tools (pytest, hypothesis, ruff)
```

### Reproduce
```bash
make core-test   # unittest suite, standard library only
make all         # regenerates report/figures and runs the synthetic experiment (no .venv needed)
make check       # full gate (lint, format, config, pytest); requires `make setup`
```
`make all` = `make report` (three SVG figures in `report/figures/` from the persisted, audited F2 runs) + `make experiment` (offline F1 run, replay and audit, recorded under `.runs/`).

### Summary result (synthetic)
- The F1 synthetic run finishes with `audit_status: VALID`; replay rebuilds cash, positions, receivables and NAV from saved files without calling the engine.
- Incomplete NAV marks (e.g. unresolved delisting) are reported as `NAV_INCOMPLETO` and drawn as gaps, never as zero returns.
- F2 cost-sensitivity and `cash` / `equal_weight` controls run on four synthetic decisions: far too few for any statistical claim. See [F2 summary](docs/resumo-f2-v1.md) and [REPORT](report/REPORT.md).

### Limitations
- Synthetic data only; the calendar is an explicit synthetic list, not the official B3 calendar.
- A snapshot hash identifies validated content; it does not prove vendor authenticity, data rights or absence of bias.
- Real-data intake is only documented ([source request](docs/solicitacao-fonte-historica-b3-v1.md), [audit contract](docs/contrato-auditoria-fonte-historica-v1.md), [sample protocol](docs/protocolo-amostra-historica-b3-v1.md)); the request was not sent.
- The optional `yfinance` probe (`pip install -e '.[yahoo]'`) prints coverage only, saves no prices and does not feed the backtest; its five tickers were chosen in the present (survivorship bias).
- Supervised ML is a plan ([protocol](docs/protocolo-ml-v1.md)); synthetic fixtures cannot establish statistical significance.

---

## Português

### O que é
O QTRE é um motor de pesquisa para ações da B3 com **prioridade na integridade dos dados**: snapshots versionados, com hash SHA-256 e *point-in-time* (cada registro tem `observed_at`, `available_at`, `ingested_at`), sinal causal de momentum 12-2, motor de execução na próxima abertura com custos e contabilidade em Decimal, replay independente e auditoria causal.

> **Status:** tudo roda sobre **fixtures sintéticas** (5 ativos fictícios, poucas decisões). **Não há backtest validado com dados da B3, modelo de ML treinado nem alegação de rentabilidade.** Os resultados demonstram apenas a mecânica do software.

Referências: [especificação técnica](docs/especificacao-tecnica.md), [roadmap](docs/roadmap-competencias.md), [status](docs/status-projeto.md), [resumo curto](docs/resumo-curto.md).

### Instalar
Python 3.10+. O núcleo e os testes usam só a biblioteca padrão; nada a instalar.

```bash
git clone <url-do-repo> quant-trading-engine && cd quant-trading-engine
make setup   # opcional: cria .venv com ferramentas de desenvolvimento fixadas
```

### Reproduzir
```bash
make core-test   # suíte unittest, só biblioteca padrão
make all         # regenera report/figures e roda o experimento sintético (sem .venv)
make check       # gate completo (lint, formato, config, pytest); exige `make setup`
```

### Resultado resumido (sintético)
- A execução sintética F1 termina com `audit_status: VALID`; o replay reconstrói caixa, posições, recebíveis e NAV sem chamar o motor.
- NAV incompleto (ex.: deslistagem não resolvida) é `NAV_INCOMPLETO` e aparece como lacuna, nunca como retorno zero.
- A sensibilidade a custos e os controles da F2 usam quatro decisões sintéticas: insuficientes para qualquer conclusão estatística. Veja [resumo F2](docs/resumo-f2-v1.md) e [REPORT](report/REPORT.md).

### Limitações
- Apenas dados sintéticos; calendário sintético explícito, não o oficial da B3.
- O hash identifica conteúdo validado; não prova autenticidade do fornecedor, direitos de uso nem ausência de viés.
- A ingestão de dados reais está apenas documentada; a solicitação à fonte não foi enviada.
- A sondagem `yfinance` não salva preços nem alimenta o backtest; as cinco ações foram escolhidas no presente (viés de sobrevivência).
- ML supervisionado é plano ([protocolo](docs/protocolo-ml-v1.md)); não há modelo treinado.

## Créditos / Credits

Ícones de alta/baixa (chevrons): [Icons8](https://icons8.com.br) — Chevron Up / Chevron Down.
Trend icons (chevrons): [Icons8](https://icons8.com) — Chevron Up / Chevron Down.
