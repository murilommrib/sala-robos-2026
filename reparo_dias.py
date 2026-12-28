#!/usr/bin/env python3
"""Reparo único, só roda se existir o arquivo reparo_dias.pedido (depois ele mesmo o apaga).

28/12/2026: corrige os "sinais perdidos" falsos do Caçador e do Squeeze.
O registro de quando cada vela foi vista (exp_visto) era apagado depois de 15 dias. Como os dois
experimentos são simulados de novo a cada execução, toda vela com mais de 15 dias passava a contar como
"Mac desligado ou dormindo" (367 sinais perdidos falsos no Caçador). experimentos.py agora guarda o
registro desde o congelamento; este reparo devolve o registro antigo (tirado de versões anteriores de
estado_vivo.json no Git, em trader/vivo/visto_restaurado.json) e refaz o histórico diário dos dois.
Não mexe em nenhum robô da carteira. Simulação; nenhuma ordem real. Gerado pelo Claude.
(Os reparos anteriores, de 09/11 e 14/12/2026, estão no histórico do Git.)"""
import os, json, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
PEDIDO = os.path.join(HERE, "reparo_dias.pedido")
RESTO = os.path.join(HERE, "trader", "vivo", "visto_restaurado.json")
ROBOS = ("cacador", "squeeze")


def main():
    if not os.path.exists(PEDIDO):
        return
    import sala as S, experimentos as EX
    vp = os.path.join(HERE, "trader", "vivo", "estado_vivo.json")
    st = json.load(open(vp))
    if os.path.exists(RESTO):
        visto = st.setdefault("exp_visto", {})
        for k, t in json.load(open(RESTO)).items():
            visto.setdefault(k, t)
    st["exp_ult"] = None                              # força simular de novo
    congelado = int(dt.datetime.fromisoformat(S.CONGELADO.replace("Z", "+00:00")).timestamp())
    EX.rodar(st, int(dt.datetime.now(dt.timezone.utc).timestamp()), congelado)
    with S.trava():
        est = S.load_state()
        for rid in ROBOS:
            of = st["robos"][rid]["oficial"]; dias = of["dias"]; trades = of["trades"]
            s = est["robos"][rid]
            cap = S.cap0(next(r for r in S.ROBOS if r["id"] == rid))
            antes = s["capital"]
            novo = []
            for h in s["historico"]:
                d0 = h["dia"]; ant = [k for k in dias if k < d0]
                eq0 = dias[max(ant)] if ant else 1.0
                ret = dias.get(d0, eq0) / eq0 - 1
                pnl = cap * ret; cap += pnl
                t0 = S.ms(d0) // 1000; t1 = t0 + 86400
                fe = [x for x in trades if t0 < x[1] <= t1]; ok = sum(1 for x in fe if x[6] > 0)
                perd = [x for x in of.get("perdidos", []) if t0 <= x[0] < t1]
                pos = ("%d operações fechadas no dia (%d ganharam, %d perderam)" % (len(fe), ok, len(fe) - ok)) if fe else "nenhuma operação fechada no dia"
                if perd:
                    pos += "; %d sinais perdidos (%s)" % (len(perd), perd[-1][2])
                novo.append(dict(h, ret_pct=round(100 * ret, 3), pnl_eur=round(pnl, 2), capital=round(cap, 2), posicao=pos,
                                 ops=len(fe), ops_ganhas=ok, ops_lista=[[x[2], round(100 * x[6], 3)] for x in fe][:30],
                                 perdidos=len(perd)))
            print("%s: capital %.2f -> %.2f; sinais perdidos agora %d" % (rid, antes, cap, len(of.get("perdidos", []))))
            s["historico"] = novo; s["capital"] = cap
        est.setdefault("reparos", []).append({"quando": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "o_que": "Caçador e Squeeze: registro das velas vistas devolvido e histórico refeito (sinais perdidos falsos após 15 dias)"})
        S.save(est)
    json.dump(st, open(vp, "w"))
    if os.path.exists(RESTO):
        os.remove(RESTO)
    os.remove(PEDIDO)


if __name__ == "__main__":
    main()
