"""Testes do Raio-X com fixtures locais. Não acessam a rede."""

import contextlib
import io
import json
import pathlib
import unittest
import urllib.error
from unittest import mock

import raio_x

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def read(name):
    return (FIXTURES / name).read_bytes()


def fake_site(pages, redirects=None, broken=()):
    """Simula um site: dict de URL -> (status, headers, corpo).

    redirects: URL pedida -> URL final. broken: URLs que dão erro de rede.
    """
    calls = []
    redirects = redirects or {}

    def fetcher(url):
        calls.append(url)
        if url in broken:
            raise urllib.error.URLError("conexão recusada")
        final = redirects.get(url, url)
        status, headers, body = pages.get(final, (404, {}, b"not found"))
        return status, final, headers, body

    fetcher.calls = calls
    return fetcher


HTML = {"Content-Type": "text/html; charset=utf-8"}
XML = {"Content-Type": "application/xml"}
PAGE = "https://exemplo.test/pt-br/teste/"


def base_pages():
    return {
        PAGE: (200, HTML, read("pagina.html")),
        "https://exemplo.test/robots.txt": (200, {}, read("robots.txt")),
        "https://exemplo.test/sitemap-index.xml": (200, XML, read("sitemap-index.xml")),
        "https://exemplo.test/sitemap-0.xml": (200, XML, read("sitemap-0.xml")),
    }


class ParseHtmlTest(unittest.TestCase):
    def test_extrai_canonical_robots_h1_e_texto(self):
        page = raio_x.parse_html(read("pagina.html").decode("utf-8"))
        self.assertEqual(page["canonical"], "/pt-br/teste/")
        self.assertEqual(page["meta_robots"], [("robots", "index, follow")])
        self.assertEqual(page["h1"], ["Um título de teste"])
        self.assertEqual(page["titulo"], "Página de teste · Raio-X")
        self.assertEqual(page["palavras_visiveis"], 15)
        self.assertTrue(page["tem_main_ou_article"])
        self.assertEqual(page["palavras_no_main"], 12)

    def test_pagina_que_depende_de_javascript(self):
        page = raio_x.parse_html(read("spa.html").decode("utf-8"))
        self.assertEqual(page["h1"], [])
        self.assertEqual(page["palavras_visiveis"], 0)
        self.assertIsNone(page["canonical"])

    def test_head_sem_fechamento(self):
        html = ("<head><title>T</title><body><main><h1>Oi</h1>"
                "<p>um dois tres quatro</p></main>")
        page = raio_x.parse_html(html)
        self.assertEqual(page["titulo"], "T")
        self.assertEqual(page["h1"], ["Oi"])
        self.assertEqual(page["palavras_no_main"], 5)

    def test_head_sem_fechamento_e_sem_body(self):
        page = raio_x.parse_html("<head><title>T</title><h1>Oi</h1><p>um dois</p>")
        self.assertEqual(page["h1"], ["Oi"])
        self.assertEqual(page["palavras_visiveis"], 3)

    def test_title_dentro_de_svg_nao_e_o_titulo(self):
        html = ("<head><title>Certo</title></head><body>"
                "<svg><title>Ícone</title></svg><p>texto</p></body>")
        page = raio_x.parse_html(html)
        self.assertEqual(page["titulo"], "Certo")
        self.assertEqual(page["palavras_visiveis"], 1)

    def test_noscript_nao_conta(self):
        page = raio_x.parse_html("<body><noscript>ative o js</noscript><p>um</p></body>")
        self.assertEqual(page["palavras_visiveis"], 1)


class DirectivesTest(unittest.TestCase):
    def test_noindex_e_none_bloqueiam_todos(self):
        self.assertEqual(raio_x.indexing_blocks([("robots", "noindex")], []), ["*"])
        self.assertEqual(raio_x.indexing_blocks([], ["NONE"]), ["*"])

    def test_diretiva_por_robo(self):
        self.assertEqual(raio_x.indexing_blocks([], ["googlebot: noindex, nofollow"]),
                         ["googlebot"])
        self.assertEqual(raio_x.indexing_blocks([("googlebot", "noindex")], []),
                         ["googlebot"])

    def test_index_follow_e_max_snippet_nao_bloqueiam(self):
        self.assertEqual(raio_x.indexing_blocks([("robots", "index, follow")],
                                                ["max-snippet:-1"]), [])
        self.assertEqual(raio_x.indexing_blocks([], []), [])


class SitemapTest(unittest.TestCase):
    def test_sitemap_declarado_no_robots(self):
        text = read("robots.txt").decode("utf-8")
        self.assertEqual(raio_x.sitemaps_from_robots(text),
                         ["https://exemplo.test/sitemap-index.xml"])

    def test_sitemap_sem_esquema_no_robots_e_ignorado(self):
        text = "Sitemap: /sitemap.xml\nSitemap: ftp://x.test/s.xml\n"
        self.assertEqual(raio_x.sitemaps_from_robots(text), [])

    def test_indice_e_urlset(self):
        urls, children = raio_x.parse_sitemap(read("sitemap-index.xml"))
        self.assertEqual((urls, children), ([], ["https://exemplo.test/sitemap-0.xml"]))
        urls, children = raio_x.parse_sitemap(read("sitemap-0.xml"))
        self.assertEqual(len(urls), 2)
        self.assertEqual(children, [])

    def test_image_loc_nao_conta(self):
        urls, _ = raio_x.parse_sitemap(read("sitemap-imagens.xml"))
        self.assertEqual(urls, ["https://exemplo.test/pt-br/galeria/"])

    def test_barra_final_nao_muda_a_url(self):
        self.assertTrue(raio_x.same_url("https://exemplo.test/pt-br/teste/",
                                        "https://exemplo.test/pt-br/teste"))
        self.assertFalse(raio_x.same_url("https://exemplo.test/a?x=1",
                                         "https://exemplo.test/a"))


class AnalyzeTest(unittest.TestCase):
    def test_relatorio_completo(self):
        fetcher = fake_site(base_pages())
        report = raio_x.analyze(PAGE, fetcher)
        self.assertEqual(report["status"], 200)
        self.assertEqual(report["canonical"], PAGE)
        self.assertTrue(report["canonical_e_a_propria_url"])
        self.assertFalse(report["bloqueia_indexacao"])
        self.assertEqual(report["sitemap"]["origem"], "robots.txt")
        self.assertTrue(report["sitemap"]["url_no_sitemap"])
        self.assertEqual(report["sitemap"]["urls_no_sitemap"], 2)
        self.assertEqual(report["html_sem_js"]["h1"], ["Um título de teste"])
        # uma requisição por recurso: página, robots, índice e um sitemap
        self.assertEqual(len(fetcher.calls), 4)
        self.assertEqual(len(set(fetcher.calls)), 4)
        json.dumps(report)

    def test_sem_sitemap_no_robots_tenta_sitemap_xml(self):
        pages = base_pages()
        del pages["https://exemplo.test/robots.txt"]
        pages["https://exemplo.test/sitemap.xml"] = (200, XML, read("sitemap-0.xml"))
        report = raio_x.analyze(PAGE, fake_site(pages))
        self.assertEqual(report["sitemap"]["robots_txt"], 404)
        self.assertEqual(report["sitemap"]["origem"], "/sitemap.xml")
        self.assertTrue(report["sitemap"]["url_no_sitemap"])

    def test_redirect_compara_com_a_url_final(self):
        fetcher = fake_site(base_pages(),
                            redirects={"http://exemplo.test/pt-br/teste": PAGE})
        report = raio_x.analyze("http://exemplo.test/pt-br/teste", fetcher)
        self.assertEqual(report["url_final"], PAGE)
        self.assertTrue(report["canonical_e_a_propria_url"])
        self.assertTrue(report["sitemap"]["url_no_sitemap"])
        self.assertIn("Redirecionou para " + PAGE, raio_x.render(report))

    def test_erro_http_na_pagina(self):
        for status in (404, 500):
            pages = base_pages()
            pages[PAGE] = (status, HTML, b"<h1>Erro</h1>")
            report = raio_x.analyze(PAGE, fake_site(pages))
            self.assertEqual(report["status"], status)
            self.assertIn(f"[!!]  Status HTTP       {status}", raio_x.render(report))

    def test_erro_de_rede_no_sitemap(self):
        fetcher = fake_site(base_pages(), broken={"https://exemplo.test/sitemap-0.xml"})
        report = raio_x.analyze(PAGE, fetcher)
        self.assertFalse(report["sitemap"]["url_no_sitemap"])
        self.assertIn("conexão recusada", report["sitemap"]["erros"][0])
        self.assertIn("Sitemap: https://exemplo.test/sitemap-0.xml", raio_x.render(report))

    def test_x_robots_tag_repetido(self):
        pages = base_pages()
        headers = [("Content-Type", "text/html"), ("X-Robots-Tag", "noindex"),
                   ("X-Robots-Tag", "googlebot: index")]
        pages[PAGE] = (200, headers, read("pagina.html"))
        report = raio_x.analyze(PAGE, fake_site(pages))
        self.assertEqual(report["x_robots_tag"], ["noindex", "googlebot: index"])
        self.assertEqual(report["noindex_header"], ["*"])
        self.assertEqual(report["noindex_meta"], [])
        self.assertTrue(report["bloqueia_indexacao"])
        text = raio_x.render(report)
        self.assertIn("[ok]  Meta robots", text)
        self.assertIn("[!!]  X-Robots-Tag      noindex; googlebot: index", text)

    def test_noindex_so_para_um_robo_nao_e_bloqueio_geral(self):
        pages = base_pages()
        pages[PAGE] = (200, [("Content-Type", "text/html"), ("X-Robots-Tag", "bingbot: noindex")],
                       read("pagina.html"))
        report = raio_x.analyze(PAGE, fake_site(pages))
        self.assertEqual(report["noindex_header"], ["bingbot"])
        self.assertFalse(report["bloqueia_indexacao"])
        self.assertIn("noindex só para bingbot", raio_x.render(report))

    def test_spa_sem_canonical_e_fora_do_sitemap(self):
        fetcher = fake_site({"https://exemplo.test/x": (200, HTML, read("spa.html"))})
        report = raio_x.analyze("https://exemplo.test/x", fetcher)
        self.assertTrue(report["bloqueia_indexacao"])
        text = raio_x.render(report)
        self.assertIn("Canonical         ausente", text)
        self.assertIn("URL NÃO encontrada", text)
        self.assertIn("pede para não indexar", text)

    def test_saida_legivel(self):
        text = raio_x.render(raio_x.analyze(PAGE, fake_site(base_pages())))
        self.assertIn("[ok]  Status HTTP       200", text)
        self.assertIn("a própria URL", text)
        self.assertIn("12 palavras no <main> (15 no total)", text)

    def test_xml_invalido_vira_erro_e_nao_quebra(self):
        fetcher = fake_site({
            "https://exemplo.test/": (200, HTML, read("pagina.html")),
            "https://exemplo.test/sitemap.xml": (200, XML, b"<urlset>"),
        })
        report = raio_x.analyze("https://exemplo.test/", fetcher)
        self.assertEqual(len(report["sitemap"]["erros"]), 1)

    def test_limite_de_sitemaps_vira_aviso(self):
        index = ('<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                 + "".join(f"<sitemap><loc>https://exemplo.test/s{i}.xml</loc></sitemap>"
                           for i in range(3))
                 + "</sitemapindex>").encode()
        pages = base_pages()
        pages["https://exemplo.test/sitemap-index.xml"] = (200, XML, index)
        with mock.patch.object(raio_x, "MAX_SITEMAPS", 2):
            report = raio_x.analyze(PAGE, fake_site(pages))
            text = raio_x.render(report)
        self.assertEqual(len(report["sitemap"]["sitemaps_lidos"]), 2)
        self.assertIn("limite de 2 sitemaps atingido; 2 não lidos", report["sitemap"]["erros"])
        self.assertIn("limite de 2 sitemaps atingido", text)

    def test_sitemap_gz_vira_aviso(self):
        pages = base_pages()
        pages["https://exemplo.test/robots.txt"] = (200, {}, b"Sitemap: https://exemplo.test/s.xml.gz\n")
        report = raio_x.analyze(PAGE, fake_site(pages))
        self.assertIn(".gz não é suportado", report["sitemap"]["erros"][0])

    def test_html_grande_e_cortado_com_aviso(self):
        pages = base_pages()
        big = read("pagina.html") + b"<p>x</p>" * 50
        pages[PAGE] = (200, HTML, big)
        with mock.patch.object(raio_x, "MAX_BYTES", 600):
            report = raio_x.analyze(PAGE, fake_site(pages))
            text = raio_x.render(report)
        self.assertTrue(report["html_cortado"])
        self.assertIn("só o começo foi lido", text)


class ExtractTest(unittest.TestCase):
    ARTIGO = "https://exemplo.test/pt-br/artigo/"

    def extract(self):
        fetcher = fake_site({self.ARTIGO: (200, HTML, read("artigo.html"))})
        return raio_x.extract(self.ARTIGO, fetcher), fetcher

    def test_uma_requisicao_so(self):
        _, fetcher = self.extract()
        self.assertEqual(fetcher.calls, [self.ARTIGO])

    def test_blocos_do_main_em_ordem(self):
        report, _ = self.extract()
        self.assertEqual(report["titulo"], "Artigo de teste · Raio-X")
        self.assertEqual(report["origem_do_texto"], "<main>/<article>")
        kinds = [block["tipo"] for block in report["blocos"]]
        self.assertEqual(kinds, ["h1", "p", "h2", "li", "li", "li", "li", "tabela", "pre", "p"])
        self.assertEqual(report["contagem"]["li"], 4)
        self.assertEqual(report["blocos"][1]["texto"], "A ordem mudou os grupos candidatos: 4 de 32.")

    def test_listas_numeradas_e_aninhadas(self):
        report, _ = self.extract()
        items = [(b["nivel"], b["marcador"], b["texto"]) for b in report["blocos"]
                 if b["tipo"] == "li"]
        self.assertEqual(items, [(1, "1.", "Gere os dados."), (1, "2.", "Rode a consulta:"),
                                 (2, "-", "arquivo agrupado"), (2, "-", "arquivo intercalado")])

    def test_tabela_e_codigo(self):
        report, _ = self.extract()
        table = next(b for b in report["blocos"] if b["tipo"] == "tabela")
        self.assertEqual(table["linhas"], [["Arquivo", "Grupos"], ["agrupado", "4"],
                                           ["intercalado", "32"]])
        code = next(b for b in report["blocos"] if b["tipo"] == "pre")
        self.assertEqual(code["texto"], "SELECT count(*)\nFROM dados;")

    def test_link_vira_url_absoluta_e_ancora_some(self):
        report, _ = self.extract()
        self.assertEqual(report["blocos"][-1]["texto"],
                         "Fonte: [teste #026](https://exemplo.test/pt-br/026/) e topo.")

    def test_nav_footer_e_javascript_ficam_de_fora(self):
        report, _ = self.extract()
        text = raio_x.render_extract(report)
        for absent in ("Início", "Rodapé", "só aparece com JavaScript"):
            self.assertNotIn(absent, text)

    def test_json_ld_valido_invalido_e_obrigatorios(self):
        report, _ = self.extract()
        first, second = report["json_ld"]
        self.assertTrue(first["valido"])
        self.assertEqual(first["tipos"], ["VideoObject"])
        self.assertEqual(first["faltando"], ["VideoObject.uploadDate"])
        self.assertFalse(second["valido"])
        text = raio_x.render_extract(report)
        self.assertIn("[!!]  JSON-LD 1         VideoObject · falta VideoObject.uploadDate", text)
        self.assertIn("[!!]  JSON-LD 2         inválido:", text)

    def test_json_ld_com_graph_e_lista_de_tipos(self):
        raw = json.dumps({"@graph": [
            {"@type": ["Article", "LearningResource"]},
            {"@type": "VideoObject", "name": "v", "thumbnailUrl": "t", "uploadDate": "2026-12-23"},
        ]})
        (item,) = raio_x.check_jsonld([raw])
        self.assertEqual(item["tipos"], ["Article", "LearningResource", "VideoObject"])
        self.assertEqual(item["faltando"], [])

    def test_saida_legivel(self):
        report, _ = self.extract()
        text = raio_x.render_extract(report)
        self.assertIn("Raio-X v3 · extração · " + self.ARTIGO, text)
        self.assertIn("[ok]  Títulos no texto  h1 1 · h2 1", text)
        self.assertIn("2 parágrafos · 4 itens de lista · 1 tabelas · 1 blocos de código", text)
        self.assertIn("# Ordem dos dados no Parquet", text)
        self.assertIn("## Como reproduzir", text)
        self.assertIn("1. Gere os dados.", text)
        self.assertIn("  - arquivo agrupado", text)
        self.assertIn("| agrupado | 4 |", text)
        self.assertIn("    FROM dados;", text)

    def test_sem_main_usa_a_pagina_sem_navegacao(self):
        report = raio_x.extract_html("<body><header>Logo</header><h1>Oi</h1><p>um dois</p>"
                                     "<footer>Rodapé</footer></body>")
        self.assertEqual(report["origem_do_texto"], "página sem nav, header, footer e aside")
        self.assertEqual([b["texto"] for b in report["blocos"]], ["Oi", "um dois"])
        self.assertEqual(report["palavras"], 3)

    def test_spa_nao_entrega_texto(self):
        report = raio_x.extract_html(read("spa.html").decode("utf-8"))
        self.assertEqual(report["blocos"], [])
        self.assertEqual(report["json_ld"], [])
        report.update({"raio_x": "3", "url": "u", "url_final": "u", "status": 200,
                       "html_cortado": False})
        text = raio_x.render_extract(report)
        self.assertIn("[!!]  Títulos no texto  nenhum", text)
        self.assertIn("JSON-LD           nenhum bloco", text)
        self.assertIn("(nenhum texto no HTML entregue)", text)

    def test_cli_extrair_texto_e_json(self):
        fetcher = fake_site({self.ARTIGO: (200, HTML, read("artigo.html"))})
        for argv, check in (([self.ARTIGO, "--extrair"], "--- Texto como chega sem navegador"),
                            ([self.ARTIGO, "--extrair", "--json"], '"modo": "extrair"')):
            out = io.StringIO()
            with mock.patch.object(raio_x, "fetch", fetcher), contextlib.redirect_stdout(out):
                code = raio_x.main(argv)
            self.assertEqual(code, 0)
            self.assertIn(check, out.getvalue())
        self.assertEqual(json.loads(out.getvalue())["json_ld"][0]["tipos"], ["VideoObject"])

    def test_pagina_com_main_mantem_a_contagem_da_v1(self):
        # a extração não muda o relatório padrão
        report = raio_x.analyze(PAGE, fake_site(base_pages()))
        self.assertEqual(report["html_sem_js"]["palavras_no_main"], 12)


class ExtractReviewTest(unittest.TestCase):
    """Casos da revisão da v3: HTML5 válido que a primeira versão lia errado."""

    def blocks(self, html):
        return raio_x.extract_html(html, "https://exemplo.test/pt-br/")["blocos"]

    def test_li_sem_fechamento(self):
        blocks = self.blocks("<main><ul><li>a<li>b</ul><p>depois</p></main>")
        self.assertEqual([(b["tipo"], b["texto"]) for b in blocks],
                         [("li", "a"), ("li", "b"), ("p", "depois")])

    def test_li_sem_fechamento_aninhado(self):
        blocks = self.blocks("<main><ol><li>um<ul><li>x<li>y</ul><li>dois</ol>"
                             "<p>fim</p></main>")
        self.assertEqual([(b["tipo"], b.get("nivel"), b.get("marcador"), b["texto"])
                          for b in blocks],
                         [("li", 1, "1.", "um"), ("li", 2, "-", "x"), ("li", 2, "-", "y"),
                          ("li", 1, "2.", "dois"), ("p", None, None, "fim")])

    def test_br_nao_quebra_bloco_nem_link(self):
        blocks = self.blocks('<main><h1>Um<br>dois</h1>'
                             '<p><a href="/x">um<br>link</a></p></main>')
        self.assertEqual(blocks, [
            {"tipo": "h1", "texto": "Um dois"},
            {"tipo": "p", "texto": "[um link](https://exemplo.test/x)"},
        ])

    def test_br_em_pre_vira_quebra_de_linha(self):
        blocks = self.blocks("<main><pre>a<br>b</pre></main>")
        self.assertEqual(blocks, [{"tipo": "pre", "texto": "a\nb"}])

    def test_json_ld_aninhado_e_tipo_como_iri(self):
        raw = json.dumps({"@context": "https://schema.org", "@type": "Article",
                          "video": {"@type": "https://schema.org/VideoObject", "name": "v"},
                          "about": {"@type": "schema:Thing"}})
        (item,) = raio_x.check_jsonld([raw])
        self.assertEqual(item["tipos"], ["Article", "VideoObject", "Thing"])
        self.assertEqual(item["faltando"],
                         ["VideoObject.thumbnailUrl", "VideoObject.uploadDate"])

    def test_tabela_markdown_e_blocos_na_celula(self):
        report = raio_x.extract_html("<main><table><tr><th>A</th><th>B</th></tr>"
                                     "<tr><td><p>um</p><p>dois</p></td><td>3</td></tr>"
                                     "</table></main>")
        self.assertEqual(report["blocos"][0]["linhas"], [["A", "B"], ["um dois", "3"]])
        self.assertEqual(raio_x.render_block(report["blocos"][0]),
                         "| A | B |\n| --- | --- |\n| um dois | 3 |")

    def test_tabela_sem_fechamento_nao_engole_o_fim_do_main(self):
        report = raio_x.extract_html("<body><main><table><tr><td>a</td><td>b</td>"
                                     "</main><p>fora do main</p></body>")
        self.assertEqual(report["blocos"], [{"tipo": "tabela", "linhas": [["a", "b"]]}])


class CliTest(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = raio_x.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_json(self):
        fetcher = fake_site(base_pages())
        with mock.patch.object(raio_x, "fetch", fetcher):
            code, out, _ = self.run_cli([PAGE, "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["status"], 200)
        self.assertTrue(data["sitemap"]["url_no_sitemap"])

    def test_url_sem_esquema(self):
        code, out, err = self.run_cli(["knowvore.com"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("URL inválida", err)

    def test_erro_de_rede_na_pagina(self):
        fetcher = fake_site({}, broken={PAGE})
        with mock.patch.object(raio_x, "fetch", fetcher):
            code, _, err = self.run_cli([PAGE])
        self.assertEqual(code, 2)
        self.assertIn("Não consegui abrir", err)


if __name__ == "__main__":
    unittest.main()
