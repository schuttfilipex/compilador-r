"""Módulo de tratamento de erros: guarda as mensagens e controla o limite de erros."""


class MuitosErros(Exception):
    """Lançada quando o número de erros passa do limite (nó X5 do fluxograma)."""


class Erro:
    def __init__(self, fase, codigo, mensagem, linha, coluna):
        self.fase = fase          # 'léxico', 'sintático' ou 'semântico'
        self.codigo = codigo      # E1..E4, P1..P3, S1..S6
        self.mensagem = mensagem
        self.linha = linha
        self.coluna = coluna

    def __str__(self):
        return (f"Erro {self.fase} [{self.codigo}] "
                f"(linha {self.linha}, coluna {self.coluna}): {self.mensagem}")


class Relatorio:
    """Relatório de erros compartilhado pelas três fases de análise."""

    def __init__(self, limite=50):
        self.erros = []
        self.limite = limite

    def registrar(self, fase, codigo, mensagem, linha, coluna):
        self.erros.append(Erro(fase, codigo, mensagem, linha, coluna))
        if len(self.erros) > self.limite:
            raise MuitosErros()

    def tem_erros(self):
        return len(self.erros) > 0

    def contar(self, fase):
        return sum(1 for e in self.erros if e.fase == fase)

    def texto(self):
        return "\n".join(str(e) for e in self.erros)
