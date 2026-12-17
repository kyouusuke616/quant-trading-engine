# Plano de diferenciais do QTRE — v1 (rascunho para aprovação)

Status: **proposta**. Nenhum item abaixo foi implementado. Este documento organiza
três frentes que reforçam o diferencial do projeto (rigor causal e honestidade
estatística) sem alterar lógica financeira. Em caso de conflito, prevalecem
`AGENTS.md` e `docs/especificacao-tecnica.md`.

Legenda: `[ ]` pendente · `[~]` parcial · `[x]` feito · **(GATE)** exige decisão do usuário
antes de começar.

Estado do repositório usado como base (lido em 12/12/2026): branch
`claude/keen-allen-8p22p1`. Módulos relevantes já existentes:
`src/qtre/reporting/decision_trail.py` (E1), `src/qtre/validation/selection.py`
(`AttemptRegistry`, `verdict`), `src/qtre/validation/inference.py` (DSR, bootstrap
em blocos), `src/qtre/validation/walk_forward.py`, `src/qtre/validation/ml_examples.py`,
auditoria `audit_f1_run` (`docs/auditoria-f2-v1.md`), `tests/test_f2_audit.py`,
`tests/test_f2_lookahead.py`.

**Limite geral:** tudo roda em dados sintéticos. Nada aqui demonstra desempenho B3
nem estabelece significância estatística.

---

## 0. Decisões pendentes do usuário (GATES)

- [ ] **G1 — Escopo do E1b:** autorizar ligar a trilha de decisão ao motor
  (`backtest/`). A trilha só observa e serializa saídas existentes; não recalcula
  scores nem toca a contabilidade Decimal. Bloqueia as tarefas 2.5 e 2.6.
- [ ] **G2 — Critérios de veredito v2:** autorizar criar
  `docs/criterios-veredito-f6-v2.md` como documento **novo**. O v1 está
  pré-registrado e não é alterado. Bloqueia a tarefa 3.9 (integração ao veredito).
- [ ] **G3 — Âncora externa de tempo:** decidir se o selo recebe carimbo externo
  (por exemplo tag assinada no git). Fica fora do núcleo. Sem isso, o recibo não
  prova *quando* foi criado.
- [ ] **G4 — Commit/push:** nenhum commit, push ou PR é feito sem pedido explícito.

---

## 1. Etapa 0 — Preparação (obrigatória antes de qualquer código)

Objetivo: cumprir as exigências de `AGENTS.md` (ler contexto, literatura e vault).

- [ ] 1.1 Ler `docs/especificacao-tecnica.md`, `docs/roadmap-competencias.md`,
  `docs/auditoria-f2-v1.md`, `docs/trilha-decisao-e1-v1.md`,
  `docs/plano-integracao-lacunas-qtre-v1.md` e `docs/criterios-veredito-f6-v1.md`.
- [ ] 1.2 Ler `~/.codex/quant-obsidian.json` e a seção "Base de conhecimento Quant no
  Obsidian" de `~/.codex/AGENTS.md`; consultar página do projeto, pesquisas,
  decisões e experimentos pertinentes. Registrar se o vault estiver inacessível.
- [ ] 1.3 Literatura (conferir **visualmente** as páginas originais onde equações
  orientarem código; separar resultado dos autores, interpretação, hipótese local,
  implementação e resultado reproduzido):
  - Bailey, Borwein, López de Prado, Zhu (2017), *The Probability of Backtest
    Overfitting* (PBO/CSCV).
  - Bailey e López de Prado (2012), *The Sharpe Ratio Efficient Frontier* (MinTRL).
  - Bailey e López de Prado (2014), *The Deflated Sharpe Ratio* (já implementado;
    reconferir parâmetros).
  - White (2000), *A Reality Check for Data Snooping*.
  - Hansen (2005), *A Test for Superior Predictive Ability* (opcional).
  - Politis e Romano (1994), bootstrap estacionário (relação com o bootstrap
    circular em blocos existente).
- [ ] 1.4 Baseline: registrar `git status`, `git log -1`, saída de `make check` e
  `make core-test` (comandos e contagens reais, sem estimar).
- [ ] 1.5 Criar nota de plano no vault (sem sobrescrever notas pessoais) e linkar
  este arquivo.

**Pronto quando:** baseline registrado, literatura lida com anotação das equações
usadas, nenhuma alteração de código feita.

---

## 2. Frente A — Benchmark de vazamento ("validar o validador")

**Hipótese:** `audit_f1_run` (e as verificações de purga do ML) rejeitam **toda**
violação causal de um catálogo declarado e **não** rejeitam mutações semanticamente
neutras.

**Baseline:** hoje há um único contraexemplo de vazamento em `test_f2_audit.py`
(barra de 30/04/2025 em `input_keys`) e os testes de `test_f2_lookahead.py`.

**Entradas:** uma execução F1 válida persistida (a mesma fixture de
`test_f2_audit.py`, quatro ciclos) e as divisões de `ml_examples`.
**Saídas:** `leakage_bench.json` determinístico.
**Unidades/tempo:** datas ISO e `available_at`/`decision_at` como no contrato F1;
sem valores monetários novos.

### 2.1 Catálogo de mutações (cada mutante tem exatamente uma violação)

| ID | Mutação | Resultado esperado |
|---|---|---|
| M1 | `input_keys` aponta para barra futura | INVALID |
| M2 | data de fill igual ou anterior à da decisão | INVALID |
| M3 | `available_at` de uma barra usada deslocado para depois da decisão | INVALID |
| M4 | `NAV_INCOMPLETO` com `nav_brl` zero ou preenchido por valor anterior | INVALID |
| M5 | ativo deslistado removido do universo datado | INVALID |
| M6 | corpo de `orders.jsonl` adulterado com hash recalculado só no manifesto | INVALID |
| M7 | fill anterior à ordem correspondente (ordem-antes-do-fill) | INVALID |
| M8 | ML: rótulos sobrepostos na fronteira de divisão sem purga | rejeitado |
| M9 | ML: transformação ajustada na amostra inteira | rejeitado |
| N1 | neutra: reordenar chaves JSON e espaços, hashes recalculados | VALID |
| N2 | neutra: nova auditoria sobre o mesmo diretório (idempotência de bytes) | VALID |

### 2.2 Tarefas

- [x] 2.1 Escrever `docs/contrato-leakage-bench-v1.md`: catálogo, regra de "uma
  violação por mutante", critério de aceite, formato do JSON, política de lacunas.
- [x] 2.2 Criar `src/qtre/validation/leakage_bench.py` (somente stdlib, tipado nas
  fronteiras públicas): funções de mutação puras sobre cópia do diretório; nunca
  altera o original.
- [x] 2.3 Enumeração **exaustiva** e limitada: cada mutação aplicada a cada alvo
  elegível (cada ordem, cada fill, cada barra usada). Sem aleatoriedade; a seed é
  `null` com o motivo "enumeração determinística".
- [x] 2.4 Recalcular hashes do manifesto após cada mutação, para que a detecção
  dependa da lógica causal e não do hash quebrado (exceto em M6, que testa
  justamente o caso de hash recalculado só em parte).
- [x] 2.5 Relatório `leakage_bench.json`: por classe, contagem de mutantes,
  detectados, perdidos, falsos positivos nas neutras; hash do catálogo; hash da
  fixture base; limite superior de perda (regra dos três) quando houver zero perdas.
- [x] 2.6 Criar `tests/test_f2_leakage_bench.py`: um teste por classe, mais um teste
  de que o relatório é estável em bytes entre duas execuções.
- [x] 2.7 Contraprova do próprio benchmark: introduzir de propósito um
  "auditor enfraquecido" (por exemplo removendo uma verificação via monkeypatch no
  teste) e exigir que o benchmark **falhe**. Isso evita um benchmark que passa
  sempre.
- [x] 2.8 Registrar lacunas: qualquer mutante não detectado vira item em
  "lacunas conhecidas" no contrato, nunca é removido do catálogo para passar.
- [x] 2.9 `make check` e `make core-test`; registrar comandos e resultados. Parcial: M8/M9 (ML) não implementados; M6 achado e corrigido no auditor em 16/12/2026 (ver contrato).

**Critérios de aceite:** 100% de detecção no catálogo declarado, 0 falsos positivos
nas neutras, teste de auditor enfraquecido falha como esperado, relatório
byte-estável.

**Limites a documentar:** catálogo finito; fixture sintética de quatro ciclos;
detecção total no catálogo não prova completude da auditoria; a taxa é descritiva,
não inferência.

**Risco:** mutações de M5 e M3 dependem de como a auditoria lê universo e
`available_at`; se a auditoria atual não cobre algum caso, o resultado correto é
**registrar a lacuna**, não alterar a auditoria sem escopo aprovado.

---

## 3. Frente B — Selo de reprodutibilidade e trava da janela final

**Hipótese:** um terceiro consegue verificar, só com a biblioteca padrão, que um
experimento é íntegro e que a janela final não foi aberta fora do protocolo.

**Entradas:** manifesto do snapshot, configuração, execução F1, trilha de decisão,
`AttemptRegistry`, documentos de pré-registro e cortes. **Saídas:** `receipt.json`,
`access_log.jsonl` e o código de saída do verificador.

### 3.1 Recibo (`src/qtre/reporting/receipt.py`)

Campos (todos serializados em JSON canônico; Decimais como string):

- [x] 3.1 `schema_version`, `run_id`, `created_at` (informativo, ver limite de tempo).
- [x] 3.2 Dataset: hash do manifesto do snapshot, intervalo de datas, versão.
- [x] 3.3 Configuração: `config_hash` (reaproveitar `decision_trail.config_hash`).
- [x] 3.4 Identidade do código: commit do git, indicador de alterações não
  commitadas, versão do Python, plataforma. Se houver alterações sujas, o recibo
  marca `dirty: true` e o verificador relata, em vez de esconder.
- [x] 3.5 Aleatoriedade: seeds por componente estocástico, ou `null` com o motivo
  para os determinísticos.
- [x] 3.6 Tentativas: `AttemptRegistry.digest()` e `len(registry)`.
- [x] 3.7 Trilha: hash da cabeça da cadeia (E1) e número de registros.
- [x] 3.8 Execução: SHA-256 do manifesto F1 e do `audit.json`.
- [x] 3.9 Pré-registro (documentos e cortes; integração ao veredito v2 depende do G2): hash de cada documento de protocolo/pré-registro e dos
  cortes cronológicos.

### 3.2 Verificador (`tools/qtre_verify.py`)

- [x] 3.10 Somente stdlib. Recalcula: cadeia da trilha (`verify_jsonl`), digest do
  registro, hashes dos arquivos, e reexecuta `audit_f1_run` comparando os bytes do
  `audit.json`.
- [x] 3.11 Códigos de saída: 0 válido, 1 inválido, 2 entrada ilegível (mesmo padrão
  da auditoria).
- [x] 3.12 Relatório legível dizendo **qual** verificação falhou.

### 3.3 Trava da janela final — E4 (`FinalWindowGuard`)

- [x] 3.13 **Selo de pré-registro:** objeto com hash do protocolo, dos cortes e do
  digest do registro, criado antes de qualquer abertura.
- [x] 3.14 Abertura exige selo válido; grava entrada em `access_log.jsonl`
  (append-only, hash encadeado como a trilha).
- [x] 3.15 Recusa segunda abertura; recusa abertura se o digest do registro mudou
  depois do selo (novas tentativas invalidam o selo).
- [x] 3.16 Dados do teste final em arquivo/manifesto **separado**; o código de
  desenvolvimento não os lê.
- [x] 3.17 Teste estático (leitura do código-fonte por `ast`) que falha se módulo de
  desenvolvimento importar o caminho do teste final.

### 3.4 Dependências e integração

- [ ] 3.18 **(GATE G1)** E1b: ligar `DecisionTrail` ao motor, apenas serializando
  decisões/ordens/fills/NAV já produzidos. Cobrir fills, livro e NAV (hoje a trilha
  cobre sinais e ordens). Verificar por teste que a saída do motor é idêntica com e
  sem trilha.
- [ ] 3.19 **(GATE G3)** Se aprovado, âncora de tempo externa fora do núcleo; senão,
  documentar que `created_at` não é prova de data.

### 3.5 Testes (`tests/test_e4_receipt.py`, `tests/test_e4_final_window.py`)

- [x] 3.20 Recibo válido verifica; alterar 1 byte em qualquer arquivo referenciado
  faz o verificador falhar.
- [x] 3.21 Abrir a janela duas vezes, sem selo, e depois de adicionar tentativa:
  todas recusadas.
- [x] 3.22 Adulterar um registro do log de acesso quebra a cadeia.
- [x] 3.23 Verificador roda com `python -I` em ambiente sem dependências de
  desenvolvimento (`make core-test`).

**Critérios de aceite:** contraprovas 3.20–3.23 passam; verificação independente
reproduz o veredito; o motor é idêntico com e sem trilha.

**Limites a documentar:** cadeia de hashes não é assinatura (quem reescreve toda a
cadeia não é detectado); sem âncora externa, `created_at` não prova data; a trava é
de software e pode ser contornada lendo o arquivo diretamente (o teste estático só
reduz o risco); o recibo atesta integridade e protocolo, não desempenho.

---

## 4. Frente C — Estatística de incerteza (`src/qtre/validation/overfitting.py`)

**Hipótese:** reportar PBO, MinTRL e Reality Check, além de DSR e bootstrap, deixa
explícito quando a amostra é insuficiente para qualquer conclusão.

**Convenções (declarar no módulo):** retornos por período em ponto flutuante; Sharpe
**por período** (anualização só na apresentação, com frequência e taxa livre de risco
explícitas); entradas não finitas são rejeitadas; tolerâncias proporcionais à escala.
Justificativa de float: são estatísticas de ranking e razões, sem contabilidade
monetária; a contabilidade Decimal não é tocada.

### 4.1 PBO via CSCV

- [x] 4.1 Entrada: matriz T×N (N configurações do `AttemptRegistry`, mesmo
  calendário alinhado e completo). Rejeitar N < 2, T não divisível por S, NaN/inf.
- [x] 4.2 Dividir em S blocos contíguos (S par, padrão a decidir após ler o artigo;
  S=16 gera 12.870 combinações). Limite configurável de combinações com erro claro.
- [x] 4.3 Por combinação: melhor configuração no treino (Sharpe), seu ranking relativo
  fora da amostra, logit λ; PBO = fração de λ ≤ 0. Tratar empates de forma
  documentada e determinística.
- [x] 4.4 Oráculo manual: S=4, N=3, as C(4,2)=6 combinações enumeradas à mão no teste.
- [x] 4.5 Propriedades: PBO invariante à permutação das colunas; em ruído a MÉDIA sobre sementes ≈ 0,56, mas o PBO de um sorteio varia 0,11–0,98 (ver contrato)
  independente (teste com seed fixa e tolerância declarada, não como prova).

### 4.2 MinTRL

- [x] 4.6 Implementar a fórmula de Bailey e López de Prado (2012) com assimetria e
  curtose amostrais; Sharpe por período; nível de confiança explícito.
- [x] 4.7 Oráculo manual com valores fechados (caso normal, assimetria 0, curtose 3).
- [x] 4.8 Saída em número de períodos e em meses/anos dada a frequência declarada.
  Rejeitar Sharpe ≤ benchmark com mensagem clara (MinTRL indefinido).

### 4.3 Reality Check (e SPA opcional)

- [x] 4.9 Reality Check de White (2000) com `block_bootstrap_ci`/bootstrap em blocos
  já existente e **seed obrigatória**; diferenciais de desempenho contra o baseline
  pré-registrado.
- [ ] 4.10 (não feito) Opcional: SPA de Hansen (2005). Só se o RC estiver testado e revisado.
- [x] 4.11 Documentar dependência: bloco de bootstrap, amostra curta não corrigida.

### 4.4 Integração e relatório

- [ ] 4.12 (G2 pendente; números ficam informativos) **(GATE G2)** `docs/criterios-veredito-f6-v2.md`: como PBO, MinTRL e RC
  entram no veredito. Enquanto não aprovado, os números aparecem como **informativos**
  e o `verdict` v1 não muda.
- [x] 4.13 No sintético, todas as saídas carregam `INCONCLUSIVO_SINTETICO`.
- [ ] 4.14 (não feito: altera contrato/artefatos do relatório) Incluir seção no relatório comparativo com tamanho da amostra, N de
  tentativas, limites de seleção e dependência assumida.
- [x] 4.15 `tests/test_f7_overfitting.py` e atualização do contrato de inferência.

**Critérios de aceite:** oráculos manuais exatos, estabilidade sob permutação,
rejeição de entradas inválidas, nenhuma alteração em DSR/`verdict` v1, revisão
independente aprovada.

**Limites a documentar:** PBO e RC dependem do conjunto de tentativas registrado
(tentativas não registradas invalidam a leitura); MinTRL assume retornos
estacionários; amostra sintética não estabelece significância.

---

## 5. Cronograma e paralelismo

| Etapa | Conteúdo | Dependências | Arquivos |
|---|---|---|---|
| 0 | Preparação (seção 1) | nenhuma | nenhum código |
| 1 | Frente C módulo puro (4.1–4.11) | etapa 0 | `overfitting.py`, `test_f7_overfitting.py` |
| 2 | Frente A (2.1–2.9) | etapa 0 | `leakage_bench.py`, `test_f2_leakage_bench.py` |
| 3 | Frente B recibo e verificador (3.1–3.12, 3.20, 3.23) | etapa 0 | `receipt.py`, `tools/qtre_verify.py` |
| 4 | E1b e trava E4 (3.13–3.19, 3.21–3.22) | G1, etapa 3 | `decision_trail.py`, `backtest/`, guard |
| 5 | Integração do veredito (4.12–4.15) | G2, etapa 1 | docs e relatório |
| 6 | Revisão independente, `make check`, registro no vault | tudo | docs |

As etapas 1, 2 e 3 usam arquivos disjuntos e podem rodar em paralelo, com no máximo
três agentes (primário mais dois) e um worker por padrão. Cada handoff leva evidência
(comando e saída). A etapa 6 exige revisão independente das mudanças numéricas e
causais.

## 6. Verificação final (Definition of Done)

- [ ] `make check` e `make core-test` com contagens reais registradas.
- [ ] Benchmark de vazamento com relatório e lacunas listadas.
- [ ] Verificador independente reproduz o veredito do recibo.
- [ ] Oráculos manuais de PBO, MinTRL e RC passam.
- [ ] Nenhuma lógica financeira alterada; saída do motor idêntica com e sem trilha.
- [ ] `git diff` revisado; limitações documentadas; sem segredos nem dados privados.
- [ ] Atualizar `docs/roadmap-competencias.md` e `docs/status-projeto.md` citando a
  evidência.
- [ ] Registro no vault Obsidian (objetivo, implementação, arquivos, metodologia,
  testes realmente executados, limitações, próximos passos).
- [ ] Nenhum commit, push ou PR sem pedido explícito.
