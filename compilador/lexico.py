"""Análise léxica: AFD do item 2.1.1 + reconhecedores diretos (itens 3.1.1.1 e 3.1.1.2).

Funciona sob demanda: o analisador sintático chama proximo_token().
"""
from .erros import MuitosErros

PALAVRAS_RESERVADAS = {
    "if", "else", "repeat", "while", "function", "for", "in", "next", "break",
    "TRUE", "FALSE", "NULL", "NA", "Inf", "NaN",
}
DELIMITADORES = set("(){}[],;")
OPERADORES = set("+-*/^%:$")

# Classes de entrada do AFD (colunas da tabela do item 2.1.1)
# L = letra, D = dígito e os símbolos . _ < > = ! -
# Estados: q0..q14. Transições indefinidas não aparecem no dicionário.
DELTA = {
    (0, "L"): 1, (0, "."): 2, (0, "D"): 3, (0, "<"): 6, (0, ">"): 9,
    (0, "="): 11, (0, "!"): 13,
    (1, "L"): 1, (1, "D"): 1, (1, "."): 1, (1, "_"): 1,
    (2, "L"): 1, (2, "."): 1, (2, "_"): 1,
    (3, "D"): 3, (3, "."): 4,
    (4, "D"): 5,
    (5, "D"): 5,
    (6, "-"): 7, (6, "="): 8,
    (9, "="): 10,
    (11, "="): 12,
    (13, "="): 14,
}
# Estados finais e o tipo de token de cada um
FINAIS = {
    1: "ID", 2: "ID", 3: "NUM", 5: "NUM",
    6: "REL", 7: "ATRIB", 8: "REL", 9: "REL", 10: "REL",
    11: "ATRIB", 12: "REL", 13: "NAO", 14: "REL",
}
ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "r": "\r", "0": "\0"}


class Token:
    def __init__(self, tipo, lexema, linha, coluna, valor=None, indice=None):
        self.tipo = tipo        # PR, ID, NUM, REL, ATRIB, NAO, OP, DELIM, STRING, FIM
        self.lexema = lexema
        self.linha = linha
        self.coluna = coluna
        self.valor = valor      # valor numérico (NUM) ou texto sem aspas (STRING)
        self.indice = indice    # índice na tabela de símbolos (ID)

    def __repr__(self):
        return f"{self.tipo}({self.lexema})"


def classe(c):
    """Classificador de caracteres (módulo 2 da arquitetura)."""
    if c.isascii() and c.isalpha():
        return "L"
    if c in "0123456789":
        return "D"
    if c in "._<>=!-":
        return c
    return None


class Lexico:
    def __init__(self, fonte, relatorio):
        self.fonte = fonte
        self.pos = 0
        self.linha = 1
        self.coluna = 1
        self.relatorio = relatorio
        self.tabela_simbolos = {}   # lexema -> (índice, linha da 1ª ocorrência)

    # ---- Leitor de caracteres (módulo 1) ----
    def espiar(self):
        return self.fonte[self.pos] if self.pos < len(self.fonte) else ""

    def proximo(self):
        c = self.fonte[self.pos]
        self.pos += 1
        if c == "\n":
            self.linha += 1
            self.coluna = 1
        else:
            self.coluna += 1
        return c

    # ---- Módulo de tratamento de erros (módulo 7) ----
    def erro(self, codigo, mensagem, linha, coluna):
        self.relatorio.registrar("léxico", codigo, mensagem, linha, coluna)

    # ---- Laço principal (Figura 2) ----
    def proximo_token(self):
        while True:                                            # N2
            c = self.espiar()
            if c == "":                                        # N3 / N4
                return Token("FIM", "", self.linha, self.coluna)
            if c in " \t\r\n\f":                               # N5 / N6
                self.proximo()
                continue
            if c == "#":                                       # N7 / N8
                while self.espiar() not in ("", "\n"):
                    self.proximo()
                continue
            linha, col = self.linha, self.coluna
            if c == '"':                                       # N9 / N10 / N11
                tok = self._string(linha, col)
                if tok is None:                                # E4
                    continue
                return tok
            if c in DELIMITADORES:                             # N12 / N13
                self.proximo()
                return Token("DELIM", c, linha, col)
            if c in OPERADORES:
                self.proximo()
                return Token("OP", c, linha, col)
            if classe(c) is not None and c != "-" and c != "_":   # N14
                tok = self._afd(linha, col)                    # N15 / N16
                if tok is None:
                    continue                                   # E2 ou E3
                return tok
            if c == "_":                                       # N17
                lex = self._consumir_sequencia()
                self.erro("E3", f"palavra malformada '{lex}'", linha, col)
            else:
                self.proximo()
                self.erro("E1", f"caractere '{c}' não pertence à linguagem", linha, col)

    def _consumir_sequencia(self):
        """E3: consome a sequência máxima de L, D, '.' e '_'."""
        lex = ""
        while self.espiar() != "" and classe(self.espiar()) in ("L", "D", ".", "_"):
            lex += self.proximo()
        return lex

    def _string(self, linha, col):
        lexema = self.proximo()          # aspas de abertura
        texto = ""
        while True:
            c = self.espiar()
            if c == "":                                        # E4
                self.erro("E4", "string não terminada", linha, col)
                return None
            self.proximo()
            lexema += c
            if c == "\\":
                if self.espiar() == "":
                    continue
                d = self.proximo()
                lexema += d
                texto += ESCAPES.get(d, "\\" + d)
            elif c == '"':
                return Token("STRING", lexema, linha, col, valor=texto)
            else:
                texto += c

    def _afd(self, linha, col):
        """Figura 3: reconhecimento pelo AFD com maior lexema possível."""
        c = self.proximo()
        estado = DELTA[(0, classe(c))]                         # N15
        lexema = c
        while True:                                            # M2, M3, M4
            p = self.espiar()
            prox = DELTA.get((estado, classe(p))) if p != "" else None
            if prox is None:
                break
            lexema += self.proximo()
            estado = prox
        if estado not in FINAIS:                               # M5: só pode ser q4
            self.erro("E2", f"número real malformado '{lexema}'; "
                            f"esperado dígito após '.'", linha, col)
            return None
        cp = classe(p) if p != "" else None                    # M6: fronteira inválida
        if (estado in (3, 5) and cp in ("L", "_")) or (estado == 2 and cp == "D"):
            lexema += self._consumir_sequencia()
            self.erro("E3", f"palavra malformada '{lexema}'", linha, col)
            return None
        if estado in (1, 2):                                   # M7 / M8 / M9 / M10
            if lexema in PALAVRAS_RESERVADAS:
                return Token("PR", lexema, linha, col)
            if lexema not in self.tabela_simbolos:
                self.tabela_simbolos[lexema] = (len(self.tabela_simbolos) + 1, linha)
            return Token("ID", lexema, linha, col,
                         indice=self.tabela_simbolos[lexema][0])
        tipo = FINAIS[estado]                                  # M11
        if tipo == "NUM":
            valor = float(lexema) if "." in lexema else int(lexema)
            return Token("NUM", lexema, linha, col, valor=valor)
        return Token(tipo, lexema, linha, col)


def tokenizar(fonte, relatorio):
    """Roda o analisador léxico até o fim. Retorna (tokens, tabela de símbolos)."""
    lex = Lexico(fonte, relatorio)
    tokens = []
    try:
        while True:
            t = lex.proximo_token()
            tokens.append(t)
            if t.tipo == "FIM":
                break
    except MuitosErros:
        relatorio.abortado = True
        tokens.append(Token("FIM", "", lex.linha, lex.coluna))
    return tokens, lex.tabela_simbolos
