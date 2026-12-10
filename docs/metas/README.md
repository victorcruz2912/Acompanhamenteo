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

| Meta | Objetivo | Período |
|---|---|---|
| [01](Meta01.md) | Definir arquitetura, tecnologias e forma de documentação | 07/12 a 09/12/2026 |
| [02](Meta02.md) | Base técnica funcionando (configuração, banco, aplicação, testes, CI) | 09/12/2026 |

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
