---
tipo: projeto/feature
projeto: QTRE
status: rascunho (vault inacessível na sessão cloud)
data: 2026-12-09
---
# Painel interativo de ativo (BPAC11 e qualquer ticker B3)

**Objetivo:** frontend local onde o usuário pesquisa um ticker e vê cotação, retornos,
gráfico interativo, sinal técnico e indicadores fundamentalistas. Informativo; **não** altera
lógica financeira nem alimenta o motor/backtest. Sem hipótese estatística a testar.

**Implementação:** `src/qtre/panel/` — `market.py` (busca e análise), `server.py`
(http.server stdlib, 127.0.0.1), `static/` (HTML/CSS/JS puro), `data/BPAC11.json`
(fundamentos transcritos dos prints do usuário). `make panel` sobe o servidor.
Testes: `tests/test_panel_market.py`.

**Metodologia:** histórico diário via endpoint público não oficial do Yahoo (fechamentos sem
ajuste de proventos; linhas sem fechamento descartadas, sem forward-fill). Retornos =
último fechamento / fechamento em ou antes da data-alvo − 1; None se a série não cobre
a janela. Sinal técnico = heurística própria (votos ±1: preço vs SMA20/50/200, SMA50 vs
SMA200, RSI14 de Wilder vs 50), não replica o TradingView.

**Testes executados:** `make core-test` → 147 testes OK (6 novos). Verificação manual no
navegador (Playwright) com PETR4, BPAC11 e ticker inexistente; sem erros de JS.
`make check` (ruff/pytest) **não** foi executado (.venv ausente).

**Limitações:** fonte não oficial e instável, sem `available_at`; sem direitos de uso
verificados; fundamentos só para tickers com JSON local, sem data de captura/divulgação;
valor de mercado do BPAC11 nos prints (R$ 218,4 bi) inconsistente com preço × nº de papéis;
sinal técnico heurístico (BPAC11 ficou "Neutro" no limite, TradingView mostrou "Viés de baixa").

**Próximos passos:** fonte de fundamentos licenciada/versionada com data de divulgação;
cadastrar mais tickers; avaliar cache em disco; revisar termos de uso da fonte.

Links: [[QTRE]] · [[sondagem-yfinance-2026-11-04]]
