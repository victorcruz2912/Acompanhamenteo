"""
colaborador.py: tabela do cadastro da equipe (colaboradores.csv).

A chave é o próprio id_colaborador do arquivo (ex.: C01): ele é único por
definição do dicionário e é o valor que os lançamentos usam para se referir à pessoa.

Textos sem limite de tamanho (String sem número): o formato é validado na entrada
(backend/validators/csv_schemas.py), onde um valor inválido vira aviso, e não um
erro do banco que derrubaria a importação inteira.

Restrições CHECK (as mesmas condições são validadas na entrada, então uma linha
inválida vira aviso antes de chegar aqui; o banco é a última linha de defesa):
- expediente_coerente: o expediente começa antes de terminar, e o almoço está dentro dele.
- jornada_valida: a jornada diária fica entre 1 e 24 horas.
"""
from datetime import date, time

from sqlalchemy import CheckConstraint, Date, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class Colaborador(Base):
    __tablename__ = "colaborador"
    __table_args__ = (
        CheckConstraint(
            "horario_inicio < horario_fim AND inicio_almoco >= horario_inicio AND inicio_almoco < horario_fim",
            name="expediente_coerente",
        ),
        CheckConstraint("jornada_diaria_h BETWEEN 1 AND 24", name="jornada_valida"),
    )

    id_colaborador: Mapped[str] = mapped_column(String, primary_key=True)
    nome: Mapped[str] = mapped_column(String)
    funcao: Mapped[str] = mapped_column(String)
    equipe: Mapped[str] = mapped_column(String)
    horario_inicio: Mapped[time] = mapped_column(Time)
    horario_fim: Mapped[time] = mapped_column(Time)
    inicio_almoco: Mapped[time] = mapped_column(Time)
    jornada_diaria_h: Mapped[int] = mapped_column(Integer)
    folga_semanal: Mapped[str] = mapped_column(String)
    data_inicio: Mapped[date] = mapped_column(Date)