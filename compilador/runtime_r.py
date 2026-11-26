"""Biblioteca de execução (runtime): as funções do R usadas pelo código gerado."""
import math
import sys

NA = None
INF = math.inf
NAN = math.nan


# ---------- formatação ----------
def _fmt_num(x, casas=None):
    if x is None:
        return "NA"
    if isinstance(x, bool):
        return "TRUE" if x else "FALSE"
    if isinstance(x, int):
        return str(x)
    if math.isinf(x):
        return "Inf" if x > 0 else "-Inf"
    if math.isnan(x):
        return "NaN"
    if casas is not None:
        return f"{x:.{casas}f}"
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.7g}"


def _casas(x):
    """Casas decimais necessárias para mostrar x com até 7 dígitos significativos."""
    s = _fmt_num(x)
    return len(s.split(".")[1]) if "." in s and "e" not in s else 0


def _fmt_item(x):
    if isinstance(x, str):
        return x
    return _fmt_num(x)


# ---------- vetores ----------
def c(*args):
    """c(...): combina valores em um vetor (listas são achatadas)."""
    saida = []
    for a in args:
        if isinstance(a, list):
            saida.extend(a)
        elif a is not None:
            saida.append(a)
    return saida


def seq(a, b):
    a, b = int(a), int(b)
    return list(range(a, b + 1)) if a <= b else list(range(a, b - 1, -1))


def _vetor(x):
    return x if isinstance(x, list) else [x]


def _elementwise(f, a, b):
    if isinstance(a, list) or isinstance(b, list):
        va, vb = _vetor(a), _vetor(b)
        if not va or not vb:
            return []
        n = max(len(va), len(vb))
        return [f(va[i % len(va)], vb[i % len(vb)]) for i in range(n)]
    return f(a, b)


def _aritm(op, x, y):
    if x is None or y is None:
        return None
    if op == "+":
        return x + y
    if op == "-":
        return x - y
    if op == "*":
        return x * y
    if op == "/":
        if y == 0:
            return math.nan if x == 0 else math.copysign(math.inf, x)
        return x / y
    return float(x) ** y


def aritm(op, a, b):
    return _elementwise(lambda x, y: _aritm(op, x, y), a, b)


def rel(op, a, b):
    ops = {"<": lambda x, y: x < y, ">": lambda x, y: x > y, "<=": lambda x, y: x <= y,
           ">=": lambda x, y: x >= y, "==": lambda x, y: x == y, "!=": lambda x, y: x != y}
    f = ops[op]
    return _elementwise(lambda x, y: None if x is None or y is None else f(x, y), a, b)


def neg(a):
    return [-x for x in a] if isinstance(a, list) else -a


def nao(a):
    return [not x for x in a] if isinstance(a, list) else (not a)


def cond(x):
    """Valor de uma condição de if/while."""
    if isinstance(x, list):
        if len(x) != 1:
            raise TypeError("a condição tem comprimento diferente de 1")
        x = x[0]
    if x is None:
        raise TypeError("valor ausente (NA) onde era necessário TRUE/FALSE")
    return bool(x)


def para(x):
    return list(x) if isinstance(x, list) else [x]


def index(v, i):
    v = _vetor(v)
    if isinstance(i, list):
        return [index(v, k) for k in i]
    return v[int(i) - 1] if 1 <= int(i) <= len(v) else None


def set_index(nome_valor, i, valor):
    nome_valor[int(i) - 1] = valor


# ---------- data.frame ----------
class DataFrame:
    def __init__(self, colunas):
        self.colunas = {k: list(v) for k, v in colunas.items()}
        n = {len(v) for v in self.colunas.values()}
        if len(n) > 1:
            raise ValueError("data.frame: as colunas têm tamanhos diferentes")
        self.nrow = n.pop() if n else 0

    def __str__(self):
        nomes = list(self.colunas)
        celulas = {}
        for k, col in self.colunas.items():
            if all(isinstance(x, (int, float)) or x is None for x in col):
                casas = max([_casas(x) for x in col if x is not None] or [0])
                celulas[k] = [_fmt_num(x, casas) if x is not None else "NA" for x in col]
            else:
                celulas[k] = [_fmt_item(x) for x in col]
        larg_linhas = len(str(self.nrow))
        larguras = {k: max(len(k), *(len(x) for x in celulas[k])) if celulas[k] else len(k)
                    for k in nomes}
        cab = " " * larg_linhas + "".join(" " + k.rjust(larguras[k]) for k in nomes)
        linhas = [cab]
        for i in range(self.nrow):
            linhas.append(str(i + 1).ljust(larg_linhas) +
                          "".join(" " + celulas[k][i].rjust(larguras[k]) for k in nomes))
        return "\n".join(linhas)


def data_frame(**colunas):
    return DataFrame(colunas)


def dolar(obj, campo):
    if not isinstance(obj, DataFrame):
        raise TypeError("o operador $ só se aplica a data.frame")
    if campo not in obj.colunas:
        return None
    return obj.colunas[campo]


def set_dolar(obj, campo, valor):
    valor = _vetor(valor)
    if obj.nrow and len(valor) != obj.nrow:
        raise ValueError(f"a coluna '{campo}' tem {len(valor)} valores, mas o data.frame tem {obj.nrow} linhas")
    obj.colunas[campo] = list(valor)
    if not obj.nrow:
        obj.nrow = len(valor)


# ---------- funções nativas ----------
def sum_(v):
    return sum(x for x in _vetor(v) if x is not None)


def length(v):
    if isinstance(v, DataFrame):
        return len(v.colunas)
    return len(v) if isinstance(v, list) else (0 if v is None else 1)


def nrow(df):
    return df.nrow


def round_(x, digits=0):
    if isinstance(x, list):
        return [round_(v, digits) for v in x]
    return None if x is None else round(x, int(digits))


def cat(*args):
    """cat(...): escreve os argumentos separados por espaço, sem quebra de linha final."""
    partes = []
    for a in args:
        if a is None:           # NULL não escreve nada
            continue
        partes.extend(_fmt_item(x) if x is not None else "NA" for x in _vetor(a))
    sys.stdout.write(" ".join(partes))


def print_(x):
    if isinstance(x, DataFrame):
        print(x)
    elif isinstance(x, list):
        print("[1] " + " ".join(_alinhar(x)))
    elif x is None:
        print("NULL")
    else:
        print("[1] " + (f'"{x}"' if isinstance(x, str) else _fmt_num(x)))
    return x


def _alinhar(v):
    if v and all(isinstance(x, str) for x in v):
        return [f'"{x}"' for x in v]
    if v and all(isinstance(x, (int, float)) for x in v):
        casas = max(_casas(x) for x in v)
        textos = [_fmt_num(x, casas) for x in v]
        larg = max(len(t) for t in textos)
        return [t.rjust(larg) for t in textos]
    return [_fmt_item(x) for x in v]


def auto_print(x):
    """Impressão automática de expressões soltas no nível principal (como o console do R)."""
    if x is not None:
        print_(x)
