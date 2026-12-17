# Contrato — diagnósticos de sobreajuste e tamanho de amostra v1 (Frente C)

Código: `src/qtre/validation/overfitting.py`. Testes: `tests/test_f7_overfitting.py`.
**Informativo.** Não altera DSR, bootstrap, `verdict` v1, motor nem contabilidade Decimal. A integração
ao veredito exige o documento novo `criterios-veredito-f6-v2.md` (gate G2, **não aprovado**).

## Convenções

Retornos por período em `float` (estatísticas de ranking e razões, sem contabilidade monetária).
Sharpe **por período** (média/desvio amostral, ddof=1, taxa livre de risco zero salvo se o chamador
a subtrair); anualização só na apresentação, com `periods_per_year` explícito. Entradas não finitas,
matriz irregular ou variância zero na seleção são rejeitadas, nunca pontuadas em silêncio. Linhas =
períodos; colunas = as N tentativas **registradas**, em calendário único, alinhado e completo.

## Funções

| Função | O que calcula | Referência |
|---|---|---|
| `probability_of_backtest_overfitting` | PBO por CSCV: S blocos contíguos, todas as C(S, S/2) escolhas; melhor coluna no treino (Sharpe), posto relativo ω = posto/(N+1) fora da amostra (posto médio em empates), λ = ln(ω/(1−ω)); PBO = parcela com λ ≤ 0 | Bailey, Borwein, López de Prado e Zhu (2017) |
| `min_track_record_length` | MinTRL = 1 + [1 − γ₃·SR + (γ₄−1)/4·SR²]·(z/(SR−SR\*))²; Sharpe ≤ benchmark é rejeitado | Bailey e López de Prado (2012) |
| `sample_sufficiency` | MinTRL a partir da assimetria/curtose da própria amostra, comparado com seu tamanho | idem |
| `reality_check` | V = max_k √T·média(d_k) sobre diferenciais contra o baseline; nula por bootstrap circular em blocos com colunas recentradas; **seed obrigatória** | White (2000) |
| `overfitting_report` | pacote informativo; `synthetic=True` marca tudo `INCONCLUSIVO_SINTETICO` | — |

Empates: no treino, as colunas empatadas dividem o peso igualmente (invariância à permutação das
colunas); fora da amostra, posto médio. Limite de combinações configurável (padrão 20 000; S=16 gera
12 870).

## Verificação feita (17/12/2026)

- Oráculos exatos à mão: PBO com S=4, N=3 (6 combinações, PBO = 1/3, λ = ±ln 3); MinTRL normal
  (SR=0,1, 95% → 272,907…, 273 períodos); Reality Check com diferencial constante (p = 0 e p = 1).
- Reimplementação independente por força bruta confere com o módulo em matriz aleatória.
- Invariância à permutação de colunas (PBO e Reality Check); rejeição de entradas inválidas.

## Achado: PBO de uma única matriz de ruído varia muito

Em ruído gaussiano independente (N=10, T=160, S=8), o PBO por semente variou de **0,11 a 0,98** e a
média sobre 12 sementes foi 0,557 (N=4: 0,444). Um PBO isolado perto de 0,5 **não** é evidência de
ausência de sobreajuste, e um valor alto ou baixo isolado não é evidência de sobreajuste. O plano
previa um teste com seed fixa "≈ 0,5"; isso era inadequado e foi trocado por um teste da média sobre
12 sementes com tolerância [0,4; 0,7] (**escolhida depois de ver o resultado**, só proteção contra
regressão, não prova) mais a checagem de que a dispersão entre sorteios é grande.

## Limites declarados

1. As equações foram implementadas a partir das definições publicadas; **não** foram reconferidas
   visualmente nas páginas originais (PDFs e vault do Obsidian inacessíveis neste ambiente), como o
   `AGENTS.md` exige. Resultado reproduzido: apenas os oráculos locais acima.
2. PBO e Reality Check dependem do conjunto de tentativas registrado: tentativas não registradas
   invalidam a leitura. N pequeno e T curto dão PBO instável (ver achado).
3. MinTRL assume retornos estacionários e serialmente independentes; o bootstrap em blocos assume
   dependência fraca e bloco ≪ T; amostra curta não é corrigida.
4. O p do Reality Check tem resolução 1/`n_resamples` (p = 0 significa abaixo disso).
5. Amostra sintética não estabelece significância. Não implementado: SPA de Hansen (opcional, 4.10)
   e a seção no relatório comparativo (4.14), que alteraria o contrato e os artefatos versionados.
