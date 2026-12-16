"""
Testes UNITÁRIOS da formatação (backend/services/formatacao.py, ADR-0019):
padrão brasileiro na tela e CSV que abre certo no Excel em português.
"""
from datetime import date, datetime, time

import pytest

from backend.services import formatacao as F


@pytest.mark.parametrize("valor, tipo, casas, esperado", [
    (1234.5, F.NUMERO, 1, "1.234,5"),
    (1234567, F.NUMERO, 0, "1.234.567"),
    (0.4167, F.NUMERO, 4, "0,4167"),
    (-12.5, F.NUMERO, 1, "-12,5"),
    (71.9, F.PERCENTUAL, 1, "71,9%"),
    (date(2026, 3, 2), F.DATA, 0, "02/03/2026"),
    (datetime(2026, 3, 2, 8, 5), F.DATA_HORA, 0, "02/03/2026 08:05"),
    (time(10, 30), F.HORA, 0, "10:30"),
    (True, F.SIM_NAO, 0, "sim"),
    (False, F.SIM_NAO, 0, "não"),
    ("Área 1", F.TEXTO, 0, "Área 1"),
    (7, F.TEXTO, 0, "7"),
])
def test_valores_na_tela_no_padrao_brasileiro(valor, tipo, casas, esperado):
    assert F.formatar(valor, tipo, casas) == esperado


def test_valor_ausente_nunca_vira_celula_vazia():
    assert F.formatar(None, F.NUMERO) == "não calculável"
    assert F.formatar(None, F.HORA, se_vazio="sem hora") == "sem hora"


def test_texto_no_lugar_de_numero_passa_como_esta():
    assert F.formatar("não se aplica", F.NUMERO, 2) == "não se aplica"
    assert F.para_csv("não se aplica", F.NUMERO, 2) == "não se aplica"


@pytest.mark.parametrize("valor, tipo, casas, esperado", [
    (1234.5, F.NUMERO, 1, "1234,5"),     # sem separador de milhar: o Excel leria 1.234 como 1,234
    (71.9, F.PERCENTUAL, 1, "71,9"),     # o % fica no título da coluna
    (None, F.NUMERO, 0, ""),             # ausente = célula vazia, como numa planilha
    (date(2026, 3, 2), F.DATA, 0, "02/03/2026"),
    (True, F.SIM_NAO, 0, "sim"),
    (7, F.TEXTO, 0, "7"),
])
def test_valores_no_csv(valor, tipo, casas, esperado):
    assert F.para_csv(valor, tipo, casas) == esperado


def test_csv_com_bom_ponto_e_virgula_e_aspas_quando_preciso():
    texto = F.gerar_csv(["Nome", "Valor"], [["Silva; Ana", "1,5"], ['Diz "oi"', "2"]])
    assert texto == '\ufeffNome;Valor\r\n"Silva; Ana";1,5\r\n"Diz ""oi""";2\r\n'


@pytest.mark.parametrize("celula, esperado", [
    ("=1+1", "'=1+1"), ("+cmd", "'+cmd"), ("@SOMA(A1)", "'@SOMA(A1)"), ("-abc", "'-abc"),
    ("-12,5", "-12,5"),   # número negativo não é fórmula
    ("Ana", "Ana"), ("", ""),
])
def test_csv_neutraliza_formulas(celula, esperado):
    assert F.gerar_csv(["c", "d"], [[celula, "x"]]).split("\r\n")[1] == f"{esperado};x"
