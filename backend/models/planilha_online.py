"""
planilha_online.py: a planilha do Google Planilhas conectada ao sistema (ADR-0026).

O sistema tem no máximo UMA planilha online (a restrição uma_so garante id = 1).

- id_planilha: o identificador que aparece no link (docs.google.com/spreadsheets/d/<id>/...).
  O sistema guarda só ele e monta o endereço de download sozinho: ninguém consegue fazer o
  servidor baixar um endereço qualquer.
- arquivos: a impressão digital (SHA-256) dos 4 arquivos montados na última versão importada.
  A planilha está "em uso" quando essa impressão é a mesma da base em uso: se o Gestor escolher
  outra base, a sincronização para sozinha, sem mais nenhum controle.
- verificada_em, atualizada_em e erro: quando o sistema conferiu a planilha pela última vez,
  quando ela mudou de verdade e o último problema (sem o link, que dá acesso aos dados).
"""
from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class PlanilhaOnline(Base):
    __tablename__ = "planilha_online"
    __table_args__ = (CheckConstraint("id = 1", name="uma_so"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_planilha: Mapped[str] = mapped_column(String)
    conectada_por: Mapped[str] = mapped_column(String)
    conectada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    verificada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    atualizada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    arquivos: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    erro: Mapped[str | None] = mapped_column(String)
