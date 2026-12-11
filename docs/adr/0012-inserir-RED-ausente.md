ADR-0012: Inserir a RED ausente como registro gerado pelo tratamento
Status: aceita
Data: 2026-12-11
Decisores: candidato(a) responsável pelo protótipo
Altera: a RN-021 da ADR-0011. As demais regras da ADR-0011 continuam valendo.
Contexto e problema

Pelo fluxo do dicionário, uma ficha só está com um buscador depois de uma redistribuição (RED) naquele dia. A base tem dia de busca com REC ou DEV, mas sem a RED do dia. Exemplo: F00035 tem RED e DEV em 04/03 e, em 05/03, um REC conforme de C07 sem nenhuma RED. A RED de 05/03 certamente aconteceu, mas não foi registrada.

A RN-021 da ADR-0011 apenas sinalizava o caso e pedia que cada cálculo tratasse a falta da RED como exceção (início da busca no horário padrão, buscador não confirmado). Com isso, todo cálculo que depende da RED (horas de busca, quem tinha a ficha, tentativas) precisaria lembrar dessa exceção.

Como tratar a RED ausente sem espalhar exceções pelos cálculos e sem misturar dados gerados com dados reais?

Fatores de decisão
Fluxo completo: os cálculos devem funcionar pelo caminho normal.
Distinção clara: um registro gerado nunca pode ser confundido com um registrado.
Não inventar além do dicionário: usar só o que o dicionário define (horário padrão da RED).
Rastreabilidade: saber quais registros foram gerados e por quê.
Opções consideradas
Apenas sinalizar e tratar a exceção em cada cálculo (RN-021 original)
Inserir a RED ausente como registro gerado pelo tratamento, claramente marcado
Decisão

Escolhemos a opção 2. Quando uma ficha tem REC ou DEV num dia útil sem RED, o tratamento insere uma RED com:

Campo	Valor	Origem
data	o dia do REC/DEV	o próprio evento
hora	entrada do buscador + 30 min, marcada como imputada	tipos_atividade: momento do registro da RED
buscador	o informado no REC/DEV	o próprio evento
responsável, área, prioridade	os do REC/DEV	o próprio evento
linha do arquivo, valores originais	vazios	não veio do arquivo
gerado pelo tratamento	sim	—

A ocorrência RN-021 passa a ter a ação inserido, e o registro gerado fica sinalizado.

Prós e contras das opções
1. Apenas sinalizar
✅ A base contém só o que veio do arquivo.
❌ Cada cálculo precisa tratar a falta da RED como exceção; fácil esquecer em algum.
2. Inserir como registro gerado (escolhida)
✅ O fluxo da ficha fica completo; os cálculos seguem o caminho normal.
✅ O registro gerado é identificável (sem linha do arquivo, marcado como gerado).
❌ A base passa a ter registros que não vieram do arquivo. Mitigado pela marcação e pelas regras abaixo.
Consequências
Positivas: cálculos mais simples e uniformes; o caso fica visível no relatório de qualidade.
Negativas / riscos: um registro gerado poderia ser contado como lançamento real.
Como cumprir:
Registros gerados têm gerado_pelo_tratamento = verdadeiro, sem linha do arquivo e sem valores originais.
Métricas de qualidade da base (quantos lançamentos vieram no arquivo, quantos tinham problema) contam só os registros do arquivo; os gerados aparecem em linha própria ("inseridos pelo tratamento").
Nenhum valor é gerado além do previsto na tabela acima.
Referências
ADR-0011: tratamento no nível do campo.
Dicionário de dados: fluxo, itens 2 a 4; regra 5; tipos_atividade.momento_do_registro.