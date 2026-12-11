"""
ficha.py: tabela das fichas de busca (opção B do modelo de dados).

Guarda SÓ o que é próprio da ficha: o identificador e a prioridade.
A prioridade fica aqui uma única vez, já consolidada pela RN-014 (a
predominante entre os lançamentos da ficha).

Situação (encontrada, não localizada, em aberto), tempo de busca e tentativas
NÃO ficam aqui: são calculados a partir dos lançamentos, para que nunca
existam duas fontes da verdade.
"""
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class Ficha(Base):
    __tablename__ = "ficha"

    id_ficha: Mapped[str] = mapped_column(String(20), primary_key=True)
    prioridade: Mapped[str] = mapped_column(String(20))