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


# --- Números simplificados das telas (ADR-0021) --------------------------------------

@pytest.mark.parametrize("valor, esperado", [
    (1234, "1.234"), (0, "0"),
    (2.5, "3"),        # arredondamento escolar: o 5 sobe
    (2.4999, "2"),
])
def test_inteiro(valor, esperado):
    assert F.inteiro(valor) == esperado


@pytest.mark.parametrize("parte, todo, esperado", [
    (43, 59, "73%"),   # 72,88%
    (37, 146, "25%"),  # 25,34%
    (1, 8, "13%"),     # 12,5%: o 5 sobe
    (0, 5, "0%"),
    (3, 0, "não calculável"),
])
def test_porcento_calcula_das_contagens(parte, todo, esperado):
    assert F.porcento(parte, todo) == esperado


def test_percentual_inteiro():
    assert (F.percentual_inteiro(60.1), F.percentual_inteiro(59.5), F.percentual_inteiro(None)) == (
        "60%", "60%", "não calculável")
    assert F.porcento(1, 0, se_vazio="—") == "—"


@pytest.mark.parametrize("valor, esperado", [
    (1.15, "1,2"),     # o float 1,15 é guardado como 1,1499...; lido pelo texto (115/100), sobe para 1,2
    (0.25, "0,3"),     # o 5 sobe (o round() do Python daria 0,2)
    (3.0, "3"),        # sem ",0"
    (8.75, "8,8"),
    (1234.56, "1.234,6"),
    (None, "não calculável"),
])
def test_decimal_curto_tem_no_maximo_uma_casa(valor, esperado):
    assert F.decimal_curto(valor) == esperado


@pytest.mark.parametrize("horas, esperado", [
    (0, "0 min"),
    (0.75, "45 min"),
    (0.999, "1 h"),            # 59,94 min arredondam para 60: já é 1 hora
    (7.5833, "7 h 35 min"),
    (9.999, "10 h"),           # a partir de 10 h, os minutos deixam de importar
    (31.4, "31 h"),
    (47.5, "2 dias"),          # 47,5 h arredondam para 48 h = 2 dias exatos
    (55, "2 dias e 7 h"),
    (None, "não calculável"),
])
def test_duracao_por_extenso_em_cada_faixa(horas, esperado):
    assert F.duracao(horas) == esperado


def test_datas_curtas_e_quando():
    sexta, sabado = date(2026, 3, 13), date(2026, 3, 7)
    assert (F.data_curta(sexta), F.dia_da_semana(sexta), F.dia_da_semana(sabado)) == (
        "13/03", "13/03 (sex)", "07/03 (sáb)")
    assert F.quando(sexta, time(10, 30)) == "13/03/2026 às 10:30"
    assert F.quando(sexta, None) == "13/03/2026, hora não registrada"


def test_plural():
    assert [F.plural(n, "ficha", "fichas") for n in (0, 1, 2, 1500)] == [
        "0 fichas", "1 ficha", "2 fichas", "1.500 fichas"]


def test_ordinal_e_numero_por_extenso_nas_mensagens_dos_alertas():
    # "na quinta tentativa" e "após cinco dias de busca"; números grandes ficam em algarismos.
    assert [F.ordinal(n) for n in (1, 5, 10, 11)] == ["primeira", "quinta", "décima", "11ª"]
    assert [F.por_extenso(n) for n in (0, 5, 10, 11, 1500)] == ["zero", "cinco", "dez", "11", "1.500"]
