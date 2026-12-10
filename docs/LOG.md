# Controle semanal

Três linhas por semana: o que ficou pronto, o que quebrou, o que corta ou adia.

## Semana 1 — Fundação e dados (09/12/2026)

- **Pronto:** pipeline offline reproduzível (`src/qtre/data/pipeline.py`, `make data`) que persiste `data/bars.csv` e `data/manifest.json` com `collected_at`, hashes e validação (sem NaN/vazios, ordenado, sem duplicatas); teste `tests/test_data_pipeline.py`.
- **Quebrou/pendente:** CI verde na linha integrada exige novo run hospedado (sem push/commit nesta entrega); download real de preços segue bloqueado pelo gate de fonte B3.
- **Corta/adia:** formato de persistência = CSV (core sem dependências); parquet só fora do core, se justificado.

## Semana 3 — Custos e métricas (09/12/2026)

- **Pronto:** `metrics.py` (retorno, drawdown e duração, vol., Sharpe, CAGR, giro) e `charts.py` (SVG), com oráculos manuais em `tests/test_f3_metrics.py`; `make core-test` → 159 testes OK.
- **Quebrou/pendente:** exposição bruta/líquida não implementada; métricas ainda não integradas a `summarize_f1_run`; `make check` não rodado (sem `.venv`); o run sintético de 4 ciclos tem NAV incompleto, então as métricas ficam `NAV_INCOMPLETO` nele.
- **Corta/adia:** Sharpe/vol. sobre série sintética curta são só mecânica, não evidência; sem inferência estatística.
- **Atualização (semana 3):** exposição (`exposure`) implementada e `summarize_f1_run` agora devolve `metrics` (252 sessões/ano; Sharpe só com taxa livre explícita); `make core-test` → 160 testes OK; run sintético de 4 ciclos segue `NAV_INCOMPLETO`.

## Semana 4 — Estratégias clássicas (09/12/2026)

- **Pronto:** interface `Strategy` tipada, `Momentum12_2` e `MeanReversionZScore` (N=20) em `src/qtre/signals/strategy.py`; pré-registro v1; 4 testes (oráculo manual, causalidade, janela plana).
- **Pendente:** ligar estratégias ao motor F1 (seleção/manifesto por `strategy_id`) e rodar em ≥ 2 ativos reais com custos — bloqueado por F3.
- **Corta/adia:** sem ajuste por ações corporativas no z-score v1.
- **Atualização:** estratégias ligadas ao motor F1 (`strategy=`; default inalterado, `run_id` idêntico); reversão na fixture: 0 ordens, só mecânica validada; `tests/test_f2_strategy_engine.py`.

## Semana 5 — Validação (09/12/2026)

- **Pronto:** `walk_forward.py` (folds cronológicos com embargo e holdout reservado nunca lido, seleção só no treino com desempate determinístico, curva OOS única, `attempts` para N futuro, comparação IS vs. OOS); oráculo manual em `tests/test_f3_walk_forward.py`; `make core-test` → 186 testes OK.
- **Pendente:** treino/validação/teste final em dados reais auditados e curva OOS por estratégia — bloqueado por F3; `make check` não rodado (sem ruff/.venv); módulo ainda não ligado ao motor F1 nem ao `comparative_report`.
- **Corta/adia:** sem inferência (bootstrap, DSR) — fica na semana 6; resultado só mecânica, sem significância.
