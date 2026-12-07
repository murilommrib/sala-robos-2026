#!/usr/bin/env python3
"""Estudo: Gestor Camaleão (simulação; nenhuma ordem real). Gerado pelo Claude em 07/12/2026.

Ideia: não muda nenhum robô. Decide, a cada dia, QUANTO dinheiro cada estratégia recebe conforme o
tipo de mercado (alta, baixa ou lateral), com um freio de volatilidade na carteira inteira.

Dados: retornos diários líquidos de custo de cada robô, recriados com o mesmo código que roda ao vivo
(estudos/vantagem/*.csv, de 2020-03-21 a 2026-11-07). O mercado (cesta das 10 criptos) é reconstruído
a partir de cesta_return. Toda decisão do dia D usa só dados até D-1.

CRITÉRIOS (escritos ANTES de rodar o teste; não mudam depois):
 C1  2023-01-01 até o fim: resultado maior que o Segurador E maior que o Gestor.
 C2  Período completo: Sharpe maior ou igual ao do Gestor E pior queda menor (em módulo) que a do Gestor.
 C3  Ano de 2022 (mercado em baixa): perde menos que o Gestor.
 C4  Robustez: C1 e C2 valem em pelo menos 2 das 3 combinações de médias (40/150, 50/200, 60/250).
 C5  Custo da camada nova dobrado (0,20% por lado): C1 e C2 continuam valendo.
 C6  (informativo) A versão que aprende com o passado (B, sem olhar o futuro) também cumpre C1 e C2.
 Aprovado para simulação ao vivo a partir de 01/01/2027 se cumprir C1 a C5.

Limitação honesta: as estratégias de base (Tendo, Semanal etc.) foram escolhidas olhando 2020-2026.
Os custos internos de cada robô já estão nos retornos; o custo dobrado só vale para a camada nova.
"""
import csv, math, os, json, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
VANT = os.path.join(os.path.dirname(HERE), "vantagem")
EST = ["tendo", "semanal", "calmo", "extremo", "bitao", "vaivem"]
REFS = ["gestor", "carteira", "segurador"]
FEE = 0.0010

def ler(k):
    with open(os.path.join(VANT, k + ".csv")) as f:
        return {r["date"]: r for r in csv.DictReader(f)}

RAW = {k: ler(k) for k in EST + REFS}
DIAS = sorted(set.intersection(*[set(v) for v in RAW.values()]))
R = {k: [float(RAW[k][d]["strategy_return"]) for d in DIAS] for k in EST + REFS}
CESTA = [float(RAW["gestor"][d]["cesta_return"]) for d in DIAS]

# ---- índice da cesta e regime (usa só até o dia anterior)
idx = [1.0]
for r in CESTA: idx.append(idx[-1] * (1 + r))
idx = idx[1:]          # idx[i] = fechamento do dia i

def regimes(n1, n2):
    out = []
    for i in range(len(DIAS)):
        j = i - 1                      # último dia conhecido
        if j < n2: out.append("lateral"); continue
        p = idx[j]; m1 = sum(idx[j - n1 + 1:j + 1]) / n1; m2 = sum(idx[j - n2 + 1:j + 1]) / n2
        out.append("alta" if p > m1 and p > m2 else "baixa" if p < m1 and p < m2 else "lateral")
    return out

# ---- versão A: tabela fixa, definida por lógica antes do teste
TAB_A = {
    "alta":    {"tendo": .25, "semanal": .25, "calmo": .25, "extremo": .25},
    "baixa":   {"bitao": .35, "vaivem": .35, "extremo": .15},              # 15% em caixa
    "lateral": {"extremo": .30, "calmo": .20},                              # 50% em caixa
}

# ---- versão B: aprende com o passado (no 1º dia de cada mês, para cada regime,
# escolhe as 2 estratégias de melhor Sharpe naquele regime até ali; precisa de 90 dias no regime)
def tabela_B(reg, i):
    tab = {}
    for g in ("alta", "baixa", "lateral"):
        idxs = [t for t in range(i) if reg[t] == g]
        if len(idxs) < 90: tab[g] = {}; continue
        sc = []
        for k in EST:
            xs = [R[k][t] for t in idxs]; m = sum(xs) / len(xs); s = math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs)) or 1e-9
            sc.append((m / s, k))
        top = [k for v, k in sorted(sc, reverse=True)[:2] if v > 0]
        tab[g] = {k: 1 / 2 for k in top}
    return tab

def simular(n1=50, n2=200, versao="A", fee=FEE, alvo_vol=0.35, freio=True):
    reg = regimes(n1, n2)
    cap = {k: 0.0 for k in EST}; caixa = 1.0; eq = []; brutos = []; esc = 1.0; tab = TAB_A
    alvo_ant = None
    for i, d in enumerate(DIAS):
        if versao == "B" and (i == 0 or d[8:10] == "01"): tab = tabela_B(reg, i)
        total = caixa + sum(cap.values()); antes = total
        # freio de volatilidade: revisto às segundas, com os retornos da própria carteira antes do freio
        if freio and dt.date.fromisoformat(d).weekday() == 0 and len(brutos) >= 30:
            w = brutos[-30:]; m = sum(w) / 30; v = math.sqrt(sum((x - m) ** 2 for x in w) / 30) * math.sqrt(365)
            esc = min(1.0, alvo_vol / v) if v > 0 else 1.0
        alvo = {k: tab[reg[i]].get(k, 0.0) * esc for k in EST}
        chave = (reg[i], round(esc, 3), json.dumps(tab[reg[i]], sort_keys=True))
        if chave != alvo_ant or d[8:10] == "01":         # rebalanceia quando muda o regime/freio ou no início do mês
            giro = sum(abs(alvo[k] * total - cap[k]) for k in EST)
            total -= fee * giro
            cap = {k: alvo[k] * total for k in EST}; caixa = total - sum(cap.values()); alvo_ant = chave
        bruto_dia = sum(tab[reg[i]].get(k, 0.0) * R[k][i] for k in EST)
        for k in EST: cap[k] *= 1 + R[k][i]
        total = caixa + sum(cap.values())
        eq.append(total / antes - 1); brutos.append(bruto_dia)
    return eq, reg

def metr(rets, ini="0000", fim="9999"):
    xs = [r for d, r in zip(DIAS, rets) if ini <= d <= fim]
    v = 1.0; pico = 1.0; dd = 0.0
    for r in xs: v *= 1 + r; pico = max(pico, v); dd = min(dd, v / pico - 1)
    m = sum(xs) / len(xs); s = math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))
    return {"total_pct": round((v - 1) * 100, 1), "queda_pct": round(dd * 100, 1),
            "sharpe": round(m / s * math.sqrt(365), 2) if s else 0, "pior_dia_pct": round(min(xs) * 100, 1)}

PER = {"completo": ("0000", "9999"), "2020-2022": ("0000", "2022-12-31"), "2022": ("2022-01-01", "2022-12-31"),
       "2023-fim": ("2023-01-01", "9999"), "2025-fim": ("2025-01-01", "9999")}

def tabela(rets):
    return {p: metr(rets, *v) for p, v in PER.items()}

def criterios(T, REF):
    c1 = T["2023-fim"]["total_pct"] > REF["segurador"]["2023-fim"]["total_pct"] and T["2023-fim"]["total_pct"] > REF["gestor"]["2023-fim"]["total_pct"]
    c2 = T["completo"]["sharpe"] >= REF["gestor"]["completo"]["sharpe"] and T["completo"]["queda_pct"] > REF["gestor"]["completo"]["queda_pct"]
    c3 = T["2022"]["total_pct"] > REF["gestor"]["2022"]["total_pct"]
    return c1, c2, c3

if __name__ == "__main__":
    REF = {k: tabela(R[k]) for k in REFS + EST}
    out = {"periodo_dados": [DIAS[0], DIAS[-1]], "referencias": REF, "variantes": {}}
    for nm, kw in {"A_50_200": {}, "A_40_150": {"n1": 40, "n2": 150}, "A_60_250": {"n1": 60, "n2": 250},
                   "A_50_200_custo2x": {"fee": 2 * FEE}, "A_50_200_sem_freio": {"freio": False},
                   "B_50_200": {"versao": "B"}, "B_50_200_custo2x": {"versao": "B", "fee": 2 * FEE}}.items():
        eq, reg = simular(**kw); T = tabela(eq); c = criterios(T, REF)
        out["variantes"][nm] = {"metricas": T, "C1": c[0], "C2": c[1], "C3": c[2]}
    reg = regimes(50, 200)
    out["dias_por_regime"] = {g: reg.count(g) for g in ("alta", "baixa", "lateral")}
    out["regime_ontem"] = reg[-1]
    V = out["variantes"]
    out["C4"] = sum(V[k]["C1"] and V[k]["C2"] for k in ("A_50_200", "A_40_150", "A_60_250")) >= 2
    out["C5"] = V["A_50_200_custo2x"]["C1"] and V["A_50_200_custo2x"]["C2"]
    out["C6"] = V["B_50_200"]["C1"] and V["B_50_200"]["C2"]
    out["aprovado"] = V["A_50_200"]["C1"] and V["A_50_200"]["C2"] and V["A_50_200"]["C3"] and out["C4"] and out["C5"]
    with open(os.path.join(HERE, "resultado.json"), "w") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: out[k] for k in ("periodo_dados", "dias_por_regime", "regime_ontem", "C4", "C5", "C6", "aprovado")}, ensure_ascii=False))
    for k, v in V.items(): print(k, v["C1"], v["C2"], v["C3"], {p: (m["total_pct"], m["queda_pct"], m["sharpe"]) for p, m in v["metricas"].items()})
    for k in REFS + EST: print("REF", k, {p: (m["total_pct"], m["queda_pct"], m["sharpe"]) for p, m in REF[k].items()})
