---
tipo: experimento
projeto: quant-trading-engine
status: rascunho (vault AI Quant inacessível em 2026-12-17)
data: 2026-12-17
tags: [b3, cotahist, qualidade-de-dados]
---

# Aquisição COTAHIST 2010–2025 e fator de cotação 100 (2025)

Links sugeridos no vault: [[quant-trading-engine]], [[Fonte histórica B3]], [[Auditoria fonte histórica B3 2026-11-09]].

## Objetivo
Verificar se os dados históricos oficiais da B3 podem ser obtidos e lidos pelo parser do projeto, e explicar os registros com fator de cotação não padrão em 2025. Não é hipótese de estratégia: nenhuma lógica financeira foi alterada.

## O que foi feito
1. Download de `COTAHIST_A2010` a `COTAHIST_A2025` em `bvmf.bmfbovespa.com.br/InstDados/SerHist/` (com `--http1.1`; a primeira tentativa por HTTP/2 veio truncada). Os 16 zips passaram em `testzip`.
2. Arquivos em `data/b3/cotahist/*.zip`, hashes em `data/b3/SHA256SUMS`. `data/` é ignorado pelo Git e a licença da B3 restringe redistribuição: nada disso foi commitado.
3. `PYTHONPATH=src python3 tools/qtre_cotahist.py` gerou um CSV por ano e `manifest.json` em `data/b3/cotahist/csv/`.

## Resultados observados
- 17.685.669 registros no total, 2010–2025. Contagem do parser igual ao trailer em todos os anos.
- 2010–2024: trailer conta header+trailer (`all_lines`). 2025 (header de 30/12/2025): trailer conta só registros de dados (`data_records_only`), mudança de convenção detectada pelo parser.
- Flags raros em 2010–2024: `OHLC_INCONSISTENT` (2 em 2011; 280 em 2020), `TRADED_MISSING_OHLC` (2–65 por ano desde 2013), `NONSTANDARD_QUOTE_FACTOR` (10–45 em 2016, 2017 e 2024).
- 2025: 28.177 `NONSTANDARD_QUOTE_FACTOR`.

## Fator de cotação 100 em 2025
- 28.088 registros, todos com ISIN `BRIBOVINDM18` (instrumentos do Ibovespa): opções e exercícios (mercados 070, 080, 012, 013) e a série `IBOV11` (mercado 010, 63 registros).
- Primeira sessão com fator 100: 2025-02-14. Antes disso em 2025 (3.377 registros) e em todo 2024 (27.733) o mesmo ISIN tem fator 1. Depois de 14/02/2025 só aparece fator 100.
- Volume R$ / quantidade / preço ≈ 0,01 nesses registros (1,00 com fator 1; 0,001 com fator 1000): o preço é cotado por 100 unidades. Exemplo `IBOV11` 2025-06-04: fechamento 137.005; 56.779 unidades; R$ 77.790.068,95; 77.790.068,95 / 56.779 = 1.370,05 = 137.005 / 100.
- Fatores 10 (3 registros, ISIN de índice small) e 10000 (86, opções de Azul) são marginais.
- O layout oficial (rev. 2.0, 05/10/2020) documenta só `1` e `1000` em `FATCOT`; por isso o parser (`STANDARD_FACTORS = (1, 1000)`) sinaliza corretamente. Não localizei revisão mais nova do layout e não li as páginas visualmente.

## Limites
- Não há confirmação da B3 de que o fator 100 é intencional; a leitura vem do cálculo de volume e do layout de 2020.
- Só comparei 2024 com 2025 para esse fator.
- Para momentum com ações do mercado 010 o impacto em 2025 é praticamente nulo (só `IBOV11`).
- Nada aqui valida cobertura de deslistados, eventos corporativos, `available_at`, revisões nem licença para pesquisa reproduzível (itens ainda não demonstrados na auditoria de 09/11/2026).
- `make check` não foi executado: nenhum código foi alterado.

## Próximos passos
- Tratar `quote_factor` por registro em qualquer uso de preço ou volume de opções do Ibovespa.
- Confirmar o fator 100 com a B3 ou com layout mais recente.
- Decidir se `STANDARD_FACTORS` ganha um fator documentado e testado (exige aprovação de escopo).
