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

## 5. Avaliação do dia 60 (28/12/2026)

Dados de 28/12/2026 (último dia fechado: 27/12). Base: EUR 474,04 no fechamento de 28/10.

| # | Regra | Resultado |
|---|-------|-----------|
| a | Carteira desde o congelamento > 0 | EUR 517,70, **+9,2%** ✅ |
| b | Melhor que Gestor e Segurador | Gestor −8,6%, Segurador −34,9% ✅ |
| c | Pior queda desde o congelamento < 10% | −7,5% (pico EUR 558,94 em 05/12) ✅ |
| d | Lucro positivo sem o melhor robô | +EUR 5,97 sem o Bitão ✅ (por pouco) |
| e | Sem sinais perdidos em 30 dias e funcionamento ≥ 95% | último perdido em 05/11; 100% nas últimas 24 h ✅ |
| f | Sem mudança de código nos robôs da carteira | só entraram experimentos (05/11, 22/12) ✅ |

**Carteira: aprovada no dia 60.** Falta o dia 90 (27/01/2027).

Corte (seção 2): o **Calmo** estava em −30,6%, abaixo do p5 de 90 dias (−22,5%) → **sai da carteira**.
Implementação (sala.py, `CORTES`): a partir de 29/12 a posição dele é zerada e ele fica em caixa
(EUR ~45). A parte dele continua na conta da carteira e não é redistribuída. O Gestor continua usando
a regra do Calmo (calculada à parte) para não mudar a régua de comparação.
Esta é a única mudança de código num robô da carteira, e foi pedida pelas regras acima.

Correção de experimentos (seção 4): o Caçador e o Squeeze mostravam centenas de "sinais perdidos"
falsos porque o registro das velas vistas era apagado depois de 15 dias (experimentos.py).
Corrigido e histórico refeito em 28/12 (reparo_dias.py). Não afeta a carteira.
