# Raio-X v3: o que um robô vê na sua página

[Read in English](README.md) · [Trilha Busca e IA na Knowvore](https://knowvore.com/pt-br/trilhas/busca-e-ia/)

O Raio-X lê uma URL do jeito que um robô sem navegador lê: uma requisição, sem JavaScript. Ele acompanha a trilha Busca e IA e ganha uma verificação nova a cada aula.

O modo padrão (desde a versão 1) mostra:

- o status HTTP e o endereço final, se houver redirecionamento;
- o `canonical` e se ele aponta para a URL final;
- o `meta robots` e o header `X-Robots-Tag`, cada um na sua linha, com alerta para `noindex` ou `none`;
- se a URL final está no sitemap, descoberto pelo `robots.txt` ou em `/sitemap.xml`;
- o `h1` e a contagem de palavras visíveis no HTML entregue, sem JavaScript.

Com `--extrair` (versão 3), ele mostra o texto principal como um agente sem navegador o recebe, com uma só requisição:

- o `<title>` e a contagem de `h1` a `h6`, parágrafos, itens de lista, tabelas e blocos de código;
- o texto de `<main>` ou `<article>` em ordem, como texto simples: títulos com `#`, listas com `-` ou número, tabelas com `|`, código recuado e links como `[texto](URL)`. Sem `<main>`, usa a página sem `nav`, `header`, `footer` e `aside`;
- cada bloco `<script type="application/ld+json">`: se é JSON válido, que `@type` declara e, para `VideoObject`, se faltam as propriedades que o Google lista como obrigatórias (`name`, `thumbnailUrl`, `uploadDate`).

## Rode

Precisa só de Python 3.9 ou mais novo. Baixe [raio_x.py](raio_x.py) e rode na pasta onde salvou o arquivo. A URL precisa começar com `http://` ou `https://`.

```bash
python3 raio_x.py https://seu-site.com/sua-pagina/
python3 raio_x.py https://seu-site.com/sua-pagina/ --json
python3 raio_x.py https://seu-site.com/sua-pagina/ --extrair
python3 raio_x.py https://seu-site.com/sua-pagina/ --extrair --json
```

`[ok]` e `[!!]` são sinais para investigar, não notas. O limite de 100 palavras é uma referência da aula, não uma regra de buscador. Passar em todos os itens não garante indexação, citação nem tráfego. A checagem de JSON-LD não substitui o Teste de resultados avançados do Google (Rich Results Test): ela só lê a sintaxe, os tipos e as propriedades obrigatórias de `VideoObject`.

## Diretivas por robô

`<meta name="robots">` e `X-Robots-Tag` sem prefixo valem para todos os robôs. `<meta name="googlebot">`, `<meta name="bingbot">` e headers como `X-Robots-Tag: bingbot: noindex` valem só para o robô citado. O Raio-X mostra "noindex só para bingbot" e não trata isso como bloqueio geral. Headers repetidos são lidos um a um. Um mesmo header com dois robôs na mesma linha não é separado.

## Como ele se comporta

Cada recurso recebe uma requisição: a página, o `robots.txt` e cada sitemap, até 20. Passando disso, os restantes não são lidos e a saída avisa quantos ficaram de fora. Com `--extrair`, só a página é pedida. O user agent se identifica como `KnowvoreRaioX/3 (+https://knowvore.com)`. Use em sites seus ou que você tem permissão para testar.

## Limites conhecidos

- O timeout de 10 s vale para cada operação de rede, não para o download inteiro.
- Cada resposta é lida até 5 MiB. Se passar disso, a saída avisa que só o começo foi lido.
- A codificação vem do `charset` do header `Content-Type`. Sem ele, usa UTF-8. O `<meta charset>` não é lido.
- Sitemaps `.gz` não são lidos; a saída avisa.
- No sitemap, só contam os `<loc>` de `<url>` e `<sitemap>` do protocolo. Extensões como `image:loc` ficam de fora.
- O texto de `<script>`, `<style>`, `<template>`, `<svg>` e `<noscript>` não entra na contagem. O de `<noscript>` não aparece para quem tem JavaScript, por isso fica de fora. O mesmo vale para a extração.
- A extração não lê atributos como `hidden` ou CSS: texto escondido no HTML aparece na saída, como apareceria para um leitor sem navegador.
- Tabela dentro de tabela vira texto da célula de fora.
- Na extração, a codificação também vem só do `charset` do header `Content-Type`, com UTF-8 se ele faltar; o `<meta charset>` não é lido.

## Testes

Os testes usam arquivos locais em `fixtures/` e não acessam a rede.

```bash
python3 -m unittest -v test_raio_x
```

Achou um resultado estranho? Abra uma issue com a versão do Python, o comando e a saída.
