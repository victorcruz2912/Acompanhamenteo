"""
jornada.py: calendário de trabalho e horas disponíveis de cada pessoa (ADR-0015).

É a base das perguntas que precisam saber quanto tempo cada pessoa TINHA para trabalhar
(perguntas 1, 2, 5, 6 e 7). Regras:

- Dia útil: segunda a sexta (regra 1 do dicionário; parametros.DIAS_UTEIS).
  A base não informa feriados: um feriado apareceria como dia útil (limitação documentada).
- Dia disponível de uma pessoa: dia útil, a partir da data_inicio dela, sem ausência
  (folga ou férias, regra 2). Sem data_inicio no cadastro, vale qualquer dia útil (ADR-0014).
- Horas disponíveis: dias disponíveis × jornada_diaria_h do cadastro. Sem a jornada no
  cadastro (ADR-0014, P3), as horas são "não calculáveis" (None): o requisito pede
  indicadores por hora "quando possível".
- Semana: de segunda a domingo, numerada a partir da semana em que começa o período.

Este módulo não conhece o Flask nem o banco: recebe dados e devolve dados.
"""
from datetime import date, timedelta

from backend.config import parametros as P
from backend.services.leitura_csv import Cadastro


def dias_uteis(inicio: date, fim: date) -> list[date]:
    """Dias de segunda a sexta entre as duas datas, inclusive."""
    dias = (inicio + timedelta(days=n) for n in range((fim - inicio).days + 1))
    return [d for d in dias if d.weekday() in P.DIAS_UTEIS]


def segunda_feira(dia: date) -> date:
    """A segunda-feira da semana do dia."""
    return dia - timedelta(days=dia.weekday())


def numero_da_semana(dia: date, inicio_do_periodo: date) -> int:
    """1 para a semana (segunda a domingo) em que o período começa, 2 para a seguinte, e assim por diante."""
    return (segunda_feira(dia) - segunda_feira(inicio_do_periodo)).days // 7 + 1


def dias_disponiveis(cadastro: Cadastro, id_colaborador: str, inicio: date, fim: date) -> list[date]:
    """Dias úteis em que a pessoa já estava na equipe e não estava ausente."""
    colaborador = cadastro.colaboradores[id_colaborador]
    return [d for d in dias_uteis(inicio, fim)
            if (colaborador.data_inicio is None or d >= colaborador.data_inicio)
            and not cadastro.ausente(id_colaborador, d)]


def horas_disponiveis(cadastro: Cadastro, id_colaborador: str, inicio: date, fim: date) -> float | None:
    """Dias disponíveis × jornada diária. None se a jornada não está no cadastro."""
    jornada = cadastro.colaboradores[id_colaborador].jornada_diaria_h
    if jornada is None:
        return None
    return float(len(dias_disponiveis(cadastro, id_colaborador, inicio, fim)) * jornada)