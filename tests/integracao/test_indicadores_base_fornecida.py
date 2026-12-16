"""
Indicadores da base fornecida pela comissão: resultado ESPERADO x resultado OBTIDO (sem banco).

De onde vêm os valores esperados:
- contagens (perguntas 1, 2, 4, 7 e 8): conferidas na análise da base (docs/tratamento-dos-dados.md);
- horas (perguntas 5 e 6): conferidas por um segundo cálculo, feito de outro jeito (minuto a
  minuto: "quem estava com esta ficha neste minuto?"), e não pelo código testado aqui.
Se uma mudança nas regras alterar algum número, o teste aponta qual.
"""
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from backend.services.importacao_service import processar
from backend.services.indicadores import BUSCADOR, RESPONSAVEL
from backend.services.indicadores_service import IndicadoresService

PASTA = Path(__file__).resolve().parents[2] / "database" / "dados"
SEMANA_1 = (date(2026, 3, 2), date(2026, 3, 8))
SEMANA_2 = (date(2026, 3, 9), date(2026, 3, 15))


class RepositorioDosCSVs:
    def carregar_base(self):
        return processar(PASTA)[0]


@pytest.fixture(scope="module")
def servico():
    return IndicadoresService(RepositorioDosCSVs())


def _linha(linhas, pessoa, papel, atividade):
    return next(x for x in linhas if (x.id_colaborador, x.papel, x.atividade) == (pessoa, papel, atividade))


# --- Pergunta 1 -------------------------------------------------------------
def test_p1_producao_por_pessoa_e_semana(servico):
    producao = servico.producao()
    c03 = _linha(producao, "C03", BUSCADOR, "REC conforme")
    assert (c03.total, c03.por_semana, c03.horas_disponiveis) == (19, {1: 11, 2: 8}, 64.0)
    c11 = _linha(producao, "C11", RESPONSAVEL, "DIS")
    assert (c11.total, c11.por_semana) == (98, {1: 51, 2: 47})


def test_p1_totais_por_papel(servico):
    totais = Counter()
    for x in servico.producao():
        totais[(x.papel, x.atividade)] += x.total
    assert totais[(BUSCADOR, "RED")] == 213        # inclui a RED inserida (F00035)
    assert totais[(RESPONSAVEL, "RED")] == 212     # a RED inserida não foi registrada por ninguém
    assert totais[(BUSCADOR, "REC conforme")] == 80
    assert totais[(RESPONSAVEL, "ENC")] == 78      # 79 ENC; o da F00080 (C10 de férias) fica sem crédito


# --- Pergunta 2 -------------------------------------------------------------
def test_p2_semana_2_x_semana_1(servico):
    comparacao = servico.comparacao()
    por_pessoa = {(x.grupo, x.papel, x.atividade): x for x in comparacao.por_pessoa}
    c04 = por_pessoa[("C04", BUSCADOR, "REC conforme")]   # entrou em 05/03: 2 dias na semana 1
    assert (c04.quantidade_referencia, c04.quantidade_comparada) == (2, 5)
    assert (c04.horas_referencia, c04.horas_comparada, c04.variacao_percentual) == (16.0, 32.0, 25.0)
    c06 = por_pessoa[("C06", BUSCADOR, "REC conforme")]
    assert (c06.quantidade_referencia, c06.quantidade_comparada, c06.variacao_percentual) == (2, 9, 350.0)
    assert por_pessoa[("C09", BUSCADOR, "REC conforme")].variacao_percentual is None  # 0 na semana 1
    grupo = next(x for x in comparacao.por_funcao if (x.grupo, x.papel, x.atividade) == ("Buscador", BUSCADOR, "REC conforme"))
    assert (grupo.quantidade_referencia, grupo.quantidade_comparada) == (36, 36)
    assert (grupo.horas_referencia, grupo.horas_comparada, grupo.variacao_percentual) == (240.0, 256.0, -6.3)


# --- Pergunta 3 (ADR-0016 e ADR-0017) ---------------------------------------
# Valores conferidos por um cálculo independente (contagem dos REC e DEV de cada buscador por
# área, direto da base tratada, com a taxa dos colegas = totais da área menos a pessoa), e não
# pelo disparidade.py.
def test_p3_taxas_das_areas(servico):
    d = servico.disparidade()
    assert [(t.area, t.tentativas, t.encontradas, t.taxa_percentual) for t in d.taxas_por_area] == [
        ("Área 1", 57, 41, 71.9), ("Área 2", 135, 31, 23.0)]
    assert (d.aviso_do_grupo, d.tentativas_sem_buscador) == (None, 0)


def test_p3_periodo_inteiro(servico):
    # C03: 18 tentativas na Área 1 (16 encontradas) e 6 na Área 2 (3 encontradas).
    # Colegas: Área 1 = (57 - 18) t, (41 - 16) e = 25/39; Área 2 = (135 - 6) t, (31 - 3) e = 28/129.
    # Esperadas = 18 × 25/39 + 6 × 28/129 = 12,8; razão = 19 ÷ 12,84 = 1,48 -> acima (>= 1,40).
    d = servico.disparidade()
    resultado = {p.id_colaborador: (p.situacao, p.tentativas, p.encontradas, p.esperadas, p.razao) for p in d.pessoas}
    assert resultado == {
        "C01": ("abaixo do padrão", 19, 3, 7.2, 0.42),
        "C02": ("dentro do padrão", 20, 7, 7.6, 0.92),
        "C03": ("acima do padrão", 24, 19, 12.8, 1.48),
        "C04": ("dentro do padrão", 14, 7, 6.1, 1.15),
        "C05": ("dentro do padrão", 27, 9, 8.0, 1.12),
        "C06": ("dentro do padrão", 35, 11, 8.0, 1.38),
        "C07": ("dentro do padrão", 34, 13, 13.2, 0.98),
        "C08": ("abaixo do padrão", 19, 3, 7.2, 0.41),
        "C09": ("fora da comparação", 9, 5, None, None),
        "C10": ("fora da comparação", 4, 3, None, None),
        "C11": ("fora da comparação", 0, 0, None, None),
    }
    assert [p.id_colaborador for p in d.sinalizadas] == ["C01", "C03", "C08"]


def test_p3_semana_2_tem_pessoas_sem_dados_suficientes(servico):
    d = servico.disparidade(*SEMANA_2)
    resultado = {p.id_colaborador: (p.situacao, p.tentativas, p.razao) for p in d.pessoas if p.funcao == "Buscador"}
    assert resultado == {
        "C01": ("dados insuficientes", 8, None),
        "C02": ("dados insuficientes", 7, None),
        "C03": ("acima do padrão", 11, 1.62),
        "C04": ("dados insuficientes", 7, None),
        "C05": ("dentro do padrão", 10, 1.29),
        "C06": ("acima do padrão", 23, 1.81),
        "C07": ("dentro do padrão", 22, 0.84),
        "C08": ("dados insuficientes", 7, None),
    }


# --- Pergunta 4 -------------------------------------------------------------
def test_p4_qualidade_da_base(servico):
    q = servico.qualidade()
    assert (q.linhas_do_arquivo, q.linhas_com_problema, q.percentual_com_problema) == (695, 40, 5.8)
    assert (q.descartadas, q.sinalizadas, q.corrigidas, q.registros_inseridos) == (15, 16, 9, 1)
    assert q.linhas_so_com_situacao_valida == 78  # coberturas do chefe (RN-017)
    assert q.avisos_do_cadastro == []


# --- Perguntas 5 e 6 ----------------------------------------------------------
HORAS_EM_BUSCA = {  # pessoa: (horas disponíveis, horas em busca, %)
    "C01": (64.0, 56.0, 87.5), "C02": (64.0, 43.38, 67.8), "C03": (64.0, 49.5, 77.3),
    "C04": (48.0, 33.77, 70.3), "C05": (64.0, 53.62, 83.8), "C06": (64.0, 56.0, 87.5),
    "C07": (64.0, 44.03, 68.8), "C08": (64.0, 54.93, 85.8), "C09": (80.0, 22.32, 27.9),
    "C10": (56.0, 14.05, 25.1), "C11": (80.0, 0.0, 0.0),
}


def test_p5_jornada_registrada_em_busca_por_pessoa(servico):
    obtido = {p.id_colaborador: (p.horas_disponiveis, p.horas_em_busca, p.percentual_em_busca)
              for p in servico.jornada().por_pessoa}
    assert obtido == HORAS_EM_BUSCA


def test_p5_totais(servico):
    jornada = servico.jornada()
    buscadores = next(t for t in jornada.por_funcao if t.grupo == "Buscador")
    assert (buscadores.horas_disponiveis, buscadores.horas_em_busca, buscadores.percentual_em_busca) == (496.0, 391.23, 78.9)
    assert (jornada.equipe.horas_disponiveis, jornada.equipe.horas_em_busca, jornada.equipe.percentual_em_busca) == (712.0, 427.6, 60.1)
    # Buscas sem hora conhecida (F00097; repasse sem hora da F00077): ficam fora das horas e são contadas.
    assert {p.id_colaborador: p.buscas_indeterminadas for p in jornada.por_pessoa if p.buscas_indeterminadas} == {
        "C01": 1, "C03": 1, "C04": 1}


def test_p6_distribuicao_das_horas_da_equipe(servico):
    equipe = servico.jornada().equipe
    assert equipe.horas_por_fechamento == {"rec_conforme": 119.7, "rec_divergente": 1.74, "rec_sem_resultado": 0.0,
                                           "dev": 298.84, "repasse": 7.33}
    assert equipe.distribuicao_percentual == {"rec_conforme": 16.8, "rec_divergente": 0.2, "rec_sem_resultado": 0.0,
                                              "dev": 42.0, "repasse": 1.0, "sem_busca_registrada": 39.9}


# --- Pergunta 7 -------------------------------------------------------------
def test_p7_dias_sem_registro_e_sem_ausencia(servico):
    assert [(d.data, d.id_colaborador) for d in servico.dias_sem_registro()] == [
        (date(2026, 3, 10), "C02"), (date(2026, 3, 11), "C07")]


# --- Pergunta 8 e tempo de busca (ADR-0010) -------------------------------------
def test_p8_periodo_inteiro(servico):
    s = servico.solicitacoes()
    assert (s.atendidas, s.atendidas_comunicadas, s.nao_atendidas, s.em_aberto) == (80, 80, 6, 12)
    assert (s.tempo_medio_encontradas_h, s.encontradas_com_tempo) == (30.95, 79)  # F00097: tempo indeterminado
    assert (s.tempo_medio_com_em_aberto_h, s.em_aberto_com_tempo) == (39.46, 12)


@pytest.mark.parametrize("semana, esperado", [
    (SEMANA_1, (38, 0, 13)),   # no fim da semana 1, 13 fichas estavam em aberto
    (SEMANA_2, (42, 6, 12)),   # 80 - 38 = 42 atendidas na semana 2
])
def test_p8_por_semana(servico, semana, esperado):
    s = servico.solicitacoes(*semana)
    assert (s.atendidas, s.nao_atendidas, s.em_aberto) == esperado