"""
importacao.py: registro da carga atual da base.

Guarda de onde os dados vieram, quando foram carregados, qual período de
referência foi usado (RN-004) e os avisos sobre linhas inválidas das tabelas
de apoio. Uma nova importação SUBSTITUI a anterior (premissa documentada).
"""
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class Importacao(Base):
    __tablename__ = "importacao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    realizada_em: Mapped[datetime] = mapped_column(DateTime)
    origem: Mapped[str] = mapped_column(String(500))
    periodo_inicio: Mapped[date] = mapped_column(Date)
    periodo_fim: Mapped[date] = mapped_column(Date)
    periodo_informado: Mapped[bool]  # False = inferido automaticamente
    avisos: Mapped[list] = mapped_column(JSON, default=list)