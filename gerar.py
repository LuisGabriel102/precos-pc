"""Gera index.html a partir de modelo.html + pecas.json + historico.json."""
import os, json
AQUI = os.path.dirname(os.path.abspath(__file__))
ler = lambda n: open(os.path.join(AQUI, n), encoding="utf-8").read()
pecas = json.loads(ler("pecas.json"))
hist = json.loads(ler("historico.json")) if os.path.exists(os.path.join(AQUI, "historico.json")) else []
seguro = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
html = ler("modelo.html").replace("__PECAS__", seguro(pecas)).replace("__HIST__", seguro(hist))
open(os.path.join(AQUI, "index.html"), "w", encoding="utf-8").write(html)
print("index.html gerado:", len(hist), "dia(s)")
