"""Testes do modo --robots (Raio-X v2) com fixtures locais. Não acessam a rede."""

import contextlib
import io
import json
import pathlib
import time
import unittest
import urllib.error

import raio_x

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
ROBOTS = (FIXTURES / "robots-v2.txt").read_text(encoding="utf-8")


def verdict(token, path, text=ROBOTS, status=200):
    report = raio_x.robots_verdicts(text, [path], status)
    bot = next(item for item in report["robos"] if item["token"].lower() == token.lower())
    return bot["grupo"], bot["caminhos"][0]


class ParseRobotsTest(unittest.TestCase):
    def test_grupos_sitemap_e_bom(self):
        groups, sitemaps = raio_x.parse_robots(ROBOTS)
        self.assertEqual(len(groups), 6)
        self.assertEqual(groups[1]["agentes"], ["gptbot", "ccbot"])
        self.assertEqual(sitemaps, ["https://exemplo.test/sitemap-index.xml"])

    def test_bom_antes_do_primeiro_user_agent(self):
        groups, _ = raio_x.parse_robots("﻿User-agent: X\nDisallow: /")
        self.assertEqual(groups[0]["agentes"], ["x"])

    def test_regra_antes_de_qualquer_user_agent_e_ignorada(self):
        groups, _ = raio_x.parse_robots("Disallow: /\nUser-agent: *\nAllow: /")
        self.assertEqual(groups[0]["regras"], [("allow", "/", 3)])

    def test_so_sitemap_nao_tem_grupo(self):
        groups, sitemaps = raio_x.parse_robots((FIXTURES / "robots-so-sitemap.txt").read_text())
        self.assertEqual(groups, [])
        self.assertEqual(sitemaps, ["https://exemplo.test/sitemap.xml"])


class GroupTest(unittest.TestCase):
    def test_grupo_com_dois_robos(self):
        for token in ("GPTBot", "CCBot"):
            group, result = verdict(token, "/")
            self.assertEqual(group, token.lower())
            self.assertFalse(result["liberado"])
            self.assertEqual(result["motivo"], f"grupo {token.lower()}: Disallow: / (linha 10)")

    def test_nome_do_robo_ignora_maiusculas(self):
        self.assertEqual(verdict("googlebot", "/busca")[0], "googlebot")

    def test_grupos_com_o_mesmo_robo_se_juntam(self):
        self.assertFalse(verdict("Googlebot", "/busca?q=1")[1]["liberado"])
        self.assertTrue(verdict("Googlebot", "/rascunhos/x")[1]["liberado"])

    def test_grupo_proprio_substitui_o_asterisco(self):
        _, result = verdict("Googlebot", "/privado/")
        self.assertTrue(result["liberado"])
        self.assertEqual(result["motivo"], "grupo googlebot: nenhuma regra casa")

    def test_applebot_segue_googlebot_sem_grupo_proprio(self):
        group, result = verdict("Applebot", "/busca")
        self.assertEqual(group, "googlebot")
        self.assertFalse(result["liberado"])

    def test_applebot_extended_nao_herda_de_applebot_nem_googlebot(self):
        group, result = verdict("Applebot-Extended", "/privado/x")
        self.assertEqual(group, "*")
        self.assertFalse(result["liberado"])

    def test_bingbot_segue_msnbot(self):
        text = "User-agent: msnbot\nDisallow: /x\n\nUser-agent: *\nAllow: /\n"
        self.assertEqual(verdict("Bingbot", "/x", text)[0], "msnbot")

    def test_sem_grupo_nem_asterisco_libera(self):
        text = (FIXTURES / "robots-so-sitemap.txt").read_text()
        group, result = verdict("GPTBot", "/qualquer", text)
        self.assertIsNone(group)
        self.assertTrue(result["liberado"])
        self.assertIn("nenhum grupo", result["motivo"])


class RuleTest(unittest.TestCase):
    def test_regra_mais_longa_vence(self):
        self.assertTrue(verdict("Bingbot", "/privado/publico.html")[1]["liberado"])
        self.assertFalse(verdict("Bingbot", "/privado/outro")[1]["liberado"])

    def test_allow_vence_empate(self):
        _, result = verdict("Googlebot", "/rascunhos/x")
        self.assertEqual(result["regra"], "allow: /rascunhos/")

    def test_asterisco_e_cifrao(self):
        self.assertFalse(verdict("Bingbot", "/docs/a.pdf")[1]["liberado"])
        self.assertTrue(verdict("Bingbot", "/docs/a.pdf?v=2")[1]["liberado"])

    def test_cifrao_mais_longo_que_o_prefixo(self):
        self.assertTrue(verdict("ClaudeBot", "/a")[1]["liberado"])
        self.assertFalse(verdict("ClaudeBot", "/ab")[1]["liberado"])

    def test_disallow_vazio_nao_bloqueia(self):
        _, result = verdict("OAI-SearchBot", "/privado/")
        self.assertTrue(result["liberado"])
        self.assertTrue(verdict("Bingbot", "/")[1]["liberado"])

    def test_percent_encoding(self):
        self.assertFalse(verdict("ClaudeBot", "/café/menu")[1]["liberado"])
        self.assertTrue(verdict("ClaudeBot", "/~ana/fotos")[1]["liberado"])
        self.assertFalse(verdict("ClaudeBot", "/%7Eana/privado")[1]["liberado"])

    def test_robots_txt_sempre_liberado(self):
        _, result = verdict("GPTBot", "/robots.txt")
        self.assertTrue(result["liberado"])

    def test_caminho_a_partir_de_url(self):
        self.assertEqual(raio_x.path_of("https://exemplo.test/a/b?x=1"), "/a/b?x=1")
        self.assertEqual(raio_x.path_of("https://exemplo.test"), "/")
        self.assertEqual(raio_x.path_of("pt-br/"), "/pt-br/")


class ReviewFixesTest(unittest.TestCase):
    def test_muitos_asteriscos_em_tempo_linear(self):
        pattern = "/" + "*a" * 30 + "*b"
        path = "/" + "a" * 200
        start = time.perf_counter()
        self.assertFalse(raio_x.rule_matches(pattern, path))
        self.assertTrue(raio_x.rule_matches(pattern, path + "b"))
        self.assertLess(time.perf_counter() - start, 1.0)

    def test_cifrao_e_prefixo(self):
        self.assertTrue(raio_x.rule_matches("/a*c$", "/abc"))
        self.assertFalse(raio_x.rule_matches("/a*c$", "/abcd"))
        self.assertTrue(raio_x.rule_matches("/a*c", "/abcd"))
        self.assertTrue(raio_x.rule_matches("/", "/qualquer"))

    def test_user_agent_com_versao_casa_pelo_token(self):
        groups, _ = raio_x.parse_robots("User-agent: GPTBot/1.1\nDisallow: /\n")
        self.assertEqual(groups[0]["agentes"], ["gptbot"])

    def test_quebra_de_linha_so_cr_lf_crlf(self):
        groups, _ = raio_x.parse_robots("User-agent: *\rDisallow: /a\r\nAllow: /b x\n")
        self.assertEqual(groups[0]["regras"], [("disallow", "/a", 2), ("allow", "/b x", 3)])

    def test_qualquer_2xx_e_sucesso(self):
        _, result = verdict("GPTBot", "/", "User-agent: *\nDisallow: /\n", 203)
        self.assertFalse(result["liberado"])
        self.assertEqual(result["regra"], "disallow: /")

    def test_corte_de_500_kib_no_fim_da_linha(self):
        # A linha "Disallow: /privado/" atravessa o limite. Cortada no byte,
        # sobraria "Disallow: /", que bloquearia tudo.
        head = "User-agent: *\n"
        cut = "Disallow: /"
        size = raio_x.ROBOTS_PARSE_LIMIT - len(head) - len(cut)
        filler = "#" * (size - 1) + "\n"
        body = (head + filler + cut + "privado/\n").encode()
        report = raio_x.check_robots("https://exemplo.test/", ["/x"], local_bytes=body)
        self.assertTrue(report["robos"][0]["caminhos"][0]["liberado"])
        self.assertTrue(any("KiB" in warning for warning in report["avisos"]))

    def test_arquivo_local_que_nao_e_utf8(self):
        body = "User-agent: *\nDisallow: /caf\xe9/\n".encode("latin-1")
        report = raio_x.check_robots("https://exemplo.test/", ["/x"], local_bytes=body)
        self.assertTrue(any("UTF-8" in warning for warning in report["avisos"]))


class StatusTest(unittest.TestCase):
    def test_4xx_libera_tudo(self):
        _, result = verdict("GPTBot", "/", "", 404)
        self.assertTrue(result["liberado"])
        self.assertIn("indisponível", result["motivo"])

    def test_5xx_bloqueia_tudo(self):
        _, result = verdict("Googlebot", "/", "", 503)
        self.assertFalse(result["liberado"])
        self.assertIn("inalcançável", result["motivo"])

    def test_erro_de_rede_bloqueia_tudo(self):
        def broken(url):
            raise urllib.error.URLError("conexão recusada")
        report = raio_x.check_robots("https://exemplo.test/", fetcher=broken)
        self.assertIsNone(report["status"])
        self.assertFalse(any(r["liberado"] for bot in report["robos"] for r in bot["caminhos"]))
        self.assertTrue(report["avisos"])


class CheckRobotsTest(unittest.TestCase):
    def fetcher(self, url):
        self.calls.append(url)
        return 200, url, [], ROBOTS.encode("utf-8")

    def setUp(self):
        self.calls = []

    def test_le_da_origem_e_usa_o_caminho_da_url(self):
        report = raio_x.check_robots("https://exemplo.test/privado/x", fetcher=self.fetcher)
        self.assertEqual(self.calls, ["https://exemplo.test/robots.txt"])
        self.assertEqual(report["caminhos"], ["/privado/x"])
        self.assertEqual(len(report["robos"]), 17)
        self.assertEqual({bot["categoria"] for bot in report["robos"]},
                         {"busca", "usuario", "treinamento"})

    def test_arquivo_local_nao_acessa_a_rede(self):
        report = raio_x.check_robots("https://exemplo.test/", ["/", "/privado/"],
                                     fetcher=self.fetcher, local_text=ROBOTS)
        self.assertEqual(self.calls, [])
        self.assertEqual(report["lido_de"], "arquivo local")

    def test_robots_grande_e_cortado(self):
        big = ("# " + "x" * 1000 + "\n") * 600

        def fetcher(url):
            return 200, url, [], big.encode()
        report = raio_x.check_robots("https://exemplo.test/", fetcher=fetcher)
        self.assertTrue(any("KiB" in warning for warning in report["avisos"]))

    def test_saida_legivel(self):
        report = raio_x.check_robots("https://exemplo.test/", ["/", "/privado/x"],
                                     local_text=ROBOTS)
        text = raio_x.render_robots(report)
        self.assertIn(f"Raio-X v{raio_x.VERSION} · robots.txt", text)
        self.assertIn("Acionados por usuário", text)
        self.assertIn("BLOQUEADO  grupo gptbot: Disallow: / (linha 10)", text)
        self.assertIn("não controle de acesso", text)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = raio_x.main(list(args))
        return code, out.getvalue()

    def test_json_com_arquivo_local(self):
        code, out = self.run_cli("https://exemplo.test/", "--robots-arquivo",
                                 str(FIXTURES / "robots-v2.txt"), "--caminho", "/busca",
                                 "--caminho", "https://exemplo.test/privado/", "--json")
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["raio_x"], raio_x.VERSION)
        self.assertEqual(report["caminhos"], ["/busca", "/privado/"])
        google = next(bot for bot in report["robos"] if bot["token"] == "Googlebot")
        self.assertEqual([r["liberado"] for r in google["caminhos"]], [False, True])

    def test_texto_com_arquivo_local(self):
        code, out = self.run_cli("https://exemplo.test/", "--robots-arquivo",
                                 str(FIXTURES / "robots-so-sitemap.txt"))
        self.assertEqual(code, 0)
        self.assertNotIn("BLOQUEADO", out)
        self.assertIn("Sitemap: https://exemplo.test/sitemap.xml", out)

    def test_arquivo_local_inexistente(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code, _ = self.run_cli("https://exemplo.test/", "--robots-arquivo",
                                   str(FIXTURES / "nao-existe.txt"))
        self.assertEqual(code, 2)
        self.assertIn("Não consegui ler", err.getvalue())

    def test_arquivo_local_latin1_sem_traceback(self):
        path = FIXTURES / "robots-latin1.txt"
        code, out = self.run_cli("https://exemplo.test/", "--robots-arquivo", str(path),
                                 "--caminho", "/privado/")
        self.assertEqual(code, 0)
        self.assertIn("UTF-8", out)
        self.assertIn("BLOQUEADO", out)

    def test_robots_e_extrair_juntos(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code, out = self.run_cli("https://exemplo.test/", "--robots-arquivo",
                                     str(FIXTURES / "robots-v2.txt"), "--extrair")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("não os dois juntos", err.getvalue())


if __name__ == "__main__":
    unittest.main()
