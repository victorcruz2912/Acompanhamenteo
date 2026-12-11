# ADR-0011: Tratar os problemas da base no nível do campo, usando o fluxo da ficha como evidência

- **Status:** aceita. A RN-021 foi alterada pela [ADR-0012](0012-inserir-red-ausente.md) (a RED ausente passa a ser inserida); a RN-018 foi refinada pela [ADR-0014](0014-representante-etapas-unicas-e-cadastro-por-campo.md).
- **Data:** 2026-12-11
- **Decisores:** candidato(a) responsável pelo protótipo
- **Substitui:** [ADR-0009](0009-politica-de-tratamento-dos-dados.md). O princípio "nenhum registro é
  apagado, todo tratamento tem status e motivo" continua valendo; mudam as regras de exclusão.

## Contexto e problema

A ADR-0009 classificava cada lançamento **inteiro** como válido, corrigido ou excluído. Uma
reanálise, olhando cada registro **dentro do histórico da sua ficha**, mostrou que essa abordagem
produz resultados errados:

- **F00008** tem três REC conforme, cada um com um defeito diferente: às 06:50 (antes da RED do
  dia), às 16:07 com o buscador inexistente C12, e no sábado 07/03. Pela ADR-0009, os três seriam
  excluídos e a ficha passaria a "não encontrada", embora tenha ENC às 16:09 e COM às 16:28 no
  mesmo dia. O REC das 16:07 aconteceu; só o buscador está errado. A RED do dia mostra que a ficha
  estava com C02.
- **F00097** tem um único REC, com a hora vazia. Tratado como "antes da RED", tornaria não
  encontrada uma ficha encontrada e comunicada.

A reanálise também encontrou problemas que a ADR-0009 não cobria: REC sem a RED do dia (F00035),
área divergente dentro do mesmo dia (F00002, F00007) e responsável registrando durante as próprias
férias (F00080).

**Como tratar os problemas sem descartar eventos que aconteceram, sem inventar dados e de forma
que funcione com qualquer base?**

## Fatores de decisão

- **Não perder eventos reais:** um campo errado não torna o evento falso.
- **Não inventar dados:** completar um valor só quando o dicionário define o padrão.
- **Coerência do fluxo:** a ficha não pode terminar "comunicada, mas não encontrada".
- **Generalidade:** regras descrevem situações, nunca identificadores ou datas da base.
- **Rastreabilidade:** cada decisão registrada com a regra e o motivo.

## Opções consideradas

1. Manter a ADR-0009 (validade do registro inteiro)
2. **Validade por campo, com o fluxo da ficha como evidência e um registro representante por etapa**

## Decisão

Escolhemos a **opção 2**. Para cada lançamento, três perguntas são respondidas **separadamente**:

1. **O evento aconteceu?** Só é descartado o registro que é **cópia** ou **impossível**.
2. **Quando?** Data e hora são avaliadas à parte; uma hora inválida não invalida o evento.
3. **Quem fez?** O buscador e o responsável são avaliados à parte; um crédito inválido não invalida o evento.

### Origem das regras

Toda regra tem duas partes. **O que é o correto** vem do dicionário da comissão (formato, período,
regras 1 a 7 e fluxo da seção 3). **O que fazer quando está errado** é decisão nossa: o dicionário
deixa isso a cargo do participante ("encontrar e tratar esses problemas faz parte do desafio").

### Regras

**Correções de formato**

| Regra | Situação | Tratamento | Origem no dicionário |
|---|---|---|---|
| RN-001 | Código de atividade com espaços ou minúsculas | Padronizar | `codigo_atividade` é um código de `tipos_atividade` |
| RN-002 | Data `dd/mm/aaaa` | Converter para `aaaa-mm-dd` | Seção 1: "Datas: aaaa-mm-dd" |

**Descarte do registro inteiro (cópia ou impossível)**

| Regra | Situação | Origem no dicionário |
|---|---|---|
| RN-003 | Duplicado exato (mantém-se um) | Seção 1: a base pode conter duplicados |
| RN-004 | Data fora do período de referência | Seção 1: período da base |
| RN-005 | Data em sábado ou domingo | Regra 1: só há trabalho de segunda a sexta |
| RN-018 | **Registro redundante:** mesma ficha, mesmo dia, mesma etapa (REC ou DEV) e mesmo resultado de outro registro escolhido como **representante** | Regra 7 e fluxo: um processo é entregue uma vez |

**Representante (RN-018):** entre os registros redundantes, vale o primeiro com **hora válida**
(RN-020); em empate, o que tem buscador válido. A RED fica fora desta regra, porque várias RED no
mesmo dia são normais (repasses).

**Tratamento de campos (o evento continua válido)**

| Regra | Situação | Tratamento | Origem no dicionário |
|---|---|---|---|
| RN-019 | Buscador inválido no representante: inexistente, ausente no dia, antes da `data_inicio`, ou diferente de quem tinha a ficha | Crédito a **quem tinha a ficha** (última RED do dia antes do evento). Sem RED no dia: "não identificado". Sinalizado | `id_buscador`: "quem fez a busca"; fluxo, item 2 (RED) |
| RN-020 | Hora inválida: vazia, fora do expediente, ou antes da RED do dia | A hora é desconsiderada. Completada **só** onde o dicionário define o horário: RED inicial do dia (entrada do buscador + 30 min) e DEV (fim do expediente − 30 min). **REC nunca é completado**: tempo de busca "indeterminado". Sinalizado | Regra 1; `tipos_atividade.momento_do_registro` |
| RN-022 | Área diferente da área da RED no mesmo dia | Vale a área da RED do dia. Sinalizado | `area`: "onde a ficha foi buscada **no dia**" |
| RN-023 | Responsável ausente no dia, sem que seja cobertura prevista | Evento válido; sem crédito ao responsável. Sinalizado | Regras 2 e 4 |

**Sinalizações de fluxo (sem alterar o cálculo)**

| Regra | Situação | Tratamento | Origem no dicionário |
|---|---|---|---|
| RN-010 | Mesmo `id_lancamento` em registros diferentes | Ambos mantidos (chave própria). Sinalizado | `id_lancamento`: identificador |
| RN-013 | COM sem ENC | Sinalizado | Fluxo, itens 5 e 6 |
| RN-014 | Prioridade diferente da predominante na ficha | Usa-se a predominante. Sinalizado | "Prioridade marcada **na ficha**" |
| RN-015 | PER sem as tentativas exigidas, ou sem líder na última | Mantido como não localizada. Sinalizado | Fluxo, item 7; regra 4 |
| RN-016 | REC conforme representante em mais de um dia | Vale o primeiro. Sinalizado | Regra 7 |
| RN-017 | Etapa registrada por outra função | **Válido** se a pessoa da função esperada estava ausente (cobertura). Senão, sinalizado | Regra 4: o chefe cobre o líder em férias |
| RN-021 | **Dia de busca sem RED:** REC ou DEV num dia sem RED da ficha | Evento válido; o dia conta como tentativa; início da busca no horário padrão da RED; buscador "não confirmado pela RED". Sinalizado | Fluxo, itens 2 a 4; regra 5 |

**Tentativa** (regra 5 do dicionário): um dia conta como tentativa quando a ficha tem **qualquer**
evento de busca válido no dia (RED, REC ou DEV), e não apenas RED (ver RN-021).

### Ordem de aplicação

1. Correções de formato (RN-001, RN-002).
2. Descartes de registros inteiros (RN-003, RN-004, RN-005).
3. Escolha dos representantes e descarte dos redundantes (RN-018).
4. Tratamento de campos (RN-019, RN-020, RN-022, RN-023).
5. Sinalizações de fluxo (RN-010, RN-013 a RN-017, RN-021).

### O que mudou em relação à ADR-0009

| Regra da ADR-0009 | Situação |
|---|---|
| RN-001 a RN-005, RN-010, RN-013, RN-014, RN-015, RN-017 | Mantidas |
| RN-016 | Ajustada: vale o primeiro REC conforme **representante** |
| RN-006, RN-007, RN-008 (excluir por buscador inválido) | Substituídas por RN-018 (redundância) e RN-019 (crédito pela RED) |
| RN-009 (excluir REC antes da RED) | Substituída por RN-018 e RN-020 |
| RN-011, RN-012 (hora vazia, fora do expediente) | Substituídas por RN-020 |
| — | Novas: RN-021, RN-022, RN-023 |

### O que parece erro, mas não é

Verificado na base fornecida e tratado como válido:

- Líderes buscando: todos os casos ocorrem na 5ª tentativa ou com buscador da equipe ausente (regra 4).
- Chefe registrando etapas de líder durante as férias do líder (regra 4; RN-017).
- REC divergente sem DEV no mesmo dia: no REC o buscador já entregou a ficha ao líder (fluxo, item 3).
- Mais de uma RED no mesmo dia com a observação de repasse (fluxo, item 2).

## Prós e contras das opções

### 1. Manter a ADR-0009

- ✅ Mais simples: cada registro tem um único status.
- ❌ Descarta eventos reais por causa de um único campo errado (F00008, F00097).
- ❌ Gera estados impossíveis, como ficha comunicada mas não encontrada.

### 2. Validade por campo, com representante (escolhida)

- ✅ Preserva todo evento que o fluxo confirma.
- ✅ Completa valores só onde o dicionário define o padrão; o restante fica "indeterminado".
- ✅ Uma regra (RN-018) resolve todas as cópias com buscador ou hora errados.
- ❌ Mais complexa: cada campo tem a sua validade, e a ordem de aplicação importa.
- ❌ O crédito pela RED (RN-019) é uma inferência. Mitigado pela sinalização.

## Consequências

- **Positivas:** indicadores coerentes com o fluxo; tratamento explicável caso a caso;
  rastreabilidade de cada inferência.
- **Negativas / riscos:** mais regras para implementar e testar; a ordem de aplicação precisa de testes.
- **Como cumprir:**
  1. O modelo de dados registra a validade e o motivo **por campo** (tabela de ocorrências com o campo afetado).
  2. Valores completados (RN-020) e créditos inferidos (RN-019) são sempre marcados como tais.
  3. Toda regra tem teste com o seu ID, incluindo os casos que "parecem erro, mas não são".
  4. Ao final de cada importação, o sistema verifica a coerência: toda ficha com COM deve estar encontrada.
  5. `docs/tratamento-dos-dados.md` lista, para a base fornecida, quantos registros cada regra afetou.

## Referências

- [ADR-0009](0009-politica-de-tratamento-dos-dados.md): política anterior, substituída por esta.
- [ADR-0010](0010-fichas-em-aberto-no-tempo-de-busca.md): fichas em aberto no tempo de busca.
- Dicionário de dados: seções 1 (arquivos), 2 (campos), 3 (fluxo) e 4 (regras 1 a 7).