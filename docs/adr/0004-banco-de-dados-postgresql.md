# ADR-0004: Usar PostgreSQL como banco de dados

- **Status:** aceita. A forma de execução (Docker Compose) foi **substituída pela
  [ADR-0007](0007-postgresql-instalado-sem-docker.md)**; a escolha do PostgreSQL continua valendo.
- **Data:** 2026-12-10
- **Decisão original:** 2026-12-08, em repositório anterior. Data atualizada a pedido da comissão.
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

A ferramenta acompanha a produtividade de **um núcleo**. Hoje, seus usuários são os
**chefes desse núcleo**, que consultam a produção e geram relatórios. No protótipo,
a base tem **50 a 100 registros fictícios** (documento do desafio, p. 4).

Embora o uso inicial seja pequeno, decidimos que o projeto **deve ser pensado para
escalar**, tratando a escalabilidade como **requisito não funcional**. A ferramenta precisa estar preparada para crescer além do cenário inicial,
por exemplo com mais usuários, mais áreas atendidas ou lançamento de dados pela própria
equipe, sem precisar trocar a base tecnológica no meio do caminho.

**Qual banco de dados atende ao uso atual e ao requisito de escalabilidade, mantendo
o projeto fácil de rodar na avaliação?**

## Fatores de decisão

- **Escalabilidade:** suportar mais usuários, gravações simultâneas
  e novas áreas sem trocar de banco.
- **Segurança e privacidade:** controlar no próprio banco quem acessa os dados de produtividade.
- **Integridade:** tipos rígidos e restrições que rejeitam dados inválidos.
- **Facilidade de execução:** a avaliação deve rodar o projeto com poucos passos.
- **Proximidade com produção:** o protótipo deve usar a mesma tecnologia de um ambiente real.

## Opções consideradas

1. SQLite
2. **PostgreSQL, executado com Docker Compose**
3. PostgreSQL instalado diretamente na máquina
4. Apenas arquivos CSV em memória (pandas), sem banco de dados

## Decisão

Escolhemos o **PostgreSQL**, executado com **Docker Compose** no desenvolvimento e na avaliação.

O PostgreSQL atende ao requisito de escalabilidade: suporta muitas gravações simultâneas,
funciona como servidor acessado pela rede, tem usuários e permissões no próprio banco
e ferramentas maduras de backup e replicação. Usá-lo desde o protótipo evita uma
migração futura e deixa o protótipo com a mesma tecnologia de um ambiente real.

O principal custo do PostgreSQL, a instalação de um servidor, é reduzido pelo
**Docker Compose**: um arquivo `docker-compose.yml` descreve o banco, e a comissão o
sobe com um único comando (`docker compose up`), sem instalar nem configurar o
PostgreSQL manualmente.

## Prós e contras das opções

### 1. SQLite

- ✅ Zero instalação: o banco é um arquivo, e o SQLite já vem com o Python.
- ✅ Adequado ao uso **inicial**: poucos usuários, predominância de leitura. O volume
  também não seria problema, pois ele lida com milhões de registros desde que haja índices.
- ❌ **Não atende ao requisito de escalabilidade:** uma gravação por vez, sem acesso
  pela rede como servidor, sem usuários e permissões no banco.
- ❌ Atender a mais usuários ou áreas exigiria migrar de banco depois.

### 2. PostgreSQL com Docker Compose (escolhida)

- ✅ Atende ao requisito de escalabilidade: gravações simultâneas, acesso como servidor, várias áreas.
- ✅ Usuários, papéis (`GRANT`) e segurança por linha, que reforçam a privacidade dos dados.
- ✅ Tipos rígidos (`DATE`, `NUMERIC`) e restrições que rejeitam dados inválidos no próprio banco.
- ✅ Docker Compose torna a execução reproduzível: o mesmo banco, na mesma versão, em qualquer máquina.
- ❌ Exige ter o **Docker** instalado na máquina que roda o projeto.
- ❌ Mais peças em funcionamento (um container de banco) do que um simples arquivo.
- ❌ Para o uso inicial, parte dos recursos ainda não será necessária. Aceito como
  investimento no crescimento planejado.

### 3. PostgreSQL instalado diretamente

- ✅ Não depende do Docker.
- ❌ Cada máquina precisa instalar e configurar o servidor manualmente, com risco de
  versões e configurações diferentes ("na minha máquina funciona").
- ❌ Aumenta o risco de o projeto não rodar na avaliação.

### 4. CSV em memória (pandas)

- ✅ O mais simples de todos.
- ❌ Sem integridade, sem SQL e sem nenhum caminho para escalar.

## Consequências

- **Positivas:** o projeto nasce preparado para crescer; não haverá migração de banco no
  futuro; a privacidade pode ser reforçada no próprio banco; o protótipo usa a mesma
  tecnologia de produção.
- **Negativas / riscos:** a máquina da avaliação precisa ter Docker; o ambiente tem mais
  peças para subir; se o container do banco não estiver rodando, a aplicação não funciona
  (o README deve deixar isso claro).
- **Como cumprir:**
  1. O banco é descrito em `docker-compose.yml`, na raiz do projeto, com a **versão do
     PostgreSQL fixada** (nunca `latest`), para que todos usem exatamente a mesma.
  2. Usuário, senha e nome do banco vêm de variáveis de ambiente (`.env`), **nunca escritos
     no código**. O repositório tem apenas o `.env.example`, sem senhas reais.
  3. A aplicação se conecta pela variável `DATABASE_URL`, lida em `backend/config/`.
  4. Todo acesso ao banco passa pelos repositories (ADR-0002) e pela camada de acesso a
     dados definida na ADR-0005.
  5. O esquema do banco é criado por **migrations** (`database/migrations/`), nunca à mão.
  6. As colunas usadas em filtros (no mínimo `data` e `tipo_atividade`) recebem **índice**.
     É o índice que garante consultas rápidas conforme a base cresce, em qualquer banco.
  7. O README traz um passo a passo de execução e uma alternativa documentada para quem
     tiver o PostgreSQL instalado sem Docker.

## Referências

- [ADR-0002](0002-monolito-em-camadas.md): só os repositories acessam o banco.
- Documentação do PostgreSQL: <https://www.postgresql.org/docs/>
- Documentação do Docker Compose: <https://docs.docker.com/compose/>
- Documento do desafio, página 4 (dados fictícios, proibição de uso em produção).
