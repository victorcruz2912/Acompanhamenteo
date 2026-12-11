"""
colaborador.py: tabela do cadastro da equipe (colaboradores.csv).

A chave é o próprio id_colaborador do arquivo (ex.: C01): ele é único por
definição do dicionário e é o valor que os lançamentos usam para se referir à pessoa.
"""
from datetime import date, time

from sqlalchemy import Date, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class Colaborador(Base):
    __tablename__ = "colaborador"

    id_colaborador: Mapped[str] = mapped_column(String(20), primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    funcao: Mapped[str] = mapped_column(String(40))
    equipe: Mapped[str] = mapped_column(String(40))
    horario_inicio: Mapped[time] = mapped_column(Time)
    horario_fim: Mapped[time] = mapped_column(Time)
    inicio_almoco: Mapped[time] = mapped_column(Time)
    jornada_diaria_h: Mapped[int] = mapped_column(Integer)
    folga_semanal: Mapped[str] = mapped_column(String(20))
    data_inicio: Mapped[date] = mapped_column(Date)