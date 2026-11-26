#!/usr/bin/env python3
"""Compilador de um subconjunto de R: léxico -> sintático -> semântico -> síntese.

Uso:  python main.py programa.R [opções]
"""
import argparse
import sys

from compilador.erros import Relatorio, MuitosErros
from compilador import lexico, sintatico, semantico, sintese, ap, gramatica


def mostrar_tokens(tokens, tabela):
    print(f"{'LINHA':>5} {'COL':>4}  {'TOKEN':<7} LEXEMA")
    for t in tokens:
        print(f"{t.linha:>5} {t.coluna:>4}  {t.tipo:<7} {t.lexema}")
    print("\nTabela de símbolos (identificadores):")
    print(f"{'ÍNDICE':>6}  {'LEXEMA':<24} 1ª OCORRÊNCIA (linha)")
    for lex, (i, linha) in tabela.items():
        print(f"{i:>6}  {lex:<24} {linha}")


def mostrar_simbolos(simbolos):
    print(f"{'NOME':<24} {'CATEGORIA':<10} {'TIPO':<8} {'ESCOPO':<24} LINHA")
    for s in simbolos:
        print(f"{s.nome:<24} {s.categoria:<10} {s.tipo:<8} {s.escopo:<24} {s.linha}")


def main(argv=None):
    ap_args = argparse.ArgumentParser(description="Compilador de um subconjunto de R (para Python).")
    ap_args.add_argument("arquivo", help="programa-fonte em R (.R)")
    ap_args.add_argument("--tokens", action="store_true", help="mostra os tokens e a tabela de símbolos")
    ap_args.add_argument("--arvore", action="store_true", help="mostra a árvore de derivação completa")
    ap_args.add_argument("--arvore-compacta", action="store_true", help="árvore de derivação com cadeias resumidas")
    ap_args.add_argument("--simbolos", action="store_true", help="mostra a tabela de símbolos da análise semântica")
    ap_args.add_argument("--ap", action="store_true", help="roda o autômato com pilha sobre os tokens")
    ap_args.add_argument("--python", action="store_true", help="mostra o código Python gerado")
    ap_args.add_argument("-o", "--saida", help="grava o código Python gerado neste arquivo")
    ap_args.add_argument("--sem-executar", action="store_true", help="só compila, não executa")
    args = ap_args.parse_args(argv)

    try:
        with open(args.arquivo, encoding="utf-8") as f:
            fonte = f.read()
    except OSError as e:
        print(f"Não foi possível abrir '{args.arquivo}': {e}", file=sys.stderr)
        return 2

    rel = Relatorio()

    # 1. Análise léxica
    tokens, tabela = lexico.tokenizar(fonte, rel)
    if args.tokens:
        mostrar_tokens(tokens, tabela)
    if rel.contar("léxico"):
        print(rel.texto())
        if getattr(rel, "abortado", False):
            print("Análise léxica abortada: erros demais.")
        print(f"\n{rel.contar('léxico')} erro(s) léxico(s) encontrado(s). A análise sintática não será executada.")
        return 1

    # 2. Análise sintática
    ast, arvore = sintatico.analisar(tokens, rel)
    if args.arvore or args.arvore_compacta:
        print(arvore.desenhar(compacto=args.arvore_compacta))
    if args.ap:
        aceita, passos = ap.simular([gramatica.simbolo(t) for t in tokens])
        print(f"Autômato com pilha: {'ACEITA' if aceita else 'REJEITA'} ({len(passos)} passos)")
    if rel.contar("sintático") or ast is None:
        print(rel.texto())
        print(f"\n{rel.contar('sintático')} erro(s) sintático(s) encontrado(s). A análise semântica não será executada.")
        return 1

    # 3. Análise semântica
    simbolos = semantico.analisar(ast, rel)
    if args.simbolos:
        mostrar_simbolos(simbolos)
    if rel.contar("semântico"):
        print(rel.texto())
        print(f"\n{rel.contar('semântico')} erro(s) semântico(s) encontrado(s). A síntese não será executada.")
        return 1

    # 4. Síntese
    codigo = sintese.gerar_python(ast)
    if args.python:
        print(codigo)
    if args.saida:
        with open(args.saida, "w", encoding="utf-8") as f:
            f.write(codigo)
        print(f"Código Python gravado em {args.saida}")
    if not args.sem_executar:
        sintese.executar(codigo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
