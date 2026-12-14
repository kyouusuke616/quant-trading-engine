# ROADMAP PRINCIPAL — QTRE

Documento principal de acompanhamento e orquestração. Funde o roadmap de 8 semanas
(motor pequeno, correto, verificável; relatório honesto) com o estado real do repositório.
Contratos técnicos: `docs/especificacao-tecnica.md` (prevalece em conflito),
`docs/roadmap-competencias.md`, `docs/status-projeto.md`. Regras: `AGENTS.md`.

**Legenda:** `[x]` feito e testado (no sintético) · `[~]` parcial · `[ ]` pendente ·
`[-]` descartado/adaptado · 🔒 exige decisão ou aprovação do usuário · ⛔ bloqueado por dados B3.

**Atualizado em 12/12/2026** na branch `claude/exciting-newton-ydwq8v`, a partir de `docs/LOG.md` e dos arquivos do repositório. Nenhum item
demonstra desempenho B3. `make core-test` → 241 testes OK nesta data; `make check` não rodou localmente (sem `.venv`).

---

## 1. Painel

| Semana | Tema | Estado | Principal lacuna |
|---|---|---|---|
| 1 | Fundação e dados | ~90% | CI verde na linha integrada; fonte real ⛔ |
| 2 | Motor e causalidade | ~100% (sintético) | — |
| 3 | Custos e métricas | ~95% | Run sintético segue `NAV_INCOMPLETO` (4 ciclos) |
| 4 | Estratégias | ~70% | ≥ 2 ativos/períodos reais ⛔ |
| 5 | Validação | ~50% | Cortes e curva OOS em dados reais ⛔ |
| 6 | Robustez | ~70% | Aplicar a retornos reais ⛔; GARCH cortado |
| 7 | Relatório | ~60% | Revisão final; resultados reais ⛔ |
| 8 | Polimento | ~20% | README final, clone limpo, docstrings |

Percentuais são estimativa qualitativa dos itens abaixo, não uma métrica.

## 2. Regras fixas

- Rigor acima de retorno; resultados negativos entram no relatório.
- Estratégia nova só entra após motor e validação anteriores testados.
- **Corte, se atrasar:** GARCH e C++ primeiro. Nunca testes nem relatório.
- Decimal na contabilidade; núcleo só stdlib; sem mudar lógica financeira sem aprovação.
- `available_at <= decision_at`; ordem antes do fill; execução no próximo open.
- Sem execução ao vivo, corretoras, intradiário ou alegação de rentabilidade.
- Fora do escopo: Black-Scholes, Monte Carlo de opções, outros projetos do laboratório.
- Sem commit, push ou merge sem pedido. Máx. 3 agentes (primário + 2), arquivos disjuntos.

## 3. Adaptações do roadmap de 8 semanas ao QTRE

| Roadmap original | No QTRE | Motivo |
|---|---|---|
| Motor vetorizado, um ativo, pandas | Motor mensal cross-sectional em Decimal | Núcleo stdlib; Decimal não sai por velocidade |
| `shift(1)` | Ordem no fechamento, fill no próximo open | Contrato F1 |
| yfinance como fonte | Só sondagem exploratória; fonte B3 auditada é gate | `sondagem-yfinance-2026-11-04.md` |
| Parquet | Snapshot JSON com hash; parquet só fora do core 🔒 | Sem dependências no core |
| Mean reversion, EWMA/GARCH | Só depois da referência momentum 🔒 | Mudança de estratégia exige aprovação |
| C++ opcional | Fora do core, com paridade exata | Primeiro corte |

---

## 4. Semanas

### Semana 1 — Fundação e dados
- [x] Estrutura, `pyproject.toml`, `.gitignore`, ruff, pytest, `unittest` do core, `make check`
- [x] Snapshot com manifesto e SHA-256 (`src/qtre/data/snapshot.py`)
- [x] Fixtures sintéticas sem rede (`examples/generate_*`)
- [x] CI GitHub Actions, Python 3.10 e 3.14
- [~] CI verde na linha atual — último run verificado é de `93d8dd9`
- [~] Download de preços — só sondagem (`yfinance_probe.py`), fora do backtest causal
- [x] Pipeline reproduzível com data de coleta registrada (`src/qtre/data/pipeline.py`)
- [x] `make data`: valida NaN, ordem de datas e duplicatas (`tests/test_data_pipeline.py`)
- [x] Formato de persistência em `data/`: CSV + `manifest.json` (decisão registrada no LOG)

**Pronto quando:** `make data` valida e o CI fica verde na linha integrada.

### Semana 2 — Motor e causalidade
- [x] Motor F1: quatro decisões mensais, ordens, fills, eventos, livro, NAV
- [x] Replay independente (`test_f1_replay.py`)
- [x] Dado futuro não altera sinal nem ordens (`test_future_price_cannot_change_signal`, `test_future_prices_do_not_rewrite_second_orders`, `test_future_opens_*`)
- [x] Snapshot rejeita dado futuro; auditoria rejeita fixture com vazamento (`test_f2_audit.py`)
- [-] `run_backtest` vetorizado de um ativo — substituído pelo motor mensal
- [x] Teste explícito: ordens em `t` dependem só de informação até `t-1` (`tests/test_f2_lookahead.py`)
- [x] Teste de prefixo literal (sinal no prefixo == sinal na série completa) (`tests/test_f2_lookahead.py`)

**Pronto quando:** testes de look-ahead passam e o sinal "bola de cristal" é rejeitado.

### Semana 3 — Custos e métricas
- [x] Custos em fills, lotes, caixa e NAV com valores manuais
- [x] Sensibilidade: nove cenários com replay e auditoria
- [x] Monotonicidade custo → retorno (condicional a fills comparáveis)
- [x] Resumo descritivo; NAV incompleto impede retorno acumulado
- [x] Módulo de métricas: retorno acumulado e anualizado, volatilidade, drawdown (valor e duração), giro, exposição (`validation/metrics.py`)
- [x] Sharpe com taxa livre explícita (sem ela, não calcula)
- [x] Testes com série pequena calculada à mão (`tests/test_f3_metrics.py`)
- [x] Gráficos SVG (`validation/charts.py`)

**Pronto quando:** custo zero bate com o cálculo manual e cada métrica tem oráculo exato.

### Semana 4 — Estratégias
- [x] Momentum 12–2 long-only (`src/qtre/signals/`)
- [x] Controles `cash` e `equal_weight`
- [x] Execução reproduzível: manifesto, hash, seed (ou null com motivo) via `make experiment`
- [x] Interface `Strategy` tipada (`signals/strategy.py`), ligada ao motor F1
- [x] Reversão à média (z-score), pré-registro v1 (`docs/preregistro-reversao-media-v1.md`)
- [ ] ≥ 2 ativos/períodos reais com custos ⛔

### Semana 5 — Validação
- [x] Protocolo F2 v1 e protocolo ML v1 (purga, cortes, testes de vazamento)
- [x] Walk-forward mecânico (`validation/walk_forward.py`, holdout reservado, curva OOS única, IS vs. OOS) — só mecânica no sintético
- [ ] Cortes treino/validação/teste final em dados auditados, janela final reservada ⛔
- [ ] Curva OOS única por estratégia via walk-forward ⛔
- [ ] Comparação in-sample vs. out-of-sample ⛔

### Semana 6 — Robustez e múltiplos testes
- [x] Sensibilidade a custos (sintético)
- [x] Registro de tentativas com hash (`validation/selection.py`)
- [x] Mapa de sensibilidade de parâmetros
- [x] Deflated Sharpe com N contado (`validation/inference.py`)
- [x] Bootstrap circular em blocos com seed
- [x] EWMA / vol targeting (`signals/ewma.py`, pré-registro v1)
- [-] GARCH — cortado por decisão do usuário
- [x] Veredito numérico com critérios pré-registrados (`docs/criterios-veredito-f6-v1.md`); não aplicado a retornos reais

### Semana 7 — Relatório
- [x] Relatório comparativo F2 sintético; resumo e limitações
- [~] `report/REPORT.md` existe (7 seções, inclui conclusões negativas); falta revisão final
- [x] 3 gráficos (`report/figures/`)
- [~] Limitações: seção 5 existe; revisar viés de sobrevivência, ajuste de dados e custos simplificados

### Semana 8 — Polimento
- [x] README e `docs/codex/`; benchmark serial F1
- [~] `make all` existe (alvo `report`); falta README final e teste de clone limpo
- [ ] Revisão de docstrings e cobertura das partes críticas
- [ ] Texto curto (3 linhas) para currículo/LinkedIn
- [ ] *Opcional:* núcleo C++ com paridade exata

---

## 5. Trilha exclusiva do QTRE

**F3/F4 — dados brasileiros** (caminho crítico para as semanas 4–6)
- [x] Auditoria inicial, contrato C1–C9, protocolo de amostra B3
- [x] Minuta de solicitação à fonte (não enviada)
- [ ] Decisão sobre fonte, licença e direitos 🔒
- [ ] Envio e resposta por escrito
- [ ] Amostra ingerida e auditada: universo histórico, deslistados, eventos, `available_at`, benchmark
- [ ] Relatório de qualidade com vieses rotulados
- [ ] Cortes e janela final fixados antes da análise
- [ ] Referência momentum 12–2 em desenvolvimento/validação

**Auditabilidade** (`plano-integracao-lacunas-qtre-v1.md`)
- [x] Plano e revisões publicados
- [~] E1 trilha de decisão (E1a contrato, `decision_trail.py` e E1b `f1_trail.py` feitos no sintético; faltam captura de motivos intermediários e contraprova com suspenso/dado tardio) · [ ] E2 gate da fonte · [ ] E3 revisões · [ ] E4 proteção da janela final

**Extensão ML**
- [x] Protocolo, contratos e testes de purga (sem treino)
- [ ] Fatores e rótulos de dados auditados ⛔
- [ ] Modelo linear regularizado; tentativas e seeds versionadas
- [ ] Comparação congelada na janela final

**Controle semanal**
- [x] `docs/LOG.md` criado; semanas 7–8 ainda sem entrada

---

## 6. Orquestração

**Caminho crítico:** decisão sobre a fonte B3 → amostra auditada → semanas 4, 5 e 6 reais. Tudo que não depende de dados reais deve avançar enquanto isso.

**Trilha A — sem dados reais (executável agora)**

| Ordem | Entrega | Skill / papel | Revisão |
|---|---|---|---|
| 0 | Baseline: `make check` e `make core-test` | primário | — |
| 1 | Módulo de métricas com oráculos manuais | `quant-backtest` | independente (numérico) |
| 2 | Testes de `t-1` e prefixo | `quant-research` | independente (causal) |
| 3 | `make data` e pipeline com data de coleta | `quant-performance` / primário | — |
| 4 | Registro de tentativas e Deflated Sharpe | `quant-risk` | independente (numérico) |
| 5 | `docs/LOG.md` e esqueleto de `report/REPORT.md` | primário | — |

**Trilha B — decisões do usuário 🔒:** fonte B3 e envio da solicitação; formato de persistência; aprovar reversão à média, `Strategy` e EWMA.

**Concorrência:** primário + até 2 workers, arquivos disjuntos (ex.: A = `src/qtre/validation/metrics`, B = `tests` de causalidade). Handoff com evidência (comando e resultado).

## 7. Riscos

| Risco | Mitigação |
|---|---|
| Sem fonte B3 licenciada, semanas 4–6 ficam só sintéticas | Tratar o gate como caminho crítico; rotular tudo como sintético |
| Escopo cresce antes da referência estar validada | Regra de entrada de estratégia (seção 2) |
| Sharpe/DSR mal calculados sobre amostra mínima | Oráculos manuais, revisão independente, sem alegar significância no sintético |
| Janela final consultada para escolher parâmetros | E4 antes de abrir o teste final |

Cada mudança de estado atualiza este arquivo e cita a evidência (comando e resultado).
