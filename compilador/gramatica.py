"""GLC simplificada (item 2.2.1.3), com FIRST, FOLLOW e tabela preditiva.

Terminais: ID, NUM, STRING, LIT, REL, FIM e os próprios lexemas entre aspas
(por exemplo ';', '<-', 'if'). Tudo que não é chave do dicionário é terminal.
LIT = TRUE | FALSE | NULL | NA | Inf | NaN.
"""

PRODUCOES = {
    "Programa":   [["Lista", "FIM"]],
    "Lista":      [["Cmd", "Lista"], [";", "Lista"], []],
    "Cmd":        [["CmdIf"],
                   ["for", "(", "ID", "in", "Expr", ")", "Bloco"],
                   ["while", "(", "Expr", ")", "Bloco"],
                   ["Expr", "CmdResto"]],
    "CmdResto":   [["<-", "Expr"], ["=", "Expr"], []],
    "CmdIf":      [["if", "(", "Expr", ")", "Bloco", "IfResto"]],
    "IfResto":    [["else", "ElseCorpo"], []],
    "ElseCorpo":  [["Bloco"], ["CmdIf"]],
    "Bloco":      [["{", "Lista", "}"]],
    "Expr":       [["!", "Expr"], ["Rel"]],
    "Rel":        [["Soma", "RelResto"]],
    "RelResto":   [["REL", "Soma"], []],
    "Soma":       [["Termo", "SomaResto"]],
    "SomaResto":  [["+", "Termo", "SomaResto"], ["-", "Termo", "SomaResto"], []],
    "Termo":      [["Seq", "TermoResto"]],
    "TermoResto": [["*", "Seq", "TermoResto"], ["/", "Seq", "TermoResto"], []],
    "Seq":        [["Unario", "SeqResto"]],
    "SeqResto":   [[":", "Unario", "SeqResto"], []],
    "Unario":     [["-", "Unario"], ["Pot"]],
    "Pot":        [["Pos", "PotResto"]],
    "PotResto":   [["^", "Unario"], []],
    "Pos":        [["Prim", "PosResto"]],
    "PosResto":   [["$", "ID", "PosResto"], ["[", "Expr", "]", "PosResto"],
                   ["(", "Args", ")", "PosResto"], []],
    "Prim":       [["ID"], ["NUM"], ["STRING"], ["LIT"], ["(", "Expr", ")"],
                   ["function", "(", "Params", ")", "Bloco"]],
    "Args":       [["Arg", "ArgsResto"], []],
    "ArgsResto":  [[",", "Arg", "ArgsResto"], []],
    "Arg":        [["Expr", "ArgResto"]],
    "ArgResto":   [["=", "Expr"], []],
    "Params":     [["Param", "ParamsResto"], []],
    "ParamsResto": [[",", "Param", "ParamsResto"], []],
    "Param":      [["ID", "ParamResto"]],
    "ParamResto": [["=", "Expr"], []],
}
INICIAL = "Programa"
LITERAIS = {"TRUE", "FALSE", "NULL", "NA", "Inf", "NaN"}
EPS = "ε"


def simbolo(tok):
    """Converte um token no terminal da gramática."""
    if tok.tipo in ("ID", "NUM", "STRING", "REL", "FIM"):
        return tok.tipo
    if tok.tipo == "PR" and tok.lexema in LITERAIS:
        return "LIT"
    return tok.lexema


def _calcular_first():
    first = {n: set() for n in PRODUCOES}
    mudou = True
    while mudou:
        mudou = False
        for n, regras in PRODUCOES.items():
            for r in regras:
                f = first_de(r, first)
                if not f <= first[n]:
                    first[n] |= f
                    mudou = True
    return first


def first_de(seq, first):
    """FIRST de uma sequência de símbolos (pode conter EPS)."""
    res = set()
    for s in seq:
        if s not in PRODUCOES:
            res.add(s)
            return res
        res |= first[s] - {EPS}
        if EPS not in first[s]:
            return res
    res.add(EPS)
    return res


def _calcular_follow(first):
    follow = {n: set() for n in PRODUCOES}
    follow[INICIAL].add("FIM")
    mudou = True
    while mudou:
        mudou = False
        for n, regras in PRODUCOES.items():
            for r in regras:
                for i, s in enumerate(r):
                    if s not in PRODUCOES:
                        continue
                    resto = first_de(r[i + 1:], first)
                    novo = resto - {EPS}
                    if EPS in resto:
                        novo |= follow[n]
                    if not novo <= follow[s]:
                        follow[s] |= novo
                        mudou = True
    return follow


FIRST = _calcular_first()
FOLLOW = _calcular_follow(FIRST)


def construir_tabela():
    """Tabela preditiva M[A, a] -> produção. Retorna (tabela, conflitos).

    Conflitos: quando duas produções disputam a mesma célula. Resolvidos
    pela regra da maior correspondência (prefere a produção não vazia),
    como no 'else' pendente.
    """
    tabela, conflitos = {}, []
    for n, regras in PRODUCOES.items():
        for r in regras:
            f = first_de(r, FIRST)
            alvos = f - {EPS}
            if EPS in f:
                alvos |= FOLLOW[n]
            for a in alvos:
                if (n, a) in tabela:
                    antiga = tabela[(n, a)]
                    conflitos.append((n, a, antiga, r))
                    if len(antiga) == 0:          # prefere a não vazia
                        tabela[(n, a)] = r
                else:
                    tabela[(n, a)] = r
    return tabela, conflitos
