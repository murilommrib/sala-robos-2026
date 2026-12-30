#!/usr/bin/env python3
"""Robô "Carry" (experimento, simulação, dinheiro fictício). NENHUMA ORDEM REAL.

Por que existe: na avaliação de 28/12/2026, nenhum robô da sala tinha ganho além da cesta que se
distinguisse de sorte, e os que ganhavam dinheiro ganhavam pela direção do mercado. Este
experimento busca lucro SEM apostar na direção: o "cash-and-carry" dos contratos perpétuos.
Fonte: Schmeling, Schrimpf e Todorov, "Crypto carry", BIS Working Paper 1087 (2023): a diferença
entre o futuro e o à vista de BTC e ETH ficou, em média, acima de 10% ao ano e variou muito; a
operação tem risco de margem e de liquidação nas quedas.

Regras fixadas ANTES de qualquer teste (nada aqui foi otimizado; não mudar sem registrar):
  - Moedas: as 10 da cesta, nos perpétuos da Kraken (PF_<MOEDA>USD; BTC = PF_XBTUSD).
  - Dado: taxa de financiamento histórica da Kraken (relativeFundingRate, fração do valor da
    posição por período), somada por dia UTC. A Binance Futures responde HTTP 451 aos servidores
    do GitHub, por isso a sala não tinha esse dado (financiamento: false). Este arquivo NÃO muda o
    custo dos robôs da carteira (sala.py continua igual; regra f do CRITERIOS.md).
  - Sinal (no fim de cada dia D, só com dados até D): média diária do financiamento dos 7 dias
    D-6..D. Entra na moeda se a média for maior que 0,02% ao dia; sai se ficar abaixo de zero.
  - Posição em cada moeda: compra no à vista e vende o mesmo valor no perpétuo (neutro na
    direção). Cada par usa 1/10 do patrimônio: metade no à vista e metade de margem do perpétuo,
    então o valor de cada perna é 1/20 do patrimônio. Sem alavancagem.
  - Resultado do dia D+1 = valor da perna x financiamento real do dia D+1 (o vendido recebe quando
    a taxa é positiva) - custos. Custos: 0,10% por perna na entrada e 0,10% por perna na saída,
    como os robôs diários da sala.
  - Limitação conhecida: a variação da diferença entre o perpétuo e o à vista ("basis") não entra
    na conta (não há histórico gratuito dela aqui). Com as duas pernas, o preço se cancela; a
    basis é um erro pequeno e volta à média, mas é ESTIMATIVA. O risco de liquidação do perpétuo
    numa alta muito forte (margem de 1 para 1) também não é simulado.
  - Começa em 31/12/2026 com EUR 100 fictícios. Fora da carteira e da aprovação.

Régua de sucesso: lucro líquido positivo E alfa contra a cesta com t > 2 (estudos/avaliar.py),
avaliado só depois de 90 dias. Gerado pelo Claude."""
import json, os, sys, time, datetime as dt, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)

RID = "carry"
INICIO = "2026-12-31"
SIMB = {"BTC": "PF_XBTUSD", "ETH": "PF_ETHUSD", "BNB": "PF_BNBUSD", "XRP": "PF_XRPUSD", "ADA": "PF_ADAUSD",
        "LINK": "PF_LINKUSD", "LTC": "PF_LTCUSD", "DOGE": "PF_DOGEUSD", "SOL": "PF_SOLUSD", "TRX": "PF_TRXUSD"}
MOEDAS = list(SIMB)
JANELA, ENTRA, SAI = 7, 0.0002, 0.0
PARTE = 0.10                   # parte do patrimônio por par (metade à vista, metade margem)
FEE = 0.0010                   # por perna, por lado
URL = "https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol=%s"
CACHE = os.path.join(HERE, "trader", "vivo", "financiamento_kraken.json")
GUARDA_DESDE = "2026-11-01"    # o arquivo guarda só o necessário
UA = "Mozilla/5.0 (sala-robos carry)"
ORCAMENTO_S = 90             # tempo máximo de download por execução


def _get(url):
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
                return json.loads(r.read().decode())
        except Exception:
            time.sleep(2)
    return None


def _antes(dia, n):
    return (dt.date.fromisoformat(dia) - dt.timedelta(days=n)).isoformat()


def por_dia(rates):
    """[{timestamp, relativeFundingRate}] -> ({dia: soma}, {dia: n de períodos}, intervalo mediano em horas)."""
    soma, n, ts = {}, {}, []
    for x in rates or []:
        try:
            t = dt.datetime.strptime(x["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
            v = float(x["relativeFundingRate"])
        except Exception:
            continue
        dia = t.strftime("%Y-%m-%d")
        if dia < GUARDA_DESDE:
            continue
        soma[dia] = soma.get(dia, 0.0) + v; n[dia] = n.get(dia, 0) + 1; ts.append(t.timestamp())
    ts.sort()
    gaps = sorted(b - a for a, b in zip(ts, ts[1:]))
    return soma, n, (round(gaps[len(gaps) // 2] / 3600, 2) if gaps else None)


def carregar_cache():
    try:
        return json.load(open(CACHE))
    except Exception:
        return {"moedas": {}, "periodos": {}, "intervalo_h": {}, "coletado": {}, "tentativa": 0}


def coletar(agora, forcar=False):
    """Atualiza o arquivo de financiamento no máximo 1 vez por hora, até ter o dia de ontem."""
    c = carregar_cache()
    ontem = (dt.datetime.utcfromtimestamp(agora).date() - dt.timedelta(days=1)).isoformat()
    completo = all(ontem in (c["moedas"].get(m) or {}) for m in MOEDAS)
    if not forcar and (completo or agora - c.get("tentativa", 0) < 3600):
        return c
    c["tentativa"] = int(agora)
    t0 = time.time()
    for m, s in SIMB.items():
        if time.time() - t0 > ORCAMENTO_S:             # não atrasa os outros robôs; tenta de novo em 1 hora
            break
        if (c["moedas"].get(m) or {}) and ontem in c["moedas"][m] and not forcar:
            continue
        d = _get(URL % s)
        if not isinstance(d, dict) or d.get("result") != "success":
            continue
        soma, n, gap = por_dia(d.get("rates"))
        hoje = dt.datetime.utcfromtimestamp(agora).strftime("%Y-%m-%d")
        soma.pop(hoje, None); n.pop(hoje, None)       # só dias completos
        if gap:                                       # descarta dia com períodos faltando (tenta de novo depois)
            esperado = max(1, round(24 / gap))
            for k in [k for k, q in n.items() if q < esperado]:
                soma.pop(k, None); n.pop(k, None)
        c["moedas"][m] = {k: round(v, 10) for k, v in sorted(soma.items())}
        c["periodos"][m] = dict(sorted(n.items()))
        c["intervalo_h"][m] = gap
        c["coletado"][m] = dt.datetime.utcfromtimestamp(agora).strftime("%Y-%m-%dT%H:%MZ")
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(c, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, CACHE)
    return c


def sinal(F, ref):
    """{moeda: média diária dos 7 dias até ref} só para moedas com os 7 dias completos."""
    out = {}
    for m in MOEDAS:
        d = F.get(m) or {}
        dias = [_antes(ref, k) for k in range(JANELA)]
        if all(x in d for x in dias):
            out[m] = sum(d[x] for x in dias) / JANELA
    return out


def simular(F, inicio, ate):
    """Curva {dia: patrimônio}, posições abertas {moeda: valor da perna}, operações fechadas."""
    curva = {_antes(inicio, 1): 1.0}
    eq, pos, trades, entrada = 1.0, {}, [], {}
    d = dt.date.fromisoformat(inicio)
    while d.isoformat() <= ate:
        dia = d.isoformat(); ant = _antes(dia, 1)
        s = sinal(F, ant)
        custo = 0.0
        for m in list(pos):                                    # saídas
            if m in s and s[m] < SAI:
                custo += 2 * FEE * pos[m]
                t0, e0 = entrada.pop(m)
                trades.append([t0, dia, m, round(eq / e0 - 1, 6)])
                del pos[m]
        for m, v in s.items():                                 # entradas
            if m not in pos and v > ENTRA:
                pos[m] = eq * PARTE / 2
                custo += 2 * FEE * pos[m]
                entrada[m] = (dia, eq)
        ganho = sum(x * (F.get(m) or {}).get(dia, 0.0) for m, x in pos.items())
        eq += ganho - custo
        curva[dia] = eq
        d += dt.timedelta(days=1)
    return curva, pos, trades


def rodar(st, agora):
    c = coletar(agora)
    F = c.get("moedas") or {}
    ontem = (dt.datetime.utcfromtimestamp(agora).date() - dt.timedelta(days=1)).isoformat()
    # só fecha o dia quando todas as moedas têm o dado; senão espera (não inventa financiamento)
    tem = [max(v) for v in F.values() if v]
    ate = min([ontem] + tem) if len(tem) == len(MOEDAS) else _antes(INICIO, 1)
    if ate < INICIO:
        curva, pos, trades = {_antes(INICIO, 1): 1.0}, {}, []
    else:
        curva, pos, trades = simular(F, INICIO, ate)
    sg = sinal(F, ate) if ate >= _antes(INICIO, 1) else {}
    of = {"dias": {k: v for k, v in curva.items() if k >= INICIO}, "pos": {}, "ordens": {}, "trades": [],
          "perdidos": [], "pernas": {m: round(x, 6) for m, x in pos.items()},
          "sinal_7d_pct": {m: round(100 * v, 4) for m, v in sg.items()}, "ate": ate,
          "operacoes_fechadas": trades}
    st["robos"][RID] = {"oficial": of, "ideal": of}


def resumo(st):
    of = (st["robos"].get(RID) or {}).get("oficial") or {}
    pernas = of.get("pernas") or {}
    return {"moeda": "10 moedas da cesta (à vista + perpétuo)",
            "comprado_pct": round(100 * sum(pernas.values()), 1),
            "vendido_pct": round(100 * sum(pernas.values()), 1),
            "financiamento_7d_pct_dia": of.get("sinal_7d_pct") or {},
            "posicoes": [{"moeda": m, "lado": "à vista comprado + perpétuo vendido", "peso_pct": round(100 * x, 1),
                          "entrada": None, "resultado_pct": None} for m, x in sorted(pernas.items())]}


if __name__ == "__main__":
    # conferência manual: python3 carry.py  (baixa o financiamento e mostra o sinal de hoje)
    st = {"robos": {}}
    c = coletar(time.time(), forcar=True)
    print("intervalo mediano entre taxas (h):", c.get("intervalo_h"))
    rodar(st, time.time())
    of = st["robos"][RID]["oficial"]
    print("financiamento médio 7 dias (% ao dia):", of["sinal_7d_pct"])
    print("pernas:", of["pernas"], "| curva:", list(of["dias"].items())[-3:])
