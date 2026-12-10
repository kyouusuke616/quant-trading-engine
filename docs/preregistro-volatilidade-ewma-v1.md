# Pré-registro — volatilidade EWMA v1 (ranking de baixa volatilidade + alvo de risco)

**Estado:** 10/12/2026, antes de qualquer avaliação de retorno. Escopo aprovado
pelo usuário em 10/12/2026 (EWMA sim; GARCH fora). Nenhum resultado foi usado
para escolher parâmetros. Fixture sintética: não estabelece significância.

## Hipótese e baseline

H1 (futura, dados B3 auditados): ações com menor volatilidade EWMA recente têm
retorno líquido ajustado a risco superior ao `equal_weight` na execução seguinte
(anomalia de baixa volatilidade). H0: sem diferença líquida. Baseline:
`equal_weight`, `cash` e `momentum_12_2`.

## Definição

Retornos simples diários `r_t = C_t / C_{t-1} - 1` sobre os últimos `W=60`
fechamentos (59 retornos) disponíveis em `decision_at`. Variância EWMA com média
zero, estilo RiskMetrics: `s²_1 = r_1²`, `s²_t = λ s²_{t-1} + (1-λ) r_t²`, `λ=0,94`.
`σ = sqrt(s²_T)` (diária). **Score = -σ** (menor volatilidade = maior score).
`W=60` e `λ=0,94` fixos: **uma tentativa** (N=1 no registro). Janela incompleta →
`missing_window_close`; σ=0 → `zero_variance`; ambos inelegíveis. Float64
(`math.sqrt`), convertido a `Decimal`.

## Alvo de risco (`EwmaVolTarget`, escopo aprovado em 10/12/2026)

`exposure_scale = min(1, alvo_anual / (σ_cesta·√252))`, com σ_cesta a volatilidade
EWMA (mesmo λ e janela) do retorno diário da cesta igualmente ponderada dos
ativos selecionados; truncada a 4 casas (`ROUND_DOWN`, mínimo 0,0001); sem
alavancagem (teto 1); σ_cesta=0 → escala 1. `alvo_anual=0,10` é o padrão da
classe; qualquer outro valor é uma nova tentativa a registrar.

Ligação ao motor: opcional. Uma estratégia com método `exposure_scale` tem o peso
por ativo `min(escala/n, max_name_weight)`; sem o método (momentum, reversão,
EWMA simples, controles) a escala é 1 e manifesto/`run_id` ficam idênticos. A
seleção (até 10, mínimo 5, por score) e a execução na abertura seguinte não mudam;
o caixa não investido permanece em caixa. A escala é calculada só com dados
`available_at <= decision_at`. O replay reconstrói do que foi persistido
(ordens com `target_weight`), então não reexecuta a estratégia.

## Limites

Sem ajuste por ações corporativas (um split na janela infla σ). Média zero e
decaimento fixo ignoram quebras de regime. Na fixture sintética a estratégia só
demonstra mecânica. Seeds: nenhuma (determinística). Rodar em dados reais e
critérios de sobrevivência dependem da F3 e de `docs/criterios-veredito-f6-v1.md`.
