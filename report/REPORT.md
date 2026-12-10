# QTRE — Relatório de pesquisa (rascunho v0, dados sintéticos)

> **Status:** rascunho estrutural. Todos os números abaixo vêm de uma fixture
> sintética de quatro decisões mensais. Eles verificam a mecânica do motor; **não
> são evidência de desempenho, nem de significância estatística, nem sobre a B3.**

## 1. Pergunta

Uma estratégia clássica (momentum 12–2) sobrevive a custos de execução realistas,
frente a controles simples (`cash`, `equal_weight`), em ações brasileiras? Esta
versão **não responde** a pergunta: responde só se o motor executa, audita e
reproduz o experimento sem vazamento temporal.

## 2. Dados

- Fixture sintética versionada (`examples/synthetic_f1_*.json`); calendário
  sintético, sem ações corporativas reais.
- Dados B3 reais **não foram ingeridos**: a fonte, a licença e os direitos ainda
  dependem de decisão do usuário (ver `docs/roadmap-competencias.md`, trilha F3/F4).

## 3. Metodologia

- Motor F1 em `Decimal`: decisão em `t`, ordem antes do fill, execução na próxima
  abertura, `available_at <= decision_at`.
- Replay independente reconstrói caixa, posições e NAV; auditoria F2 rejeita
  fixtures com vazamento. Testes de prefixo, corrupção do futuro e "bola de cristal"
  em `tests/test_f2_lookahead.py`.
- Sensibilidade a custos: três níveis de spread/slippage/taxas (0/0/0, 5/5/5 e
  15/15/10 bps) × três estratégias = nove execuções
  (`docs/sensibilidade-custos-f2-v1.md`, protocolo em `docs/protocolo-pesquisa-f2-v1.md`).

## 4. Resultados (sintéticos)

Fonte: `examples/f2_cost_sensitivity_v1`; figuras geradas por
`report/build_figures.py`.

| Estratégia | Cenário | Custo total (R$) | NAV final (R$) |
|---|---|---:|---:|
| momentum / equal_weight | zero | 0,00 | 101.345,50 |
| momentum / equal_weight | base | 90,78 | 101.248,22 |
| momentum / equal_weight | high | 241,68 | 101.092,32 |
| cash | todos | 0,00 | 100.000,00 |

![Custos totais por cenário](figures/costs_by_scenario.svg)

![NAV final por cenário (eixo inicia em 99.000)](figures/final_nav_by_scenario.svg)

Observações honestas:

- Momentum e `equal_weight` coincidem nos números porque a fixture de quatro
  decisões não separa as duas regras; isso é limite da fixture, não propriedade
  das estratégias.
- Os custos crescem com o cenário, mas a execução muda entre cenários (quantidades
  e fills diferem), então os pares são `NOT_COMPARABLE_EXECUTION_CHANGED`:
  **não se conclui monotonicidade do NAV** a partir dessas linhas.
- A sessão 2025-02-04 tem `NAV_INCOMPLETO`; não há retorno acumulado nem métricas
  de série (Sharpe, drawdown) para as estratégias com posições. O segundo gráfico
  usa NAV final, não retorno, e seu eixo truncado exagera as diferenças visuais.

## 5. Limitações

- **Viés de sobrevivência:** a fixture não representa universo histórico com
  deslistagens reais; sem dados B3 datados o viés não está medido.
- **Ajuste de dados:** sem tratamento de proventos, desdobramentos ou revisões de
  fonte reais.
- **Custos simplificados:** spread, slippage e taxas constantes em bps, sem
  impacto de mercado calibrado nem aluguel de ativos.
- **Estatística:** n = 4 decisões; sem inferência, DSR, bootstrap em blocos,
  walk-forward ou janela final reservada. Pendentes na Semana 6 (em andamento) e
  dependentes de dados (F3).
- Seeds: motor determinístico (sem componente estocástico); seed = null.

## 6. Conclusões

- **Positiva (engenharia):** motor, replay e auditoria funcionam e reproduzem
  resultados idênticos no fixture; testes causais passam.
- **Negativa / em aberto:** nada se pode afirmar sobre a viabilidade econômica de
  momentum na B3. O veredito "sobrevive / não sobrevive" exige dados auditados,
  número de tentativas (N) e incerteza adequada à dependência temporal.

## 7. Reprodução

```bash
PYTHONPATH=src python3 report/build_figures.py
PYTHONPATH=src python3 -m qtre.validation.comparative_report examples/f2_cost_sensitivity_v1
```
