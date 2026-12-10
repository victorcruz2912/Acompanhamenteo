# Meta 01: definir arquitetura, tecnologias e forma de documentação

- **Período:** 07/12 a 09/12/2026
- **Status:** concluída

## Objetivo

Antes de escrever código, decidir e documentar **como** o projeto será construído:
a organização do código, as tecnologias e a forma de registrar as decisões, de modo
que cada escolha possa ser explicada e defendida.

## O que foi feito

- Leitura e análise do documento do desafio (escopo, entregas, critérios de avaliação).
- Definição do formato de documentação das decisões: [ADR-0001](../adr/0001-registrar-decisoes-com-adr.md) (MADR).
- Definição da arquitetura: [ADR-0002](../adr/0002-monolito-em-camadas.md) (monólito em camadas por tipo técnico).
- Criação da estrutura de pastas prevista na ADR-0002.
- Escolha das tecnologias:
  - [ADR-0003](../adr/0003-framework-web-flask.md): Flask
  - [ADR-0004](../adr/0004-banco-de-dados-postgresql.md): PostgreSQL
  - [ADR-0005](../adr/0005-acesso-a-dados-sqlalchemy-alembic.md): SQLAlchemy e Alembic
  - [ADR-0006](../adr/0006-validacao-de-entrada-pydantic.md): Pydantic
  - [ADR-0007](../adr/0007-postgresql-instalado-sem-docker.md): PostgreSQL 17 instalado, sem Docker
  - [ADR-0008](../adr/0008-testes-com-pytest.md): pytest
- Criação das Metas (este registro) para o histórico da construção.

## Problemas encontrados e soluções

- **Escolha do banco revista várias vezes.** A análise começou com SQLite (simplicidade, uso
  inicial pequeno) e terminou em PostgreSQL, com a escalabilidade do projeto como fator
  principal. O SQLite ficou registrado como alternativa considerada na ADR-0004.
- **Docker indisponível no novo computador de desenvolvimento.** A execução com Docker Compose
  (ADR-0004) foi substituída pela instalação direta do PostgreSQL (ADR-0007), sem alterar a
  escolha do banco. A substituição foi registrada em nova ADR, preservando o histórico.
- **Versão do PostgreSQL.** A versão 17 já estava instalada; foi mantida em vez de instalar a 18 ou a 19 (ADR-0007).

## Como verificar

- `docs/adr/README.md` lista as ADRs 0001 a 0008, todas com status "aceita".
- A estrutura de pastas corresponde à descrita na ADR-0002.

## Próximos passos

- **Meta 02:** base técnica funcionando: dependências, configuração, conexão com o
  PostgreSQL, aplicação Flask e primeiro teste automatizado.
- ADRs de regras de negócio (0009 a 0011), quando os dados fictícios forem recebidos.
