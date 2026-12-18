"""
Testes da regra única das tentativas, do encerramento e da fila (backend/services/percurso.py,
ADR-0023). Cada teste monta à mão só os lançamentos do cenário, com o cadastro fictício de
tests/fabricas.py, e passa pelo tratamento completo, como na importação.

Os cenários obrigatórios pedidos para a regra estão marcados com [cenário N]:
 1 encontrada na 1ª tentativa não volta para a fila;
 2 não encontrada na 1ª volta para a fila do próximo dia útil;
 3 não encontrada em 4 dias continua disponível para a 5ª;
 4 encontrada na 5ª é encerrada como encontrada;
 5 não encontrada na 5ª fica encerrada e não é mais distribuída;
 6 vários registros no mesmo dia são uma tentativa só;
 9 ficha encerrada nunca volta para a fila;
11 fim de semana e feriado não viram dia de trabalho.
Os cenários 7 e 8 (alertas) estão em test_alertas.py, e o 10 (filtro por dia), em
test_consulta_de_fichas.py e nos testes de rota.
"""
from datetime import date

from backend.config import parametros as P
from backend.services.percurso import (ACHOU, DEVOLVIDA, DIVERGENTE, EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA,
                                       POR_ACHADO, POR_PER, POR_TENTATIVAS, SEM_FECHAMENTO, Encerramento, fila,
                                       percursos)
from tests.fabricas import Linhas

# Dias úteis do período dos testes (02/03/2026 é uma segunda-feira).
SEG, TER, QUA, QUI, SEX = "2026-03-02", "2026-03-03", "2026-03-04", "2026-03-05", "2026-03-06"
SAB = "2026-03-07"
SEG2, TER2 = "2026-03-09", "2026-03-10"


def _busca(linhas: Linhas, dia: str, buscador: str = "B1", resultado: str | None = None, ficha: str = "F1"):
    """Um dia de busca: RED às 08:30 e, no fim, REC conforme, REC divergente + DEV, ou só a DEV."""
    linhas.add(dia, "08:30", ficha, "RED", "L1", buscador)
    if resultado == "conforme":
        linhas.add(dia, "10:00", ficha, "REC", "L1", buscador, resultado="conforme")
    elif resultado == "divergente":
        linhas.add(dia, "10:00", ficha, "REC", "L1", buscador, resultado="divergente")
        linhas.add(dia, "16:30", ficha, "DEV", "L1", buscador)
    else:
        linhas.add(dia, "16:30", ficha, "DEV", "L1", buscador)
    return linhas


def _quatro_dias_sem_achar(linhas: Linhas | None = None) -> Linhas:
    linhas = linhas or Linhas()
    for dia in (SEG, TER, QUA, QUI):
        _busca(linhas, dia)
    return linhas


def _percursos(linhas: Linhas, ate: str | None = None):
    return percursos(linhas.tratar().lancamentos, date.fromisoformat(ate) if ate else None)


def _f1(linhas: Linhas, ate: str | None = None):
    return _percursos(linhas, ate)["F1"]


def test_encontrada_na_primeira_tentativa_nao_volta_para_a_fila():  # [cenário 1]
    linhas = _busca(Linhas(), SEG, resultado="conforme")
    p = _f1(linhas)
    assert (p.situacao, p.encerramento, len(p.tentativas)) == (ENCONTRADA, Encerramento(date(2026, 3, 2), POR_ACHADO), 1)
    assert not p.na_fila
    assert fila(_percursos(linhas, SEG)) == [] and fila(_percursos(linhas, TER)) == []


def test_nao_encontrada_na_primeira_volta_para_a_fila_do_proximo_dia_util():  # [cenário 2]
    linhas = _busca(Linhas(), SEG)
    p = _f1(linhas)
    assert (p.situacao, p.encerramento, p.na_fila) == (EM_ABERTO, None, True)
    assert [(t.numero, t.resultado) for t in p.tentativas] == [(1, DEVOLVIDA)]
    assert fila(_percursos(linhas, SEG)) == ["F1"]


def test_nao_encontrada_em_quatro_dias_continua_disponivel_para_a_quinta():  # [cenário 3]
    p = _f1(_quatro_dias_sem_achar())
    assert (p.situacao, p.na_fila, p.encerramento) == (EM_ABERTO, True, None)
    assert [t.numero for t in p.tentativas] == [1, 2, 3, 4]


def test_encontrada_na_quinta_tentativa_e_encerrada_como_encontrada():  # [cenário 4]
    linhas = _busca(_quatro_dias_sem_achar(), SEX, buscador="L1", resultado="conforme")   # a 5ª é de um líder
    p = _f1(linhas)
    assert (p.situacao, p.encerramento) == (ENCONTRADA, Encerramento(date(2026, 3, 6), POR_ACHADO))
    assert (len(p.tentativas), p.tentativas[-1].resultado, p.tentativas[-1].buscadores) == (5, ACHOU, ("L1",))
    assert not p.na_fila and not p.falta_per


def test_nao_encontrada_na_quinta_fica_encerrada_mesmo_sem_per():  # [cenário 5]
    # ADR-0023, decisão 1: a 5ª tentativa sem localização encerra a ficha; falta o chefe registrar o PER.
    linhas = _busca(_quatro_dias_sem_achar(), SEX, buscador="L1")
    p = _f1(linhas)
    assert (p.situacao, p.encerramento) == (NAO_LOCALIZADA, Encerramento(date(2026, 3, 6), POR_TENTATIVAS))
    assert (len(p.tentativas), p.na_fila, p.falta_per) == (P.TENTATIVAS_PARA_PER, False, True)
    # Não volta para a fila em nenhum dia depois, nem quando o PER chega na segunda seguinte.
    linhas.add(SEG2, "09:00", "F1", "PER", "CH")
    for dia in (SEX, SEG2, TER2):
        assert fila(_percursos(linhas, dia)) == []
    p = _f1(linhas)
    assert (p.encerramento.motivo, p.per_em, p.falta_per) == (POR_TENTATIVAS, date(2026, 3, 9), False)


def test_varios_registros_no_mesmo_dia_sao_uma_tentativa():  # [cenário 6]
    # Na segunda: RED para B1, repasse para B2, conferência divergente e devolução. Uma tentativa só.
    linhas = (Linhas()
              .add(SEG, "08:30", "F1", "RED", "L1", "B1")
              .add(SEG, "11:00", "F1", "RED", "L1", "B2")
              .add(SEG, "14:00", "F1", "REC", "L1", "B2", resultado="divergente")
              .add(SEG, "16:30", "F1", "DEV", "L1", "B2"))
    p = _f1(linhas)
    assert [(t.numero, t.buscadores, t.resultado) for t in p.tentativas] == [(1, ("B1", "B2"), DIVERGENTE)]
    assert p.na_fila


def test_repasse_segue_a_hora_e_o_registro_sem_hora_fica_por_ultimo():
    # Como a F00077 em 13/03: a RED do repasse não tem hora e vem antes no arquivo. Pela ordem do
    # arquivo, o repasse sairia invertido; pela hora, B1 começou e passou a ficha para B2.
    linhas = (Linhas()
              .add(SEG, "", "F1", "RED", "L1", "B2", observacao="ficha repassada no meio do dia")
              .add(SEG, "08:30", "F1", "RED", "L1", "B1")
              .add(SEG, "16:30", "F1", "DEV", "L1", "B2"))
    assert [(t.numero, t.buscadores) for t in _f1(linhas).tentativas] == [(1, ("B1", "B2"))]


def test_conferencia_divergente_conta_como_tentativa():
    # Regra 5 do dicionário: o dia conta mesmo com o resultado divergente.
    linhas = _busca(_busca(Linhas(), SEG, resultado="divergente"), TER)
    assert [(t.numero, t.resultado) for t in _f1(linhas).tentativas] == [(1, DIVERGENTE), (2, DEVOLVIDA)]


def test_dia_so_com_red_conta_como_tentativa_sem_fechamento():
    linhas = Linhas().add(SEG, "08:30", "F1", "RED", "L1", "B1")
    assert [(t.numero, t.resultado) for t in _f1(linhas).tentativas] == [(1, SEM_FECHAMENTO)]


def test_ficha_encerrada_nunca_volta_para_a_fila():  # [cenário 9]
    # Encontrada na segunda; buscada de novo na terça e na quarta (registros fora da regra, RN-025).
    linhas = _busca(_busca(_busca(Linhas(), SEG, resultado="conforme"), TER), QUA)
    p = _f1(linhas)
    assert (p.situacao, len(p.tentativas)) == (ENCONTRADA, 1)
    assert [(d.data, d.numero) for d in p.buscas_apos_encerramento] == [(date(2026, 3, 3), None),
                                                                         (date(2026, 3, 4), None)]
    for dia in (SEG, TER, QUA, QUI):
        assert "F1" not in fila(_percursos(linhas, dia))
    assert p.encerramento_antes_de(date(2026, 3, 3)) == Encerramento(date(2026, 3, 2), POR_ACHADO)


def test_per_antes_da_quinta_tentativa_encerra_pelo_registro_do_chefe():
    # ADR-0023, decisão 3 (caso real: F00085, PER com 2 de 5 tentativas).
    linhas = _busca(_busca(Linhas(), SEG), TER).add(TER, "16:52", "F1", "PER", "CH")
    _busca(linhas, QUA)                                       # depois do PER: não conta
    p = _f1(linhas)
    assert (p.situacao, p.encerramento, p.per_em) == (NAO_LOCALIZADA, Encerramento(date(2026, 3, 3), POR_PER),
                                                      date(2026, 3, 3))
    assert [t.numero for t in p.tentativas] == [1, 2] and p.buscas_apos_encerramento[0].numero is None
    assert not p.falta_per


def test_rec_conforme_depois_de_encerrada_sem_localizacao_torna_a_ficha_encontrada():
    # ADR-0023, decisão 2, a exceção: a regra 7 define "encontrada". O dia não conta como tentativa.
    linhas = _busca(_busca(_quatro_dias_sem_achar(), SEX, buscador="L1"), SEG2, resultado="conforme")
    p = _f1(linhas)
    assert p.situacao == ENCONTRADA and len(p.tentativas) == 5
    assert p.encerramentos == [Encerramento(date(2026, 3, 6), POR_TENTATIVAS), Encerramento(date(2026, 3, 9), POR_ACHADO)]
    assert p.dia(date(2026, 3, 9)).numero is None


def test_fim_de_semana_e_feriado_nao_viram_tentativa():  # [cenário 11]
    # Sexta e segunda são dias de busca seguidos: o sábado (descartado pela RN-005) e o domingo
    # não contam. A quinta, sem nenhum lançamento (um feriado, por exemplo), também não.
    linhas = _busca(_busca(_busca(Linhas(), QUA), SEX), SEG2)
    _busca(linhas, SAB)
    p = _f1(linhas)
    assert [(t.data, t.numero) for t in p.tentativas] == [(date(2026, 3, 4), 1), (date(2026, 3, 6), 2),
                                                          (date(2026, 3, 9), 3)]
    assert p.dia(date(2026, 3, 7)) is None and p.dia(date(2026, 3, 5)) is None


def test_percurso_ate_um_dia_mostra_a_situacao_daquele_dia():
    # Modelo de dados, decisão 5: a situação é calculada para uma data de referência.
    linhas = _busca(_busca(_busca(Linhas(), SEG), TER), QUA, resultado="conforme")
    antes = _f1(linhas, TER)
    assert (antes.situacao, len(antes.tentativas), antes.na_fila) == (EM_ABERTO, 2, True)
    depois = _f1(linhas, QUA)
    assert (depois.situacao, len(depois.tentativas)) == (ENCONTRADA, 3)


def test_distribuida_sem_busca_fica_na_fila_sem_tentativa():
    linhas = Linhas().add(SEG, "14:00", "F1", "DIS", "CH")
    p = _f1(linhas)
    assert (p.distribuida_em, p.tentativas, p.na_fila, p.situacao) == (date(2026, 3, 2), [], True, EM_ABERTO)


def test_o_numero_de_tentativas_vem_do_parametro(monkeypatch):
    # Nenhum 5 fixo no código: com o parâmetro em 3, a 3ª tentativa sem localização encerra a ficha.
    monkeypatch.setattr(P, "TENTATIVAS_PARA_PER", 3)
    linhas = _busca(_busca(_busca(Linhas(), SEG), TER), QUA)
    p = _f1(linhas)
    assert (p.encerramento.motivo, len(p.tentativas)) == (POR_TENTATIVAS, 3)


def test_cada_ficha_tem_o_proprio_percurso_e_a_fila_sai_em_ordem():
    linhas = _busca(_busca(Linhas(), SEG, ficha="F2"), SEG, ficha="F1", resultado="conforme")
    _busca(linhas, SEG, ficha="F3")
    caminhos = _percursos(linhas)
    assert list(caminhos) == ["F1", "F2", "F3"]
    assert fila(caminhos) == ["F2", "F3"]
