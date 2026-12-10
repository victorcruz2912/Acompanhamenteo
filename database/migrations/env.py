"""
env.py: diz ao Alembic COMO se conectar ao banco e QUAIS tabelas existem (ADR-0005).

O Alembic executa este arquivo a cada comando (upgrade, revision, downgrade...).

- A URL do banco vem da variável DATABASE_URL (arquivo .env), nunca do alembic.ini.
  Exceção: os testes podem informar outra URL diretamente (para usar o banco de teste).
- target_metadata aponta para Base.metadata: é por ele que o --autogenerate compara
  os modelos em backend/models/ com o banco e descobre o que mudou.
"""
import os
from logging.config import fileConfig

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine, pool

import backend.models  # noqa: F401  (importa todos os modelos para registrá-los no Base)
from backend.models.base import Base

config = context.config

# Configura os logs do Alembic conforme a seção [loggers] do alembic.ini.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _url_do_banco() -> str:
    """URL informada pelo código (testes) ou, se não houver, a DATABASE_URL do .env."""
    url = config.get_main_option("sqlalchemy.url")
    if url:
        return url
    load_dotenv()
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL não definida. Copie o .env.example para .env e preencha.")
    return url


def executar_offline() -> None:
    """Modo offline: apenas GERA o SQL das migrations (útil para revisão), sem conectar."""
    context.configure(
        url=_url_do_banco(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def executar_online() -> None:
    """Modo normal: conecta ao banco e aplica as migrations dentro de uma transação."""
    engine = create_engine(_url_do_banco(), poolclass=pool.NullPool)
    with engine.connect() as conexao:
        context.configure(connection=conexao, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    executar_offline()
else:
    executar_online()
