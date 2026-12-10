# QTRE — relatório de pesquisa F2 (fixture sintética)

**Data:** 10/12/2026 · **Estado:** semana 7 do roadmap · **Evidência:** sintética, sem desempenho B3.

> **Resumo honesto.** O que existe é um motor de backtest auditável com contratos causais,
> replay independente e controles. Os números abaixo vêm de uma fixture com **5 ativos
> fictícios e 4 decisões mensais**. Eles demonstram que a mecânica funciona e como os custos
> entram na contabilidade. **Não dizem nada** sobre se momentum, reversão à média ou qualquer
> outra estratégia funciona em ações da B3.

## 1. Pergunta

Uma carteira long-only de ações B3 selecionada por momentum cross-sectional 12–2 supera, **líquida
de custos e fora da amostra**, um benchmark investível? H0: não há excesso líquido
([protocolo F2 v1](../docs/protocolo-pesquisa-f2-v1.md)). Uma segunda hipótese, reversão à média por
z-score de 20 pregões, foi pré-registrada ([pré-registro](../docs/preregistro-reversao-media-v1.md),
N=1 tentativa). **Nenhuma das duas é testável hoje**: faltam dados reais auditados (F3).

## 2. Dados

| Item | Valor |
|---|---|
| Fonte | `examples/synthetic_f1_v1.json` (fixture), ativos `SYN-001`…`SYN-005` |
| Decisões | 4 (2025-01-31, 02-28, 03-31, 04-30), execução na abertura seguinte |
| Sessões marcadas | 66 (2025-02-03 a 2025-05-05) |
| Calendário | lista sintética em `America/Sao_Paulo`, não é o calendário oficial da B3 |
| Dados reais | **nenhum**. A sondagem `yfinance` é exploratória e não alimenta este relatório |

A fonte histórica B3 (universo datado, deslistados, eventos, `available_at`, benchmark) tem
[protocolo](../docs/protocolo-amostra-historica-b3-v1.md) e minuta de solicitação, ainda **não enviada**;
a decisão sobre fonte e direitos é um gate do usuário.

## 3. Metodologia

- **Causalidade:** `available_at <= decision_at`; ordem antes do fill; execução só na próxima abertura
  elegível; dado ausente nunca é preenchido adiante e `NAV_INCOMPLETO` nunca vira retorno zero.
- **Contabilidade:** `Decimal` para caixa, quantidades, custos e NAV; replay independente deve passar
  antes de qualquer resumo ([resumo F2](../docs/resumo-f2-v1.md)); auditoria causal rejeita a fixture com vazamento.
- **Estratégias:** `Momentum12_2` (score `C(m−2)/C(m−13)−1`, até 10 nomes, mínimo 5, teto 10% por nome) e
  `MeanReversionZScore` (N=20). Controles: `cash` e `equal_weight` ([controles](../docs/controles-f2-v1.md)).
- **Custos:** três cenários fixos, sem escolher o melhor: `zero` (0/0/0 bps), `base` (meia banda 5, slippage 5,
  taxas 5) e `high` (15/15/10). São hipóteses; não há alíquotas nem negociabilidade B3 observadas
  ([sensibilidade](../docs/sensibilidade-custos-f2-v1.md)).
- **Reprodução:** `python3 -m qtre.validation.comparative_report examples/f2_cost_sensitivity_v1` e
  `python3 tools/build_report_figures.py` leem apenas artefatos persistidos (manifestos com hash e `run_id`).
  Não há componente estocástico, então não há seed (null, determinístico).

## 4. Resultados (sintéticos)

| Estratégia | Cenário | Ordens | Fills | Custo total (BRL) | NAV final (BRL) | Retorno |
|---|---|---|---|---|---|---|
| momentum | zero | 15 | 15 | 0,00 | 101.345,50 | indisponível (NAV incompleto) |
| momentum | base | 16 | 16 | 90,78 | 101.248,22 | indisponível |
| momentum | high | 15 | 15 | 241,68 | 101.092,32 | indisponível |
| equal_weight | zero / base / high | 15 / 16 / 15 | 15 / 16 / 15 | 0,00 / 90,78 / 241,68 | 101.345,50 / 101.248,22 / 101.092,32 | indisponível |
| cash | qualquer | 0 | 0 | 0 | 100.000,00 | 0 |

![NAV por sessão](figures/fig1_nav.svg)

![Custo total por cenário](figures/fig2_costs.svg)

![NAV final por cenário](figures/fig3_final_nav.svg)

Leitura, no limite do que os dados sustentam:

1. **Mecânica correta:** as nove execuções passaram na auditoria e no replay; a identidade
   caixa + posições + recebíveis = NAV vale nas marcas completas.
2. **Custos aparecem como esperado na contabilidade:** o custo total sobe de 0 para 90,78 e 241,68 BRL
   (em `base`, 15,00 bps registrados em `costs_bps`; em `high`, 40,03 bps).
3. **Monotonicidade de custo NÃO foi demonstrada** para as estratégias com posições: os fills mudam
   entre cenários (`NOT_COMPARABLE_EXECUTION_CHANGED`), então comparar NAV final entre eles mistura efeito de
   custo e de quantidade. Só o controle `cash` tem comparação válida (`PASS`, trivial).
4. **Momentum e equal_weight são idênticos** nesta fixture (mesmas ordens, fills e NAV). Isso é coerente
   com a regra de seleção: com apenas 5 nomes elegíveis e limite de 10, o momentum seleciona o universo
   inteiro. A explicação não foi isolada por um teste próprio. **A fixture não discrimina as estratégias.**
5. **Reversão à média gera 0 ordens** nas janelas diárias planas da fixture; só a mecânica foi validada.
6. **Retorno acumulado não é reportado:** a sessão 2025-02-04 não tem marca de `SYN-005`, logo `NAV_INCOMPLETO`
   (linha tracejada na Figura 1). O NAV final maior que R$ 100.000 não é retorno: a série é incompleta e
   o início parte da primeira marca, não do caixa inicial.

## 5. Limitações (por que estes números podem estar errados)

- **Amostra:** 4 decisões e 66 sessões. Sem tamanho amostral útil, qualquer intervalo de confiança seria
  fictício; **não foi calculado**. Sharpe, DSR e testes de significância não são reportados.
- **Viés de sobrevivência e universo:** a fixture define seu próprio universo. Em dados reais, só um
  universo datado com deslistados evita viés de sobrevivência; isso ainda não existe.
- **Ajuste de dados:** preços brutos com ações corporativas explícitas; o z-score v1 **não** ajusta
  splits/dividendos, então um evento na janela distorce o sinal.
- **Custos simplificados:** spread, slippage e taxas são constantes em bps, liquidação imediata, sem
  impacto de mercado, sem leilão, sem custo de aluguel/tributos. Não refletem a B3.
- **Seleção e múltiplos testes:** houve poucas tentativas registradas (momentum N=1 no protocolo, reversão N=1),
  mas **não há registro agregado alimentando um Deflated Sharpe**; o controle contra múltiplos testes está pendente.
- **Sem fora da amostra:** não há separação treino/validação/teste final nem walk-forward; a janela final
  não foi reservada porque não há dados reais.
- **Dependência temporal:** nenhum método (bootstrap em blocos etc.) foi aplicado. Quando for, o limite é a
  autocorrelação e a não estacionariedade que 4 pontos não permitem estimar.
- **Float vs Decimal:** a contabilidade usa Decimal; o z-score usa float64 e é convertido a Decimal.

## 6. Conclusões, inclusive negativas

**Positivas (de engenharia):** pipeline causal e reprodutível, com replay independente, controles e
rejeição de vazamento; custos entram na contabilidade e ficam rastreáveis por `run_id`.

**Negativas (de pesquisa):**

- **Nenhuma estratégia tem veredito "sobrevive/não sobrevive".** Não há número que apoie nenhum dos dois.
- A fixture **não separa** momentum de equal_weight nem exercita a reversão à média.
- A sensibilidade a custos **não** produziu uma curva comparável para estratégias com posições.
- O roadmap da semana 6 permanece **aberto**: mapa de sensibilidade de parâmetros, Deflated Sharpe, bootstrap
  em blocos, vol targeting EWMA e GARCH (este deve ser cortado primeiro).

**Próximo passo que destrava tudo:** decidir fonte, licença e direitos dos dados B3 (gate do usuário);
só então fixar cortes cronológicos e janela final **antes** de qualquer análise.

## 7. Verificação desta entrega

- `python3 -m unittest discover -s tests -q` → 181 testes OK (core, sem dependências de desenvolvimento).
- `make check` não foi executado (exige `.venv`); lint/format de `tools/build_report_figures.py` não verificados.
- Figuras renderizadas e inspecionadas visualmente; os SVG são XML válido.
