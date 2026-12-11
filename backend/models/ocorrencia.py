"""
ocorrencia.py: os MOTIVOS de cada tratamento, uma linha por regra aplicada.

Um lançamento pode ter vários motivos (ex.: hora completada e buscador inferido),
por isso eles ficam numa tabela separada, e não numa coluna do lançamento.
Com o campo afetado e os valores antes/depois, cada tratamento é auditável.
É esta tabela que responde à pergunta 4 do desafio, com contagens por regra.

acao: corrigido | descartado | imputado | inferido | sinalizado | cobertura | inserido
"""
from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.models.base import Base


class Ocorrencia(Base):
    __tablename__ = "ocorrencia"
    __table_args__ = (Index("ix_ocorrencia_regra", "regra"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_lancamento: Mapped[int] = mapped_column(ForeignKey("lancamento.id", ondelete="CASCADE"))
    regra: Mapped[str] = mapped_column(String(10))
    acao: Mapped[str] = mapped_column(String(15))
    campo: Mapped[str | None] = mapped_column(String(40))
    valor_original: Mapped[str | None] = mapped_column(Text)
    valor_usado: Mapped[str | None] = mapped_column(Text)
    descricao: Mapped[str] = mapped_column(Text)

    lancamento: Mapped["Lancamento"] = relationship(back_populates="ocorrencias")  # noqa: F821