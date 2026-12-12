# Raio-X v1: what a bot sees on your page

[Leia em português](README.pt-BR.md) · [Busca e IA track on Knowvore](https://knowvore.com/pt-br/trilhas/busca-e-ia/)

Raio-X reads a URL the way a bot without a browser does: one request, no JavaScript. It accompanies the Busca e IA track (in Portuguese) and gains a new check with each lesson. Terminal output is in Portuguese.

Version 1 reports:

- the HTTP status and the final URL after redirects;
- the `canonical` and whether it points to the URL itself;
- `meta robots` and the `X-Robots-Tag` header, flagging `noindex` or `none`;
- whether the URL is in the sitemap, found through `robots.txt` or at `/sitemap.xml`;
- the `h1` and the visible word count in the delivered HTML, without JavaScript.

## Run

Python 3.9 or newer, standard library only.

```bash
python3 raio_x.py https://your-site.com/your-page/
python3 raio_x.py https://your-site.com/your-page/ --json
```

`[ok]` and `[!!]` are prompts to investigate, not grades. The 100-word threshold is a teaching reference, not a search engine rule. Passing every check does not guarantee indexing, citation, or traffic.

## Behavior

One request per resource: the page, `robots.txt`, and each sitemap, up to 20. Timeout is 10 s, and the user agent identifies itself as `KnowvoreRaioX/1 (+https://knowvore.com)`. Use it on sites you own or are allowed to test.

## Tests

The tests use local files in `fixtures/` and make no network requests.

```bash
python3 -m unittest -v test_raio_x
```

Please open an issue with your Python version, command, and output if a result looks wrong.
