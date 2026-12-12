# Quant Trading Research Engine (QTRE)

**English** · [Português](#português)

## English

### What it is
QTRE is a **data-integrity-first** research engine for Brazilian (B3) equities: versioned, SHA-256-identified, point-in-time snapshots (each record has `observed_at`, `available_at`, `ingested_at`), a causal momentum 12-2 signal, a next-open execution engine with costs and Decimal accounting, an independent replay, and a causal audit.

> **Status:** everything runs on **synthetic fixtures** (5 fictitious assets, a handful of decisions). There is **no validated backtest on B3 data, no trained ML model, and no profitability claim.** The results demonstrate software mechanics only.

Reference: [technical specification](docs/especificacao-tecnica.md), [roadmap](docs/roadmap-competencias.md), [project status](docs/status-projeto.md), [short summary](docs/resumo-curto.md), [docs index](docs/README.md).

### Repository map
`src/qtre/` core (data, calendar, universe, signals, backtest, validation, reporting, panel) · `tests/` · `tools/` · `examples/` fixtures · `report/` · `docs/` ([index](docs/README.md)) · [principal roadmap](ROADMAP-PRINCIPAL.md) · `AGENTS.md` development rules.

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

### Web panel (informational)
A bilingual (EN/PT) Next.js panel in `app/`, `components/`, `lib/`, `i18n/`, `messages/`, backed by a stdlib Python API (`src/qtre/panel/`, `api/*.py`):
- **Simulation tab:** runs the monthly F1 engine (or the `cash` / `equal_weight` controls) on the embedded synthetic fixture, with bounded cost and sizing parameters. Engine logic is unchanged; only parameters `F1Config` already accepts are exposed.
- **Asset tab:** descriptive quote/return analysis from a public, unofficial source without per-record `available_at`. It does **not** feed the backtest and must not be used for simulated decisions.

```bash
npm install
make panel      # terminal 1: local Python API on 127.0.0.1:8000
npm run dev     # terminal 2: Next.js; /api/* is proxied to the Python API
npm test        # vitest (lib/*.test.ts); also: npm run typecheck, npm run build
```
In production (Vercel) `api/*.py` is served directly; see `vercel.json`.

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

### Mapa do repositório
`src/qtre/` núcleo (dados, calendário, universo, sinais, backtest, validação, relatórios, painel) · `tests/` · `tools/` · `examples/` fixtures · `report/` · `docs/` ([índice](docs/README.md)) · [roadmap principal](ROADMAP-PRINCIPAL.md) · `AGENTS.md` regras de desenvolvimento.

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

### Painel web (informativo)
Painel Next.js bilíngue (EN/PT) em `app/`, `components/`, `lib/`, `i18n/`, `messages/`, com API Python só com biblioteca padrão (`src/qtre/panel/`, `api/*.py`):
- **Aba de simulação:** roda o motor F1 mensal (ou os controles `cash` / `equal_weight`) na fixture sintética embutida, com parâmetros de custo e dimensionamento limitados. A lógica do motor não muda; só se expõem parâmetros que o `F1Config` já aceita.
- **Aba de ativo:** análise descritiva de cotações/retornos de fonte pública não oficial, sem `available_at` por registro. **Não** alimenta o backtest e não deve ser usada em decisões simuladas.

```bash
npm install
make panel      # terminal 1: API Python local em 127.0.0.1:8000
npm run dev     # terminal 2: Next.js; /api/* é encaminhado à API Python
npm test        # vitest (lib/*.test.ts); também: npm run typecheck, npm run build
```
Em produção (Vercel), `api/*.py` é servido diretamente; veja `vercel.json`.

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
