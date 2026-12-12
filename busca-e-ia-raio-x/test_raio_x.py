"""Testes do Raio-X v1 com fixtures locais. Não acessam a rede."""

import json
import pathlib
import unittest

import raio_x

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def read(name):
    return (FIXTURES / name).read_bytes()


def fake_site(pages):
    """Simula um site: dict de URL -> (status, headers, corpo)."""
    calls = []

    def fetcher(url):
        calls.append(url)
        status, headers, body = pages.get(url, (404, {}, b"not found"))
        return status, url, headers, body

    fetcher.calls = calls
    return fetcher


HTML = {"Content-Type": "text/html; charset=utf-8"}
XML = {"Content-Type": "application/xml"}


class ParseHtmlTest(unittest.TestCase):
    def test_extrai_canonical_robots_h1_e_texto(self):
        page = raio_x.parse_html(read("pagina.html").decode("utf-8"))
        self.assertEqual(page["canonical"], "/pt-br/teste/")
        self.assertEqual(page["meta_robots"], ["index, follow"])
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


class DirectivesTest(unittest.TestCase):
    def test_noindex_e_none_bloqueiam(self):
        self.assertTrue(raio_x.blocks_indexing(["noindex"]))
        self.assertTrue(raio_x.blocks_indexing(["NONE"]))
        self.assertTrue(raio_x.blocks_indexing(["googlebot: noindex, nofollow"]))

    def test_index_follow_nao_bloqueia(self):
        self.assertFalse(raio_x.blocks_indexing(["index, follow", "max-snippet:-1"]))
        self.assertFalse(raio_x.blocks_indexing([]))


class SitemapTest(unittest.TestCase):
    def test_sitemap_declarado_no_robots(self):
        text = read("robots.txt").decode("utf-8")
        self.assertEqual(raio_x.sitemaps_from_robots(text),
                         ["https://exemplo.test/sitemap-index.xml"])

    def test_indice_e_urlset(self):
        urls, children = raio_x.parse_sitemap(read("sitemap-index.xml"))
        self.assertEqual((urls, children), ([], ["https://exemplo.test/sitemap-0.xml"]))
        urls, children = raio_x.parse_sitemap(read("sitemap-0.xml"))
        self.assertEqual(len(urls), 2)
        self.assertEqual(children, [])

    def test_barra_final_nao_muda_a_url(self):
        self.assertTrue(raio_x.same_url("https://exemplo.test/pt-br/teste/",
                                        "https://exemplo.test/pt-br/teste"))
        self.assertFalse(raio_x.same_url("https://exemplo.test/a?x=1",
                                         "https://exemplo.test/a"))


class AnalyzeTest(unittest.TestCase):
    def site(self, page_body=None, robots=True):
        pages = {
            "https://exemplo.test/pt-br/teste/": (200, HTML, page_body or read("pagina.html")),
            "https://exemplo.test/sitemap-index.xml": (200, XML, read("sitemap-index.xml")),
            "https://exemplo.test/sitemap-0.xml": (200, XML, read("sitemap-0.xml")),
            "https://exemplo.test/sitemap.xml": (200, XML, read("sitemap-0.xml")),
        }
        if robots:
            pages["https://exemplo.test/robots.txt"] = (200, {}, read("robots.txt"))
        return fake_site(pages)

    def test_relatorio_completo(self):
        fetcher = self.site()
        report = raio_x.analyze("https://exemplo.test/pt-br/teste/", fetcher)
        self.assertEqual(report["status"], 200)
        self.assertEqual(report["canonical"], "https://exemplo.test/pt-br/teste/")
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
        report = raio_x.analyze("https://exemplo.test/pt-br/teste/", self.site(robots=False))
        self.assertEqual(report["sitemap"]["robots_txt"], 404)
        self.assertEqual(report["sitemap"]["origem"], "/sitemap.xml")
        self.assertTrue(report["sitemap"]["url_no_sitemap"])

    def test_header_x_robots_tag(self):
        fetcher = fake_site({
            "https://exemplo.test/x": (200, {"Content-Type": "text/html",
                                              "X-Robots-Tag": "noindex"}, read("spa.html")),
        })
        report = raio_x.analyze("https://exemplo.test/x", fetcher)
        self.assertEqual(report["x_robots_tag"], ["noindex"])
        self.assertTrue(report["bloqueia_indexacao"])
        self.assertFalse(report["sitemap"]["url_no_sitemap"])
        text = raio_x.render(report)
        self.assertIn("Canonical         ausente", text)
        self.assertIn("URL NÃO encontrada", text)
        self.assertIn("pede para não indexar", text)

    def test_saida_legivel(self):
        report = raio_x.analyze("https://exemplo.test/pt-br/teste/", self.site())
        text = raio_x.render(report)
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


if __name__ == "__main__":
    unittest.main()
