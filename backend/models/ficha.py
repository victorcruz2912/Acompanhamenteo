"""
ficha.py: tabela das fichas de busca (opção B do modelo de dados).

Guarda SÓ o que é próprio da ficha: o identificador e a prioridade.
A prioridade fica aqui uma única vez, já consolidada pela RN-014 (a
predominante entre os lançamentos da ficha).

Situação (encontrada, não localizada, em aberto), tempo de busca e tentativas
NÃO ficam aqui: dependem da DATA de referência da consulta (uma ficha encontrada
na semana 2 estava "em aberto" no fim da semana 1). Por isso são calculados a
cada consulta, a partir dos lançamentos.
"""
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class Ficha(Base):
    __tablename__ = "ficha"

    id_ficha: Mapped[str] = mapped_column(String, primary_key=True)
    prioridade: Mapped[str] = mapped_column(String)