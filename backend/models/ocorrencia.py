"""
ocorrencia.py: os MOTIVOS de cada tratamento, uma linha por regra aplicada.

Um lançamento pode ter vários motivos (ex.: hora completada e buscador inferido),
por isso eles ficam numa tabela separada, e não numa coluna do lançamento.
Com o campo afetado e os valores antes/depois, cada tratamento é auditável.
É esta tabela que responde à pergunta 4 do desafio, com contagens por regra.

Restrições:
- UNIQUE (id_lancamento, regra): uma regra é aplicada no máximo uma vez a cada
  lançamento. O índice criado por ela também serve para juntar cada motivo ao seu
  lançamento (o PostgreSQL não indexa chaves estrangeiras sozinho).
- acao_valida: a ação precisa ser uma das previstas (parametros.ACOES_DE_OCORRENCIA).
- regra_no_formato: a regra precisa começar com "RN-" seguido de exatamente 3 caracteres
  (LIKE não confere se são dígitos; os IDs são gerados pelo próprio tratamento).
"""
from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.config.parametros import ACOES_DE_OCORRENCIA
from backend.models.base import Base

_ACOES_SQL = ", ".join(f"'{acao}'" for acao in ACOES_DE_OCORRENCIA)


class Ocorrencia(Base):
    __tablename__ = "ocorrencia"
    __table_args__ = (
        UniqueConstraint("id_lancamento", "regra"),
        Index("ix_ocorrencia_regra", "regra"),
        CheckConstraint(f"acao IN ({_ACOES_SQL})", name="acao_valida"),
        CheckConstraint("regra LIKE 'RN-___'", name="regra_no_formato"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_lancamento: Mapped[int] = mapped_column(ForeignKey("lancamento.id", ondelete="CASCADE"))
    regra: Mapped[str] = mapped_column(String)
    acao: Mapped[str] = mapped_column(String)
    campo: Mapped[str | None] = mapped_column(String)
    valor_original: Mapped[str | None] = mapped_column(String)
    valor_usado: Mapped[str | None] = mapped_column(String)
    descricao: Mapped[str] = mapped_column(String)

    lancamento: Mapped["Lancamento"] = relationship(back_populates="ocorrencias")  # noqa: F821