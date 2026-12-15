# Raio-X v3: o que um robô vê na sua página

[Read in English](README.md) · [Trilha Busca e IA na Knowvore](https://knowvore.com/pt-br/trilhas/busca-e-ia/)

O Raio-X lê uma URL do jeito que um robô sem navegador lê: uma requisição, sem JavaScript. Ele acompanha a trilha Busca e IA e ganha uma verificação nova a cada aula.

O modo padrão (desde a versão 1) mostra:

- o status HTTP e o endereço final, se houver redirecionamento;
- o `canonical` e se ele aponta para a URL final;
- o `meta robots` e o header `X-Robots-Tag`, cada um na sua linha, com alerta para `noindex` ou `none`;
- se a URL final está no sitemap, descoberto pelo `robots.txt` ou em `/sitemap.xml`;
- o `h1` e a contagem de palavras visíveis no HTML entregue, sem JavaScript.

Com `--robots` (versão 2), ele lê o `robots.txt` do site e monta a matriz robô × caminho: para cada robô conhecido de busca, de acesso pedido por usuário e de treinamento, e para cada caminho pedido, diz se está liberado ou bloqueado e qual regra decidiu.

Com `--extrair` (versão 3), ele mostra o texto principal como um agente sem navegador o recebe, com uma só requisição:

- o `<title>` e a contagem de `h1` a `h6`, parágrafos, itens de lista, tabelas e blocos de código;
- o texto de `<main>` ou `<article>` em ordem, como texto simples: títulos com `#`, listas com `-` ou número, tabelas com `|`, código recuado e links como `[texto](URL)`. Sem `<main>`, usa a página sem `nav`, `header`, `footer` e `aside`;
- cada bloco `<script type="application/ld+json">`: se é JSON válido, que `@type` declara e, para `VideoObject`, se faltam as propriedades que o Google lista como obrigatórias (`name`, `thumbnailUrl`, `uploadDate`).

## Rode

Precisa só de Python 3.9 ou mais novo. Baixe [raio_x.py](raio_x.py) e rode na pasta onde salvou o arquivo. A URL precisa começar com `http://` ou `https://`.

```bash
python3 raio_x.py https://seu-site.com/sua-pagina/
python3 raio_x.py https://seu-site.com/sua-pagina/ --json
python3 raio_x.py https://seu-site.com/ --robots --caminho / --caminho /blog/
python3 raio_x.py https://seu-site.com/ --robots-arquivo robots-novo.txt --caminho /
python3 raio_x.py https://seu-site.com/ --robots --json
python3 raio_x.py https://seu-site.com/sua-pagina/ --extrair
python3 raio_x.py https://seu-site.com/sua-pagina/ --extrair --json
```

Sem `--caminho`, o caminho testado é o da URL. `--caminho` aceita caminho (`/blog/`) ou URL completa e pode ser repetido. `--robots-arquivo` lê um `robots.txt` local, sem acessar a rede: serve para testar uma mudança antes de publicar.

`[ok]` e `[!!]` são sinais para investigar, não notas. O limite de 100 palavras é uma referência da aula, não uma regra de buscador. Passar em todos os itens não garante indexação, citação nem tráfego. A checagem de JSON-LD não substitui o Teste de resultados avançados do Google (Rich Results Test): ela só lê a sintaxe, os tipos e as propriedades obrigatórias de `VideoObject`.

## robots.txt: quem pode ler cada caminho (v2)

O Raio-X segue o [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html), o padrão do robots.txt:

- **Grupo.** Vale o grupo com o nome do robô, comparado sem diferenciar maiúsculas. Conta só o token de produto: `User-agent: GPTBot/1.1` vale para `GPTBot`. Vários grupos com o mesmo nome se juntam. Sem grupo próprio, vale o `*`. Sem `*`, não há regra e tudo está liberado. Duas exceções documentadas pelas empresas: o `Applebot` segue o grupo `Googlebot` se não houver um `Applebot`, e o `bingbot` segue o `msnbot` antes do `*`. Nenhum outro robô herda grupo de outro: `Applebot-Extended` não herda de `Applebot`.
- **Regra.** Entre os `Allow` e `Disallow` do grupo que casam com o caminho, vence o mais longo. No empate, `Allow` vence. `Disallow:` vazio não bloqueia nada. O próprio `/robots.txt` está sempre liberado.
- **Caracteres especiais.** `*` casa com qualquer sequência e `$` marca o fim do caminho. A comparação diferencia maiúsculas no caminho e normaliza a codificação: `%7E` e `~` são iguais, `é` e `%C3%A9` também.
- **Resposta HTTP.** Qualquer 2xx é sucesso. 4xx (por exemplo, 404) quer dizer robots.txt indisponível, e o RFC permite acessar tudo. 5xx ou falha de rede quer dizer inalcançável, e o RFC manda tratar tudo como bloqueado. Lê até 500 KiB, o mínimo que o RFC exige de um robô, cortando no fim da última linha inteira; vale também para `--robots-arquivo`. As linhas terminam só em CR, LF ou CRLF. Arquivo que não é UTF-8 é lido com os bytes inválidos trocados, e a saída avisa.

A saída tem uma linha por robô e caminho, com `liberado` ou `BLOQUEADO` e o motivo: o grupo usado, a regra e a linha, ou "nenhuma regra casa".

### Robôs conhecidos

Tokens conferidos nas páginas oficiais em 14/12/2026. A lista está em `BOTS`, no começo da seção v2 do [raio_x.py](raio_x.py).

| Token | Empresa | Categoria | O que a documentação diz | Fonte oficial |
|---|---|---|---|---|
| `Googlebot` | Google | Busca | Rastreador da Busca do Google | [Google, rastreadores comuns](https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers) |
| `bingbot` | Microsoft | Busca | Com grupo `bingbot`, ignora os demais; sem ele, usa o de `msnbot` e depois o `*` | [Bing Webmaster Blog, 03/05/2012](https://blogs.bing.com/webmaster/May-2012/To-crawl-or-not-to-crawl,-that-is-BingBot-s-questi/) (página atual de ajuda do Bing: *não conferido*) |
| `OAI-SearchBot` | OpenAI | Busca | Sites bloqueados não aparecem nas respostas de busca do ChatGPT; links de navegação ainda podem aparecer | [OpenAI, crawlers](https://developers.openai.com/api/docs/bots) |
| `Claude-SearchBot` | Anthropic | Busca | Melhora a qualidade da busca; os robôs da Anthropic respeitam o robots.txt | [Anthropic](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) |
| `PerplexityBot` | Perplexity | Busca | Mostra e linka sites nos resultados; não coleta para treinar modelos | [Perplexity, crawlers](https://docs.perplexity.ai/guides/bots) |
| `Applebot` | Apple | Busca | Busca do Spotlight, Siri e Safari; sem regras para `Applebot`, segue as de `Googlebot`; os dados podem treinar modelos da Apple | [Apple, sobre o Applebot](https://support.apple.com/en-us/119829) |
| `Meta-WebIndexer` | Meta | Busca | Melhora a qualidade e a precisão da busca com IA da Meta; liberar ajuda a Meta a citar e linkar o site | [Meta, web crawlers](https://developers.facebook.com/docs/sharing/webmasters/web-crawlers/) |
| `ChatGPT-User` | OpenAI | Acionado por usuário | Visita pedida por uma pessoa; as regras do robots.txt "may not apply" | [OpenAI, crawlers](https://developers.openai.com/api/docs/bots) |
| `Claude-User` | Anthropic | Acionado por usuário | Busca a página quando alguém pergunta ao Claude; bloquear pode reduzir a visibilidade nas buscas feitas por usuários | [Anthropic](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) |
| `Perplexity-User` | Perplexity | Acionado por usuário | "generally ignores robots.txt rules" | [Perplexity, crawlers](https://docs.perplexity.ai/guides/bots) |
| `meta-externalfetcher` | Meta | Acionado por usuário | Busca links a pedido de uma pessoa, para recursos de agentes; "may bypass robots.txt rules" | [Meta, web crawlers](https://developers.facebook.com/docs/sharing/webmasters/web-crawlers/) |
| `GPTBot` | OpenAI | Treinamento | Disallow indica que o conteúdo não deve ser usado para treinar modelos | [OpenAI, crawlers](https://developers.openai.com/api/docs/bots) |
| `ClaudeBot` | Anthropic | Treinamento | Bloquear exclui o material futuro do site do treinamento; aceita `Crawl-delay` | [Anthropic](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) |
| `Google-Extended` | Google | Treinamento | Token de controle, sem user agent HTTP próprio; não é sinal de ranking nem afeta a inclusão na Busca | [Google, controles de IA generativa](https://developers.google.com/search/docs/fundamentals/gen-ai-controls) e [rastreadores comuns](https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers) |
| `Applebot-Extended` | Apple | Treinamento | Não rastreia; decide se o que o `Applebot` coletou treina modelos; não afeta a busca | [Apple, sobre o Applebot](https://support.apple.com/en-us/119829) |
| `meta-externalagent` | Meta | Treinamento | Treina modelos ou indexa conteúdo para produtos; a Meta guarda o robots.txt por até 24 h | [Meta, web crawlers](https://developers.facebook.com/docs/sharing/webmasters/web-crawlers/) |
| `CCBot` | Common Crawl | Treinamento | A página orienta bloquear com `User-agent: CCBot`. Acervo aberto usado por terceiros, inclusive para IA; as páginas do Common Crawl citam pesquisa, não afirmam treino | [Common Crawl, CCBot](https://commoncrawl.org/ccbot) e [página inicial](https://commoncrawl.org/) |

### O que a matriz não diz

- robots.txt é um pedido, não controle de acesso: o RFC 9309 diz que as regras "are not a form of access authorization". Quem ignora o arquivo continua entrando.
- Liberado não quer dizer que o robô vai visitar, indexar ou citar a página.
- Alguns robôs acionados por usuário dizem que podem não seguir o robots.txt (veja a tabela). A matriz mostra o que o arquivo pede, não o que cada robô faz.
- Bloquear agora não apaga o que já foi coletado ou usado em treinamento.
- Bloqueios feitos por CDN, firewall ou servidor (por exemplo, por user agent ou IP) não aparecem no robots.txt e ficam fora da matriz.
- A tabela de robôs é um retrato de 14/12/2026. As empresas mudam nomes e regras; confira as fontes antes de decidir.

## Diretivas por robô

`<meta name="robots">` e `X-Robots-Tag` sem prefixo valem para todos os robôs. `<meta name="googlebot">`, `<meta name="bingbot">` e headers como `X-Robots-Tag: bingbot: noindex` valem só para o robô citado. O Raio-X mostra "noindex só para bingbot" e não trata isso como bloqueio geral. Headers repetidos são lidos um a um. Um mesmo header com dois robôs na mesma linha não é separado.

## Como ele se comporta

Cada recurso recebe uma requisição: a página, o `robots.txt` e cada sitemap, até 20. Passando disso, os restantes não são lidos e a saída avisa quantos ficaram de fora. Com `--robots`, só o `robots.txt` é pedido; com `--robots-arquivo`, nada é pedido. Com `--extrair`, só a página é pedida. O user agent se identifica como `KnowvoreRaioX/3 (+https://knowvore.com)`. Use em sites seus ou que você tem permissão para testar.

## Limites conhecidos

- O timeout de 10 s vale para cada operação de rede, não para o download inteiro.
- Cada resposta é lida até 5 MiB. Se passar disso, a saída avisa que só o começo foi lido.
- A codificação vem do `charset` do header `Content-Type`. Sem ele, usa UTF-8. O `<meta charset>` não é lido.
- Sitemaps `.gz` não são lidos; a saída avisa.
- No sitemap, só contam os `<loc>` de `<url>` e `<sitemap>` do protocolo. Extensões como `image:loc` ficam de fora.
- No `--robots`, caracteres reservados não são codificados antes da comparação. O RFC 9309 mostra que a regra `/foo/bar?baz=https://foo.bar` deve casar com `/foo/bar?baz=https%3A%2F%2Ffoo.bar`; o Raio-X compara `:` e `/` como estão e não casa esse par. Só caracteres não reservados codificados (`%7E` e `~`) e bytes fora do ASCII são normalizados.
- O texto de `<script>`, `<style>`, `<template>`, `<svg>` e `<noscript>` não entra na contagem. O de `<noscript>` não aparece para quem tem JavaScript, por isso fica de fora. O mesmo vale para a extração.
- A extração não lê atributos como `hidden` ou CSS: texto escondido no HTML aparece na saída, como apareceria para um leitor sem navegador.
- Tabela dentro de tabela vira texto da célula de fora.
- Na extração, a codificação também vem só do `charset` do header `Content-Type`, com UTF-8 se ele faltar; o `<meta charset>` não é lido.

## Testes

Os testes usam arquivos locais em `fixtures/` e não acessam a rede.

```bash
python3 -m unittest -v test_raio_x test_robots
```

Achou um resultado estranho? Abra uma issue com a versão do Python, o comando e a saída.
