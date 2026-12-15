"""
tipo_atividade.py: tabela das etapas do fluxo (tipos_atividade.csv).

A chave é o código de 3 letras (DIS, RED, REC...), o único campo essencial: o formato
"3 letras" é validado na entrada, e um código fora do formato faz a linha ser ignorada.
Os demais campos aceitam vazio (ADR-0014, P3): um ordem_etapa ilegível, por exemplo,
não pode apagar o tipo, senão todos os lançamentos dele seriam descartados.

O campo "responsavel" diz qual FUNÇÃO deve registrar a etapa: é ele que permite
verificar a RN-017 (etapa registrada por outra função) sem escrever nomes de
funções no código. Se estiver vazio, a RN-017 não se aplica àquela etapa.
"""
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class TipoAtividade(Base):
    __tablename__ = "tipo_atividade"

    codigo: Mapped[str] = mapped_column(String, primary_key=True)
    descricao: Mapped[str | None] = mapped_column(String)
    responsavel: Mapped[str | None] = mapped_column(String)
    momento_do_registro: Mapped[str | None] = mapped_column(String)
    ordem_etapa: Mapped[int | None] = mapped_column(Integer)