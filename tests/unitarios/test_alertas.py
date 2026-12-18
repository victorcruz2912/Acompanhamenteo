"""
Testes dos alertas de fichas de um dia (backend/services/alertas.py, ADR-0023).

Cada teste monta só os lançamentos do cenário (cadastro fictício de tests/fabricas.py) e pede
os alertas de um dia, como a tela Fichas faz: o percurso de cada ficha até o fim do dia, e o
núcleo "trabalhou no dia" quando há algum lançamento válido nele.

Cenários obrigatórios: [cenário 7] a ficha urgente não encontrada gera o alerta urgente;
[cenário 8] a ficha urgente que vai para a 5ª tentativa gera o alerta de atenção máxima.
"""
from datetime import date

from backend.services.alertas import (ATENCAO, BUSCA_APOS, DISTRIBUIDA, ENCERRADA, ENCONTRADA_NO_DIA, FALTA_PER,
                                      INFORMATIVO, NAO_ENCONTRADA, PER_ANTES, SEM_BUSCA, ULTIMA_TENTATIVA, URGENTE,
                                      alertas_do_dia)
from backend.services.consulta_de_fichas import consultar_fichas, dias_com_lancamento
from tests.fabricas import Linhas

SEG, TER, QUA, QUI, SEX = "2026-03-02", "2026-03-03", "2026-03-04", "2026-03-05", "2026-03-06"
SEG2, TER2 = "2026-03-09", "2026-03-10"
PROXIMO_DIA = "Disponível para nova distribuição no próximo dia útil."


def _busca(linhas: Linhas, dia: str, ficha: str = "F1", buscador: str = "B1", resultado: str | None = None,
           prioridade: str = "NORMAL") -> Linhas:
    """Um dia de busca: RED às 08:30 e, no fim, REC conforme, REC divergente + DEV, ou só a DEV."""
    linhas.add(dia, "08:30", ficha, "RED", "L1", buscador, prioridade=prioridade)
    if resultado == "conforme":
        linhas.add(dia, "10:00", ficha, "REC", "L1", buscador, resultado="conforme", prioridade=prioridade)
    elif resultado == "divergente":
        linhas.add(dia, "10:00", ficha, "REC", "L1", buscador, resultado="divergente", prioridade=prioridade)
        linhas.add(dia, "16:30", ficha, "DEV", "L1", buscador, prioridade=prioridade)
    else:
        linhas.add(dia, "16:30", ficha, "DEV", "L1", buscador, prioridade=prioridade)
    return linhas


def _quatro_dias_sem_achar(linhas: Linhas, ficha: str = "F1", prioridade: str = "NORMAL") -> Linhas:
    for dia in (SEG, TER, QUA, QUI):
        _busca(linhas, dia, ficha=ficha, prioridade=prioridade)
    return linhas


def _encerrada_na_quinta(prioridade: str = "NORMAL") -> Linhas:
    """F1 não encontrada de segunda a sexta; a 5ª tentativa (sexta, 06/03) é do líder L1."""
    return _busca(_quatro_dias_sem_achar(Linhas(), prioridade=prioridade), SEX, buscador="L1", prioridade=prioridade)


def _alertas(linhas: Linhas, dia: str):
    base, d = linhas.base(), date.fromisoformat(dia)
    return alertas_do_dia(consultar_fichas(base, d), d, d in dias_com_lancamento(base))


def _de(alertas, ficha: str):
    return [a for a in alertas if a.id_ficha == ficha]


def test_ficha_urgente_nao_encontrada_gera_alerta_urgente():  # [cenário 7]
    [a] = _alertas(_busca(Linhas(), SEG, prioridade="URGENTE"), SEG)
    assert (a.id_ficha, a.urgente, a.nivel, a.tipo) == ("F1", True, URGENTE, NAO_ENCONTRADA)
    assert a.titulo == "FICHA URGENTE NÃO ENCONTRADA NO DIA 02/03/2026"
    assert a.campos == (("Ficha", "F1"), ("Situação", "Busca não concluída."), ("Tentativa", "1 de 5."),
                        ("Próxima ação", PROXIMO_DIA))


def test_a_urgente_diz_quando_a_conferencia_foi_divergente():
    [a] = _alertas(_busca(Linhas(), SEG, resultado="divergente", prioridade="URGENTE"), SEG)
    assert dict(a.campos)["Situação"] == "Busca não concluída (conferência divergente)."


def test_ficha_urgente_que_vai_para_a_quinta_tentativa_gera_o_alerta_de_atencao_maxima():  # [cenário 8]
    linhas = _quatro_dias_sem_achar(Linhas(), prioridade="URGENTE")
    _busca(linhas, QUI, ficha="F2", buscador="B2", prioridade="URGENTE")   # outra urgente, na 1ª tentativa
    alertas = _alertas(linhas, QUI)
    assert [(a.id_ficha, a.nivel, a.tipo) for a in alertas] == [("F1", URGENTE, ULTIMA_TENTATIVA),
                                                                ("F2", URGENTE, NAO_ENCONTRADA)]
    a = alertas[0]
    assert a.titulo == "FICHA URGENTE NA QUINTA TENTATIVA"
    assert a.campos == (
        ("Ficha", "F1"),
        ("Situação", "Ainda não encontrada: 4 tentativas sem localização, a última em 05/03/2026."),
        ("Tentativa", "5 de 5, no próximo dia útil: a última, feita por um líder de equipe."),
        ("Atenção", "Se não houver localização conforme nesta tentativa, a ficha será encerrada como não "
                    "encontrada após cinco dias de busca."),
    )


def test_ficha_normal_nao_encontrada_volta_para_a_fila_com_aviso_informativo():
    [a] = _alertas(_busca(Linhas(), SEG), SEG)
    assert (a.nivel, a.tipo, a.campos) == (INFORMATIVO, NAO_ENCONTRADA, ())
    assert a.titulo == f"Ficha F1 não encontrada na tentativa realizada em 02/03/2026. {PROXIMO_DIA}"
    assert a.detalhes == ("Tentativa 1 de 5 (devolvida sem localizar). A próxima será a 2ª.",)


def test_ficha_normal_que_vai_para_a_quinta_tentativa_gera_alerta_de_atencao():
    [a] = _alertas(_quatro_dias_sem_achar(Linhas()), QUI)
    assert (a.nivel, a.tipo) == (ATENCAO, ULTIMA_TENTATIVA)
    assert a.titulo == "Ficha F1 está na quinta tentativa e ainda não foi encontrada."
    assert a.detalhes[0] == "Não encontrada em 05/03/2026, na tentativa 4 de 5."


def test_quinta_tentativa_sem_localizacao_encerra_e_pede_o_per():
    [a] = _alertas(_encerrada_na_quinta(), SEX)
    assert (a.nivel, a.tipo) == (ATENCAO, ENCERRADA)
    assert a.titulo == "Ficha F1 não foi encontrada após 5 dias de busca e teve sua busca encerrada."
    assert a.detalhes == ("5ª tentativa em 06/03/2026, sem localização conforme. A ficha não volta para a fila.",
                          "Falta registrar o não localizado (PER).")


def test_ficha_urgente_encerrada_na_quinta_tem_a_proxima_acao():
    linhas = _encerrada_na_quinta("URGENTE")
    [a] = _alertas(linhas, SEX)
    assert (a.nivel, a.tipo, a.titulo) == (URGENTE, ENCERRADA, "FICHA URGENTE NÃO ENCONTRADA APÓS CINCO DIAS DE BUSCA")
    assert dict(a.campos)["Próxima ação"] == "Registrar o não localizado (PER)."
    linhas.add(SEX, "16:52", "F1", "PER", "CH", prioridade="URGENTE")      # o chefe registra no mesmo dia
    [a] = _alertas(linhas, SEX)
    assert dict(a.campos)["Próxima ação"] == "Nenhuma: o não localizado (PER) foi registrado em 06/03/2026."


def test_urgente_encerrada_pelo_per_antes_da_quinta_ou_sem_o_per_tem_os_campos_de_destaque():
    linhas = _busca(_busca(Linhas(), SEG, prioridade="URGENTE"), TER, prioridade="URGENTE")
    linhas.add(TER, "16:52", "F1", "PER", "CH", prioridade="URGENTE")
    [a] = _alertas(linhas, TER)
    assert (a.nivel, a.tipo, a.titulo) == (URGENTE, PER_ANTES, "FICHA URGENTE ENCERRADA COM 2 DE 5 TENTATIVAS")
    assert dict(a.campos)["Próxima ação"] == ("Conferir o registro: pelo fluxo, o não localizado vem depois de "
                                              "5 dias de busca. Vale o registro do chefe.")
    linhas = _encerrada_na_quinta("URGENTE")
    _busca(linhas, SEG2, ficha="F2")                                       # o núcleo trabalhou na segunda
    [a] = _de(_alertas(linhas, SEG2), "F1")
    assert (a.nivel, a.tipo, a.titulo) == (URGENTE, FALTA_PER,
                                           "FICHA URGENTE ENCERRADA SEM O REGISTRO DE NÃO LOCALIZADO")
    assert dict(a.campos)["Próxima ação"] == "Registrar o não localizado (PER)."


def test_falta_do_per_continua_avisando_ate_ser_registrado():
    linhas = _encerrada_na_quinta()
    _busca(linhas, SEG2, ficha="F2")                                       # o núcleo trabalhou na segunda
    [a] = _de(_alertas(linhas, SEG2), "F1")
    assert (a.nivel, a.tipo, a.titulo) == (ATENCAO, FALTA_PER, "Ficha F1: falta registrar o não localizado (PER).")
    linhas.add(TER2, "09:00", "F1", "PER", "CH")
    assert _de(_alertas(linhas, SEG2), "F1") != []                         # na segunda, ainda faltava
    assert _de(_alertas(linhas, TER2), "F1") == []


def test_per_antes_da_quinta_tentativa_gera_alerta_de_atencao():
    linhas = _busca(_busca(Linhas(), SEG), TER).add(TER, "16:52", "F1", "PER", "CH")
    [a] = _alertas(linhas, TER)
    assert (a.nivel, a.tipo) == (ATENCAO, PER_ANTES)
    assert a.titulo == "Ficha F1 foi encerrada como não localizada com 2 de 5 tentativas."
    # O PER também pode vir num dia sem busca da ficha.
    linhas = _busca(_busca(Linhas(), SEG), TER).add(QUA, "09:00", "F1", "PER", "CH")
    assert [(a.tipo, a.tentativas) for a in _alertas(linhas, QUA)] == [(PER_ANTES, 2)]


def test_busca_depois_do_encerramento_gera_alerta_de_atencao():
    linhas = _busca(_busca(Linhas(), SEG, resultado="conforme"), TER)
    [a] = _alertas(linhas, TER)
    assert (a.nivel, a.tipo) == (ATENCAO, BUSCA_APOS)
    assert a.titulo == "Ficha F1 foi buscada em 03/03/2026, depois de encerrada em 02/03/2026 (encontrada)."


def test_achado_depois_do_encerramento_sem_localizacao_e_avisado():
    linhas = _busca(_encerrada_na_quinta(), SEG2, resultado="conforme")
    [a] = _alertas(linhas, SEG2)
    assert (a.nivel, a.tipo) == (ATENCAO, BUSCA_APOS)
    assert a.titulo == ("Ficha F1 foi encontrada em 09/03/2026, depois de encerrada como não encontrada após "
                        "5 dias de busca em 06/03/2026.")


def test_ficha_distribuida_e_ainda_nao_buscada():
    linhas = (Linhas().add(SEG, "14:00", "F1", "DIS", "CH")
              .add(SEG, "14:05", "F2", "DIS", "CH", prioridade="URGENTE"))
    alertas = _alertas(linhas, SEG)
    assert [(a.id_ficha, a.nivel, a.tipo) for a in alertas] == [("F2", URGENTE, DISTRIBUIDA),
                                                                ("F1", INFORMATIVO, DISTRIBUIDA)]
    assert alertas[1].titulo == "Ficha F1 foi distribuída em 02/03/2026 e ainda não foi buscada."
    assert alertas[1].detalhes == ("Disponível para a 1ª tentativa no próximo dia útil.",)


def test_ficha_na_fila_sem_busca_so_gera_alerta_num_dia_de_trabalho():
    # F1 é devolvida na segunda. Na terça o núcleo trabalhou (F2 foi buscada), e F1 ficou na fila.
    linhas = _busca(_busca(Linhas(), SEG), TER, ficha="F2")
    [a] = _de(_alertas(linhas, TER), "F1")
    assert (a.nivel, a.tipo) == (ATENCAO, SEM_BUSCA)
    assert a.titulo == "Ficha F1 estava na fila e não foi buscada em 03/03/2026."
    # Na quarta, ninguém registrou nada (pode ter sido feriado): nenhum alerta de ficha sem busca.
    assert _alertas(linhas, QUA) == []


def test_ficha_encontrada_no_dia_e_informativa_mesmo_urgente():
    [a] = _alertas(_busca(Linhas(), SEG, resultado="conforme", prioridade="URGENTE"), SEG)
    assert (a.nivel, a.tipo, a.urgente) == (INFORMATIVO, ENCONTRADA_NO_DIA, True)
    assert a.titulo == "Ficha urgente F1 foi encontrada e teve sua busca encerrada."
    assert a.detalhes == ("Encontrada em 02/03/2026 às 10:00, na 1ª tentativa, por Pessoa B1.",)


def test_cada_ficha_gera_um_alerta_so_o_mais_grave():
    # F1 foi encerrada na 5ª sem PER e buscada de novo na segunda: vale o aviso da falta do PER.
    linhas = _busca(_encerrada_na_quinta(), SEG2)
    assert [(a.id_ficha, a.tipo) for a in _alertas(linhas, SEG2)] == [("F1", FALTA_PER)]


def test_alertas_vem_do_mais_grave_para_o_menos_grave():
    # Na quinta (05/03): F1 urgente vai para a 5ª; F2 urgente não encontrada na 1ª; F3 normal vai
    # para a 5ª; F4 normal encontrada; F5 normal não encontrada na 1ª.
    linhas = _quatro_dias_sem_achar(Linhas(), "F1", "URGENTE")
    _busca(linhas, QUI, ficha="F2", buscador="B2", prioridade="URGENTE")
    _quatro_dias_sem_achar(linhas, "F3")
    _busca(linhas, QUI, ficha="F4", resultado="conforme")
    _busca(linhas, QUI, ficha="F5", buscador="B2")
    assert [(a.id_ficha, a.nivel) for a in _alertas(linhas, QUI)] == [
        ("F1", URGENTE), ("F2", URGENTE), ("F3", ATENCAO), ("F5", INFORMATIVO), ("F4", INFORMATIVO)]
