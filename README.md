# Compilador de um subconjunto de R (R → Python)

Trabalho em grupo da disciplina de **Compiladores** (UFOPA – BSI).
Tradutor para um subconjunto da linguagem **R** (versão 1.0.0), escrito em Python, com as etapas
de análise (léxica, sintática, semântica) e síntese (geração de código Python).

**Grupo:** Lucas Patrik Lopes dos Santos, Lucas Yuri Evangelista Sagica, Filipe Schutt Xabregas

## Como executar

Requer apenas Python 3.10+ (sem bibliotecas externas).

```bash
python main.py exemplos/programa_1_4.R                 # traduz e executa
python main.py exemplos/programa_1_4.R --tokens        # mostra os tokens
python main.py exemplos/programa_1_4.R --simbolos      # tabela de símbolos
python main.py exemplos/programa_1_4.R --arvore-compacta   # árvore de derivação (resumida)
python main.py exemplos/programa_1_4.R --arvore        # árvore de derivação completa
python main.py exemplos/programa_1_4.R --python        # mostra o código Python gerado
python main.py exemplos/programa_1_4.R -o saida.py --sem-executar   # só gera o arquivo
python main.py exemplos/programa_1_4.R --ap            # simula o autômato com pilha
```

Cada fase que encontra erros mostra o relatório e interrompe o processo (código de saída 1).

## Estrutura

```
main.py                    interface de linha de comando
compilador/
  erros.py                 relatório de erros (códigos E1–E4, P1–P3, S1–S6)
  lexico.py                analisador léxico (AFD dirigido por tabela)
  gramatica.py             GLC simplificada, FIRST, FOLLOW e tabela LL(1)
  sintatico.py             analisador sintático descendente preditivo + AST + árvore de derivação
  ap.py                    autômato com pilha equivalente à GLC
  semantico.py             tabela de símbolos, escopos e verificação de tipos
  sintese.py               gerador de código (AST → Python)
  runtime_r.py             biblioteca de execução (c, print, cat, data.frame, ...)
exemplos/                  programa do item 1.4 e programas com erros
testes/test_compilador.py  28 testes automatizados
docs/                      saídas geradas (tokens, árvore, código gerado, saída do programa)
```

## Testes

```bash
python -m unittest discover -s testes -v
```

## Subconjunto de R suportado

Atribuição (`<-`, `=`), números, strings, `TRUE/FALSE/NULL/NA/Inf/NaN`, operadores aritméticos
(`+ - * / ^ :`), relacionais, `!`, `if/else`, `for`, `while`, `function`, chamadas, indexação `[ ]`,
acesso `$`, e as funções `c, sum, length, nrow, data.frame, print, cat, round, return`.

## Limitações conhecidas

- Quebras de linha são ignoradas (como no analisador léxico do relatório); o `;` é opcional.
- Não suportados: `repeat/next/break`, `->`, `**`, `%%`, `&`, `&&`, `|`, `||`, notação científica,
  `if` usado como expressão, atribuição encadeada.
- Funções nativas limitadas às listadas acima.
