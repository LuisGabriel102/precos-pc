"""Pesquisa os preços das peças do PC (KaBuM, Compras Paraguai e Mercado Livre).

Uso:
  python -I precos.py            pesquisa tudo, mostra a tabela e grava no historico.json
  python -I precos.py --sem-gravar
  python -I precos.py ml-login    conecta o Mercado Livre (uma vez)
"""
import sys, os, re, json, time, html, unicodedata, datetime, urllib.request, urllib.parse

sys.stdout.reconfigure(encoding="utf-8")
AQUI = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
LOJAS = {"kabum": "KaBuM", "cp": "Paraguai", "ml": "Mercado Livre"}


def baixar(url, headers=None, dados=None):
    h = {"User-Agent": UA, "Accept-Language": "pt-BR,pt;q=0.9"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=dados, headers=h)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def norm(s):
    s = unicodedata.normalize("NFKD", html.unescape(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"(\d)\s*(gb|tb)\b", r"\1\2", s)
    s = re.sub(r"(\d)(ti)\b", r"\1 ti", s)
    return re.sub(r"\s+", " ", s)


def casa(nome, f):
    n = norm(nome)
    tem = lambda t: any(norm(x) in n for x in t.split("|"))  # "a|b" = qualquer um
    return all(tem(t) for t in f["deve"]) and not any(tem(t) for t in f["nao"])


# ---------- lojas ----------
def kabum(f):
    url = "https://www.kabum.com.br/busca/" + urllib.parse.quote(re.sub(r"\s+", "-", f["busca"].strip()))
    h = baixar(url)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    d = json.loads(m.group(1))["props"]["pageProps"]["data"]
    if isinstance(d, str):
        d = json.loads(d)
    out = []
    for p in (d.get("catalogServer") or {}).get("data") or []:
        if not p.get("available") or not casa(p.get("name"), f):
            continue
        pix = p.get("priceWithDiscount") or p.get("price")
        if not pix:
            continue
        out.append({"nome": p["name"], "brl": round(float(pix), 2), "cartao": p.get("price"),
                    "link": f"https://www.kabum.com.br/produto/{p['code']}/{p.get('friendlyName','')}",
                    "img": p.get("thumbnail") or p.get("image"), "vendedor": p.get("sellerName")})
    return out


def num_br(s):
    return float(s.replace(".", "").replace(",", "."))


def cp(f):
    url = "https://www.comprasparaguai.com.br/busca/?q=" + urllib.parse.quote_plus(f["busca"])
    h = baixar(url)
    out = []
    for bloco in h.split('class="promocao-produtos-item col-sm-12"')[1:]:
        t = re.search(r'title="([^"]+)"', bloco)
        u = re.search(r'US\$(?:&nbsp;|\s)*([\d.,]+)', bloco)
        r = re.search(r'R\$\s*([\d.,]+)', bloco)
        a = re.search(r'href="([^"]+)"', bloco)
        i = re.search(r'data-src="([^"]+)"', bloco)
        if not (t and u and casa(t.group(1), f)):
            continue
        out.append({"nome": html.unescape(t.group(1)), "usd": num_br(u.group(1)),
                    "brl": num_br(r.group(1)) if r else None,
                    "link": "https://www.comprasparaguai.com.br" + a.group(1) if a else url,
                    "img": i.group(1) if i else None})
    return out


ML_APP = os.path.join(AQUI, "ml_app.json")      # client_id, client_secret, redirect_uri (secreto)
ML_TOKEN = os.path.join(AQUI, "ml_token.json")  # secreto


def ml_token():
    if not (os.path.exists(ML_APP) and os.path.exists(ML_TOKEN)):
        return None
    app = json.load(open(ML_APP, encoding="utf-8"))
    tok = json.load(open(ML_TOKEN, encoding="utf-8"))
    if tok.get("expira", 0) > time.time() + 120:
        return tok["access_token"]
    dados = urllib.parse.urlencode({"grant_type": "refresh_token", "client_id": app["client_id"],
                                    "client_secret": app["client_secret"], "refresh_token": tok["refresh_token"]}).encode()
    novo = json.loads(baixar("https://api.mercadolibre.com/oauth/token", {"Accept": "application/json",
                             "Content-Type": "application/x-www-form-urlencoded"}, dados))
    novo["expira"] = time.time() + novo.get("expires_in", 21600)
    json.dump(novo, open(ML_TOKEN, "w", encoding="utf-8"))
    return novo["access_token"]


def ml(f, token):
    url = "https://api.mercadolibre.com/sites/MLB/search?limit=50&condition=new&q=" + urllib.parse.quote_plus(f["busca"])
    d = json.loads(baixar(url, {"Authorization": "Bearer " + token}))
    out = []
    for p in d.get("results", []):
        if p.get("condition") != "new" or not casa(p.get("title"), f):
            continue
        out.append({"nome": p["title"], "brl": float(p["price"]), "link": p.get("permalink"),
                    "img": (p.get("thumbnail") or "").replace("http://", "https://")})
    return out


def ml_login():
    app = json.load(open(ML_APP, encoding="utf-8"))
    url = ("https://auth.mercadolivre.com.br/authorization?response_type=code&client_id="
           + app["client_id"] + "&redirect_uri=" + urllib.parse.quote(app["redirect_uri"], safe=""))
    print("1) Abra este link, entre e autorize:\n" + url)
    code = input("2) Cole aqui o código que aparecer na página (começa com TG-): ").strip()
    dados = urllib.parse.urlencode({"grant_type": "authorization_code", "client_id": app["client_id"],
                                    "client_secret": app["client_secret"], "code": code,
                                    "redirect_uri": app["redirect_uri"]}).encode()
    tok = json.loads(baixar("https://api.mercadolibre.com/oauth/token", {"Accept": "application/json",
                            "Content-Type": "application/x-www-form-urlencoded"}, dados))
    tok["expira"] = time.time() + tok.get("expires_in", 21600)
    json.dump(tok, open(ML_TOKEN, "w", encoding="utf-8"))
    print("Mercado Livre conectado ✅")


def dolar():
    try:
        d = json.loads(baixar("https://economia.awesomeapi.com.br/json/last/USD-BRL"))
        return round(float(d["USDBRL"]["bid"]), 4)
    except Exception:
        return None


# ---------- principal ----------
def pesquisar():
    pecas = json.load(open(os.path.join(AQUI, "pecas.json"), encoding="utf-8"))
    cot = dolar()
    try:
        tok = ml_token()
    except Exception as e:
        print("⚠️ Mercado Livre: token falhou:", e)
        tok = None
    res = {}
    for p in pecas:
        res[p["id"]] = {}
        for f in p["fontes"]:
            loja = f["loja"]
            try:
                if loja == "kabum":
                    achados = kabum(f)
                elif loja == "cp":
                    achados = cp(f)
                elif loja == "ml":
                    if not tok:
                        continue
                    achados = ml(f, tok)
            except Exception as e:
                res[p["id"]][loja] = {"erro": str(e)[:200]}
                continue
            if not achados:
                res[p["id"]][loja] = None
                continue
            if loja == "cp":
                melhor = min(achados, key=lambda x: x["usd"])
                if cot and not melhor.get("brl"):
                    melhor["brl"] = round(melhor["usd"] * cot, 2)
            else:
                melhor = min(achados, key=lambda x: x["brl"])
            melhor["ofertas"] = len(achados)
            res[p["id"]][loja] = melhor
            time.sleep(1.5)
    if not cot:  # sem a cotação, usa a conversão do próprio Compras Paraguai
        for pp in res.values():
            r = pp.get("cp")
            if r and r.get("usd") and r.get("brl"):
                cot = round(r["brl"] / r["usd"], 4)
                break
    return pecas, cot, res


def br(v):
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def brl(v):
    return ("−" if v < 0 else "") + "R$ " + br(abs(v))


def usd(v):
    return ("−" if v < 0 else "") + "US$ " + br(abs(v))


def mostrar(pecas, cot, res):
    print(f"💵 Dólar hoje: {brl(cot) if cot else '?'}\n")
    for p in pecas:
        plano = p["plano"]
        pl = (usd(plano) if p["moeda_plano"] == "USD" else brl(plano))
        print(f"{p['emoji']} {p['nome']}  (plano: {pl} · {p['fase']})")
        for loja, r in res[p["id"]].items():
            if r is None:
                print(f"   {LOJAS[loja]:<14} não achei")
            elif "erro" in r:
                print(f"   {LOJAS[loja]:<14} erro: {r['erro'][:80]}")
            else:
                if loja == "cp":
                    dif = r["usd"] - plano if p["moeda_plano"] == "USD" else (r["brl"] or 0) - plano
                    txt = f"{usd(r['usd'])} ({brl(r['brl'])})" if r.get("brl") else usd(r['usd'])
                    d = (f"{'+' if dif > 0 else ''}{usd(dif)}" if p["moeda_plano"] == "USD"
                         else f"{'+' if dif > 0 else ''}{brl(dif)}")
                else:
                    pb = plano * cot if (p["moeda_plano"] == "USD" and cot) else plano
                    dif = r["brl"] - pb
                    txt = brl(r["brl"])
                    d = f"{'+' if dif > 0 else ''}{brl(dif)}"
                seta = "📈" if dif > 0.5 else ("📉" if dif < -0.5 else "➖")
                print(f"   {LOJAS[loja]:<14} {txt:<28} {seta} {d}   {r['nome'][:60]}")
        print()


def gravar(cot, res):
    arq = os.path.join(AQUI, "historico.json")
    hist = json.load(open(arq, encoding="utf-8")) if os.path.exists(arq) else []
    hoje = datetime.date.today().isoformat()
    hist = [h for h in hist if h["data"] != hoje]
    hist.append({"data": hoje, "dolar": cot, "precos": res})
    hist.sort(key=lambda h: h["data"])
    json.dump(hist, open(arq, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ml-login":
        ml_login()
        sys.exit()
    pecas, cot, res = pesquisar()
    mostrar(pecas, cot, res)
    if "--sem-gravar" not in sys.argv:
        gravar(cot, res)
