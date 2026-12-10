# ADR-0006: Usar Pydantic para validar e normalizar os dados de entrada

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisão original:** 2026-12-08, em repositório anterior. Data atualizada a pedido da comissão.
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

Os dados de produtividade chegam por **importação** (um CSV fictício fornecido pela
comissão) e passam por um processo de **ETL**: extrair, transformar e carregar no banco.
O desafio avisa que esses dados contêm **falhas propositais**, como campos ausentes,
duplicados, formatos inconsistentes e valores inválidos. Ele também exige que a
ferramenta **trate esses problemas e explique o motivo** de cada tratamento.

O [Flask](0003-framework-web-flask.md) não valida dados de entrada sozinho.
**Como verificar e normalizar cada registro que entra, registrando de forma clara
o que estava errado e por quê?**

## Fatores de decisão

- **Mensagens de erro por campo:** saber exatamente qual campo falhou e por quê.
- **Conversão de tipos:** transformar texto do CSV em data e número de forma confiável.
- **Normalização:** corrigir variações conhecidas (espaços, maiúsculas, formato de data).
- **Clareza:** a definição de "registro válido" deve ficar em um único lugar, legível.
- **Independência:** funcionar fora do Flask (no ETL e nos testes).

## Opções consideradas

1. Validação manual (sequências de `if` no código)
2. **Pydantic**
3. Marshmallow
4. WTForms
5. Pandera (validação de tabelas inteiras com pandas)

## Decisão

Escolhemos o **Pydantic** (versão 2).

Com ele, o formato de um registro válido é descrito em **uma classe** em
`backend/validators/`. Cada linha do CSV passa por essa classe, que **converte** os
tipos, **aplica as normalizações** que definimos e, quando algo está errado, devolve a
**lista de erros por campo**. Essa lista é a base para explicar o motivo de cada rejeição.

### Papel do Pydantic no ETL

O Pydantic cobre a validação **registro por registro**. As demais etapas ficam em outras camadas:

| Etapa do ETL | Onde fica | Ferramenta |
|---|---|---|
| Extrair (ler o CSV) | `services/` (importação) | módulo `csv` do Python |
| **Normalizar e validar cada registro** | `validators/` | **Pydantic** |
| Regras entre registros (ex.: duplicados) | `services/` (qualidade) | Python |
| Carregar no banco | `repositories/` | SQLAlchemy ([ADR-0005](0005-acesso-a-dados-sqlalchemy-alembic.md)) |
| Guardar os rejeitados com o motivo | `repositories/` | SQLAlchemy |

> **Duplicados não são responsabilidade do Pydantic:** para saber se um registro se repete,
> é preciso compará-lo com os outros, e o Pydantic olha uma linha por vez.

## Prós e contras das opções

### 1. Validação manual

- ✅ Nenhuma dependência extra.
- ❌ Muitos `if` espalhados; fácil esquecer um caso.
- ❌ Mensagens de erro inconsistentes; sem conversão de tipos pronta.

### 2. Pydantic (escolhida)

- ✅ O registro válido fica descrito em uma classe legível.
- ✅ Converte tipos automaticamente (texto em número e em data).
- ✅ Normalizações e regras próprias por campo (*validators*).
- ✅ Devolve **todos** os erros de um registro de uma vez, com o campo de cada um.
- ✅ Independente do Flask; muito usado e mantido.
- ❌ As mensagens padrão vêm em inglês e em linguagem técnica. É preciso traduzi-las
  para os chefes do núcleo (regra abaixo).
- ❌ Por padrão, só entende datas no formato `AAAA-MM-DD`. O formato brasileiro exige uma regra nossa.

### 3. Marshmallow

- ✅ Maduro, com recursos parecidos de validação e conversão.
- ❌ Mais verboso, e as classes não usam as anotações de tipo do Python.
- ❌ Comunidade em crescimento menor que a do Pydantic.

### 4. WTForms

- ✅ Ótimo para formulários HTML.
- ❌ Feito para formulários, não para importar arquivos, que é o nosso caso principal.

### 5. Pandera

- ✅ Valida tabelas inteiras de uma vez, com pandas.
- ❌ Exige pandas no ETL apenas para validar; as mensagens por registro são menos diretas.
- ❌ Para o volume de importação (dezenas a milhares de linhas), validar linha a linha é suficiente e mais simples de explicar.

## Consequências

- **Positivas:** a definição de "registro válido" fica em um único lugar; cada rejeição
  vem com campo e motivo; as regras de validação podem ser testadas isoladamente.
- **Negativas / riscos:** passam a existir **duas classes** que descrevem um registro
  (veja abaixo), que precisam ser mantidas coerentes; as mensagens precisam de tradução.
- **Como cumprir:**
  1. Os *schemas* do Pydantic ficam **só** em `backend/validators/`.
  2. Normalizações (remover espaços, padronizar maiúsculas e acentos, converter data
     `DD/MM/AAAA`) são feitas **antes** da validação, em *validators* de campo do Pydantic.
  3. Nenhum registro inválido é descartado em silêncio: ele é guardado com **o campo
     e o motivo**, em português claro.
  4. **O que fazer com cada tipo de erro** (rejeitar, corrigir ou mandar para revisão)
     é **regra de negócio**, definida na [ADR-0009](0009-politica-de-tratamento-dos-dados.md). O Pydantic é a ferramenta que aplica
     essas regras, não quem as decide.

### Por que duas classes para "registro"?

| Classe | Pasta | Descreve | Muda quando... |
|---|---|---|---|
| Modelo SQLAlchemy | `models/` | Como o registro é **guardado** (tabela, colunas, índices) | o banco evolui |
| Schema Pydantic | `validators/` | Como o registro deve **chegar** para ser aceito | as regras de entrada mudam |

Elas se parecem, mas têm responsabilidades diferentes e mudam por motivos diferentes.
Unificá-las misturaria a validação da entrada com a estrutura do banco.

## Referências

- [ADR-0003](0003-framework-web-flask.md): o Flask não valida a entrada sozinho.
- [ADR-0005](0005-acesso-a-dados-sqlalchemy-alembic.md): SQLAlchemy para carregar os dados.
- Pydantic: <https://docs.pydantic.dev/>
- Documento do desafio, página 4 (tratar ausentes e duplicados; explicar o motivo).
