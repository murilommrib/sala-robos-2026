#!/usr/bin/env python3
"""Executor na CONTA DE DEMONSTRAÇÃO da Kraken (dinheiro de mentira). Começa em 04/01/2027.

Faz o mesmo cálculo do ensaio (ensaio.py): soma as posições dos 7 robôs da carteira numa conta única de
contratos perpétuos PF_*. A diferença: aqui as ordens são enviadas de verdade, mas SÓ para
https://demo-futures.kraken.com, o ambiente de testes da Kraken, onde o saldo é fictício.

Travas:
- O endereço da demonstração está fixo no código. Não existe opção para a conta real: isso exigiria
  mudar este arquivo de propósito, numa decisão separada do usuário.
- As chaves vêm dos segredos do GitHub (KRAKEN_DEMO_KEY e KRAKEN_DEMO_SECRET), que só o dono do
  repositório coloca. Este programa nunca escreve as chaves em lugar nenhum.
- Antes de 04/01/2027 só confere se as chaves funcionam (leitura), sem enviar ordens.
- Cada ordem tem limite de USD 400; a exposição total é limitada a 1,5x o capital do teste.
- Freio: se o resultado cair 15% desde o início, zera as posições e para. Criar o arquivo
  trader/demo/PARAR também para tudo.
Gerado pelo Claude. Testado sem chaves; o envio só é provado quando as chaves de demonstração existirem.
"""
import base64, hashlib, hmac, json, os, time, datetime as dt, urllib.parse, urllib.request
import ensaio as EN

BASE = "https://demo-futures.kraken.com/derivatives"      # SÓ demonstração (fixo de propósito)
INICIO = "2027-01-04T00:00:00Z"
DIR = os.path.join(EN.HERE, "trader", "demo")
EST = os.path.join(DIR, "estado.json")
LOG = os.path.join(DIR, "ordens.log")
PARAR = os.path.join(DIR, "PARAR")
MAX_ORDEM_USD = 400.0
MAX_EXPOSICAO = 1.5
FREIO = -0.15


def log(txt):
    os.makedirs(DIR, exist_ok=True)
    with open(LOG, "a") as fh:
        fh.write("%s %s\n" % (EN.iso(EN.agora()), txt))
    print("demo:", txt)


def privado(metodo, caminho, params=None):
    """Chamada autenticada (Kraken Futures v3). caminho = '/api/v3/...'."""
    chave, segredo = os.environ.get("KRAKEN_DEMO_KEY"), os.environ.get("KRAKEN_DEMO_SECRET")
    post = urllib.parse.urlencode(params or {})
    nonce = str(int(time.time() * 1000))
    h = hashlib.sha256((post + nonce + caminho).encode()).digest()
    authent = base64.b64encode(hmac.new(base64.b64decode(segredo), h, hashlib.sha512).digest()).decode()
    url = BASE + caminho + ("?" + post if metodo == "GET" and post else "")
    req = urllib.request.Request(url, data=post.encode() if metodo == "POST" else None, method=metodo,
                                 headers={"APIKey": chave, "Authent": authent, "Nonce": nonce, "User-Agent": EN.UA,
                                          "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def posicoes():
    r = privado("GET", "/api/v3/openpositions")
    out = {}
    for p in r.get("openPositions", []):
        q = float(p["size"]) * (1 if p.get("side") == "long" else -1)
        out[p["symbol"].upper()] = out.get(p["symbol"].upper(), 0.0) + q
    return out


def patrimonio_usd():
    r = privado("GET", "/api/v3/accounts")
    fl = (r.get("accounts") or {}).get("flex") or {}
    v = fl.get("portfolioValue")
    return float(v) if v is not None else None


def ordem(simbolo, lado, tamanho):
    return privado("POST", "/api/v3/sendorder", {"orderType": "mkt", "symbol": simbolo.lower(), "side": lado, "size": tamanho})


def main():
    if not (os.environ.get("KRAKEN_DEMO_KEY") and os.environ.get("KRAKEN_DEMO_SECRET")):
        return                                             # sem chaves: nada a fazer
    os.makedirs(DIR, exist_ok=True)
    st = json.load(open(EST)) if os.path.exists(EST) else {"chave": None, "parado": False, "ordens": 0, "erros": 0}
    agora = EN.agora()
    try:
        pv = patrimonio_usd()
    except Exception as e:
        st["erros"] += 1; st["ultimo_erro"] = "%s: leitura da conta falhou (%s)" % (EN.iso(agora), str(e)[:120])
        json.dump(st, open(EST, "w"), ensure_ascii=False, indent=1); print("demo:", st["ultimo_erro"]); return
    if not st.get("chaves_ok"):
        st["chaves_ok"] = EN.iso(agora); log("chaves de demonstração funcionando; saldo fictício USD %s" % pv)
    if agora < int(dt.datetime.fromisoformat(INICIO.replace("Z", "+00:00")).timestamp()) or st.get("parado") or os.path.exists(PARAR):
        json.dump(st, open(EST, "w"), ensure_ascii=False, indent=1); return
    try:
        sala = json.load(open(os.path.join(EN.HERE, "trader", "sala", "estado.json")))
        vivo = json.load(open(os.path.join(EN.HERE, "trader", "vivo", "estado_vivo.json")))
    except Exception as e:
        print("demo: sem estado dos robôs", e); return
    fx = EN.eurusd()
    kt = EN.get_json("https://futures.kraken.com/derivatives/api/v3/tickers")
    if not fx or not isinstance(kt, dict):
        return
    tk = {x["symbol"]: x for x in kt.get("tickers", []) if x.get("symbol") in EN.SIMB.values()}
    alvo, cart_sim, chave = EN.alvo_eur(sala, vivo)
    if "inicio" not in st:
        st.update({"inicio": EN.iso(agora), "capital_eur": round(cart_sim, 2), "carteira_sim_inicio": round(cart_sim, 2),
                   "patrimonio_usd_inicio": pv, "aviso": "Conta de demonstração da Kraken: dinheiro fictício."})
        log("início na demonstração: capital do teste EUR %.2f (saldo fictício USD %s)" % (cart_sim, pv))
    res_usd = pv - st["patrimonio_usd_inicio"]
    cap_usd = st["capital_eur"] * fx
    res_pct = res_usd / cap_usd
    sim_pct = cart_sim / st["carteira_sim_inicio"] - 1
    # freio de 15%
    if res_pct <= FREIO:
        log("FREIO: resultado %.1f%% desde o início; zerando posições e parando" % (100 * res_pct))
        for s, q in posicoes().items():
            if s in EN.SIMB.values() and q:
                try: log("zerar %s: %s" % (s, json.dumps(ordem(s, "sell" if q > 0 else "buy", abs(q)))[:200]))
                except Exception as e: log("erro ao zerar %s: %s" % (s, str(e)[:120]))
        st["parado"] = True
    elif chave != st.get("chave"):
        escala = (cap_usd + res_usd) / fx / cart_sim
        atual = posicoes()
        prec = {}
        try:
            for x in (EN.get_json("https://futures.kraken.com/derivatives/api/v3/instruments") or {}).get("instruments", []):
                if x.get("symbol") in EN.SIMB.values(): prec[x["symbol"]] = int(x.get("contractValueTradePrecision", 0))
        except Exception:
            pass
        bruta = sum(abs(alvo.get(c, 0.0)) * escala * fx for c in EN.SIMB)
        if bruta > MAX_EXPOSICAO * (cap_usd + res_usd):
            log("exposição pedida %.2fx acima do limite %.1fx: ordens não enviadas" % (bruta / (cap_usd + res_usd), MAX_EXPOSICAO))
        else:
            for c, s in EN.SIMB.items():
                px = float(tk[s]["markPrice"]); nd = prec.get(s, 0)
                q_alvo = round(alvo.get(c, 0.0) * escala * fx / px, nd)
                dq = round(q_alvo - atual.get(s, 0.0), nd)
                if not dq:
                    continue
                if abs(dq) * px / fx < EN.MIN_EUR and q_alvo and abs(dq) < EN.MIN_REL * abs(q_alvo):
                    continue
                if abs(dq) * px > MAX_ORDEM_USD:
                    log("ordem de %s USD %.0f acima do limite: não enviada" % (s, abs(dq) * px)); continue
                try:
                    r = ordem(s, "buy" if dq > 0 else "sell", abs(dq))
                    st["ordens"] += 1
                    ok = r.get("result") == "success" and (r.get("sendStatus") or {}).get("status") == "placed"
                    log("%s %s %s: %s" % ("COMPRA" if dq > 0 else "VENDA", abs(dq), s, "ok" if ok else json.dumps(r)[:200]))
                except Exception as e:
                    st["erros"] += 1; log("erro na ordem %s: %s" % (s, str(e)[:120]))
        st["chave"] = chave
    st["resumo"] = {"atualizado": EN.iso(agora), "resultado_usd": round(res_usd, 2), "resultado_pct": round(100 * res_pct, 2),
                    "simulado_pct": round(100 * sim_pct, 2), "diferenca_pp": round(100 * (res_pct - sim_pct), 2),
                    "ordens": st["ordens"], "erros": st["erros"], "parado": st.get("parado", False)}
    json.dump(st, open(EST, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
