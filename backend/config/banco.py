"""
banco.py: cria a conexão com o banco de dados (ADR-0005).

Dois conceitos do SQLAlchemy aparecem aqui:

- Engine: o "motor" que sabe falar com o PostgreSQL. Mantém um conjunto de conexões
  abertas (pool) para reaproveitá-las, em vez de abrir uma nova a cada consulta.
- Sessão (Session): uma "conversa" com o banco. Agrupa as operações de uma tarefa
  (ex.: uma requisição) e as confirma (commit) ou desfaz (rollback) juntas.

Este módulo não conhece o Flask: pode ser usado por scripts e testes também.
"""
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


def criar_engine(database_url: str) -> Engine:
    """Cria o motor de conexão a partir da DATABASE_URL."""
    return create_engine(
        database_url,
        pool_pre_ping=True,  # testa a conexão antes de usar: evita erro se o banco reiniciou
    )


def criar_fabrica_de_sessoes(engine: Engine) -> sessionmaker[Session]:
    """Cria uma 'fábrica': cada chamada a ela abre uma nova sessão com o banco."""
    return sessionmaker(bind=engine, expire_on_commit=False)
