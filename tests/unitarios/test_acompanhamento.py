"""
Testes dos números das telas Acompanhar produtividade e Operadores
(backend/services/acompanhamento.py, ADR-0021), com a base pequena de tests/fabricas.py
(base_de_acompanhamento, que descreve cada ficha). Cada teste mostra a conta esperada, feita à mão.

Resumo da base, de 02/03 (segunda) a 05/03 (quinta): F1 (Área 1) e F2 (urgente, Área 2)
encontradas por B1; F3 (urgente, Área 1) em busca; F4 (Área 2) não localizada (PER), depois de
B2 devolver; F5 (Área 1) encontrada sem buscador identificado. Quem registra é o líder L1.
Lembretes do cadastro: B2 de folga em 03/03; B3 entra em 05/03; L2 de férias em 04/03.
"""
from datetime import date

from backend.services import acompanhamento as A
from backend.services.tratamento import Periodo
from tests.fabricas import PERIODO, Linhas, base_de_acompanhamento

SEGUNDA, TERCA, QUARTA, QUINTA, SEXTA = (date(2026, 3, d) for d in (2, 3, 4, 5, 6))
SABADO = date(2026, 3, 7)
_base = base_de_acompanhamento


def test_ultimo_dia_com_registro():
    assert A.ultimo_dia_com_registro(_base()) == QUINTA
    sem_lancamentos = Linhas().base()
    assert A.ultimo_dia_com_registro(sem_lancamentos) == PERIODO.fim


# --- Dias dos gráficos --------------------------------------------------------------

def test_periodo_longo_mostra_so_os_dias_uteis_do_periodo():
    # 02/03 a 15/03: 10 dias úteis (o mínimo é 5), todos no período, sem dias de contexto.
    dias = A.dias_do_grafico(_base(), PERIODO)
    assert len(dias) == 10 and all(no_periodo for _, no_periodo in dias)
    assert (dias[0][0], dias[-1][0]) == (SEGUNDA, date(2026, 3, 13))


def test_periodo_curto_mostra_antes_os_dias_uteis_anteriores_apagados():
    # Só a quinta: faltam 4 dias para o mínimo de 5, mas a base só tem 3 dias úteis antes dela.
    dias = A.dias_do_grafico(_base(), Periodo(QUINTA, QUINTA))
    assert dias == [(SEGUNDA, False), (TERCA, False), (QUARTA, False), (QUINTA, True)]


def test_fim_de_semana_sozinho_mostra_a_semana_anterior_como_contexto():
    # Sábado não é dia útil e não tem lançamento válido (RN-005): os 5 dias são de contexto.
    dias = A.dias_do_grafico(_base(), Periodo(SABADO, SABADO))
    assert dias == [(d, False) for d in (SEGUNDA, TERCA, QUARTA, QUINTA, SEXTA)]


# --- Acompanhar produtividade -------------------------------------------------------

def test_situacao_das_fichas_no_fim_do_periodo():
    p = A.produtividade(_base(), PERIODO)
    # Encontradas: F1, F2 e F5. Não localizada: F4 (PER). Em busca: F3.
    assert (p.encontradas, p.nao_localizadas) == (3, 1)
    assert [f.id_ficha for f in p.em_busca] == ["F3"]
    # Urgentes: F2 (encontrada) e F3 (em busca).
    assert (p.urgentes, p.urgentes_em_busca) == (2, 1)


def test_quantas_buscas_cada_encontrada_levou():
    p = A.produtividade(_base(), PERIODO)
    # Dias de busca (regra 5): F1 1, F2 2 (segunda e terça), F5 1. A última faixa (5) junta as demais.
    assert p.encontradas_por_buscas == {1: 2, 2: 1, 3: 0, 4: 0, 5: 0}


def test_numeros_de_cada_dia_do_grafico():
    p = A.produtividade(_base(), PERIODO)
    por_dia = {d.dia: (d.encontradas, d.em_busca, d.buscas) for d in p.dias}
    # Segunda: F1 encontrada; F2 em busca no fim do dia (F3 ainda não existe); 2 buscas (B1 e B2).
    assert por_dia[SEGUNDA] == (1, 1, 2)
    # Terça: F2 encontrada; F3 em busca; 1 busca (B1, F2). A RED de F3 não é busca (não tem REC nem DEV).
    assert por_dia[TERCA] == (1, 1, 1)
    # Quarta: F4 vira não localizada (não conta como em busca); 1 busca (B2, F4).
    assert por_dia[QUARTA] == (0, 1, 1)
    # Quinta: F5 encontrada, sem buscador identificado, mas a busca existe.
    assert por_dia[QUINTA] == (1, 1, 1)
    assert por_dia[date(2026, 3, 13)] == (0, 1, 0)
    assert p.dias_uteis == 10


def test_buscas_semanas_e_buscas_sem_buscador():
    p = A.produtividade(_base(), PERIODO)
    assert (p.buscas, p.buscas_sem_buscador) == (5, 1)
    assert [n for _, n in p.semanas] == [3, 0]  # as 3 encontradas são da 1ª semana


def test_areas_somam_as_buscas_e_as_fichas_em_busca():
    # Área 1: F1 (B1) e F5 (sem buscador), as duas encontradas: 2 de 2; F3 está em busca lá.
    # Área 2: F2 na segunda (DEV), F2 na terça (encontrada), F4 (DEV): 1 de 3.
    areas = A.produtividade(_base(), PERIODO).areas
    assert areas == [A.ResumoArea("Área 1", 2, 2, 1), A.ResumoArea("Área 2", 3, 1, 0)]


def test_ficha_em_busca_conta_na_area_onde_foi_buscada_por_ultimo():
    # F6 foi buscada na Área 1 e devolvida; na terça, recomeçou na Área 2 e ficou em busca.
    # A Área 2 não tem busca no período, mas aparece por causa da ficha em busca.
    base = (Linhas()
            .add("2026-03-02", "08:30", "F6", "RED", "L1", "B1")
            .add("2026-03-02", "11:00", "F6", "DEV", "L1", "B1")
            .add("2026-03-03", "08:30", "F6", "RED", "L1", "B1", area="Área 2")
            .base())
    areas = A.produtividade(base, PERIODO).areas
    assert areas == [A.ResumoArea("Área 1", 1, 0, 0), A.ResumoArea("Área 2", 0, 0, 1)]


def test_periodo_de_um_dia_conta_so_o_dia_e_mostra_os_anteriores_como_contexto():
    p = A.produtividade(_base(), Periodo(QUINTA, QUINTA))
    # F1 e F2 foram encontradas antes, e o PER de F4 foi na quarta: só F5 conta.
    assert (p.encontradas, p.nao_localizadas, [f.id_ficha for f in p.em_busca]) == (1, 0, ["F3"])
    assert [(d.dia, d.no_periodo, d.encontradas) for d in p.dias] == [
        (SEGUNDA, False, 1), (TERCA, False, 1), (QUARTA, False, 0), (QUINTA, True, 1)]
    assert (p.dias_uteis, p.buscas, p.buscas_sem_buscador) == (1, 1, 1)


# --- Pessoas e equipes --------------------------------------------------------------

def test_resumo_por_pessoa():
    resumos = {r.id_colaborador: r for r in A.resumo_por_pessoa(_base(), PERIODO)}
    # B1: buscou F1 (segunda) e F2 (terça), e encontrou as duas. 10 dias disponíveis: 2 / 10 = 0,2.
    b1 = resumos["B1"]
    assert (b1.buscas, b1.encontradas, b1.registros, b1.dias_disponiveis, b1.buscas_por_dia) == (2, 2, 0, 10, 0.2)
    # B2: buscou F2 (segunda) e F4 (quarta), sem encontrar. Folga em 03/03: 9 dias; 2 / 9 = 0,22 -> 0,2.
    b2 = resumos["B2"]
    assert (b2.buscas, b2.encontradas, b2.dias_disponiveis, b2.buscas_por_dia, b2.ausencias) == (2, 0, 9, 0.2, 1)
    # B3 entra em 05/03: 7 dias disponíveis e nenhuma busca.
    assert (resumos["B3"].buscas, resumos["B3"].dias_disponiveis, resumos["B3"].buscas_por_dia) == (0, 7, 0.0)
    # Etapas registradas como responsável: L1, 11 lançamentos; CH, o PER.
    assert (resumos["L1"].registros, resumos["CH"].registros) == (11, 1)
    # Dias sem registro: L2 (9 dias disponíveis, férias em 04/03) e CH (10 dias, registrou só na quarta).
    assert (resumos["L2"].dias_sem_registro, resumos["L2"].ausencias, resumos["CH"].dias_sem_registro) == (9, 1, 9)


# --- Operador -----------------------------------------------------------------------

def test_operador_buscador_dia_a_dia():
    o = A.operador(_base(), "B1", PERIODO)
    por_dia = {d.dia: (d.buscas, d.encontradas, d.registros) for d in o.dias}
    assert (por_dia[SEGUNDA], por_dia[TERCA], por_dia[QUARTA]) == ((1, 1, 0), (1, 1, 0), (0, 0, 0))
    assert (o.resumo.buscas, o.resumo.encontradas, o.dias_uteis) == (2, 2, 10)


def test_operador_lider_conta_as_etapas_registradas_por_dia():
    o = A.operador(_base(), "L1", PERIODO)
    registros = {d.dia: d.registros for d in o.dias if d.registros}
    assert registros == {SEGUNDA: 4, TERCA: 3, QUARTA: 2, QUINTA: 2}
    assert o.resumo.registros == 11


def test_operador_num_periodo_curto_tem_dias_de_contexto():
    o = A.operador(_base(), "B2", Periodo(QUARTA, QUARTA))
    assert [(d.dia, d.no_periodo, d.buscas) for d in o.dias] == [
        (SEGUNDA, False, 1), (TERCA, False, 0), (QUARTA, True, 1)]
    # O resumo é só do período: a busca de segunda é contexto do gráfico, não entra na conta.
    assert (o.resumo.buscas, o.dias_uteis) == (1, 1)
