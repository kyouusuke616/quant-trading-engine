# Controle semanal

Três linhas por semana: o que ficou pronto, o que quebrou, o que corta ou adia.

## Semana 1 — Fundação e dados (09/12/2026)

- **Pronto:** pipeline offline reproduzível (`src/qtre/data/pipeline.py`, `make data`) que persiste `data/bars.csv` e `data/manifest.json` com `collected_at`, hashes e validação (sem NaN/vazios, ordenado, sem duplicatas); teste `tests/test_data_pipeline.py`.
- **Quebrou/pendente:** CI verde na linha integrada exige novo run hospedado (sem push/commit nesta entrega); download real de preços segue bloqueado pelo gate de fonte B3.
- **Corta/adia:** formato de persistência = CSV (core sem dependências); parquet só fora do core, se justificado.

## Semana 4 — Estratégias clássicas (09/12/2026)

- **Pronto:** interface `Strategy` tipada, `Momentum12_2` e `MeanReversionZScore` (N=20) em `src/qtre/signals/strategy.py`; pré-registro v1; 4 testes (oráculo manual, causalidade, janela plana).
- **Pendente:** ligar estratégias ao motor F1 (seleção/manifesto por `strategy_id`) e rodar em ≥ 2 ativos reais com custos — bloqueado por F3.
- **Corta/adia:** sem ajuste por ações corporativas no z-score v1.
- **Atualização:** estratégias ligadas ao motor F1 (`strategy=`; default inalterado, `run_id` idêntico); reversão na fixture: 0 ordens, só mecânica validada; `tests/test_f2_strategy_engine.py`.
