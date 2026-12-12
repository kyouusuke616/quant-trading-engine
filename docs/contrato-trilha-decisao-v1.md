# Contrato da trilha de decisão v1 (E1a)

Status: **E1b implementada em `src/qtre/reporting/f1_trail.py`** (derivação somente
leitura a partir do resultado do motor; testes em `tests/test_e1b_f1_trail.py`). O
marco é descrito em [`plano-integracao-lacunas-qtre-v1.md`](plano-integracao-lacunas-qtre-v1.md).
O contrato não altera sinais, ordens, fills, custos, livro nem NAV. Exemplos são
sintéticos e só demonstram mecânica.

## Objetivo

Explicar, para cada decisão mensal e cada instrumento, *por que* houve ou não
ordem: elegibilidade, score, alvo, ordem e motivo, apontando para os insumos
efetivamente consultados. A trilha **registra** o que o motor já decidiu; nunca
recalcula score nem alvo na camada de relatório.

## Arquivos

Dois JSONL por execução, ao lado dos artefatos F1, referenciados pelo manifesto
com hash (mesma serialização e ordenação de bytes de [`artefatos-f1-v1.md`](artefatos-f1-v1.md)).
`trail_schema_version: 1`; o `run_id` **não** muda por causa da trilha (ela é
saída, não entrada), e o manifesto registra `decision_trace_sha256` e
`order_attempts_sha256`.

### `decision_trace.jsonl` — uma linha por (decisão, instrumento)

| Campo | Origem e regra |
|---|---|
| `run_id`, `decision_id` | `decision_id` = `decision_at` ISO UTC; liga à decisão do manifesto. |
| `decision_at` | Instante da decisão (UTC, com fuso). |
| `instrument_id` | Chave persistente, nunca o ticker. |
| `feature_end_session`, `input_max_available_at` | Copiados do `Signal`. Exigido `input_max_available_at <= decision_at`; violação invalida a linha. |
| `eligible` | `Signal.eligible`. |
| `reason` | Enumeração abaixo (`signal_reason`), copiada do sinal sem reinterpretação. |
| `score` | `Signal.score` como string decimal, ou `null` se inelegível. |
| `rank` | Posição por `(-score, instrument_id)` entre elegíveis; `null` se inelegível. Para `equal_weight`, ordem por `instrument_id`. |
| `selected` | `true` se entrou no portfólio-alvo. |
| `portfolio_reason` | Motivo da carteira inteira: `targets_formed`, `fewer_than_five_eligible`, `no_eligible` ou `cash_control` (valores já emitidos pelo motor). |
| `target_weight` | Peso-alvo em string decimal, ou `null`. |
| `outcome` | `ORDER_CREATED`, `NOT_SELECTED`, `INELIGIBLE`, `PORTFOLIO_NOT_FORMED`, `ZERO_QUANTITY`. |
| `order_id` | `O-<instrument_id>` quando `ORDER_CREATED`, senão `null`. |
| `input_keys` | Chaves `bar:`, `membership:`, `action:` consultadas (as do `Signal`), ordenadas. |

`signal_reason` aceito na v1 = valores hoje emitidos: `ok`,
`insufficient_membership_history`, `missing_monthly_close`, `low_price`,
`insufficient_liquidity`, `incomplete_corporate_action` (momentum 12–2) e
`missing_window_close`, `zero_variance` (reversão à média). Um valor fora da
lista é erro de validação, não texto livre. Acrescentar motivo exige nova versão
do esquema.

### `order_attempts.jsonl` — uma linha por ordem e por transição de estado

| Campo | Regra |
|---|---|
| `run_id`, `order_id`, `instrument_id`, `decision_id` | Ligação à decisão. |
| `seq` | Inteiro crescente por ordem, começando em 0 (criação). |
| `at` | Instante do evento. Criação: `decision_at`. Demais: abertura/sessão do evento. |
| `status` | `PENDING`, `FILLED`, `EXPIRED`, `CANCELLED` (estados do motor). |
| `reason` | `awaiting_open`, `complete`, `unavailable_or_untradable`, `cash_or_capacity`, `expiry_session_reached`, `split_requires_new_order` ou `<kind>_requires_new_order` (valores já emitidos). |
| `quantity`, `filled`, `remaining` | Inteiros; `filled + remaining == quantity` em toda linha. |
| `input_keys` | Insumos da ordem (50 barras de capacidade) na criação; `[]` depois. |

## Regras de causalidade e integridade

1. Toda linha de `decision_trace` exige `input_max_available_at <= decision_at`.
   O campo `at` de `order_attempts` com `seq > 0` deve ser **estritamente
   posterior** a `decision_at` (ordem antes do fill, execução no próximo open).
2. Nenhum campo de `decision_trace` pode ser derivado de dado com
   `available_at > decision_at`. Motivos que dependam do futuro (por exemplo,
   "deslistado depois") são proibidos; o motivo é o estado conhecido na decisão.
3. Ordenação estável: `decision_at`, depois `instrument_id` (trace); `order_id`,
   depois `seq` (attempts). Campos ausentes são `null` explícito, nunca omitidos.
4. Cada `ORDER_CREATED` tem exatamente uma linha `seq=0` em `order_attempts` com
   os mesmos `quantity`/`order_id` de `orders.jsonl`; cada ordem de `orders.jsonl`
   tem uma linha de trace correspondente. A trilha é conferida contra
   `orders.jsonl` e `order_states`, não os substitui.
5. Replay da trilha rejeita: hash divergente, `reason` fora da enumeração,
   timestamp futuro, `selected` sem `rank`, `outcome` incoerente com
   `eligible`/`selected`, saldo `filled + remaining != quantity`.
6. A trilha não prova que o motivo está *economicamente* correto; prova que ele é
   o registrado pelo motor e coerente com os artefatos. Isso é limite declarado.

## Exemplo manual (quatro ativos, uma ordem pendente)

Decisão em `2025-01-31T20:07:00Z`. Excerto ilustrativo de quatro linhas do trace (a carteira real exige ≥ 5 elegíveis; as demais linhas foram omitidas):

| instrumento | eligible | reason | score | rank | selected | outcome |
|---|---|---|---|---|---|---|
| SYN-001 | true | `ok` | 0.20 | 1 | true | `ORDER_CREATED` (`O-SYN-001`) |
| SYN-002 | true | `ok` | 0.10 | 2 | true | `ORDER_CREATED` (`O-SYN-002`) |
| SYN-003 | false | `low_price` | null | null | false | `INELIGIBLE` |
| SYN-004 | false | `insufficient_liquidity` | null | null | false | `INELIGIBLE` |

`order_attempts` de `O-SYN-001`: `seq 0`, `PENDING`/`awaiting_open`, `at =
decision_at`; `seq 1` em `2025-02-03` (abertura), `FILLED`/`complete`,
`filled=329`, `remaining=0` (valor manual já fixado em
[`contrato-f1-sintetico.md`](contrato-f1-sintetico.md)). Uma ordem que ficasse
sem abertura negociável teria `seq 1` = `PENDING` com `unavailable_or_untradable`
e, na sessão de expiração, `EXPIRED`/`expiry_session_reached`.

## Contraprovas exigidas em E1b

- Corromper todo dado com `available_at > decision_at`: o `decision_trace` da
  decisão não muda byte a byte.
- Adulterar uma linha (score, motivo, timestamp) ou o hash: replay rejeita.
- Fixture com selecionado, inelegível, suspenso e dado tardio: cada `reason`
  aponta para as `input_keys` que o causaram.
- Regressão: ordens, fills, ledger e NAV permanecem idênticos com e sem trilha.

## Limites

Só sintético. Cobre `momentum_12_2`, `mean_reversion_zscore` e os controles
`cash`/`equal_weight`. Não cobre decisão humana, múltiplas fontes nem revisões de
dados (E3). Não evidencia desempenho de mercado.

## Implementação E1b e desvios declarados

- A captura é **pós-execução e somente leitura**: lê `signals`, `orders`, `order_states`,
  `fills` e `nav` do resultado; não altera o motor, então ordens, fills, livro, NAV e
  `run_id` são idênticos com e sem trilha (testado).
- Os hashes ficam em `trail_manifest()`, separado do manifesto do motor (o `run_id` não muda).
- `order_attempts` é reconstruída de criação, fills e estado final. Motivos
  intermediários sem fill (`unavailable_or_untradable`, `cash_or_capacity`) e o instante
  exato de um `CANCELLED` não são registrados pelo motor; o `at` do `CANCELLED`/`EXPIRED`
  é o `valued_at` da sessão de expiração (limite superior). Fill parcial vira `PENDING`/`awaiting_open`.
- `outcome` é `ORDER_CREATED` sempre que existe ordem na decisão (inclui vendas de
  instrumentos não selecionados). Instrumento com ordem e sem linha de sinal é erro.
- Controle `cash` não tem sinais: trilha vazia. Não há campo de `rank` para vendas fora do universo elegível.
- Contraprovas cobertas: dados futuros corrompidos não mudam o trace, adulteração de linha/hash,
  motivo fora da enumeração, timestamp futuro, saldo `filled+remaining`.
- Contraprova com selecionado, inelegível, suspenso e dado tardio (`AdverseTrailTests`): fixture
  derivada da mensal com SYN-006 (sem barra no fechamento, modelando suspensão), SYN-007 (barra
  publicada depois da decisão) e SYN-008 (preço < 2). Verificado: `reason`/`outcome` esperados;
  a barra ausente ou tardia não aparece em `input_keys`; alterar o conteúdo da barra tardia não muda
  o trace nem as ordens (byte a byte, normalizado o `run_id`); na decisão seguinte a barra já é
  conhecida e entra em `input_keys`. Limite: suspensão é modelada como ausência de barra, e o
  motor emite o mesmo `missing_monthly_close` para ausente e tardia (a trilha não os distingue).

