# ADR-0016: Sinalizar quem está fora do padrão comparando as encontradas com as esperadas pela área

- **Status:** aceita. A taxa da área (D1) e os mínimos de tentativas (D4) foram **substituídos pela
  [ADR-0017](0017-comparar-com-os-colegas-e-separar-os-minimos.md)**: cada pessoa passa a ser
  comparada só com os colegas, e o mínimo da pessoa e o da área passam a ser parâmetros separados.
- **Data:** 2026-12-15
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

A pergunta 3 do desafio pede para identificar quem está fora do padrão do grupo, com um limite
configurável. As orientações pedem considerar o contexto (ausências, jornada e tipo de atividade)
antes de sinalizar alguém. Também pedem que o alerta não seja um julgamento de desempenho.

O dicionário não diz como comparar as pessoas. Mas a base mostra que **a área pesa mais do que a
pessoa**. Entre os buscadores, 72% das tentativas na Área 1 terminam com o processo encontrado,
contra 23% na Área 2, como diz a regra 3 do dicionário. Quem decide em que área cada um busca é o
líder, e não o buscador. O volume também não depende do buscador: o líder distribui as fichas, e
as ausências e a data de início reduzem os dias de trabalho.

**Como comparar uma pessoa com o grupo sem atribuir a ela o efeito da área, da agenda e da
distribuição das fichas?**

## Fatores de decisão

- **Contexto antes de comparar:** área, ausências, data de início e volume recebido.
- **Explicável em uma frase** e conferível à mão pela comissão.
- **Não julgar:** o alerta aponta um desvio para o chefe olhar, e não uma nota.
- **Funcionar com a base de verificação:** sem valores fixos, com qualquer conjunto de áreas e com
  campos que podem faltar.
- **Não alertar com poucos dados:** com poucas fichas, a diferença pode ser só acaso.

## Definições usadas

- **Tentativa:** a busca de uma ficha num dia, por um buscador, que terminou em **REC** (conforme
  ou divergente) ou **DEV**, com o buscador creditado (RN-019). É a regra 5 do dicionário, vista
  pelo lado de quem buscou. A busca encerrada por um repasse não conta para quem repassou: o
  resultado dela é de quem recebeu a ficha.
- **Encontrada:** tentativa que terminou em REC conforme (regra 7).
- **Área da tentativa:** a área do evento, já corrigida pela RN-022 (vale a área da RED do dia).
- **Taxa da área:** encontradas ÷ tentativas de **todo o grupo** naquela área, no período.

## Opções consideradas e decisões

### D1. A métrica

1. Encontradas por hora disponível (a mesma taxa da pergunta 2).
2. Taxa de acerto: encontradas ÷ tentativas.
3. **Encontradas ÷ esperadas pela área.**

**Decisão: opção 3.** As **esperadas** de uma pessoa são a soma, área por área, das tentativas
dela vezes a taxa da área. A **razão** é encontradas ÷ esperadas: 1,00 é exatamente o padrão do
grupo.

Exemplo da base fornecida (C01): 5 tentativas na Área 1 e 14 na Área 2. Esperadas =
5 × 71,9% + 14 × 23,0% = 6,8. Encontradas = 3. Razão = 3 ÷ 6,8 = **0,44** (44% do esperado).

- A opção 1 não considera a área nem o volume recebido. O C02 da base, que buscou 14 de 20 vezes na
  Área 2, ficaria no limite do alerta por causa da área (0,109 por hora, contra uma mediana de 0,144).
- A opção 2 considera o volume, mas não a área.
- Na opção 3, as ausências e a data de início já entram, porque reduzem as tentativas; a área entra
  pelas esperadas. A produção por hora disponível continua aparecendo no alerta, como informação.

### D2. O grupo de comparação

1. **Todos os buscadores do núcleo, das duas equipes.**
2. Os buscadores de cada equipe, separados.
3. Todos, inclusive líderes e chefe.

**Decisão: opção 1.** Com a área ajustada, a diferença entre as equipes já é considerada. Separar por
equipe deixaria grupos de 4 pessoas, pequenos para definir um padrão.

Líderes e chefe aparecem como **"fora da comparação"**, com o motivo. As buscas deles são exceções
(regra 4: falta de alguém e 5ª tentativa, a mais difícil), e o tempo de coordenação não é
mensurável com a base (ADR-0015). Pessoas sem função no cadastro também ficam fora, com o motivo.

A taxa da área é calculada **só com as tentativas do grupo**: as buscas de líderes e chefe não
entram, para que as fichas mais difíceis não puxem o padrão para baixo.

### D3. O limite

1. **40% de distância do esperado, nos dois sentidos.**
2. 40%, só abaixo.
3. 30%, nos dois sentidos.

**Decisão: opção 1.** A pessoa é sinalizada:
- **abaixo do padrão** se a razão é **menor ou igual a 0,60**;
- **acima do padrão** se a razão é **maior ou igual a 1,40**.

Sinalizar os dois sentidos deixa o alerta neutro: ele mostra um desvio, nos dois sentidos, e não
procura culpados. O limite fica em `parametros.LIMITE_DE_DISPARIDADE` (0,40). As comparações usam
frações exatas, e só o número exibido é arredondado (ADR-0015).

Na base fornecida, o C01 e o C08 (0,44) são sinalizados abaixo do padrão. Ninguém fica acima: o
C03 tem 1,33.

### D4. "Não há dados suficientes"

**Decisão:** em vez do alerta, aparece **"não há dados suficientes"**, com o motivo, quando:
- a pessoa tem **menos de 10 tentativas** no período (`parametros.MINIMO_DE_TENTATIVAS`);
- o grupo tem **menos de 3 pessoas** com tentativas suficientes (`parametros.MINIMO_DE_PESSOAS`);
  nesse caso, ninguém é comparado.

Com dados insuficientes, a **razão não é exibida**: um número na tela parece uma conclusão, e a
regra decidiu que não há base para tirar uma. As tentativas, as encontradas e as esperadas
continuam aparecendo, para que se veja por que faltam dados.

Além disso, uma área com **menos de 10 tentativas no grupo** (`parametros.MINIMO_DE_TENTATIVAS`) não
tem uma taxa confiável. As tentativas de cada pessoa nessa área **ficam fora** das encontradas e das
esperadas, e o alerta informa quantas foram. Assim, uma busca isolada numa área pouco usada não
impede a comparação de todo o grupo. Os mínimos são verificados depois dessa exclusão.

Na base inteira, todos os buscadores passam nos mínimos. Num filtro de um dia, quase ninguém passa,
e o aviso diz exatamente isso, em vez de soltar um alerta com base em duas fichas.

### Casos-limite

| Situação | Tratamento |
|---|---|
| Tentativa sem buscador identificado (RN-019) | Fica fora: não há a quem atribuir |
| Tentativa sem área | Fica fora, contada à parte |
| Área nova na base de verificação | Funciona igual: as áreas vêm da base, e não do código |
| Esperadas igual a zero (nenhuma área com encontradas no grupo) | Razão "não calculável"; ninguém é sinalizado |
| Pessoa sem jornada no cadastro | A comparação não muda (ela não usa horas); só a taxa por hora aparece como "não calculável" |

## O que o alerta mostra

Para cada pessoa sinalizada (e também para as não sinalizadas, numa tabela completa):
- a situação: abaixo do padrão, dentro do padrão, acima do padrão, dados insuficientes ou fora da
  comparação, com o motivo;
- o grupo e o período;
- as tentativas, as encontradas e as esperadas **por área**, com a taxa de cada área;
- a razão e o limite usado;
- os dias disponíveis e as ausências no período, e a produção por hora disponível, como contexto.

O texto do alerta diz que ele **indica um desvio para análise**, e não avalia o desempenho: a base
não registra a dificuldade de cada ficha, que o chefe considera ao distribuí-las.

## Consequências

- **Positivas:**
  - a área, as ausências, a data de início e o volume recebido entram na comparação;
  - a regra cabe numa frase, e a conta pode ser refeita à mão com a tabela do alerta;
  - com poucos dados, o sistema diz que não sabe, em vez de alertar;
  - nenhum valor da base está no código: áreas, pessoas e limites vêm da base ou dos parâmetros.
- **Negativas / riscos:**
  - a dificuldade de cada ficha não está na base. Se o chefe dá as fichas mais difíceis sempre à
    mesma pessoa, ela aparece abaixo do padrão. Por isso o alerta não é um julgamento;
  - a taxa da área inclui a própria pessoa, o que puxa um pouco o padrão na direção dela. Com
    grupos pequenos, o efeito existe, mas é pequeno e deixa o alerta mais conservador;
  - com 10 tentativas, a diferença ainda pode ser acaso. Os mínimos são configuráveis.
- **Como cumprir:**
  1. O cálculo fica em `backend/services/disparidade.py`, sem Flask e sem banco, e usa a mesma base
     tratada e os mesmos filtros de período da ADR-0015.
  2. Os limites e mínimos ficam em `backend/config/parametros.py`.
  3. Testes com casos calculados à mão para cada situação (abaixo, dentro, acima, nos limites exatos
     de 0,60 e 1,40, dados insuficientes, área excluída, fora da comparação) e o resultado da base
     fornecida.

## Referências

- Dicionário de dados: regras 3, 4, 5 e 7.
- Orientações aos participantes: pergunta 3 e o aviso sobre considerar o contexto.
- [ADR-0011](0011-tratamento-no-nivel-do-campo.md) (RN-019 e RN-022) e
  [ADR-0015](0015-definicoes-dos-indicadores.md).
