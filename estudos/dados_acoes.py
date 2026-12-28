#!/usr/bin/env python3
"""Estudo 28/12/2026: dá para testar um "Caçador de Ações" de forma honesta com dados grátis?

Não mexe nos robôs. Só lê dados públicos e grava estudos/resultado_dados_acoes.json:
  1. lista atual do S&P 500 e tabela de entradas/saídas (Wikipedia), para montar a lista "de cada época";
  2. se o Yahoo ainda tem preços de empresas que SAÍRAM do índice (o viés de sobrevivência depende disso);
  3. se o Yahoo entrega as atuais (amostra), com quantos anos de histórico.
Simulação/estudo; nenhuma ordem real. Gerado pelo Claude."""
import json, os, random, re, time, urllib.request
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "resultado_dados_acoes.json")
UA = "Mozilla/5.0 (sala-robos estudo)"
WIKI = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


class Tabelas(HTMLParser):
    """Guarda as linhas das tabelas com id (constituents, changes)."""
    def __init__(self):
        super().__init__(); self.t = {}; self.id = None; self.prof = 0; self.lin = None; self.cel = None

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "table":
            if self.id: self.prof += 1
            elif a.get("id") in ("constituents", "changes"):
                self.id = a["id"]; self.prof = 0; self.t[self.id] = []
        elif self.id and tag == "tr": self.lin = []
        elif self.id and tag in ("td", "th") and self.lin is not None: self.cel = []

    def handle_endtag(self, tag):
        if not self.id: return
        if tag == "table":
            if self.prof: self.prof -= 1
            else: self.id = None
        elif tag in ("td", "th") and self.cel is not None:
            self.lin.append(" ".join("".join(self.cel).split())); self.cel = None
        elif tag == "tr" and self.lin is not None:
            if self.lin: self.t[self.id].append(self.lin)
            self.lin = None

    def handle_data(self, d):
        if self.cel is not None: self.cel.append(d)


def yahoo(tk):
    tk = tk.replace(".", "-")
    u = "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=max&interval=1mo" % tk
    try:
        d = json.loads(get(u, 20))
        r = (d.get("chart") or {}).get("result") or []
        if not r or not r[0].get("timestamp"):
            return {"ok": False, "motivo": "sem dados"}
        ts = r[0]["timestamp"]
        return {"ok": True, "de": time.strftime("%Y-%m", time.gmtime(ts[0])), "ate": time.strftime("%Y-%m", time.gmtime(ts[-1])), "meses": len(ts)}
    except Exception as e:
        return {"ok": False, "motivo": str(e)[:80]}


def main():
    res = {"quando": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "aviso": "Estudo de dados; nenhuma ordem real."}
    try:
        p = Tabelas(); p.feed(get(WIKI)); T = p.t
    except Exception as e:
        res["erro_wikipedia"] = str(e)[:200]; json.dump(res, open(OUT, "w"), ensure_ascii=False, indent=1); return
    atuais = [l[0] for l in T.get("constituents", [])[1:] if l]
    mud = []
    for l in T.get("changes", [])[2:]:
        if len(l) >= 5:
            mud.append({"data": l[0], "entrou": l[1], "saiu": l[3]})
    anos = {}
    for m in mud:
        y = re.search(r"(?:19|20)\d\d", m["data"])
        if y: anos[y.group()] = anos.get(y.group(), 0) + 1
    res["sp500"] = {"atuais": len(atuais), "mudancas_listadas": len(mud),
                    "mudancas_por_ano": dict(sorted(anos.items())),
                    "mais_antiga": mud[-1]["data"] if mud else None}
    saidas = [m for m in mud if m["saiu"] and re.search(r"20(1[5-9]|2\d)", m["data"])]
    random.seed(7)
    amostra_s = random.sample(saidas, min(60, len(saidas)))
    rs = []
    for m in amostra_s:
        rs.append(dict(m, yahoo=yahoo(m["saiu"]))); time.sleep(0.4)
    ok_s = [x for x in rs if x["yahoo"]["ok"]]
    res["saidas_2015_2026"] = {"total": len(saidas), "testadas": len(rs), "com_precos": len(ok_s), "lista": rs}
    amostra_a = random.sample(atuais, min(40, len(atuais)))
    ra = {}
    for tk in amostra_a:
        ra[tk] = yahoo(tk); time.sleep(0.4)
    ok_a = [v for v in ra.values() if v["ok"]]
    res["atuais_amostra"] = {"testadas": len(ra), "com_precos": len(ok_a),
                             "com_10_anos": sum(1 for v in ok_a if v["meses"] >= 120), "lista": ra}
    json.dump(res, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("saidas_2015_2026", "atuais_amostra")}, ensure_ascii=False))
    print("saídas com preço: %d/%d; atuais com preço: %d/%d" % (len(ok_s), len(rs), len(ok_a), len(ra)))


if __name__ == "__main__":
    main()
