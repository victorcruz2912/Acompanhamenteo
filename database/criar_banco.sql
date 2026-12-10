-- =====================================================================
-- criar_banco.sql: prepara o PostgreSQL para o projeto (ADR-0007).
--
-- Cria:
--   1. o usuário da aplicação (produtividade_app), SEM poderes de administrador;
--   2. o banco principal (produtividade);
--   3. o banco de testes (produtividade_teste), usado só pelo pytest (ADR-0008).
--
-- NÃO cria tabelas: elas são criadas pelas migrations do Alembic (ADR-0005).
--
-- A senha NÃO fica escrita aqui. Ela é passada na linha de comando,
-- pela variável "senha_app", para que nenhuma senha vá para o repositório.
--
-- Como executar (como administrador "postgres", no PowerShell, na raiz do projeto):
--   psql -U postgres -v senha_app="ESCOLHA_UMA_SENHA" -f database/criar_banco.sql
--
-- Pode ser executado mais de uma vez: o que já existe não é recriado.
-- Usa recursos do psql (\set, \gexec), então deve ser executado pelo psql.
-- =====================================================================

-- Para na primeira falha, em vez de seguir executando o restante.
\set ON_ERROR_STOP on

-- 1. Usuário da aplicação (princípio do menor privilégio):
--    pode fazer login, mas não é superusuário, não cria bancos nem outros usuários.
SELECT format(
    'CREATE ROLE produtividade_app LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE',
    :'senha_app'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'produtividade_app')
\gexec

-- 2. Banco principal, pertencente ao usuário da aplicação.
--    TEMPLATE template0 + UTF8: garante acentuação correta mesmo quando o servidor
--    foi instalado no Windows com outra codificação padrão.
--    Como dono, ele pode criar as tabelas (via migrations) dentro deste banco, e só nele.
SELECT 'CREATE DATABASE produtividade OWNER produtividade_app TEMPLATE template0 ENCODING ''UTF8'''
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'produtividade')
\gexec

-- 3. Banco de testes, separado do principal: os testes nunca tocam os dados reais.
SELECT 'CREATE DATABASE produtividade_teste OWNER produtividade_app TEMPLATE template0 ENCODING ''UTF8'''
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'produtividade_teste')
\gexec

-- 4. Por padrão, qualquer usuário do servidor pode se conectar a um banco novo.
--    Aqui, só o usuário da aplicação (e o administrador) podem.
REVOKE CONNECT ON DATABASE produtividade FROM PUBLIC;
REVOKE CONNECT ON DATABASE produtividade_teste FROM PUBLIC;

-- (mensagem sem acentos de propósito: o terminal do Windows pode exibi-los incorretamente)
\echo 'Pronto: usuario produtividade_app e bancos produtividade e produtividade_teste criados.'
