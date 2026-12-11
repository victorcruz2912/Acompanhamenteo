"""
lancamento.py: cada linha de producao.csv, com o resultado do tratamento (ADR-0011).

O lançamento tem DUAS camadas:
- valores_originais: a linha EXATAMENTE como veio no arquivo (texto, sem alteração);
- as demais colunas: os valores USADOS nos cálculos, já tratados.
O que mudou de uma camada para a outra, e por quê, está na tabela ocorrencia.

Decisões de modelagem:
- Chave própria (id): o id_lancamento do arquivo se repete (RN-010), então ele é
  guardado como informação (id_lancamento_origem), e não usado como chave.
- Pessoas: só o CRÉDITO (quem a regra determinou) vira coluna, com chave estrangeira
  para o cadastro. O valor informado no arquivo (ex.: o buscador inexistente C12)
  fica em valores_originais, e a troca fica registrada na ocorrência da RN-019.
- Prioridade: NÃO fica aqui. É um atributo da ficha (tabela ficha, RN-014).
- Área: fica aqui, porque pertence ao dia de busca, e não à ficha (a RN-022
  garante que os lançamentos do mesmo dia concordem).
- Textos sem limite de tamanho: um limite faria um único valor estranho na base
  derrubar a importação inteira.
- descartado e sinalizado: decisões do tratamento sobre o PRÓPRIO registro, gravadas
  pela importação (a única que escreve nesta tabela). Diferente da situação da
  ficha, não dependem da data de referência da consulta.

Restrições (o banco recusa dados incoerentes, mesmo que o código erre):
- uma linha do arquivo aparece uma única vez por importação (UNIQUE);
- origem_coerente: gerado pelo tratamento <=> sem linha do arquivo e sem valores originais;
- valido_tem_campos_essenciais: registro que entra nos cálculos tem data, ficha e etapa (RN-024);
- hora_imputada_tem_hora: uma hora completada não pode estar vazia;
- descartado_nao_sinalizado: o que não entra nos cálculos não é marcado para análise.
"""
from datetime import date, time

from sqlalchemy import (
    JSON, BigInteger, CheckConstraint, Date, ForeignKey, Index, Integer, String, Time,
    UniqueConstraint, false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.models.base import Base


class Lancamento(Base):
    __tablename__ = "lancamento"
    __table_args__ = (
        UniqueConstraint("id_importacao", "linha_arquivo"),
        Index("ix_lancamento_data_codigo", "data", "codigo_atividade"),          # filtros (ADR-0004)
        Index("ix_lancamento_id_ficha", "id_ficha"),                            # histórico da ficha
        Index("ix_lancamento_buscador_data", "id_buscador_creditado", "data"),      # produção por buscador
        Index("ix_lancamento_responsavel_data", "id_responsavel_creditado", "data"),  # produção de líderes e chefe
        CheckConstraint(
            "(gerado_pelo_tratamento AND linha_arquivo IS NULL AND valores_originais IS NULL)"
            " OR (NOT gerado_pelo_tratamento AND linha_arquivo IS NOT NULL AND valores_originais IS NOT NULL)",
            name="origem_coerente",
        ),
        CheckConstraint(
            "descartado OR (data IS NOT NULL AND id_ficha IS NOT NULL AND codigo_atividade IS NOT NULL)",
            name="valido_tem_campos_essenciais",
        ),
        CheckConstraint("NOT hora_imputada OR hora IS NOT NULL", name="hora_imputada_tem_hora"),
        CheckConstraint("NOT (descartado AND sinalizado)", name="descartado_nao_sinalizado"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_importacao: Mapped[int] = mapped_column(ForeignKey("importacao.id"))

    # --- Origem ---
    linha_arquivo: Mapped[int | None] = mapped_column(Integer)                     # None = gerado
    # none_as_null: o None do Python vira o NULL do banco, e não o texto JSON "null".
    valores_originais: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # None = gerado
    gerado_pelo_tratamento: Mapped[bool] = mapped_column(default=False, server_default=false())

    # --- Valores usados nos cálculos ---
    id_lancamento_origem: Mapped[int | None] = mapped_column(BigInteger)
    data: Mapped[date | None] = mapped_column(Date)
    hora: Mapped[time | None] = mapped_column(Time)
    hora_imputada: Mapped[bool] = mapped_column(default=False, server_default=false())
    id_ficha: Mapped[str | None] = mapped_column(ForeignKey("ficha.id_ficha"))
    codigo_atividade: Mapped[str | None] = mapped_column(ForeignKey("tipo_atividade.codigo"))
    id_responsavel_creditado: Mapped[str | None] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    id_buscador_creditado: Mapped[str | None] = mapped_column(ForeignKey("colaborador.id_colaborador"))
    area: Mapped[str] = mapped_column(String)
    resultado_conferencia: Mapped[str | None] = mapped_column(String)
    observacao: Mapped[str] = mapped_column(String, default="")

    # --- Decisões do tratamento ---
    descartado: Mapped[bool] = mapped_column(default=False, server_default=false())
    sinalizado: Mapped[bool] = mapped_column(default=False, server_default=false())

    ocorrencias: Mapped[list["Ocorrencia"]] = relationship(  # noqa: F821
        back_populates="lancamento", cascade="all, delete-orphan"
    )