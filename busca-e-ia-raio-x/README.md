# Raio-X v3: what a bot sees on your page

[Leia em português](README.pt-BR.md) · [Busca e IA track on Knowvore](https://knowvore.com/pt-br/trilhas/busca-e-ia/)

Raio-X reads a URL the way a bot without a browser does: one request, no JavaScript. It accompanies the Busca e IA track (in Portuguese) and gains a new check with each lesson. Terminal output is in Portuguese.

The default mode (since version 1) reports:

- the HTTP status and the final URL after redirects;
- the `canonical` and whether it points to the final URL;
- `meta robots` and the `X-Robots-Tag` header, each on its own line, flagging `noindex` or `none`;
- whether the final URL is in the sitemap, found through `robots.txt` or at `/sitemap.xml`;
- the `h1` and the visible word count in the delivered HTML, without JavaScript.

With `--robots` (version 2), it reads the site's `robots.txt` and builds a bot × path matrix: for each known search, user-triggered and training bot, and for each requested path, it says whether the path is allowed or blocked and which rule decided.

With `--extrair` (version 3), it shows the main text as an agent without a browser receives it, in a single request:

- the `<title>` and counts of `h1` to `h6`, paragraphs, list items, tables, and code blocks;
- the text of `<main>` or `<article>` in order, as plain text: headings with `#`, lists with `-` or numbers, tables with `|`, indented code, and links as `[text](URL)`. Without `<main>`, it uses the page minus `nav`, `header`, `footer`, and `aside`;
- each `<script type="application/ld+json">` block: whether it is valid JSON, which `@type` it declares and, for `VideoObject`, whether the properties Google lists as required (`name`, `thumbnailUrl`, `uploadDate`) are missing.

## Run

Python 3.9 or newer, standard library only. The URL must start with `http://` or `https://`.

```bash
python3 raio_x.py https://your-site.com/your-page/
python3 raio_x.py https://your-site.com/your-page/ --json
python3 raio_x.py https://your-site.com/ --robots --caminho / --caminho /blog/
python3 raio_x.py https://your-site.com/ --robots-arquivo new-robots.txt --caminho /
python3 raio_x.py https://your-site.com/ --robots --json
python3 raio_x.py https://your-site.com/your-page/ --extrair
python3 raio_x.py https://your-site.com/your-page/ --extrair --json
```

Without `--caminho` (path), the URL's own path is tested. `--caminho` takes a path (`/blog/`) or a full URL and can be repeated. `--robots-arquivo` reads a local `robots.txt` without any network request, so you can test a change before publishing it.

`[ok]` and `[!!]` are prompts to investigate, not grades. The 100-word threshold is a teaching reference, not a search engine rule. Passing every check does not guarantee indexing, citation, or traffic. The JSON-LD check does not replace Google's Rich Results Test: it only reads syntax, types, and the required `VideoObject` properties.

## robots.txt: who may read each path (v2)

Raio-X follows [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html), the robots.txt standard:

- **Group.** The group named after the bot applies, compared case-insensitively. Only the product token counts: `User-agent: GPTBot/1.1` applies to `GPTBot`. Several groups with the same name are merged. Without its own group, the bot uses `*`. Without `*`, there are no rules and everything is allowed. Two exceptions documented by the companies: `Applebot` follows the `Googlebot` group when there is no `Applebot` group, and `bingbot` follows `msnbot` before `*`. No other bot inherits a group: `Applebot-Extended` does not inherit from `Applebot`.
- **Rule.** Among the group's matching `Allow` and `Disallow` rules, the longest wins. On a tie, `Allow` wins. An empty `Disallow:` blocks nothing. `/robots.txt` itself is always allowed.
- **Special characters.** `*` matches any sequence and `$` anchors the end of the path. Path matching is case-sensitive and percent-encoding is normalized: `%7E` equals `~`, and `é` equals `%C3%A9`.
- **HTTP response.** Any 2xx is success. A 4xx (for example 404) means robots.txt is unavailable, and the RFC allows crawling everything. A 5xx or network failure means unreachable, and the RFC requires treating everything as disallowed. Up to 500 KiB is parsed, the minimum the RFC requires, cut at the end of the last complete line; this also applies to `--robots-arquivo`. Lines end only at CR, LF or CRLF. A file that is not UTF-8 is read with invalid bytes replaced, and the output warns.

Each output line is one bot and path, with `liberado` (allowed) or `BLOQUEADO` (blocked) and the reason: the group, the rule and its line, or "nenhuma regra casa" (no rule matches).

### Known bots

Tokens checked on the official pages on 2026-12-14. The list lives in `BOTS`, at the start of the v2 section of [raio_x.py](raio_x.py).

| Token | Company | Category | What the documentation says | Official source |
|---|---|---|---|---|
| `Googlebot` | Google | Search | Google Search crawler | [Google, common crawlers](https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers) |
| `bingbot` | Microsoft | Search | With a `bingbot` group, ignores the others; without it, uses `msnbot`, then `*` | [Bing Webmaster Blog, 2012-05-03](https://blogs.bing.com/webmaster/May-2012/To-crawl-or-not-to-crawl,-that-is-BingBot-s-questi/) (current Bing help page: *not checked*) |
| `OAI-SearchBot` | OpenAI | Search | Opted-out sites are not shown in ChatGPT search answers; navigational links may still appear | [OpenAI, crawlers](https://developers.openai.com/api/docs/bots) |
| `Claude-SearchBot` | Anthropic | Search | Improves search quality; Anthropic's bots honor robots.txt | [Anthropic](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) |
| `PerplexityBot` | Perplexity | Search | Surfaces and links sites in results; not used for training foundation models | [Perplexity, crawlers](https://docs.perplexity.ai/guides/bots) |
| `Applebot` | Apple | Search | Spotlight, Siri and Safari search; with no `Applebot` rules, follows `Googlebot` rules; data may train Apple models | [Apple, about Applebot](https://support.apple.com/en-us/119829) |
| `Meta-WebIndexer` | Meta | Search | Improves the quality and accuracy of Meta AI search results; allowing it helps Meta cite and link the site | [Meta, web crawlers](https://developers.facebook.com/docs/sharing/webmasters/web-crawlers/) |
| `ChatGPT-User` | OpenAI | User-triggered | User-requested visits; robots.txt rules "may not apply" | [OpenAI, crawlers](https://developers.openai.com/api/docs/bots) |
| `Claude-User` | Anthropic | User-triggered | Fetches pages when someone asks Claude; blocking may reduce visibility in user-directed search | [Anthropic](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) |
| `Perplexity-User` | Perplexity | User-triggered | "generally ignores robots.txt rules" | [Perplexity, crawlers](https://docs.perplexity.ai/guides/bots) |
| `meta-externalfetcher` | Meta | User-triggered | Fetches links at a user's request for agentic features; "may bypass robots.txt rules" | [Meta, web crawlers](https://developers.facebook.com/docs/sharing/webmasters/web-crawlers/) |
| `GPTBot` | OpenAI | Training | Disallow signals the content should not be used to train models | [OpenAI, crawlers](https://developers.openai.com/api/docs/bots) |
| `ClaudeBot` | Anthropic | Training | Blocking excludes the site's future materials from training; supports `Crawl-delay` | [Anthropic](https://support.claude.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler) |
| `Google-Extended` | Google | Training | Control token with no HTTP user agent of its own; not a Search ranking signal and does not affect Search inclusion | [Google, generative AI controls](https://developers.google.com/search/docs/fundamentals/gen-ai-controls) and [common crawlers](https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers) |
| `Applebot-Extended` | Apple | Training | Does not crawl; decides whether what `Applebot` collected trains models; does not affect search | [Apple, about Applebot](https://support.apple.com/en-us/119829) |
| `meta-externalagent` | Meta | Training | Trains AI models or indexes content for products; Meta may cache robots.txt for up to 24 h | [Meta, web crawlers](https://developers.facebook.com/docs/sharing/webmasters/web-crawlers/) |
| `CCBot` | Common Crawl | Training | The page says to block with `User-agent: CCBot`. Open corpus used by third parties, including for AI; Common Crawl's pages cite research and do not state training | [Common Crawl, CCBot](https://commoncrawl.org/ccbot) and [home page](https://commoncrawl.org/) |

### What the matrix does not tell you

- robots.txt is a request, not access control: RFC 9309 says the rules "are not a form of access authorization". Bots that ignore the file still get in.
- Allowed does not mean the bot will visit, index or cite the page.
- Some user-triggered bots say they may not follow robots.txt (see the table). The matrix shows what the file asks for, not what each bot does.
- Blocking now does not delete what was already collected or used for training.
- Blocks applied by a CDN, firewall or server (by user agent or IP, for example) are not in robots.txt and stay outside the matrix.
- The bot table is a snapshot from 2026-12-14. Companies change names and rules; check the sources before deciding.

## Per-bot directives

`<meta name="robots">` and an unprefixed `X-Robots-Tag` apply to every bot. `<meta name="googlebot">`, `<meta name="bingbot">` and headers such as `X-Robots-Tag: bingbot: noindex` apply only to the named bot; Raio-X reports them as "noindex só para bingbot", not as a general block. Repeated headers are read one by one. A single header value naming two bots is not split.

## Behavior

One request per resource: the page, `robots.txt`, and each sitemap, up to 20. Beyond that, the rest are skipped and the output says how many. With `--robots`, only `robots.txt` is requested; with `--robots-arquivo`, nothing is. With `--extrair`, only the page is requested. The user agent identifies itself as `KnowvoreRaioX/3 (+https://knowvore.com)`. Use it on sites you own or are allowed to test.

## Known limits

- The 10 s timeout applies to each socket operation, not to the whole download.
- Each response is read up to 5 MiB; beyond that, the output warns that only the beginning was read.
- Encoding comes from the `charset` in `Content-Type`, falling back to UTF-8. `<meta charset>` is not read.
- `.gz` sitemaps are not read; the output warns.
- In sitemaps, only `<loc>` inside protocol `<url>` and `<sitemap>` elements counts. Extensions such as `image:loc` are ignored.
- In `--robots`, reserved characters are not percent-encoded before comparison. RFC 9309 shows the rule `/foo/bar?baz=https://foo.bar` matching `/foo/bar?baz=https%3A%2F%2Ffoo.bar`; Raio-X compares `:` and `/` as written and does not match that pair. Only encoded unreserved characters (`%7E` and `~`) and non-ASCII bytes are normalized.
- Text inside `<script>`, `<style>`, `<template>`, `<svg>`, and `<noscript>` is not counted, in the default mode or in extraction.
- Extraction does not read `hidden` attributes or CSS: text hidden in the HTML shows up, as it would for a reader without a browser.
- A table nested in a table becomes text of the outer cell.
- Extraction also takes the encoding only from the `Content-Type` `charset`, falling back to UTF-8; `<meta charset>` is not read.

## Tests

The tests use local files in `fixtures/` and make no network requests.

```bash
python3 -m unittest -v test_raio_x test_robots
```

Please open an issue with your Python version, command, and output if a result looks wrong.
