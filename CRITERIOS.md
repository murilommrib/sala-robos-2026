# Critérios do teste oficial (fixados em 30/11/2026, dia 32)

Estas regras foram escritas **antes** de ver o resultado do dia 60 e não mudam depois.
Tudo é simulação com dinheiro fictício: nenhuma ordem real é enviada.

Teste oficial: começou com o congelamento em 29/10/2026.
Avaliações: **dia 60 (28/12/2026)** e **dia 90 (27/01/2027)**.
Base da conta: capital da carteira no fechamento de 28/10/2026 (EUR 474,03).

## 1. Carteira aprovada (precisa cumprir todas)

| # | Regra | Situação no dia 32 |
|---|-------|--------------------|
| a | Resultado da carteira desde o congelamento maior que zero | +7,2% ✅ |
| b | Melhor que o Gestor e que o Segurador no mesmo período | Gestor −5,9%, Segurador −25,7% ✅ |
| c | Pior queda (do pico ao fundo) desde o congelamento menor que 10% | −2,0% ✅ |
| d | Lucro continua positivo se tirar o melhor robô | +EUR 10,80 sem o Bitão ✅ (por pouco) |
| e | Sinais perdidos pelos robôs da carteira nos últimos 30 dias = 0 e funcionamento médio ≥ 95% | ⚠️ Candela perdeu o último em 05/11 (sai da janela em 05/12) |
| f | Nenhuma mudança de código nos robôs da carteira depois de 29/10 | ✅ (auditado em 30/11) |

## 2. Corte de robô (vale só nas avaliações, nunca no meio)

- Se no dia 60 um robô da carteira estiver abaixo do **p5 da faixa de 90 dias**, ele sai da carteira.
  Sua parte fica em caixa (não é redistribuída) até o dia 90.
- No dia 32 o **Calmo** está nessa situação (−29,4% contra p5 de −22,5%). Diagnóstico: não é bug.
  É uma cesta só comprada (65% a 100% exposta) num mercado em queda; o Segurador, que só segura,
  caiu ainda mais (−33,8%). Se continuar abaixo do p5 no dia 60, sai.

## 3. Dinheiro real

- Só depois do dia 90, e só se a carteira cumprir **todas** as regras da seção 1 nos dias 60 e 90.
- Começar com um valor pequeno que se aceita perder por inteiro.
- A decisão é do Murilo; estas regras são o mínimo, não uma recomendação de investir.

## 4. Experimentos

Não entram na aprovação. Podem ser corrigidos a qualquer momento (não reiniciam o teste da carteira),
desde que a correção seja de bug e fique registrada no histórico do Git.
