# 💸 Preços do PC

Página: https://luisgabriel102.github.io/precos-pc/

- `pecas.json`: as peças, o preço do plano e o que buscar em cada loja. Peça com `"fora_do_total": true` (o SSD SN7100 do Paraguai e as placas 5080, 5090 e Super de 24 GB) aparece na página, mas não entra no total do PC
- Plano de 17/12/2026: só as memórias no Paraguai (plano em dólar); o resto na KaBuM, na Black Friday de nov/27, com o Ryzen 9 9900X, o cooler Deepcool AK620 G2, a placa-mãe Gigabyte B850M Gaming X WiFi6E e 6 ventoinhas Arctic P12 Pro (plano = preço no Pix de 17/12). A página mostra o preço da loja do plano
- `precos.py`: pesquisa KaBuM, Compras Paraguai e Mercado Livre e grava o `historico.json`
- `gerar.py`: monta o `index.html` com os gráficos
- Roda sozinho todo dia às 9h (GitHub Actions). O Mercado Livre só entra quando roda no PC (token fica fora do Git).
