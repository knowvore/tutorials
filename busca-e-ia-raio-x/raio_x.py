"""Raio-X v3: o que um robô vê numa URL, sem navegador e sem JavaScript.

Para uma URL, mostra o status HTTP, o canonical, o meta robots e o header
X-Robots-Tag, se a URL está no sitemap e se o texto principal chega no HTML.
Com --extrair, mostra o texto principal como um agente sem navegador o
recebe: título, h1/h2, parágrafos, listas, tabelas e o JSON-LD da página.
Usa só a biblioteca padrão do Python.
"""

import argparse
import http.client
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

VERSION = "3"
USER_AGENT = "KnowvoreRaioX/3 (+https://knowvore.com)"
TIMEOUT = 10  # segundos por operação de socket, não pelo download inteiro
MAX_BYTES = 5 * 1024 * 1024
MAX_SITEMAPS = 20
MIN_WORDS = 100  # referência didática da aula, não é regra de buscador
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

NETWORK_ERRORS = (urllib.error.URLError, http.client.HTTPException,
                  TimeoutError, OSError, ValueError)
SKIPPED_TAGS = {"script", "style", "noscript", "template", "svg"}
HEAD_TAGS = {"title", "meta", "link", "style", "script", "base", "noscript", "template"}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "source", "track", "wbr",
}
# Diretivas que usam dois-pontos e não são prefixo de robô.
VALUED_DIRECTIVES = {"max-snippet", "max-image-preview", "max-video-preview",
                     "unavailable_after"}


def is_http_url(url):
    parts = urllib.parse.urlsplit(url)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def fetch(url, timeout=TIMEOUT):
    """GET em url. Devolve (status, url_final, headers, corpo).

    headers é uma lista de pares (nome, valor) e preserva headers repetidos.
    O corpo é lido até MAX_BYTES + 1 para que o chamador saiba se cortou.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(MAX_BYTES + 1)
            return response.status, response.url, list(response.headers.items()), body
    except urllib.error.HTTPError as error:
        body = error.read(MAX_BYTES + 1) if error.fp else b""
        final_url = getattr(error, "filename", None) or url
        headers = list(error.headers.items()) if error.headers else []
        return error.code, final_url, headers, body


def header_values(headers, name):
    """Todos os valores de um header, de uma lista de pares ou de um dict."""
    pairs = headers.items() if isinstance(headers, dict) else headers
    return [value for key, value in pairs if key.lower() == name.lower()]


def truncate(body):
    """Devolve (corpo, cortado) respeitando MAX_BYTES."""
    if len(body) > MAX_BYTES:
        return body[:MAX_BYTES], True
    return body, False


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
        self._svg = 0
        self._main = 0
        self._h1 = 0
        self._h1_text = []
        self._in_title = False
        self._in_head = False

    def handle_starttag(self, tag, attrs):
        attrs = {key: (value or "") for key, value in attrs}
        if tag == "head":
            self._in_head = True
            return
        if tag == "body" or tag not in HEAD_TAGS:
            # <head> sem fechamento termina quando aparece conteúdo de corpo.
            self._in_head = False
        if tag == "link" and "canonical" in attrs.get("rel", "").lower().split():
            if self.canonical is None:
                self.canonical = attrs.get("href", "").strip()
        elif tag == "meta" and attrs.get("name", "").lower() in ("robots", "googlebot", "bingbot"):
            self.meta_robots.append((attrs["name"].lower(), attrs.get("content", "").strip()))
        elif tag == "title" and not self._svg:
            self._in_title = True
        if tag in VOID_TAGS:
            return
        if tag == "svg":
            self._svg += 1
        if tag in SKIPPED_TAGS:
            self._skip += 1
        elif tag in ("main", "article"):
            self._main += 1
            self.has_main = True
        elif tag == "h1":
            self._h1 += 1

    def handle_endtag(self, tag):
        if tag == "head":
            self._in_head = False
        if tag == "title":
            self._in_title = False
        if tag == "svg" and self._svg:
            self._svg -= 1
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
            return
        if self._skip or self._in_head:
            return
        count = len(data.split())
        self.words += count
        if self._main:
            self.main_words += count
        if self._h1:
            self._h1_text.append(data)

    def close(self):
        super().close()
        if self._h1_text:
            self.h1.append(" ".join("".join(self._h1_text).split()))
            self._h1_text = []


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


def parse_directives(value, robot="*"):
    """Separa 'googlebot: noindex, nofollow' em (robô, [diretivas])."""
    head, sep, rest = value.partition(":")
    name = head.strip().lower()
    if sep and name and " " not in name and "," not in name and name not in VALUED_DIRECTIVES:
        robot, value = name, rest
    return robot, [part.strip().lower() for part in value.split(",") if part.strip()]


def indexing_blocks(meta, headers):
    """Devolve a lista de robôs para os quais há noindex ou none.

    '*' significa todos os robôs (meta name=robots ou header sem prefixo).
    """
    blocked = []
    entries = [("*" if name == "robots" else name, content) for name, content in meta]
    entries += [("*", value) for value in headers]
    for default_robot, value in entries:
        robot, directives = parse_directives(value, default_robot)
        if ("noindex" in directives or "none" in directives) and robot not in blocked:
            blocked.append(robot)
    return blocked


def sitemaps_from_robots(text):
    found = []
    for line in text.splitlines():
        key, _, value = line.partition(":")
        value = value.split("#", 1)[0].strip()
        if key.strip().lower() == "sitemap" and is_http_url(value):
            found.append(value)
    return found


def parse_sitemap(xml_bytes):
    """Devolve (urls, sitemaps_filhos) de um urlset ou sitemapindex.

    Só conta <loc> filho direto de <url> ou <sitemap> no namespace do
    protocolo, ignorando extensões como image:loc.
    """
    root = ET.fromstring(xml_bytes)
    ns = SITEMAP_NS if root.tag.startswith(SITEMAP_NS) else ""
    if root.tag == ns + "sitemapindex":
        item = "sitemap"
    elif root.tag == ns + "urlset":
        item = "url"
    else:
        raise ValueError(f"raiz inesperada {root.tag}")
    locs = []
    for element in root.findall(ns + item):
        loc = element.find(ns + "loc")
        if loc is not None and loc.text and loc.text.strip():
            locs.append(loc.text.strip())
    if item == "sitemap":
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
    except NETWORK_ERRORS as error:
        errors.append(f"{url}: {error}")
        return None, url, [], b""


def check_sitemap(url, fetcher):
    origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
    result = {"robots_txt": None, "origem": None, "sitemaps_lidos": [],
              "urls_no_sitemap": 0, "url_no_sitemap": False, "erros": []}
    errors = result["erros"]
    status, _, _, body = safe_fetch(fetcher, origin + "/robots.txt", errors)
    result["robots_txt"] = status
    declared = sitemaps_from_robots(body.decode("utf-8", "replace")) if status == 200 else []
    if declared:
        result["origem"] = "robots.txt"
        queue = declared
    else:
        result["origem"] = "/sitemap.xml"
        queue = [origin + "/sitemap.xml"]
    seen = set()
    while queue:
        sitemap_url = queue.pop(0)
        if sitemap_url in seen:
            continue
        if len(seen) >= MAX_SITEMAPS:
            pending = len({item for item in queue + [sitemap_url] if item not in seen})
            errors.append(f"limite de {MAX_SITEMAPS} sitemaps atingido; {pending} não lidos")
            break
        seen.add(sitemap_url)
        if urllib.parse.urlsplit(sitemap_url).path.endswith(".gz"):
            errors.append(f"{sitemap_url}: sitemap .gz não é suportado nesta versão")
            continue
        status, _, _, body = safe_fetch(fetcher, sitemap_url, errors)
        result["sitemaps_lidos"].append({"url": sitemap_url, "status": status})
        if status != 200:
            continue
        body, cut = truncate(body)
        if cut:
            errors.append(f"{sitemap_url}: maior que {MAX_BYTES} bytes, lido só o começo")
        try:
            urls, children = parse_sitemap(body)
        except (ET.ParseError, ValueError) as error:
            errors.append(f"{sitemap_url}: XML inválido ({error})")
            continue
        queue.extend(child for child in children if is_http_url(child))
        result["urls_no_sitemap"] += len(urls)
        if any(same_url(url, item) for item in urls):
            result["url_no_sitemap"] = True
    return result


def analyze(url, fetcher=None):
    fetcher = fetcher or fetch
    status, final_url, headers, body = fetcher(url)
    body, cut = truncate(body)
    content_type = (header_values(headers, "content-type") or [""])[0]
    charset = "utf-8"
    if "charset=" in content_type:
        charset = content_type.split("charset=")[-1].split(";")[0].strip() or charset
    try:
        html = body.decode(charset, "replace")
    except LookupError:
        html = body.decode("utf-8", "replace")
    page = parse_html(html)
    x_robots = header_values(headers, "x-robots-tag")
    meta_blocks = indexing_blocks(page["meta_robots"], [])
    header_blocks = indexing_blocks([], x_robots)
    canonical = page["canonical"]
    canonical_abs = urllib.parse.urljoin(final_url, canonical) if canonical else None
    return {
        "raio_x": VERSION,
        "url": url,
        "url_final": final_url,
        "status": status,
        "content_type": content_type,
        "html_cortado": cut,
        "canonical": canonical_abs,
        "canonical_e_a_propria_url": bool(canonical_abs) and same_url(canonical_abs, final_url),
        "meta_robots": [f"{name}: {content}" for name, content in page["meta_robots"]],
        "x_robots_tag": x_robots,
        "noindex_meta": meta_blocks,
        "noindex_header": header_blocks,
        "bloqueia_indexacao": "*" in meta_blocks or "*" in header_blocks,
        "sitemap": check_sitemap(final_url, fetcher),
        "html_sem_js": {
            "titulo": page["titulo"],
            "h1": page["h1"],
            "palavras_visiveis": page["palavras_visiveis"],
            "tem_main_ou_article": page["tem_main_ou_article"],
            "palavras_no_main": page["palavras_no_main"],
        },
    }


# --- Extração (v3): o texto como um agente sem navegador recebe -------------

HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
# Tags que começam ou terminam um bloco de texto na extração.
BLOCK_TAGS = HEADING_TAGS | {
    "p", "div", "section", "article", "main", "header", "footer", "aside", "nav",
    "blockquote", "figure", "figcaption", "pre", "ul", "ol", "li", "dl", "dt", "dd",
    "details", "summary", "table", "caption", "form", "address", "hr",
}
# Fora de <main>/<article>, estas regiões costumam ser navegação, não conteúdo.
CHROME_TAGS = {"nav", "header", "footer", "aside"}
# Propriedades obrigatórias segundo os guias do Google para cada tipo.
JSONLD_REQUIRED = {"VideoObject": ("name", "thumbnailUrl", "uploadDate")}


class ExtractParser(HTMLParser):
    """Separa o HTML em blocos: títulos (h1 a h6), parágrafos, itens de lista,
    tabelas e blocos de código.

    Guarda os blocos de <main>/<article> e, à parte, os da página inteira
    sem nav/header/footer/aside, usados quando não há <main> nem <article>.
    Links http(s) viram [texto](URL), para a fonte não se perder do trecho.
    Também guarda o conteúdo de cada <script type="application/ld+json">.
    """

    def __init__(self, base_url=""):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title = ""
        self.main_blocks = []
        self.body_blocks = []
        self.jsonld = []
        self.has_main = False
        self._in_title = False
        self._in_head = False
        self._skip = 0
        self._svg = 0
        self._main = 0
        self._chrome = 0
        self._jsonld = None
        self._buffer = []
        self._heading = None
        self._lists = []  # pilha de [tag, itens vistos]
        self._items = []  # pilha de (profundidade da lista, marcador) dos <li> abertos
        self._pre = 0
        self._table = 0
        self._rows = []
        self._row = None
        self._cell = None
        self._link = None  # (href, buffer, posição onde o texto do link começa)

    def _target(self):
        return self._cell if self._table and self._cell is not None else self._buffer

    def _start_link(self, href):
        url = urllib.parse.urljoin(self.base_url, href.strip()) if href.strip() else ""
        if is_http_url(url) and not href.strip().startswith("#"):
            buffer = self._target()
            self._link = (url, buffer, len(buffer))

    def _end_link(self):
        if self._link is None:
            return
        url, buffer, start = self._link
        self._link = None
        if buffer is not self._target() or start > len(buffer):
            return  # o bloco já foi fechado no meio do link
        raw = "".join(buffer[start:])
        text = " ".join(raw.split())
        if text:
            lead = " " if raw[:1].isspace() else ""
            trail = " " if raw[-1:].isspace() else ""
            buffer[start:] = [f"{lead}[{text}]({url}){trail}"]

    def _emit(self, block):
        if self._main:
            self.main_blocks.append(block)
        if self._main or not self._chrome:
            self.body_blocks.append(block)

    def _flush(self):
        raw = "".join(self._buffer)
        self._buffer = []
        text = raw.strip("\n").rstrip() if self._pre else " ".join(raw.split())
        if not text:
            return
        if self._heading:
            block = {"tipo": self._heading, "texto": text}
        elif self._items:
            block = {"tipo": "li", "nivel": len(self._lists), "marcador": self._items[-1][1],
                     "texto": text}
        else:
            block = {"tipo": "pre" if self._pre else "p", "texto": text}
        self._emit(block)

    def handle_starttag(self, tag, attrs):
        attrs = {key: (value or "") for key, value in attrs}
        if tag == "head":
            self._in_head = True
            return
        if tag == "body" or tag not in HEAD_TAGS:
            self._in_head = False
        if tag == "title" and not self._svg:
            self._in_title = True
        if tag == "script" and \
                attrs.get("type", "").split(";")[0].strip().lower() == "application/ld+json":
            self._jsonld = []
        if tag == "svg":
            self._svg += 1
        if tag in SKIPPED_TAGS:
            self._skip += 1
            return
        if self._skip or self._in_head:
            return
        if tag == "br":
            # quebra de linha dentro do bloco, não um bloco novo
            self._target().append("\n" if self._pre else " ")
            return
        if tag in VOID_TAGS:
            return
        if tag == "a":
            self._start_link(attrs.get("href", ""))
            return
        if self._table:
            self._table_start(tag)
            return
        if tag in BLOCK_TAGS:
            self._flush()
        if tag in ("main", "article"):
            self._main += 1
            self.has_main = True
        elif tag in CHROME_TAGS:
            self._chrome += 1
        elif tag in HEADING_TAGS:
            self._heading = tag
        elif tag in ("ul", "ol"):
            self._lists.append([tag, 0])
        elif tag == "li":
            # </li> é opcional: um <li> novo fecha o anterior do mesmo nível
            self._close_items(len(self._lists))
            marker = "-"
            if self._lists:
                self._lists[-1][1] += 1
                if self._lists[-1][0] == "ol":
                    marker = f"{self._lists[-1][1]}."
            self._items.append((len(self._lists), marker))
        elif tag == "pre":
            self._pre += 1
        elif tag == "table":
            self._table = 1
            self._rows = []

    def _close_items(self, depth):
        """Fecha os <li> abertos da lista de profundidade depth e das internas."""
        while self._items and self._items[-1][0] >= depth:
            self._items.pop()

    def _close_table(self):
        self._table = 1
        self._table_end("table")

    def _table_start(self, tag):
        if tag in BLOCK_TAGS and self._cell is not None:
            self._cell.append(" ")  # bloco dentro da célula: separa por espaço
        if tag == "table":
            self._table += 1  # tabela dentro de tabela vira texto da célula
        elif self._table == 1 and tag == "tr":
            self._end_row()
            self._row = []
        elif self._table == 1 and tag in ("td", "th"):
            self._end_cell()
            self._cell = []

    def handle_endtag(self, tag):
        if tag == "head":
            self._in_head = False
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._jsonld is not None:
            self.jsonld.append("".join(self._jsonld))
            self._jsonld = None
        if tag == "svg" and self._svg:
            self._svg -= 1
        if tag in SKIPPED_TAGS:
            if self._skip:
                self._skip -= 1
            return
        if self._skip:
            return
        if tag == "a":
            self._end_link()
            return
        if self._table and tag in ("main", "article", "body"):
            self._close_table()  # tabela sem </table> não engole o fim do <main>
        if self._table:
            self._table_end(tag)
            return
        if tag in BLOCK_TAGS:
            self._flush()
        if tag in ("main", "article") and self._main:
            self._main -= 1
        elif tag in CHROME_TAGS and self._chrome:
            self._chrome -= 1
        elif tag in HEADING_TAGS:
            self._heading = None
        elif tag in ("ul", "ol") and self._lists:
            self._close_items(len(self._lists))
            self._lists.pop()
        elif tag == "li":
            self._close_items(len(self._lists))
        elif tag == "pre" and self._pre:
            self._pre -= 1

    def _table_end(self, tag):
        if tag in BLOCK_TAGS and self._cell is not None:
            self._cell.append(" ")
        if tag == "table":
            self._table -= 1
            if not self._table:
                self._end_row()
                if self._rows:
                    self._emit({"tipo": "tabela", "linhas": self._rows})
                self._rows = []
        elif self._table == 1 and tag in ("td", "th"):
            self._end_cell()
        elif self._table == 1 and tag == "tr":
            self._end_row()

    def _end_cell(self):
        if self._cell is not None:
            if self._row is None:
                self._row = []
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None

    def _end_row(self):
        self._end_cell()
        if self._row and any(self._row):
            self._rows.append(self._row)
        self._row = None

    def handle_data(self, data):
        if self._jsonld is not None:
            self._jsonld.append(data)
            return
        if self._in_title:
            self.title += data
            return
        if self._skip or self._in_head:
            return
        if self._table:
            if self._cell is not None:
                self._cell.append(data)
            return
        self._buffer.append(data)

    def close(self):
        super().close()
        if self._table:
            self._close_table()
        self._flush()


def _jsonld_items(data):
    """Todos os objetos de um JSON-LD, em profundidade: listas, @graph e
    objetos aninhados, como o VideoObject dentro de Article.video."""
    if isinstance(data, list):
        for value in data:
            yield from _jsonld_items(value)
    elif isinstance(data, dict):
        yield data
        for value in data.values():
            yield from _jsonld_items(value)


def _short_type(name):
    """'https://schema.org/VideoObject' e 'schema:VideoObject' viram 'VideoObject'."""
    for sep in ("/", "#", ":"):
        name = name.rstrip(sep).rsplit(sep, 1)[-1]
    return name


def _types_of(item):
    kind = item.get("@type")
    return [_short_type(name) for name in (kind if isinstance(kind, list) else [kind])
            if isinstance(name, str) and name.strip()]


def check_jsonld(raw_blocks):
    """Para cada bloco: se é JSON válido, que @type declara e que propriedade
    obrigatória falta nos tipos de JSONLD_REQUIRED."""
    result = []
    for raw in raw_blocks:
        try:
            data = json.loads(raw)
        except ValueError as error:
            result.append({"valido": False, "erro": str(error), "tipos": [], "faltando": []})
            continue
        types, missing = [], []
        for item in _jsonld_items(data):
            for kind in _types_of(item):
                if kind not in types:
                    types.append(kind)
                for prop in JSONLD_REQUIRED.get(kind, ()):
                    if item.get(prop) in (None, "", []):
                        missing.append(f"{kind}.{prop}")
        result.append({"valido": True, "erro": None, "tipos": types, "faltando": missing})
    return result


def block_words(block):
    if block["tipo"] == "tabela":
        return sum(len(cell.split()) for row in block["linhas"] for cell in row)
    return len(block["texto"].split())


def extract_html(html, base_url=""):
    parser = ExtractParser(base_url)
    parser.feed(html)
    parser.close()
    blocks = parser.main_blocks if parser.has_main else parser.body_blocks
    count = {}
    for block in blocks:
        count[block["tipo"]] = count.get(block["tipo"], 0) + 1
    return {
        "titulo": " ".join(parser.title.split()),
        "origem_do_texto": ("<main>/<article>" if parser.has_main
                            else "página sem nav, header, footer e aside"),
        "palavras": sum(block_words(block) for block in blocks),
        "contagem": count,
        "blocos": blocks,
        "json_ld": check_jsonld(parser.jsonld),
    }


def decode_body(headers, body):
    content_type = (header_values(headers, "content-type") or [""])[0]
    charset = "utf-8"
    if "charset=" in content_type:
        charset = content_type.split("charset=")[-1].split(";")[0].strip() or charset
    try:
        return content_type, body.decode(charset, "replace")
    except LookupError:
        return content_type, body.decode("utf-8", "replace")


def extract(url, fetcher=None):
    """Uma requisição: o texto principal em blocos e o JSON-LD da página."""
    fetcher = fetcher or fetch
    status, final_url, headers, body = fetcher(url)
    body, cut = truncate(body)
    content_type, html = decode_body(headers, body)
    report = {"raio_x": VERSION, "modo": "extrair", "url": url, "url_final": final_url,
              "status": status, "content_type": content_type, "html_cortado": cut}
    report.update(extract_html(html, final_url))
    return report


def render_block(block):
    kind = block["tipo"]
    if kind in HEADING_TAGS:
        return "#" * int(kind[1]) + " " + block["texto"]
    if kind == "li":
        return "  " * max(block["nivel"] - 1, 0) + block["marcador"] + " " + block["texto"]
    if kind == "tabela":
        rows = ["| " + " | ".join(row) + " |" for row in block["linhas"]]
        # linha separadora depois da primeira, como numa tabela Markdown
        rows.insert(1, "|" + " --- |" * len(block["linhas"][0]))
        return "\n".join(rows)
    if kind == "pre":
        return "\n".join("    " + line for line in block["texto"].splitlines())
    return block["texto"]


def render_extract(report):
    count = report["contagem"]
    headings = " · ".join(f"{tag} {count[tag]}" for tag in sorted(HEADING_TAGS) if tag in count)
    lines = [
        f"Raio-X v{report['raio_x']} · extração · {report['url']}",
        "",
        mark(report["status"] == 200) + f"Status HTTP       {report['status']}",
    ]
    if report["url_final"] != report["url"]:
        lines.append("      " + f"Redirecionou para {report['url_final']}")
    lines.append(mark(bool(report["titulo"])) + "Título            " +
                 (report["titulo"] or "ausente"))
    lines.append(mark("h1" in count) + "Títulos no texto  " + (headings or "nenhum"))
    lines.append("      " + f"Blocos            {count.get('p', 0)} parágrafos · "
                 f"{count.get('li', 0)} itens de lista · {count.get('tabela', 0)} tabelas · "
                 f"{count.get('pre', 0)} blocos de código")
    lines.append(mark(report["palavras"] >= MIN_WORDS) +
                 f"Texto sem JS      {report['palavras']} palavras, de {report['origem_do_texto']}")
    if not report["json_ld"]:
        lines.append("      JSON-LD           nenhum bloco")
    for index, item in enumerate(report["json_ld"], 1):
        if not item["valido"]:
            lines.append(mark(False) + f"JSON-LD {index}         inválido: {item['erro']}")
            continue
        text = f"JSON-LD {index}         " + (", ".join(item["tipos"]) or "sem @type")
        if item["faltando"]:
            text += " · falta " + ", ".join(item["faltando"])
        lines.append(mark(not item["faltando"]) + text)
    if report["html_cortado"]:
        lines.append(f"      HTML maior que {MAX_BYTES} bytes: só o começo foi lido.")
    lines += ["", "--- Texto como chega sem navegador ---", ""]
    if not report["blocos"]:
        lines.append("(nenhum texto no HTML entregue)")
    for block in report["blocos"]:
        lines += [render_block(block), ""]
    return "\n".join(lines).rstrip()


def mark(ok):
    return "[ok]  " if ok else "[!!]  "


def describe_blocks(blocks):
    if not blocks:
        return ""
    if "*" in blocks:
        return "  -> noindex para todos os robôs"
    return "  -> noindex só para " + ", ".join(blocks)


def render(report):
    page = report["html_sem_js"]
    sitemap = report["sitemap"]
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
    lines.append(mark(not report["noindex_meta"]) + "Meta robots       " +
                 ("; ".join(report["meta_robots"]) or "ausente (indexação permitida)") +
                 describe_blocks(report["noindex_meta"]))
    lines.append(mark(not report["noindex_header"]) + "X-Robots-Tag      " +
                 ("; ".join(report["x_robots_tag"]) or "ausente") +
                 describe_blocks(report["noindex_header"]))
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
    if report["html_cortado"]:
        lines.append(f"      HTML maior que {MAX_BYTES} bytes: só o começo foi lido.")
    for error in sitemap["erros"]:
        lines.append("      Sitemap: " + error)
    if report["bloqueia_indexacao"]:
        lines.append("")
        lines.append("Atenção: há uma diretiva que pede para não indexar esta página.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", help="URL completa, com https://")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    parser.add_argument("--extrair", action="store_true",
                        help="mostra o texto principal como um agente sem navegador recebe")
    args = parser.parse_args(argv)
    if not is_http_url(args.url):
        print(f"URL inválida: {args.url}. Use o endereço completo, com http:// ou https://.",
              file=sys.stderr)
        return 2
    try:
        report = extract(args.url) if args.extrair else analyze(args.url)
    except NETWORK_ERRORS as error:
        print(f"Não consegui abrir {args.url}: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.extrair:
        print(render_extract(report))
    else:
        print(render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
