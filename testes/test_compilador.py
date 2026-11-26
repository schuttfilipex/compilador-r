"""Testes do compilador. Rodar com:  python -m unittest discover -s testes -v"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compilador.erros import Relatorio
from compilador import lexico, sintatico, semantico, sintese, ap, gramatica

RAIZ = os.path.join(os.path.dirname(__file__), "..")


def ler(nome):
    with open(os.path.join(RAIZ, "exemplos", nome), encoding="utf-8") as f:
        return f.read()


def tokens_de(fonte):
    rel = Relatorio()
    tokens, tabela = lexico.tokenizar(fonte, rel)
    return tokens, tabela, rel


def compilar(fonte):
    """Roda todas as fases. Retorna (relatório, código gerado ou None)."""
    rel = Relatorio()
    tokens, _ = lexico.tokenizar(fonte, rel)
    if rel.tem_erros():
        return rel, None
    ast, _ = sintatico.analisar(tokens, rel)
    if rel.tem_erros() or ast is None:
        return rel, None
    semantico.analisar(ast, rel)
    if rel.tem_erros():
        return rel, None
    return rel, sintese.gerar_python(ast)


def executar(fonte):
    rel, codigo = compilar(fonte)
    assert not rel.tem_erros(), rel.texto()
    saida = io.StringIO()
    with redirect_stdout(saida):
        sintese.executar(codigo)
    return saida.getvalue()


class TesteLexico(unittest.TestCase):
    def tipos(self, fonte):
        tokens, _, rel = tokens_de(fonte)
        self.assertFalse(rel.tem_erros(), rel.texto())
        return [(t.tipo, t.lexema) for t in tokens[:-1]]

    def test_linha_do_programa(self):
        self.assertEqual(self.tipos("if (media >= 7.0) {"),
                         [("PR", "if"), ("DELIM", "("), ("ID", "media"), ("REL", ">="),
                          ("NUM", "7.0"), ("DELIM", ")"), ("DELIM", "{")])

    def test_for(self):
        self.assertEqual(len(self.tipos("for (i in 1:total_alunos) {")), 9)

    def test_maior_lexema(self):
        self.assertEqual(self.tipos("x<-5"), [("ID", "x"), ("ATRIB", "<-"), ("NUM", "5")])
        self.assertEqual(self.tipos("a<=b"), [("ID", "a"), ("REL", "<="), ("ID", "b")])
        self.assertEqual(self.tipos("a==b"), [("ID", "a"), ("REL", "=="), ("ID", "b")])
        self.assertEqual(self.tipos("a=b"), [("ID", "a"), ("ATRIB", "="), ("ID", "b")])
        self.assertEqual(self.tipos("!a != b")[0], ("NAO", "!"))

    def test_identificadores_e_reservadas(self):
        self.assertEqual(self.tipos("data.frame")[0], ("ID", "data.frame"))
        self.assertEqual(self.tipos(".x")[0], ("ID", ".x"))
        self.assertEqual(self.tipos("TRUE")[0], ("PR", "TRUE"))
        self.assertEqual(self.tipos("function")[0], ("PR", "function"))

    def test_comentario_e_string(self):
        toks = self.tipos('# comentario\nx <- "a\\nb" # fim')
        self.assertEqual(toks[2][0], "STRING")
        tokens, _, _ = tokens_de('"a\\nb"')
        self.assertEqual(tokens[0].valor, "a\nb")

    def test_tabela_de_simbolos(self):
        _, tabela, _ = tokens_de("a <- b\nb <- a\nif (a) b")
        self.assertEqual(list(tabela), ["a", "b"])
        self.assertEqual(tabela["a"], (1, 1))
        self.assertEqual(tabela["b"], (2, 1))

    def test_erros_do_relatorio(self):
        """Os quatro erros da exemplificação do item 3.1.1.3 (mesma posição e mensagem)."""
        _, _, rel = tokens_de(ler("erro_lexico.R"))
        self.assertEqual([str(e) for e in rel.erros], [
            "Erro léxico [E1] (linha 1, coluna 26): caractere '@' não pertence à linguagem",
            "Erro léxico [E2] (linha 2, coluna 15): número real malformado '5.'; esperado dígito após '.'",
            "Erro léxico [E3] (linha 3, coluna 10): palavra malformada '2p1'",
            "Erro léxico [E4] (linha 4, coluna 11): string não terminada",
        ])

    def test_outros_erros_e3(self):
        for fonte, lexema in [("_x", "_x"), (".5", ".5"), ("12abc", "12abc")]:
            _, _, rel = tokens_de(fonte)
            self.assertEqual(rel.erros[0].codigo, "E3", fonte)
            self.assertIn(f"'{lexema}'", rel.erros[0].mensagem)

    def test_limite_de_erros(self):
        _, _, rel = tokens_de("@ " * 80)
        self.assertEqual(len(rel.erros), 51)
        self.assertTrue(getattr(rel, "abortado", False))


class TesteSintatico(unittest.TestCase):
    def sintaxe(self, fonte):
        rel = Relatorio()
        tokens, _ = lexico.tokenizar(fonte, rel)
        ast, arvore = sintatico.analisar(tokens, rel)
        return ast, arvore, rel, tokens

    def test_programa_do_item_1_4(self):
        ast, _, rel, _ = self.sintaxe(ler("programa_1_4.R"))
        self.assertFalse(rel.tem_erros(), rel.texto())
        self.assertEqual(len(ast.cmds), 21)

    def test_precedencia_e_associatividade(self):
        ast, _, _, _ = self.sintaxe("x <- 1 + 2 * 3 - 4")
        v = ast.cmds[0].valor           # (1 + (2*3)) - 4
        self.assertEqual((v.op, v.esq.op, v.esq.dir.op), ("-", "+", "*"))
        ast, _, _, _ = self.sintaxe("x <- 2 ^ 3 ^ 2")
        self.assertEqual(ast.cmds[0].valor.dir.op, "^")     # associativa à direita

    def test_else_if(self):
        ast, _, rel, _ = self.sintaxe("if (a) { b <- 1 } else if (c) { b <- 2 } else { b <- 3 }")
        self.assertFalse(rel.tem_erros())
        self.assertIsInstance(ast.cmds[0].senao, sintatico.Se)

    def test_erros_sintaticos(self):
        casos = {
            "x <- (1 + )": "esperado expressão",
            "if (a { b <- 1 }": "esperado ')'",
            "f <- function(x) { y <- 1": "bloco não fechado",
            "repeat { x <- 1 }": "não suportada",
            "}": "inesperado",
            "f(1 2)": "esperado ')'",
        }
        for fonte, trecho in casos.items():
            _, _, rel, _ = self.sintaxe(fonte)
            self.assertTrue(any(trecho in e.mensagem for e in rel.erros), (fonte, rel.texto()))

    def test_recuperacao_encontra_varios_erros(self):
        _, _, rel, _ = self.sintaxe(ler("erro_sintatico.R"))
        self.assertEqual([e.codigo for e in rel.erros], ["P1", "P1", "P1", "P3"])

    def test_arvore_de_derivacao(self):
        _, arvore, _, _ = self.sintaxe("media <- soma / quantidade")
        texto = arvore.desenhar(compacto=True)
        self.assertIn("ID(quantidade)", texto)
        self.assertIn("'/'", texto)


class TesteAutomatoComPilha(unittest.TestCase):
    def aceita(self, fonte):
        rel = Relatorio()
        tokens, _ = lexico.tokenizar(fonte, rel)
        return ap.simular([gramatica.simbolo(t) for t in tokens])[0]

    def test_so_dois_conflitos_resolvidos_pela_maior_correspondencia(self):
        self.assertEqual({(n, a) for n, a, _, _ in ap.CONFLITOS},
                         {("SomaResto", "-"), ("PosResto", "(")})

    def test_concorda_com_o_parser(self):
        casos = ["x <- 1", "f(1, a = 2)[3]$b", "if (a > 1) { b <- 2 } else { b <- 3 }",
                 "for (i in 1:10) { s <- s + i }", "x <- (1 + )", "if (a { b }", "f(1 2)",
                 "x <- function(a, b = 2) { a + b }", "}", "while (TRUE) { x <- !y }"]
        for fonte in casos:
            rel = Relatorio()
            tokens, _ = lexico.tokenizar(fonte, rel)
            _, _ = sintatico.analisar(tokens, rel)
            self.assertEqual(self.aceita(fonte), not rel.tem_erros(), fonte)

    def test_programa_completo(self):
        self.assertTrue(self.aceita(ler("programa_1_4.R")))


class TesteSemantico(unittest.TestCase):
    def codigos(self, fonte):
        rel, _ = compilar(fonte)
        return [e.codigo for e in rel.erros]

    def test_programa_sem_erros(self):
        rel, codigo = compilar(ler("programa_1_4.R"))
        self.assertFalse(rel.tem_erros(), rel.texto())
        self.assertIsNotNone(codigo)

    def test_regras(self):
        self.assertEqual(self.codigos("x <- y + 1"), ["S1"])
        self.assertEqual(self.codigos("x <- f(1)"), ["S2"])
        self.assertEqual(self.codigos("f <- function(a) { a }\nf(1, 2)"), ["S2"])
        self.assertEqual(self.codigos("return(1)"), ["S3"])
        self.assertEqual(self.codigos('x <- "a" + 1'), ["S4"])
        self.assertEqual(self.codigos('if ("a") { x <- 1 }'), ["S4"])
        self.assertEqual(self.codigos("x <- 1\nx$a"), ["S4"])
        self.assertEqual(self.codigos("x <- 1\n5 <- x"), ["S5"])
        self.assertEqual(self.codigos("f <- function(a, a) { a }"), ["S6"])

    def test_uso_adiado_dentro_de_funcao(self):
        self.assertEqual(self.codigos("f <- function() { g() }\ng <- function() { 1 }"), [])
        self.assertEqual(self.codigos("f <- function() { g() }"), ["S2"])

    def test_erros_do_exemplo(self):
        rel, _ = compilar(ler("erro_semantico.R"))
        self.assertEqual([e.codigo for e in rel.erros], ["S1", "S2", "S4", "S2", "S3", "S5", "S4"])


class TesteSintese(unittest.TestCase):
    def test_programa_do_item_1_4(self):
        saida = executar(ler("programa_1_4.R"))
        esperado = (
            "==================================================\n"
            "       RELATÓRIO DE DESEMPENHO DA TURMA           \n"
            "==================================================\n\n"
            "    Nome  P1  P2 MediaFinal      Status\n"
            "1    Ana 8.5 7.5       8.00    Aprovado\n"
            "2  Bruno 4.0 5.5       4.75   Reprovado\n"
            "3  Carla 6.0 6.5       6.25 Recuperacao\n"
            "4 Daniel 2.5 3.0       2.75   Reprovado\n"
            "\n--------------------------------------------------\n"
            "Resumo Estatístico Geral:\n"
            "Média Geral da Turma: 5.44 \n"
            "==================================================\n")
        self.assertEqual(saida, esperado)

    def test_aritmetica_e_vetores(self):
        self.assertEqual(executar("x <- c(1, 2, 3) * 2\nprint(x)"), "[1] 2 4 6\n")
        self.assertEqual(executar("print(2 ^ 3 ^ 2)"), "[1] 512\n")
        self.assertEqual(executar("print(7 / 2)"), "[1] 3.5\n")
        self.assertEqual(executar("x <- 10\nx <- x - 3 - 2\nprint(x)"), "[1] 5\n")
        self.assertEqual(executar("print(-3 + 5)"), "[1] 2\n")

    def test_controle_de_fluxo(self):
        fonte = "s <- 0\nfor (i in 1:10) { s <- s + i }\nprint(s)\n" \
                "n <- 0\nwhile (n < 3) { n <- n + 1 }\nprint(n)"
        self.assertEqual(executar(fonte), "[1] 55\n[1] 3\n")

    def test_funcao_retorno_implicito_e_padrao(self):
        fonte = "soma <- function(a, b = 10) { a + b }\nprint(soma(1))\nprint(soma(1, b = 2))"
        self.assertEqual(executar(fonte), "[1] 11\n[1] 3\n")

    def test_impressao_automatica_e_strings(self):
        self.assertEqual(executar('x <- "oi"\nx'), '[1] "oi"\n')
        self.assertEqual(executar('cat("a", 1.5, TRUE, "\\n")'), "a 1.5 TRUE \n")

    def test_indices_comecam_em_1(self):
        self.assertEqual(executar("v <- c(10, 20, 30)\nprint(v[1])\nv[2] <- 99\nprint(v)"),
                         "[1] 10\n[1] 10 99 30\n")


if __name__ == "__main__":
    unittest.main()
