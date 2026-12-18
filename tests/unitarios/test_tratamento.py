"""
Testes UNITÁRIOS das regras de tratamento (ADR-0011).

Cada teste tem o ID da regra no nome (rastreabilidade, ADR-0002 e ADR-0008) e
reproduz, com dados mínimos, a SITUAÇÃO que a regra descreve. Vários deles são
inspirados em casos reais da base fornecida, citados no comentário.
"""
from datetime import date, time

from backend.config import parametros as P
from backend.services import tratamento as T
from backend.services.fichas import EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA, resumir_fichas, verificar_coerencia
from backend.services.tratamento import inferir_periodo
from tests.fabricas import PERIODO, Linhas, ocorrencias


def _por_linha(resultado):
    return {l.linha: l for l in resultado.lancamentos}


# --- 1. Correções de formato -------------------------------------------------
def test_rn001_codigo_com_espaco_e_minuscula_e_padronizado():
    l = _por_linha(Linhas().add("2026-03-02", "08:00", "F1", " dis ", "CH").tratar())[2]
    assert l.codigo == "DIS" and not l.descartado
    assert ocorrencias(l, "RN-001")[0].valor_original == " dis "


def test_rn002_data_no_formato_brasileiro_e_convertida():
    l = _por_linha(Linhas().add("04/03/2026", "08:00", "F1", "DIS", "CH").tratar())[2]
    assert l.data == date(2026, 3, 4)
    assert ocorrencias(l, "RN-002")[0].valor_usado == "2026-03-04"


def test_rn024_codigo_inexistente_descarta_o_registro():
    l = _por_linha(Linhas().add("2026-03-02", "08:00", "F1", "XYZ", "CH").tratar())[2]
    assert l.descartado and ocorrencias(l, "RN-024")


# --- 2. Descartes de registros inteiros --------------------------------------
def test_rn003_copia_exata_e_descartada_e_a_primeira_e_mantida():
    linhas = Linhas()
    linhas.add("2026-03-02", "08:00", "F1", "DIS", "CH", id_lancamento=7)
    linhas.add("2026-03-02", "08:00", "F1", "DIS", "CH", id_lancamento=7)
    r = _por_linha(linhas.tratar())
    assert not r[2].descartado
    assert r[3].descartado and "linha 2" in ocorrencias(r[3], "RN-003")[0].descricao


def test_rn004_data_fora_do_periodo_e_descartada():
    l = _por_linha(Linhas().add("2026-02-27", "16:30", "F1", "DEV", "L1", "B1").tratar())[2]
    assert l.descartado and ocorrencias(l, "RN-004")


def test_rn005_data_em_fim_de_semana_e_descartada():
    l = _por_linha(Linhas().add("2026-03-07", "16:00", "F1", "REC", "L1", "B1", resultado="conforme").tratar())[2]
    assert l.descartado and ocorrencias(l, "RN-005")


# --- 3. Representantes e redundantes (RN-018) --------------------------------
def test_rn018_e_rn019_caso_f00008_rec_real_com_buscador_inexistente():
    """Base real, F00008: REC às 06:50 (antes da RED) e REC às 16:07 com buscador inexistente."""
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "06:50", "F1", "REC", "L1", "B1", resultado="conforme")
              .add("2026-03-02", "16:07", "F1", "REC", "L1", "X99", resultado="conforme")
              .add("2026-03-02", "16:09", "F1", "ENC", "L1")
              .add("2026-03-02", "16:28", "F1", "COM", "CH"))
    resultado = linhas.tratar()
    r = _por_linha(resultado)
    assert r[3].descartado and ocorrencias(r[3], "RN-018")      # o das 06:50 é redundante
    assert not r[4].descartado                                     # o das 16:07 é o evento real
    assert r[4].buscador_creditado == "B1"                         # crédito a quem tinha a ficha
    assert ocorrencias(r[4], "RN-019")[0].acao == "inferido"
    ficha = resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"]
    assert ficha.situacao == ENCONTRADA and ficha.hora_achado == time(16, 7)


def test_rn018_copia_com_buscador_de_folga_e_descartada():
    """Base real, F00021: o mesmo REC repetido 11 minutos depois por alguém de folga."""
    linhas = (Linhas()
              .add("2026-03-03", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-03", "15:57", "F1", "REC", "L1", "B1", resultado="conforme")
              .add("2026-03-03", "16:08", "F1", "REC", "L1", "B2", resultado="conforme"))  # B2 de folga
    r = _por_linha(linhas.tratar())
    assert not r[3].descartado and r[3].buscador_creditado == "B1"
    assert r[4].descartado and ocorrencias(r[4], "RN-018")


def test_divergente_sem_dev_no_mesmo_dia_nao_e_problema():
    """No REC o buscador já entregou a ficha ao líder: não há DEV a registrar (fluxo, item 3)."""
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "14:02", "F1", "REC", "L1", "B1", resultado="divergente"))
    assert all(not l.ocorrencias for l in linhas.tratar().lancamentos)


def test_rn018_p1_representante_e_o_mais_confiavel_e_nao_o_mais_cedo():
    """ADR-0014, P1: uma cópia anterior, com responsável inválido, não vence o registro correto."""
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "10:00", "F1", "REC", "NOME-NO-LUGAR-DO-ID", "B1", resultado="conforme")
              .add("2026-03-02", "16:09", "F1", "REC", "L1", "B1", resultado="conforme"))
    resultado = linhas.tratar()
    r = _por_linha(resultado)
    assert r[3].descartado and not r[4].descartado
    ficha = resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"]
    assert ficha.hora_achado == time(16, 9)


def test_rn018_p2_distribuicao_repetida_em_outro_dia_e_redundante():
    """ADR-0014, P2: DIS, ENC, COM e PER ocorrem uma vez por ficha."""
    linhas = (Linhas()
              .add("2026-03-02", "08:01", "F1", "DIS", "CH")
              .add("2026-03-03", "08:05", "F1", "DIS", "CH"))
    r = _por_linha(linhas.tratar())
    assert not r[2].descartado
    assert r[3].descartado and "uma vez por ficha" in ocorrencias(r[3], "RN-018")[0].descricao


def test_rn018_p2_comunicado_repetido_no_mesmo_dia_e_redundante():
    linhas = (Linhas()
              .add("2026-03-02", "16:28", "F1", "COM", "CH")
              .add("2026-03-02", "16:40", "F1", "COM", "CH"))
    r = _por_linha(linhas.tratar())
    assert not r[2].descartado and r[3].descartado


# --- 4. Campos ---------------------------------------------------------------
def test_rn019_buscador_inexistente_sem_red_fica_nao_identificado():
    l = _por_linha(Linhas().add("2026-03-02", "10:00", "F1", "REC", "L1", "X99", resultado="conforme").tratar())[2]
    assert not l.descartado and l.buscador_creditado is None
    assert ocorrencias(l, "RN-019")[0].acao == "sinalizado"


def test_rn019_buscador_antes_da_data_de_inicio_nao_recebe_credito():
    linhas = (Linhas()
              .add("2026-03-03", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-03", "14:29", "F1", "REC", "L1", "B3", resultado="conforme"))  # B3 entra em 05/03
    l = _por_linha(linhas.tratar())[3]
    assert l.buscador_creditado == "B1" and "só entrou" in ocorrencias(l, "RN-019")[0].descricao


def test_rn020_red_inicial_sem_hora_recebe_o_horario_padrao():
    """Base real, F00050: a primeira RED do dia está sem hora."""
    l = _por_linha(Linhas().add("2026-03-06", "", "F1", "RED", "L1", "B1").tratar())[2]
    assert l.hora == time(8, 30) and l.hora_imputada
    assert ocorrencias(l, "RN-020")[0].acao == "imputado"


def test_rn020_red_de_repasse_sem_hora_nao_e_completada():
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "", "F1", "RED", "L1", "B2", observacao="ficha repassada no meio do dia"))
    l = _por_linha(linhas.tratar())[3]
    assert l.hora is None and not l.hora_imputada
    assert ocorrencias(l, "RN-020")[0].acao == "sinalizado"


def test_rn020_dev_fora_do_expediente_recebe_o_horario_padrao():
    """Base real, F00077: DEV às 19:05."""
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "19:05", "F1", "DEV", "L1", "B1"))
    l = _por_linha(linhas.tratar())[3]
    assert l.hora == time(16, 30) and l.hora_imputada


def test_rn020_rec_sem_hora_nunca_e_completado_e_o_tempo_fica_indeterminado():
    """Base real, F00097: o único REC da ficha está sem hora."""
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "", "F1", "REC", "L1", "B1", resultado="conforme"))
    resultado = linhas.tratar()
    assert _por_linha(resultado)[3].hora is None
    ficha = resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"]
    assert ficha.situacao == ENCONTRADA and ficha.tempo_busca_h is None


def test_rn022_area_diferente_da_red_do_dia_e_substituida():
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1", area="Área 2")
              .add("2026-03-02", "16:30", "F1", "DEV", "L1", "B1", area="Área 1"))
    l = _por_linha(linhas.tratar())[3]
    assert l.area == "Área 2" and ocorrencias(l, "RN-022")


def test_rn023_responsavel_de_ferias_fica_sem_credito_e_o_evento_vale():
    """Base real, F00080: ENC registrado por um líder durante as férias dele."""
    l = _por_linha(Linhas().add("2026-03-04", "16:38", "F1", "ENC", "L2").tratar())[2]
    assert not l.descartado and l.responsavel_creditado is None
    assert ocorrencias(l, "RN-023")


# --- 5. Sinalizações de fluxo ------------------------------------------------
def test_rn010_mesmo_id_em_registros_diferentes_mantem_os_dois():
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1", id_lancamento=374)
              .add("2026-03-02", "15:27", "F2", "DIS", "CH", id_lancamento=374))
    r = linhas.tratar().lancamentos
    assert all(not l.descartado and ocorrencias(l, "RN-010") for l in r)


def test_rn013_comunicado_sem_encaminhamento_e_sinalizado():
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "12:33", "F1", "REC", "L1", "B1", resultado="conforme")
              .add("2026-03-02", "16:43", "F1", "COM", "CH"))
    assert ocorrencias(_por_linha(linhas.tratar())[4], "RN-013")


def test_rn014_prioridade_predominante_vale_para_a_ficha():
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "16:30", "F1", "DEV", "L1", "B1", prioridade="URGENTE")
              .add("2026-03-03", "08:30", "F1", "RED", "L1", "B1"))
    resultado = linhas.tratar()
    assert resultado.prioridades["F1"] == "NORMAL"
    assert ocorrencias(_por_linha(resultado)[3], "RN-014")


def _busca_de_um_dia(linhas, dia, buscador):
    return linhas.add(dia, "08:30", "F1", "RED", "L1", buscador).add(dia, "16:30", "F1", "DEV", "L1", buscador)


def test_rn015_nao_localizado_antes_das_cinco_tentativas_e_sinalizado():
    """Base real, F00085: PER após 2 dias, e a última busca não foi de um líder."""
    linhas = Linhas()
    _busca_de_um_dia(linhas, "2026-03-02", "B1")
    _busca_de_um_dia(linhas, "2026-03-03", "B1")
    linhas.add("2026-03-03", "16:52", "F1", "PER", "CH")
    per = [l for l in linhas.tratar().lancamentos if l.codigo == "PER"][0]
    descricao = ocorrencias(per, "RN-015")[0].descricao
    assert "2 de 5" in descricao and "não foi feita por um líder" in descricao


def test_rn015_nao_localizado_com_cinco_tentativas_e_lider_na_ultima_nao_e_sinalizado():
    linhas = Linhas()
    for dia in ("2026-03-02", "2026-03-03", "2026-03-04", "2026-03-05"):
        _busca_de_um_dia(linhas, dia, "B1")
    _busca_de_um_dia(linhas, "2026-03-06", "L1")
    linhas.add("2026-03-06", "16:52", "F1", "PER", "CH")
    resultado = linhas.tratar()
    per = [l for l in resultado.lancamentos if l.codigo == "PER"][0]
    assert not ocorrencias(per, "RN-015")
    assert resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"].situacao == NAO_LOCALIZADA


def test_rn016_rec_conforme_em_outro_dia_e_sinalizado_e_vale_o_primeiro():
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "15:27", "F1", "REC", "L1", "B1", resultado="conforme")
              .add("2026-03-03", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-03", "15:27", "F1", "REC", "L1", "B1", resultado="conforme"))
    resultado = linhas.tratar()
    assert ocorrencias(_por_linha(resultado)[5], "RN-016")
    assert resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"].data_achado == date(2026, 3, 2)


def _rn025(resultado):
    """As linhas sinalizadas pela RN-025 e a descrição (a mesma em todas as linhas do dia)."""
    sinalizadas = [l for l in resultado.lancamentos if ocorrencias(l, "RN-025")]
    return sinalizadas, {ocorrencias(l, "RN-025")[0].descricao for l in sinalizadas}


def test_rn025_busca_depois_de_encontrada_e_sinalizada_e_continua_valendo():
    linhas = (Linhas()
              .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
              .add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme"))
    _busca_de_um_dia(linhas, "2026-03-03", "B1")
    resultado = linhas.tratar()
    sinalizadas, descricoes = _rn025(resultado)
    assert [l.linha for l in sinalizadas] == [4, 5]
    assert all(l.sinalizado and not l.descartado for l in sinalizadas)   # continua na produção de quem buscou
    assert descricoes == {"Busca em 03/03/2026, depois do encerramento da ficha em 02/03/2026 (encontrada): "
                          "não conta como tentativa e não devolve a ficha para a fila"}
    ficha = resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"]
    assert (ficha.situacao, ficha.tentativas) == (ENCONTRADA, 1)


def test_rn025_busca_depois_da_quinta_tentativa_sem_localizacao_e_sinalizada():
    linhas = Linhas()
    for dia in ("2026-03-02", "2026-03-03", "2026-03-04", "2026-03-05"):
        _busca_de_um_dia(linhas, dia, "B1")
    _busca_de_um_dia(linhas, "2026-03-06", "L1")
    _busca_de_um_dia(linhas, "2026-03-09", "B1")
    resultado = linhas.tratar()
    sinalizadas, descricoes = _rn025(resultado)
    assert {l.data for l in sinalizadas} == {date(2026, 3, 9)}
    assert descricoes == {"Busca em 09/03/2026, depois do encerramento da ficha em 06/03/2026 (não encontrada "
                          "após 5 dias de busca): não conta como tentativa e não devolve a ficha para a fila"}
    ficha = resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"]
    assert (ficha.situacao, ficha.tentativas, ficha.encerrada_em) == (NAO_LOCALIZADA, 5, date(2026, 3, 6))


def test_rn025_busca_depois_do_per_e_sinalizada():
    linhas = Linhas()
    _busca_de_um_dia(linhas, "2026-03-02", "B1")
    _busca_de_um_dia(linhas, "2026-03-03", "B1")
    linhas.add("2026-03-03", "16:52", "F1", "PER", "CH")
    _busca_de_um_dia(linhas, "2026-03-04", "B1")
    sinalizadas, descricoes = _rn025(linhas.tratar())
    assert {l.data for l in sinalizadas} == {date(2026, 3, 4)}
    assert "(registrada como não localizada (PER))" in descricoes.pop()


def test_rn025_rec_conforme_depois_do_encerramento_sem_localizacao_torna_a_ficha_encontrada():
    linhas = Linhas()
    for dia in ("2026-03-02", "2026-03-03", "2026-03-04", "2026-03-05"):
        _busca_de_um_dia(linhas, dia, "B1")
    _busca_de_um_dia(linhas, "2026-03-06", "L1")
    (linhas.add("2026-03-09", "08:30", "F1", "RED", "L1", "B1")
     .add("2026-03-09", "10:00", "F1", "REC", "L1", "B1", resultado="conforme"))
    resultado = linhas.tratar()
    _, descricoes = _rn025(resultado)
    assert descricoes.pop().endswith("; o REC conforme vale, e a ficha passa a ser encontrada (regra 7)")
    ficha = resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"]
    assert (ficha.situacao, ficha.data_achado, ficha.tentativas) == (ENCONTRADA, date(2026, 3, 9), 5)


def test_rn025_busca_dentro_das_tentativas_nao_e_sinalizada():
    linhas = Linhas()
    _busca_de_um_dia(linhas, "2026-03-02", "B1")
    _busca_de_um_dia(linhas, "2026-03-03", "B1")
    (linhas.add("2026-03-04", "08:30", "F1", "RED", "L1", "B1")
     .add("2026-03-04", "10:00", "F1", "REC", "L1", "B1", resultado="conforme"))
    assert _rn025(linhas.tratar()) == ([], set())


def test_rn017_chefe_cobrindo_lider_de_ferias_e_valido():
    """Base real: o chefe registra etapas de líder durante as férias do líder (regra 4)."""
    l = _por_linha(Linhas().add("2026-03-04", "08:30", "F1", "RED", "CH", "B1").tratar())[2]
    oc = ocorrencias(l, "RN-017")[0]
    assert oc.acao == "cobertura" and not l.sinalizado


def test_rn017_chefe_registrando_etapa_de_lider_sem_ausencia_e_sinalizado():
    l = _por_linha(Linhas().add("2026-03-02", "08:30", "F1", "RED", "CH", "B1").tratar())[2]
    assert ocorrencias(l, "RN-017")[0].acao == "sinalizado" and l.sinalizado


def test_rn021_red_ausente_e_inserida_como_registro_gerado():
    """Base real, F00035: REC no segundo dia sem a RED daquele dia (ADR-0012)."""
    linhas = Linhas()
    _busca_de_um_dia(linhas, "2026-03-04", "B1")
    linhas.add("2026-03-05", "09:16", "F1", "REC", "L1", "B1", resultado="conforme")
    resultado = linhas.tratar()
    gerados = [l for l in resultado.lancamentos if l.gerado]
    assert len(gerados) == 1
    red = gerados[0]
    assert (red.codigo, red.data, red.hora, red.hora_imputada) == ("RED", date(2026, 3, 5), time(8, 30), True)
    assert red.buscador_creditado == "B1" and red.linha is None and red.sinalizado
    assert ocorrencias(red, "RN-021")[0].acao == "inserido"
    assert resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"].tentativas == 2


def test_rn021_dia_com_red_nao_recebe_insercao():
    resultado = _busca_de_um_dia(Linhas(), "2026-03-04", "B1").tratar()
    assert not any(l.gerado for l in resultado.lancamentos)


# --- Período, fichas e coerência ---------------------------------------------
def test_periodo_inferido_ignora_datas_isoladas_fora_das_semanas_principais():
    datas = [date(2026, 2, 27)] + [date(2026, 3, d) for d in range(2, 14) for _ in range(5)] + [date(2026, 3, 18)]
    periodo = inferir_periodo(datas)
    assert (periodo.inicio, periodo.fim, periodo.informado) == (date(2026, 3, 2), date(2026, 3, 15), False)


def test_ficha_em_aberto_conta_ate_o_fim_do_periodo():
    resultado = _busca_de_um_dia(Linhas(), "2026-03-13", "B1").tratar()
    ficha = resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)["F1"]
    # De 13/03 08:30 até 16/03 00:00 (fim do período): 2 dias e 15,5 horas.
    assert ficha.situacao == EM_ABERTO and ficha.tempo_ate_corte_h == 63.5


def test_coerencia_aponta_ficha_comunicada_que_nao_foi_encontrada():
    resultado = Linhas().add("2026-03-02", "16:43", "F1", "COM", "CH").tratar()
    resumos = resumir_fichas(resultado.lancamentos, resultado.prioridades, PERIODO)
    assert verificar_coerencia(resumos) == ["F1: comunicada ao solicitante, mas a situação calculada é 'em_aberto'"]


# --- Parâmetros e leitura de valores ------------------------------------------
def test_acoes_que_sinalizam_existem_na_lista_de_acoes_do_banco():
    assert T.ACOES_QUE_SINALIZAM <= set(P.ACOES_DE_OCORRENCIA)


def test_id_de_lancamento_invalido_ou_gigante_vira_vazio():
    assert T._ler_id("152") == 152
    assert T._ler_id("abc") is None
    assert T._ler_id("9" * 19) is None   # não cabe num inteiro de 64 bits



# --- Cadastro com campos vazios (ADR-0014, P3) ----------------------------------
def _cadastro_sem(campo, id_colaborador):
    from tests.fabricas import cadastro
    cad = cadastro()
    original = cad.colaboradores[id_colaborador]
    cad.colaboradores[id_colaborador] = original.model_copy(update={campo: None} if campo != "expediente" else
                                                            {"horario_inicio": None, "horario_fim": None, "inicio_almoco": None})
    return cad


def test_p3_buscador_sem_expediente_usa_o_expediente_geral_da_equipe():
    linhas = Linhas().add("2026-03-06", "", "F1", "RED", "L1", "B1")  # RED sem hora: imputada pelo expediente
    resultado = T.tratar(linhas.lista, _cadastro_sem("expediente", "B1"), PERIODO)
    assert resultado.lancamentos[0].hora == time(8, 30)  # geral: 08:00 + 30 min


def test_p3_sem_data_de_inicio_a_verificacao_de_entrada_nao_se_aplica():
    linhas = (Linhas()
              .add("2026-03-03", "08:30", "F1", "RED", "L1", "B3")   # B3 só entraria em 05/03
              .add("2026-03-03", "16:30", "F1", "DEV", "L1", "B3"))
    resultado = T.tratar(linhas.lista, _cadastro_sem("data_inicio", "B3"), PERIODO)
    assert all(l.buscador_creditado == "B3" for l in resultado.lancamentos)


def test_p3_responsavel_sem_funcao_nao_e_julgado_pela_rn017():
    linhas = Linhas().add("2026-03-02", "08:30", "F1", "RED", "CH", "B1")  # chefe sem ausência: seria sinalizado
    resultado = T.tratar(linhas.lista, _cadastro_sem("funcao", "CH"), PERIODO)
    assert not ocorrencias(resultado.lancamentos[0], "RN-017")