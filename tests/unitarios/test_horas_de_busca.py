"""
Testes das horas de busca (backend/services/horas_de_busca.py): perguntas 5 e 6.

Cada caso foi calculado à mão; o cálculo está no comentário de cada teste.
Almoço no cadastro de teste: B1 às 11:00; B2 e B3 às 12:00 (1 hora).
"""
from datetime import date, time
from fractions import Fraction

from backend.services.horas_de_busca import (
    DEVOLUCAO, FECHAMENTOS, REC_CONFORME, REC_DIVERGENTE, REC_SEM_RESULTADO, REPASSE, IntervaloDeBusca,
    horas_por_dia, montar_intervalos,
)
from tests.fabricas import Linhas, cadastro

DIA = date(2026, 3, 2)


def _horas(linhas: Linhas):
    intervalos, indeterminadas = montar_intervalos(linhas.tratar().lancamentos)
    return horas_por_dia(intervalos, cadastro()), indeterminadas


def _minutos(resultado, pessoa):
    dia = resultado[(pessoa, DIA)]
    return dia.em_busca, {f: v for f, v in dia.por_fechamento.items() if v}


def test_uma_ficha_encontrada():
    # 08:30 -> 10:00 = 90 min, encerrada por REC conforme
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme"))
    resultado, indeterminadas = _horas(l)
    assert _minutos(resultado, "B1") == (90, {REC_CONFORME: 90})
    assert indeterminadas == []


def test_duas_fichas_ao_mesmo_tempo_contam_uma_vez_e_o_almoco_nao_conta():
    # União: 08:30 -> 16:30 = 480 min, menos o almoço (11:00-12:00) = 420 min = 7 h.
    # Divisão: 08:30-10:30 (120 min) com 2 fichas: 60 para cada.
    #          10:30-11:00 e 12:00-16:30 (300 min) só com F2.
    # F1 (REC conforme) = 60; F2 (DEV) = 60 + 300 = 360. Soma = 420.
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "08:30", "F2", "RED", "L1", "B1")
         .add("2026-03-02", "10:30", "F1", "REC", "L1", "B1", resultado="conforme")
         .add("2026-03-02", "16:30", "F2", "DEV", "L1", "B1"))
    resultado, _ = _horas(l)
    assert _minutos(resultado, "B1") == (420, {REC_CONFORME: 60, DEVOLUCAO: 360})


def test_repasse_encerra_a_busca_de_um_e_inicia_a_do_outro():
    # B1: 08:30 -> 12:30 = 240, menos o almoço 11:00-12:00 = 180 min (repasse).
    # B2: 12:30 -> 16:30 = 240, menos 12:30-13:00 do almoço dele = 210 min (DEV).
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "12:30", "F1", "RED", "L1", "B2", observacao="ficha repassada no meio do dia")
         .add("2026-03-02", "16:30", "F1", "DEV", "L1", "B2"))
    resultado, _ = _horas(l)
    assert _minutos(resultado, "B1") == (180, {REPASSE: 180})
    assert _minutos(resultado, "B2") == (210, {DEVOLUCAO: 210})


def test_rec_divergente_seguido_de_nova_red():
    # B1: 08:30 -> 10:00 = 90 min (REC divergente).
    # B2: 10:30 -> 16:30 = 360, menos o almoço 12:00-13:00 = 300 min (DEV).
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="divergente")
         .add("2026-03-02", "10:30", "F1", "RED", "L1", "B2")
         .add("2026-03-02", "16:30", "F1", "DEV", "L1", "B2"))
    resultado, _ = _horas(l)
    assert _minutos(resultado, "B1") == (90, {REC_DIVERGENTE: 90})
    assert _minutos(resultado, "B2") == (300, {DEVOLUCAO: 300})


def test_tempo_sem_nenhuma_ficha_nao_conta():
    # F1: 08:30 -> 09:00 = 30 min. F2: 14:00 -> 16:30 = 150 min. Entre 09:00 e 14:00, nenhuma ficha.
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "09:00", "F1", "REC", "L1", "B1", resultado="conforme")
         .add("2026-03-02", "14:00", "F2", "RED", "L1", "B1")
         .add("2026-03-02", "16:30", "F2", "DEV", "L1", "B1"))
    resultado, _ = _horas(l)
    assert _minutos(resultado, "B1") == (180, {REC_CONFORME: 30, DEVOLUCAO: 150})


def test_evento_sem_hora_deixa_a_busca_do_dia_indeterminada():
    # REC sem hora (RN-020): não dá para saber quando a busca terminou.
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "", "F1", "REC", "L1", "B1", resultado="conforme"))
    resultado, indeterminadas = _horas(l)
    assert ("B1", DIA) not in resultado
    assert [(i.id_colaborador, i.id_ficha) for i in indeterminadas] == [("B1", "F1")]


def test_red_para_buscador_inexistente_fica_indeterminada():
    # B9 não existe: a RED fica sem crédito (RN-019) e não há a quem atribuir o tempo.
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B9")
         .add("2026-03-02", "16:30", "F1", "DEV", "L1", "B9"))
    resultado, indeterminadas = _horas(l)
    assert resultado == {}
    assert [(i.id_colaborador, i.motivo) for i in indeterminadas] == [(None, "RED sem buscador identificado")]


def test_rec_sem_resultado_de_conferencia_tem_categoria_propria():
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "09:30", "F1", "REC", "L1", "B1"))
    resultado, _ = _horas(l)
    assert _minutos(resultado, "B1") == (60, {REC_SEM_RESULTADO: 60})


def test_red_sem_fechamento_no_dia_fica_indeterminada():
    resultado, indeterminadas = _horas(Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1"))
    assert resultado == {}
    assert indeterminadas[0].motivo == "RED sem REC, DEV ou repasse no mesmo dia"


def test_intervalo_e_limitado_ao_expediente():
    # 07:00 -> 09:00, mas o expediente começa às 08:00: contam 60 min.
    intervalo = IntervaloDeBusca("B1", DIA, "F1", time(7, 0), time(9, 0), REC_CONFORME)
    assert horas_por_dia([intervalo], cadastro())[("B1", DIA)].em_busca == 60


def test_busca_inteira_dentro_do_almoco_nao_conta():
    intervalo = IntervaloDeBusca("B1", DIA, "F1", time(11, 10), time(11, 50), REC_CONFORME)
    assert horas_por_dia([intervalo], cadastro())[("B1", DIA)].em_busca == 0


def test_a_soma_das_partes_e_exatamente_o_total():
    # Três fichas dividindo 70 min: 70/3 para cada, sem perder nem sobrar nada.
    intervalos = [IntervaloDeBusca("B1", DIA, f, time(8, 30), time(9, 40), fechamento)
                  for f, fechamento in (("F1", REC_CONFORME), ("F2", DEVOLUCAO), ("F3", REPASSE))]
    dia = horas_por_dia(intervalos, cadastro())[("B1", DIA)]
    assert dia.em_busca == 70
    assert dia.por_fechamento[REC_CONFORME] == Fraction(70, 3)
    assert sum(dia.por_fechamento[f] for f in FECHAMENTOS) == dia.em_busca


def test_pessoa_sem_expediente_no_cadastro_fica_sem_calculo():
    cad = cadastro()
    cad.colaboradores["B1"] = cad.colaboradores["B1"].model_copy(
        update={"horario_inicio": None, "horario_fim": None, "inicio_almoco": None})
    intervalo = IntervaloDeBusca("B1", DIA, "F1", time(8, 30), time(10, 0), REC_CONFORME)
    assert horas_por_dia([intervalo], cad) == {}