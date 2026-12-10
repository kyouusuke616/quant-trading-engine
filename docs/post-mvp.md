# Pós-MVP — painel de ativo e integração com o motor

Status: proposta de backlog. Nenhum item abaixo está implementado.
Data: 2026-12-10. Base: painel atual em `src/qtre/panel/` (commit `10646fe` da branch
`claude/gracious-bell-zasdwa`).

## 0. Ponto de partida

### 0.1 O que o MVP faz hoje

- Servidor stdlib local (`python -m qtre.panel.server`, `make panel`) em `127.0.0.1`.
- Endpoint único `GET /api/ticker?symbol=XXXX`, que busca o histórico diário de 10 anos no
  endpoint público não oficial do Yahoo Finance (`<TICKER>.SA`), calcula e devolve:
  preço, variação, volume, volume médio de 30 dias, máxima/mínima de 52 semanas, retornos
  (1M, 3M, YTD, 1Y, 3Y, 5Y), sinal técnico heurístico e a série de fechamentos.
- Fundamentos lidos de `src/qtre/panel/data/<TICKER>.json` (hoje só BPAC11, transcrito de
  capturas de tela do usuário, sem data de divulgação).
- Interface estática (HTML/CSS/JS puro): busca, gráfico com cursor e períodos, medidor técnico,
  abas de indicadores, tickers recentes.
- Cache em memória de 60 s por ticker. Validação de ticker por regex `^[A-Z0-9]{4,6}$`.

### 0.2 Limitações herdadas que condicionam tudo abaixo

| Limitação | Consequência para o pós-MVP |
|---|---|
| Fonte de cotações não oficial, sem contrato, sem direitos de uso verificados | Qualquer recurso que dependa dela é **informativo**. Não pode alimentar backtest nem ser apresentado como validação. |
| Fechamentos sem ajuste de proventos e sem `available_at` por registro | Impede uso causal no motor. Retorno total exige série de proventos (item 5). |
| Fundamentos sem data de divulgação | Proíbe usar fundamentos em decisão simulada (viés de antecipação). |
| Sem calendário oficial B3 no painel | Lacunas de pregão não são detectáveis; não preencher com forward-fill. |
| Sem autenticação nem armazenamento no servidor | Favoritos e alertas só podem ser locais ao navegador até haver decisão sobre contas. |

### 0.3 Regras do projeto que valem para todo item (`AGENTS.md`)

1. **Separação informativo × motor.** Funcionalidades do painel não alteram lógica financeira
   do motor. Itens que tocam o motor (7 e 8) exigem **aprovação explícita de escopo** antes de
   qualquer mudança em lógica de trading, configuração de estratégia ou cálculo.
2. **Decimal vs. float.** Contabilidade do motor continua em `Decimal`. Analytics de exibição
   (volatilidade, correlação, beta) podem usar `float`, desde que: entradas não finitas sejam
   rejeitadas, as tolerâncias de teste sejam relativas à escala e a escolha seja justificada na
   documentação do item.
3. **Sem forward-fill de dados de execução** e sem transformar dado ausente em retorno zero.
4. **Métricas ajustadas a risco** declaram frequência, taxa livre de risco e exigem série
   completa e alinhada.
5. **Dados sintéticos não provam significância estatística.** Qualquer tela que mostre
   resultados de `examples/` leva essa marcação visível.
6. **Reprodutibilidade:** toda resposta de API que alimente análise registra fonte, janela,
   data/hora da coleta e hash do conjunto de dados usado.
7. **Núcleo só com stdlib.** Dependências novas só como dependência de desenvolvimento
   fixada em `requirements-dev.txt`. O frontend continua sem build step, salvo decisão
   explícita em contrário (ver seção 12).
8. **Sem credenciais de corretora, sem negociação ao vivo, sem dados privados no repositório.**
9. **Validação:** `make check` após mudança substancial; testes com oráculos manuais exatos,
   contraexemplos de vazamento, invariantes e casos gerados limitados.

### 0.4 Visão geral e priorização

| # | Item | Grupo | Valor | Esforço | Risco | Depende de |
|---|---|---|---|---|---|---|
| 1 | Comparador de ativos | A. Preços | Alto | M | Baixo | — |
| 2 | Comparação com o IBOV (beta, excesso) | A. Preços | Alto | M | Médio | 1 |
| 3 | Painel de risco do ativo | A. Preços | Alto | M | Médio | — |
| 4 | Indicadores técnicos no gráfico | A. Preços | Médio | M | Baixo | — |
| 5 | Dividendos e retorno total | A. Preços | Alto | M | Médio | fonte de proventos |
| 6 | Favoritos e alertas | A. Preços | Médio | P/M | Baixo | — |
| 7 | Simulador de estratégia simples | B. Motor | Alto | G | Alto | aprovação de escopo, 5 |
| 8 | Visualizador dos resultados do motor | B. Motor | Médio | M | Baixo | — |
| 9 | Fundamentos para qualquer ticker | C. Dados | Alto | G | Alto | decisão de fonte |
| 10 | Screener | C. Dados | Médio | M | Médio | 9 |
| 11 | Notícias e eventos | C. Dados | Baixo/Médio | M | Alto (licença) | decisão de fonte |

Esforço: P = até 1 dia, M = 2 a 5 dias, G = mais de 1 semana. Estimativas de ordem de grandeza,
sem validação com o time.

**Ordem recomendada:** 3 → 1 → 2 → 4 → 6 → 8 → 5 → 9 → 10 → 7 → 11. O item 3 vem primeiro por
reaproveitar a série já buscada e não exigir nenhuma decisão externa; o 7 fica depois porque
mistura painel e motor e exige as decisões da seção 11.

---

## Grupo A — Análise de preços (usa o histórico que já buscamos)

### Item 1 — Comparador de ativos

**Objetivo.** Permitir que o usuário coloque 2 a 6 tickers no mesmo gráfico e compare desempenho
relativo, em vez de olhar cada painel isolado.

**Valor para o usuário.**
- Responde "qual foi melhor no período?" sem exportar nada para planilha.
- Mostra diversificação real por meio da correlação entre os ativos.

**Escopo da v1.**
- Campo de busca múltipla (chips): digitar ticker e Enter adiciona; "×" remove. Máximo 6.
- Gráfico normalizado em **base 100** na data inicial comum do período escolhido.
- Seletor de período (1M, 3M, 6M, YTD, 1Y, 3Y, 5Y, Máx) e cursor com valores de todas as séries.
- Tabela resumo por ativo: retorno no período, volatilidade anualizada, drawdown máximo.
- Matriz de correlação de retornos diários (heatmap) com valores numéricos visíveis.
- Link compartilhável: `#cmp=PETR4,VALE3,ITUB4&r=1Y`.

**Fora do escopo da v1.** Ponderação de carteira, rebalanceamento, correlação móvel, ativos fora
da B3.

**Definições e cálculo.**
- Base 100: `I_t = 100 * P_t / P_0`, com `P_0` o primeiro fechamento da data comum.
- Retornos diários simples: `r_t = P_t / P_{t-1} - 1`.
- Correlação de Pearson sobre as datas em que **todos** os ativos têm fechamento (interseção).
  Não preencher datas faltantes. Informar na tela quantas observações entraram.
- Data comum inicial = maior entre as primeiras datas das séries no período; se um ativo começou
  depois (IPO recente), o gráfico começa nessa data e a tela avisa o encurtamento.
- Volatilidade anualizada: `desvio-padrão amostral(r) * sqrt(252)` (ver item 3 para premissas).

**Dados.** Mesma fonte do MVP. Uma consulta por ticker, reaproveitando o cache de 60 s.

**API.** `GET /api/compare?symbols=PETR4,VALE3&range=1Y` devolvendo:
`{range, common_start, n_obs, series: {SYM: [[data, base100]]}, summary: {SYM: {...}}, corr: {labels, matrix}}`.
Erros por ticker devem ser parciais: um ticker inválido não derruba a resposta; ele vem em
`errors: {SYM: "mensagem"}`.

**Interface.**
- Cores com contraste suficiente e rótulos diretos nas linhas (não só legenda).
- Heatmap com escala divergente centrada em 0 e texto legível sobre qualquer cor.
- Em telas estreitas, tabela rolável e heatmap em lista.

**Validação e testes.**
- Oráculo manual: duas séries de 5 pontos com correlação conhecida (ex.: uma linear, outra
  idêntica → 1; outra espelhada → −1; ortogonal → 0).
- Interseção de datas: série com um feriado faltando em um ativo não pode ser preenchida.
- Normalização: primeiro ponto de todas as séries igual a 100 exatamente (tolerância 1e-12).
- Rejeitar `NaN`/`inf` na entrada da correlação.
- Variância zero (preço constante) → correlação indefinida, mostrar "—", nunca 0.
- Limite de 6 tickers e de tamanho de consulta aplicado no servidor, não só no cliente.

**Riscos e limitações.**
- Correlação de retornos diários é sensível ao período e a dias de baixa liquidez; mostrar o
  número de observações e não sugerir causalidade.
- Fechamentos sem ajuste de proventos distorcem comparação entre pagadores e não pagadores de
  dividendos até o item 5 existir. Isso deve constar na tela.

**Critérios de aceite.**
- Comparar 3 tickers reais em 1Y retorna em menos de 3 s com cache frio.
- Números da tabela conferem com cálculo independente em script de teste.
- Ticker inválido gera erro parcial, sem quebrar os demais.

**Esforço:** M.

---

### Item 2 — Comparação com o IBOV (beta e retorno em excesso)

**Objetivo.** Situar o ativo em relação ao mercado: quanto rendeu acima/abaixo do índice e quanto
se move com ele.

**Valor.** O retorno isolado não diz nada sem referência. Beta e excesso são as perguntas mais
comuns de quem avalia um papel.

**Escopo da v1.**
- Série do Ibovespa como benchmark selecionável (outros benchmarks na v2: IFIX, SMLL, CDI).
- Gráfico de preço normalizado do ativo contra o benchmark.
- Cartões: retorno do ativo, retorno do benchmark, **excesso** (diferença), beta, correlação,
  R² e tracking error.
- Janelas de estimativa selecionáveis: 6M, 1Y, 3Y, 5Y.

**Definições e cálculo.**
- Retornos diários simples do ativo `r_a` e do benchmark `r_b` sobre as **datas em comum**.
- Beta (OLS): `beta = Cov(r_a, r_b) / Var(r_b)` com estimadores amostrais consistentes.
- Alfa de regressão diário: `alpha = mean(r_a) - beta * mean(r_b)`; exibir anualizado apenas se
  houver aviso claro, e sem apresentá-lo como "habilidade".
- Excesso no período: `R_a - R_b` (diferença simples de retornos acumulados). Informar que não é
  retorno ativo geométrico.
- Tracking error: `desvio-padrão(r_a - r_b) * sqrt(252)`.
- Risco-livre **não** entra em beta nem em excesso simples. Se o usuário pedir Sharpe/Treynor,
  exigir taxa livre explícita (ver item 3).
- Erro-padrão do beta: `se = sqrt((1 - R²) / (n - 2)) * sd(r_a) / sd(r_b)`; mostrar beta com
  intervalo aproximado de 95% (`beta ± 1,96 * se`) e o número de observações. Registrar que o
  intervalo assume resíduos não autocorrelacionados e homocedásticos, o que raramente vale em
  retornos diários; é uma indicação, não inferência rigorosa.

**Dados.**
- Ibovespa no Yahoo é `^BVSP`. Isso exige permitir exceção à regra de ticker de 4 a 6
  caracteres no servidor por **lista fechada** de benchmarks (nunca aceitar `^` livre do
  usuário).
- Observação crítica: o índice é de **retorno de preço**; o IBOV é, por construção, de retorno
  total (inclui reinvestimento de proventos), enquanto o fechamento do ativo no painel não.
  A diferença distorce o excesso. Antes de exibir, decidir: (a) usar ativo ajustado a proventos
  (item 5) ou (b) rotular claramente a assimetria. Recomendação: só liberar o excesso depois do
  item 5, ou exibir com aviso visível.

**API.** `GET /api/benchmark?symbol=BPAC11&bench=IBOV&window=1Y`.

**Validação e testes.**
- Série do ativo = 2 × benchmark em retornos → beta = 2, R² = 1, tracking error = `sd(r_b)`.
- Ativo = benchmark → beta = 1, excesso = 0, tracking error = 0.
- Ativo independente com dados gerados com semente fixa → beta próximo de 0 (tolerância
  derivada do erro-padrão, não valor fixo arbitrário).
- Menos de 30 observações em comum → recusar beta ("amostra insuficiente"). O limiar é
  hipótese de trabalho e deve ser registrado, não tratado como regra estatística.
- Datas desalinhadas: usar interseção; testar com feriado faltante em uma das séries.

**Riscos e limitações.**
- Beta instável no tempo e dependente da frequência (diário × semanal). Mostrar a janela e a
  frequência.
- Ativos de baixa liquidez têm beta enviesado para baixo por negociação não sincronizada.
- Beta contra o IBOV de ativos que compõem o próprio índice tem correlação mecânica.

**Critérios de aceite.** Casos sintéticos acima passam; tela mostra janela, frequência, n e aviso
de retorno de preço × total.

**Esforço:** M.

---

### Item 3 — Painel de risco do ativo

**Objetivo.** Dar uma leitura quantitativa de risco por ativo, com todas as premissas visíveis.

**Valor.** O medidor técnico atual responde "viés"; o investidor também precisa saber quanto o
ativo costuma cair e oscilar.

**Escopo da v1.**
- Volatilidade anualizada em janelas de 30, 90, 252 dias e série histórica da volatilidade móvel.
- Drawdown: curva de drawdown, **máximo** do período e **atual**, com datas de pico, fundo e
  recuperação (ou "não recuperado").
- VaR e CVaR (expected shortfall) **históricos** a 95% e 99%, horizonte de 1 dia.
- Histograma dos retornos diários com a cauda marcada e comparação com a normal de mesma
  média e desvio.
- Estatísticas de forma: assimetria (skewness) e curtose em excesso.
- Maior alta e maior queda diárias, com datas.

**Definições e cálculo.**
- Retorno simples diário `r_t = P_t/P_{t-1} - 1`. Para volatilidade, pode-se usar log-retorno;
  escolher um e declarar. Recomendação: log-retornos para volatilidade, simples para VaR em
  moeda; manter a convenção em um único módulo.
- Volatilidade anualizada: `sd_amostral(r) * sqrt(252)`. O 252 é convenção de pregões/ano; a
  B3 tem em média por volta de 247 a 252, e a diferença deve ser mencionada como aproximação.
- Anualizar por raiz de tempo assume retornos i.i.d.; o texto da tela deve dizer que é
  aproximação.
- Drawdown: `DD_t = P_t / max_{s<=t} P_s - 1`. Máximo = mínimo de `DD_t`. Recuperação = primeira
  data em que `P_t >= pico` anterior.
- VaR histórico a nível `a`: o quantil empírico `(1-a)` da distribuição de retornos (valor
  negativo), exibido como perda positiva. Definir a interpolação do quantil (ex.: método linear)
  e usá-la em todo o código e testes.
- CVaR: média dos retornos **menores ou iguais** ao VaR. Sensível ao tamanho da cauda; com
  252 observações a 99% há ~2,5 pontos na cauda; mostrar o número de pontos usados e avisar
  quando for menor que ~10 (limiar de trabalho, a documentar).
- Skewness e curtose em excesso com estimadores amostrais declarados.
- Volatilidade móvel: janela fixa, sem preencher o início (valores indefinidos nas primeiras
  `n-1` datas).

**Dados.** Já disponíveis no endpoint do MVP; sem nova fonte.

**API.** `GET /api/risk?symbol=PETR4&window=252`, com `{params, n_obs, vol, drawdown, var, cvar,
hist, moments, extremes}` e o bloco `params` repetindo todas as premissas usadas.

**Interface.**
- Cartões com número e **legenda da premissa** em texto pequeno ("histórico, 95%, 1 dia,
  252 obs").
- Curva de drawdown em área vermelha sob o eixo zero.
- Tooltip no histograma com contagem e faixa de retorno.

**Validação e testes.**
- Oráculo manual: série de 6 preços com drawdown, pico e fundo calculados à mão.
- Série monotônica crescente → drawdown máximo 0.
- VaR/CVaR em conjunto de retornos conhecido (ex.: 100 valores de −50% a +49% de passo 1%).
- Entradas com `NaN`, `inf`, preço ≤ 0 → erro explícito.
- Preço constante → volatilidade 0, skewness/curtose indefinidos (mostrar "—").
- Estabilidade numérica: comparar variância online (Welford) com duas passagens em série longa.

**Riscos e limitações.**
- VaR histórico depende da janela e não captura regimes que não ocorreram nela.
- Não é medida regulatória nem previsão. A tela precisa dizer isso.
- Eventos corporativos mal ajustados (desdobramentos) geram retornos falsos extremos; sinalizar
  retornos acima de um limite configurável como "possível evento corporativo" em vez de
  descartar.

**Critérios de aceite.** Todos os oráculos passam; cada número na tela exibe a premissa que o
gerou; casos degenerados mostram "—" e nunca zero.

**Esforço:** M.

---

### Item 4 — Indicadores técnicos no gráfico

**Objetivo.** Transformar o gráfico de linha em uma ferramenta de análise técnica opcional.

**Escopo da v1.**
- Candles (OHLC) como alternativa à linha; barras de volume.
- Sobreposições: SMA e EMA (períodos configuráveis), bandas de Bollinger.
- Painéis inferiores: RSI, MACD, volume.
- Escala linear/logarítmica e seletor de períodos já existente.
- Persistir escolhas no `localStorage`.

**Definições e cálculo.**
- SMA(n): média dos últimos n fechamentos; indefinida antes de n pontos.
- EMA(n): `EMA_t = α·P_t + (1−α)·EMA_{t−1}`, com `α = 2/(n+1)`. Declarar a semente (SMA dos
  primeiros n pontos é a convenção comum) e testar essa escolha.
- Bollinger(n, k): SMA(n) ± k × desvio-padrão. Declarar se o desvio é populacional ou amostral;
  convenção de mercado usual é populacional. Documentar a escolha.
- RSI de Wilder (já existe em `market.py`); reutilizar a mesma função no gráfico.
- MACD: `EMA12 − EMA26`; sinal = `EMA9` do MACD; histograma = MACD − sinal.
- Cálculo **no servidor** (Python) para testar e para garantir que gráfico e sinal técnico usem
  as mesmas funções; o cliente só desenha. Alternativa: duplicar em JS, o que exige testes de
  paridade; não recomendada.

**Dados.** O MVP guarda apenas fechamentos. Candles e volume exigem **OHLCV completo** na
resposta (o endpoint do Yahoo já o fornece). Ajustar `parse_chart` para manter abertura, máxima,
mínima, fechamento e volume, sem preencher valores ausentes.

**API.** `GET /api/chart?symbol=X&range=1Y&ind=sma20,ema50,bb20,rsi14,macd`.

**Validação e testes.**
- SMA/EMA/Bollinger/RSI/MACD contra valores calculados à mão em séries curtas.
- Paridade entre o RSI do gráfico e o RSI do sinal técnico.
- Períodos inválidos (zero, negativo, maior que a série) → erro ou série vazia, nunca zero.
- Limite máximo de indicadores por requisição.

**Riscos e limitações.**
- Indicadores são descritivos; a interface não deve implicar poder preditivo.
- Muitos indicadores sobrepostos prejudicam leitura; limitar a 3 sobreposições e 2 painéis.
- Escala log só para preços positivos.

**Critérios de aceite.** Gráfico com 3 indicadores renderiza fluido em 5 anos de dados diários
(~1.250 pontos); valores conferem com os oráculos.

**Esforço:** M.

---

### Item 5 — Dividendos e retorno total

**Objetivo.** Corrigir a principal distorção do MVP: fechamento sem proventos subestima o
retorno de pagadores de dividendos e invalida comparações (itens 1 e 2).

**Valor.** Retorno total é a medida correta para comparar ativos, FIIs e o IBOV.

**Escopo da v1.**
- Tabela de proventos: data-com, data de pagamento (se disponível), valor por ação, tipo
  (dividendo, JCP, rendimento de FII).
- Marcadores de proventos no gráfico.
- Dividend yield dos últimos 12 meses calculado a partir dos proventos (não copiado de terceiro).
- Linha de **retorno total** (reinvestindo proventos) ao lado do retorno de preço.
- Alternância "preço / retorno total" no comparador e na comparação com o IBOV.

**Definições e cálculo.**
- DY 12M = soma dos proventos por ação nos últimos 12 meses ÷ preço atual. Informar a base
  (data-com ou pagamento) e se é bruto ou líquido de IR.
- Tratamento de JCP: o valor bruto e o líquido diferem (retenção na fonte). Mostrar o valor
  **bruto** declarado e identificar o tipo; não inventar líquido sem fonte.
- Retorno total com reinvestimento na data-com: `TR_t = TR_{t-1} × (P_t + D_t) / P_{t-1}` quando
  há provento `D_t` com data-com em t (aproximação padrão; o reinvestimento no fechamento do
  mesmo dia é uma simplificação e deve ser declarada).
- Ajustes por desdobramento/grupamento/bonificação aplicados de forma consistente a preço e
  provento; verificar a ordem de aplicação para não contar duas vezes.

**Dados.**
- O endpoint do Yahoo traz eventos (`events=div,splits`) no mesmo gráfico, mas a qualidade para
  ativos brasileiros precisa ser auditada contra uma fonte oficial antes de confiar (B3
  eventos corporativos e comunicados via CVM). A sondagem de 2024–2025 já contou dividendos por
  ticker, sem comparar valores.
- Recomendação: tratar a fonte do Yahoo como **provisória** e criar uma auditoria que compare
  contagem e valores contra comunicados de proventos de uma amostra de 10 tickers antes de
  liberar.
- Registrar em cada resposta: fonte, data da coleta, hash da série de eventos.

**Validação e testes.**
- Oráculo manual: 3 datas, 1 provento, retorno total calculado à mão.
- Sem proventos → retorno total = retorno de preço exatamente.
- Provento em data sem pregão → deslocar para o próximo pregão ou recusar; escolher e testar.
- Desdobramento 2:1 no mesmo período de um provento → sem dupla contagem.
- Provento negativo ou não finito → rejeitar.

**Riscos e limitações.**
- Dados de proventos de provedor não oficial podem ter lacunas ou duplicatas.
- Reinvestimento sem custos e sem imposto superestima o resultado real; dizer na tela.
- Não é conselho tributário.

**Critérios de aceite.** Retorno total coincide com cálculo manual nos casos sintéticos; auditoria
de amostra documentada com divergências listadas.

**Esforço:** M (G se a auditoria contra fonte oficial for exigida).

---

### Item 6 — Favoritos e alertas

**Objetivo.** Permitir acompanhamento rápido de uma lista de ativos e avisos simples.

**Escopo da v1 (100% no navegador).**
- Lista de favoritos no `localStorage`, com variação do dia, preço e mini gráfico (sparkline de
  30 dias).
- Ordenar por variação, nome ou volume.
- Alertas de preço (acima/abaixo de X) e de variação diária (≥ Y%), avaliados **enquanto a aba
  estiver aberta**, com atualização periódica (ex.: a cada 60 s, igual ao cache do servidor).
- Notificação do navegador, com permissão explícita do usuário.
- Exportar e importar a lista em JSON.

**Decisões e armadilhas.**
- Sem backend com contas, não há alerta com a aba fechada. A v1 deve deixar isso explícito ao
  criar o alerta.
- Evitar sobrecarga da fonte: atualização em lote (`/api/quotes?symbols=...`) com limite de
  tickers e intervalo mínimo; reaproveitar o cache do servidor.
- Alertas disparam uma vez por cruzamento e voltam a armar só quando o preço sai da condição
  (evita repetição a cada atualização).
- Os dados vêm com atraso e sem garantia; o alerta não é recomendação nem garantia de execução.

**API.** `GET /api/quotes?symbols=A,B,C` (limite, por exemplo, 30) devolvendo preço, variação e
sparkline. Erros parciais por ticker.

**Validação e testes.**
- Lógica de disparo (cruzamento, rearmar, histerese) testada como função pura em JS com casos
  de tabela ou movida para Python e consumida pelo cliente.
- `localStorage` indisponível (modo privado) → degradar com aviso.
- Entrada inválida na importação (JSON malformado, tickers inválidos) → recusar sem quebrar a
  lista atual.

**Riscos e limitações.** Limites de taxa da fonte; dado atrasado; privacidade (lista só no
navegador; nunca enviar a lista a terceiros).

**Critérios de aceite.** Alerta dispara uma única vez por cruzamento nos testes; importação
inválida não corrompe a lista.

**Esforço:** P/M.

---

## Grupo B — Integração com o motor (qtre)

> Estes itens ligam o painel ao motor F1. Pelo `AGENTS.md`, **qualquer mudança em lógica de
> trading, configuração de estratégia ou cálculo requer aprovação explícita de escopo**. O
> item 8 apenas lê artefatos existentes; o item 7 é o que exige decisão.

### Item 7 — Simulador de estratégia simples

**Objetivo.** Deixar o usuário escolher um ativo e uma regra simples, executar uma simulação com
o motor e ver a curva de NAV com custos, sem escrever código.

**Valor.** É a ponte entre a exploração visual e a metodologia de pesquisa do projeto.

**Aviso de integridade (deve aparecer na tela e no relatório gerado).** A simulação demonstra
mecânica; **não valida desempenho na B3**. Dados de fonte não oficial, sem `available_at`, sem
universo histórico com saídas e sem custos calibrados **não sustentam conclusão de
rentabilidade**. Resultado é ilustrativo.

**Pré-requisitos (bloqueantes).**
1. Aprovação de escopo para configurar estratégias a partir da interface.
2. Definir se o motor aceita a série do painel como entrada. Hoje o motor trabalha com
   snapshots e contratos versionados (`docs/contrato-snapshot-v1.md`/`v2`). A série do Yahoo
   precisaria ser convertida em **snapshot versionado com hash**, com `available_at` e
   `decision_at` definidos, sem atribuir `available_at` retroativo presumido (regra do projeto
   já registrada na sondagem do Yahoo).
3. Calendário de pregões e regras de execução (próxima abertura) já suportados pelo motor.
4. Decidir como tratar proventos (item 5) e custos.

**Escopo da v1 (mínimo viável).**
- Estratégias de catálogo fechado e pequeno: comprar e manter; cruzamento de médias
  (SMA curta × longa); retorno de momentum com janela fixa. Nada de código livre do usuário.
- Parâmetros com limites validados no servidor (períodos, capital inicial, custos).
- Custos explícitos e **obrigatórios**: corretagem, emolumentos, slippage em pontos-base.
  Sem custo zero como padrão; o padrão é um valor documentado e visível.
- Saída: curva de NAV, drawdown, lista de ordens e fills, e comparação com **comprar e manter**
  como baseline, mais custo total pago.
- Janela de teste reservada: o usuário escolhe um período de "ajuste" e a interface bloqueia
  parâmetros novos depois que ele ver o período final (ver controle de seleção abaixo).

**Controle de seleção e múltiplos testes (obrigatório por `AGENTS.md`).**
- Registrar **cada** simulação executada (parâmetros, janela, semente quando houver) em um log
  local append-only. A tela mostra "você já executou N configurações neste ativo".
- Quando N for grande, exibir aviso de seleção: o melhor resultado entre N tentativas está
  inflado. Não calcular nem exibir p-valor "significativo" sem correção explícita; se houver
  estatística, declarar o método de correção e a dependência assumida.
- Relatório inclui: hipótese, baseline, premissas de custo, divisão cronológica, tamanho da
  amostra e incerteza. Sem esses campos a execução é marcada "exploratória".

**Fluxo técnico sugerido.**
1. Cliente envia `POST /api/simulate {symbol, strategy, params, costs, window}`.
2. Servidor valida e constrói o snapshot de entrada (hash do conjunto de dados, fonte, faixa).
3. Chama o motor existente em processo separado com limite de tempo e de memória.
4. Grava manifesto de execução (versão do código, configuração, hash, ambiente).
5. Devolve NAV e eventos; a tela renderiza.

**Premissas obrigatórias do motor.** Ordem antes de fill; execução na abertura seguinte; sem
forward-fill de dados de execução; `NAV_INCOMPLETO` nunca vira retorno zero; `Decimal` na
contabilidade. O painel não pode contornar nenhuma delas.

**Validação e testes.**
- Oráculos manuais: compra única com custo conhecido → quantidade, caixa e NAV exatos.
- Contraexemplo de vazamento: estratégia que usaria o fechamento do próprio dia deve ser
  rejeitada ou ter a ordem executada só no dia seguinte.
- Invariantes contábeis em todo resultado (identidade de caixa + posição = NAV).
- Replay independente do mesmo manifesto reproduz o NAV bit a bit (Decimal).
- Casos gerados limitados para parâmetros extremos (período maior que a série, capital baixo
  demais para 1 lote).

**Riscos.**
- Maior risco do projeto: transformar um brinquedo visual em "prova" de estratégia. Mitigação:
  avisos fixos, baseline obrigatório, log de tentativas, ausência de ranking de "melhores
  estratégias".
- Execução de código arbitrário: manter catálogo fechado, sem `eval`, sem upload de estratégia.
- Carga: limitar simulações simultâneas e tamanho da série.

**Critérios de aceite.**
- Todas as regras da seção 0.3 verificadas por testes citados acima.
- Dupla revisão independente de mudança numérica/causal antes de integrar (exigência do
  `AGENTS.md`).
- Relatório sempre carrega o aviso de limitação.

**Esforço:** G.

---

### Item 8 — Visualizador dos resultados do motor

**Objetivo.** Exibir de forma navegável os artefatos que o motor já gera em `examples/`
(`nav.jsonl`, `orders.jsonl`, `fills.jsonl`, `ledger.jsonl`, `order_states.jsonl`,
`manifest.json`, `audit.json`, `snapshot.json`).

**Valor.** Torna a auditoria legível: o usuário vê o que o motor fez, passo a passo, sem abrir
arquivos JSON Lines.

**Escopo da v1 (somente leitura).**
- Seletor de execução (diretórios de `examples/`, ex.: `f2_cost_sensitivity_v1/cash-base`,
  `cash-high`, `cash-zero`).
- Curva de NAV e, quando houver, comparação entre cenários de custo lado a lado.
- Tabelas paginadas: ordens, estados de ordem, fills, razão (ledger), com filtros por data e
  ativo.
- Painel de auditoria: resultado de `audit.json` (checagens aprovadas/reprovadas).
- Painel de manifesto: versão do dataset, hash, faixa, configuração, fonte/ambiente, sementes
  (ou `null` com motivo).
- **Faixa fixa** no topo: "Dados sintéticos — demonstram mecânica, não desempenho na B3".
- Destacar estados `NAV_INCOMPLETO` e dados ausentes como lacunas visíveis, nunca como zero.

**Dados e API.**
- Endpoint `GET /api/runs` (lista) e `GET /api/runs/<id>/<artefato>` com paginação para JSONL.
- **Segurança:** servir apenas arquivos de uma lista fechada de execuções e artefatos; resolver
  caminho e confirmar que está dentro do diretório permitido (já feito para estáticos em
  `server.py`; reaproveitar o mesmo padrão).
- Não ler nem expor dados privados; apenas conteúdo versionado no repositório.

**Cálculos exibidos.** Somente derivados diretos (por exemplo, drawdown do NAV, custo total
somando fills/ledger). Qualquer métrica ajustada a risco exigiria frequência e taxa livre de
risco explícitas e NAV completo e alinhado; na v1, **não** exibir Sharpe.

**Validação e testes.**
- Teste que lê um artefato real de `examples/` e confere NAV final e soma de custos contra o
  `audit.json`/ledger.
- Arquivo malformado (linha JSONL truncada) → erro claro, não tela em branco.
- Tentativa de path traversal (`../`) → 404.
- Paginação: fronteiras (primeira, última, página vazia).

**Riscos e limitações.** Execuções grandes exigem paginação e streaming; sem isso a página
trava. Tabelas longas precisam de virtualização ou paginação no servidor.

**Critérios de aceite.** Abrir `cash-base`, ver NAV final idêntico ao do artefato; aviso
sintético sempre visível; traversal bloqueado.

**Esforço:** M.

---

## Grupo C — Dados e fundamentos

### Item 9 — Fundamentos para qualquer ticker

**Objetivo.** Substituir a transcrição manual do BPAC11 por fundamentos calculados a partir de
demonstrações financeiras para qualquer empresa listada, com **data de divulgação** registrada.

**Valor.** É o que mais falta ao painel em relação ao que o usuário trouxe dos prints: P/L, ROE,
margens, endividamento, crescimento.

**Alternativas de fonte (decisão pendente).**

| Opção | Prós | Contras |
|---|---|---|
| Dados abertos da CVM (DFP/ITR/FRE) | Oficial, gratuito, com histórico, traz data de entrega | Exige tratar formato, contas e reapresentações; sem cotação |
| Provedor pago/licenciado de fundamentos | Limpo e pronto | Custo, licença, dependência |
| Sites com indicadores prontos | Rápido | Termos de uso, scraping frágil e juridicamente arriscado; não recomendado |

**Recomendação.** Usar dados abertos da CVM como base, com cálculo próprio dos indicadores a
partir das demonstrações. Isso dá rastreabilidade e `available_at` (data de entrega do
documento). Confirmar na página de dados abertos da CVM o layout, a periodicidade e as
atualizações vigentes antes de implementar, porque formato e URLs mudam.

**Escopo da v1.**
- Pipeline offline (script em `tools/`, não no servidor) que baixa os conjuntos, valida e grava
  JSON versionado por empresa e por trimestre, com hash.
- Indicadores calculados com fórmulas documentadas:
  - Valuation: P/L, P/VP, EV/EBITDA, EV/EBIT, P/EBITDA, P/EBIT, P/SR, dividend yield.
  - Endividamento: dívida líquida/PL, dívida líquida/EBITDA, passivos/ativos.
  - Eficiência e rentabilidade: margens bruta, EBITDA, EBIT, líquida; ROE, ROA, ROIC.
  - Crescimento: CAGR de receitas e lucros.
- Mapeamento ticker → CNPJ (necessário porque a CVM indexa por empresa, não por ticker;
  uma empresa pode ter vários tickers e classes de ação). Manter tabela própria versionada.
- Exibição na aba atual, mostrando para **cada indicador**: fórmula, período de referência,
  data de divulgação e se usa LTM (últimos 12 meses) ou ano fiscal.

**Armadilhas técnicas.**
- **Bancos e financeiras** (como o BTG do exemplo) não seguem o plano de contas industrial:
  dívida bruta/líquida, EBITDA e EV/EBITDA **não têm o mesmo significado**. Os prints mostram
  "—" para dívida bruta, o que reflete isso. Usar indicadores próprios para financeiras
  (ROE, índice de eficiência, Basileia, inadimplência) e esconder os que não se aplicam, em vez
  de mostrar números enganosos.
- **Valor de mercado e nº de ações:** exige contagem por classe e units (BPAC11 é unit;
  conferir composição). O print do usuário mostra valor de mercado de R$ 218,4 bi, que não bate
  com preço × nº de papéis (≈ R$ 650 bi) — evidência de que a fonte do print tem uma
  inconsistência de base (provavelmente classes/units). A nova pipeline deve **reconciliar** e
  sinalizar divergências em vez de copiar.
- **Reapresentações:** balanços são reapresentados. Guardar versões e a data de cada uma;
  usar a versão vigente **na data da decisão** em qualquer uso causal.
- **LTM:** soma dos 4 últimos trimestres para fluxos; saldo do último para balanço. Documentar
  e testar a regra.
- **Ajuste por eventos** que mudam o nº de ações (desdobramentos) para LPA e VPA.
- **Moeda e escala:** valores vêm em milhares ou unidades conforme o documento; tratar escala
  explicitamente.

**Uso em backtest (restrição forte).** Só pode alimentar o motor se cada valor tiver
`available_at` ≤ `decision_at`, com a versão correta vigente na data. Para o painel é
informativo; para o motor, exige protocolo próprio.

**Validação e testes.**
- Oráculo manual: demonstração sintética pequena com P/L, ROE, margens e CAGR calculados à mão.
- Reconciliação: soma de contas conferida contra totais do próprio documento.
- Comparação por amostragem de 10 empresas contra números publicados pelas próprias
  companhias.
- Teste de reapresentação: duas versões do mesmo trimestre, consulta "como conhecido em D"
  retorna a versão correta.
- Indicador com denominador zero ou negativo (ex.: P/L com lucro negativo) → "n/d", jamais
  número sem sentido.

**Riscos.** Esforço alto de normalização; risco de números enganosos se contas forem mapeadas
errado; direitos de uso se a fonte não for aberta.

**Critérios de aceite.** 10 empresas de setores diferentes (incluindo 2 bancos) com indicadores
conferidos manualmente; cada número exibe fórmula, período e data de divulgação.

**Esforço:** G.

---

### Item 10 — Screener

**Objetivo.** Filtrar o universo de ativos por critérios quantitativos.

**Depende de:** item 9 (fundamentos para vários tickers) e, para filtros de preço/risco, de uma
base local de séries.

**Escopo da v1.**
- Filtros combináveis por faixa: P/L, P/VP, dividend yield, ROE, margem líquida, dívida
  líquida/EBITDA, valor de mercado, volume médio, retorno em janela, volatilidade.
- Filtro por setor/subsetor.
- Ordenação por coluna, paginação, exportação CSV.
- Salvar filtros como "telas" nomeadas (no navegador).
- Exibir data de referência dos fundamentos de cada linha.

**Decisões técnicas.**
- Precisa de **base local pré-computada** (por exemplo, SQLite da biblioteca padrão
  `sqlite3`), atualizada por script offline. Consultar a fonte em tempo real para centenas de
  tickers não é viável nem respeitoso com a fonte.
- Universo: lista de tickers vigentes. Para qualquer análise histórica, o universo precisa ser
  **datado** (inclusive deslistagens) — o screener atual seria apenas "universo de hoje" e deve
  ser rotulado assim, para não induzir viés de sobrevivência.
- Filtros com dado ausente: exibir "n/d" e **excluir** do filtro por padrão, com contagem de
  excluídos visível (nunca tratar ausente como zero).
- Indicadores não comparáveis entre setores (bancos × indústria) → avisar e permitir restringir
  por setor.

**Riscos e limitações.**
- Viés de sobrevivência e de seleção: listar "as que passaram no filtro" parece recomendação.
  Incluir aviso e não apresentar ranking como sugestão de compra.
- Mineração de filtros: ajustar critérios até "dar resultado" é seleção de dados (ver item 7).
  Não conectar o screener a backtest sem o protocolo de registro de tentativas.

**Validação e testes.**
- Base sintética pequena com resultado de filtro conhecido.
- Combinações (AND), limites inclusivos/exclusivos, valores ausentes.
- Desempenho: filtro sobre alguns milhares de linhas em fração de segundo (SQLite com índices).

**Critérios de aceite.** Resultados reproduzíveis; contagem de excluídos por dado ausente
visível; aviso de universo vigente.

**Esforço:** M.

---

### Item 11 — Notícias e eventos

**Objetivo.** Dar contexto de eventos relevantes (como a notícia exibida no print do
TradingView) próximos ao gráfico.

**Escopo da v1 (conservador).**
- **Fatos corporativos oficiais** como prioridade: fatos relevantes e comunicados ao mercado
  (disponíveis publicamente via CVM/B3), proventos, desdobramentos, datas de balanço.
- Marcadores de eventos no gráfico com link para o documento original.
- Linha do tempo de eventos por ativo.
- Notícias editoriais só se houver fonte com **licença clara**.

**Decisão de fonte (pendente).**

| Opção | Observação |
|---|---|
| Comunicados e fatos relevantes oficiais | Públicos; preferível; exige coleta e ligação ticker↔empresa |
| API de notícias licenciada | Custo e termos; confirmar redistribuição e armazenamento |
| Copiar notícias de portais ou do TradingView | **Não recomendado**: direitos autorais e termos de uso |

**Cuidados.**
- Mostrar apenas título, data, fonte e link; não reproduzir o texto completo sem licença.
- Eventos têm horário de divulgação (antes/durante/depois do pregão) — relevante se um dia
  alimentar análise causal; registrar o timestamp original.
- Análise de sentimento ou classificação automática de notícias é **fora do escopo** e exigiria
  protocolo de validação próprio (risco de vazamento temporal e de rótulos ruidosos).

**Validação e testes.**
- Evento com data duplicada ou fora de ordem → ordenação estável.
- Link inválido → exibir sem quebrar a linha do tempo.
- Evento com data futura (calendário corporativo) diferenciado de evento ocorrido.

**Riscos.** Direitos de conteúdo; manutenção de coletores; volume de dados.

**Critérios de aceite.** Cada evento mostra fonte e link; nenhum texto de terceiros reproduzido
sem licença.

**Esforço:** M.

---

## 12. Decisões transversais em aberto

| # | Decisão | Opções | Recomendação provisória |
|---|---|---|---|
| D1 | Fonte de cotações e proventos | Manter Yahoo; fonte B3 (COTAHIST); provedor licenciado | Manter Yahoo só para o painel informativo; auditar proventos; avaliar fonte oficial antes do item 7 |
| D2 | Fonte de fundamentos | CVM; provedor pago | CVM com cálculo próprio |
| D3 | Contas e persistência no servidor | Só navegador; SQLite local; serviço externo | Só navegador até haver necessidade real |
| D4 | Build do frontend | Continuar sem build; adotar bundler | Continuar sem build enquanto couber |
| D5 | Biblioteca de gráficos | Canvas próprio; biblioteca (ex.: pinada em dev) | Canvas próprio até o item 4; reavaliar se candles/painéis ficarem custosos |
| D6 | Cobertura de benchmarks | Só IBOV; adicionar IFIX, SMLL, CDI | IBOV na v1; CDI exige série própria (BCB) |
| D7 | Publicação (hospedagem) | Só local; publicar | Só local. Hospedar exige revisar termos da fonte e a segurança |
| D8 | Escopo do item 7 | Aprovar ou não alterar lógica | Decisão do responsável pelo projeto, registrada por escrito |

## 13. Dados e fontes a avaliar

- **Cotações históricas oficiais:** arquivo de séries históricas da B3 (COTAHIST). Confirmar
  termos de uso e layout atual no site da B3.
- **Dados abertos da CVM:** demonstrações financeiras (DFP/ITR), formulário de referência (FRE),
  composição de capital, documentos de eventos. Confirmar páginas e formatos vigentes.
- **Banco Central (SGS):** CDI/Selic para taxa livre de risco e benchmark de renda fixa.
- **Eventos corporativos:** proventos, desdobramentos, bonificações; fonte oficial preferida.
- **Calendário de pregões B3:** o repositório já tem módulo `src/qtre/calendar`; avaliar
  reaproveitar para detectar lacunas de pregão no painel.

Cada fonte deve ter, antes de uso: licença/termos verificados, formato documentado, método de
auditoria e responsável pela atualização. Nenhuma fonte é assumida confiável por padrão.

## 14. Qualidade, segurança e operação

### 14.1 Testes
- Pirâmide: unitários de cálculo (oráculos manuais) → API com fetcher falso → navegador
  (Playwright, já disponível no ambiente) para fluxos críticos.
- Casos obrigatórios por item estão listados em cada seção; nenhum teste pode ser enfraquecido
  para passar.
- Rodar `make core-test` sem dependências de desenvolvimento e `make check` após mudanças.

### 14.2 Segurança
- Servidor em `127.0.0.1`; qualquer exposição pública exige revisão (cabeçalhos, limites,
  autenticação).
- Entrada do usuário sempre validada no servidor (ticker, listas, janelas, parâmetros).
- Nenhum `eval`/execução de código do usuário; catálogo fechado de estratégias.
- Respostas montadas com `textContent` no cliente (já adotado) para evitar injeção em HTML.
- Limites de tamanho e taxa por requisição; tempo máximo por simulação.
- Não registrar nem enviar a lista de favoritos ou o histórico do usuário a terceiros.
- User-Agent genérico nas consultas externas; sem dados pessoais.

### 14.3 Desempenho
- Cache por ticker no servidor (hoje 60 s) e em disco para séries históricas longas, com
  invalidação diária.
- Evitar rajada de consultas à fonte (fila com limite e espaçamento).
- Séries longas: amostragem para desenho (ex.: LTTB), sem perder extremos.
- Benchmarks sempre em série, informando hardware, repetições e equivalência de saída.

### 14.4 Acessibilidade e usabilidade
- Contraste mínimo, navegação por teclado nos controles, rótulos para leitores de tela.
- Não depender só de cor para sinal de alta/baixa (acrescentar sinal e seta).
- Formatação numérica pt-BR consistente (vírgula decimal, milhar com ponto).

### 14.5 Reprodutibilidade e auditoria
- Toda resposta analítica carrega: fonte, data/hora da coleta, faixa de datas, hash dos dados,
  versão do código e parâmetros.
- Sementes registradas para componentes estocásticos; `null` com motivo para determinísticos.
- Log local append-only das simulações (item 7) e das consultas relevantes.

## 15. Roadmap sugerido (sem datas)

1. **Fase A — risco e comparação:** itens 3, 1 e 2 (este último condicionado ao aviso de
   retorno de preço × total ou ao item 5).
2. **Fase B — usabilidade:** itens 4 e 6.
3. **Fase C — correção de dados:** item 5, com auditoria de proventos.
4. **Fase D — transparência do motor:** item 8.
5. **Fase E — fundamentos:** item 9, depois item 10.
6. **Fase F — integração e eventos:** item 7 (após decisões D1, D8 e revisão independente) e
   item 11.

Cada fase termina com: testes passando, documentação do item atualizada, limitações
registradas e nota no vault Obsidian do projeto.

## 16. Riscos gerais do pós-MVP

| Risco | Impacto | Mitigação |
|---|---|---|
| Fonte não oficial mudar ou bloquear | Painel inoperante | Camada de fonte substituível; cache em disco; plano B documentado |
| Termos de uso/licença da fonte | Impedir publicação ou uso comercial | Revisão antes de expor o painel; preferir fontes abertas/oficiais |
| Usuário tomar números ilustrativos como recomendação | Dano reputacional e ao usuário | Avisos fixos; sem rankings de "melhores"; baseline e custos sempre visíveis |
| Viés de seleção ao explorar filtros e estratégias | Falsas descobertas | Log de tentativas; avisos; janela final reservada |
| Fundamentos mal mapeados (bancos, units, escala) | Indicadores enganosos | Reconciliação, indicadores específicos por tipo, validação por amostra |
| Escopo crescer sem controle | Atraso e dívida técnica | Itens independentes, critérios de aceite, ordem de entrega |
| Complexidade do frontend sem build | Manutenção difícil | Módulos pequenos; reavaliar D4 se passar de um limite combinado |

## 17. Itens explicitamente fora do escopo

- Negociação ao vivo, integração com corretoras, leitura de credenciais de corretora.
- Recomendações de compra/venda, ranking de "melhores ativos" e carteira "sugerida".
- Previsão de preços por modelos sem protocolo de validação (ver `docs/protocolo-ml-v1.md`).
- Análise de sentimento de notícias na v1.
- Publicação pública do painel sem revisão de termos da fonte e de segurança.

## 18. Referências internas

- `AGENTS.md` — regras de pesquisa, correção, validação e fluxo.
- `docs/especificacao-tecnica.md`, `docs/roadmap-competencias.md` — contexto técnico.
- `docs/sondagem-yfinance-2026-11-04.md` — limites da fonte atual.
- `docs/contrato-snapshot-v1.md`, `docs/contrato-snapshot-v2.md` — contratos de entrada do motor.
- `docs/protocolo-pesquisa-f2-v1.md`, `docs/protocolo-ml-v1.md`,
  `docs/sensibilidade-custos-f2-v1.md` — protocolos e custos usados como base do item 7 e 8.
- `docs/rascunho-obsidian-painel-ativo.md` — registro do MVP do painel.
- `src/qtre/panel/` — implementação atual do painel.
