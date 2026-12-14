#!/usr/bin/env python3
"""Teste da estratégia do vídeo "Abertura de Nova York: estratégia para lucrar todo dia"
(Reels de @guilhermecardosox, enviado pelo Murilo em 14/12/2026), com custos e sem olhar o futuro.
Regras, como aparecem no vídeo:
 1. Marca a máxima e a mínima do DIA ANTERIOR (são os alvos).
 2. Marca a máxima e a mínima da vela de 15 min que abre às 9:30 de Nova York (9:30-9:45).
 3. Cenário 1: o preço rompe a máxima da caixa -> espera o RECUO até a máxima, que "retesta e rejeita"
    (vela de 5 min que toca a máxima e fecha acima) -> compra no fechamento dela.
    Cenário 2: o espelho, rompendo a mínima -> vende.
 4. Stop abaixo do gatilho (mínima da vela do reteste); alvo = máxima do dia anterior (na venda, a mínima).
Escolhas que o vídeo não deixa claras viraram variações, todas reportadas (nenhuma é escolhida pelo resultado):
 - dia anterior: o dia inteiro anterior (calendário de NY) ou só o pregão 9:30-16:00;
 - invalidação: fechar de volta dentro da caixa cancela o dia ("estrito") ou só fechar do outro lado ("solto");
 - stop: mínima/máxima da vela do reteste ("vela") ou o outro lado da caixa ("caixa");
 - filtro de retorno mínimo: nenhum ou pelo menos 2x o risco;
 - saída se nada acontecer: 12h ou 16h de NY. Uma operação por dia; se stop e alvo caem na mesma vela, conta o stop.
Simulação com dados públicos; nenhuma ordem real. Gerado pelo Claude."""
import json, math, itertools, datetime as dt
from orb_fvg import yahoo_5m, binance_5m, por_dia

def dia_anterior(D, d0, so_pregao):
    ant = [d for d in D if d < d0 and d.weekday() < 5]
    if not ant: return None
    bs = D[max(ant)]
    if so_pregao: bs = [b for b in bs if (9, 30) <= (b[0].hour, b[0].minute) and b[0].hour < 16]
    if len(bs) < 12: return None
    return max(b[2] for b in bs), min(b[3] for b in bs)

def sessao(bs, pdh, pdl, cfg, custo):
    _, inval, stop_mod, rr_min, fim_h = cfg
    abre = [b for b in bs if (b[0].hour, b[0].minute) in ((9, 30), (9, 35), (9, 40))]
    if len(abre) < 3: return None
    hi, lo = max(b[2] for b in abre), min(b[3] for b in abre)
    resto = [b for b in bs if (b[0].hour, b[0].minute) >= (9, 45) and b[0].hour < fim_h]
    lado = 0
    for i, b in enumerate(resto):
        if lado == 0:
            if b[4] > hi: lado = 1
            elif b[4] < lo: lado = -1
            continue
        nivel = hi if lado == 1 else lo
        if inval == "estrito" and (b[4] - nivel) * lado < 0: return None
        if inval == "solto" and (b[4] - (lo if lado == 1 else hi)) * lado < 0: return None
        tocou = b[3] <= hi if lado == 1 else b[2] >= lo
        rejeita = (b[4] - nivel) * lado > 0
        if not (tocou and rejeita): continue
        e = b[4]
        sp = (b[3] if lado == 1 else b[2]) if stop_mod == "vela" else (lo if lado == 1 else hi)
        tp = pdh if lado == 1 else pdl
        risco, ganho = (e - sp) * lado, (tp - e) * lado
        if risco <= 0 or ganho <= 0 or ganho < rr_min * risco: return None
        x = None
        for k in range(i + 1, len(resto)):
            h, l = resto[k][2], resto[k][3]
            if (l <= sp) if lado == 1 else (h >= sp): x = sp; break
            if (h >= tp) if lado == 1 else (l <= tp): x = tp; break
        if x is None: x = resto[-1][4]
        bruto = lado * (x - e) / risco
        return {"dia": str(b[0].date()), "lado": lado, "R_bruto": bruto, "R": bruto - 2 * custo * e / risco,
                "pct": lado * (x / e - 1) - 2 * custo, "rr_plano": ganho / risco}
    return None

def resumo(ts):
    n = len(ts)
    if not n: return {"operacoes": 0}
    rs = [t["R"] for t in ts]; m = sum(rs) / n
    sd = math.sqrt(sum((r - m) ** 2 for r in rs) / (n - 1)) if n > 1 else 0
    eq = 1.0; anos = {}
    for t in ts:
        eq *= 1 + t["pct"]; anos.setdefault(t["dia"][:4], []).append(t["R"])
    return {"operacoes": n, "acerto_pct": round(100 * sum(1 for t in ts if t["R"] > 0) / n, 1),
            "R_medio_bruto": round(sum(t["R_bruto"] for t in ts) / n, 3), "R_medio": round(m, 3),
            "t_stat": round(m / (sd / math.sqrt(n)), 2) if sd else None,
            "rr_planejado_medio": round(sum(t["rr_plano"] for t in ts) / n, 2),
            "total_pct_risco_1x": round(100 * (eq - 1), 1),
            "R_medio_por_ano": {a: [len(v), round(sum(v) / len(v), 3)] for a, v in sorted(anos.items())}}

def testar(bars, custo):
    D = por_dia(bars); res = {}
    for cfg in itertools.product(("dia_inteiro", "pregao"), ("estrito", "solto"), ("vela", "caixa"), (0, 2), (12, 16)):
        ts = []
        for d0 in sorted(D):
            if d0.weekday() >= 5: continue
            pd = dia_anterior(D, d0, cfg[0] == "pregao")
            if not pd: continue
            t = sessao(D[d0], pd[0], pd[1], cfg, custo)
            if t: ts.append(t)
        res["ant=%s inval=%s stop=%s rr_min=%d ate=%dh" % cfg] = resumo(ts)
    return {"dias": len(D), "inicio": str(min(D)), "fim": str(max(D)), "custo_por_lado_pct": 100 * custo, "configs": res}

if __name__ == "__main__":
    out = {"gerado": dt.datetime.now(dt.timezone.utc).isoformat(), "obs": "R = resultado em múltiplos do risco, já com custo; t_stat acima de 2 seria o mínimo para levar a sério"}
    for tk in ("SPY", "QQQ", "ES=F", "NQ=F"):
        try: out[tk] = testar(yahoo_5m(tk), 0.0002)
        except Exception as e: out[tk] = {"erro": repr(e)}
    ini, fim = dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc), dt.datetime.now(dt.timezone.utc)
    for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
        try: out[s] = testar(binance_5m(s, ini, fim), 0.0005)
        except Exception as e: out[s] = {"erro": repr(e)}
    json.dump(out, open("estudos/resultado_abertura_alvo_dia.json", "w"), ensure_ascii=False, indent=1)
    for k, v in out.items():
        if isinstance(v, dict) and "configs" in v:
            pos = sum(1 for c in v["configs"].values() if (c.get("R_medio") or 0) > 0)
            print(k, v["inicio"], v["fim"], "configs com lucro:", pos, "de", len(v["configs"]))
