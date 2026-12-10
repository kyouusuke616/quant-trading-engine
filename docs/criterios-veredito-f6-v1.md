# Critérios de veredito F6 v1 (pré-registro)

**Estado:** 10/12/2026, aprovados pelo usuário antes de qualquer resultado real.
Implementação: `qtre.validation.selection.Criteria` / `verdict`.

Uma estratégia **sobrevive** só se passar em todos os testes, com N de tentativas
contado no `AttemptRegistry`:

| Teste | Limite |
|---|---|
| Deflated Sharpe Ratio | ≥ 0,95 |
| Limite inferior do IC (bootstrap circular em blocos, 95%) do Sharpe | > 0 |
| Custos | continua positiva com 2x os custos base |
| Sensibilidade de parâmetros | existe região (≥ 50% dos vizinhos passam), não só ponto isolado |

Falha em qualquer teste → `NAO_SOBREVIVE`; número ausente → `INCONCLUSIVO`;
dados sintéticos → sempre `INCONCLUSIVO_SINTETICO`. Mudar um limite exige v2
registrada antes de ver resultados.
