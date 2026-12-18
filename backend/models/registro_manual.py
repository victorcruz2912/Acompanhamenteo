"""
registro_manual.py: colaboradores e registros de fichas adicionados pela tela (ADR-0026).

Cada registro é UMA LINHA a mais de um arquivo da base (colaboradores.csv ou producao.csv),
guardada como texto, exatamente com as colunas do dicionário. Na importação, as linhas da tela
entram no fim do arquivo e passam pelas MESMAS regras de tratamento: a tela não fura as regras.

Decisões de modelagem:
- base: a impressão digital da base em que o registro foi adicionado (importacao_service.chave_da_base).
  O registro "fica com a base": volta sempre que essa base for usada de novo, e não aparece em
  outra base. Se um byte dos arquivos da base mudar, é outra base (ADR-0024).
- Esta tabela NÃO é apagada quando a base em uso muda (a importação apaga e recria as outras):
  nada do que foi digitado se perde.
- adicionado_por e adicionado_em: quem adicionou e quando (rastreabilidade).
"""
from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base

ARQUIVOS_COM_REGISTRO_MANUAL = ("colaboradores.csv", "producao.csv")


class RegistroManual(Base):
    __tablename__ = "registro_manual"
    __table_args__ = (
        CheckConstraint(
            "arquivo IN (" + ", ".join(f"'{a}'" for a in ARQUIVOS_COM_REGISTRO_MANUAL) + ")",
            name="arquivo_valido",
        ),
        Index("ix_registro_manual_base", "base"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    base: Mapped[str] = mapped_column(String)
    arquivo: Mapped[str] = mapped_column(String)
    valores: Mapped[dict] = mapped_column(JSON)      # {"id_colaborador": "C13", "nome": "...", ...}
    adicionado_por: Mapped[str] = mapped_column(String)
    adicionado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
