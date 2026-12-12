# Raio-X v1: o que um robô vê na sua página

[Read in English](README.md) · [Trilha Busca e IA na Knowvore](https://knowvore.com/pt-br/trilhas/busca-e-ia/)

O Raio-X lê uma URL do jeito que um robô sem navegador lê: uma requisição, sem JavaScript. Ele acompanha a trilha Busca e IA e ganha uma verificação nova a cada aula.

A versão 1 mostra:

- o status HTTP e o endereço final, se houver redirecionamento;
- o `canonical` e se ele aponta para a própria URL;
- o `meta robots` e o header `X-Robots-Tag`, com alerta para `noindex` ou `none`;
- se a URL está no sitemap, descoberto pelo `robots.txt` ou em `/sitemap.xml`;
- o `h1` e a contagem de palavras visíveis no HTML entregue, sem JavaScript.

## Rode

Precisa só de Python 3.9 ou mais novo. Baixe [raio_x.py](raio_x.py) e rode na pasta onde salvou o arquivo.

```bash
python3 raio_x.py https://seu-site.com/sua-pagina/
python3 raio_x.py https://seu-site.com/sua-pagina/ --json
```

`[ok]` e `[!!]` são sinais para investigar, não notas. O limite de 100 palavras é uma referência da aula, não uma regra de buscador. Passar em todos os itens não garante indexação, citação nem tráfego.

## Como ele se comporta

Cada recurso recebe uma requisição: a página, o `robots.txt` e cada sitemap, até 20. O timeout é de 10 s, e o user agent se identifica como `KnowvoreRaioX/1 (+https://knowvore.com)`. Use em sites seus ou que você tem permissão para testar.

## Testes

Os testes usam arquivos locais em `fixtures/` e não acessam a rede.

```bash
python3 -m unittest -v test_raio_x
```

Achou um resultado estranho? Abra uma issue com a versão do Python, o comando e a saída.
