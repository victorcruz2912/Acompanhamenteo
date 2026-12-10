# ADR-0010: Contar as fichas em aberto até o fim do período, separadas das encontradas

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

O dicionário de dados define o **tempo de busca** como as horas corridas entre a
primeira redistribuição (RED) da ficha e o recebimento com conferência conforme (REC),
incluindo noites e fins de semana (regra 6).

No fim do período, algumas fichas **não foram encontradas nem registradas como não
localizadas** (PER). Na base fornecida, são 12 de 98. O dicionário deixa a regra em
aberto (seção 5): essas fichas podem ser deixadas de fora do tempo médio, ou contadas até
o fim do período com a indicação de que ainda estão em aberto.

**Como tratar as fichas em aberto no tempo médio de busca?**

## Fatores de decisão

- **Não distorcer o indicador:** a média deve representar a experiência real de quem espera.
- **Transparência:** quem lê o relatório precisa saber o que entrou no cálculo.
- **Coerência com a regra 6:** o solicitante aguarda em tempo integral.
- **Aplicação consistente** em todos os indicadores e relatórios.

## Opções consideradas

1. Deixar as fichas em aberto fora do tempo médio
2. **Contá-las até o fim do período, marcadas como "em aberto", e mostrar o resultado
   separado do das encontradas**

## Decisão

Escolhemos a **opção 2**.

Para uma ficha em aberto, o tempo é contado da primeira RED até o **fim do período de
referência** (00h00 do dia seguinte à data final). Esse valor é um **tempo mínimo**: a
ficha certamente levará pelo menos isso.

O relatório mostra sempre os três números:

| Indicador | O que inclui |
|---|---|
| Tempo médio das fichas **encontradas** | Só fichas com REC conforme (tempo exato) |
| Tempo médio **incluindo as em aberto** | Encontradas + em aberto (tempo mínimo) |
| Quantidade de fichas em aberto | Para dimensionar a diferença entre os dois |

Fichas **não localizadas** (PER) não entram no tempo de busca, porque a busca foi
encerrada sem encontrar o processo. Elas aparecem em indicador próprio.

### Por que não deixar as em aberto de fora

As fichas que ficam em aberto são, em geral, as **mais difíceis**. Deixá-las de fora
faria o tempo médio parecer menor do que a espera real dos solicitantes. É o chamado
**viés de sobrevivência**: só entram na média os casos que "sobreviveram" até o fim.

## Prós e contras das opções

### 1. Deixar de fora

- ✅ Simples; só usa tempos exatos.
- ❌ Subestima o tempo de busca, justamente omitindo os casos mais demorados.
- ❌ O indicador melhora quando há mais fichas paradas, o que é o oposto do desejado.

### 2. Contar até o fim do período, separado (escolhida)

- ✅ Reflete a espera real do solicitante (coerente com a regra 6).
- ✅ Mostrar os dois números deixa a escolha transparente e permite comparar.
- ❌ Para as fichas em aberto, o tempo é um mínimo, não o tempo final.
- ❌ O resultado depende da data de corte do período (por isso ela é sempre informada no relatório).

## Consequências

- **Positivas:** indicador honesto sobre a espera; a escolha fica explícita para quem lê.
- **Negativas / riscos:** dois valores de tempo médio podem confundir. Mitigado por rótulos
  claros e uma nota explicativa no relatório.
- **Como cumprir:**
  1. Toda exibição do tempo médio indica se inclui ou não as fichas em aberto.
  2. A data de corte usada aparece no relatório.
  3. Testes com fichas encontradas, em aberto e não localizadas, incluindo o caso-limite
     de uma base sem nenhuma ficha em aberto.

## Referências

- Dicionário de dados: regra 6 (tempo de busca), regra 7 (ficha encontrada), seção 5 (regra em aberto).
- [ADR-0009](0009-politica-de-tratamento-dos-dados.md): tratamento dos dados.
