# Quant Trading Research Engine (QTRE)

**English** · [Português](#português)

## English

QTRE is a **data-integrity-first** research engine for Brazilian (B3) equities. Its main contribution today is the data layer: versioned, hash-identified, point-in-time snapshots in which every record says when it was observed, when it became available, and when it was ingested. Strategy research (12–2 cross-sectional momentum, and a planned supervised ML ranking study) sits on top of that layer, and it is only as trustworthy as the data beneath it.

> **Status:** the repository contains synthetic fixtures, synthetic signal/execution/accounting examples, independent replay, and an exploratory `yfinance` probe. **There is no validated backtest on B3 market data and no trained ML model.** Nothing here establishes B3 performance.

Reference documents: [technical specification](docs/especificacao-tecnica.md), [research roadmap](docs/roadmap-competencias.md), [project status](docs/status-projeto.md).

### 1. Data layer (the core)

**Snapshots.** `src/qtre/data/snapshot.py` parses versioned JSON snapshots ([schema 1](docs/contrato-snapshot-v1.md), [schema 2](docs/contrato-snapshot-v2.md)) and computes a SHA-256 over canonical JSON bytes (sorted keys, no whitespace). Identical content gives the same hash, and parsed records are frozen.

**Record types.** Raw `PriceBar`, `OpenEvent`, `CorporateAction`, `UniverseMembership`, and ticker history keyed by `instrument_id` (tickers are not identities). Prices are raw; adjustments are explicit corporate-action records, never silent rewrites.

**Three timestamps and provenance.** Each record carries provenance plus `observed_at`, `available_at`, and `ingested_at`. `Snapshot.available(collection, as_of)` returns only what was known at the cutoff, so downstream code can enforce `available_at <= decision_at`.

**Validation at the boundary.** The parser rejects duplicate keys or records, timezone-naive timestamps, invalid OHLC values, overlapping intervals, complete bars stamped before the close, and data later than the snapshot's `as_of`.

**Dated universe.** `qtre.universe.listed_members` reconstructs membership as of a date, including delistings. A delisting with a declared cash exit is distinguished from an unresolved one; the latter keeps NAV incomplete (`NAV_INCOMPLETO`) instead of being turned into a zero return. Missing data is never forward-filled into execution.

**What a hash does and does not prove.** A snapshot hash identifies validated content. It does not establish vendor authenticity, data rights, an official calendar, or freedom from bias. The calendar in the fixtures is an explicit synthetic list in `America/Sao_Paulo`, not an official B3 calendar.

**Real-data intake (planned, documented).** Before any market-data claim, the project defines how a historical B3 source must be requested and audited: [source request](docs/solicitacao-fonte-historica-b3-v1.md), [source-audit contract](docs/contrato-auditoria-fonte-historica-v1.md), [audit](docs/auditoria-fonte-historica-b3-2026-11-09.md), and [historical sample protocol](docs/protocolo-amostra-historica-b3-v1.md).

### 2. Exploratory `yfinance` probe

The optional adapter requests vendor OHLC, volume, dividends, and splits, then prints a coverage summary **without saving market prices** in this repository. `auto_adjust=False` disables extra automatic adjustment by the library; it does not certify that returned values are original traded prices.

```bash
pip install -e '.[yahoo]'
PYTHONPATH=src python3 -m qtre.data.yfinance_probe --start 2024-01-01 --end 2025-03-01
```

Defaults: `PETR4.SA`, `VALE3.SA`, `ITUB4.SA`, `BBDC4.SA`, `ABEV3.SA`; the end date is exclusive; `keepna=True` keeps missing rows for review. Checks cover OHLC finiteness and consistency, volume, corporate actions, duplicates, ordering, and out-of-range dates. Zero volume is `REVIEW`, invalid data `INCOMPLETE`, request failures `FETCH_ERROR`; the command exits with code 2 on a failed request or incomplete data. See the [probe report](docs/sondagem-yfinance-2026-11-04.md).

Limits: a row count cannot establish coverage against an official calendar. The probe does **not** create a causal `Snapshot` or feed the backtest. Its response has no per-record `available_at` or revision history, no versioned official calendar, no historical universe with delistings, and no opening events with verified publication times. The five-ticker cohort was picked in the present and does not rule out survivorship bias.

### 3. Synthetic engine on top of the data (F1 and F2)

These examples verify software mechanics and causal discipline, not Brazilian equity performance.

- `qtre.signals.momentum_12_2` applies the availability cutoff and computes scores.
- `qtre.backtest.run_f1` / `run_f1_two_formations` / `run_f1_monthly`: monthly decision, orders at the next open, fills with hypothetical costs, splits, dividends, suspensions, delistings, accounting entries, and NAV. Contracts: [F1](docs/contrato-f1-sintetico.md), [second formation](docs/contrato-f1-segunda-formacao.md), [intermediate sessions](docs/contrato-f1-sessoes-intermediarias.md), [third formation](docs/contrato-f1-terceira-formacao.md), [synthetic delisting](docs/contrato-f1-deslistagem-sintetica.md), [dividend receivable](docs/contrato-f1-recebivel-entre-formacoes.md).
- `qtre.reporting.write_f1_run` saves a run to a **new** directory (it refuses to overwrite); `replay_f1` verifies hashes and rebuilds cash, positions, receivables, and NAV from the saved files without calling the engine. Artifact schemas: [v1](docs/artefatos-f1-v1.md), [v3](docs/artefatos-f1-v3.md), [v4](docs/artefatos-f1-v4.md), [v5](docs/artefatos-f1-v5.md).
- F2 (synthetic scope): [pre-registered protocol](docs/protocolo-pesquisa-f2-v1.md), [causal audit](docs/auditoria-f2-v1.md), [`cash` and `equal_weight` controls](docs/controles-f2-v1.md), [cost sensitivity](docs/sensibilidade-custos-f2-v1.md), [run summary](docs/resumo-f2-v1.md), and a [comparative reader](docs/contrato-relatorio-comparativo-f2-v1.md).
- Four synthetic decisions are far too few for any out-of-sample claim. Supervised ML remains a plan ([ML protocol](docs/protocolo-ml-v1.md)); there is no trained model.

```python
from datetime import datetime, timezone
from qtre.backtest import run_f1_monthly
from qtre.data.snapshot import load_snapshot
from qtre.reporting import replay_f1, write_f1_run

snapshot = load_snapshot("examples/synthetic_f1_monthly_v1.json")
decisions = tuple(datetime(2025, month, day, 20, 7, tzinfo=timezone.utc)
                  for month, day in ((1, 31), (2, 28), (3, 31)))
result = run_f1_monthly(snapshot, decision_ats=decisions)
write_f1_run(snapshot, result, "/tmp/qtre-f1-monthly-example")
reconstructed = replay_f1("/tmp/qtre-f1-monthly-example")
```

Comparative F2 report (replays and causally audits each persisted run; exits with `INVALID_SOURCE` if an input fails):

```bash
PYTHONPATH=src python3 -m qtre.validation.comparative_report examples/f2_cost_sensitivity_v1
```

Add `--format json` for deterministic JSON. `NOT_COMPARABLE_EXECUTION_CHANGED` and `UNAVAILABLE_INCOMPLETE_NAV` mark comparisons or returns that must not be read as numbers.

### 4. Run the validation suite

Python 3.10+. The core and tests use only the standard library; live data probing is optional.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -c 'from qtre import load_snapshot; print(load_snapshot("examples/synthetic_normal_v1.json").content_hash)'
```

Regenerate fixtures with `python3 examples/generate_fixtures.py`, `generate_f1_fixture.py`, `generate_f1_rebalance_fixture.py`, and `generate_f1_monthly_fixture.py`; each overwrites only its own synthetic JSON in `examples/`. Prior corrected failures are recorded in the [review of 2026-11-04](docs/revisao-f1-2026-11-04.md).

---

## Português

O QTRE é um motor de pesquisa para ações da B3 com **prioridade na integridade dos dados**. Sua principal contribuição hoje é a camada de dados: snapshots versionados, identificados por hash e *point-in-time*, em que cada registro informa quando foi observado, quando ficou disponível e quando foi ingerido. A pesquisa de estratégia (momentum transversal 12–2 e um estudo planejado de ranking com ML supervisionado) fica sobre essa camada e só é tão confiável quanto os dados que a sustentam.

> **Status:** o repositório contém fixtures sintéticas, exemplos sintéticos de sinal/execução/contabilidade, replay independente e uma sondagem exploratória com `yfinance`. **Não existe backtest validado com dados de mercado da B3 nem modelo de ML treinado.** Nada aqui estabelece desempenho na B3.

Documentos de referência: [especificação técnica](docs/especificacao-tecnica.md), [roadmap de pesquisa](docs/roadmap-competencias.md), [status do projeto](docs/status-projeto.md).

### 1. Camada de dados (o núcleo)

**Snapshots.** `src/qtre/data/snapshot.py` lê snapshots JSON versionados ([schema 1](docs/contrato-snapshot-v1.md), [schema 2](docs/contrato-snapshot-v2.md)) e calcula SHA-256 sobre bytes JSON canônicos (chaves ordenadas, sem espaços). Conteúdo idêntico gera o mesmo hash, e os registros lidos são imutáveis.

**Tipos de registro.** `PriceBar` bruto, `OpenEvent`, `CorporateAction`, `UniverseMembership` e histórico de tickers indexado por `instrument_id` (ticker não é identidade). Os preços são brutos; ajustes são registros explícitos de eventos corporativos, nunca reescritas silenciosas.

**Três timestamps e proveniência.** Cada registro traz proveniência e `observed_at`, `available_at` e `ingested_at`. `Snapshot.available(collection, as_of)` devolve apenas o que era conhecido no corte, permitindo impor `available_at <= decision_at` adiante.

**Validação na borda.** O parser rejeita chaves ou registros duplicados, timestamps sem fuso, OHLC inválido, intervalos sobrepostos, barras completas antes do fechamento e dados posteriores ao `as_of` do snapshot.

**Universo datado.** `qtre.universe.listed_members` reconstrói a composição em uma data, incluindo deslistagens. Deslistagem com saída em dinheiro declarada é distinguida da não resolvida; esta mantém o NAV incompleto (`NAV_INCOMPLETO`) em vez de virar retorno zero. Dado ausente nunca é propagado (*forward-fill*) na execução.

**O que o hash prova e não prova.** O hash identifica conteúdo validado. Ele não estabelece autenticidade do fornecedor, direitos de uso, calendário oficial nem ausência de viés. O calendário das fixtures é uma lista sintética explícita em `America/Sao_Paulo`, não o calendário oficial da B3.

**Ingestão de dados reais (planejada, documentada).** Antes de qualquer afirmação com dados de mercado, o projeto define como a fonte histórica da B3 deve ser solicitada e auditada: [solicitação da fonte](docs/solicitacao-fonte-historica-b3-v1.md), [contrato de auditoria da fonte](docs/contrato-auditoria-fonte-historica-v1.md), [auditoria](docs/auditoria-fonte-historica-b3-2026-11-09.md) e [protocolo da amostra histórica](docs/protocolo-amostra-historica-b3-v1.md).

### 2. Sondagem exploratória com `yfinance`

O adaptador opcional busca OHLC, volume, dividendos e desdobramentos do fornecedor e imprime um resumo de cobertura **sem salvar preços de mercado** neste repositório. `auto_adjust=False` desativa ajuste automático adicional da biblioteca; não certifica que os valores sejam preços originalmente negociados.

```bash
pip install -e '.[yahoo]'
PYTHONPATH=src python3 -m qtre.data.yfinance_probe --start 2024-01-01 --end 2025-03-01
```

Padrão: `PETR4.SA`, `VALE3.SA`, `ITUB4.SA`, `BBDC4.SA`, `ABEV3.SA`; a data final é exclusiva; `keepna=True` mantém linhas ausentes para revisão. As checagens cobrem finitude e consistência de OHLC, volume, eventos corporativos, duplicatas, ordenação e datas fora do intervalo. Volume zero é `REVIEW`, dado inválido `INCOMPLETE`, falha de requisição `FETCH_ERROR`; o comando sai com código 2 em falha de requisição ou dado incompleto. Veja o [relatório da sondagem](docs/sondagem-yfinance-2026-11-04.md).

Limites: contagem de linhas não prova cobertura frente a um calendário oficial. A sondagem **não** cria um `Snapshot` causal nem alimenta o backtest. A resposta não traz `available_at` por registro nem histórico de revisões, calendário oficial versionado, universo histórico com deslistagens ou eventos de abertura com horário de publicação verificado. As cinco ações foram escolhidas no presente e não descartam viés de sobrevivência.

### 3. Motor sintético sobre os dados (F1 e F2)

Estes exemplos verificam a mecânica do software e a disciplina causal, não o desempenho de ações brasileiras.

- `qtre.signals.momentum_12_2` aplica o corte de disponibilidade e calcula os escores.
- `qtre.backtest.run_f1` / `run_f1_two_formations` / `run_f1_monthly`: decisão mensal, ordens na próxima abertura, execuções com custos hipotéticos, desdobramentos, dividendos, suspensões, deslistagens, lançamentos contábeis e NAV. Contratos: [F1](docs/contrato-f1-sintetico.md), [segunda formação](docs/contrato-f1-segunda-formacao.md), [sessões intermediárias](docs/contrato-f1-sessoes-intermediarias.md), [terceira formação](docs/contrato-f1-terceira-formacao.md), [deslistagem sintética](docs/contrato-f1-deslistagem-sintetica.md), [recebível de dividendo](docs/contrato-f1-recebivel-entre-formacoes.md).
- `qtre.reporting.write_f1_run` grava a execução em um diretório **novo** (recusa sobrescrever); `replay_f1` verifica hashes e reconstrói caixa, posições, recebíveis e NAV a partir dos arquivos, sem chamar o motor. Schemas de artefatos: [v1](docs/artefatos-f1-v1.md), [v3](docs/artefatos-f1-v3.md), [v4](docs/artefatos-f1-v4.md), [v5](docs/artefatos-f1-v5.md).
- F2 (escopo sintético): [protocolo pré-registrado](docs/protocolo-pesquisa-f2-v1.md), [auditoria causal](docs/auditoria-f2-v1.md), [controles `cash` e `equal_weight`](docs/controles-f2-v1.md), [sensibilidade a custos](docs/sensibilidade-custos-f2-v1.md), [resumo da execução](docs/resumo-f2-v1.md) e [leitor comparativo](docs/contrato-relatorio-comparativo-f2-v1.md).
- Quatro decisões sintéticas são pouquíssimas para qualquer afirmação fora da amostra. O ML supervisionado continua sendo um plano ([protocolo de ML](docs/protocolo-ml-v1.md)); não há modelo treinado.

```python
from datetime import datetime, timezone
from qtre.backtest import run_f1_monthly
from qtre.data.snapshot import load_snapshot
from qtre.reporting import replay_f1, write_f1_run

snapshot = load_snapshot("examples/synthetic_f1_monthly_v1.json")
decisions = tuple(datetime(2025, month, day, 20, 7, tzinfo=timezone.utc)
                  for month, day in ((1, 31), (2, 28), (3, 31)))
result = run_f1_monthly(snapshot, decision_ats=decisions)
write_f1_run(snapshot, result, "/tmp/qtre-f1-monthly-example")
reconstructed = replay_f1("/tmp/qtre-f1-monthly-example")
```

Relatório comparativo F2 (reexecuta o replay e a auditoria causal de cada execução gravada; sai com `INVALID_SOURCE` se uma entrada falhar):

```bash
PYTHONPATH=src python3 -m qtre.validation.comparative_report examples/f2_cost_sensitivity_v1
```

Use `--format json` para JSON determinístico. `NOT_COMPARABLE_EXECUTION_CHANGED` e `UNAVAILABLE_INCOMPLETE_NAV` indicam comparações ou retornos que não devem ser lidos como números.

### 4. Executar a suíte de validação

Python 3.10+. O núcleo e os testes usam apenas a biblioteca padrão; a sondagem de dados reais é opcional.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -c 'from qtre import load_snapshot; print(load_snapshot("examples/synthetic_normal_v1.json").content_hash)'
```

Regenere as fixtures com `python3 examples/generate_fixtures.py`, `generate_f1_fixture.py`, `generate_f1_rebalance_fixture.py` e `generate_f1_monthly_fixture.py`; cada um sobrescreve apenas seus próprios JSONs sintéticos em `examples/`. Falhas já corrigidas estão na [revisão de 2026-11-04](docs/revisao-f1-2026-11-04.md).

## Créditos / Credits

Ícones de alta/baixa (chevrons): [Icons8](https://icons8.com.br) — Chevron Up / Chevron Down.
Trend icons (chevrons): [Icons8](https://icons8.com) — Chevron Up / Chevron Down.
