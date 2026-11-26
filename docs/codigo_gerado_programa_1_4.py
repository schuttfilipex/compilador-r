# Código gerado pelo compilador de R (subconjunto) -> Python
from compilador import runtime_r as rt

def calcular_media(vetor_notas):
    soma = rt.sum_(vetor_notas)
    quantidade = rt.length(vetor_notas)
    media = rt.aritm('/', soma, quantidade)
    return media
def classificar_desempenho(media):
    if rt.cond(rt.rel('>=', media, 7.0)):
        status = 'Aprovado'
    elif rt.cond(rt.rel('>=', media, 5.0)):
        status = 'Recuperacao'
    else:
        status = 'Reprovado'
    return status
estudantes = rt.c('Ana', 'Bruno', 'Carla', 'Daniel')
notas_p1 = rt.c(8.5, 4.0, 6.0, 2.5)
notas_p2 = rt.c(7.5, 5.5, 6.5, 3.0)
turma = rt.data_frame(**{'Nome': estudantes, 'P1': notas_p1, 'P2': notas_p2})
total_alunos = rt.nrow(turma)
medias_finais = rt.c()
status_alunos = rt.c()
for i in rt.para(rt.seq(1, total_alunos)):
    notas_aluno = rt.c(rt.index(rt.dolar(turma, 'P1'), i), rt.index(rt.dolar(turma, 'P2'), i))
    media_aluno = calcular_media(notas_aluno)
    medias_finais = rt.c(medias_finais, media_aluno)
    status_alunos = rt.c(status_alunos, classificar_desempenho(media_aluno))
rt.set_dolar(turma, 'MediaFinal', medias_finais)
rt.set_dolar(turma, 'Status', status_alunos)
rt.cat('==================================================\n')
rt.cat('       RELATÓRIO DE DESEMPENHO DA TURMA           \n')
rt.cat('==================================================\n\n')
rt.print_(turma)
rt.cat('\n--------------------------------------------------\n')
rt.cat('Resumo Estatístico Geral:\n')
media_geral_turma = calcular_media(rt.dolar(turma, 'MediaFinal'))
rt.cat('Média Geral da Turma:', rt.round_(media_geral_turma, 2), '\n')
rt.cat('==================================================\n')
