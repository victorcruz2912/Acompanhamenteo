"""
tipo_atividade.py: tabela das etapas do fluxo (tipos_atividade.csv).

A chave é o código de 3 letras (DIS, RED, REC...). O campo "responsavel" diz
qual FUNÇÃO deve registrar a etapa: é ele que permite verificar a RN-017
(etapa registrada por outra função) sem escrever nomes de funções no código.
"""
from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class TipoAtividade(Base):
    __tablename__ = "tipo_atividade"

    codigo: Mapped[str] = mapped_column(String(3), primary_key=True)
    descricao: Mapped[str] = mapped_column(Text)
    responsavel: Mapped[str] = mapped_column(String(40))
    momento_do_registro: Mapped[str] = mapped_column(Text)
    ordem_etapa: Mapped[int] = mapped_column(Integer)