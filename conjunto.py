#!/usr/bin/env python3
"""Robô "Conjunto" (experimento, simulação, dinheiro fictício). NENHUMA ORDEM REAL.

Por que existe: a análise de 22/12/2026 mostrou que nenhum robô da sala tem ganho além do
mercado que se distinga de sorte; Vaivém e Calmo são, na prática, a cesta vendida e comprada.
Este experimento testa a versão "de livro" do efeito mais documentado em cripto, com as regras
fixadas ANTES de qualquer teste (nada aqui foi otimizado):

  - Moedas: as 10 da cesta (as mesmas do Segurador). Fechamento diário às 00:00 UTC,
    tirado das velas de 1h que os experimentos já guardam.
  - Sinal de cada moeda: média do sinal (+1/-1) do retorno em 7, 14, 28 e 56 dias, entre -1 e +1.
    Momentum de série temporal (Moskowitz, Ooi e Pedersen, 2012); em cripto, Liu e Tsyvinski
    (2021) acharam momentum forte de 1 a 4 semanas. Várias janelas em vez de uma só para não
    depender de um parâmetro escolhido.
  - Tamanho: sinal x (40% / volatilidade anual de 30 dias da moeda) / 10. Soma dos pesos
    absolutos limitada a 1 (sem alavancagem). Vale tanto comprado quanto vendido.
  - Decide com o fechamento da véspera e rebalanceia todo dia.
  - Custos como os robôs diários da sala: 0,10% por lado sobre o giro e 0,03%/dia de
    financiamento (comprado paga, vendido recebe).
  - Começa em 22/12/2026 com EUR 100 fictícios. Fora da carteira e da aprovação.

A régua de sucesso não é "ganhar dinheiro": é ganhar ALÉM da cesta (alfa com t > 2), medido por
estudos/avaliar.py. Gerado pelo Claude."""
import os, sys, time, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)

RID = "conjunto"
INICIO = "2026-12-22"
MOEDAS = ["BTC", "ETH", "BNB", "XRP", "ADA", "LINK", "LTC", "DOGE", "SOL", "TRX"]
JANELAS = (7, 14, 28, 56)
VOL_ALVO, VOL_N = 0.40, 30
FEE, FUNDING_DAY = 0.0010, 0.0003


def fechamentos(velas):
    """{moeda: {dia: fechamento}} só com dias completos (vela das 23:00 UTC presente)."""
    out = {}
    for c in MOEDAS:
        d = {}
        for r in velas.get(c) or []:
            t = dt.datetime.utcfromtimestamp(r[0])
            if t.hour == 23:
                d[t.strftime("%Y-%m-%d")] = r[4]
        out[c] = d
    return out


def _antes(dia, n):
    return (dt.date.fromisoformat(dia) - dt.timedelta(days=n)).isoformat()


def pesos(F, ref):
    """Pesos para o dia seguinte a `ref`, usando só fechamentos até `ref`."""
    w = {}
    for c in MOEDAS:
        d = F.get(c) or {}
        hist = [_antes(ref, k) for k in range(VOL_N, -1, -1)]
        if ref not in d or not all(h in d for h in hist) or not all(_antes(ref, L) in d for L in JANELAS):
            continue
        s = sum((1 if d[ref] > d[_antes(ref, L)] else -1) for L in JANELAS) / len(JANELAS)
        r = [d[hist[k]] / d[hist[k - 1]] - 1 for k in range(1, len(hist))]
        m = sum(r) / len(r)
        vol = (sum((x - m) ** 2 for x in r) / (len(r) - 1)) ** 0.5 * 365 ** 0.5
        if vol > 0 and s:
            w[c] = s * min(3.0, VOL_ALVO / vol) / len(MOEDAS)
    bruto = sum(abs(x) for x in w.values())
    if bruto > 1:
        w = {c: x / bruto for c, x in w.items()}
    return w


def simular(F, inicio, ate):
    """Curva {dia: patrimônio} de inicio até `ate` (último dia fechado) e pesos finais."""
    base = _antes(inicio, 1)
    curva, eq, atual = {base: 1.0}, 1.0, {}
    d = dt.date.fromisoformat(inicio)
    w = {}
    while d.isoformat() <= ate:
        dia = d.isoformat(); ant = _antes(dia, 1)
        w = pesos(F, ant)
        giro = sum(abs(w.get(c, 0) - atual.get(c, 0)) for c in set(w) | set(atual))
        r_dia = {c: F[c][dia] / F[c][ant] - 1 for c in w if dia in F[c] and ant in F[c]}
        ret = sum(x * r_dia.get(c, 0.0) for c, x in w.items()) - FEE * giro - FUNDING_DAY * sum(w.values())
        eq *= 1 + ret
        curva[dia] = eq
        R = sum(x * r_dia.get(c, 0.0) for c, x in w.items())
        atual = {c: x * (1 + r_dia.get(c, 0.0)) / (1 + R) for c, x in w.items()} if 1 + R > 0 else dict(w)
        d += dt.timedelta(days=1)
    return curva, w


def rodar(st, agora, velas):
    F = fechamentos(velas)
    ultimo = (dt.datetime.utcfromtimestamp(agora).date() - dt.timedelta(days=1)).isoformat()
    ate = min(ultimo, min((max(v) for v in F.values() if v), default=_antes(INICIO, 1)))
    curva, _ = simular(F, INICIO, ate)
    w_hoje = pesos(F, ate)                     # posição que vale para o dia corrente
    eqv = curva[max(curva)]
    pos = {c: {"lado": 1 if x > 0 else -1, "e": F[c][ate], "tam": abs(x) * eqv, "peso": round(x, 4)}
           for c, x in w_hoje.items()}
    of = {"dias": curva, "pos": pos, "ordens": {}, "trades": [], "perdidos": [], "pesos_ate": ate}
    st["robos"][RID] = {"oficial": of, "ideal": of}


def resumo(st):
    of = (st["robos"].get(RID) or {}).get("oficial") or {}
    pos = of.get("pos") or {}
    return {"moeda": "10 moedas da cesta",
            "comprado_pct": round(100 * sum(p["peso"] for p in pos.values() if p["peso"] > 0), 1),
            "vendido_pct": round(100 * sum(-p["peso"] for p in pos.values() if p["peso"] < 0), 1),
            "posicoes": [{"moeda": c, "lado": "comprado" if p["lado"] > 0 else "vendido", "peso_pct": round(100 * abs(p["peso"]), 1),
                          "entrada": p["e"], "resultado_pct": None} for c, p in sorted(pos.items())]}


if __name__ == "__main__":
    import experimentos as EX
    st = {"robos": {}}
    rodar(st, time.time(), EX.velas(time.time()))
    of = st["robos"][RID]["oficial"]
    print(list(of["dias"].items())[-3:], resumo(st))
