# ADR-0007: Executar o PostgreSQL instalado diretamente, sem Docker

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisão original:** 2026-12-09, em repositório anterior. Data atualizada a pedido da comissão.
- **Decisores:** candidato(a) responsável pelo protótipo
- **Substitui:** a forma de execução (Docker Compose) definida na [ADR-0004](0004-banco-de-dados-postgresql.md).
  A escolha do **PostgreSQL** como banco **continua valendo**.

## Contexto e problema

A [ADR-0004](0004-banco-de-dados-postgresql.md) escolheu o PostgreSQL, por escalabilidade,
e definiu que ele rodaria com **Docker Compose**, para garantir o mesmo ambiente em
qualquer máquina.

O desenvolvimento passou para **outro computador, no qual o Docker não pode ser usado**.
A análise que levou ao PostgreSQL continua válida; o que mudou foi o **contexto de
execução**. É preciso outra forma de ter um PostgreSQL rodando, sem Docker, e sem
perder a reprodutibilidade que o Docker oferecia.

**Como executar o PostgreSQL no novo ambiente, mantendo o projeto fácil de configurar
por outras pessoas?**

## Fatores de decisão

- **Viabilidade no novo computador:** sem Docker; há permissão para instalar programas.
- **Manter o PostgreSQL** (decisão da ADR-0004, por escalabilidade).
- **Reprodutibilidade:** todos devem usar a mesma versão e a mesma configuração.
- **Simplicidade:** o mínimo de passos manuais para quem for rodar o projeto.
- **Independência de serviços externos:** a avaliação não pode depender de internet ou de terceiros.

## Opções consideradas

1. **PostgreSQL instalado com o instalador oficial para Windows**
2. PostgreSQL portátil (binários em `.zip`, sem instalador)
3. PostgreSQL gerenciado na nuvem (ex.: Neon, Supabase)
4. Voltar ao SQLite

## Decisão

Escolhemos a **opção 1: instalar o PostgreSQL com o instalador oficial**, na
**versão 17**.

O instalador é o caminho mais simples e mais comum: instala o servidor como um serviço
do Windows, que inicia junto com o computador, e já inclui o **pgAdmin** (ferramenta
visual) e o **psql** (linha de comando). Como há permissão para instalar programas, a
vantagem das alternativas sem instalação não se aplica.

A perda de reprodutibilidade que o Docker evitava é compensada por **regras explícitas**:
versão fixada, um **script SQL versionado** que cria o banco e o usuário da aplicação,
e um passo a passo no README.

### Por que a versão 17

A versão 17 **já estava instalada** no computador de desenvolvimento. Ela foi lançada
em 2024 e, pela política da comunidade (suporte por cinco anos a partir do lançamento),
recebe correções até 2029, muito além da vida útil do protótipo. É madura e tem
compatibilidade consolidada com as bibliotecas que usamos (psycopg, SQLAlchemy, Alembic).

As versões mais novas, 18 (2025) e 19 (lançada em 19/11/2026), trazem recursos que
o projeto não usa. Instalar outra versão só acrescentaria trabalho, sem benefício.
Uma atualização futura é simples, porque o código não depende de recursos específicos
de versão (todo acesso passa pelo SQLAlchemy, conforme a ADR-0005).

## Prós e contras das opções

### 1. Instalador oficial (escolhida)

- ✅ Instalação guiada, sem comandos; o servidor inicia sozinho com o Windows.
- ✅ Inclui pgAdmin e psql, úteis para conferir as tabelas e os dados.
- ✅ É a forma mais comum de usar PostgreSQL em Windows, fácil de documentar.
- ❌ Exige permissão de administrador (disponível neste computador).
- ❌ Cada máquina instala por conta própria: versão e configuração podem divergir
  (mitigado pelas regras abaixo).
- ❌ O serviço fica instalado no computador mesmo quando o projeto não está em uso.

### 2. PostgreSQL portátil

- ✅ Não precisa de administrador nem deixa serviço instalado.
- ❌ O servidor precisa ser criado (`initdb`) e ligado (`pg_ctl start`) manualmente,
  o que significa mais passos e mais chance de erro para quem for rodar.
- ❌ Sua vantagem principal (dispensar administrador) não se aplica aqui.

### 3. PostgreSQL na nuvem

- ✅ Nada para instalar; o mesmo banco para todos.
- ❌ Depende de internet e de um serviço de terceiros estar disponível no dia da avaliação.
- ❌ As regras de uso de internet do desafio ainda não foram divulgadas.

### 4. Voltar ao SQLite

- ✅ Nenhuma instalação.
- ❌ Desfaz a decisão da ADR-0004 sem que o motivo dela (escalabilidade) tenha mudado.
  O problema é de execução, não de escolha de banco.

## Consequências

- **Positivas:** o desenvolvimento continua com PostgreSQL; a instalação é guiada;
  o histórico de decisões mostra por que o Docker deixou de ser usado.
- **Negativas / riscos:** a reprodutibilidade passa a depender de seguir o README;
  quem for rodar o projeto precisa instalar o PostgreSQL antes.
- **Como cumprir:**
  1. **Versão fixada:** PostgreSQL **17** (com a versão menor mais recente, 17.x).
     O README informa a versão e como conferi-la (`SELECT version();`).
  2. **Script de criação versionado:** `database/criar_banco.sql` cria o banco e um
     **usuário próprio da aplicação**, com permissão apenas sobre esse banco. A aplicação
     **nunca** usa o superusuário `postgres`, que tem poder sobre o servidor inteiro.
  3. **Tabelas só por migrations** (ADR-0005): o script acima cria apenas o banco e o
     usuário; as tabelas são criadas pelo Alembic.
  4. **Credenciais no `.env`** (ADR-0004): usuário, senha e nome do banco nunca no código.
  5. **README com passo a passo:** instalar o PostgreSQL 17, executar o script de criação,
     configurar o `.env`, aplicar as migrations.
  6. As regras da ADR-0004 sobre `docker-compose.yml` deixam de valer. As demais
     (`DATABASE_URL`, repositories, migrations, índices) continuam.

## Referências

- [ADR-0004](0004-banco-de-dados-postgresql.md): escolha do PostgreSQL.
- [ADR-0005](0005-acesso-a-dados-sqlalchemy-alembic.md): migrations com Alembic.
- PostgreSQL, downloads para Windows: <https://www.postgresql.org/download/windows/>
- PostgreSQL, política de versões: <https://www.postgresql.org/support/versioning/>
- Anúncio do PostgreSQL 19 (19/11/2026): <https://www.postgresql.org/about/news/postgresql-19-released-3449/>
