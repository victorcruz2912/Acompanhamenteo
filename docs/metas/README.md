# Metas: histórico da construção do projeto

As **ADRs** (`docs/adr/`) explicam **por que** cada decisão foi tomada.
As **Metas** contam **o que foi feito, em que ordem e com qual resultado**.
São o diário de bordo do projeto: quem chegar depois lê as Metas em sequência
e entende como o sistema chegou ao estado atual.

| | ADR | Meta |
|---|---|---|
| Responde | Por que escolhemos isto? | O que fizemos nesta etapa? |
| Escopo | Uma decisão | Uma etapa de trabalho (pode envolver várias decisões) |
| Muda depois? | Não; é substituída por outra ADR | Não; uma etapa concluída é um registro histórico |

## Regras

1. Uma Meta corresponde a **uma etapa com objetivo claro** (ex.: "base técnica funcionando").
2. Arquivos numerados em sequência: `Meta01.md`, `Meta02.md`...
3. Uma Meta é escrita **ao concluir** a etapa, enquanto os detalhes estão frescos.
4. A Meta **cita** as ADRs e as regras de negócio (`RN-xxx`), mas não as repete.
5. Problemas encontrados e como foram resolvidos são registrados: eles são parte do histórico.
6. Novas Metas partem do [modelo](#modelo).

## Índice

A partir da Meta 03, cada Meta é desenvolvida na sua branch e integrada à `main`
por Pull Request ([ADR-0013](../adr/0013-estrategia-de-branches.md)). As Metas 01 e 02
foram concluídas antes da adoção das branches: o resultado delas está no commit
inicial do repositório, marcado pela tag `meta-02`.

| Meta | Objetivo | Branch | Data alvo | Status |
|---|---|---|---|---|
| [01](Meta01.md) | Definir arquitetura, tecnologias e forma de documentação | commit inicial (tag `meta-02`) | 09/12 | concluída |
| [02](Meta02.md) | Base técnica funcionando (configuração, banco, aplicação, testes, CI) | commit inicial (tag `meta-02`) | 09/12 | concluída |
| [03](Meta03.md) | Modelo de dados e importação com tratamento dos dados | `meta/03-importacao` | 11/12 | concluída |
| [04](Meta04.md) | Indicadores (perguntas 1, 2, 4, 5, 6, 7 e 8; tempo de busca) | `meta/04-indicadores` | 14/12 | concluída |
| [05](Meta05.md) | Alertas de disparidade (pergunta 3) | `meta/05-alertas` | 15/12 | concluída |
| [06](Meta06.md) | Controle de acesso e privacidade | `meta/06-acesso` | 16/12 | concluída |
| [07](Meta07.md) | Telas de acompanhamento, relatórios, filtros e acessibilidade; percurso e alertas de fichas; bases, qualidade dos dados e base de teste | `meta/07-interface` | 16 e 17/12 | concluída |
| [08](Meta08.md) | Entrega: registros pela tela e planilha online, bases alteradas, README, limitações e declaração de IA | `meta/08-entrega` | 18/12 | concluída |
| [09](Meta09.md) | Relatório baixado em PDF e impressão numa nova aba | `meta/09-relatorio-pdf` | 18/12 | concluída |

As datas alvo das Metas 04 a 06 foram revistas em 14/12/2026: o fim de semana não foi usado
para o desenvolvimento.

**Prazo final:** 18/12/2026, às 14h. Nenhum merge na `main` depois disso.

## Modelo

```markdown
# Meta NN: título curto

- **Período:** DD/MM a DD/MM/AAAA
- **Status:** concluída | em andamento

## Objetivo
O que esta etapa precisava entregar, em 1 ou 2 frases.

## O que foi feito
- Item, com link para o arquivo ou ADR correspondente.

## Problemas encontrados e soluções
- Problema → como foi resolvido.

## Como verificar
Comandos ou passos para conferir que a etapa está concluída.

## Próximos passos
O que fica para a próxima Meta.
```