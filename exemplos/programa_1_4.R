# ==============================================================================
# Programa Exemplo em R (Versão 1.0.0)
# Descrição: Processamento e análise estatística de notas de estudantes
# ==============================================================================

# --- 1. Definição de Funções de Suporte ---

# Função para calcular a média de um vetor numérico
calcular_media <- function(vetor_notas) {
  soma <- sum(vetor_notas)
  quantidade <- length(vetor_notas)
  media <- soma / quantidade
  return(media)
}

# Função para classificar o desempenho individual com base na média
classificar_desempenho <- function(media) {
  if (media >= 7.0) {
    status <- "Aprovado"
  } else if (media >= 5.0) {
    status <- "Recuperacao"
  } else {
    status <- "Reprovado"
  }
  return(status)
}

# --- 2. Dados e Estruturas Principais ---

# Vetores de dados
estudantes <- c("Ana", "Bruno", "Carla", "Daniel")
notas_p1   <- c(8.5, 4.0, 6.0, 2.5)
notas_p2   <- c(7.5, 5.5, 6.5, 3.0)

# Criando um data.frame (Estrutura clássica de tabela em R)
turma <- data.frame(
  Nome = estudantes,
  P1 = notas_p1,
  P2 = notas_p2
)

# --- 3. Processamento dos Dados ---

total_alunos <- nrow(turma)
medias_finais <- c()
status_alunos <- c()

# Iteração sobre a estrutura de dados
for (i in 1:total_alunos) {
  notas_aluno <- c(turma$P1[i], turma$P2[i])
  media_aluno <- calcular_media(notas_aluno)

  medias_finais <- c(medias_finais, media_aluno)
  status_alunos <- c(status_alunos, classificar_desempenho(media_aluno))
}

# Adicionando os resultados de volta ao data frame
turma$MediaFinal <- medias_finais
turma$Status <- status_alunos

# --- 4. Exibição e Relatório dos Resultados ---

cat("==================================================\n")
cat("       RELATÓRIO DE DESEMPENHO DA TURMA           \n")
cat("==================================================\n\n")

print(turma)

cat("\n--------------------------------------------------\n")
cat("Resumo Estatístico Geral:\n")
media_geral_turma <- calcular_media(turma$MediaFinal)
cat("Média Geral da Turma:", round(media_geral_turma, 2), "\n")
cat("==================================================\n")
