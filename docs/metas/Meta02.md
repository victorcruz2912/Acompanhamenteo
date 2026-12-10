# Meta 02: base técnica funcionando

- **Período:** 09/12/2026
- **Status:** concluída

## Objetivo

Deixar a base do projeto pronta e comprovada, antes de qualquer regra de negócio:
dependências, configuração, conexão com o PostgreSQL, aplicação Flask, migrations,
testes automatizados e integração contínua.

## O que foi feito

- **Dependências** com versões fixas em `requirements.txt`.
- **Configuração** por variáveis de ambiente: `.env.example` (modelo sem senhas),
  `.gitignore` e `backend/config/ambiente.py`, que valida os valores e explica o que falta.
- **Banco de dados:** `database/criar_banco.sql` cria o usuário da aplicação (sem poderes
  de administrador), o banco principal e o banco de testes (ADR-0007). A senha é passada
  na linha de comando e não fica em nenhum arquivo.
- **Conexão** com o banco (`backend/config/banco.py`) e sessão por requisição
  (`backend/server/sessao.py`), com commit automático em caso de sucesso e rollback em caso de erro.
- **Migrations:** Alembic configurado (`alembic.ini`, `database/migrations/env.py`), lendo a URL do `.env`.
- **Aplicação:** `create_app()` e `main.py` (ADR-0003).
- **Primeira funcionalidade, a rota `/saude`**, passando por todas as camadas
  (route → controller → service → repository), para comprovar a arquitetura da ADR-0002.
- **Testes** (ADR-0008): 7 testes, sendo 5 unitários (sem banco) e 2 de rota.
- **Integração contínua:** `.github/workflows/testes.yml` roda os testes com PostgreSQL 17 a cada envio.
- **README** com o passo a passo de instalação no Windows.

## Problemas encontrados e soluções

- **Codificação do banco no Windows.** `CREATE DATABASE ... ENCODING 'UTF8'` pode falhar
  quando o servidor foi instalado com outra codificação padrão. Solução: criar os bancos a
  partir do `template0`, que aceita qualquer codificação.
- **Senha no script SQL.** Para não versionar senhas, a senha do usuário da aplicação é
  passada como variável do psql (`-v senha_app=...`).
- **Ambiente virtual duplicado (`.venv-1`) no Windows.** A extensão de Python do VS Code
  ofereceu criar um ambiente e instalar as dependências, mesmo com o `.venv` já criado,
  e falhou ao montar o caminho. Solução: apagar o `.venv-1` e selecionar o `.venv`
  em *Python: Select Interpreter*.
- **Testes de configuração lendo o `.env` real.** Nos testes de `ambiente.py`, a leitura do
  `.env` é desligada para que a configuração da máquina não interfira no resultado.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `psql ... -f database/criar_banco.sql` executado duas vezes | Nenhum erro na segunda execução |
| Conectar com senha errada | Recusado |
| Usuário da aplicação tenta criar um banco | `permission denied` |
| Outro usuário tenta conectar no banco do projeto | Sem privilégio de `CONNECT` |
| `alembic upgrade head` | Cria a tabela de controle `alembic_version` |
| `python -m pytest` | 7 testes aprovados |
| `GET /saude` com o banco ligado | HTTP 200, `{"aplicacao": "ok", "banco": "ok"}` |
| `GET /saude` com o banco desligado | HTTP 503, `"banco": "indisponivel"`; volta a 200 quando o banco é religado |

Verificado em dois ambientes:

- Linux com PostgreSQL 16 (todas as verificações acima);
- **Windows com PostgreSQL 17 e Python 3.14**, seguindo o README: 7 testes aprovados e
  `/saude` respondendo `{"aplicacao": "ok", "banco": "ok"}`.

## Próximos passos

- Isolar cada teste com banco em uma transação desfeita ao final, quando existirem
  tabelas com dados (ADR-0008, regra 2).
- Confirmar o primeiro envio ao GitHub e a execução do workflow de testes.
- ADRs de regras de negócio (0009 a 0011) e modelagem das tabelas, quando os dados
  fictícios forem recebidos.
