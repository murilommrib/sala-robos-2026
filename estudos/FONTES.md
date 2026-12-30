# Estudo contínuo: fontes e lições

Este arquivo guarda o que foi aprendido e de onde veio. O Claude não guarda conhecimento de uma
conversa para a outra: o que vale está escrito aqui e no histórico do Git. Simulação, dinheiro
fictício, nenhuma ordem real.

Cada fonte foi conferida na página oficial (SSRN, NBER, RePEc) antes de entrar aqui. Fontes
sem autor identificável, vídeos ou "estratégias que rendem X% ao mês" não entram como base.

## Fontes conferidas (22/12/2026)

| Fonte | O que diz | Como usamos |
|---|---|---|
| Bailey e López de Prado (2014), "The Deflated Sharpe Ratio", *Journal of Portfolio Management* 40(5). [SSRN](https://papers.ssrn.com/abstract=2460551) | Quanto mais estratégias se testa, mais alguma parece boa por acaso; o Sharpe precisa ser corrigido pelo número de testes e por retornos não normais. | `estudos/avaliar.py` calcula o Sharpe deflacionado de cada robô. |
| Bailey, Borwein, López de Prado e Zhu, "The Probability of Backtest Overfitting". [SSRN](https://papers.ssrn.com/abstract=2326253) | O melhor resultado num teste histórico tende a decepcionar fora da amostra. | Regras de robô novo são fixadas antes do teste; nada é otimizado com dados ao vivo. |
| Moskowitz, Ooi e Pedersen (2012), "Time Series Momentum", *Journal of Financial Economics* 104(2). [RePEc](https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:228-250) | O retorno passado de um ativo tende a continuar por um tempo, em muitos mercados; as posições são dimensionadas pela volatilidade. | Base do experimento Conjunto. |
| Liu e Tsyvinski (2021), "Risks and Returns of Cryptocurrency", *Review of Financial Studies* 34(6). [RePEc](https://ideas.repec.org/a/oup/rfinst/v34y2021i6p2689-2727..html) | Cripto quase não reage aos fatores de ações e da economia; reage a fatores próprios, principalmente momentum de série temporal e atenção dos investidores. | Base do experimento Conjunto; a atenção dos investidores ainda não foi testada (falta fonte de dados). |
| Barber, Lee, Liu, Odean e Zhang (2020), "Learning, Fast or Slow", *Review of Asset Pricing Studies* 10(1). [RePEc](https://ideas.repec.org/a/oup/rasset/v10y2020i1p61-93..html) | Entre os day traders de Taiwan, o resultado agregado é negativo e cerca de 97% tendem a perder dinheiro. | Expectativa realista: vantagem real é rara e pequena. |

## Fontes conferidas (30/12/2026)

| Fonte | O que diz | Como usamos |
|---|---|---|
| Schmeling, Schrimpf e Todorov (2023), "Crypto carry", BIS Working Paper 1087. [BIS](https://www.bis.org/publ/work1087.htm) | A diferença entre futuro e à vista de BTC e ETH ficou, em média, acima de 10% ao ano, chegando a cerca de 60%; vem da procura de pequenos investidores por alavancagem. Tem risco de margem e liquidação nas quedas, e carry alto antecede quedas fortes. | Base do experimento Carry (`carry.py`). |
| Liu, Tsyvinski e Wu (2022), "Common Risk Factors in Cryptocurrency", *Journal of Finance* 77(2). [RePEc](https://econpapers.repec.org/RePEc:bla:jfinan:v:77:y:2022:i:2:p:1133-1177) | Três fatores (mercado, tamanho e momentum) explicam os retornos das criptos. | Candidato a experimento: momentum entre moedas, neutro na direção. |
| Kim, Tse e Wald (2016), "Time series momentum and volatility scaling", *Journal of Financial Markets* 30. [RePEc](https://ideas.repec.org/a/eee/finmar/v30y2016icp103-124.html) | Boa parte do alfa do momentum de série temporal vem do ajuste pela volatilidade. | Candidato a experimento: Conjunto sem o ajuste pela volatilidade. |

## Lições (com a data em que foram vistas nos dados)

1. **22/12/2026: direção não é previsão.** Desde 29/10, o Vaivém tem correlação de −0,99 com a cesta e o Calmo, de +0,99. Os dois são, na prática, a cesta vendida e comprada. O ganho do Vaivém e do Bitão veio da queda do mercado.
2. **22/12/2026: nenhum alfa se distingue de sorte.** Nenhum robô tem alfa com t > 2 contra a cesta, e nenhum tem Sharpe deflacionado acima de 95%.
3. **Acerto alto não basta.** O Candela acerta 63% das operações, mas perde mais quando erra (−2,15% contra +1,65%) e precisa de 57% para empatar. A folga de +7 pontos fica dentro da margem de erro com 65 operações.
4. **Momentum já existia na sala.** O Vaivém, o Tendo, o Semanal e o Bitão já são momentum de uma janela só (média de 50 dias). O Conjunto testa a versão da literatura: 4 janelas e tamanho pela volatilidade.

5. **30/12/2026: o Repórter nunca operou.** Zero operações em 62 dias. No ataque dos EUA a Cuba (28/12, por volta das 7h UTC), a cesta caiu 0,98% na vela das 7h (cerca de 2,1 desvios de uma hora normal) e não continuou caindo; o leitor de notícias, que só procura assuntos de cripto, escreveu "nenhuma notícia forte" às 7h53, 8h53, 9h53 e 10h53. Uma hora de queda desse tamanho acontece perto de uma vez por dia, então não dá para dizer que a causa foi o ataque.
6. **30/12/2026: por que faltava o financiamento.** A Binance Futures responde HTTP 451 (bloqueio por região) aos servidores do GitHub; a Kraken Futures responde. O Carry usa a Kraken. O custo dos robôs da carteira continua com o valor-padrão até o dia 90 (regra f).

## Regras de trabalho

- Robô novo entra como experimento, com regras escritas antes de qualquer teste e com a régua "alfa contra a cesta com t > 2, confirmado nos dados novos".
- Teste histórico curto serve só para conferir o código, nunca para escolher parâmetros.
- O código dos robôs da carteira não muda antes da avaliação (CRITERIOS.md, regra f).
- Toda semana, `python3 -I estudos/avaliar.py trader/sala/dados.json > estudos/avaliacao/AAAA-MM-DD.md`.

## A estudar (ainda não verificado)

- Carry de financiamento: virou o experimento Carry (31/12/2026). Falta medir a basis e o risco de liquidação.
- Atenção dos investidores (buscas e redes sociais) como sinal: não há fonte de dados gratuita estável ainda.
