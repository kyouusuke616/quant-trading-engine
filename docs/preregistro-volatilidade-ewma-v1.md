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

## Alvo de risco (função auxiliar, não ligada ao motor)

`vol_target_exposure(σ, alvo_anual, cap=1)` = `min(cap, alvo_anual / (σ·√252))`:
fração da carteira investida para atingir a volatilidade anual alvo, com teto
sem alavancagem. **Não altera pesos do motor**: a seleção (até 10, mínimo 5, por
score) e os pesos iguais permanecem os do momentum. Ligar a escala de exposição
ao motor muda sizing/caixa e exige nova aprovação de escopo.

## Limites

Sem ajuste por ações corporativas (um split na janela infla σ). Média zero e
decaimento fixo ignoram quebras de regime. Na fixture sintética a estratégia só
demonstra mecânica. Seeds: nenhuma (determinística). Rodar em dados reais e
critérios de sobrevivência dependem da F3 e de `docs/criterios-veredito-f6-v1.md`.
