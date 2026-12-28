#!/usr/bin/env python3
"""Executor em ENSAIO da carteira (começou em 28/12/2026).

O que faz: a cada execução, transforma as posições dos robôs da carteira nas ordens exatas que uma
conta única na Kraken (contratos perpétuos PF_*) precisaria, arredondadas aos tamanhos mínimos da
Kraken, com o preço de compra/venda da hora (bid/ask), a taxa de 0,05% por ordem e o financiamento
publicado pela Kraken. Guarda tudo em trader/ensaio/ e compara com a carteira simulada.

O que NÃO faz: não tem chave, não tem login, não envia nenhuma ordem. Só lê dados públicos.
Serve para medir, antes do dinheiro real, se o resultado executável fica igual ao simulado.
Não mexe em nenhum robô. Gerado pelo Claude.

Regras do ensaio:
- Posições da conta = soma das posições dos 7 robôs da carteira (as de sentido contrário se anulam),
  na escala do patrimônio do ensaio (patrimônio do ensaio / patrimônio simulado da carteira).
- Robôs diários: posição do dia (pesos_hoje) vezes o capital de cada um. Candela: posição aberta dele
  (ETH, 100% do capital, comprado ou vendido).
- Só reequilibra quando muda o dia dos robôs diários ou a posição do Candela; ordens menores que
  EUR 2 e 2% da posição alvo são puladas (evita giro inútil).
- Taxa: 0,05% (tomador) sobre cada ordem. Financiamento: relativeFundingRate da Kraken a cada hora
  (comprado paga se positivo, vendido recebe). Dinheiro em EUR convertido pelo EURUSD do dia.
"""
import json, os, time, datetime as dt, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "trader", "ensaio")
EST = os.path.join(DIR, "estado.json")
LOG = os.path.join(DIR, "ordens.log")
TAXA = 0.0005
MIN_EUR, MIN_REL = 2.0, 0.02
CARTEIRA = ("tendo", "vaivem", "extremo", "bitao", "candela", "semanal", "calmo")
DIARIOS = ("tendo", "vaivem", "extremo", "bitao", "semanal", "calmo")
SIMB = {"BTC": "PF_XBTUSD", "ETH": "PF_ETHUSD", "BNB": "PF_BNBUSD", "XRP": "PF_XRPUSD", "ADA": "PF_ADAUSD",
        "LINK": "PF_LINKUSD", "LTC": "PF_LTCUSD", "DOGE": "PF_DOGEUSD", "SOL": "PF_SOLUSD", "TRX": "PF_TRXUSD"}
UA = "Mozilla/5.0 (sala-robos ensaio)"


def get_json(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def agora():
    return int(time.time())


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def log(txt):
    os.makedirs(DIR, exist_ok=True)
    with open(LOG, "a") as fh:
        fh.write("%s %s\n" % (iso(agora()), txt))


def eurusd():
    try:
        d = json.load(open(os.path.join(HERE, "trader", "mundo", "vivo_EURUSD_X.json")))
        return float(d["rows"][-1][1])
    except Exception:
        return None


def alvo_eur(sala, vivo):
    """Posição líquida de cada moeda (EUR) somando os robôs da carteira, e o patrimônio simulado."""
    caps = {r: sala["robos"][r]["capital"] for r in CARTEIRA}
    ph = (sala.get("pesos_hoje") or {}).get("pesos") or {}
    alvo = {}
    for r in DIARIOS:
        for c, w in (ph.get(r) or {}).items():
            alvo[c] = alvo.get(c, 0.0) + w * caps[r]
    cd = (((vivo.get("robos") or {}).get("candela") or {}).get("oficial") or {}).get("pos")
    if cd:
        alvo["ETH"] = alvo.get("ETH", 0.0) + cd["lado"] * caps["candela"]
    chave = "%s|%s" % ((sala.get("pesos_hoje") or {}).get("dia"), (cd or {}).get("t_in"))
    return alvo, sum(caps.values()), chave


def main():
    try:
        sala = json.load(open(os.path.join(HERE, "trader", "sala", "estado.json")))
        vivo = json.load(open(os.path.join(HERE, "trader", "vivo", "estado_vivo.json")))
    except Exception as e:
        print("ensaio: sem estado dos robôs (%r)" % (e,)); return
    fx = eurusd()
    kt = get_json("https://futures.kraken.com/derivatives/api/v3/tickers")
    if not fx or not isinstance(kt, dict):
        print("ensaio: sem câmbio ou sem cotação da Kraken; tento na próxima"); return
    tk = {x["symbol"]: x for x in kt.get("tickers", []) if x.get("symbol") in SIMB.values()}
    if len(tk) < len(SIMB):
        print("ensaio: faltam cotações da Kraken (%d/%d)" % (len(tk), len(SIMB))); return
    os.makedirs(DIR, exist_ok=True)
    st = json.load(open(EST)) if os.path.exists(EST) else None
    t = agora()
    alvo, cart_sim, chave = alvo_eur(sala, vivo)
    if st is None:
        st = {"inicio": iso(t), "carteira_sim_inicio": round(cart_sim, 2), "patrimonio_eur": round(cart_sim, 4),
              "qtd": {}, "marca": {}, "ult_t": t, "chave": None, "precisao": {}, "prec_dia": None,
              "taxas_eur": 0.0, "financ_eur": 0.0, "giro_eur": 0.0, "ordens": 0, "puladas": 0, "dias": {},
              "aviso": "Ensaio: nenhuma ordem é enviada; não há chave nem conta ligada."}
        log("início do ensaio com EUR %.2f (igual à carteira simulada)" % cart_sim)
    hoje = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    if st.get("prec_dia") != hoje or not st.get("precisao"):
        ins = get_json("https://futures.kraken.com/derivatives/api/v3/instruments")
        if isinstance(ins, dict):
            for x in ins.get("instruments", []):
                if x.get("symbol") in SIMB.values():
                    st["precisao"][x["symbol"]] = x.get("contractValueTradePrecision", 0)
            st["prec_dia"] = hoje
    # 1) marca a mercado e financiamento desde a última execução
    horas = max(0.0, (t - st["ult_t"]) / 3600.0)
    pnl_usd = fin_usd = 0.0
    for s, q in st["qtd"].items():
        m = float(tk[s]["markPrice"])
        pnl_usd += q * (m - st["marca"].get(s, m))
        fin_usd += q * m * float(tk[s].get("relativeFundingRate") or 0.0) * horas
    st["patrimonio_eur"] += (pnl_usd - fin_usd) / fx
    st["financ_eur"] += fin_usd / fx
    for s in SIMB.values():
        st["marca"][s] = float(tk[s]["markPrice"])
    st["ult_t"] = t
    # 2) reequilibra quando os robôs mudam de posição
    if chave != st.get("chave"):
        escala = st["patrimonio_eur"] / cart_sim if cart_sim else 0.0
        feitas = []
        for c, s in SIMB.items():
            px = float(tk[s]["markPrice"])
            alvo_usd = alvo.get(c, 0.0) * escala * fx
            nd = int(st["precisao"].get(s, 0))
            q_alvo = round(alvo_usd / px, nd)
            q0 = st["qtd"].get(s, 0.0)
            dq = round(q_alvo - q0, nd)
            if not dq:
                continue
            ordem_eur = abs(dq) * px / fx
            if q_alvo and ordem_eur < MIN_EUR and ordem_eur < MIN_REL * abs(q_alvo) * px / fx:
                st["puladas"] += 1
                continue
            preco = float(tk[s]["ask"] if dq > 0 else tk[s]["bid"])
            custo_spread = abs(dq) * abs(preco - px)        # pagar ask/receber bid em vez do preço justo
            taxa = abs(dq) * preco * TAXA
            st["patrimonio_eur"] -= (custo_spread + taxa) / fx
            st["taxas_eur"] += (custo_spread + taxa) / fx
            st["giro_eur"] += ordem_eur
            st["ordens"] += 1
            st["qtd"][s] = q_alvo
            if not q_alvo:
                del st["qtd"][s]
            feitas.append("%s %s %s a %s (EUR %.2f)" % ("COMPRA" if dq > 0 else "VENDA", ("%." + str(nd) + "f") % abs(dq), s, preco, ordem_eur))
        st["chave"] = chave
        if feitas:
            log("reequilíbrio (%s): " % chave + "; ".join(feitas))
    # 3) resumo para comparar com a simulação
    ens_pct = 100 * (st["patrimonio_eur"] / st["carteira_sim_inicio"] - 1)
    sim_pct = 100 * (cart_sim / st["carteira_sim_inicio"] - 1)
    st["dias"][hoje] = {"ensaio_eur": round(st["patrimonio_eur"], 2), "simulado_eur": round(cart_sim, 2)}
    st["resumo"] = {"atualizado": iso(t), "ensaio_eur": round(st["patrimonio_eur"], 2), "simulado_eur": round(cart_sim, 2),
                    "ensaio_pct": round(ens_pct, 2), "simulado_pct": round(sim_pct, 2), "diferenca_pp": round(ens_pct - sim_pct, 2),
                    "posicoes_usd": {s: round(q * st["marca"][s], 2) for s, q in st["qtd"].items()},
                    "exposicao_bruta_x": round(sum(abs(q * st["marca"][s]) for s, q in st["qtd"].items()) / fx / st["patrimonio_eur"], 2) if st["patrimonio_eur"] else None,
                    "taxas_eur": round(st["taxas_eur"], 2), "financiamento_eur": round(st["financ_eur"], 2),
                    "ordens": st["ordens"], "ordens_puladas": st["puladas"]}
    tmp = EST + ".tmp"
    json.dump(st, open(tmp, "w"), ensure_ascii=False, indent=1)
    os.replace(tmp, EST)
    print("ensaio: EUR %.2f (%+.2f%%) contra simulado EUR %.2f (%+.2f%%)" % (st["patrimonio_eur"], ens_pct, cart_sim, sim_pct))


if __name__ == "__main__":
    main()
