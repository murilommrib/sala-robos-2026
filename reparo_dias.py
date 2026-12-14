#!/usr/bin/env python3
"""Reparo único, só roda se existir o arquivo reparo_dias.pedido (depois ele mesmo o apaga).

14/12/2026: refaz o histórico diário do experimento Abertura NY a partir das operações guardadas
("fechados", ver abertura_ny.py). Antes dessa correção, as velas do Yahoo mudavam 1 tick a cada
download e algumas operações apareciam ou sumiam; o placar gravou alguns dias sem elas.
Não mexe em nenhum outro robô. Simulação; nenhuma ordem real. Gerado pelo Claude.
(O reparo anterior, de 09/11/2026, está no histórico do Git.)"""
import os, json, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
PEDIDO = os.path.join(HERE, "reparo_dias.pedido")

def main():
    if not os.path.exists(PEDIDO): return
    import sala as S, abertura_ny as ANY
    vp = os.path.join(HERE, "trader", "vivo", "estado_vivo.json"); st = json.load(open(vp))
    ANY.rodar(st, int(dt.datetime.now(dt.timezone.utc).timestamp()))
    of = st["robos"]["aberturany"]["oficial"]; dias = of["dias"]; trades = of["trades"]
    with S.trava():
        est = S.load_state()
        s = est["robos"]["aberturany"]
        cap = S.cap0(next(r for r in S.ROBOS if r["id"] == "aberturany"))
        novo = []
        for h in s["historico"]:
            d0 = h["dia"]; ant = [k for k in dias if k < d0]
            eq0 = dias[max(ant)] if ant else 1.0
            ret = dias.get(d0, eq0) / eq0 - 1
            pnl = cap * ret; cap += pnl
            t0 = S.ms(d0) // 1000; t1 = t0 + 86400
            fe = [x for x in trades if t0 < x[1] <= t1]; ok = sum(1 for x in fe if x[6] > 0)
            pos = ("%d operações fechadas no dia (%d ganharam, %d perderam)" % (len(fe), ok, len(fe) - ok)) if fe else "nenhuma operação fechada no dia"
            novo.append(dict(h, ret_pct=round(100 * ret, 3), pnl_eur=round(pnl, 2), capital=round(cap, 2), posicao=pos,
                             ops=len(fe), ops_ganhas=ok, ops_lista=[[x[2], round(100 * x[6], 3)] for x in fe][:30]))
        print("aberturany: capital %.2f -> %.2f" % (s["capital"], cap))
        s["historico"] = novo; s["capital"] = cap
        est.setdefault("reparos", []).append({"quando": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "o_que": "histórico do Abertura NY refeito com as operações guardadas (velas do Yahoo mudavam 1 tick a cada download)"})
        S.save(est)
    json.dump(st, open(vp, "w"))
    os.remove(PEDIDO)

if __name__ == "__main__":
    main()
