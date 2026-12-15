"""
ausencia.py: tabela de folgas e férias (ausencias.csv).

Campos essenciais: quem e quando (id_colaborador e data). Sem eles, a ausência não
significa nada e a linha é ignorada. O tipo (folga ou férias) aceita vazio
(ADR-0014, P3): as regras só precisam saber que a pessoa estava ausente.

Uma pessoa só pode ter uma ausência por dia: a restrição UNIQUE garante isso
no próprio banco, mesmo que algum código esqueça de verificar.
"""
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class Ausencia(Base):
    __tablename__ = "ausencia"
    __table_args__ = (UniqueConstraint("id_colaborador", "data"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_colaborador: Mapped[str] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    data: Mapped[date] = mapped_column(Date)
    tipo: Mapped[str | None] = mapped_column(String)