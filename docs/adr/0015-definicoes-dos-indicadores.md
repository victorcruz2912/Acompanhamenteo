# ADR-0015: Definir como cada indicador é calculado

- **Status:** aceita
- **Data:** 2026-12-14
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

O desafio pede que a ferramenta responda a 8 perguntas. O dicionário de dados define o fluxo
e algumas regras (tempo de busca, ficha encontrada, tentativas), mas **não diz como calcular**
a maior parte dos indicadores. A comissão compara os resultados com valores de referência
"de acordo com a regra que você declarou". Por isso cada regra precisa ser explícita, explicável
e reproduzível.

Duas características da base pesam em quase todas as decisões:

1. **Cada lançamento de busca envolve duas pessoas:** quem buscou (`id_buscador`) e quem
   registrou (`id_responsavel`).
2. **A base registra momentos, e não durações.** Cada linha tem só a hora da etapa. Além disso,
   um buscador fica com **várias fichas ao mesmo tempo**: na base fornecida, 2 a 4 na maioria
   dos dias, e até 16 num mesmo dia.

**Como calcular cada indicador de forma correta, explicável e verificável à mão?**

A pergunta 3 (alguém fora do padrão do grupo) terá ADR própria (0016), porque depende de uma
regra de disparidade configurável.

## Fatores de decisão

- **Fidelidade ao dicionário:** usar o fluxo (DIS → RED → REC/DEV → ENC → COM; PER) e as regras 1 a 7.
- **Contexto antes de comparar:** as orientações pedem considerar ausências, jornada e tipo de atividade.
- **Não contar nada duas vezes:** nem uma linha, nem um minuto.
- **Explicável em uma frase** e conferível à mão pela comissão.
- **Funcionar com a base de verificação:** sem valores fixos, e com campos que podem faltar (ADR-0014).

## Opções consideradas e decisões

### Regras comuns a todos os indicadores

- Entram os lançamentos **válidos**: os descartados ficam de fora; os sinalizados entram (ADR-0011).
- **Dia útil:** segunda a sexta (regra 1). **Dia disponível de uma pessoa:** dia útil, a partir da
  `data_inicio`, sem ausência (regra 2). **Horas disponíveis:** dias disponíveis × `jornada_diaria_h`.
- **Semana:** de segunda a domingo, numerada a partir do início do período importado.
- **Filtro de período:** precisa estar dentro do período importado. Sem filtro, vale o período inteiro.
- **Campo ausente no cadastro** (ADR-0014): sem jornada, as horas disponíveis não são calculáveis;
  sem expediente, as horas em busca não são calculáveis. O indicador mostra "não calculável", e a
  pessoa fica fora das somas, contada à parte. O requisito pede indicadores por hora "quando possível".
- **Arredondamento "escolar"** (o 5 sobe), aplicado só no resultado final. As contas são feitas com
  frações exatas.

### Pergunta 1: produção por pessoa, dia, semana e tipo de atividade

1. Creditar só quem registrou (`id_responsavel`).
2. Creditar uma pessoa por etapa: o buscador em RED, REC e DEV, e o responsável nas demais.
3. **Creditar as duas pessoas, cada uma no seu papel: "buscador" e "responsável".**

**Decisão: opção 3.**
- A opção 1 deixaria todos os buscadores com produção zero.
- A opção 2 apagaria o trabalho de conferência dos líderes.

Com a opção 3, o REC aparece separado pelo resultado da conferência (conforme ou divergente).

A RED inserida pelo tratamento (ADR-0012) conta para **quem buscou**, porque a busca aconteceu,
mas **não para o responsável**, porque ninguém a registrou.

Também é mostrada a produção **por hora disponível**.

### Pergunta 2: a produção da semana 2 foi diferente da semana 1?

1. Comparar só as quantidades.
2. **Mostrar as quantidades e comparar a taxa por hora disponível.**

**Decisão: opção 2.**

Na base fornecida, o C04 entrou na equipe numa quinta-feira e teve 16 h disponíveis na semana 1
contra 32 h na semana 2. O C10 teve 40 h contra 16 h, por causa das férias. Comparar só as
quantidades atribuiria a uma pessoa um efeito que vem da agenda dela.

A **referência** é a semana 1 (ou o primeiro período informado). A **variação %** é a da taxa,
calculada com os valores exatos. Quando a referência é zero, a variação fica "não calculável"
e vale a diferença absoluta.

Os **totais por função** somam as quantidades e as horas de todas as pessoas da função.

### Pergunta 4: quanto da base tem problema, e o que foi feito

1. Contar como problema toda linha com alguma ocorrência.
2. **Não contar a "cobertura" da RN-017.**

**Decisão: opção 2.** A cobertura é uma situação **válida**, prevista na regra 4: o chefe registra no
lugar de um líder ausente. Contá-la como problema levaria a base fornecida de 5,8% para 17% de linhas
"com problema", uma imagem falsa. As coberturas aparecem à parte.

A lista de ações que não são problema fica em `parametros.ACOES_SEM_PROBLEMA`.

Cada linha com problema é contada **uma vez**, numa de três situações, nesta ordem:
- descartada;
- sinalizada;
- só corrigida (formato).

O indicador vale para a **base inteira**, sem filtro de período: os problemas são da importação.

### Pergunta 5: quanto da jornada disponível foi registrado em produção

1. Somar o tempo de cada ficha. O C06 teria **247 h** de busca numa jornada de **64 h**: o mesmo
   minuto seria contado várias vezes.
2. Considerar a jornada inteira de qualquer dia com registro. Daria quase sempre 100% e repetiria
   a pergunta 7.
3. **Contar o tempo em que a pessoa estava com pelo menos uma ficha em busca.**

**Decisão: opção 3.**

Uma busca começa na RED e termina no próximo evento da mesma ficha no mesmo dia: REC, DEV ou outra
RED (repasse). As horas do dia são a **união** desses intervalos, limitada ao expediente e **sem a
hora de almoço**.

Pelo próprio fluxo do dicionário, o máximo é **7 de 8 horas (87,5%)**: a RED acontece 30 min após a
entrada, e a DEV 30 min antes do fim.

Se algum evento de busca da ficha no dia está **sem hora** (RN-020), a busca daquele dia é
**indeterminada**: fica fora das horas e é contada à parte. Na base fornecida são 3 casos: o REC sem
hora da F00097 e o repasse sem hora da F00077, que envolve duas pessoas.

As tarefas de **coordenação** dos líderes e do chefe são registradas como momentos, sem duração.
Para eles, só o tempo em que buscaram aparece em busca; o resto da jornada aparece como "sem busca
registrada". Por isso os números deles não são comparados com os dos buscadores.

### Pergunta 6: como as horas se distribuem entre os tipos de atividade

1. Somar o tempo de cada ficha pelo resultado e mostrar só percentuais.
2. **Dividir as horas da pergunta 5 pelo evento que encerrou cada busca. Em cada minuto, o tempo
   é dividido igualmente entre as fichas que a pessoa tinha naquele minuto.**

**Decisão: opção 2.** Com ela, a soma das partes é **exatamente** igual às horas da pergunta 5. A
opção 1 contaria cada minuto várias vezes, e os totais passariam da jornada.

As categorias são:
- REC conforme;
- REC divergente;
- REC sem resultado;
- DEV;
- repasse;
- sem busca registrada: o restante da jornada disponível, de modo que o total dá 100%.

### Pergunta 7: dias úteis sem lançamento e sem ausência

**Decisão:** listar cada dia útil em que a pessoa já estava na equipe, não tinha ausência e não
aparece em **nenhum lançamento válido**, nem como buscador, nem como responsável.

A alternativa de contar também os registros descartados foi conferida e dá o mesmo resultado na
base fornecida: C02 em 10/03 e C07 em 11/03.

Feriados não estão na base. Um feriado apareceria aqui como dia sem registro (limitação documentada).

### Pergunta 8: solicitações atendidas e não atendidas

1. Atendida = comunicada ao solicitante (COM).
2. **Atendida = encontrada (REC conforme, regra 7), mostrando quantas já foram comunicadas.**

**Decisão: opção 2.**
- **Não atendida** = registrada como não localizada (PER).
- **Em aberto** aparece **separada**, como na ADR-0010.

A regra 7 do dicionário define "encontrada", e o tempo de busca termina nela. Com a COM, um processo
encontrado no último dia e ainda não comunicado pareceria não atendido.

Com filtro de período, a situação é calculada na **data final** do filtro, usando só os lançamentos
até ela:
- **atendidas** são as encontradas dentro do período;
- **não atendidas** são as registradas como não localizadas dentro do período;
- **em aberto** são as pendentes no fim do período.

O tempo médio de busca segue a ADR-0010: média das encontradas (tempo exato), média incluindo as em
aberto (contadas até o corte, como mínimo) e a quantidade de cada uma.

## Consequências

- **Positivas:**
  - cada indicador tem uma regra de uma frase, testada com casos calculados à mão;
  - as horas nunca passam da jornada, e as partes somam o total;
  - ausências e data de início entram na comparação;
  - nenhum valor da base está no código.
- **Negativas / riscos:**
  - o tempo de coordenação de líderes e chefe não é mensurável com a base;
  - buscas sem hora ficam fora das horas, e as horas daquele dia podem ficar menores do que as reais;
  - feriados não são reconhecidos;
  - dividir o minuto igualmente entre as fichas é uma premissa (a base não diz em qual ficha a pessoa
    estava trabalhando).
  Todos esses pontos aparecem no relatório e em `docs/regras-de-negocio.md`.
- **Como cumprir:**
  1. Os cálculos ficam em `backend/services/` (`jornada.py`, `horas_de_busca.py`, `indicadores.py`),
     sem Flask e sem banco.
  2. Os valores esperados dos testes da base fornecida vêm de um cálculo independente, feito minuto
     a minuto (`tests/integracao/test_indicadores_base_fornecida.py`).
  3. Um teste prova que os indicadores lidos do banco são iguais aos calculados direto dos CSVs
     (`tests/integracao/test_indicadores_banco.py`).

## Referências

- Dicionário de dados: fluxo (seção 3) e regras 1 a 7.
- Orientações aos participantes: perguntas 1 a 8 e o aviso sobre considerar o contexto.
- [ADR-0010](0010-fichas-em-aberto-no-tempo-de-busca.md), [ADR-0011](0011-tratamento-no-nivel-do-campo.md),
  [ADR-0012](0012-inserir-red-ausente.md) e [ADR-0014](0014-representante-etapas-unicas-e-cadastro-por-campo.md).