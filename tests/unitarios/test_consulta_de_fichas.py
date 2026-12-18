"""
Testes da tela Fichas (backend/services/consulta_de_fichas.py, ADR-0021 e ADR-0023), com a base
pequena de tests/fabricas.py. A situação vem do percurso de cada ficha (percurso.py): no fim do
período ou no fim de um dia escolhido.

Base dos testes (_base):
- F1: encontrada por B1 em 02/03 às 10:00;
- F2 (urgente): em busca no fim do período;
- F3: dada como não localizada (PER do chefe CH);
- F4: encontrada em 03/03, sem buscador identificado (RN-019);
- F5: encontrada por B2 em 04/03, mas o REC não tem hora (RN-020: a hora fica desconhecida);
- F6: só tem um lançamento num sábado, descartado (RN-005): não aparece.
"""
from datetime import date, time

from backend.services import consulta_de_fichas as C
from backend.services.fichas import EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA
from tests.fabricas import Linhas


def _base():
    return (Linhas()
            .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
            .add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme")
            .add("2026-03-02", "09:00", "F2", "RED", "L1", "B2", prioridade="URGENTE")
            .add("2026-03-02", "09:30", "F3", "RED", "L1", "B1")
            .add("2026-03-02", "11:00", "F3", "DEV", "L1", "B1")
            .add("2026-03-02", "16:00", "F3", "PER", "CH")
            .add("2026-03-03", "08:30", "F4", "RED", "L1", "")
            .add("2026-03-03", "10:00", "F4", "REC", "L1", "", resultado="conforme")
            .add("2026-03-04", "08:30", "F5", "RED", "L1", "B2")
            .add("2026-03-04", "", "F5", "REC", "L1", "B2", resultado="conforme")
            .add("2026-03-07", "09:00", "F6", "RED", "L1", "B1")
            .base())


def _por_id():
    return {f.id_ficha: f for f in C.consultar_fichas(_base())}


def test_lista_todas_as_fichas_validas_em_ordem_de_numero():
    assert [f.id_ficha for f in C.consultar_fichas(_base())] == ["F1", "F2", "F3", "F4", "F5"]


def test_ficha_encontrada_mostra_quando_e_quem_encontrou():
    f1 = _por_id()["F1"]
    assert (f1.situacao, f1.encontrada, f1.em_busca, f1.nao_localizada) == (ENCONTRADA, True, False, False)
    assert (f1.data_achado, f1.hora_achado) == (date(2026, 3, 2), time(10, 0))
    assert (f1.quem_encontrou, f1.nome_de_quem_encontrou) == ("B1", "Pessoa B1")


def test_fichas_nao_encontradas_separam_em_busca_e_nao_localizada():
    fichas = _por_id()
    f2, f3 = fichas["F2"], fichas["F3"]
    assert (f2.situacao, f2.em_busca, f2.urgente) == (EM_ABERTO, True, True)
    assert (f3.situacao, f3.nao_localizada, f3.urgente) == (NAO_LOCALIZADA, True, False)
    for f in (f2, f3):
        assert (f.encontrada, f.data_achado, f.hora_achado, f.quem_encontrou) == (False, None, None, None)


def test_encontrada_sem_buscador_identificado_nao_tem_nome():
    f4 = _por_id()["F4"]
    assert f4.encontrada and f4.data_achado == date(2026, 3, 3)
    assert (f4.quem_encontrou, f4.nome_de_quem_encontrou) == (None, None)


def test_encontrada_com_rec_sem_hora_tem_so_a_data():
    f5 = _por_id()["F5"]
    assert (f5.data_achado, f5.hora_achado, f5.quem_encontrou) == (date(2026, 3, 4), None, "B2")


def test_filtrar_por_situacao():
    # ADR-0023: pendente (volta para a fila) e não encontrada (busca encerrada) ficam em abas separadas.
    fichas = C.consultar_fichas(_base())
    assert [f.id_ficha for f in C.filtrar(fichas, C.ENCONTRADAS, None)] == ["F1", "F4", "F5"]
    assert [f.id_ficha for f in C.filtrar(fichas, C.PENDENTES, None)] == ["F2"]
    assert [f.id_ficha for f in C.filtrar(fichas, C.NAO_ENCONTRADAS, None)] == ["F3"]
    assert C.filtrar(fichas, C.NO_LIMITE, None) == []
    assert C.filtrar(fichas, None, None) == fichas


def test_busca_pelo_numero_ignora_maiusculas_e_espacos_e_combina_com_a_situacao():
    fichas = C.consultar_fichas(_base())
    assert [f.id_ficha for f in C.filtrar(fichas, None, " f2 ")] == ["F2"]
    assert [f.id_ficha for f in C.filtrar(fichas, C.ENCONTRADAS, "f2")] == []
    assert [f.id_ficha for f in C.filtrar(fichas, C.PENDENTES, "F")] == ["F2"]
    assert C.filtrar(fichas, None, "X99") == []


# --- Um dia escolhido (ADR-0023) -----------------------------------------------------

def _base_de_uma_semana():
    """
    Fichas de 02/03 (segunda) a 06/03 (sexta):
    - G1: distribuída em 02/03; buscada em 02/03 e 03/03 sem achar; encontrada em 04/03 por B2;
    - G2 (urgente): distribuída em 03/03 e buscada no mesmo dia; não buscada em 04/03 (parada na fila);
    - G3: distribuída em 04/03, sem busca no dia;
    - em 05/03 ninguém registrou nada (pode ter sido feriado); em 06/03, G2 é buscada de novo.
    """
    return (Linhas()
            .add("2026-03-02", "08:00", "G1", "DIS", "CH")
            .add("2026-03-02", "08:30", "G1", "RED", "L1", "B1")
            .add("2026-03-02", "16:30", "G1", "DEV", "L1", "B1")
            .add("2026-03-03", "08:30", "G1", "RED", "L1", "B1")
            .add("2026-03-03", "16:30", "G1", "DEV", "L1", "B1")
            .add("2026-03-04", "08:30", "G1", "RED", "L1", "B2")
            .add("2026-03-04", "10:00", "G1", "REC", "L1", "B2", resultado="conforme")
            .add("2026-03-03", "08:00", "G2", "DIS", "CH", prioridade="URGENTE")
            .add("2026-03-03", "08:30", "G2", "RED", "L1", "B1", prioridade="URGENTE")
            .add("2026-03-03", "16:30", "G2", "DEV", "L1", "B1", prioridade="URGENTE")
            .add("2026-03-04", "14:00", "G3", "DIS", "CH")
            .add("2026-03-06", "08:30", "G2", "RED", "L1", "B2", prioridade="URGENTE")
            .add("2026-03-06", "16:30", "G2", "DEV", "L1", "B2", prioridade="URGENTE")
            .base())


def _do_dia(base, dia):
    return {x.ficha.id_ficha: x for x in C.fichas_do_dia(C.consultar_fichas(base, dia), dia,
                                                          dia in C.dias_com_lancamento(base))}


def test_dias_com_lancamento_nao_inventam_dias_de_trabalho():
    assert C.dias_com_lancamento(_base_de_uma_semana()) == [date(2026, 3, 2), date(2026, 3, 3), date(2026, 3, 4),
                                                            date(2026, 3, 6)]


def test_dia_mostra_distribuidas_e_buscadas_com_a_situacao_no_fim_do_dia():
    base = _base_de_uma_semana()
    dia = _do_dia(base, date(2026, 3, 3))
    assert sorted(dia) == ["G1", "G2"]
    g1, g2 = dia["G1"], dia["G2"]
    assert (g1.distribuida_no_dia, g1.busca.numero, g1.ficha.em_busca) == (False, 2, True)   # 2ª tentativa, na fila
    assert (g2.distribuida_no_dia, g2.busca.numero, g2.ficha.urgente) == (True, 1, True)
    assert g1.ficha.percurso.distribuida_em == date(2026, 3, 2)                               # a data da DIS, à parte


def test_dia_seguinte_mostra_o_achado_a_ficha_parada_e_a_recem_distribuida():
    dia = _do_dia(_base_de_uma_semana(), date(2026, 3, 4))
    assert sorted(dia) == ["G1", "G2", "G3"]
    assert dia["G1"].ficha.encontrada and dia["G1"].encerrada_no_dia and dia["G1"].busca.numero == 3
    assert dia["G1"].ficha.data_achado == date(2026, 3, 4) and dia["G1"].ficha.quem_encontrou == "B2"
    assert dia["G2"].sem_busca and dia["G2"].busca is None and dia["G2"].ficha.tentativas == 1
    assert dia["G3"].distribuida_no_dia and not dia["G3"].sem_busca and dia["G3"].ficha.tentativas == 0


def test_dia_sem_nenhum_lancamento_nao_marca_ficha_sem_busca():
    # 05/03: nenhum lançamento no núcleo. G2 e G3 continuam na fila, mas o dia não é contado contra elas.
    base = _base_de_uma_semana()
    assert _do_dia(base, date(2026, 3, 5)) == {}
    assert C.resumo_do_dia(C.consultar_fichas(base, date(2026, 3, 5)), date(2026, 3, 5)).na_fila == 2
    # Em 06/03, G2 volta a ser buscada: é a 2ª tentativa, e não a 3ª (05/03 não conta).
    assert _do_dia(base, date(2026, 3, 6))["G2"].busca.numero == 2


def test_resumo_do_dia():
    base = _base_de_uma_semana()
    r = C.resumo_do_dia(C.consultar_fichas(base, date(2026, 3, 4)), date(2026, 3, 4))
    assert (r.distribuidas, r.buscadas, r.encontradas, r.encerradas_sem_localizacao, r.na_fila,
            r.buscas_apos_encerramento) == (1, 1, 1, 0, 2, 0)


def test_filtrar_as_fichas_do_dia_pela_aba_e_pelo_numero():
    do_dia = list(_do_dia(_base_de_uma_semana(), date(2026, 3, 4)).values())
    assert [x.ficha.id_ficha for x in C.filtrar(do_dia, C.PENDENTES, None)] == ["G2", "G3"]
    assert [x.ficha.id_ficha for x in C.filtrar(do_dia, C.ENCONTRADAS, "g1")] == ["G1"]
