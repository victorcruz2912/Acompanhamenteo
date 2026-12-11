# ADR-0014: Refinar a escolha do representante, tratar etapas únicas da ficha e aplicar o tratamento por campo ao cadastro

- **Status:** aceita
- **Data:** 2026-12-11
- **Decisores:** candidato(a) responsável pelo protótipo
- **Altera:** a RN-018 da [ADR-0011](0011-tratamento-no-nivel-do-campo.md) e a premissa
  "linhas inválidas nas tabelas de apoio são ignoradas". As demais regras continuam valendo.

## Contexto e problema

A comissão vai executar a solução com uma **segunda base**, de mesma estrutura e valores
diferentes, que pode conter "outras inconsistências". Testes com bases alteradas de propósito
mostraram três situações em que as regras produziam resultado errado:

1. **Representante errado (RN-018).** Entre registros redundantes, a ADR-0011 escolhia o
   primeiro com hora válida, e só no desempate olhava o buscador. Uma cópia às 10:00, com o
   responsável inválido, venceu o REC verdadeiro das 16:09, que foi descartado. O tempo de
   busca da ficha ficaria errado.
2. **Etapas únicas repetidas.** DIS, ENC, COM e PER acontecem uma vez por ficha (fluxo do
   dicionário), mas a RN-018 só procurava repetições de REC e DEV. Uma DIS copiada contaria
   duas vezes na produção do chefe.
3. **Um campo inválido apagava uma linha inteira do cadastro.** Um colaborador com o
   expediente invertido era ignorado por inteiro, e toda a produção dele sumia dos indicadores
   (35 lançamentos ficaram sem crédito no teste). Pelo mesmo motivo, um `ordem_etapa` inválido
   apagaria um tipo de atividade, e todos os lançamentos daquele tipo seriam descartados.

Nenhuma das três situações existe na base fornecida: os resultados dela não mudam.

**Como tornar as regras corretas para qualquer base que siga o dicionário?**

## Fatores de decisão

- **Não perder eventos nem pessoas** por causa de um único valor errado.
- **Coerência:** o princípio da ADR-0011 ("um campo errado não invalida o registro inteiro")
  vale para todos os arquivos, e não só para a produção.
- **Robustez para a base de verificação.**
- **Rastreabilidade:** todo valor desconsiderado gera aviso ou ocorrência.

## Opções consideradas

1. Manter as regras da ADR-0011
2. **Refinar a RN-018 e aplicar o tratamento por campo também ao cadastro**

## Decisão

Escolhemos a **opção 2**, com três mudanças.

### P1. O representante é o registro mais confiável

Entre registros redundantes, a ordem de escolha passa a ser:

1. hora válida;
2. buscador válido (existe, estava presente e já tinha entrado na equipe);
3. responsável válido;
4. só então, o mais cedo (e, por fim, a linha do arquivo).

Ou seja: primeiro o registro **sem defeitos**; o horário só desempata entre registros igualmente bons.

### P2. A RN-018 vale também para as etapas únicas da ficha

DIS, ENC, COM e PER (`parametros.ETAPAS_UNICAS_DA_FICHA`) ocorrem uma vez por ficha. Se aparecerem
mais de uma vez na mesma ficha, em qualquer dia, vale o representante (mesma ordem do P1, com a
data antes da hora), e as demais são descartadas como redundantes.

### P3. Tratamento por campo nas tabelas de apoio

| Arquivo | Campo essencial (sem ele, a linha é ignorada) | Demais campos |
|---|---|---|
| `colaboradores.csv` | `id_colaborador` | Inválidos ficam vazios, com aviso |
| `tipos_atividade.csv` | `codigo` (3 letras) | Inválidos ficam vazios, com aviso |
| `ausencias.csv` | `id_colaborador` e `data` | Inválidos ficam vazios, com aviso |

O **expediente** (`horario_inicio`, `horario_fim`, `inicio_almoco`) é tratado como um conjunto:
se não fecha (ex.: entrada depois da saída), os três ficam vazios. As regras que dependem de um
campo vazio usam um substituto documentado:

| Campo vazio | Comportamento |
|---|---|
| Expediente | Usa o expediente geral da equipe (menor entrada e maior saída conhecidas) |
| `data_inicio` | A verificação "antes de entrar na equipe" não se aplica |
| `funcao` | A pessoa não é reconhecida como líder nem chefe; a RN-017 não se aplica aos registros dela |
| `responsavel` do tipo | A RN-017 não se aplica àquela etapa |

## Prós e contras das opções

### 1. Manter a ADR-0011

- ✅ Nenhum trabalho adicional.
- ❌ Resultados errados em bases com cópias anteriores ao original, etapas únicas repetidas ou
  cadastro com um campo inválido.

### 2. Refinar (escolhida)

- ✅ Um único princípio para todos os arquivos.
- ✅ Nenhuma pessoa ou tipo de atividade some por causa de um campo.
- ❌ O cadastro passa a ter campos opcionais, e as regras precisam tratar o "desconhecido".
  Mitigado pelos substitutos documentados acima e pelos avisos da importação.

## Consequências

- **Positivas:** a solução fica correta nas situações testadas, sem mudar nenhum número da
  base fornecida.
- **Negativas / riscos:** um campo vazio no cadastro torna algumas regras menos precisas para
  aquela pessoa (ex.: expediente geral). O aviso da importação deixa isso visível.
- **Como cumprir:**
  1. Os campos não essenciais do cadastro aceitam vazio no banco; as restrições CHECK valem
     quando o valor existe (ex.: expediente vazio ou coerente).
  2. Cada substituto da tabela acima tem teste.
  3. `docs/regras-de-negocio.md` descreve a RN-018 refinada e a premissa do cadastro.

## Referências

- [ADR-0011](0011-tratamento-no-nivel-do-campo.md): tratamento no nível do campo.
- Dicionário de dados: fluxo (seção 3) e regras 1, 2 e 4.