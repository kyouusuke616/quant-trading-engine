# Controle semanal

Três linhas por semana: o que ficou pronto, o que quebrou, o que corta ou adia.

## Semana 1 — Fundação e dados (09/12/2026)

- **Pronto:** pipeline offline reproduzível (`src/qtre/data/pipeline.py`, `make data`) que persiste `data/bars.csv` e `data/manifest.json` com `collected_at`, hashes e validação (sem NaN/vazios, ordenado, sem duplicatas); teste `tests/test_data_pipeline.py`.
- **Quebrou/pendente:** CI verde na linha integrada exige novo run hospedado (sem push/commit nesta entrega); download real de preços segue bloqueado pelo gate de fonte B3.
- **Corta/adia:** formato de persistência = CSV (core sem dependências); parquet só fora do core, se justificado.

## Semana 2 — Motor de backtest (reconstruído do roadmap)

- **Pronto:** motor F1 sintético em Decimal (quatro decisões mensais, ordens, fills, eventos, livro, NAV) com replay independente; testes de look-ahead em `tests/test_f2_lookahead.py` (prefixo, dados futuros corrompidos e "bola de cristal"); fixture com vazamento rejeitada pela auditoria (`docs/auditoria-f2-v1.md`).
- **Quebrou/pendente:** nada registrado na época; esta seção foi escrita depois, a partir do roadmap, sem data nem contagem de testes originais.
- **Corta/adia:** `run_backtest` vetorizado de um ativo foi substituído pelo motor mensal em Decimal.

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

## Item 3 — pendências independentes de dados (10/12/2026)

- **Pronto:** CI hospedado de `main` @ `185daaa` verde; localmente `make check` → 198 testes e `make core-test` → 181 OK; contrato E1a da trilha de decisão (`docs/contrato-trilha-decisao-v1.md`), só documento, sem testes.
- **Pendente:** E1b (captura em `src/qtre/backtest/`, replay e contraprovas); semanas 7–8 do LOG não registradas; relatório e README finais.
- **Corta/adia:** EWMA/GARCH ficaram para a decisão do usuário; na `main` a EWMA foi aprovada e implementada e o GARCH foi cortado (ver Semana 6).
- **Reconciliação:** minha versão paralela da Semana 6 (`robustness.py`) foi removida em favor da implementação da `main` (`inference.py`/`selection.py`, critérios pré-registrados em `docs/criterios-veredito-f6-v1.md`).

## Semana 5 — Validação (reconstruído do roadmap)

- **Pronto:** protocolo de pesquisa v1 (cortes cronológicos, tentativas e baseline; `docs/protocolo-pesquisa-f2-v1.md`) e preparação de ML com divisões temporais sintéticas, purga e testes de vazamento (`docs/protocolo-ml-v1.md`, `tests/test_ml_examples.py`).
- **Quebrou/pendente:** walk-forward, separação treino/validação/teste final e curva out-of-sample dependem de dados reais auditados (F3 bloqueado); 4 ciclos sintéticos não permitem separação temporal útil.
- **Corta/adia:** comparação in-sample vs. out-of-sample adiada até haver dados reais. Seção escrita depois, a partir do roadmap, sem data original.

## Semana 6 — Robustez e múltiplos testes (10/12/2026)

- **Pronto:** `inference.py` (DSR com N contado, bootstrap circular em blocos com seed) e `selection.py` (registro de tentativas com hash, mapa de sensibilidade, veredito numérico); `tests/test_f6_robustness.py` com oráculos manuais; `make core-test` → 199 testes OK.
- **Pendente:** nada foi aplicado a retornos reais (F3 bloqueado); `make check` não rodado (sem `.venv`); custos 1x–3x já existiam e não foram integrados ao veredito.
- **Decidido:** critérios do veredito aprovados e pré-registrados (`docs/criterios-veredito-f6-v1.md`).
- **Atualização:** EWMA aprovada e implementada (`signals/ewma.py`, `tests/test_f6_ewma.py`, pré-registro v1): ranking de baixa volatilidade pelo motor F1 + `EwmaVolTarget`: escala de exposição ligada ao motor (método opcional `exposure_scale`; padrão inalterado).
- **Corta/adia:** GARCH cortado (decisão do usuário).

## Semana 5 — Validação (09/12/2026)

- **Pronto:** `walk_forward.py` (folds cronológicos com embargo e holdout reservado nunca lido, seleção só no treino com desempate determinístico, curva OOS única, `attempts` para N futuro, comparação IS vs. OOS); oráculo manual em `tests/test_f3_walk_forward.py`; `make core-test` → 186 testes OK.
- **Pendente:** treino/validação/teste final em dados reais auditados e curva OOS por estratégia — bloqueado por F3; `make check` não rodado (sem ruff/.venv); módulo ainda não ligado ao motor F1 nem ao `comparative_report`.
- **Corta/adia:** sem inferência (bootstrap, DSR) — fica na semana 6; resultado só mecânica, sem significância.

## E1b — trilha de decisão ligada ao motor (12/12/2026)

- **Pronto:** `src/qtre/reporting/f1_trail.py` (`decision_trace` e `order_attempts` derivados do resultado, hashes em `trail_manifest`, `verify_trail` com replay); `tests/test_e1b_f1_trail.py` (10 testes: oráculo 329 ações, somente leitura, adulteração, dados futuros, cancelada, controles); `make core-test` → 241 testes OK.
- **Atualização (12/12/2026):** contraprova com selecionado, inelegível, suspenso e dado tardio adicionada (`AdverseTrailTests`, 4 testes; 14 no arquivo).
- **Pendente:** `make check` local não rodado (CI hospedado passou no PR #26 em `53bb221`); reconstrução de `order_attempts` não captura motivos intermediários (ver contrato).
- **Corta/adia:** captura dentro do motor (instrumentação) fica fora: exigiria alterar `run_f1`; a derivação pós-execução preserva a lógica financeira.


## Pendências sem dados — baseline e Fase 2 (16/12/2026)

- **Pronto:** `make setup` + `make check` → 267 testes OK (lint, formato, ambiente); `make core-test` → 250 OK antes da Fase 2. Métricas (retorno, drawdown, giro, exposição) conferidas em `metrics.py`; roadmap corrigido. Benchmark de vazamento: `src/qtre/validation/leakage_bench.py`, `tests/test_f2_leakage_bench.py` (6 testes), `docs/contrato-leakage-bench-v1.md`.
- **Achado:** M6 (`target_weight` adulterado com hash de manifesto recalculado) **não é detectada** por `audit_f1_run` (16/16 perdidos). Registrado como lacuna; sem alterar o auditor sem aprovação.
- **Pendente:** M8/M9 (ML); decisão sobre corrigir M6; Fase 3 e 4 do plano de diferenciais; revisão de nomes/docstrings; CI hospedado.

## M6 corrigido no auditor (16/12/2026, escopo aprovado pelo usuário)

- **Pronto:** `_check_target_weights` em `src/qtre/validation/__init__.py`; benchmark agora 100% de detecção (M1–M7), 0 falsos positivos, status `PASS`; teste novo de mensagem do achado. `make core-test` → 257 OK.
- **Limite:** estratégias não padrão só têm invariantes verificadas (peso em [0, teto], peso positivo único por decisão); peso exato não é recomputado. Lista `checks` do `audit.json` intencionalmente inalterada (bytes de `examples/` preservados).
- **Pendente:** M8/M9 (ML); recomputar peso por estratégia exigiria registrar parâmetros suficientes no manifesto.

## Fase 3 — recibo de reprodutibilidade e trava da janela final (17/12/2026)

- **Pronto:** `src/qtre/reporting/receipt.py` (recibo + `verify_receipt`), `tools/qtre_verify.py` (exit 0/1/2, roda com `python -I`), `src/qtre/validation/final_window.py` (selo, abertura única, log encadeado), `tests/test_e4_receipt.py` e `tests/test_e4_final_window.py` (14 testes), `docs/contrato-selo-reprodutibilidade-v1.md`. `make core-test` → 274 OK.
- **Contraprovas:** 1 byte alterado em 7 arquivos referenciados invalida o recibo; abertura dupla, sem selo, com nova tentativa e com log adulterado são recusadas; import proibido em `src/` faz o teste estático falhar.
- **Limites:** cadeia de hashes não é assinatura; sem âncora de tempo (G3 não aprovado) `created_at` não prova data; trava é de software.
- **Pendente:** 3.18 (trilha cobrindo fills/NAV; E1b cobre decisões/ordens) e G3; integração ao veredito (G2); recibo ainda não é gerado por `make experiment`; Fase 4.

## Fase 4 — PBO, MinTRL e Reality Check (17/12/2026)

- **Pronto:** `src/qtre/validation/overfitting.py`, `tests/test_f7_overfitting.py` (17 testes), `docs/contrato-overfitting-v1.md`. Oráculos exatos (PBO=1/3 em S=4,N=3; MinTRL=272,907; RC p=0/1), conferência por força bruta independente, invariância à permutação, rejeições. DSR, bootstrap e `verdict` v1 intocados.
- **Achado:** PBO de um sorteio de ruído varia 0,11–0,98 (média ≈ 0,56); o teste "seed fixa ≈ 0,5" do plano foi trocado por média sobre 12 sementes, tolerância escolhida após o resultado (declarado).
- **Limites:** equações não reconferidas nas páginas originais (fontes e vault inacessíveis); sintético não estabelece significância.
- **Pendente:** G2 (critérios v2), SPA (4.10), seção no relatório comparativo (4.14), revisão independente.
