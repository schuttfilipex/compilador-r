"""Etapa de síntese: gera código Python a partir da AST e o executa.

Cada construção de R vira uma construção Python equivalente; operações de R
(vetorização, índices a partir de 1, data.frame) ficam na biblioteca runtime_r.
"""
import keyword

from .sintatico import (Num, Str, Lit, Nome, Unario, Binario, Chamada, Indice, Dolar,
                        Funcao, Bloco, Atrib, Se, Para, Enquanto, ExprCmd)

NATIVAS = {
    "c": "rt.c", "sum": "rt.sum_", "length": "rt.length", "nrow": "rt.nrow",
    "data.frame": "rt.data_frame", "print": "rt.print_", "cat": "rt.cat", "round": "rt.round_",
}
LITERAIS = {"TRUE": "True", "FALSE": "False", "NULL": "None", "NA": "rt.NA",
            "Inf": "rt.INF", "NaN": "rt.NAN"}


def py_nome(nome):
    """Troca '.' por '__' e evita palavras reservadas do Python."""
    n = nome.replace(".", "__")
    if keyword.iskeyword(n) or n in ("rt", "None", "True", "False") or n.startswith("__"):
        n += "_r"
    return n


class Gerador:
    def __init__(self, programa):
        self.programa = programa
        self.linhas = []
        self.nivel = 0
        self.definidas = self._nomes_definidos(programa)

    def _nomes_definidos(self, programa):
        nomes = set()

        def visita(c):
            if isinstance(c, Atrib) and isinstance(c.alvo, Nome):
                nomes.add(c.alvo.id)
            for attr in ("entao", "senao", "corpo"):
                v = getattr(c, attr, None)
                if isinstance(v, Bloco):
                    for x in v.cmds:
                        visita(x)
                elif isinstance(v, Se):
                    visita(v)
            if isinstance(c, Atrib) and isinstance(c.valor, Funcao):
                for x in c.valor.corpo.cmds:
                    visita(x)
        for c in programa.cmds:
            visita(c)
        return nomes

    def emit(self, texto):
        self.linhas.append("    " * self.nivel + texto)

    def gerar(self):
        self.emit("# Código gerado pelo compilador de R (subconjunto) -> Python")
        self.emit("from compilador import runtime_r as rt")
        self.emit("")
        for c in self.programa.cmds:
            self.cmd(c, topo=True)
        return "\n".join(self.linhas) + "\n"

    # ---------- comandos ----------
    def bloco(self, b, retorna_ultimo=False):
        self.nivel += 1
        n = len(self.linhas)
        for k, c in enumerate(b.cmds):
            ultimo = retorna_ultimo and k == len(b.cmds) - 1
            self.cmd(c, retorna=ultimo)
        if len(self.linhas) == n:
            self.emit("pass")
        self.nivel -= 1

    def cmd(self, c, topo=False, retorna=False):
        if isinstance(c, Atrib):
            self.atrib(c)
        elif isinstance(c, Se):
            self.se(c, "if")
        elif isinstance(c, Para):
            self.emit(f"for {py_nome(c.var)} in rt.para({self.expr(c.seq)}):")
            self.bloco(c.corpo)
        elif isinstance(c, Enquanto):
            self.emit(f"while rt.cond({self.expr(c.cond)}):")
            self.bloco(c.corpo)
        elif isinstance(c, ExprCmd):
            e = c.expr
            if isinstance(e, Chamada) and isinstance(e.func, Nome) and e.func.id == "return":
                self.emit("return " + (self.expr(e.args[0][1]) if e.args else "None"))
            elif retorna:
                self.emit("return " + self.expr(e))
            elif topo and not (isinstance(e, Chamada) and isinstance(e.func, Nome)
                               and e.func.id in ("cat", "print")):
                self.emit(f"rt.auto_print({self.expr(e)})")
            else:
                self.emit(self.expr(e))

    def se(self, c, palavra):
        self.emit(f"{palavra} rt.cond({self.expr(c.cond)}):")
        self.bloco(c.entao)
        if isinstance(c.senao, Se):
            self.se(c.senao, "elif")
        elif c.senao is not None:
            self.emit("else:")
            self.bloco(c.senao)

    def atrib(self, c):
        alvo = c.alvo
        if isinstance(alvo, Nome):
            if isinstance(c.valor, Funcao):
                f = c.valor
                params = ", ".join(py_nome(p) + (f"={self.expr(d)}" if d is not None else "")
                                   for p, d in f.params)
                self.emit(f"def {py_nome(alvo.id)}({params}):")
                self.bloco(f.corpo, retorna_ultimo=True)
            else:
                self.emit(f"{py_nome(alvo.id)} = {self.expr(c.valor)}")
        elif isinstance(alvo, Dolar):
            self.emit(f"rt.set_dolar({self.expr(alvo.base)}, {alvo.campo!r}, {self.expr(c.valor)})")
        elif isinstance(alvo, Indice):
            self.emit(f"rt.set_index({self.expr(alvo.base)}, {self.expr(alvo.indice)}, {self.expr(c.valor)})")

    # ---------- expressões ----------
    def expr(self, e):
        if isinstance(e, Num):
            return repr(e.valor)
        if isinstance(e, Str):
            return repr(e.valor)
        if isinstance(e, Lit):
            return LITERAIS[e.nome]
        if isinstance(e, Nome):
            return py_nome(e.id)
        if isinstance(e, Unario):
            return f"rt.neg({self.expr(e.expr)})" if e.op == "-" else f"rt.nao({self.expr(e.expr)})"
        if isinstance(e, Binario):
            a, b = self.expr(e.esq), self.expr(e.dir)
            if e.op == ":":
                return f"rt.seq({a}, {b})"
            if e.op in ("+", "-", "*", "/", "^"):
                return f"rt.aritm({e.op!r}, {a}, {b})"
            return f"rt.rel({e.op!r}, {a}, {b})"
        if isinstance(e, Dolar):
            return f"rt.dolar({self.expr(e.base)}, {e.campo!r})"
        if isinstance(e, Indice):
            return f"rt.index({self.expr(e.base)}, {self.expr(e.indice)})"
        if isinstance(e, Chamada):
            if isinstance(e.func, Nome) and e.func.id in NATIVAS and e.func.id not in self.definidas:
                f = NATIVAS[e.func.id]
            else:
                f = self.expr(e.func)
            pos = [self.expr(a) for n, a in e.args if n is None]
            nom = [(n, self.expr(a)) for n, a in e.args if n is not None]
            partes = pos
            if nom:
                partes = partes + ["**{" + ", ".join(f"{n!r}: {v}" for n, v in nom) + "}"]
            return f"{f}({', '.join(partes)})"
        raise ValueError(f"expressão não suportada na síntese: {type(e).__name__}")


def gerar_python(programa):
    return Gerador(programa).gerar()


def executar(codigo):
    """Executa o código gerado (as funções nativas ficam em compilador.runtime_r)."""
    exec(compile(codigo, "<codigo_gerado>", "exec"), {"__name__": "__r__"})
