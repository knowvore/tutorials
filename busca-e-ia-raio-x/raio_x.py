"""Raio-X v1: o que um robô vê numa URL, sem navegador e sem JavaScript.

Para uma URL, mostra o status HTTP, o canonical, o meta robots e o header
X-Robots-Tag, se a URL está no sitemap e se o texto principal chega no HTML.
Usa só a biblioteca padrão do Python.
"""

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

VERSION = "1"
USER_AGENT = "KnowvoreRaioX/1 (+https://knowvore.com)"
TIMEOUT = 10
MAX_BYTES = 5 * 1024 * 1024
MAX_SITEMAPS = 20
MIN_WORDS = 100  # referência didática da aula, não é regra de buscador

SKIPPED_TAGS = {"script", "style", "noscript", "template", "svg", "head"}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "source", "track", "wbr",
}


def fetch(url, timeout=TIMEOUT):
    """Faz uma requisição GET e devolve (status, url_final, headers, corpo)."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(MAX_BYTES)
            return response.status, response.url, dict(response.headers), body
    except urllib.error.HTTPError as error:
        body = error.read(MAX_BYTES) if error.fp else b""
        final_url = getattr(error, "filename", None) or url
        return error.code, final_url, dict(error.headers or {}), body


class PageParser(HTMLParser):
    """Extrai canonical, meta robots, título, h1 e texto visível."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.canonical = None
        self.meta_robots = []
        self.title = ""
        self.h1 = []
        self.words = 0
        self.main_words = 0
        self.has_main = False
        self._skip = 0
        self._main = 0
        self._h1 = 0
        self._h1_text = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = {key: (value or "") for key, value in attrs}
        if tag == "link" and "canonical" in attrs.get("rel", "").lower().split():
            if self.canonical is None:
                self.canonical = attrs.get("href", "").strip()
        elif tag == "meta" and attrs.get("name", "").lower() in ("robots", "googlebot"):
            self.meta_robots.append(attrs.get("content", "").strip())
        elif tag == "title":
            self._in_title = True
        if tag in VOID_TAGS:
            return
        if tag in SKIPPED_TAGS:
            self._skip += 1
        elif tag in ("main", "article"):
            self._main += 1
            self.has_main = True
        elif tag == "h1":
            self._h1 += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in SKIPPED_TAGS and self._skip:
            self._skip -= 1
        elif tag in ("main", "article") and self._main:
            self._main -= 1
        elif tag == "h1" and self._h1:
            self._h1 -= 1
            if not self._h1:
                self.h1.append(" ".join("".join(self._h1_text).split()))
                self._h1_text = []

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._skip:
            return
        count = len(data.split())
        self.words += count
        if self._main:
            self.main_words += count
        if self._h1:
            self._h1_text.append(data)


def parse_html(html):
    parser = PageParser()
    parser.feed(html)
    parser.close()
    return {
        "titulo": " ".join(parser.title.split()),
        "canonical": parser.canonical,
        "meta_robots": parser.meta_robots,
        "h1": [text for text in parser.h1 if text],
        "palavras_visiveis": parser.words,
        "tem_main_ou_article": parser.has_main,
        "palavras_no_main": parser.main_words,
    }


def blocks_indexing(directives):
    """True se alguma diretiva contém noindex ou none."""
    for value in directives:
        for part in value.lower().replace(":", ",").split(","):
            if part.strip() in ("noindex", "none"):
                return True
    return False


def sitemaps_from_robots(text):
    found = []
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key.strip().lower() == "sitemap" and value.strip():
            found.append(value.strip())
    return found


def parse_sitemap(xml_bytes):
    """Devolve (urls, sitemaps_filhos) de um urlset ou sitemapindex."""
    root = ET.fromstring(xml_bytes)
    tag = root.tag.rsplit("}", 1)[-1]
    locs = [
        element.text.strip()
        for element in root.iter()
        if element.tag.rsplit("}", 1)[-1] == "loc" and element.text
    ]
    if tag == "sitemapindex":
        return [], locs
    return locs, []


def same_url(a, b):
    """Compara URLs ignorando só a barra final e o fragmento."""
    def norm(value):
        parts = urllib.parse.urlsplit(value)
        path = parts.path.rstrip("/") or "/"
        return (parts.scheme.lower(), parts.netloc.lower(), path, parts.query)
    return norm(a) == norm(b)


def safe_fetch(fetcher, url, errors):
    try:
        return fetcher(url)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        errors.append(f"{url}: {error}")
        return None, url, {}, b""


def check_sitemap(url, fetcher):
    origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
    result = {"robots_txt": None, "origem": None, "sitemaps_lidos": [],
              "urls_no_sitemap": 0, "url_no_sitemap": False, "erros": []}
    status, _, _, body = safe_fetch(fetcher, origin + "/robots.txt", result["erros"])
    result["robots_txt"] = status
    declared = sitemaps_from_robots(body.decode("utf-8", "replace")) if status == 200 else []
    if declared:
        result["origem"] = "robots.txt"
        queue = declared
    else:
        result["origem"] = "/sitemap.xml"
        queue = [origin + "/sitemap.xml"]
    seen = set()
    while queue and len(seen) < MAX_SITEMAPS:
        sitemap_url = queue.pop(0)
        if sitemap_url in seen:
            continue
        seen.add(sitemap_url)
        status, _, _, body = safe_fetch(fetcher, sitemap_url, result["erros"])
        result["sitemaps_lidos"].append({"url": sitemap_url, "status": status})
        if status != 200:
            continue
        try:
            urls, children = parse_sitemap(body)
        except ET.ParseError as error:
            result["erros"].append(f"{sitemap_url}: XML inválido ({error})")
            continue
        queue.extend(children)
        result["urls_no_sitemap"] += len(urls)
        if any(same_url(url, item) for item in urls):
            result["url_no_sitemap"] = True
    return result


def analyze(url, fetcher=fetch):
    status, final_url, headers, body = fetcher(url)
    headers = {key.lower(): value for key, value in headers.items()}
    content_type = headers.get("content-type", "")
    charset = "utf-8"
    if "charset=" in content_type:
        charset = content_type.split("charset=")[-1].split(";")[0].strip() or charset
    try:
        html = body.decode(charset, "replace")
    except LookupError:
        html = body.decode("utf-8", "replace")
    page = parse_html(html) if "html" in content_type or html.lstrip().startswith("<") else parse_html("")
    x_robots = [headers["x-robots-tag"]] if "x-robots-tag" in headers else []
    canonical = page["canonical"]
    canonical_abs = urllib.parse.urljoin(final_url, canonical) if canonical else None
    return {
        "raio_x": VERSION,
        "url": url,
        "url_final": final_url,
        "status": status,
        "content_type": content_type,
        "canonical": canonical_abs,
        "canonical_e_a_propria_url": bool(canonical_abs) and same_url(canonical_abs, final_url),
        "meta_robots": page["meta_robots"],
        "x_robots_tag": x_robots,
        "bloqueia_indexacao": blocks_indexing(page["meta_robots"] + x_robots),
        "sitemap": check_sitemap(final_url, fetcher),
        "html_sem_js": {
            "titulo": page["titulo"],
            "h1": page["h1"],
            "palavras_visiveis": page["palavras_visiveis"],
            "tem_main_ou_article": page["tem_main_ou_article"],
            "palavras_no_main": page["palavras_no_main"],
        },
    }


def mark(ok):
    return "[ok]  " if ok else "[!!]  "


def render(report):
    page = report["html_sem_js"]
    sitemap = report["sitemap"]
    robots = report["meta_robots"] + report["x_robots_tag"]
    lines = [
        f"Raio-X v{report['raio_x']} · {report['url']}",
        "",
        mark(report["status"] == 200) + f"Status HTTP       {report['status']}",
    ]
    if report["url_final"] != report["url"]:
        lines.append("      " + f"Redirecionou para {report['url_final']}")
    if report["canonical"]:
        same = "a própria URL" if report["canonical_e_a_propria_url"] else "OUTRA URL"
        lines.append(mark(report["canonical_e_a_propria_url"]) +
                     f"Canonical         {same}: {report['canonical']}")
    else:
        lines.append(mark(False) + "Canonical         ausente")
    lines.append(mark(not report["bloqueia_indexacao"]) +
                 "Meta robots       " + (", ".join(report["meta_robots"]) or "ausente (indexação permitida)"))
    lines.append(mark(not report["bloqueia_indexacao"]) +
                 "X-Robots-Tag      " + (", ".join(report["x_robots_tag"]) or "ausente"))
    found = sitemap["url_no_sitemap"]
    lines.append(mark(found) + "Sitemap           " +
                 ("URL encontrada" if found else "URL NÃO encontrada") +
                 f" ({sitemap['urls_no_sitemap']} URLs, via {sitemap['origem']})")
    h1 = page["h1"][0] if page["h1"] else None
    lines.append(mark(bool(h1)) + "H1 no HTML        " + (f"\"{h1}\"" if h1 else "ausente"))
    words = page["palavras_no_main"] if page["tem_main_ou_article"] else page["palavras_visiveis"]
    where = "no <main>" if page["tem_main_ou_article"] else "na página"
    lines.append(mark(words >= MIN_WORDS) + f"Texto sem JS      {words} palavras {where}"
                 f" ({page['palavras_visiveis']} no total)")
    if words < MIN_WORDS:
        lines.append(f"      Pouco texto no HTML entregue (referência da aula: {MIN_WORDS} palavras).")
    for error in sitemap["erros"]:
        lines.append("      " + error)
    if robots and report["bloqueia_indexacao"]:
        lines.append("")
        lines.append("Atenção: há uma diretiva que pede para não indexar esta página.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", help="URL completa, com https://")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    args = parser.parse_args(argv)
    try:
        report = analyze(args.url)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        print(f"Não consegui abrir {args.url}: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
