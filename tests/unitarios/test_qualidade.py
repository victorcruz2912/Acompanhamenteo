"""
Testes da tela Qualidade dos dados (backend/services/qualidade.py, ADR-0024).

A base é montada com as fábricas (tests/fabricas.py): cada linha tem um problema conhecido, e o
teste confere o que a tela mostra sobre ela. A tela não recalcula nada: ela mostra as
ocorrências que o tratamento gravou (ADR-0011).
"""
import re
from pathlib import Path

import pytest

from backend.config import parametros as P
from backend.services import qualidade as Q
from tests.fabricas import Linhas

RAIZ = Path(__file__).resolve().parents[2]


def _base():
    """Uma linha para cada caso. As linhas do arquivo começam na 2 (a 1 é o cabeçalho)."""
    return (Linhas()
            .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")                         # 2: sem problema
            .add("2026-03-02", "10:00", "F1", "rec", "L1", "B1", resultado="conforme")   # 3: RN-001, corrigido
            .add("02/03/2026", "08:30", "F2", "RED", "L1", "B2")                         # 4: RN-002, corrigido
            .add("2026-03-07", "09:00", "F3", "RED", "L1", "B1")                         # 5: RN-005, sábado
            .add("2026-03-03", "08:30", "F4", "RED", "L1", "B1")                         # 6: sem problema
            .add("2026-03-03", "10:00", "F4", "REC", "L1", "B2", resultado="conforme")   # 7: RN-019, B2 de folga
            .add("2026-03-04", "08:30", "F5", "RED", "CH", "B1")                         # 8: RN-017, cobertura
            .add("2026-03-06", "", "F6", "RED", "L1", "B1")                              # 9: RN-020, sem hora
            .add("2026-03-09", "08:30", "", "RED", "L1", "B1")                           # 10: RN-024, sem ficha
            .base())


@pytest.fixture(scope="module")
def base():
    return _base()


def _tela(base, grupo=None, regra=None, procura=None, ver_ausencias=True):
    return Q.tela_de_qualidade(base, None, grupo, regra, procura, ver_ausencias)


def _por_linha(registros):
    return {r.linha: r for r in registros}


# --- O que foi feito com cada registro ---

@pytest.mark.parametrize("acao, grupo", [
    ("descartado", Q.DESCARTADOS),
    ("imputado", Q.SINALIZADOS), ("inferido", Q.SINALIZADOS), ("sinalizado", Q.SINALIZADOS),
    ("inserido", Q.SINALIZADOS),
    ("corrigido", Q.CORRIGIDOS),
    ("cobertura", Q.VALIDOS),
])
def test_cada_acao_cai_em_uma_aba(acao, grupo):
    assert Q.grupo_da_acao(acao) == grupo


def test_toda_acao_do_tratamento_tem_um_nome_na_tela():
    assert set(Q.ACOES) == set(P.ACOES_DE_OCORRENCIA)


def test_toda_regra_do_tratamento_esta_explicada_na_tela():
    """Uma regra nova no tratamento precisa entrar em REGRAS; uma regra retirada sai de lá."""
    fonte = (RAIZ / "backend" / "services" / "tratamento.py").read_text(encoding="utf-8")
    assert set(re.findall(r'"(RN-\d{3})"', fonte)) == set(Q.REGRAS)


def test_um_registro_por_regra_aplicada_na_ordem_da_planilha(base):
    registros = Q.registros_tratados(base, ver_ausencias=True)
    assert [(r.linha, r.regra) for r in registros] == [
        (3, "RN-001"), (4, "RN-002"), (5, "RN-005"), (7, "RN-019"), (8, "RN-017"), (9, "RN-020"), (10, "RN-024")]


def test_mostra_o_valor_que_veio_e_o_valor_usado(base):
    r = _por_linha(Q.registros_tratados(base, ver_ausencias=True))
    assert (r[3].campo, r[3].na_planilha, r[3].usado, r[3].acao) == ("codigo_atividade", "rec", "REC", "Corrigido")
    assert (r[4].campo, r[4].na_planilha, r[4].usado) == ("data", "02/03/2026", "2026-03-02")
    assert (r[7].campo, r[7].na_planilha, r[7].usado, r[7].acao) == ("id_buscador", "B2", "B1", "Crédito corrigido")
    assert (r[9].campo, r[9].usado, r[9].acao) == ("hora", "08:30", "Hora completada")


def test_descartado_fica_fora_dos_calculos_e_mostra_o_motivo(base):
    r = _por_linha(Q.registros_tratados(base, ver_ausencias=True))
    assert (r[5].grupo, r[5].usado, r[5].data) == (Q.DESCARTADOS, "fora dos cálculos", "07/03/2026")
    assert "fim de semana" in r[5].motivo
    assert (r[10].ficha, r[10].usado) == ("sem número", "fora dos cálculos")


def test_id_repetido_continua_valendo_com_a_chave_do_sistema():
    """RN-010: os dois registros ficam; o id_lancamento repetido deixa de ser a chave."""
    base = (Linhas()
            .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1", id_lancamento=7)
            .add("2026-03-02", "08:30", "F2", "RED", "L1", "B2", id_lancamento=7)
            .base())
    registros = Q.registros_tratados(base, ver_ausencias=True)
    assert [(r.linha, r.regra, r.na_planilha, r.usado, r.grupo) for r in registros] == [
        (2, "RN-010", "7", "chave própria do sistema", Q.SINALIZADOS),
        (3, "RN-010", "7", "chave própria do sistema", Q.SINALIZADOS)]


def test_problema_e_explicado_pela_regra(base):
    r = _por_linha(Q.registros_tratados(base, ver_ausencias=True))
    assert r[5].problema == Q.REGRAS["RN-005"][0]


def test_cobertura_do_chefe_e_situacao_valida_e_nao_problema(base):
    r = _por_linha(Q.registros_tratados(base, ver_ausencias=True))
    assert (r[8].grupo, r[8].acao) == (Q.VALIDOS, "Cobertura (válido)")


def test_registro_inserido_pelo_tratamento_vem_depois_das_linhas_da_planilha():
    """RN-021: o REC no segundo dia sem a RED daquele dia ganha uma RED inserida (ADR-0012)."""
    base = (Linhas()
            .add("2026-03-04", "08:30", "F1", "RED", "L1", "B1")
            .add("2026-03-04", "16:00", "F1", "DEV", "L1", "B1")
            .add("2026-03-05", "09:16", "F1", "REC", "L1", "B1", resultado="conforme")
            .base())
    registros = Q.registros_tratados(base, ver_ausencias=True)
    inserido = registros[-1]
    assert (inserido.linha, inserido.regra, inserido.grupo) == (None, "RN-021", Q.SINALIZADOS)
    assert inserido.para_csv()[0] == "inserido pelo tratamento"


# --- Privacidade (ADR-0018) ---

def test_sem_permissao_o_tipo_da_ausencia_sai_do_motivo(base):
    gestor = _por_linha(Q.registros_tratados(base, ver_ausencias=True))
    consulta = _por_linha(Q.registros_tratados(base, ver_ausencias=False))
    assert "B2 estava ausente (folga) em 03/03/2026" in gestor[7].motivo
    assert "B2 estava ausente em 03/03/2026" in consulta[7].motivo and "folga" not in consulta[7].motivo


def test_quem_estava_ausente_continua_no_motivo(base):
    """Só o tipo da ausência é restrito; o nome de quem faltou não (ADR-0018)."""
    consulta = _por_linha(Q.registros_tratados(base, ver_ausencias=False))
    assert "ausente (L2)" in consulta[8].motivo


@pytest.mark.parametrize("texto, esperado", [
    ("C02 estava ausente (férias) em 05/03/2026", "C02 estava ausente em 05/03/2026"),
    ("Líder de equipe ausente (C07) — regra 4", "Líder de equipe ausente (C07) — regra 4"),
    ("sem ausência", "sem ausência"),
])
def test_sem_tipo_de_ausencia(texto, esperado):
    assert Q.sem_tipo_de_ausencia(texto) == esperado


# --- A tela: resumo, regras, abas e filtros ---

def test_resumo_conta_cada_linha_uma_vez(base):
    resumo = {d.rotulo: d.valor for d in _tela(base).resumo}
    assert resumo == {"Linhas na planilha": "9", "Com algum problema": "6", "Descartadas": "2",
                      "Sinalizadas": "2", "Corrigidas": "2", "Inseridas": "0"}


def test_aba_problemas_nao_mostra_as_situacoes_validas(base):
    tela = _tela(base)
    assert [r.linha for r in tela.registros] == [3, 4, 5, 7, 9, 10]
    assert {a.filtro: a.quantidade for a in tela.abas} == {
        None: "6", Q.DESCARTADOS: "2", Q.SINALIZADOS: "2", Q.CORRIGIDOS: "2", Q.VALIDOS: "1"}
    assert [a.atual for a in tela.abas] == [True, False, False, False, False]
    assert tela.contagem == "Mostrando 6 registros de 7"


@pytest.mark.parametrize("grupo, linhas", [
    (Q.DESCARTADOS, [5, 10]), (Q.SINALIZADOS, [7, 9]), (Q.CORRIGIDOS, [3, 4]), (Q.VALIDOS, [8]),
])
def test_cada_aba_mostra_o_seu_grupo(base, grupo, linhas):
    assert [r.linha for r in _tela(base, grupo=grupo).registros] == linhas


def test_tabela_de_regras_leva_a_aba_certa(base):
    regras = {r.regra: r for r in _tela(base, regra="RN-017").regras}
    assert set(regras) == {"RN-001", "RN-002", "RN-005", "RN-017", "RN-019", "RN-020", "RN-024"}
    assert regras["RN-017"].grupo_do_link == Q.VALIDOS and regras["RN-017"].atual
    assert regras["RN-005"].grupo_do_link is None and not regras["RN-005"].atual
    assert regras["RN-005"].registros == "1"


def test_filtro_por_regra(base):
    tela = _tela(base, regra="RN-019")
    assert [(r.linha, r.regra) for r in tela.registros] == [(7, "RN-019")]
    assert [o.valor for o in tela.opcoes_de_regra if o.atual] == ["RN-019"]


@pytest.mark.parametrize("procura, linhas", [("f4", [7]), ("10", [10]), ("F", [3, 4, 5, 7, 9]), ("X9", [])])
def test_procura_pela_ficha_ou_pela_linha(base, procura, linhas):
    assert [r.linha for r in _tela(base, procura=procura).registros] == linhas


def test_filtro_sem_resultado_explica(base):
    tela = _tela(base, procura="X9")
    assert tela.registros == [] and tela.sem_registros == "Nenhum registro com esse filtro."


def test_aba_desconhecida_e_recusada(base):
    with pytest.raises(Q.GrupoInvalido, match="Aba desconhecida"):
        _tela(base, grupo="apagados")


def test_planilha_sem_problemas():
    base = Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1").base()
    tela = _tela(base)
    assert tela.regras == [] and tela.registros == [] and tela.contagem == "Mostrando 0 registros de 0"
    assert tela.sem_registros.startswith("Nenhum registro nesta aba")


# --- CSV ---

def test_csv_tem_todos_os_registros_de_todas_as_abas(base):
    texto = Q.csv_da_qualidade(base, ver_ausencias=True)
    linhas = texto.lstrip("﻿").strip().splitlines()
    assert linhas[0] == ";".join(Q.CABECALHO_DO_CSV)
    assert len(linhas) == 1 + len(Q.registros_tratados(base, ver_ausencias=True))
    assert "Cobertura (válido)" in texto                       # inclusive as situações válidas


def test_csv_sem_permissao_tambem_esconde_o_tipo_da_ausencia(base):
    assert "folga" not in Q.csv_da_qualidade(base, ver_ausencias=False)
