# ROADMAP PRINCIPAL — QTRE

Documento principal de acompanhamento e orquestração. Funde o roadmap de 8 semanas
(motor pequeno, correto, verificável; relatório honesto) com o estado real do repositório.
Contratos técnicos: `docs/especificacao-tecnica.md` (prevalece em conflito),
`docs/roadmap-competencias.md`, `docs/status-projeto.md`. Regras: `AGENTS.md`.

**Legenda:** `[x]` feito e testado (no sintético) · `[~]` parcial · `[ ]` pendente ·
`[-]` descartado/adaptado · 🔒 exige decisão ou aprovação do usuário · ⛔ bloqueado por dados B3.

**Verificado em 10/12/2026** na branch `claude/clever-hypatia-rsn2op`. Nenhum item
demonstra desempenho B3. Contagem de testes (150) vem do `status-projeto.md`; não foi reexecutada.

---

## 1. Painel

| Semana | Tema | Estado | Principal lacuna |
|---|---|---|---|
| 1 | Fundação e dados | ~70% | `make data` e data de coleta |
| 2 | Motor e causalidade | ~90% | Teste explícito de `t-1` na posição |
| 3 | Custos e métricas | ~45% | Módulo de métricas (drawdown, Sharpe, CAGR) e gráficos |
| 4 | Estratégias | ~40% | Reversão à média, interface `Strategy`, dados reais ⛔ |
| 5 | Validação | ~25% | Walk-forward e janela final ⛔ |
| 6 | Robustez | ~20% | Mapa de sensibilidade, Deflated Sharpe, EWMA |
| 7 | Relatório | ~25% | `report/REPORT.md` e gráficos |
| 8 | Polimento | ~15% | `make all`, README final, clone limpo |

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
- [ ] Pipeline reproduzível com data de coleta registrada
- [ ] `make data`: valida NaN, ordem de datas e duplicatas
- [ ] Formato de persistência em `data/` 🔒

**Pronto quando:** `make data` valida e o CI fica verde na linha integrada.

### Semana 2 — Motor e causalidade
- [x] Motor F1: quatro decisões mensais, ordens, fills, eventos, livro, NAV
- [x] Replay independente (`test_f1_replay.py`)
- [x] Dado futuro não altera sinal nem ordens (`test_future_price_cannot_change_signal`, `test_future_prices_do_not_rewrite_second_orders`, `test_future_opens_*`)
- [x] Snapshot rejeita dado futuro; auditoria rejeita fixture com vazamento (`test_f2_audit.py`)
- [-] `run_backtest` vetorizado de um ativo — substituído pelo motor mensal
- [ ] Teste explícito: posição em `t` depende só de informação até `t-1`
- [ ] Teste de prefixo literal (sinal com dados até `k` == sinal na série completa nas `k` primeiras datas), se os existentes não o cobrirem

**Pronto quando:** testes de look-ahead passam e o sinal "bola de cristal" é rejeitado.

### Semana 3 — Custos e métricas
- [x] Custos em fills, lotes, caixa e NAV com valores manuais
- [x] Sensibilidade: nove cenários com replay e auditoria
- [x] Monotonicidade custo → retorno (condicional a fills comparáveis)
- [x] Resumo descritivo; NAV incompleto impede retorno acumulado
- [ ] Módulo de métricas: retorno acumulado e anualizado, volatilidade, drawdown (valor e duração), giro, exposição
- [ ] Sharpe com frequência e taxa livre de risco explícitas; rejeitar não finitos
- [ ] Testes com série pequena calculada à mão
- [ ] Gráficos: capital, drawdown, bruto vs. líquido

**Pronto quando:** custo zero bate com o cálculo manual e cada métrica tem oráculo exato.

### Semana 4 — Estratégias
- [x] Momentum 12–2 long-only (`src/qtre/signals/`)
- [x] Controles `cash` e `equal_weight`
- [x] Execução reproduzível: manifesto, hash, seed (ou null com motivo) via `make experiment`
- [ ] Interface `Strategy` tipada 🔒
- [ ] Reversão à média (z-score) com hipótese pré-registrada 🔒
- [ ] ≥ 2 ativos/períodos reais com custos ⛔

### Semana 5 — Validação
- [x] Protocolo F2 v1 e protocolo ML v1 (purga, cortes, testes de vazamento)
- [~] Walk-forward e inferência: método previsto; 4 ciclos sintéticos não bastam
- [ ] Cortes treino/validação/teste final em dados auditados, janela final reservada ⛔
- [ ] Curva OOS única por estratégia via walk-forward ⛔
- [ ] Comparação in-sample vs. out-of-sample ⛔

### Semana 6 — Robustez e múltiplos testes
- [x] Sensibilidade a custos (sintético)
- [~] Registro de tentativas: exigido pelo protocolo; falta registro agregado que alimente N
- [ ] Mapa de sensibilidade de parâmetros
- [ ] Deflated Sharpe com N contado
- [ ] Incerteza com método para dependência temporal (ex.: bootstrap em blocos)
- [ ] EWMA / vol targeting 🔒
- [ ] GARCH 🔒 (primeiro corte)
- [ ] Veredito numérico (sobrevive / não sobrevive) por estratégia

### Semana 7 — Relatório
- [x] Relatório comparativo F2 sintético; resumo e limitações
- [ ] `report/REPORT.md` (3–5 páginas, incluindo resultados negativos)
- [ ] 2–3 gráficos
- [ ] Limitações: viés de sobrevivência, ajuste de dados, custos simplificados

### Semana 8 — Polimento
- [x] README e `docs/codex/`; benchmark serial F1
- [ ] README final; `make all`; teste de clone limpo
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
- [ ] E1 trilha de decisão (pode começar no sintético) · [ ] E2 gate da fonte · [ ] E3 revisões · [ ] E4 proteção da janela final

**Extensão ML**
- [x] Protocolo, contratos e testes de purga (sem treino)
- [ ] Fatores e rótulos de dados auditados ⛔
- [ ] Modelo linear regularizado; tentativas e seeds versionadas
- [ ] Comparação congelada na janela final

**Controle semanal**
- [ ] Criar `docs/LOG.md`; ao fim de cada semana, 3 linhas: pronto, quebrou, corta/adia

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
