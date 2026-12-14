"""
base.py: classe base de todos os modelos (tabelas) do SQLAlchemy (ADR-0005).

Todo modelo do projeto herda de Base. Isso permite que o Alembic descubra
automaticamente quais tabelas existem e gere as migrations.

A convenção de nomes abaixo dá nomes previsíveis a índices e restrições
(ex.: "uq_ausencia_id_colaborador_data"). Sem ela, o banco inventa nomes diferentes em cada
ambiente, e as migrations deixam de ser reproduzíveis.
"""
from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

CONVENCAO_DE_NOMES = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",                    # índice (todas as colunas)
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",                    # valor único (todas as colunas)
    "ck": "ck_%(table_name)s_%(constraint_name)s",                    # verificação (CHECK)
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",  # chave estrangeira
    "pk": "pk_%(table_name)s",                                        # chave primária
}


class Base(DeclarativeBase):
    """Base comum de todas as tabelas do projeto."""

    metadata = MetaData(naming_convention=CONVENCAO_DE_NOMES)