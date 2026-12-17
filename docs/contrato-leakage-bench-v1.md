# Contrato — benchmark de vazamento v1 ("validar o validador")

Módulo: `src/qtre/validation/leakage_bench.py`. Testes: `tests/test_f2_leakage_bench.py`.
Hipótese: `audit_f1_run` rejeita toda violação causal do catálogo e não rejeita mutações neutras.
Escopo: somente sintético; não estabelece nada sobre dados B3. Não altera lógica financeira.

## Regras

- Cada mutante tem exatamente uma violação e é aplicado a **cópia** do diretório; o original não muda.
- Após cada mutação os hashes do manifesto são recalculados, para que a detecção dependa da lógica
  causal e não de hash quebrado. Enumeração exaustiva por alvo (cada ordem, fill, NAV incompleto,
  instrumento). Seed `null`: enumeração determinística.
- Relatório (`run_leakage_bench`) é byte-estável: `bench_schema_version`, hash do catálogo, hash do
  manifesto base, contagens por classe, `missed`, `false_positives`, `gaps`, `not_implemented`,
  `observed_miss_rate` descritivo. Não há limite estatístico: o catálogo é determinístico, não uma amostra aleatória, e a regra dos três não se aplica.

## Catálogo e resultado (fixture de quatro ciclos, 16 ordens, 16 fills)

| ID | Mutação | Mutantes | Resultado |
|---|---|---|---|
| M1 | `input_keys` com barra futura | 16 | 16 detectados |
| M2 | fill no instante da criação da ordem | 16 | 16 detectados |
| M3 | `available_at` de barra usada após a decisão | 16 | 16 detectados |
| M4 | `NAV_INCOMPLETO` preenchido com zero | 1 | 1 detectado |
| M5 | instrumento removido do universo datado | 5 | 5 detectados |
| M6 | `target_weight` adulterado, hash recalculado | 16 | 16 detectados (após correção, 16/12/2026) |
| M7 | fill antes da ordem | 16 | 16 detectados |
| N1 | neutra: chaves reordenadas/espaços | 1 | 0 falsos positivos |
| N2 | neutra: segunda auditoria | 1 | 0 falsos positivos |

M2 e M7 usam a mesma mutação concreta na implementação atual (fill no instante da criação) e
devem ser diferenciadas quando houver mutação "estritamente anterior" independente.

## Lacunas conhecidas (nunca removidas do catálogo)

1. **M6 — corrigida em 16/12/2026** (escopo aprovado pelo usuário; só o auditor mudou, nenhuma lógica de trading).
   Antes, 0/16 detectados: `audit_f1_run` não conferia `target_weight` contra o portfólio recomputado.
   Agora `_check_target_weights` (`src/qtre/validation/__init__.py`) exige, por ordem, peso em [0, teto];
   no momentum padrão recomputa o portfólio (top 10 elegíveis por `(-score, id)`, mínimo 5, peso
   `min(1/n, teto)`); em `cash` exige peso 0; `equal_weight` segue na checagem própria.
   **Limite:** para estratégia não padrão registrada no manifesto o auditor não tem o objeto da
   estratégia, então só impõe invariantes (peso em [0, teto] e um único peso positivo por decisão); o
   peso específico (incluindo escala EWMA) não é recomputado. Um adulterador que mantenha um peso
   uniforme válido dentro do teto escapa nesses runs. O nome do check não foi acrescentado a `checks`
   para não alterar os bytes dos `audit.json` já versionados em `examples/`.
2. **M8/M9 (ML)** — rótulos sobrepostos sem purga e transformação ajustada na amostra inteira: não
   implementados neste contrato (`not_implemented` no relatório).
3. Cobertura limitada à fixture sintética de quatro ciclos.

Status do relatório: `GAPS` se houver lacuna; `PASS` só com 100% de detecção e 0 falsos positivos.

## Validade dos mutantes (revisão de 16/12/2026)

- M3/M5 alteram `snapshot.json`; a identidade do run (`snapshot_hash`, `run_id` e o `run_id` de cada
  linha) é recomputada para que o replay aceite o snapshot e a detecção venha dos checks causais.
- M3 usa `available_at` um segundo após a decisão (não uma data distante).
- M6 usa peso errado **dentro** do teto (0,05 com teto 0,10), para exercitar a comparação com o portfólio.
- N2 audita duas vezes o mesmo diretório com o auditor injetado, sem apagar o primeiro `audit.json`.
- `target_weight` não finito (NaN/Infinity) devolve `INVALID` em vez de lançar exceção.
