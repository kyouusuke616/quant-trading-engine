# ROADMAP PRINCIPAL — QTRE (documento de orquestração)

Este é o documento principal de acompanhamento. Ele funde o roadmap de 8 semanas
(motor pequeno, correto e verificável, relatório honesto) com o estado real do
repositório QTRE (`docs/status-projeto.md`, `docs/especificacao-tecnica.md`). Em caso de conflito técnico, prevalece a
especificação técnica; as regras de `AGENTS.md` continuam em vigor.

Legenda: `[x]` feito (com evidência no repositório) · `[ ]` pendente ·
`[~]` parcial (o item diz o que falta) · `[-]` descartado/adaptado por conflito
com `AGENTS.md` (o item diz o porquê).

Estado verificado em 09/12/2026 contra a branch `claude/admiring-dirac-eeekzf`
(base `4657b98`). "Feito" significa implementado e testado **no sintético**;
nenhum item demonstra desempenho B3.

## Regras herdadas dos dois roadmaps

- Rigor acima de retorno; resultados negativos entram no relatório.
- Uma estratégia nova só entra depois que motor e validação da etapa anterior
  estiverem testados. Se atrasar: cortar GARCH e C++, nunca testes ou relatório.
- Decimal na contabilidade; núcleo em biblioteca padrão; sem alterar lógica
  financeira sem aprovação explícita de escopo.
- `available_at <= decision_at`; ordem antes do fill; execução no próximo open.
- Sem execução ao vivo, corretoras, intradiário ou alegação de rentabilidade.
- Fora do escopo: Black-Scholes, Monte Carlo de opções, demais projetos do laboratório.
- Sem commit/push/merge sem pedido explícito. Máx. 3 agentes simultâneos
  (primário + 2), arquivos disjuntos.

## Decisões de adaptação (roadmap de 8 semanas → QTRE)

| Roadmap de 8 semanas | Adaptação no QTRE | Motivo |
|---|---|---|
| Motor vetorizado, um ativo, pandas | Mantém o motor mensal cross-sectional em Decimal | `AGENTS.md`: núcleo só stdlib; Decimal não é trocado por velocidade |
| `shift(1)` | Execução no próximo open, ordem antes do fill | Já é o contrato F1 |
| yfinance como fonte | Só sondagem exploratória; fonte B3 auditada é gate | `docs/sondagem-yfinance-2026-11-04.md`, contrato C1–C9 |
| Parquet | Snapshot versionado com hashes (CSV/JSON); parquet só fora do core, se justificado | Núcleo sem dependências |
| Mean reversion, EWMA/GARCH | Entram só após aprovação de escopo e após a referência momentum 12–2 | Mudança de lógica/estratégia exige aprovação |
| C++ opcional | Opcional, fora do core, só com testes de paridade exatos | Corte previsto no roadmap |

---

## Semana 1 — Fundação e dados

- [x] Estrutura do repo, `pyproject.toml`, `.gitignore`, ruff e pytest (`Makefile`, `requirements-dev.txt`)
- [x] Também `unittest` do core (`make core-test`) e validação de ambiente (`make check`)
- [x] Snapshot de dados versionado com manifesto e hashes (`src/qtre/data/snapshot.py`, `contrato-snapshot-v2.md`)
- [x] Gerador de dados sintéticos sem rede (`examples/generate_*fixture*.py`)
- [x] CI no GitHub Actions (`.github/workflows/quant-validation.yml`, Python 3.10 e 3.14)
- [~] CI verde na linha integrada atual — último run hospedado verificado é de `93d8dd9`; push da branch dispara novo run, resultado a conferir
- [~] Download de preços — só sondagem exploratória (`src/qtre/data/yfinance_probe.py`), fora do backtest causal; download real bloqueado pelo gate de fonte B3
- [x] Pipeline de dados reproduzível com **data de coleta registrada** (`src/qtre/data/pipeline.py`; `collected_at` no manifesto)
- [x] `make data`: gera e valida (sem NaN/vazio, datas ordenadas, sem duplicatas, hashes) — `tools/qtre_data.py`, `tests/test_data_pipeline.py`; `make data` → `DATA OK: 6 bars`; `make check` → 162 testes; `make core-test` → 145 testes (09/12/2026)
- [x] Persistência em CSV em `data/` (decisão: CSV; parquet só fora do core, se justificado)

**Pronto quando:** `make data` valida os dados e o CI fica verde na linha integrada. *(`make data` pronto; falta confirmar CI hospedado.)*

## Semana 2 — Motor de backtest

- [x] Motor F1 sintético: quatro decisões mensais, ordens, fills, eventos, livro, NAV (`src/qtre/backtest/`)
- [x] Replay independente que reconstrói caixa, posições e NAV (`tests/test_f1_replay.py`)
- [x] Causalidade por contrato: `available_at <= decision_at`, ordem antes do fill (`test_f0_snapshot.py`, `test_f1_signal.py`)
- [x] Fixture com vazamento é rejeitada pela auditoria (`docs/auditoria-f2-v1.md`, `test_f2_audit.py`)
- [-] `run_backtest(precos, sinal, custos)` vetorizado de um ativo — substituído pelo motor mensal em Decimal
- [x] Teste explícito de prefixo: sinal com apenas as linhas disponíveis em `k` idêntico ao da série completa, nas três decisões (`tests/test_f2_lookahead.py`)
- [x] Ordens em `t` não mudam ao corromper todo dado com `available_at` posterior (barras, opens, ações) (`tests/test_f2_lookahead.py`)
- [x] Teste "bola de cristal": ativo que triplica no futuro não altera as ordens; NAV do motor < 1/10 do retorno do oráculo (`tests/test_f2_lookahead.py`)

**Pronto quando:** testes de look-ahead (prefixo e bola de cristal) passam.

## Semana 3 — Custos e métricas

- [x] Custos aplicados em fills, lotes, caixa e NAV com valores manuais (`test_f1_*`)
- [x] Sensibilidade a custos: nove cenários com replay e auditoria (`docs/sensibilidade-custos-f2-v1.md`)
- [x] Teste de monotonicidade (mais custo, menos retorno líquido), condicional a fills e agenda comparáveis
- [x] Resumo descritivo F2: custos, cobertura; NAV incompleto impede retorno acumulado (`src/qtre/validation/summary.py`)
- [x] Métricas: retorno acumulado, drawdown máximo, giro e exposição (`src/qtre/validation/metrics.py`, `tests/test_f3_metrics.py`) — conferido em 16/12/2026
- [x] Retorno anualizado, volatilidade, Sharpe (`src/qtre/validation/metrics.py`)
- [x] Testes de métricas com série pequena calculada à mão (`tests/test_f3_metrics.py`)
- [x] Gráficos (`src/qtre/validation/charts.py`, `report/figures`)

**Pronto quando:** com custo zero o retorno bate com o manual e a métrica de drawdown/Sharpe tem teste exato.

## Semana 4 — Estratégias clássicas

- [x] Momentum 12–2 cross-sectional long-only (`src/qtre/signals/`)
- [x] Controles `cash` e `equal_weight` (`docs/controles-f2-v1.md`)
- [x] Resultados salvos e reproduzíveis no sintético: manifesto, hash, seed ou null com motivo (`tools/qtre_experiment.py`, `make experiment`)
- [x] Interface `Strategy` com `generate_signal` tipada (`src/qtre/signals/strategy.py`)
- [x] Reversão à média (z-score vs. média móvel): sinal, pré-registro e ligação ao motor F1 com replay/auditoria (`docs/preregistro-reversao-media-v1.md`, `tests/test_f2_strategy*.py`); na fixture sintética gera 0 ordens (janelas diárias planas), logo só a mecânica é demonstrada
- [ ] Rodar as estratégias em ≥ 2 ativos/períodos reais, com custos — depende de F3 (dados B3)

**Pronto quando:** as estratégias rodam pelo mesmo motor, com resultados reproduzíveis.

## Semana 5 — Validação

- [x] Protocolo de pesquisa v1: cortes cronológicos, tentativas e baseline definidos (`protocolo-pesquisa-f2-v1.md`)
- [x] Preparação ML: divisões temporais sintéticas com purga e testes de vazamento (`protocolo-ml-v1.md`, `test_ml_examples.py`)
- [~] Walk-forward e inferência — método previsto; 4 ciclos sintéticos não permitem separação temporal útil
- [ ] Separação treino/validação/teste final em dados reais auditados (janela final reservada)
- [~] Walk-forward: mecânica implementada (`src/qtre/validation/walk_forward.py`: folds com embargo, holdout nunca lido, seleção só no treino, curva OOS costurada, tentativas contadas; `tests/test_f3_walk_forward.py`). Falta rodar por estratégia sobre retornos reais
- [~] Comparação in-sample vs. out-of-sample: calculada pelo módulo (média IS, média OOS, diferença); documentação do resultado depende de dados reais

**Pronto quando:** existe uma curva out-of-sample por estratégia e a diferença para o in-sample está documentada. **Bloqueado por dados (F3).**

## Semana 6 — Robustez e múltiplos testes

- [x] Custos 1x a 3x+ para achar onde a estratégia deixa de sobreviver (nove cenários, sintético)
- [x] Registro de tentativas agregado (N) alimentando o DSR (`AttemptRegistry`, `src/qtre/validation/selection.py`)
- [x] Mapa de sensibilidade de parâmetros: REGION / ISOLATED / FAIL (`sensitivity_map`); falta rodar em grade real
- [~] PBO (CSCV), MinTRL e Reality Check informativos (`src/qtre/validation/overfitting.py`, `docs/contrato-overfitting-v1.md`); integração ao veredito depende do G2; SPA e seção no relatório não feitos
- [x] Deflated Sharpe Ratio com N contado (`src/qtre/validation/inference.py`, oráculo manual); falta aplicar a retornos reais
- [x] Bootstrap circular em blocos com seed (`block_bootstrap_ci`); limites: dependência fraca, amostra curta não é corrigida
- [x] Estratégia EWMA de baixa volatilidade + `vol_target_exposure` (escopo aprovado 10/12/2026; `src/qtre/signals/ewma.py`, `docs/preregistro-volatilidade-ewma-v1.md`); `EwmaVolTarget` liga a escala de exposição ao motor via método opcional `exposure_scale` (aprovado 10/12/2026)
- [x] GARCH — **cortado** por decisão do usuário (10/12/2026)
- [~] Veredito numérico (`verdict`): critérios aprovados e pré-registrados (`docs/criterios-veredito-f6-v1.md`); falta aplicar a dados reais; no sintético devolve sempre `INCONCLUSIVO_SINTETICO`

**Pronto quando:** cada estratégia tem veredito numérico. **Sintético não estabelece significância.**

## Semana 7 — Relatório

- [x] Relatório comparativo F2 sintético (`src/qtre/validation/comparative_report.py`, `contrato-relatorio-comparativo-f2-v1.md`)
- [x] Resumo F2 e acompanhamento de limitações (`resumo-f2-v1.md`, `status-projeto.md`)
- [x] `report/REPORT.md` (3–5 páginas; sintético, sem veredito de estratégia): pergunta, dados, metodologia, resultados, limitações, conclusões incluindo negativas
- [x] 2–3 gráficos do relatório (`tools/build_report_figures.py` → `report/figures/*.svg`)
- [x] Seção de limitações com viés de sobrevivência, ajuste de dados, custos simplificados

**Pronto quando:** alguém que nunca viu o código entende o que foi feito e por que os números podem estar errados.

## Semana 8 — Polimento

- [x] README existente (`README.md`) e documentação Codex (`docs/codex/`)
- [~] Benchmark serial do F1 (`examples/benchmark_f1.py`) — base para comparação futura
- [x] README final (EN/PT; sintético, sem alegar rentabilidade)
- [x] `make all` reproduz figuras e experimento sintético (exit 0 em clone limpo)
- [ ] Revisão de nomes, docstrings e cobertura das partes críticas
- [x] Teste de clone limpo: `make all` exit 0 e `make core-test` 219 OK (clone + diff não commitado)
- [x] Versão curta (`docs/resumo-curto.md`)
- [ ] *Opcional:* núcleo C++ com testes de paridade exatos (saída idêntica ao Python)

## Trilha exclusiva do QTRE (não existe no roadmap de 8 semanas)

**F3/F4 — dados brasileiros e referência histórica**

- [x] Auditoria inicial da fonte histórica e contrato C1–C9 (`auditoria-fonte-historica-b3-2026-11-09.md`, `contrato-auditoria-fonte-historica-v1.md`)
- [x] Protocolo de amostra histórica B3 pré-registrado (`protocolo-amostra-historica-b3-v1.md`)
- [x] Minuta de solicitação à fonte (`solicitacao-fonte-historica-b3-v1.md`) — **não enviada**
- [ ] Decisão sobre fonte, licença e direitos (gate do usuário)
- [ ] Envio da solicitação e resposta por escrito
- [ ] Amostra autorizada ingerida e auditada (universo histórico, deslistados, eventos, `available_at`, benchmark)
- [ ] Relatório de qualidade de dados com vieses remanescentes rotulados
- [ ] Cortes de desenvolvimento, validação e teste final fixados **antes** da análise
- [ ] Referência momentum 12–2 nas janelas de desenvolvimento/validação

**Auditabilidade (plano v1 — `plano-integracao-lacunas-qtre-v1.md`)**

- [x] Plano e revisões publicados (`docs/reviews/`)
- [~] E1 — trilha de decisão: módulo `decision_trail.py` (cadeia de hash) e `f1_trail.py` (E1b: `decision_trace`/`order_attempts` derivados do motor, somente leitura, 10 testes); contraprova com suspenso/dado tardio feita; falta captura intermediária de motivos
- [ ] E2 — gate de qualidade da fonte (acompanha F3)
- [ ] E3 — impacto de revisões (depende de versões de fonte)
- [~] E4 — recibo de reprodutibilidade, verificador e trava da janela final implementados (`docs/contrato-selo-reprodutibilidade-v1.md`); sem âncora externa de tempo (G3); ainda sem dados finais reais
- [~] Benchmark de vazamento (Fase 2): M1–M7 e neutras OK (M6 corrigido em 16/12/2026; estratégias não padrão só com invariantes); M8/M9 (ML) pendentes (`docs/contrato-leakage-bench-v1.md`)

**Extensão ML**

- [x] Protocolo ML v1, contratos de exemplos e cortes, testes de purga (sintético, sem treino)
- [ ] Fatores calculados a partir de dados auditados
- [ ] Rótulos econômicos com disponibilidade real e isolamento material do teste final
- [ ] Modelo linear regularizado antes de modelos complexos; tentativas e seeds versionadas
- [ ] Comparação congelada: momentum, controles e ML na janela final reservada

## Controle semanal (`docs/LOG.md`)

- [x] Criar `docs/LOG.md`
- [~] Cada semana, 3 linhas: o que ficou pronto, o que quebrou, o que corta ou adia — semana 1 registrada

## Próximos passos sugeridos (ordem de orquestração)

1. Conferir o run de CI hospedado da branch e rodar `make check` + `make core-test` (baseline: 162 e 145 testes passaram localmente em 09/12/2026).
2. Semana 2: testes explícitos de prefixo, `t-1` e bola de cristal (revisão independente).
3. Semana 3: módulo de métricas (drawdown, retorno, Sharpe) com oráculos manuais.
4. Em paralelo, no lado do usuário: decidir sobre a fonte B3 (destrava F3, Semanas 4–6).

Cada item que mudar o estado deve atualizar este arquivo e citar a evidência
(comando executado e resultado).
