"""
colaborador.py: tabela do cadastro da equipe (colaboradores.csv).

A chave é o próprio id_colaborador do arquivo (ex.: C01): ele é único por
definição do dicionário e é o valor que os lançamentos usam para se referir à pessoa.

Tratamento por campo (ADR-0014, P3): só o id é essencial. Um campo inválido no
arquivo fica vazio (NULL), com aviso na importação, e a pessoa continua no cadastro.
Por isso os demais campos aceitam vazio. O expediente (os três horários) é um
conjunto: ou os três existem e são coerentes, ou os três ficam vazios.

Textos sem limite de tamanho: o formato é validado na entrada (csv_schemas.py).

Restrições CHECK (as mesmas condições da validação de entrada; o banco é a última
linha de defesa). Atenção: um CHECK só recusa o resultado FALSO; um resultado
"desconhecido" (comparação com NULL) é aceito. Por isso a regra do expediente exige
explicitamente IS NOT NULL nos três horários, senão um expediente pela metade passaria.
- expediente_coerente: expediente vazio, ou começa antes de terminar e com o almoço dentro.
- jornada_valida: jornada vazia, ou entre 1 e 24 horas.
"""
from datetime import date, time

from sqlalchemy import CheckConstraint, Date, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.base import Base


class Colaborador(Base):
    __tablename__ = "colaborador"
    __table_args__ = (
        CheckConstraint(
            "(horario_inicio IS NULL AND horario_fim IS NULL AND inicio_almoco IS NULL)"
            " OR (horario_inicio IS NOT NULL AND horario_fim IS NOT NULL AND inicio_almoco IS NOT NULL"
            " AND horario_inicio < horario_fim AND inicio_almoco >= horario_inicio AND inicio_almoco < horario_fim)",
            name="expediente_coerente",
        ),
        CheckConstraint("jornada_diaria_h IS NULL OR jornada_diaria_h BETWEEN 1 AND 24", name="jornada_valida"),
    )

    id_colaborador: Mapped[str] = mapped_column(String, primary_key=True)
    nome: Mapped[str | None] = mapped_column(String)
    funcao: Mapped[str | None] = mapped_column(String)
    equipe: Mapped[str | None] = mapped_column(String)
    horario_inicio: Mapped[time | None] = mapped_column(Time)
    horario_fim: Mapped[time | None] = mapped_column(Time)
    inicio_almoco: Mapped[time | None] = mapped_column(Time)
    jornada_diaria_h: Mapped[int | None] = mapped_column(Integer)
    folga_semanal: Mapped[str | None] = mapped_column(String)
    data_inicio: Mapped[date | None] = mapped_column(Date)