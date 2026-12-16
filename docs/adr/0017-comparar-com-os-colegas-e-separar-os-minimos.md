# ADR-0017: Comparar cada pessoa só com os colegas e separar os mínimos da pessoa e da área

- **Status:** aceita. Substitui em parte a [ADR-0016](0016-regra-de-disparidade.md): a taxa da área
  (D1) e os mínimos de tentativas (D4). O restante da ADR-0016 continua valendo.
- **Data:** 2026-12-16
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

Na ADR-0016, a taxa de cada área é calculada com **todos** os buscadores, inclusive a própria pessoa
que está sendo comparada. A própria ADR registrou o risco: a pessoa puxa o padrão na direção dela.

Na base fornecida, o efeito muda o resultado. O C03 tem 24 das 192 tentativas do grupo e encontrou
19 processos, muito acima dos colegas. Com ele dentro da taxa, a razão é **1,33** (dentro do limite).
Sem ele, é **1,48**, acima do limite de 1,40. O desvio ficava escondido pela própria pessoa.

A ADR-0016 também usava **um único mínimo** (`MINIMO_DE_TENTATIVAS`) para duas coisas diferentes: as
tentativas da pessoa e as tentativas numa área. São perguntas diferentes ("a pessoa buscou o
bastante?" e "a taxa da área é confiável?"), que podem precisar de valores diferentes.

**Com quem cada pessoa deve ser comparada, e como configurar os dois mínimos separadamente?**

## Fatores de decisão

- **Comparar com um padrão que a pessoa não influencia:** quem se destaca não pode esconder o
  próprio desvio.
- **Explicável em uma frase** e conferível à mão.
- **Parâmetros com um significado só:** cada valor em `parametros.py` responde a uma pergunta.

## Opções consideradas

1. Manter a taxa com todo o grupo (ADR-0016).
2. **Calcular, para cada pessoa, a taxa dos colegas: os totais da área menos as tentativas e as
   encontradas dela.**

E, para os mínimos:

1. Manter um mínimo para as duas coisas.
2. **Separar em `MINIMO_DE_TENTATIVAS_DA_PESSOA` e `MINIMO_DE_TENTATIVAS_DA_AREA`.**

## Decisão

Escolhemos **a taxa dos colegas** e **os dois mínimos separados**.

### A taxa dos colegas

Para cada pessoa e cada área em que ela buscou:

- **taxa dos colegas** = (encontradas da área − encontradas da pessoa) ÷ (tentativas da área −
  tentativas da pessoa);
- **esperadas** = soma, área por área, de tentativas da pessoa × taxa dos colegas;
- **razão** = encontradas ÷ esperadas, com o mesmo limite de 40% nos dois sentidos (ADR-0016, D3).

Exemplo da base fornecida (C03): Área 1 com 18 tentativas e 16 encontradas; Área 2 com 6 tentativas e
3 encontradas. Colegas: Área 1 = 25 ÷ 39; Área 2 = 28 ÷ 129. Esperadas = 18 × 25/39 + 6 × 28/129 =
12,8. Razão = 19 ÷ 12,8 = **1,48**: acima do padrão.

A taxa da área com todos os buscadores continua aparecendo no resultado, só como informação.

### Os dois mínimos

| Parâmetro | Pergunta que responde | Valor |
|---|---|---|
| `MINIMO_DE_TENTATIVAS_DA_PESSOA` | A pessoa tem tentativas suficientes, nas áreas consideradas, para ser comparada? | 10 |
| `MINIMO_DE_TENTATIVAS_DA_AREA` | Os **colegas** têm tentativas suficientes na área para que a taxa deles valha? | 10 |

Os valores continuam os da ADR-0016; agora podem ser ajustados um sem o outro. O mínimo da área vale
para as tentativas dos **colegas**, porque é com elas que a taxa de comparação é calculada. As
tentativas da pessoa numa área sem taxa ficam fora da conta e são informadas, como antes. O
`MINIMO_DE_PESSOAS` (3) não muda.

## Prós e contras das opções

### Taxa com todo o grupo (ADR-0016)

- ✅ Uma taxa só por área, igual para todos.
- ❌ A pessoa influencia o padrão com que é comparada. Quanto mais tentativas ela tem, mais o padrão
  vai na direção dela, e o desvio diminui. Na base, isso escondia o desvio do C03.

### Taxa dos colegas

- ✅ Ninguém influencia o próprio padrão: a comparação é com o que os outros fizeram nas mesmas áreas.
- ✅ Continua explicável: "os colegas encontraram X de Y nesta área".
- ❌ Cada pessoa tem a sua taxa de comparação, e a tabela fica um pouco maior (mostra as taxas dos
  colegas por pessoa e por área).
- ❌ Com grupos muito pequenos, sobram poucos colegas. O mínimo da área protege esse caso.

## Consequências

- **Positivas:**
  - o padrão de comparação não depende da própria pessoa;
  - cada parâmetro tem um significado só.
- **Mudança no resultado da base fornecida (período inteiro):**
  - **C03 passa a ser sinalizado acima do padrão** (1,33 → 1,48);
  - C01 (0,44 → 0,42) e C08 (0,44 → 0,41) continuam abaixo;
  - o C06 chega perto do limite (1,22 → 1,38), mas continua dentro.
- **Negativas / riscos:**
  - a dificuldade de cada ficha continua fora da base (ADR-0016): o alerta continua sendo um desvio
    para análise, e não um julgamento.
- **Como cumprir:**
  1. `backend/services/disparidade.py` calcula a taxa dos colegas para cada pessoa e área.
  2. `backend/config/parametros.py`: `MINIMO_DE_TENTATIVAS` é trocado por
     `MINIMO_DE_TENTATIVAS_DA_PESSOA` e `MINIMO_DE_TENTATIVAS_DA_AREA`.
  3. Testes: um caso mostra que a pessoa não entra na taxa com que é comparada; outro mostra que os
     dois mínimos são independentes; os valores da base fornecida são conferidos por um cálculo
     independente.

## Referências

- [ADR-0016](0016-regra-de-disparidade.md): regra de disparidade, substituída em parte.
- [ADR-0015](0015-definicoes-dos-indicadores.md): frações exatas e arredondamento só no final.
