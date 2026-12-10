# ADR-0009: Tratar os problemas da base sem apagar registros, com status e motivo

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

A base fornecida (`producao.csv`, `colaboradores.csv`, `tipos_atividade.csv`,
`ausencias.csv`) contém, de propósito, dados ausentes, duplicados, datas incoerentes e
outras inconsistências. A análise da base encontrou 16 tipos de problema em
`producao.csv`, descritos em `docs/tratamento-dos-dados.md`.

A solução precisa responder: *"Quanto da base tem problema de qualidade, e o que foi
feito com esses registros?"* (pergunta 4 do desafio). Ela também será executada com
uma **segunda base**, de mesma estrutura e valores diferentes.

A análise mostrou ainda que **um único erro costuma violar várias regras ao mesmo
tempo**. Exemplo: um recebimento copiado para um domingo é, ao mesmo tempo, "fim de
semana", "recebimento antes da redistribuição" e "recebimento repetido". E que algumas
situações **parecem erro, mas são previstas** pelas regras (ex.: o chefe registrando
etapas de líder enquanto cobre as férias dele).

**O que fazer com cada registro problemático, de forma que o tratamento seja
explicável, reproduzível e funcione com qualquer base?**

## Fatores de decisão

- **Rastreabilidade:** para cada registro, saber o que foi feito e por quê.
- **Não distorcer os indicadores:** cópias e registros impossíveis não podem inflar a produção.
- **Não perder informação:** um registro com defeito de forma pode descrever um fato real.
- **Generalidade:** regras baseadas em condições ("buscador não existe no cadastro"),
  nunca em valores da base ("C12").
- **Reprodutibilidade:** a mesma base gera sempre o mesmo resultado.

## Opções consideradas

1. Apagar os registros problemáticos antes de calcular
2. Usar a base como veio, sem tratamento
3. **Classificar cada registro (válido, corrigido, excluído dos cálculos), sempre com o
   motivo, e sinalizar os que merecem atenção**

## Decisão

Escolhemos a **opção 3**. **Nenhum registro é apagado.** Cada lançamento recebe:

- um **status**: `valido`, `corrigido` ou `excluido` (excluído **dos cálculos**, mas mantido na base);
- a lista de **motivos**, com o ID da regra que se aplicou (`RN-xxx`);
- uma marca de **sinalizado**, quando o registro entra nos cálculos mas merece análise.

### As três categorias de tratamento

**Corrigir automaticamente**: quando o valor correto é inequívoco.

| Regra | Condição | Tratamento |
|---|---|---|
| RN-001 | Código de atividade com espaços ou letras minúsculas | Remover espaços e converter para maiúsculas |
| RN-002 | Data no formato `dd/mm/aaaa` | Converter para `aaaa-mm-dd` |

**Excluir dos cálculos, com motivo**: quando o registro é uma cópia ou descreve algo impossível.

| Regra | Condição | Por quê |
|---|---|---|
| RN-003 | Duplicado exato (todos os campos iguais) | Contaria a mesma etapa duas vezes. Mantém-se o primeiro |
| RN-004 | Data fora do período de referência da base | Não pertence ao período analisado |
| RN-005 | Data em sábado ou domingo | Regra 1 do dicionário: só há trabalho de segunda a sexta |
| RN-006 | Buscador que não existe no cadastro | Não há a quem atribuir a produção |
| RN-007 | Buscador ausente no dia (folga ou férias em `ausencias.csv`) | Não poderia ter trabalhado |
| RN-008 | Buscador antes da sua `data_inicio` | Ainda não fazia parte da equipe |
| RN-009 | Recebimento (REC) antes da primeira redistribuição (RED) da ficha | Impossível no fluxo; gera tempo de busca negativo |

**Manter, mas sinalizar**: quando o fato provavelmente ocorreu e só o registro tem algo estranho.

| Regra | Condição | Tratamento |
|---|---|---|
| RN-010 | Mesmo `id_lancamento` em registros de conteúdo diferente | Ambos mantidos; o conflito de identificador é sinalizado |
| RN-011 | Hora vazia | Mantido; não entra em cálculos que dependem da hora |
| RN-012 | Hora fora do expediente do colaborador | Mantido e sinalizado |
| RN-013 | Etapa faltando no fluxo (ex.: COM sem ENC) | Mantido e sinalizado |
| RN-014 | Prioridade diferente da predominante na ficha | Usa-se a prioridade predominante da ficha; sinalizado |
| RN-015 | Ficha "não localizada" (PER) sem as tentativas exigidas, ou sem líder na última | Mantido e sinalizado |
| RN-016 | Mais de um recebimento "conforme" válido para a mesma ficha | Vale o primeiro; os demais são sinalizados |

### O que parece erro, mas é previsto

| Regra | Condição | Tratamento |
|---|---|---|
| RN-017 | Etapa registrada por alguém de outra função | **Válido** se a pessoa da função esperada, da mesma equipe, estava ausente no dia (regra 4 do dicionário: o chefe cobre o líder em férias). Caso contrário, sinalizado |

### Ordem de aplicação

1. **Correções** (RN-001, RN-002), para que comparações posteriores vejam valores padronizados.
2. **Exclusões** (RN-003 a RN-009), na ordem da tabela. O primeiro motivo encontrado é o
   **motivo principal**; os demais também são registrados.
3. **Sinalizações** (RN-010 a RN-017), avaliadas apenas sobre os registros não excluídos.

Essa ordem resolve o efeito em cascata: a cópia de um recebimento num domingo é excluída
por RN-005 e, por isso, não chega a gerar um falso "recebimento repetido" (RN-016).

## Prós e contras das opções

### 1. Apagar os registros problemáticos

- ✅ Simples; os cálculos ficam limpos.
- ❌ Impossível responder "o que foi feito com esses registros".
- ❌ Apagar é irreversível: um erro na regra destrói dados sem deixar rastro.

### 2. Usar a base como veio

- ✅ Nenhum trabalho de tratamento.
- ❌ Indicadores distorcidos: duplicados inflam a produção e datas impossíveis geram tempos negativos.

### 3. Classificar com status e motivo (escolhida)

- ✅ Todo tratamento é rastreável e reversível.
- ✅ A pergunta 4 é respondida com números: quantos registros em cada status e por qual regra.
- ✅ Regras por condição funcionam com qualquer base.
- ❌ Mais complexo: cada registro carrega status e motivos.
- ❌ A ordem de aplicação das regras precisa ser respeitada e testada.

## Consequências

- **Positivas:** tratamento auditável; indicadores protegidos contra cópias e
  impossibilidades; o relatório de qualidade sai diretamente dos status e motivos.
- **Negativas / riscos:** um registro excluído por engano some dos indicadores. Mitigado
  porque ele continua na base e o motivo fica visível para revisão.
- **Como cumprir:**
  1. Nenhum código apaga lançamentos importados.
  2. Toda regra é escrita como **condição genérica**; nenhum identificador ou data da base
     aparece no código.
  3. O **período de referência** (data inicial e final) é um parâmetro da importação, nunca fixo no código.
  4. Cada regra tem ao menos um teste com o seu ID (ADR-0008).
  5. `docs/tratamento-dos-dados.md` lista os problemas encontrados na base fornecida e
     quantos registros cada regra afetou.

## Referências

- Dicionário de dados do desafio: seções 3 (fluxo) e 4 (regras de negócio).
- [ADR-0006](0006-validacao-de-entrada-pydantic.md): validação registro a registro (Pydantic).
- [ADR-0008](0008-testes-com-pytest.md): testes com o ID da regra.
