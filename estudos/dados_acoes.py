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
    """Guarda as linhas de todas as tabelas "wikitable", na ordem (1a = lista atual, 2a = mudanças)."""
    def __init__(self):
        super().__init__(); self.t = []; self.cur = None; self.prof = 0; self.lin = None; self.cel = None

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "table":
            if self.cur is not None: self.prof += 1
            else:
                self.cur = {"id": a.get("id"), "classe": a.get("class"), "linhas": []}; self.prof = 0
        elif self.cur is not None and self.prof == 0 and tag == "tr": self.lin = []
        elif self.cur is not None and self.prof == 0 and tag in ("td", "th") and self.lin is not None: self.cel = []

    def handle_endtag(self, tag):
        if self.cur is None: return
        if tag == "table":
            if self.prof: self.prof -= 1
            else: self.t.append(self.cur); self.cur = None
        elif tag in ("td", "th") and self.cel is not None:
            self.lin.append(" ".join("".join(self.cel).split())); self.cel = None
        elif tag == "tr" and self.lin is not None:
            if self.lin: self.cur["linhas"].append(self.lin)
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
    res["tabelas"] = [{"id": x["id"], "classe": x["classe"], "linhas": len(x["linhas"]), "cabecalho": x["linhas"][:3]} for x in T]
    T = [x for x in T if len(x["linhas"]) > 20]          # só as tabelas grandes: lista atual e mudanças
    atuais = [l[0] for l in (T[0]["linhas"][1:] if T else []) if l]
    mud = []; data = None
    for l in (T[1]["linhas"] if len(T) > 1 else []):
        if len(l) >= 6 and re.search(r"(?:19|20)\d\d", l[0]):
            data = l[0]; ad, sa = l[1], l[3]
        elif len(l) == 5 and data:                 # data em célula que ocupa várias linhas
            ad, sa = l[0], l[2]
        else:
            continue
        mud.append({"data": data, "entrou": ad, "saiu": sa})
    anos = {}
    for m in mud:
        y = re.search(r"(?:19|20)\d\d", m["data"])
        if y: anos[y.group()] = anos.get(y.group(), 0) + 1
    res["sp500"] = {"atuais": len(atuais), "mudancas_listadas": len(mud),
                    "mudancas_por_ano": dict(sorted(anos.items())),
                    "mais_antiga": mud[-1]["data"] if mud else None}
    # A Wikipedia não tem mais a tabela de mudanças: lista histórica num repositório público (fja05680/sp500)
    import csv, io
    saidas = []
    try:
        itens = {x["name"]: x for x in json.loads(get("https://api.github.com/repos/fja05680/sp500/contents"))}
        iv = itens.get("S&P 500 Ticker Intervals.csv") or {}
        txt = get(iv["download_url"], 60)
        linhas = list(csv.reader(io.StringIO(txt)))
        res["fonte_historica"] = {"repo": "github.com/fja05680/sp500", "arquivo": "S&P 500 Ticker Intervals.csv",
                                  "cabecalho": linhas[0], "linhas": len(linhas) - 1, "exemplo": linhas[1:4]}
        cab = [c.lower() for c in linhas[0]]
        it = cab.index("ticker") if "ticker" in cab else 0
        datas = [k for k, c in enumerate(cab) if "end" in c or "fim" in c]
        ini = [k for k, c in enumerate(cab) if "start" in c]
        res["fonte_historica"]["inicio_mais_antigo"] = min((l[ini[0]] for l in linhas[1:] if ini and l[ini[0]]), default=None)
        for l in linhas[1:]:
            fim = l[datas[0]] if datas else ""
            if fim and re.match(r"20(1[5-9]|2\d)", fim):
                saidas.append({"data": fim, "entrou": "", "saiu": l[it]})
    except Exception as e:
        res["fonte_historica"] = {"erro": str(e)[:200]}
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
