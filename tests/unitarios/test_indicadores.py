"""
Testes dos indicadores (backend/services/indicadores.py), com bases pequenas montadas à mão.
Cada teste mostra o cálculo esperado no comentário.

Cadastro de teste (tests/fabricas.py): B1, B2, B3 buscadores (B2 de folga em 03/03;
B3 entra em 05/03); L1, L2 líderes (L2 de férias em 04/03); CH chefe. Jornada de 8 h.
"""
from datetime import date

from backend.services import indicadores as ind
from backend.services.horas_de_busca import DEVOLUCAO, REC_CONFORME
from backend.services.tratamento import Periodo
from tests.fabricas import PERIODO, Linhas

SEMANA_1 = Periodo(date(2026, 3, 2), date(2026, 3, 8))
SEMANA_2 = Periodo(date(2026, 3, 9), date(2026, 3, 15))


def _ficha_encontrada(l: Linhas, dia: str, ficha: str, buscador: str = "B1", lider: str = "L1") -> Linhas:
    return (l.add(dia, "08:30", ficha, "RED", lider, buscador)
             .add(dia, "10:00", ficha, "REC", lider, buscador, resultado="conforme"))


def _total(linhas, pessoa, papel, atividade):
    return next((x.total for x in linhas if (x.id_colaborador, x.papel, x.atividade) == (pessoa, papel, atividade)), 0)


# --- Pergunta 1 -------------------------------------------------------------
def test_um_rec_da_credito_a_quem_buscou_e_a_quem_registrou():
    producao = ind.producao(_ficha_encontrada(Linhas(), "2026-03-02", "F1").base(), PERIODO)
    assert _total(producao, "B1", ind.BUSCADOR, "REC conforme") == 1
    assert _total(producao, "L1", ind.RESPONSAVEL, "REC conforme") == 1
    assert _total(producao, "B1", ind.BUSCADOR, "RED") == 1


def test_red_inserida_conta_para_quem_buscou_mas_nao_para_quem_registraria():
    # Só o REC, sem RED no dia: o tratamento insere a RED (RN-021, ADR-0012).
    base = Linhas().add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme").base()
    producao = ind.producao(base, PERIODO)
    assert _total(producao, "B1", ind.BUSCADOR, "RED") == 1
    assert _total(producao, "L1", ind.RESPONSAVEL, "RED") == 0


def test_registro_descartado_nao_conta():
    l = _ficha_encontrada(Linhas(), "2026-03-02", "F1")
    l.add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme")  # cópia exata (RN-003)
    assert _total(ind.producao(l.base(), PERIODO), "B1", ind.BUSCADOR, "REC conforme") == 1


def test_producao_por_semana_e_por_hora_disponivel():
    # B1: um processo em cada semana; 10 dias × 8 h = 80 h disponíveis; 2 / 80 = 0,025 por hora.
    l = _ficha_encontrada(_ficha_encontrada(Linhas(), "2026-03-03", "F1"), "2026-03-10", "F2")
    linha = next(x for x in ind.producao(l.base(), PERIODO)
                 if (x.id_colaborador, x.papel, x.atividade) == ("B1", ind.BUSCADOR, "REC conforme"))
    assert linha.por_semana == {1: 1, 2: 1}
    assert linha.por_dia == {date(2026, 3, 3): 1, date(2026, 3, 10): 1}
    assert (linha.horas_disponiveis, linha.por_hora_disponivel) == (80.0, 0.025)


def test_rec_sem_resultado_de_conferencia_aparece_separado():
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "09:30", "F1", "REC", "L1", "B1"))
    assert _total(ind.producao(l.base(), PERIODO), "B1", ind.BUSCADOR, "REC sem resultado") == 1


def test_filtros_de_periodo_e_de_atividade():
    l = _ficha_encontrada(_ficha_encontrada(Linhas(), "2026-03-03", "F1"), "2026-03-10", "F2")
    so_rec_semana_2 = ind.producao(l.base(), SEMANA_2, atividade="REC")
    assert {(x.id_colaborador, x.atividade, x.total) for x in so_rec_semana_2} == {
        ("B1", "REC conforme", 1), ("L1", "REC conforme", 1)}


# --- Pergunta 2 -------------------------------------------------------------
def test_comparacao_usa_a_taxa_por_hora_disponivel():
    # B2: 2 processos em cada semana. Semana 1: folga em 03/03 -> 4 dias = 32 h; semana 2: 40 h.
    # Taxa: 2/32 = 0,0625 -> 2/40 = 0,05. Variação: (0,05 - 0,0625) / 0,0625 = -20%.
    l = Linhas()
    for dia, ficha in (("2026-03-02", "F1"), ("2026-03-04", "F2"), ("2026-03-09", "F3"), ("2026-03-10", "F4")):
        _ficha_encontrada(l, dia, ficha, buscador="B2")
    comparacao = ind.comparar(l.base(), SEMANA_1, SEMANA_2)
    b2 = next(x for x in comparacao.por_pessoa if (x.grupo, x.papel, x.atividade) == ("B2", ind.BUSCADOR, "REC conforme"))
    assert (b2.quantidade_referencia, b2.quantidade_comparada, b2.diferenca) == (2, 2, 0)
    assert (b2.horas_referencia, b2.horas_comparada) == (32.0, 40.0)
    assert (b2.taxa_referencia, b2.taxa_comparada, b2.variacao_percentual) == (0.0625, 0.05, -20.0)


def test_sem_producao_na_referencia_a_variacao_nao_e_calculavel():
    comparacao = ind.comparar(_ficha_encontrada(Linhas(), "2026-03-10", "F1").base(), SEMANA_1, SEMANA_2)
    b1 = next(x for x in comparacao.por_pessoa if (x.grupo, x.atividade) == ("B1", "REC conforme"))
    assert (b1.quantidade_referencia, b1.quantidade_comparada, b1.variacao_percentual) == (0, 1, None)


def test_total_por_funcao_usa_as_horas_de_todos_da_funcao():
    # Buscadores na semana 1: B1 40 h + B2 32 h (folga) + B3 16 h (entra em 05/03) = 88 h.
    comparacao = ind.comparar(_ficha_encontrada(Linhas(), "2026-03-02", "F1").base(), SEMANA_1, SEMANA_2)
    grupo = next(x for x in comparacao.por_funcao if (x.grupo, x.papel, x.atividade) == ("Buscador", ind.BUSCADOR, "REC conforme"))
    assert (grupo.quantidade_referencia, grupo.horas_referencia, grupo.horas_comparada) == (1, 88.0, 120.0)


def test_semanas_do_periodo_cortadas_nas_pontas():
    # 04/03 é quarta: a semana 1 vai de quarta a domingo (08/03); a 2, de 09/03 até o fim (11/03).
    assert ind.semanas_do_periodo(Periodo(date(2026, 3, 4), date(2026, 3, 11))) == [
        Periodo(date(2026, 3, 4), date(2026, 3, 8)), Periodo(date(2026, 3, 9), date(2026, 3, 11))]
    assert ind.semanas_do_periodo(PERIODO) == [SEMANA_1, SEMANA_2]
    assert ind.semanas_do_periodo(Periodo(date(2026, 3, 5), date(2026, 3, 5))) == [
        Periodo(date(2026, 3, 5), date(2026, 3, 5))]


def test_evolucao_compara_cada_semana_com_a_anterior():
    # Mesmo caso da comparação: B2 com 2 encontradas em cada semana; a evolução é a mesma conta.
    l = Linhas()
    for dia, ficha in (("2026-03-02", "F1"), ("2026-03-04", "F2"), ("2026-03-09", "F3"), ("2026-03-10", "F4")):
        _ficha_encontrada(l, dia, ficha, buscador="B2")
    base = l.base()
    evolucao = ind.evolucao(base, PERIODO)
    assert evolucao.semanas == [SEMANA_1, SEMANA_2]
    assert evolucao.comparacoes == [ind.comparar(base, SEMANA_1, SEMANA_2)]


def test_evolucao_de_uma_semana_so_nao_tem_comparacao():
    evolucao = ind.evolucao(_ficha_encontrada(Linhas(), "2026-03-02", "F1").base(), SEMANA_1)
    assert (evolucao.semanas, evolucao.comparacoes) == ([SEMANA_1], [])


def test_evolucao_com_tres_semanas_faz_duas_comparacoes_encadeadas():
    # Semanas 1, 2 e 3: compara 2 com 1 e 3 com 2 (a semana 2 é o "comparado" de uma e a "referência" da outra).
    semana_3 = Periodo(date(2026, 3, 16), date(2026, 3, 22))
    evolucao = ind.evolucao(_ficha_encontrada(Linhas(), "2026-03-02", "F1").base(),
                            Periodo(date(2026, 3, 2), date(2026, 3, 22)))
    assert [(c.referencia, c.comparado) for c in evolucao.comparacoes] == [(SEMANA_1, SEMANA_2), (SEMANA_2, semana_3)]


def test_semanas_padrao():
    assert ind.semanas_padrao(PERIODO) == (SEMANA_1, SEMANA_2)
    assert ind.semanas_padrao(SEMANA_1) is None  # uma semana só


def test_arredondamento_escolar():
    assert ind.arredondar(-6.25, 1) == -6.3 and ind.arredondar(0.03125, 4) == 0.0313


# --- Pergunta 4 -------------------------------------------------------------
def test_qualidade_classifica_cada_linha_uma_vez():
    l = Linhas()
    _ficha_encontrada(l, "2026-03-02", "F1")                                        # linhas 2 e 3
    l.add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme")      # 4: cópia (RN-003)
    l.add("2026-03-02", "08:30", "F2", "red", "L1", "B1")                             # 5: minúsculas (RN-001)
    l.add("2026-03-02", "16:30", "F2", "DEV", "L1", "B1")                             # 6
    l.add("2026-03-04", "08:30", "F3", "RED", "CH", "B1")                             # 7: chefe cobrindo L2 (RN-017)
    l.add("2026-03-04", "", "F3", "REC", "CH", "B1", resultado="conforme")            # 8: cobertura + sem hora (RN-020)
    q = ind.qualidade(l.base())
    assert (q.linhas_do_arquivo, q.linhas_com_problema, q.percentual_com_problema) == (7, 3, 42.9)
    assert (q.descartadas, q.sinalizadas, q.corrigidas) == (1, 1, 1)
    assert (q.linhas_so_com_situacao_valida, q.registros_inseridos) == (1, 0)
    cobertura = next(r for r in q.por_regra if r.regra == "RN-017")
    assert (cobertura.acao, cobertura.ocorrencias, cobertura.e_problema) == ("cobertura", 2, False)


# --- Perguntas 5 e 6 ----------------------------------------------------------
def _dois_resultados_no_dia() -> Linhas:
    # B1 em 02/03: F1 encontrada às 10:30, F2 devolvida às 16:30 (ver test_horas_de_busca).
    return (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
            .add("2026-03-02", "08:30", "F2", "RED", "L1", "B1")
            .add("2026-03-02", "10:30", "F1", "REC", "L1", "B1", resultado="conforme")
            .add("2026-03-02", "16:30", "F2", "DEV", "L1", "B1"))


def test_jornada_registrada_e_distribuicao_das_horas():
    # Só o dia 02/03: B1 tinha 8 h; buscou 7 h (87,5%): 1 h terminou em REC conforme e 6 h em DEV.
    dia = Periodo(date(2026, 3, 2), date(2026, 3, 2))
    b1 = next(p for p in ind.jornada(_dois_resultados_no_dia().base(), dia).por_pessoa if p.id_colaborador == "B1")
    assert (b1.horas_disponiveis, b1.horas_em_busca, b1.percentual_em_busca, b1.horas_sem_busca) == (8.0, 7.0, 87.5, 1.0)
    assert (b1.horas_por_fechamento[REC_CONFORME], b1.horas_por_fechamento[DEVOLUCAO]) == (1.0, 6.0)
    assert b1.distribuicao_percentual == {"rec_conforme": 12.5, "rec_divergente": 0.0, "rec_sem_resultado": 0.0,
                                          "dev": 75.0, "repasse": 0.0, "sem_busca_registrada": 12.5}


def test_totais_somam_as_pessoas_da_funcao():
    # Em 02/03: buscadores B1 (8 h) e B2 (8 h) disponíveis; B3 ainda não entrou (0 h). Busca: 7 h.
    dia = Periodo(date(2026, 3, 2), date(2026, 3, 2))
    jornada = ind.jornada(_dois_resultados_no_dia().base(), dia)
    buscadores = next(t for t in jornada.por_funcao if t.grupo == "Buscador")
    assert (buscadores.pessoas, buscadores.horas_disponiveis, buscadores.horas_em_busca) == (3, 16.0, 7.0)
    assert buscadores.percentual_em_busca == 43.8  # 7 / 16 = 43,75%
    # Equipe: 6 pessoas, mas B3 ainda não tinha entrado: 5 × 8 h = 40 h.
    assert (jornada.equipe.pessoas, jornada.equipe.horas_disponiveis) == (6, 40.0)


def test_pessoa_sem_expediente_fica_fora_das_somas_e_e_contada():
    base = _dois_resultados_no_dia().base()
    base.cadastro.colaboradores["B1"] = base.cadastro.colaboradores["B1"].model_copy(
        update={"horario_inicio": None, "horario_fim": None, "inicio_almoco": None})
    jornada = ind.jornada(base, Periodo(date(2026, 3, 2), date(2026, 3, 2)))
    b1 = next(p for p in jornada.por_pessoa if p.id_colaborador == "B1")
    assert (b1.horas_disponiveis, b1.horas_em_busca, b1.percentual_em_busca) == (8.0, None, None)
    assert jornada.equipe.pessoas_sem_calculo == 1


def test_buscas_indeterminadas_sao_contadas_por_pessoa():
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "", "F1", "REC", "L1", "B1", resultado="conforme"))
    b1 = next(p for p in ind.jornada(l.base(), PERIODO).por_pessoa if p.id_colaborador == "B1")
    assert (b1.buscas_indeterminadas, b1.horas_em_busca) == (1, 0.0)


# --- Pergunta 7 -------------------------------------------------------------
def test_dias_sem_registro_e_sem_ausencia():
    # 02 e 03/03. Com registro: B1 e L1 em 02/03. B2 de folga em 03/03; B3 só entra em 05/03.
    l = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
         .add("2026-03-02", "16:30", "F1", "DEV", "L1", "B1"))
    dias = ind.dias_sem_registro(l.base(), Periodo(date(2026, 3, 2), date(2026, 3, 3)))
    assert [(d.data.day, d.id_colaborador) for d in dias] == [
        (2, "B2"), (2, "CH"), (2, "L2"),
        (3, "B1"), (3, "CH"), (3, "L1"), (3, "L2"),
    ]


# --- Pergunta 8 -------------------------------------------------------------
def _tres_fichas() -> Linhas:
    l = Linhas()
    # F1: busca em 02/03 sem sucesso; encontrada em 03/03 às 10:30 e comunicada.
    l.add("2026-03-02", "08:30", "F1", "RED", "L1", "B1").add("2026-03-02", "16:30", "F1", "DEV", "L1", "B1")
    l.add("2026-03-03", "08:30", "F1", "RED", "L1", "B1")
    l.add("2026-03-03", "10:30", "F1", "REC", "L1", "B1", resultado="conforme")
    l.add("2026-03-03", "16:30", "F1", "ENC", "L1").add("2026-03-03", "16:45", "F1", "COM", "CH")
    # F2: busca em 02/03 sem sucesso, e nada mais: em aberto.
    l.add("2026-03-02", "08:30", "F2", "RED", "L1", "B1").add("2026-03-02", "16:30", "F2", "DEV", "L1", "B1")
    # F3: busca em 09/03 e registrada como não localizada em 10/03.
    l.add("2026-03-09", "08:30", "F3", "RED", "L1", "B1").add("2026-03-09", "16:30", "F3", "DEV", "L1", "B1")
    l.add("2026-03-10", "09:00", "F3", "PER", "CH")
    return l


def test_solicitacoes_no_periodo_inteiro():
    # F1: de 02/03 08:30 a 03/03 10:30 = 26 h. F2 (em aberto): de 02/03 08:30 ao corte, 16/03 00:00 = 327,5 h.
    s = ind.solicitacoes(_tres_fichas().base(), PERIODO)
    assert (s.atendidas, s.atendidas_comunicadas, s.nao_atendidas, s.em_aberto) == (1, 1, 1, 1)
    assert (s.tempo_medio_encontradas_h, s.tempo_medio_com_em_aberto_h) == (26.0, 176.75)  # (26 + 327,5) / 2


def test_solicitacoes_sao_vistas_na_data_final_do_filtro():
    # Semana 1: F3 ainda não existia; F2 em aberto até 09/03 00:00 = 159,5 h.
    s1 = ind.solicitacoes(_tres_fichas().base(), SEMANA_1)
    assert (s1.atendidas, s1.nao_atendidas, s1.em_aberto) == (1, 0, 1)
    assert s1.tempo_medio_com_em_aberto_h == 92.75  # (26 + 159,5) / 2
    # Semana 2: F1 já tinha sido atendida antes; F3 foi dada como não localizada; F2 segue em aberto.
    s2 = ind.solicitacoes(_tres_fichas().base(), SEMANA_2)
    assert (s2.atendidas, s2.nao_atendidas, s2.em_aberto) == (0, 1, 1)
    assert (s2.tempo_medio_encontradas_h, s2.tempo_medio_com_em_aberto_h) == (None, 327.5)


def test_quinta_tentativa_sem_localizacao_e_nao_atendida_mesmo_sem_per():
    # ADR-0023, decisão 1: a ficha é encerrada na 5ª tentativa (10/03, do líder), sem o PER.
    l = Linhas()
    for dia, quem in (("2026-03-04", "B1"), ("2026-03-05", "B1"), ("2026-03-06", "B1"), ("2026-03-09", "B1"),
                      ("2026-03-10", "L1")):
        l.add(dia, "08:30", "F1", "RED", "L1", quem).add(dia, "16:30", "F1", "DEV", "L1", quem)
    s1 = ind.solicitacoes(l.base(), SEMANA_1)    # até 08/03: 3 tentativas, ainda em aberto
    assert (s1.nao_atendidas, s1.em_aberto) == (0, 1)
    s2 = ind.solicitacoes(l.base(), SEMANA_2)    # a 5ª foi em 10/03: não atendida na semana 2
    assert (s2.nao_atendidas, s2.em_aberto) == (1, 0)