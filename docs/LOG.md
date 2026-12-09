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
