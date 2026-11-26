"""Análise sintática: descendente recursivo preditivo (LL(1)) sobre a GLC simplificada.

Cada não terminal da gramática (gramatica.py) é um método com o mesmo nome.
O analisador devolve a árvore sintática abstrata (AST) e também registra a
árvore de derivação (classe Arvore), usada na exemplificação do relatório.
"""
from dataclasses import dataclass, field
from typing import Any, List, Optional

from .gramatica import FIRST, simbolo


# ---------------- AST ----------------
@dataclass
class No:
    linha: int = 0
    coluna: int = 0


@dataclass
class Num(No):
    valor: Any = 0


@dataclass
class Str(No):
    valor: str = ""


@dataclass
class Lit(No):
    nome: str = ""


@dataclass
class Nome(No):
    id: str = ""


@dataclass
class Unario(No):
    op: str = ""
    expr: Any = None


@dataclass
class Binario(No):
    op: str = ""
    esq: Any = None
    dir: Any = None


@dataclass
class Chamada(No):
    func: Any = None
    args: List = field(default_factory=list)      # lista de (nome ou None, expr)


@dataclass
class Indice(No):
    base: Any = None
    indice: Any = None


@dataclass
class Dolar(No):
    base: Any = None
    campo: str = ""


@dataclass
class Funcao(No):
    params: List = field(default_factory=list)    # lista de (nome, padrão ou None)
    corpo: Any = None


@dataclass
class Bloco(No):
    cmds: List = field(default_factory=list)


@dataclass
class Atrib(No):
    alvo: Any = None
    valor: Any = None
    op: str = "<-"


@dataclass
class Se(No):
    cond: Any = None
    entao: Any = None
    senao: Optional[Any] = None     # Bloco, Se (else if) ou None


@dataclass
class Para(No):
    var: str = ""
    seq: Any = None
    corpo: Any = None


@dataclass
class Enquanto(No):
    cond: Any = None
    corpo: Any = None


@dataclass
class ExprCmd(No):
    expr: Any = None


@dataclass
class Programa(No):
    cmds: List = field(default_factory=list)


# ---------------- Árvore de derivação ----------------
class Arvore:
    def __init__(self, nome, tok=None):
        self.nome = nome
        self.tok = tok
        self.filhos = []

    def rotulo(self):
        if self.tok is not None:
            t = self.tok
            if t.tipo in ("ID", "NUM", "STRING"):
                return f"{t.tipo}({t.lexema})"
            if t.tipo == "FIM":
                return "FIM"
            return f"'{t.lexema}'"
        return self.nome

    def _vazio(self):
        return self.tok is None and all(f.nome == "ε" for f in self.filhos) and self.filhos != [] \
            or (self.nome == "ε")

    def desenhar(self, compacto=False):
        linhas = []
        self._desenhar(linhas, "", True, True, compacto)
        return "\n".join(linhas)

    def _visiveis(self, compacto):
        if not compacto:
            return self.filhos
        return [f for f in self.filhos if not f._vazio()]

    def _desenhar(self, linhas, prefixo, ultimo, raiz, compacto):
        no, rot = self, self.rotulo()
        if compacto:   # cadeia de não terminais com um único filho: Expr ⋯ Prim
            cadeia = [no]
            while no.tok is None and len(no._visiveis(True)) == 1 and \
                    no._visiveis(True)[0].tok is None:
                no = no._visiveis(True)[0]
                cadeia.append(no)
            if len(cadeia) > 2:
                rot = f"{cadeia[0].nome} ⋯ {cadeia[-1].nome}"
            elif len(cadeia) == 2:
                rot = f"{cadeia[0].nome} → {cadeia[1].nome}"
            elif no.tok is None and len(no._visiveis(True)) == 1:
                pass
        if raiz:
            linhas.append(rot)
            novo_prefixo = ""
        else:
            linhas.append(prefixo + ("└── " if ultimo else "├── ") + rot)
            novo_prefixo = prefixo + ("    " if ultimo else "│   ")
        filhos = no._visiveis(compacto)
        for i, f in enumerate(filhos):
            f._desenhar(linhas, novo_prefixo, i == len(filhos) - 1, False, compacto)


# ---------------- Analisador ----------------
class ErroSintatico(Exception):
    pass


def descricao(s):
    nomes = {"ID": "identificador", "NUM": "número", "STRING": "string",
             "LIT": "valor literal", "FIM": "fim do arquivo", "REL": "operador relacional"}
    return nomes.get(s, f"'{s}'")


def nt(metodo):
    """Decorador: registra o não terminal na árvore de derivação."""
    def f(self, *a):
        no = Arvore(metodo.__name__)
        self.pilha[-1].filhos.append(no)
        self.pilha.append(no)
        try:
            return metodo(self, *a)
        finally:
            self.pilha.pop()
    f.__name__ = metodo.__name__
    return f


class Parser:
    def __init__(self, tokens, relatorio):
        self.tokens = tokens
        self.i = 0
        self.rel = relatorio
        self.raiz = Arvore("Programa")
        self.pilha = [self.raiz]
        self.atual_erro_pos = -1

    # --- utilidades ---
    @property
    def tok(self):
        return self.tokens[self.i]

    @property
    def s(self):
        return simbolo(self.tokens[self.i])

    def avancar(self):
        if self.tokens[self.i].tipo != "FIM":
            self.i += 1

    def casa(self, esperado):
        t = self.tok
        if self.s == esperado:
            self.pilha[-1].filhos.append(Arvore(esperado, t))
            self.avancar()
            return t
        raise self.erro("P1", f"esperado {descricao(esperado)}, encontrado {self._achado()}")

    def _achado(self):
        t = self.tok
        return "fim do arquivo" if t.tipo == "FIM" else f"'{t.lexema}'"

    def erro(self, codigo, msg):
        t = self.tok
        self.rel.registrar("sintático", codigo, msg, t.linha, t.coluna)
        return ErroSintatico(msg)

    def eps(self):
        self.pilha[-1].filhos.append(Arvore("ε"))

    # --- não terminais ---
    def Programa(self):
        corpo = self.Lista(self.raiz, topo=True)
        self.casa("FIM")
        return Programa(1, 1, corpo)

    def Lista(self, pai, topo=False):
        """Lista -> Cmd Lista | ';' Lista | ε  (feita em laço, mantendo o aninhamento da árvore)"""
        cmds = []
        lista = Arvore("Lista")
        pai.filhos.append(lista)
        while True:
            s = self.s
            if s in FIRST["Cmd"]:
                self.pilha.append(lista)
                try:
                    cmds.append(self.Cmd())
                except ErroSintatico:
                    self.ressincronizar()
                finally:
                    self.pilha.pop()
            elif s == ";":
                lista.filhos.append(Arvore(";", self.tok))
                self.avancar()
            elif s == "FIM" or (s == "}" and not topo):
                lista.filhos.append(Arvore("ε"))
                return cmds
            else:
                try:
                    if s == "}":
                        self.erro("P1", "'}' inesperado: não há '{' correspondente")
                        self.avancar()
                        continue
                    if s in ("repeat", "next", "break"):
                        raise self.erro("P3", f"construção '{s}' não suportada por este compilador")
                    raise self.erro("P1", f"comando inesperado: {self._achado()}")
                except ErroSintatico:
                    self.ressincronizar()
                continue
            nova = Arvore("Lista")
            lista.filhos.append(nova)
            lista = nova

    def ressincronizar(self):
        """Recuperação em modo pânico (X do tratamento de erros sintáticos).

        Descarta tokens até o fim da linha do erro ou até um token de sincronismo
        (';', '}', 'if', 'for', 'while'). Um '{' descartado leva junto o bloco
        inteiro, para não gerar erros em cascata.
        """
        linha_erro = self.tok.linha
        inicio = self.i
        profundidade = 0
        while self.tok.tipo != "FIM":
            s = self.s
            if s == "{":
                profundidade += 1
            elif s == "}":
                if profundidade == 0:
                    break
                profundidade -= 1
                if profundidade == 0:
                    self.avancar()
                    break
            elif profundidade == 0 and (s in (";", "if", "for", "while")
                                        or self.tok.linha > linha_erro):
                break
            self.avancar()
        if self.i == inicio and self.tok.tipo != "FIM" and self.s != "}":
            self.avancar()          # garante progresso

    @nt
    def Cmd(self):
        t = self.tok
        s = self.s
        if s == "if":
            return self.CmdIf()
        if s == "for":
            self.casa("for"); self.casa("(")
            var = self.casa("ID").lexema
            self.casa("in")
            seq = self.Expr()
            self.casa(")")
            return Para(t.linha, t.coluna, var, seq, self.Bloco())
        if s == "while":
            self.casa("while"); self.casa("(")
            cond = self.Expr()
            self.casa(")")
            return Enquanto(t.linha, t.coluna, cond, self.Bloco())
        e = self.Expr()
        r = self.CmdResto()
        if r is None:
            return ExprCmd(t.linha, t.coluna, e)
        op, valor = r
        return Atrib(t.linha, t.coluna, e, valor, op)

    @nt
    def CmdResto(self):
        if self.s in ("<-", "="):
            op = self.casa(self.s).lexema
            return op, self.Expr()
        self.eps()
        return None

    @nt
    def CmdIf(self):
        t = self.casa("if")
        self.casa("(")
        cond = self.Expr()
        self.casa(")")
        entao = self.Bloco()
        return Se(t.linha, t.coluna, cond, entao, self.IfResto())

    @nt
    def IfResto(self):
        if self.s == "else":
            self.casa("else")
            return self.ElseCorpo()
        self.eps()
        return None

    @nt
    def ElseCorpo(self):
        if self.s == "if":
            return self.CmdIf()
        return self.Bloco()

    @nt
    def Bloco(self):
        t = self.casa("{")
        cmds = self.Lista(self.pilha[-1])
        if self.s != "}":
            if self.s == "FIM":
                raise self.erro("P2", "bloco não fechado: esperado '}' antes do fim do arquivo")
            raise self.erro("P1", f"esperado '}}', encontrado {self._achado()}")
        self.casa("}")
        return Bloco(t.linha, t.coluna, cmds)

    @nt
    def Expr(self):
        if self.s == "!":
            t = self.casa("!")
            return Unario(t.linha, t.coluna, "!", self.Expr())
        return self.Rel()

    @nt
    def Rel(self):
        e = self.Soma()
        return self.RelResto(e)

    @nt
    def RelResto(self, esq):
        if self.s == "REL":
            t = self.casa("REL")
            return Binario(t.linha, t.coluna, t.lexema, esq, self.Soma())
        self.eps()
        return esq

    @nt
    def Soma(self):
        return self.SomaResto(self.Termo())

    @nt
    def SomaResto(self, esq):
        if self.s in ("+", "-"):
            t = self.casa(self.s)
            d = self.Termo()
            return self.SomaResto(Binario(t.linha, t.coluna, t.lexema, esq, d))
        self.eps()
        return esq

    @nt
    def Termo(self):
        return self.TermoResto(self.Seq())

    @nt
    def TermoResto(self, esq):
        if self.s in ("*", "/"):
            t = self.casa(self.s)
            d = self.Seq()
            return self.TermoResto(Binario(t.linha, t.coluna, t.lexema, esq, d))
        self.eps()
        return esq

    @nt
    def Seq(self):
        return self.SeqResto(self.Unario())

    @nt
    def SeqResto(self, esq):
        if self.s == ":":
            t = self.casa(":")
            d = self.Unario()
            return self.SeqResto(Binario(t.linha, t.coluna, ":", esq, d))
        self.eps()
        return esq

    @nt
    def Unario(self):
        if self.s == "-":
            t = self.casa("-")
            return Unario(t.linha, t.coluna, "-", self.Unario())
        return self.Pot()

    @nt
    def Pot(self):
        return self.PotResto(self.Pos())

    @nt
    def PotResto(self, esq):
        if self.s == "^":
            t = self.casa("^")
            return Binario(t.linha, t.coluna, "^", esq, self.Unario())
        self.eps()
        return esq

    @nt
    def Pos(self):
        return self.PosResto(self.Prim())

    @nt
    def PosResto(self, base):
        s = self.s
        if s == "$":
            t = self.casa("$")
            campo = self.casa("ID").lexema
            return self.PosResto(Dolar(t.linha, t.coluna, base, campo))
        if s == "[":
            t = self.casa("[")
            idx = self.Expr()
            self.casa("]")
            return self.PosResto(Indice(t.linha, t.coluna, base, idx))
        if s == "(":
            t = self.casa("(")
            args = self.Args()
            self.casa(")")
            ref = base if isinstance(base, Nome) else t
            return self.PosResto(Chamada(ref.linha, ref.coluna, base, args))
        self.eps()
        return base

    @nt
    def Prim(self):
        t, s = self.tok, self.s
        if s == "ID":
            self.casa("ID")
            return Nome(t.linha, t.coluna, t.lexema)
        if s == "NUM":
            self.casa("NUM")
            return Num(t.linha, t.coluna, t.valor)
        if s == "STRING":
            self.casa("STRING")
            return Str(t.linha, t.coluna, t.valor)
        if s == "LIT":
            self.casa("LIT")
            return Lit(t.linha, t.coluna, t.lexema)
        if s == "(":
            self.casa("(")
            e = self.Expr()
            self.casa(")")
            return e
        if s == "function":
            self.casa("function"); self.casa("(")
            params = self.Params()
            self.casa(")")
            return Funcao(t.linha, t.coluna, params, self.Bloco())
        raise self.erro("P1", f"esperado expressão, encontrado {self._achado()}")

    @nt
    def Args(self):
        if self.s in FIRST["Expr"]:
            args = [self.Arg()]
            return self.ArgsResto(args)
        self.eps()
        return []

    @nt
    def ArgsResto(self, args):
        if self.s == ",":
            self.casa(",")
            args.append(self.Arg())
            return self.ArgsResto(args)
        self.eps()
        return args

    @nt
    def Arg(self):
        t = self.tok
        e = self.Expr()
        v = self.ArgResto()
        if v is None:
            return (None, e)
        if not isinstance(e, Nome):
            self.rel.registrar("sintático", "P1", "nome de argumento inválido: esperado identificador",
                               t.linha, t.coluna)
            raise ErroSintatico("nome de argumento inválido")
        return (e.id, v)

    @nt
    def ArgResto(self):
        if self.s == "=":
            self.casa("=")
            return self.Expr()
        self.eps()
        return None

    @nt
    def Params(self):
        if self.s == "ID":
            ps = [self.Param()]
            return self.ParamsResto(ps)
        self.eps()
        return []

    @nt
    def ParamsResto(self, ps):
        if self.s == ",":
            self.casa(",")
            ps.append(self.Param())
            return self.ParamsResto(ps)
        self.eps()
        return ps

    @nt
    def Param(self):
        nome = self.casa("ID").lexema
        padrao = self.ParamResto()
        return (nome, padrao)

    @nt
    def ParamResto(self):
        if self.s == "=":
            self.casa("=")
            return self.Expr()
        self.eps()
        return None


def analisar(tokens, relatorio):
    """Retorna (AST, árvore de derivação)."""
    p = Parser(tokens, relatorio)
    try:
        ast = p.Programa()
    except ErroSintatico:
        ast = None
    return ast, p.raiz
