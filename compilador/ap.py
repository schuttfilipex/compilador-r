"""Autômato com pilha (AP) construído a partir da GLC simplificada (item 2.2.2).

M = ({q}, T, V ∪ T, δ, q, Programa, ∅)  -- aceita por pilha vazia.
  expandir:  δ(q, ε, A) = {(q, α) | A -> α}     (empilha α, o primeiro símbolo no topo)
  casar:     δ(q, a, a) = {(q, ε)}              (lê o terminal e desempilha)
Para ser determinístico, usa-se o próximo símbolo da entrada (tabela preditiva).
"""
from .gramatica import PRODUCOES, INICIAL, construir_tabela

TABELA, CONFLITOS = construir_tabela()


def simular(entrada):
    """entrada: lista de terminais terminada em 'FIM'. Retorna (aceita, passos).

    Cada passo é (pilha, entrada restante, ação).
    """
    pilha = [INICIAL]
    i = 0
    passos = []
    while pilha:
        topo = pilha[-1]
        a = entrada[i] if i < len(entrada) else "FIM"
        passos.append((" ".join(reversed(pilha)), " ".join(entrada[i:]), ""))
        if topo in PRODUCOES:
            regra = TABELA.get((topo, a))
            if regra is None:
                passos[-1] = passos[-1][:2] + (f"erro: sem produção para ({topo}, {a})",)
                return False, passos
            pilha.pop()
            pilha.extend(reversed(regra))
            alvo = " ".join(regra) if regra else "ε"
            passos[-1] = passos[-1][:2] + (f"{topo} → {alvo}",)
        else:
            if topo != a:
                passos[-1] = passos[-1][:2] + (f"erro: esperado {topo}, lido {a}",)
                return False, passos
            pilha.pop()
            passos[-1] = passos[-1][:2] + (f"casa {topo}",)
            i += 1
    return i == len(entrada), passos
