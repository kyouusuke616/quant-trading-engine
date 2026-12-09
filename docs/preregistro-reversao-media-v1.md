# Pré-registro — reversão à média (z-score) v1

**Estado:** 09/12/2026, antes de qualquer avaliação de retorno. Nenhum resultado
foi usado para escolher parâmetros. Fixture sintética: não estabelece significância.

## Hipótese e baseline

H1 (futura, dados B3 auditados): ações com z-score diário de fechamento muito
abaixo da média móvel de 20 pregões têm retorno líquido de custos superior ao
`equal_weight` na execução seguinte. H0: sem excesso líquido. Baseline:
`equal_weight` e `cash` (`controles-f2-v1.md`) e `momentum_12_2`.

## Definição

`score = -(C_t - SMA_N) / σ_N`, com `C` fechamento bruto dos últimos `N=20`
pregões até a formação (`available_at <= decision_at`), SMA e σ populacional.
Maior score = mais sobrevendido. `N=20` é fixo e registrado; **uma tentativa**
(N=1 no registro de tentativas). Sem janela completa → `missing_window_close`;
σ=0 → `zero_variance`; ambos inelegíveis. Cálculo em float64 (média/desvio por
`statistics`), convertido a `Decimal`; entradas são `Decimal`/finitas por contrato
do snapshot. Sem ajuste por ações corporativas nesta v1 (limitação: um split na
janela distorce o score; filtrar antes de uso em dados reais).

## Escopo e limites

Implementa só o sinal e a interface `Strategy` (`src/qtre/signals/strategy.py`).
Não altera o motor nem o momentum. Seleção, pesos, custos e execução
(próxima abertura) reutilizam o motor F1 em etapa posterior; não há filtro de
preço/liquidez aqui. Seeds: nenhuma (determinístico). Rodar em dados reais e
cortes treino/validação/teste dependem da F3.
