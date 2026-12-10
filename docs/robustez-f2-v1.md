# Robustez e múltiplos testes v1 (Semana 6)

Módulo: `src/qtre/validation/robustness.py`; testes: `tests/test_f6_robustness.py`
(oráculos manuais). Só biblioteca padrão; nenhuma lógica financeira, estratégia
ou contabilidade em Decimal foi alterada. **Mecânica apenas**: com dados
sintéticos nada aqui estabelece significância.

## O que existe

| Peça | Função | Regra |
|---|---|---|
| Registro de tentativas | `AttemptRegistry` | Append-only; conta configurações distintas (N), inclusive `FAILED`/`DISCARDED`; repetição idêntica fica no log mas não conta duas vezes; semente nula exige motivo; `digest()` SHA-256 do log. |
| DSR | `deflated_sharpe_ratio`, `probabilistic_sharpe_ratio`, `expected_max_sharpe` | Sharpe **por período** (não anualizado), curtose bruta (normal = 3). N e a variância dos Sharpes vêm do registro; N=1 → benchmark 0; N>1 exige ≥ 2 Sharpes de tentativas. |
| Incerteza | `block_bootstrap_ci` | Bootstrap de blocos móveis contíguos; `block_length`, `n_resamples` e `seed` explícitos e devolvidos; intervalo percentil. |
| Sensibilidade | `sensitivity_map` | Melhor ponto é `REGIAO` só se todos os vizinhos ortogonais ≥ melhor − tolerância·|melhor|; senão `PONTO_ISOLADO`; sem vizinhos → `INCONCLUSIVO`. |
| Veredito | `strategy_verdict` | `SOBREVIVE` exige amostra mínima, DSR ≥ limite, limite inferior do IC > 0 e `REGIAO`. Amostra curta → `INCONCLUSIVO`. `synthetic=True` limita o resultado a `INCONCLUSIVO`. |

Rejeitados com erro: `None`/NaN/inf, variância zero, série curta, `block_length`
fora de [1, n], termo de variância do PSR ≤ 0. Nenhuma marca ausente é imputada.

## Pré-registro necessário antes de usar em dados reais

Tolerância da sensibilidade, `dsr_threshold`, `min_obs`, `block_length`,
`n_resamples`, `seed`, frequência dos retornos e taxa livre de risco devem ser
fixados **antes** de ver resultados e entrar em nova versão do protocolo F2.

## Limites declarados

- Fórmulas de PSR/DSR (Bailey e López de Prado) escritas de memória e conferidas
  só contra valores calculados à mão; **não** foram checadas contra as páginas
  originais dos artigos, como o `AGENTS.md` pede quando equações orientam código.
  Revisar antes de uso fora do sintético.
- DSR assume N de tentativas independentes e Sharpes aproximadamente normais; a
  dependência entre tentativas correlacionadas (parâmetros vizinhos) não é
  modelada e tende a superestimar N efetivo.
- O bootstrap de blocos não escolhe o comprimento do bloco; resultados dependem
  dessa suposição de dependência serial.
- O registro ainda **não** está ligado a `tools/qtre_experiment.py`; é um módulo
  separado, preenchido por quem roda as tentativas. Integrar é trabalho futuro.
- Sem dados B3 auditados, nenhum veredito real pode ser emitido.
