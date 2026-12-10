# QANTIR — como ficou a identidade visual

## Wordmark e símbolo (fundo escuro)
![Wordmark](logo/qantir-wordmark-dark.svg)

![Símbolo](logo/qantir-symbol-dark.svg)

## Versões para fundo claro
![Wordmark](logo/qantir-wordmark-light.svg)

![Símbolo](logo/qantir-symbol-light.svg)

## Peça social (roadmap)
![Roadmap](social/roadmap-mvp.png)

## Guia completo


**Status:** proposta v0.1 — não usar publicamente antes da busca de anterioridade ([ADR-0008](../adr/0008-rebrand-aion-para-qantir.md)).

Marca: **QANTIR** (inteligência quantitativa), antes AION. Estilo sóbrio, institucional e técnico, apenas inspirado em estética de empresas de software de dados; logo, marca e assets de terceiros não são usados. Planejamento: [planejamento](../planning/QANTIR_PLANEJAMENTO_ESTRATEGICO.md).

## Arquivos
- [tokens.css](tokens.css): cores e tipografia como variáveis CSS (fonte única de verdade).
- [logo/](logo/): `qantir-wordmark-{dark,light}.svg`, `qantir-symbol-{dark,light}.svg`. "dark" = para fundo escuro; "light" = para fundo claro. Wordmark e símbolo são formas vetoriais (sem dependência de fonte).
- [social/roadmap-mvp.html](social/roadmap-mvp.html) e `.png` (1600x900).

## Wordmark e símbolo
- Wordmark QANTIR em caixa alta, traço fino geométrico, tracking largo. O tracking de texto em UI usa `--q-tracking-wordmark` (0.42em).
- Símbolo: monograma Q geométrico (anel + cauda diagonal em acento).
- Área livre mínima: altura da letra Q em todos os lados. Tamanho mínimo: wordmark 96 px de largura; símbolo 16 px.
- Não distorcer, não rotacionar, não aplicar efeitos, gradientes ou sombras; não recolorir fora das variantes.

## Paleta (tokens)
| Token | Hex | Uso | Contraste sobre `--q-bg-0` |
|---|---|---|---|
| `--q-bg-0` | #0A0C0F | fundo base | n/a |
| `--q-bg-1` | #101317 | cartões | n/a |
| `--q-bg-2` | #171B21 | superfície elevada | n/a |
| `--q-line` / `--q-line-strong` | #262C34 / #3A424D | linhas finas, grid (só decorativo: 1.39:1 / 1.93:1, abaixo de 3:1; não usar como borda de componente) | decorativo |
| `--q-text-1` | #E6E9ED | texto primário | 16.08:1 |
| `--q-text-2` | #B4BCC6 | texto secundário | ~10:1 |
| `--q-text-3` | #8B95A1 | legendas | ~6.4:1 |
| `--q-accent` | #5AA9E6 | acento único (estado ativo, links) | 7.70:1 |
| `--q-accent-dim` | #2C5578 | fundo de seleção; texto sobre ele em `--q-text-1` (6.44:1) | 2.50:1 (só fundo, não texto nem borda) |
| `--q-pos` / `--q-warn` / `--q-neg` | #5CC09A / #D9A441 / #E5736B | estados semânticos | AA texto normal |
| `--q-paper`, `--q-ink`, `--q-ink-2`, `--q-accent-on-paper` | #F4F5F7, #0A0C0F, #3A424D, #1F6FB2 | tema claro/impressão | sobre `--q-paper`: ink 17.95:1; ink-2 9.32:1; acento 4.84:1 (5.28:1 sobre branco) |

Contrastes são estimativas por cálculo de luminância relativa (WCAG 2.x), não medição por ferramenta; valide com verificador antes de novos pares de cor. Meta: AA (4.5:1 texto normal, 3:1 texto grande e componentes). Um único acento; semânticas nunca como único indicador (acompanhar de texto, ícone ou marcador).

`--q-rule-decorative` (1px em `--q-line`) é só para divisores e grid. Bordas de componentes interativos (campos, botões, foco) e indicadores precisam de pelo menos 3:1 contra o fundo adjacente: use `--q-text-3` (6.44:1 sobre `--q-bg-0`) ou `--q-accent`, nunca `--q-line`/`--q-line-strong`.

## Tipografia
- Sans: Inter (alternativa IBM Plex Sans), fallback Segoe UI/Arial. Títulos em peso 500 (`--q-weight-medium`), corpo 400 (`--q-weight-regular`).
- Mono: JetBrains Mono (alternativa IBM Plex Mono) para dados, identificadores, rótulos técnicos e números tabulares.
- Rótulos em caixa alta com `--q-tracking-label` (0.14em). Escala: 12/14/16/20/32/56 px (`--q-fs-xs` a `--q-fs-2xl`); a peça social usa só esses tokens.
- As fontes não são embutidas; instale-as ou use o fallback. O PNG atual foi renderizado com os fallbacks do sistema (Inter e JetBrains Mono não estavam instaladas), portanto difere levemente do alvo.

## Grid e layout
Base de 8 px (`--q-space-*`). Grid técnico de 80 px, linhas de 1 px em `--q-line`, bordas finas em vez de sombras. Muito espaço negativo; alinhamento à esquerda; sem gradientes decorativos (apenas vinheta sutil de fundo nas peças sociais).

## Tom de voz
Direto, preciso, sem hipérbole. Frases curtas; afirmar apenas o que tem evidência verificável; declarar limitações. Sem emojis, sem exclamações, sem promessa de retorno financeiro. Termos técnicos em português com o termo em inglês entre parênteses quando necessário.

## Dados e gráficos
- Sempre exibir unidades (%, pontos-base, USD), horizonte, parâmetros, semente e hipóteses junto ao resultado.
- Distinguir visualmente e no rótulo: trajetórias, distribuição terminal, percentis de preço e intervalos de confiança de estimadores. Percentis nunca são chamados de intervalo de confiança.
- Intervalos: indicar nível (ex.: 95%) e método; usar faixa translúcida mais linha tracejada, não só cor.
- Séries com diferenciação por estilo de linha/marcador além da cor; fonte mínima 12 px; eixos rotulados.
- Declarar limitações (dados, modelo, amostra) em nota de rodapé do gráfico.

## Do / Don't
| Fazer | Evitar |
|---|---|
| Fundo escuro, cinzas frios, um acento | Múltiplos acentos, neon, gradientes chamativos |
| Linhas de 1 px, bordas, grid | Sombras pesadas, cantos muito arredondados |
| Wordmark em caixa alta com tracking largo | Wordmark em minúsculas, distorcido ou com efeitos |
| Estado por texto + marcador + cor | Estado só por cor |
| Unidades e intervalos explícitos | Números sem unidade ou horizonte |
| Fallback de fonte declarado | Depender de fonte não instalada sem fallback |
