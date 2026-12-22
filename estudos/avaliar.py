#!/usr/bin/env python3
"""Avaliação honesta dos robôs: o ganho é habilidade ou só direção do mercado? Só lê; não muda nada.

Uso: python3 estudos/avaliar.py [trader/sala/dados.json] > estudos/avaliacao/AAAA-MM-DD.md

Para cada robô, desde o congelamento (29/10/2026) ou desde o início do robô:
  - beta e correlação contra a cesta (retorno diário do Segurador, que só segura as 10 criptos);
  - alfa por dia (o que sobra depois de tirar a cesta) e o t do alfa. Regra da sala: só é
    "vantagem" com t > 2 E confirmada nos dados novos; abaixo disso não se distingue de sorte;
  - Sharpe anual, dias positivos e, para quem faz operações, acerto contra o acerto de equilíbrio
    (o mínimo para empatar dado o tamanho médio de ganhos e perdas), com intervalo de 95%;
  - Sharpe deflacionado (Bailey e López de Prado, 2014): probabilidade de o Sharpe ser real
    depois de descontar que N estratégias foram testadas e que os retornos não são normais.
Gerado pelo Claude. Simulação, dinheiro fictício, nenhuma ordem real."""
import json, math, sys, statistics as S, datetime as dt
from statistics import NormalDist

N = NormalDist()
GAMMA = 0.5772156649


def _momentos(x):
    m, s = S.mean(x), S.pstdev(x)
    if s == 0:
        return 0.0, 3.0
    sk = sum(((v - m) / s) ** 3 for v in x) / len(x)
    ku = sum(((v - m) / s) ** 4 for v in x) / len(x)
    return sk, ku


def psr(x, sr_ref):
    """Probabilistic Sharpe Ratio: P(Sharpe verdadeiro > sr_ref), Sharpe diário."""
    if len(x) < 10 or S.stdev(x) == 0:
        return None
    sr = S.mean(x) / S.stdev(x)
    sk, ku = _momentos(x)
    den = 1 - sk * sr + (ku - 1) / 4 * sr ** 2
    if den <= 0:
        return None
    return N.cdf((sr - sr_ref) * math.sqrt(len(x) - 1) / math.sqrt(den))


def sr_esperado_max(var_sr, n):
    """Maior Sharpe esperado por SORTE entre n estratégias sem vantagem nenhuma."""
    if n < 2 or var_sr <= 0:
        return 0.0
    return math.sqrt(var_sr) * ((1 - GAMMA) * N.inv_cdf(1 - 1 / n) + GAMMA * N.inv_cdf(1 - 1 / (n * math.e)))


def regressao(x, y):
    mx, my = S.mean(x), S.mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx if sxx else 0.0
    a = my - b * mx
    res = [c - (a + b * v) for v, c in zip(x, y)]
    se = S.stdev(res) / math.sqrt(len(res)) if len(res) > 2 and S.stdev(res) > 0 else float("inf")
    corr = S.correlation(x, y) if S.stdev(x) > 0 and S.stdev(y) > 0 else 0.0
    return b, corr, a, a / se if se not in (0, float("inf")) else 0.0


def main(caminho):
    d = json.load(open(caminho))
    ini = d["congelado"][:10]
    R = {r["id"]: r for r in d["robos"]}
    cesta = {h["dia"]: h["ret_pct"] / 100 for h in R["segurador"]["historico"]}
    linhas, srs = [], []
    for r in d["robos"]:
        h = [x for x in r["historico"] if x["dia"] >= ini and x["dia"] in cesta]
        if r["id"] == "segurador" or len(h) < 10:
            continue
        y = [x["ret_pct"] / 100 for x in h]
        x = [cesta[v["dia"]] for v in h]
        if S.stdev(y) == 0:
            continue
        b, corr, a, t = regressao(x, y)
        sr_d = S.mean(y) / S.stdev(y)
        srs.append(sr_d)
        ativos = [v for v in y if v != 0]
        ops = [o[1] for v in h for o in v.get("ops_lista", [])]
        acerto = None
        if len(ops) >= 10:
            w = [o for o in ops if o > 0]; l = [-o for o in ops if o <= 0]
            p = len(w) / len(ops)
            gm, pm = (S.mean(w) if w else 0), (S.mean(l) if l else 0)
            eq = pm / (gm + pm) if gm + pm else None
            ic = 1.96 * math.sqrt(p * (1 - p) / len(ops))
            acerto = (len(ops), p, ic, eq)
        linhas.append(dict(id=r["id"], nome=r["nome"], tipo=r["tipo"], n=len(y), beta=b, corr=corr, alfa=a, t=t,
                           sr=sr_d * math.sqrt(365), pos=(sum(v > 0 for v in ativos) / len(ativos)) if ativos else None,
                           acerto=acerto, y=y, desde=h[0]["dia"]))
    var_sr = S.variance(srs) if len(srs) > 1 else 0.0
    n_test = len(srs) + 1
    sr0 = sr_esperado_max(var_sr, n_test)

    out = []
    out.append("# Avaliação dos robôs — dados até %s" % d["ultimo_dia"])
    out.append("")
    out.append("Simulação com dinheiro fictício. Nenhuma ordem real. Gerado por `estudos/avaliar.py`.")
    out.append("Período: desde %s (congelamento) ou desde o início do robô. Régua: a cesta (Segurador)." % ini)
    out.append("")
    out.append("| Robô | Tipo | Dias | Correlação com a cesta | Beta | Alfa/dia | t do alfa | Sharpe anual | Sharpe deflacionado | Dias positivos |")
    out.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for L in linhas:
        dsr = psr(L["y"], sr0)
        out.append("| %s | %s | %d | %+.2f | %+.2f | %+.3f%% | %+.2f | %+.2f | %s | %s |" % (
            L["nome"], L["tipo"], L["n"], L["corr"], L["beta"], 100 * L["alfa"], L["t"], L["sr"],
            "—" if dsr is None else "%.0f%%" % (100 * dsr), "—" if L["pos"] is None else "%.0f%%" % (100 * L["pos"])))
    out.append("")
    out.append("Sharpe deflacionado = probabilidade de o Sharpe ser real depois de descontar que %d estratégias foram testadas "
               "(o melhor Sharpe esperado só por sorte é %.2f ao ano). Acima de 95%% seria evidência forte." % (n_test, sr0 * math.sqrt(365)))
    out.append("")
    ac = [L for L in linhas if L["acerto"]]
    if ac:
        out.append("## Acerto das operações")
        out.append("")
        out.append("| Robô | Operações | Acerto (IC 95%) | Acerto de equilíbrio | Folga |")
        out.append("|---|---:|---|---:|---:|")
        for L in ac:
            n, p, ic, eq = L["acerto"]
            out.append("| %s | %d | %.0f%% (%.0f%% a %.0f%%) | %s | %s |" % (L["nome"], n, 100 * p, 100 * max(0, p - ic), 100 * min(1, p + ic),
                       "—" if eq is None else "%.0f%%" % (100 * eq), "—" if eq is None else "%+.0f pontos" % (100 * (p - eq))))
        out.append("")
        out.append("Se o acerto de equilíbrio está dentro do intervalo de 95%, a folga ainda não se distingue de zero.")
        out.append("")
    out.append("## Leitura automática")
    out.append("")
    for L in linhas:
        if abs(L["corr"]) >= 0.8:
            out.append("- **%s**: anda %s com a cesta (correlação %+.2f). O resultado é principalmente direção do mercado, não previsão." % (
                L["nome"], "junto" if L["corr"] > 0 else "ao contrário", L["corr"]))
        if L["t"] > 2:
            out.append("- **%s**: alfa com t = %.2f. Candidato a vantagem real; precisa se repetir nos próximos dados." % (L["nome"], L["t"]))
    if not any(L["t"] > 2 for L in linhas):
        out.append("- Nenhum robô tem alfa com t acima de 2: nenhum ganho além da cesta se distingue de sorte.")
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "trader/sala/dados.json")
