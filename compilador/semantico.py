"""Análise semântica: tabela de símbolos com escopos e verificação simples de tipos.

Regras (item 3.1.3 do relatório):
  S1  identificador usado sem ter sido declarado (atribuído, parâmetro ou variável do for)
  S2  chamada de função inexistente ou com número/nomes de argumentos incompatíveis
  S3  'return' fora de função ou usado dentro de uma expressão
  S4  incompatibilidade de tipos (aritmética com string, condição string, '$' fora de data.frame)
  S5  lado esquerdo de atribuição inválido ou função anônima fora de uma atribuição
  S6  parâmetro de função repetido
"""
from .sintatico import (Num, Str, Lit, Nome, Unario, Binario, Chamada, Indice, Dolar,
                        Funcao, Bloco, Atrib, Se, Para, Enquanto, ExprCmd)

# nome: (mínimo de argumentos, máximo ou None, tipo do resultado)
BUILTINS = {
    "c": (0, None, "vetor"),
    "sum": (1, 1, "num"),
    "length": (1, 1, "num"),
    "nrow": (1, 1, "num"),
    "data.frame": (0, None, "df"),
    "print": (1, 1, "nulo"),
    "cat": (0, None, "nulo"),
    "round": (1, 2, "num"),
    "return": (0, 1, "?"),
}


class Simbolo:
    def __init__(self, nome, categoria, tipo, escopo, linha, aridade=None):
        self.nome = nome
        self.categoria = categoria    # variável, parâmetro, função
        self.tipo = tipo
        self.escopo = escopo
        self.linha = linha
        self.aridade = aridade        # (mínimo, máximo) para funções


class Escopo:
    def __init__(self, nome, pai=None):
        self.nome = nome
        self.pai = pai
        self.simbolos = {}

    def buscar(self, nome):
        e = self
        while e is not None:
            if nome in e.simbolos:
                return e.simbolos[nome]
            e = e.pai
        return None


class Semantico:
    def __init__(self, relatorio):
        self.rel = relatorio
        self.global_ = Escopo("global")
        self.escopo = self.global_
        self.todos = []          # todos os símbolos declarados (para a tabela do relatório)
        self.pendentes = []      # usos dentro de funções, conferidos no fim (S1/S2 adiados)
        self.em_funcao = 0

    def erro(self, codigo, msg, no):
        self.rel.registrar("semântico", codigo, msg, no.linha, no.coluna)

    def declarar(self, nome, categoria, tipo, linha, aridade=None):
        s = self.escopo.simbolos.get(nome)
        if s is None:
            s = Simbolo(nome, categoria, tipo, self.escopo.nome, linha, aridade)
            self.escopo.simbolos[nome] = s
            self.todos.append(s)
        else:
            s.tipo = tipo
            if categoria == "função":
                s.categoria, s.aridade = categoria, aridade
        return s

    # ---------- comandos ----------
    def analisar(self, programa):
        for c in programa.cmds:
            self.cmd(c)
        for nome, no, escopo, eh_chamada in self.pendentes:       # usos adiados
            if escopo.buscar(nome) is None and nome not in BUILTINS:
                if eh_chamada:
                    self.erro("S2", f"função '{nome}' não definida", no)
                else:
                    self.erro("S1", f"variável '{nome}' não declarada", no)
        return self.todos

    def bloco(self, b):
        for c in b.cmds:
            self.cmd(c)

    def cmd(self, c):
        if isinstance(c, Atrib):
            self.atribuicao(c)
        elif isinstance(c, Se):
            self.condicao(c.cond)
            self.bloco(c.entao)
            if isinstance(c.senao, Se):
                self.cmd(c.senao)
            elif c.senao is not None:
                self.bloco(c.senao)
        elif isinstance(c, Para):
            self.expr(c.seq)
            self.declarar(c.var, "variável", "num", c.linha)
            self.bloco(c.corpo)
        elif isinstance(c, Enquanto):
            self.condicao(c.cond)
            self.bloco(c.corpo)
        elif isinstance(c, ExprCmd):
            e = c.expr
            if isinstance(e, Chamada) and isinstance(e.func, Nome) and e.func.id == "return":
                self.retorno(e)
            else:
                self.expr(e)

    def retorno(self, e):
        if self.em_funcao == 0:
            self.erro("S3", "'return' fora de uma função", e)
        for _, a in e.args:
            self.expr(a)
        if len(e.args) > 1:
            self.erro("S2", "função 'return' espera no máximo 1 argumento", e)

    def condicao(self, e):
        t = self.expr(e)
        if t == "str":
            self.erro("S4", "a condição deve ser lógica ou numérica, mas é string", e)

    def atribuicao(self, c):
        alvo = c.alvo
        if isinstance(alvo, Nome):
            if isinstance(c.valor, Funcao):
                self.definir_funcao(alvo.id, c.valor, c)
                return
            t = self.expr(c.valor)
            self.declarar(alvo.id, "variável", t, c.linha)
        elif isinstance(alvo, (Dolar, Indice)) and isinstance(alvo.base, Nome):
            self.expr(c.valor)
            self.expr(alvo)                       # a base precisa existir
        else:
            self.expr(c.valor)
            self.erro("S5", "lado esquerdo da atribuição inválido", c.alvo)

    def definir_funcao(self, nome, f, c):
        nomes = [p for p, _ in f.params]
        for i, p in enumerate(nomes):
            if p in nomes[:i]:
                self.erro("S6", f"parâmetro '{p}' repetido na função '{nome}'", f)
        minimo = sum(1 for _, d in f.params if d is None)
        self.declarar(nome, "função", "função", c.linha, (minimo, len(f.params)))
        externo = self.escopo
        self.escopo = Escopo(nome, externo)
        self.em_funcao += 1
        for p, d in f.params:
            if d is not None:
                self.expr(d)
            self.declarar(p, "parâmetro", "?", f.linha)
        self.bloco(f.corpo)
        self.em_funcao -= 1
        self.escopo = externo

    # ---------- expressões (devolvem o tipo: num, str, lgl, vetor, df, nulo, função, ?) ----------
    def expr(self, e):
        if isinstance(e, Num):
            return "num"
        if isinstance(e, Str):
            return "str"
        if isinstance(e, Lit):
            return {"TRUE": "lgl", "FALSE": "lgl", "NULL": "nulo", "NA": "?"}.get(e.nome, "num")
        if isinstance(e, Nome):
            return self.usar(e)
        if isinstance(e, Unario):
            t = self.expr(e.expr)
            if e.op == "-" and t == "str":
                self.erro("S4", "operador '-' não se aplica a string", e)
            return "lgl" if e.op == "!" else "num"
        if isinstance(e, Binario):
            return self.binario(e)
        if isinstance(e, Chamada):
            return self.chamada(e)
        if isinstance(e, Indice):
            self.expr(e.base)
            self.expr(e.indice)
            return "?"
        if isinstance(e, Dolar):
            t = self.expr(e.base)
            if t not in ("df", "?"):
                self.erro("S4", "o operador '$' só se aplica a data.frame", e)
            return "vetor"
        if isinstance(e, Funcao):
            self.erro("S5", "função anônima só pode ser atribuída a um nome", e)
            return "função"
        return "?"

    def usar(self, e, eh_chamada=False):
        s = self.escopo.buscar(e.id)
        if s is None:
            if e.id in BUILTINS and eh_chamada:
                return "função"
            if self.em_funcao:
                self.pendentes.append((e.id, e, self.escopo, eh_chamada))
            else:
                self.erro("S2" if eh_chamada else "S1",
                          f"função '{e.id}' não definida" if eh_chamada
                          else f"variável '{e.id}' não declarada", e)
            return "?"
        return s.tipo

    def binario(self, e):
        a, b = self.expr(e.esq), self.expr(e.dir)
        if e.op in ("+", "-", "*", "/", "^"):
            if "str" in (a, b):
                self.erro("S4", f"operador '{e.op}' não se aplica a string", e)
            return "vetor" if "vetor" in (a, b) else "num"
        if e.op == ":":
            return "vetor"
        return "vetor" if "vetor" in (a, b) else "lgl"      # relacionais

    def chamada(self, e):
        f = e.func
        for _, a in e.args:
            tipos = self.expr(a)
        if not isinstance(f, Nome):
            self.expr(f)
            return "?"
        if f.id == "return":
            self.erro("S3", "'return' só pode ser usado como comando, não dentro de uma expressão", e)
            return "?"
        s = self.escopo.buscar(f.id)
        if s is None:
            if f.id in BUILTINS:
                minimo, maximo, tipo = BUILTINS[f.id]
                n = len(e.args)
                if n < minimo or (maximo is not None and n > maximo):
                    esperado = str(minimo) if minimo == maximo else \
                        f"de {minimo} a {maximo}" if maximo is not None else f"pelo menos {minimo}"
                    self.erro("S2", f"função '{f.id}' espera {esperado} argumento(s), recebeu {n}", e)
                return tipo
            self.usar(f, eh_chamada=True)
            return "?"
        if s.categoria != "função":
            self.erro("S2", f"'{f.id}' não é uma função", e)
            return "?"
        minimo, maximo = s.aridade
        n = len(e.args)
        if n < minimo or n > maximo:
            esperado = str(minimo) if minimo == maximo else f"de {minimo} a {maximo}"
            self.erro("S2", f"função '{f.id}' espera {esperado} argumento(s), recebeu {n}", e)
        return "?"


def analisar(programa, relatorio):
    sem = Semantico(relatorio)
    simbolos = sem.analisar(programa)
    return simbolos
