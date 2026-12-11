"""
lancamento.py: cada linha de producao.csv, com o resultado do tratamento (ADR-0011).

Decisões de modelagem:
- Chave própria (id): o id_lancamento do arquivo se repete (RN-010), então ele é
  guardado como informação (id_lancamento_origem), e não usado como chave.
- valores_originais: a linha exatamente como veio no arquivo. Permite conferir
  qualquer correção: "o que chegou" x "o que foi usado".
- Pessoa INFORMADA x pessoa CREDITADA: o arquivo pode trazer um buscador que não
  existe (C12) ou que estava de folga. O valor informado é guardado como texto; o
  crédito vai para quem a regra determinar (RN-019, RN-023), ou fica vazio.
- gerado_pelo_tratamento: registro inserido pelo tratamento (ADR-0012), sem linha
  do arquivo e sem valores originais. Nunca é confundido com um lançamento real.
- descartado: o registro inteiro não entra nos cálculos (cópia ou impossível).
  Ele continua na base, com o motivo na tabela ocorrencia.
- sinalizado: entra nos cálculos, mas merece análise.
"""
from datetime import date, time

from sqlalchemy import JSON, Date, ForeignKey, Index, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.models.base import Base


class Lancamento(Base):
    __tablename__ = "lancamento"
    __table_args__ = (
        Index("ix_lancamento_data_codigo", "data", "codigo_atividade"),  # filtros (ADR-0004)
        Index("ix_lancamento_id_ficha", "id_ficha"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_importacao: Mapped[int] = mapped_column(ForeignKey("importacao.id"))
    linha_arquivo: Mapped[int | None] = mapped_column(Integer)         # None = gerado
    valores_originais: Mapped[dict | None] = mapped_column(JSON)       # None = gerado
    gerado_pelo_tratamento: Mapped[bool] = mapped_column(default=False)

    id_lancamento_origem: Mapped[int | None] = mapped_column(Integer)
    data: Mapped[date | None] = mapped_column(Date)
    hora: Mapped[time | None] = mapped_column(Time)
    hora_imputada: Mapped[bool] = mapped_column(default=False)
    id_ficha: Mapped[str | None] = mapped_column(ForeignKey("ficha.id_ficha"))
    prioridade: Mapped[str] = mapped_column(String(20))
    codigo_atividade: Mapped[str | None] = mapped_column(ForeignKey("tipo_atividade.codigo"))

    responsavel_informado: Mapped[str] = mapped_column(String(20))
    id_responsavel_creditado: Mapped[str | None] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    buscador_informado: Mapped[str] = mapped_column(String(20))
    id_buscador_creditado: Mapped[str | None] = mapped_column(ForeignKey("colaborador.id_colaborador"))

    area: Mapped[str] = mapped_column(String(40))
    resultado_conferencia: Mapped[str | None] = mapped_column(String(20))
    observacao: Mapped[str] = mapped_column(Text, default="")

    descartado: Mapped[bool] = mapped_column(default=False)
    sinalizado: Mapped[bool] = mapped_column(default=False)

    ocorrencias: Mapped[list["Ocorrencia"]] = relationship(  # noqa: F821
        back_populates="lancamento", cascade="all, delete-orphan"
    )