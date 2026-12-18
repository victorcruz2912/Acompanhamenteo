"""
importacao.py: registro da carga atual da base.

Guarda de onde os dados vieram, quando foram carregados, qual período de
referência foi usado (RN-004), os avisos sobre linhas inválidas das tabelas de
apoio e a "impressão digital" (SHA-256) de cada arquivo lido. Com ela, é possível
provar exatamente qual base gerou os números (requisito de cálculos reproduzíveis):
se um único byte de um CSV mudar, a impressão digital muda.

Uma nova importação SUBSTITUI a anterior (premissa documentada).
realizada_em tem fuso horário (timezone=True): o instante fica inequívoco.

conteudo (ADR-0026): o texto dos 4 arquivos, exatamente como vieram. Quando o Gestor adiciona um
colaborador ou um registro de ficha pela tela, o sistema trata de novo a base em uso a partir dele,
mesmo que ela tenha sido enviada pela tela (e a pasta temporária já não exista).
Vazio nas importações feitas antes da ADR-0026.
"""
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Integer, String, false
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class Importacao(Base):
    __tablename__ = "importacao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    realizada_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    origem: Mapped[str] = mapped_column(String)
    arquivos: Mapped[dict] = mapped_column(JSON)  # {"producao.csv": "sha256...", ...}
    periodo_inicio: Mapped[date] = mapped_column(Date)
    periodo_fim: Mapped[date] = mapped_column(Date)
    periodo_informado: Mapped[bool] = mapped_column(server_default=false())  # False = inferido
    avisos: Mapped[list] = mapped_column(JSON, default=list)
    conteudo: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # {"producao.csv": "texto", ...}