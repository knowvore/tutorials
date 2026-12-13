# Raio-X v3: what a bot sees on your page

[Leia em português](README.pt-BR.md) · [Busca e IA track on Knowvore](https://knowvore.com/pt-br/trilhas/busca-e-ia/)

Raio-X reads a URL the way a bot without a browser does: one request, no JavaScript. It accompanies the Busca e IA track (in Portuguese) and gains a new check with each lesson. Terminal output is in Portuguese.

The default mode (since version 1) reports:

- the HTTP status and the final URL after redirects;
- the `canonical` and whether it points to the final URL;
- `meta robots` and the `X-Robots-Tag` header, each on its own line, flagging `noindex` or `none`;
- whether the final URL is in the sitemap, found through `robots.txt` or at `/sitemap.xml`;
- the `h1` and the visible word count in the delivered HTML, without JavaScript.

With `--extrair` (version 3), it shows the main text as an agent without a browser receives it, in a single request:

- the `<title>` and counts of `h1` to `h6`, paragraphs, list items, tables, and code blocks;
- the text of `<main>` or `<article>` in order, as plain text: headings with `#`, lists with `-` or numbers, tables with `|`, indented code, and links as `[text](URL)`. Without `<main>`, it uses the page minus `nav`, `header`, `footer`, and `aside`;
- each `<script type="application/ld+json">` block: whether it is valid JSON, which `@type` it declares and, for `VideoObject`, whether the properties Google lists as required (`name`, `thumbnailUrl`, `uploadDate`) are missing.

## Run

Python 3.9 or newer, standard library only. The URL must start with `http://` or `https://`.

```bash
python3 raio_x.py https://your-site.com/your-page/
python3 raio_x.py https://your-site.com/your-page/ --json
python3 raio_x.py https://your-site.com/your-page/ --extrair
python3 raio_x.py https://your-site.com/your-page/ --extrair --json
```

`[ok]` and `[!!]` are prompts to investigate, not grades. The 100-word threshold is a teaching reference, not a search engine rule. Passing every check does not guarantee indexing, citation, or traffic. The JSON-LD check does not replace Google's Rich Results Test: it only reads syntax, types, and the required `VideoObject` properties.

## Per-bot directives

`<meta name="robots">` and an unprefixed `X-Robots-Tag` apply to every bot. `<meta name="googlebot">`, `<meta name="bingbot">` and headers such as `X-Robots-Tag: bingbot: noindex` apply only to the named bot; Raio-X reports them as "noindex só para bingbot", not as a general block. Repeated headers are read one by one. A single header value naming two bots is not split.

## Behavior

One request per resource: the page, `robots.txt`, and each sitemap, up to 20. Beyond that, the rest are skipped and the output says how many. With `--extrair`, only the page is requested. The user agent identifies itself as `KnowvoreRaioX/3 (+https://knowvore.com)`. Use it on sites you own or are allowed to test.

## Known limits

- The 10 s timeout applies to each socket operation, not to the whole download.
- Each response is read up to 5 MiB; beyond that, the output warns that only the beginning was read.
- Encoding comes from the `charset` in `Content-Type`, falling back to UTF-8. `<meta charset>` is not read.
- `.gz` sitemaps are not read; the output warns.
- In sitemaps, only `<loc>` inside protocol `<url>` and `<sitemap>` elements counts. Extensions such as `image:loc` are ignored.
- Text inside `<script>`, `<style>`, `<template>`, `<svg>`, and `<noscript>` is not counted, in either mode.
- Extraction does not read `hidden` attributes or CSS: text hidden in the HTML shows up, as it would for a reader without a browser.
- A table nested in a table becomes text of the outer cell.
- Extraction also takes the encoding only from the `Content-Type` `charset`, falling back to UTF-8; `<meta charset>` is not read.

## Tests

The tests use local files in `fixtures/` and make no network requests.

```bash
python3 -m unittest -v test_raio_x
```

Please open an issue with your Python version, command, and output if a result looks wrong.
