# ADR-0005: Usar SQLAlchemy para acesso a dados e Alembic para migrations

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisão original:** 2026-12-08, em repositório anterior. Data atualizada a pedido da comissão.
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

A [ADR-0004](0004-banco-de-dados-postgresql.md) definiu o PostgreSQL como banco,
escolhido para que o projeto possa **escalar**. A [ADR-0002](0002-monolito-em-camadas.md)
definiu que **somente os repositories acessam o banco**.

Falta decidir **como o código Python conversa com o PostgreSQL** e **como a estrutura
das tabelas é criada e evolui** ao longo do tempo. Se o projeto vai crescer, as
tabelas vão mudar (novas colunas, novos índices, novas tabelas), e essas mudanças
precisam ser aplicadas da mesma forma em qualquer ambiente.

**Qual ferramenta usar para acessar o banco e para versionar a estrutura das tabelas?**

## Fatores de decisão

- **Clareza:** a estrutura das tabelas deve ficar em um único lugar, legível.
- **Segurança:** proteção contra *SQL injection* sem depender de cuidado manual em cada consulta.
- **Evolução do esquema:** cada mudança nas tabelas deve ser versionada e reaplicável.
- **Independência do Flask:** o acesso a dados deve funcionar fora do servidor web
  (script de carga dos dados fictícios, testes).
- **Maturidade:** ferramenta amplamente usada, bem documentada e mantida.

## Opções consideradas

1. psycopg puro (SQL escrito à mão)
2. **SQLAlchemy 2 (ORM) + Alembic**
3. Flask-SQLAlchemy + Flask-Migrate
4. Peewee (ORM mais simples)

## Decisão

Escolhemos o **SQLAlchemy 2**, com o driver **psycopg** para o PostgreSQL, e o
**Alembic** para as migrations.

- O **SQLAlchemy** representa cada tabela como uma classe Python em `backend/models/`.
  As consultas são montadas em Python e convertidas em SQL com parâmetros seguros,
  o que protege contra *SQL injection* por padrão.
- O **Alembic**, criado pelos mesmos autores do SQLAlchemy, registra cada mudança nas
  tabelas como um arquivo numerado em `database/migrations/`. É um "histórico do Git"
  do banco: qualquer ambiente chega à mesma estrutura aplicando as migrations em ordem.

Optamos pelo SQLAlchemy "puro" em vez do Flask-SQLAlchemy para que os repositories
**não dependam do Flask**: o script de carga e os testes usam o banco sem subir o servidor web.

## Prós e contras das opções

### 1. psycopg puro

- ✅ Controle total do SQL; nenhuma camada intermediária.
- ❌ Muito código repetitivo para abrir conexão, montar consultas e converter resultados.
- ❌ A estrutura das tabelas fica espalhada pelas consultas e por scripts SQL soltos.
- ❌ A proteção contra *SQL injection* depende de lembrar de usar parâmetros em toda consulta.
- ❌ Sem ferramenta própria de migrations.

### 2. SQLAlchemy 2 + Alembic (escolhida)

- ✅ Tabelas descritas em classes Python, em um único lugar (`models/`).
- ✅ Consultas parametrizadas por padrão (proteção contra *SQL injection*).
- ✅ Migrations versionadas com o Alembic, da mesma família de ferramentas.
- ✅ Independente do framework web.
- ✅ Padrão de mercado em Python, muito documentado.
- ❌ Curva de aprendizado: é preciso entender sessão, modelos e migrations.
- ❌ Uma camada a mais entre o código e o banco (o SQL gerado deve ser conferido em consultas importantes).

### 3. Flask-SQLAlchemy + Flask-Migrate

- ✅ Configuração mais rápida dentro de uma aplicação Flask.
- ❌ Amarra o acesso a dados ao Flask: scripts e testes precisam do contexto da aplicação.
- ❌ Esconde parte do funcionamento do SQLAlchemy, o que dificulta explicar o que acontece por baixo.

### 4. Peewee

- ✅ Mais simples e enxuto que o SQLAlchemy.
- ❌ Comunidade e ecossistema menores; migrations menos maduras.
- ❌ Menos adequado a um projeto pensado para escalar.

## Consequências

- **Positivas:** a estrutura do banco fica legível e versionada; as consultas são seguras
  por padrão; repositories e testes funcionam sem o servidor web.
- **Negativas / riscos:** é preciso aprender os conceitos de sessão e de migrations; migrations
  geradas automaticamente podem conter erros se não forem revisadas.
- **Como cumprir:**
  1. **Modelos** (classes que representam tabelas) ficam **só** em `backend/models/`.
  2. **Sessões e consultas** ficam **só** em `backend/repositories/`. Services e controllers
     nunca importam o SQLAlchemy diretamente.
  3. **Nenhuma tabela é criada ou alterada à mão.** Toda mudança vira uma migration em
     `database/migrations/`, revisada antes de ser aplicada.
  4. Migrations geradas automaticamente pelo Alembic (`--autogenerate`) são **sempre lidas
     e conferidas** antes de entrar no repositório.
  5. **Índices** (exigidos pela ADR-0004) são declarados nos modelos e criados pelas migrations.
  6. A conexão usa a variável `DATABASE_URL`, lida em `backend/config/`.

## Referências

- [ADR-0002](0002-monolito-em-camadas.md): só os repositories acessam o banco.
- [ADR-0004](0004-banco-de-dados-postgresql.md): PostgreSQL e índices.
- SQLAlchemy: <https://docs.sqlalchemy.org/>
- Alembic: <https://alembic.sqlalchemy.org/>
- psycopg: <https://www.psycopg.org/>
