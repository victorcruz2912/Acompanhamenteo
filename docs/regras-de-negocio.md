# Regras de negócio, cálculos e premissas

Este documento reúne as regras aplicadas pela solução. Para cada uma: o que diz,
de onde vem, onde está no código e qual teste a comprova.

Há dois tipos de regra:

- **Regras do dicionário (1 a 7):** definidas pela comissão no dicionário de dados.
- **Regras RN-xxx:** escritas por nós para aplicar as regras do dicionário ou para decidir
  o que o dicionário não define. Cada uma indica a sua origem. O porquê de cada decisão
  está nas ADRs citadas.

## 1. Regras do dicionário

| Nº | Regra | Onde é aplicada |
|---|---|---|
| 1 | Trabalho de segunda a sexta, das 08h às 17h, com 1h de almoço individual | RN-005, RN-020; dias úteis, jornada e almoço nos indicadores (seção 4) |
| 2 | Buscadores têm folga semanal; folgas e férias em `ausencias.csv` | RN-019, RN-023; dias disponíveis nos indicadores (seção 4) |
| 3 | Equipe 1 na Área 1 e Equipe 2 na Área 2, com exceções; `area` indica onde a ficha foi buscada | RN-022 |
| 4 | Líderes e chefe buscam quando falta alguém e na 5ª tentativa; o chefe cobre o líder em férias | RN-015, RN-017 |
| 5 | Cada dia em que a ficha é buscada conta como uma tentativa, mesmo com resultado divergente | Tentativas, encerramento e fila (seção 3, `percurso.py`); RN-025 |
| 6 | Tempo de busca em horas corridas, da 1ª RED ao REC conforme | Cálculo do tempo de busca (seção 3) |
| 7 | Ficha encontrada = tem REC com conferência conforme | Situação da ficha (seção 3); solicitação atendida (seção 4, pergunta 8); exceção da RN-025 |

## 2. Regras de tratamento dos dados

Decididas na [ADR-0011](adr/0011-tratamento-no-nivel-do-campo.md) (que substitui a ADR-0009),
na [ADR-0012](adr/0012-inserir-red-ausente.md), na
[ADR-0014](adr/0014-representante-etapas-unicas-e-cadastro-por-campo.md) e, a RN-025, na
[ADR-0023](adr/0023-percurso-da-ficha-fila-e-alertas.md). Código: `backend/services/tratamento.py`; as
tentativas e o encerramento usados pela RN-015 e pela RN-025 vêm de `backend/services/percurso.py`.
Testes: `tests/unitarios/test_tratamento.py` (funções `test_rnXXX_...`). A tela **Qualidade dos
dados** ([ADR-0024](adr/0024-bases-e-qualidade-dos-dados-na-tela.md)) mostra, registro por
registro, cada regra aplicada, com o valor que veio na planilha e o valor usado. O resumo de cada
regra na tela fica em `backend/services/qualidade.py` (`REGRAS`), e um teste confere que toda regra
do tratamento está lá.

| Regra | Situação | Tratamento | Origem no dicionário |
|---|---|---|---|
| RN-001 | Código de atividade com espaços ou minúsculas | Padronizado | `codigo_atividade` é um código de `tipos_atividade` |
| RN-002 | Data `dd/mm/aaaa` | Convertida para `aaaa-mm-dd` | Seção 1: formato das datas |
| RN-024 | Ficha, código ou data ausente ou irreconhecível | Descartado | Campos essenciais do lançamento |
| RN-003 | Cópia exata de outra linha | Descartado; mantida a primeira | Seção 1: a base pode conter duplicados |
| RN-004 | Data fora do período de referência | Descartado | Seção 1: período da base |
| RN-005 | Data em sábado ou domingo | Descartado | Regra 1 |
| RN-018 | Etapa repetida: REC ou DEV (mesmo resultado) na mesma ficha e dia; ou DIS, ENC, COM ou PER na mesma ficha, em qualquer dia | Descartado como redundante; vale o representante: o registro sem defeitos (hora, buscador e responsável válidos) e, entre iguais, o mais cedo | Regra 7 e fluxo (etapas que ocorrem uma vez) |
| RN-021 | REC ou DEV num dia sem RED | RED **inserida** como registro gerado, no horário padrão | Fluxo, itens 2 a 4 |
| RN-020 | Hora vazia, fora do expediente ou antes da RED do dia | Hora desconsiderada; completada só na RED inicial do dia e na DEV; nunca no REC | Regra 1; `momento_do_registro` |
| RN-019 | Buscador inexistente, ausente, antes da `data_inicio` ou diferente de quem tinha a ficha | Crédito a quem tinha a ficha pela RED; sem RED, "não identificado" | `id_buscador`; fluxo, item 2 |
| RN-022 | Área diferente da área da RED do dia | Vale a área da RED | `area`: onde foi buscada no dia |
| RN-023 | Responsável ausente ou inexistente | Evento válido, sem crédito ao responsável | Regras 2 e 4 |
| RN-010 | Mesmo `id_lancamento` em registros diferentes | Ambos mantidos (chave própria) | `id_lancamento` |
| RN-013 | COM sem ENC | Sinalizado | Fluxo, itens 5 e 6 |
| RN-014 | Prioridade diferente da predominante da ficha | Usa-se a predominante | "Prioridade marcada na ficha" |
| RN-015 | PER sem as tentativas exigidas ou sem líder na última | Sinalizado; vale o registro do chefe: a ficha é encerrada no dia do PER (ADR-0023, D4) | Fluxo, item 7; regra 4 |
| RN-016 | REC conforme em mais de um dia | Vale o primeiro | Regra 7 |
| RN-025 | Busca (RED, REC ou DEV) num dia depois do encerramento da ficha: encontrada, 5ª tentativa sem localização ou PER | Sinalizado: não conta como tentativa e não devolve a ficha para a fila; continua na produção de quem buscou. Exceção: o REC conforme depois de um encerramento sem localização torna a ficha encontrada | Regras 5 e 7; fluxo, item 7 |
| RN-017 | Etapa registrada por outra função | Válido se cobre ausência da função esperada; senão, sinalizado | Regra 4 |

**Ordem de aplicação:** formato (001, 002, 024) → descartes (003, 004, 005) → redundantes (018)
→ RED ausente (021) → campos (020, 019, 022, 023) → sinalizações (010, 013 a 016, 025, 017).

### Regras retiradas

Os números de regra são **identificadores permanentes**: quando uma regra é substituída, o número
dela é aposentado, e não reaproveitado. Assim, qualquer menção antiga continua apontando para a
mesma regra. Por isso a numeração tem lacunas.

| Regra | O que dizia (ADR-0009) | Substituída por | Motivo |
|---|---|---|---|
| RN-006 | Buscador inexistente: descartar o registro | RN-018 e RN-019 | O evento pode ser real; só o crédito está errado (ex.: F00008) |
| RN-007 | Buscador ausente no dia: descartar | RN-018 e RN-019 | Idem |
| RN-008 | Buscador antes da data de início: descartar | RN-018 e RN-019 | Idem |
| RN-009 | REC antes da primeira RED: descartar | RN-018 e RN-020 | Uma hora vazia era lida como "antes" (ex.: F00097) |
| RN-011 | Hora vazia: manter | RN-020 | O tratamento depende da etapa |
| RN-012 | Hora fora do expediente: sinalizar | RN-020 | Idem |

## 3. Cálculos sobre as fichas

Código: `backend/services/percurso.py` (tentativas, encerramento e fila: a regra única da
[ADR-0023](adr/0023-percurso-da-ficha-fila-e-alertas.md)) e `backend/services/fichas.py`. Usam apenas
lançamentos **válidos** (não descartados). Testes: `tests/unitarios/test_percurso.py`, com os
cenários da regra, e `test_tratamento.py`.

| Cálculo | Definição | Origem |
|---|---|---|
| Situação | **Encontrada** se foi encerrada pelo REC conforme; **não localizada** se foi encerrada sem localização (na 5ª tentativa sem REC conforme, mesmo sem o PER, ou no dia do PER, o que vier primeiro); senão **em aberto** (pendente). Na tela: Encontrada, Não encontrada e Pendente | Regra 7; fluxo, item 7; ADR-0023 |
| Tentativas | Dias com evento de busca válido (RED, REC ou DEV), do começo da busca até o encerramento. Vários registros no mesmo dia são uma tentativa, e a conferência divergente conta. Fim de semana (RN-005), folga, feriado e dia sem busca não contam. As buscas depois do encerramento também não (RN-025) | Regra 5 |
| Encerramento | No dia do REC conforme (encontrada); na 5ª tentativa sem REC conforme ("não encontrada após 5 dias de busca"); ou no dia do PER, se ele vier antes. Depois do encerramento, a ficha não volta para a fila. Exceção: o REC conforme depois de um encerramento sem localização torna a ficha encontrada | Regra 7; fluxo, item 7; ADR-0023 |
| Fila do próximo dia útil | As fichas pendentes no fim do dia. O sistema não distribui fichas: a fila é calculada com o que foi registrado | ADR-0023 |
| Situação num dia escolhido | O mesmo cálculo, com os lançamentos até o fim do dia | Decisão 5 do modelo de dados |
| Início da busca | Data e hora da 1ª RED da ficha | Regra 6 |
| Tempo de busca | Horas corridas do início da busca ao REC conforme; **indeterminado** se o REC não tem hora | Regra 6; RN-020 |
| Tempo das fichas em aberto | Do início da busca até o fim do período (00h00 do dia seguinte à data final), como tempo **mínimo** | [ADR-0010](adr/0010-fichas-em-aberto-no-tempo-de-busca.md) |
| Coerência | Toda ficha com COM precisa estar encontrada; a importação informa qualquer exceção | ADR-0011 |

## 4. Indicadores (perguntas do desafio)

Decididos na [ADR-0015](adr/0015-definicoes-dos-indicadores.md). Código: `backend/services/indicadores.py`,
com `jornada.py` (dias e horas disponíveis) e `horas_de_busca.py` (tempo em busca). Testes:
`tests/unitarios/test_indicadores.py`, `test_horas_de_busca.py` e `test_jornada.py`, com casos
calculados à mão, e `tests/integracao/test_indicadores_base_fornecida.py`, com a base fornecida.

**Regras comuns:**
- entram os lançamentos válidos (os sinalizados entram, os descartados não);
- **dia útil:** segunda a sexta;
- **dia disponível de uma pessoa:** dia útil, a partir da `data_inicio`, sem ausência;
- **horas disponíveis:** dias disponíveis × `jornada_diaria_h`;
- **semana:** de segunda a domingo, numerada a partir do início do período;
- o filtro de período precisa estar dentro do período importado;
- os filtros de equipe e de pessoa, no gerador de relatório, só escolhem as linhas mostradas: o
  cálculo é feito com todos (na pergunta 3, a pessoa continua comparada com o grupo inteiro), e os
  totais por função continuam sendo do núcleo ([ADR-0019](adr/0019-interface-dos-relatorios.md), D3).

**Telas de acompanhamento** ([ADR-0021](adr/0021-cinco-telas-e-painel-de-produtividade.md), D3):
não criam indicadores novos. Mostram os da tabela abaixo com estes termos:
- **busca** = a tentativa da pergunta 3 (regra 5): uma ficha buscada por uma pessoa num dia,
  encerrada por REC ou DEV; **encontrou a ficha** = terminou em REC conforme. A busca sem buscador
  identificado (RN-019) fica fora das barras das pessoas, com uma nota;
- **buscas por dia disponível** = buscas ÷ dias disponíveis da pessoa;
- **em qual busca foi encontrada** = os dias de busca da ficha (regra 5), com a última faixa
  juntando 5 ou mais;
- **por área** = buscas que encontraram a ficha ÷ buscas na área, de **todas** as pessoas; a taxa
  da área da pergunta 3 (seção 4.1) conta só os buscadores, o grupo comparado, e por isso pode
  ser um pouco diferente;
- **área de uma ficha em busca** = a área do lançamento válido mais recente dela;
- **etapas registradas** = lançamentos em que a pessoa é a responsável;
- **média por dia útil** = fichas encontradas no período ÷ dias úteis do período. Com menos de
  2 dias úteis, o painel mostra a **média dos dias anteriores**, a dos dias de contexto. Com menos
  de 5 dias no período (`MINIMO_DE_DIAS_NO_GRAFICO`), os gráficos por dia mostram antes os dias
  úteis anteriores, mais claros, até completar 5. Esses dias ficam fora dos números do período;
- **situação de cada ficha** (tela Fichas, [ADR-0023](adr/0023-percurso-da-ficha-fila-e-alertas.md),
  D5) = a do fim do período importado ou a do fim do **dia escolhido** (seção 3), com a
  prioridade, as tentativas (a data, quem buscou e o resultado de cada uma), a data da distribuição
  (DIS), quem a encontrou (o buscador creditado no REC conforme, RN-019) e quando (a data e a hora
  desse REC; sem hora, "hora não registrada"). As abas separam as **pendentes** (na fila) das **não
  encontradas** (encerradas sem localização), e "Com 5 tentativas" reúne as que chegaram ao limite.
  Num dia escolhido entram as fichas distribuídas, buscadas ou com PER no dia e, se o núcleo
  trabalhou no dia, as que estavam na fila e não foram buscadas;
- **alertas de fichas** (ADR-0023, D6) = um por ficha e por dia, o mais grave, calculados com o
  mesmo percurso da tela, em três níveis: **URGENTE** (ficha urgente que vai para a 5ª tentativa,
  não encontrada no dia, encerrada sem localização, sem busca ou distribuída e não buscada);
  **Atenção** (ficha normal que vai para a 5ª tentativa ou foi encerrada sem localização; e os
  registros fora da regra: PER antes da 5ª tentativa, falta do PER, ficha na fila sem busca num
  dia de trabalho e RN-025); **Informativo** (ficha normal não encontrada nas primeiras
  tentativas ou distribuída e não buscada; ficha encontrada no dia). O nível nunca é dado só pela
  cor: há ícone e rótulo;
- **números simplificados:** contagens inteiras, percentuais sem casas (calculados das
  contagens), no máximo 1 casa nas médias e durações por extenso. O relatório e o CSV mantêm as
  casas completas;
- **sino de alertas** ([ADR-0022](adr/0022-sino-de-alertas-e-cartao-de-buscas.md) e ADR-0023, D7) =
  os alertas de fichas **urgentes e de atenção** do último dia com lançamento, para os dois
  perfis; e, só para o perfil Gestor, os buscadores **abaixo do padrão dos colegas** pela regra
  da pergunta 3 (seção 4.1), sempre no **período todo da base**. Estar acima do padrão não vira
  alerta;
- o painel não mostra o **tempo médio até encontrar** (ADR-0022): ele continua no relatório, em
  "Solicitações atendidas e não atendidas".

| Pergunta | Indicador | Como é calculado |
|---|---|---|
| 1 | Produção por pessoa, dia, semana e tipo | Lançamentos válidos contados por pessoa, em dois papéis: **buscador** (RED, REC e DEV em que buscou) e **responsável** (etapas que registrou). O REC é separado pelo resultado da conferência. A RED inserida (RN-021) conta só para o buscador. Também é mostrada a produção por hora disponível |
| 2 | Semana 2 × semana 1 | Quantidades dos dois períodos e taxa por hora disponível. A variação % é a da taxa, com a semana 1 como referência; é "não calculável" se a referência é zero. Os totais por função somam as quantidades e as horas de todas as pessoas da função. Na tela, a **evolução semana a semana** faz a mesma conta para cada semana do período em relação à anterior ([ADR-0019](adr/0019-interface-dos-relatorios.md), D2) |
| 3 | Fora do padrão do grupo | Ver a seção 4.1 ([ADR-0016](adr/0016-regra-de-disparidade.md)) |
| 4 | Qualidade da base | Linhas do arquivo com pelo menos um tratamento, **exceto a cobertura** (RN-017), que é uma situação válida. Cada linha conta uma vez: descartada; senão, sinalizada; senão, corrigida. Também mostra os registros inseridos e as contagens por regra. Vale para a base inteira. O detalhe de cada registro fica na tela Qualidade dos dados (ADR-0024) |
| 5 | Jornada registrada em produção | Horas em que a pessoa estava com **pelo menos uma ficha** em busca, dentro do expediente e sem o almoço, divididas pelas horas disponíveis. A busca vai da RED até o próximo evento da ficha no dia: REC, DEV ou repasse. O máximo pelo fluxo é 7 de 8 h (87,5%) |
| 6 | Distribuição das horas | As horas da pergunta 5 divididas pelo evento que encerrou cada busca. Cada minuto é dividido igualmente entre as fichas que a pessoa tinha naquele minuto. O restante da jornada aparece como "sem busca registrada" |
| 7 | Dias sem lançamento e sem ausência | Dia útil, com a pessoa já na equipe, sem ausência e sem nenhum lançamento válido, nem como buscador, nem como responsável |
| 8 | Atendidas × não atendidas | **Atendida:** encontrada no período (REC conforme, regra 7), com quantas já foram comunicadas (COM). **Não atendida:** encerrada sem localização no período: na 5ª tentativa sem REC conforme, mesmo sem o PER, ou pelo PER, o que vier primeiro ([ADR-0023](adr/0023-percurso-da-ficha-fila-e-alertas.md), D2). **Em aberto** no fim do período: à parte. A situação é calculada na data final do filtro. O tempo médio segue a ADR-0010 |

**Casos-limite:**

| Situação | Tratamento |
|---|---|
| Evento de busca sem hora na ficha, no dia | Busca **indeterminada**: fica fora das horas e é contada à parte |
| RED sem REC, DEV ou repasse no mesmo dia | Idem |
| RED sem buscador identificado (RN-019) | Idem |
| Pessoa sem jornada no cadastro | Horas disponíveis "não calculáveis"; fica fora das somas e é contada à parte |
| Pessoa sem expediente no cadastro | Horas em busca "não calculáveis"; idem |
| Referência zero na comparação | Variação "não calculável"; vale a diferença absoluta |
| Período importado com uma semana só | A comparação exige que os dois períodos sejam informados |
| Filtro fora do período importado, ou com início depois do fim | Recusado, com uma mensagem que explica o motivo |

### 4.1 Pergunta 3: fora do padrão do grupo

Decidida na [ADR-0016](adr/0016-regra-de-disparidade.md), com a taxa dos colegas e os mínimos
separados da [ADR-0017](adr/0017-comparar-com-os-colegas-e-separar-os-minimos.md).
Código: `backend/services/disparidade.py`. Testes: `tests/unitarios/test_disparidade.py`, com casos
calculados à mão, e `tests/integracao/test_indicadores_base_fornecida.py` (`test_p3_...`).

**Em uma frase:** cada buscador é comparado com o que os **colegas** encontraram nas mesmas áreas,
com o mesmo número de tentativas.

| Termo | Definição |
|---|---|
| Grupo | Os buscadores do núcleo (função `Buscador`). Líderes e chefe ficam **fora da comparação**, com o motivo |
| Tentativa | Busca de uma ficha num dia, por um buscador, encerrada por REC ou DEV (regra 5). REC divergente e REC conforme no mesmo dia são uma tentativa. Uma busca encerrada por repasse conta para quem recebeu a ficha |
| Encontrada | Tentativa com REC conforme (regra 7) |
| Taxa dos colegas na área | (Encontradas da área − encontradas da pessoa) ÷ (tentativas da área − tentativas da pessoa), com os buscadores, no período. A pessoa não entra no padrão com que é comparada. A área é a do evento, já corrigida pela RN-022 |
| Esperadas | Soma, área por área, de tentativas da pessoa × taxa dos colegas na área |
| Razão | Encontradas ÷ esperadas. 1,00 é exatamente o padrão dos colegas |
| Abaixo do padrão | Razão **≤ 1 − limite** (0,60 com o limite de 40%) |
| Acima do padrão | Razão **≥ 1 + limite** (1,40) |

**Dados insuficientes** (aparece no lugar do alerta, com o motivo, e sem a razão):
- a pessoa tem menos tentativas que `MINIMO_DE_TENTATIVAS_DA_PESSOA` (10) nas áreas consideradas;
- o grupo tem menos pessoas que `MINIMO_DE_PESSOAS` (3) com tentativas suficientes: ninguém é comparado;
- os colegas não encontraram nenhum processo nas áreas em que a pessoa buscou.

Numa área em que os colegas têm menos tentativas que `MINIMO_DE_TENTATIVAS_DA_AREA` (10), não há
taxa: as tentativas da pessoa nela **ficam fora da conta**, e o resultado informa quantas foram.

O resultado mostra, para todas as pessoas: a situação e o motivo, as tentativas e encontradas da
pessoa e dos colegas por área, as esperadas, a razão, os dias disponíveis, as ausências e as
encontradas por hora disponível. A taxa geral de cada área, com todos os buscadores, aparece só
como informação. O resultado indica um **desvio para análise**, e não avalia o desempenho: a base
não registra a dificuldade de cada ficha.

**Base fornecida (período inteiro):** Área 1 com 71,9% (41 de 57) e Área 2 com 23,0% (31 de 135).

| Buscador | Esperadas | Encontradas | Razão | Situação |
|---|---|---|---|---|
| C01 | 7,2 | 3 | 0,42 | abaixo do padrão |
| C02 | 7,6 | 7 | 0,92 | dentro |
| C03 | 12,8 | 19 | 1,48 | **acima do padrão** |
| C04 | 6,1 | 7 | 1,15 | dentro |
| C05 | 8,0 | 9 | 1,12 | dentro |
| C06 | 8,0 | 11 | 1,38 | dentro |
| C07 | 13,2 | 13 | 0,98 | dentro |
| C08 | 7,2 | 3 | 0,41 | abaixo do padrão |

## 5. Premissas (decisões onde o dicionário não define)

| Premissa | Decisão | Motivo |
|---|---|---|
| Período de referência | Informado na importação (`--inicio`/`--fim`) ou inferido: semanas (segunda a domingo) com ao menos 5% dos lançamentos | A base de verificação pode ter outro período; datas isoladas não devem esticá-lo |
| Nova importação | Substitui a base anterior | Uma base por vez; evita misturar a base fornecida com a de verificação |
| Quantas bases o sistema tem | A pasta `PASTA_DAS_BASES` (`database/dados`) é a base padrão, e cada subpasta dela com os 4 CSVs é outra base. A base em uso é a importada no banco, reconhecida pela impressão digital (SHA-256) dos 4 arquivos. A base enviada pela tela fica em uso, mas não entra na lista | Nenhuma migração; uma fonte da verdade só (a importação); ADR-0024 |
| Registros adicionados pela tela (Adicionar ficha e Adicionar colaborador) | Cada um vira uma linha a mais da planilha, no fim do arquivo, e passa pelas **mesmas regras de tratamento**. Ficam guardados com a impressão digital da base: somem se outra base for usada e voltam com ela. Só o Gestor adiciona. A data de um registro de ficha precisa estar no período da base em uso, e a pessoa, no cadastro | Nenhum caminho para os dados fora das regras; nada se perde na troca de base; [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| Campos do formulário de ficha | Toda etapa tem área; só as etapas de busca (RED, REC e DEV) têm buscador; só o recebimento (REC) tem o resultado da conferência (`conforme` ou `divergente`); o `id_lancamento` é o maior da base + 1 | O padrão do dicionário (e da base fornecida, conferido etapa por etapa); ADR-0026 |
| Planilha online | Google Planilhas com as 4 abas do dicionário, lida pelo link "Qualquer pessoa com o link". Com uma tela aberta, o sistema a confere a cada 30 s (`SEGUNDOS_ENTRE_VERIFICACOES`) e, se mudou, importa. Com ela em uso, os botões de adicionar ficam desligados (uma fonte da verdade) | Decisão do Victor (ADR-0026); "tempo real" sem servidor público nem login no Google |
| Tipo da ausência na tela Qualidade dos dados | Sem a permissão de ver as ausências, o motivo diz "estava ausente", sem o tipo (folga, férias) | ADR-0018 e ADR-0024 |
| Fichas em aberto no tempo médio | Contadas até o fim do período, separadas das encontradas | Regra deixada em aberto (seção 5 do dicionário); ADR-0010 |
| Quem tinha a ficha | Buscador da última RED do dia até o momento do evento; RED sem hora conhecida é considerada posterior às de hora conhecida | Só repasses no meio do dia ficam sem horário padrão |
| Prioridade em empate | Vale a do primeiro lançamento da ficha | Critério estável e reproduzível |
| Valores inválidos nas tabelas de apoio | Só o identificador é essencial (colaborador: id; tipo: código de 3 letras; ausência: id e data). Sem ele, a linha é ignorada. Os demais campos inválidos ficam vazios, com aviso, e a linha continua valendo. O expediente é um conjunto: se não fecha, os três horários ficam vazios ([ADR-0014](adr/0014-representante-etapas-unicas-e-cadastro-por-campo.md)) | Um único campo errado não pode apagar uma pessoa ou um tipo de atividade |
| Valores a mais numa linha | Uma linha com mais valores do que o cabeçalho (ex.: um ponto e vírgula sem aspas dentro da observação) continua valendo: os valores a mais são desconsiderados, com aviso, como um campo inválido. Um ponto e vírgula sobrando no fim da linha, sem valor, não gera aviso ([ADR-0025](adr/0025-execucao-pela-comissao.md)) | Uma linha mal formatada não pode derrubar a importação da base inteira |
| Arquivo fora do formato | CSV em UTF-8, separado por ponto e vírgula (dicionário, seção 1). Outro formato (ex.: o "CSV" comum do Excel, em Windows-1252) interrompe a importação com uma mensagem que diz o arquivo e o formato esperado; a base em uso não muda ([ADR-0025](adr/0025-execucao-pela-comissao.md)) | Ler com a codificação errada trocaria os acentos sem aviso |
| Campo vazio no cadastro | Expediente vazio: usa o expediente geral (menor entrada e maior saída conhecidas). Data de início vazia: a verificação de entrada não se aplica. Função vazia: a pessoa não é reconhecida como líder ou chefe, e a RN-017 não se aplica aos registros dela | Substitutos documentados, testados um a um |
| Função responsável de uma etapa que nenhum colaborador tem | Aviso na importação; a etapa é mantida | Revela diferenças de grafia (ex.: "Lider" sem acento), que afetariam a RN-017 |
| Identificador do lançamento que não é número ou não cabe num inteiro de 64 bits | Fica vazio em `id_lancamento_origem`; o valor original continua em `valores_originais` | O identificador é só informação; a chave do lançamento é própria |
| Feriados | Não são considerados: a base não os informa. Um feriado apareceria como dia útil sem registro (pergunta 7). Os alertas de fichas dizem "no próximo dia útil", sem prever a data, e um dia sem nenhum lançamento no núcleo não gera o alerta de ficha sem busca (ADR-0023, D8) | Limitação documentada |
| Ficha com 5 tentativas sem localização e sem PER | Encerrada como "não encontrada após 5 dias de busca" na 5ª tentativa, com um alerta de que falta registrar o PER | Fluxo, item 7: o não localizado vem depois de 5 dias de busca; ADR-0023, D2 |
| PER antes da 5ª tentativa | Vale o registro do chefe: a ficha é encerrada no dia do PER, e a RN-015 sinaliza o registro | ADR-0023, D4 |
| Fichas simultâneas na pergunta 6 | O tempo de cada minuto é dividido igualmente entre as fichas que a pessoa tinha | A base não diz em qual ficha a pessoa estava trabalhando |
| Tempo de coordenação de líderes e chefe | Não é medido: essas etapas são registradas como momentos, sem duração | A base não tem a duração das atividades |
| RED inserida pelo tratamento, no papel de responsável | Não conta como produção | Ninguém a registrou |
| Arredondamento | Escolar (o 5 sobe), só no resultado final; as contas usam frações exatas | Quem confere à mão chega ao mesmo número |

## 6. Parâmetros

Os valores que vêm do dicionário ou de premissas ficam em `backend/config/parametros.py`,
e não espalhados pelo código:
- a pasta das bases (`PASTA_DAS_BASES`, `database/dados`): a base padrão do sistema, que o comando de
  importação carrega sem `--pasta`; cada subpasta dela com os 4 CSVs é outra base (ADR-0024);
- os códigos das etapas;
- 5 tentativas para PER: a 5ª sem localização encerra a ficha (ADR-0023);
- 30 minutos após a entrada (RED) e antes do fim (DEV);
- os dias úteis (segunda a sexta) e a duração do almoço (1 hora);
- as ações que não contam como problema de qualidade (a cobertura);
- a fração mínima para inferir o período;
- a função comparada na pergunta 3 (`Buscador`), o limite de disparidade (40%) e os mínimos para
  comparar: 10 tentativas da pessoa, 10 tentativas dos colegas na área e 3 pessoas (ADR-0016 e ADR-0017);
- o controle de acesso (ADR-0018): os perfis (`gestor` e `consulta`), a regra de senha (de 8 a 128
  caracteres, com letra e número), o bloqueio (5 senhas erradas seguidas bloqueiam por 15 minutos)
  e a expiração da sessão (30 minutos sem uso). O que cada perfil vê está na ADR-0018, D1.