# Estudo: Gestor Camaleão (07/12/2026)

Simulação com dinheiro fictício; nenhuma ordem real. Script: `camaleao.py`; números: `resultado.json`.

**Pergunta:** trocar o dinheiro entre as estratégias conforme o mercado (alta, baixa ou lateral, pelas médias de 50 e 200 dias da cesta das 10 criptos), com freio de volatilidade, é melhor que a carteira fixa?

**Resposta: não. Reprovado nos critérios escritos antes do teste (C1, C2, C4 e C5 falharam; só C3 passou).**

| 2020-03 a 2026-11 | Total | Pior queda | Sharpe | 2022 | 2023 até o fim |
|---|---|---|---|---|---|
| Camaleão A (tabela fixa) | +307% | −46,9% | 0,84 | **−13,4%** | +42% |
| Camaleão B (aprende com o passado) | +215% | −58,8% | 0,73 | −31,9% | +18% |
| Carteira atual (7 robôs fixos) | +1.259% | −39,9% | 1,33 | −29,3% | +120% |
| Gestor (4 aprovados) | +1.086% | −40,3% | 1,29 | −30,1% | +97% |
| Segurador (só segura) | +1.861% | −84,4% | 0,96 | −68,6% | +115% |

Por quê:
- O regime muda 191 vezes em 6,6 anos (a cada ~13 dias): a média só confirma a baixa depois que boa parte da queda já aconteceu. Nos 30 dias depois de um sinal de "baixa", a cesta subiu em mediana 1,5%.
- Cada troca custa: com custo dobrado o resultado cai de +307% para +244%.
- Protege bem num ano de baixa contínua (2022: −13% contra −30% do Gestor), mas perde as recuperações.
- A carteira atual já é um "camaleão" sem precisar prever nada: sempre tem robôs só comprados e robôs que compram e vendem ao mesmo tempo.

Limitações: as estratégias de base foram escolhidas olhando 2020–2026; custos internos dos robôs já estão nos retornos.
Não ajustar este estudo até passar: cada nova tentativa nos mesmos dados aumenta a chance de achar um vencedor falso.
