"""
Testes do calendário e das horas disponíveis (backend/services/jornada.py).
Cadastro de teste (tests/fabricas.py): B2 de folga em 03/03; B3 entra em 05/03; jornada de 8 h.
"""
from datetime import date

from backend.services.jornada import dias_disponiveis, dias_uteis, horas_disponiveis, numero_da_semana
from tests.fabricas import cadastro

INICIO, FIM = date(2026, 3, 2), date(2026, 3, 15)  # segunda a domingo, duas semanas


def test_duas_semanas_tem_10_dias_uteis():
    assert len(dias_uteis(INICIO, FIM)) == 10


def test_sabado_e_domingo_nao_sao_dias_uteis():
    assert dias_uteis(date(2026, 3, 7), date(2026, 3, 8)) == []


def test_semana_vai_de_segunda_a_domingo():
    assert [numero_da_semana(date(2026, 3, d), INICIO) for d in (2, 8, 9, 15)] == [1, 1, 2, 2]


def test_semana_conta_a_partir_da_segunda_mesmo_com_periodo_comecando_no_meio():
    assert numero_da_semana(date(2026, 3, 9), date(2026, 3, 4)) == 2  # período começando numa quarta


def test_dias_disponiveis_descontam_a_ausencia():
    dias = dias_disponiveis(cadastro(), "B2", INICIO, FIM)
    assert len(dias) == 9 and date(2026, 3, 3) not in dias


def test_dias_disponiveis_comecam_na_data_de_inicio():
    dias = dias_disponiveis(cadastro(), "B3", INICIO, FIM)
    assert dias[0] == date(2026, 3, 5) and len(dias) == 7  # 05, 06, 09 a 13


def test_horas_disponiveis_sao_dias_vezes_jornada():
    assert horas_disponiveis(cadastro(), "B1", INICIO, FIM) == 80.0
    assert horas_disponiveis(cadastro(), "B2", INICIO, FIM) == 72.0


def test_sem_jornada_no_cadastro_as_horas_nao_sao_calculaveis():
    cad = cadastro()
    cad.colaboradores["B1"] = cad.colaboradores["B1"].model_copy(update={"jornada_diaria_h": None})
    assert horas_disponiveis(cad, "B1", INICIO, FIM) is None


def test_sem_data_de_inicio_vale_qualquer_dia_util():
    cad = cadastro()
    cad.colaboradores["B3"] = cad.colaboradores["B3"].model_copy(update={"data_inicio": None})
    assert len(dias_disponiveis(cad, "B3", INICIO, FIM)) == 10