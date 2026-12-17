# Contrato — recibo de reprodutibilidade e trava da janela final (E4) v1

Código: `src/qtre/reporting/receipt.py`, `src/qtre/validation/final_window.py`,
`tools/qtre_verify.py`. Testes: `tests/test_e4_receipt.py`, `tests/test_e4_final_window.py`.
Somente biblioteca padrão. Escopo: sintético; não altera lógica financeira nem o motor.

## Recibo (`e4-receipt-v1`, JSON canônico)

`run_id`, `created_at` (informativo), `time_anchor: null` + nota, dataset (`snapshot_hash`,
`calendar_id`, primeira/última sessão), `config_hash`, código (`git_commit`, `dirty`, Python,
plataforma; `null` quando o git não está disponível, nunca inventado), aleatoriedade por componente
(`seed` inteiro, ou `null` com `reason` obrigatório), tentativas (`digest`, `count`), trilha E1
(`entries`, `head_hash`, `config_hash`), execução (SHA-256 de `manifest.json` e `audit.json`),
pré-registro (SHA-256 por documento e dos cortes). Caminhos relativos ao diretório do recibo.
`write_receipt` grava uma vez e recusa sobrescrever recibo diferente.

## Verificador (`tools/qtre_verify.py RECIBO`)

Recalcula tudo: hash e identidade do manifesto, replay F1, **reexecução da auditoria em cópia**
comparando os bytes do `audit.json`, digest e contagem do registro de tentativas, cadeia da trilha,
documentos de pré-registro e cortes, regra de seed. Saída por check (`[OK]`/`[FAIL]`), avisos
(`[WARN]`) e `RESULT`. Códigos: 0 válido, 1 inválido, 2 ilegível. Roda com `python -I`.
Árvore suja e ausência de commit aparecem como aviso, não escondidos.

## Trava da janela final (E4)

- `create_seal`: hash dos documentos de protocolo, dos cortes, do digest do registro e do manifesto
  **separado** dos dados finais; grava uma vez, com `seal_sha256` próprio.
- `FinalWindowGuard.open`: exige seal íntegro e inalterado; recusa segunda abertura; recusa se o
  registro ganhou tentativas depois do selo; recusa documento, cortes ou manifesto alterados.
  Aberturas e recusas entram em `access_log.jsonl` (append-only, hash encadeado).
  `verify_access_log` detecta alteração; log quebrado impede nova abertura.
- Isolamento: teste estático (`ast`) falha se qualquer módulo de `src/qtre` ou `tools/` importar
  `final_window` ou citar `final_test`.

## Limites (declarados)

1. Cadeia de hashes não é assinatura: quem reescreve todos os arquivos e o recibo não é detectado.
2. **Sem âncora externa de tempo** (gate G3 não aprovado): `created_at` e `sealed_at` não provam data.
3. A trava é de software: ler os arquivos finais diretamente a contorna; o teste estático só cobre
   o código deste repositório.
4. O recibo referencia a trilha E1 (cadeia `DecisionTrail`); a trilha E1b (`decision_trace`/
   `order_attempts`) tem manifesto próprio e não é referenciada aqui.
5. O verificador não confere o commit atual contra o do recibo.
6. Nada aqui valida desempenho: só integridade e ordem de eventos.
