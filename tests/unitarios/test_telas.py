"""
Testes do que as telas mostram (backend/services/telas.py, ADR-0021): como os números já
calculados viram textos curtos, barras e gráficos. Usa a base de tests/fabricas.py
(base_de_acompanhamento): F1, F2 e F5 encontradas; F3 (urgente) em busca; F4 não localizada.
"""
from datetime import date

from backend.services import acompanhamento as A
from backend.services import telas as T
from backend.services.alertas import alertas_do_dia
from backend.services.consulta_de_fichas import ENCONTRADAS, consultar_fichas, fichas_do_dia, filtrar, resumo_do_dia
from backend.services.disparidade import ABAIXO, ACIMA, DENTRO, Disparidade, LinhaDisparidade, disparidade
from tests.fabricas import PERIODO, Linhas, base_de_acompanhamento, cadastro


def _tela(disp=None):
    return T.tela_de_produtividade(A.produtividade(base_de_acompanhamento(), PERIODO), disp)


def test_iniciais_do_avatar():
    assert (T.iniciais("Carla Mendes"), T.iniciais("Ana Maria Souza"), T.iniciais("C05")) == ("CM", "AS", "C05")


def test_variacao_entre_semanas_em_palavras():
    # 42 contra 38: 4 / 38 = 10,5% -> 11%. 38 contra 42: 4 / 42 = 9,5% -> 10%.
    assert [T._variacao(42, 38), T._variacao(38, 42), T._variacao(5, 5), T._variacao(3, 0)] == [
        "11% a mais", "10% a menos", "o mesmo número", "antes, nenhuma"]


# --- Acompanhar produtividade -------------------------------------------------------

def test_cartao_das_fichas_encontradas():
    tela = _tela()
    assert (tela.periodo, tela.dias_uteis) == ("02/03/2026 a 15/03/2026", "10 dias úteis")
    a = tela.encontradas
    assert (a.numero, a.complemento) == ("3", "fichas encontradas no período")
    # Melhor dia: o primeiro com mais encontradas (02/03, 1). Média: 3 / 10 dias úteis = 0,3.
    # Semanas: 3 na primeira e 0 na última.
    assert a.destaques == [T.Destaque("Melhor dia", "1", "02/03 (seg)"),
                           T.Destaque("Média por dia útil", "0,3", "em 10 dias úteis"),
                           T.Destaque("Última semana", "0", "3 na anterior (100% a menos)")]
    assert a.grafico.cabecalho == ["Dia", "Encontradas", "Buscas"]
    assert a.grafico.linhas[0] == ["02/03 (seg)", "1", "2"]
    assert a.grafico.nota is None              # período longo: sem dias de contexto


def test_cartao_das_fichas_em_busca():
    b = _tela().em_busca
    assert (b.numero, b.complemento) == ("1", "ficha continuava em busca no fim de 15/03/2026")
    assert b.frases == ["A mais antiga é a F3, em busca desde 03/03 às 09:00.",
                        "1 ficha foi dada como não localizada no período."]
    # Urgentes: F2 (encontrada) e F3 (em busca).
    assert (b.urgentes, b.urgentes_largura, b.urgentes_texto) == ("1 de 2", 50, "urgente ainda em busca")
    assert b.pulso is not None and b.pulso_tabela[0] == ("02/03 (seg)", "1")


def test_cartao_das_buscas_ate_encontrar():
    c = _tela().buscas
    # Na 1ª busca: F1 e F5 (2 de 3 = 67%); na 2ª: F2. O tempo médio saiu do painel (ADR-0022).
    assert (c.numero, c.complemento) == ("67%", "das fichas foram encontradas já na 1ª busca")
    assert [(m.rotulo, m.valor, m.largura, m.detalhe) for m in c.por_buscas] == [
        ("Na 1ª busca", "2", 100, "67%"), ("Na 2ª busca", "1", 50, "33%"), ("Na 3ª busca", "0", 0, "0%"),
        ("Na 4ª busca", "0", 0, "0%"), ("Na 5ª busca ou depois", "0", 0, "0%")]


def test_cartao_das_buscas_sem_nenhuma_ficha_encontrada():
    base = Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1").base()
    c = T.tela_de_produtividade(A.produtividade(base, PERIODO), None).buscas
    assert (c.numero, c.por_buscas) == (None, [])


def test_cartao_das_areas():
    d = _tela().areas
    assert [(m.rotulo, m.valor, m.largura, m.detalhe) for m in d.areas] == [
        ("Área 1", "100%", 100, "2 de 2 buscas · 1 ficha ainda em busca"),
        ("Área 2", "33%", 33, "1 de 3 buscas")]
    assert d.notas == []


def test_buscas_sem_area_ficam_numa_nota():
    base = (Linhas()
            .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1", area="")
            .add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", area="", resultado="conforme")
            .base())
    d = T.tela_de_produtividade(A.produtividade(base, PERIODO), None).areas
    assert (d.areas, d.notas) == ([], ["1 busca sem área informada ficou fora desta conta."])


def test_cartao_das_pessoas():
    e = _tela().pessoas
    [equipe] = e.grupos                         # só a Equipe 1 tem quem buscou
    assert (equipe.nome, equipe.resumo) == ("Equipe 1", "4 buscas · 2 encontradas")
    b1, b2 = equipe.pessoas
    # B1: 2 buscas, as 2 encontraram; B2: 2 buscas, nenhuma encontrou. Os dois buscaram o máximo (2).
    assert (b1.nome, b1.encontradas, b1.buscas, b1.por_dia, b1.largura) == ("Pessoa B1", "2", "2", "0,2 por dia", 100)
    assert b1.partes == [T.Parte(T.AZUL, 100, "2 encontraram a ficha")]
    assert b2.partes == [T.Parte(T.LARANJA, 100, "2 não encontraram")]
    assert e.notas[0] == ("Sem buscas no período: Pessoa B3 (Buscador), Pessoa CH (Chefe do núcleo), "
                          "Pessoa L1 (Líder de equipe), Pessoa L2 (Líder de equipe).")
    assert e.notas[1].startswith("Dia útil sem nenhum registro: Pessoa B1 (8 dias), Pessoa B2 (7 dias)")
    assert e.notas[2] == "1 busca sem buscador identificado ficou fora das barras."
    assert e.jornada.endswith("da jornada da equipe com pelo menos uma ficha em busca.")
    assert e.padrao is None                     # sem a permissão, a comparação nem é calculada


def test_padrao_dos_colegas_com_poucos_dados_ou_sem_ninguem_fora():
    # Na base pequena, ninguém tem as 10 tentativas mínimas: o grupo não pode ser comparado.
    d = disparidade(base_de_acompanhamento(), PERIODO)
    assert _tela(d).pessoas.padrao == T.PadraoDosColegas(
        "Poucos dados no período para comparar cada pessoa com os colegas.", [])
    ninguem = Disparidade(PERIODO, "Buscador", 40.0, 10, 4, 3, [], [], None, 0)
    assert _tela(ninguem).pessoas.padrao == T.PadraoDosColegas("Ninguém fora do padrão dos colegas no período.", [])


# --- Operadores ---------------------------------------------------------------------

def test_lista_de_operadores_em_ordem_alfabetica():
    lista = T.lista_de_operadores(cadastro().colaboradores)
    assert [x.nome for x in lista] == ["Pessoa B1", "Pessoa B2", "Pessoa B3", "Pessoa CH", "Pessoa L1", "Pessoa L2"]
    assert lista[0] == T.ItemDaLista("B1", "Pessoa B1", "PB")


def _operador(pessoa, disp=None):
    return T.tela_do_operador(A.operador(base_de_acompanhamento(), pessoa, PERIODO), "02/03/2026 a 15/03/2026", disp)


def test_operador_que_busca():
    o = _operador("B2")
    assert (o.nome, o.descricao) == ("Pessoa B2", "Buscador · Equipe 1")
    assert (o.numero, o.complemento) == ("0", "fichas encontradas em 2 buscas")
    assert o.por_dia == "0,2 buscas por dia disponível"
    assert o.grafico.titulo == "Buscas por dia" and o.grafico.legenda
    assert o.grafico.linhas[0] == ["02/03 (seg)", "0", "1"]
    # Folga em 03/03: 9 de 10 dias úteis, e a ausência aparece ao lado.
    assert o.destaques[0] == T.Destaque("Dias disponíveis", "9", "de 10 dias úteis · 1 ausência")
    assert [d.rotulo for d in o.destaques] == ["Dias disponíveis", "Jornada em busca", "Dias sem registro"]
    assert o.comparacao is None


def test_operador_que_so_registra_etapas():
    o = _operador("L1")
    assert (o.numero, o.por_dia) == ("11", "")
    assert o.complemento == "etapas registradas (lançamentos em que a pessoa é a responsável)"
    assert o.grafico.titulo == "Etapas registradas por dia" and not o.grafico.legenda


def test_operador_sem_nenhuma_busca_nem_registro_nao_tem_grafico():
    o = _operador("B3")
    assert (o.numero, o.complemento, o.grafico) == ("0", "fichas encontradas em 0 buscas", None)


def test_operador_que_busca_e_registra_mostra_as_etapas_nos_destaques():
    # O líder L1 buscou a F1 ele mesmo: 1 busca e 2 etapas registradas (RED e REC).
    base = (Linhas()
            .add("2026-03-02", "08:30", "F1", "RED", "L1", "L1")
            .add("2026-03-02", "10:00", "F1", "REC", "L1", "L1", resultado="conforme")
            .base())
    o = T.tela_do_operador(A.operador(base, "L1", PERIODO), "", None)
    assert (o.numero, o.complemento) == ("1", "ficha encontrada em 1 busca")
    assert o.destaques[-1] == T.Destaque("Etapas registradas", "2", "como responsável pelo lançamento")


def test_comparacao_do_operador_traduz_a_situacao():
    d = disparidade(base_de_acompanhamento(), PERIODO)
    b1, l1 = _operador("B1", d).comparacao, _operador("L1", d).comparacao
    assert (b1.situacao, b1.classe) == ("Dados insuficientes", "sem-dados")
    assert b1.motivo.startswith("2 tentativas no período, 0 em áreas com dados suficientes dos colegas")
    assert (l1.situacao, l1.classe) == ("Fora da comparação", "sem-dados")
    assert "não avalia o desempenho de ninguém" in b1.aviso


# --- Sino de alertas (ADR-0022 e ADR-0023) ------------------------------------------

def _linha(pessoa, nome, situacao, encontradas=3, esperadas=7.2):
    return LinhaDisparidade(pessoa, nome, "Buscador", "Equipe 1", situacao, "motivo", 19, encontradas, esperadas,
                            None, None, [], 0, 10, [], None, None)


def _comparacao(*linhas):
    return Disparidade(PERIODO, "Buscador", 40.0, 10, 10, 3, [], list(linhas), None, 0)


def test_sino_mostra_so_quem_esta_abaixo_do_padrao_em_ordem_alfabetica():
    sino = T.sino_de_produtividade(_comparacao(_linha("B2", "Zélia Souza", ABAIXO), _linha("B1", "Carla Lima", ACIMA, 19, 12.8),
                              _linha("B3", None, ABAIXO, 1, 4.25), _linha("B4", "Ana Reis", DENTRO)))
    # Acima do padrão não é alerta; quem está dentro, também não. B3 sem nome no cadastro: o id.
    assert [(a.id_colaborador, a.nome) for a in sino.alertas] == [("B3", "B3"), ("B2", "Zélia Souza")]
    assert sino.alertas[1].detalhe == "Encontrou 3 fichas; pela taxa dos colegas nas mesmas áreas, o esperado era 7,2."
    assert sino.alertas[0].detalhe.startswith("Encontrou 1 ficha;")   # 4,25 -> "4,3": uma casa, sem vírgulas a mais
    assert sino.alertas[0].detalhe.endswith("o esperado era 4,3.")
    assert sino.periodo == "02/03/2026 a 15/03/2026"
    assert "não avalia o desempenho de ninguém" in sino.aviso


def test_sino_sem_ninguem_abaixo_ou_com_poucos_dados():
    assert T.sino_de_produtividade(_comparacao(_linha("B1", "Carla Lima", ACIMA))).alertas == []
    assert T.sino_de_produtividade(_comparacao()).vazio == "Ninguém abaixo do padrão dos colegas."
    # Na base pequena, ninguém tem as 10 tentativas mínimas: o grupo não pode ser comparado.
    sino = T.sino_de_produtividade(disparidade(base_de_acompanhamento(), PERIODO))
    assert (sino.alertas, sino.vazio) == ([], "Poucos dados para comparar cada pessoa com os colegas.")


def _alertas_de_05_03():
    dia = date(2026, 3, 5)
    return alertas_do_dia(consultar_fichas(base_de_acompanhamento(), dia), dia, True)


def test_sino_junta_fichas_e_produtividade_e_conta_os_dois():
    fichas = T.sino_de_fichas(_alertas_de_05_03(), date(2026, 3, 5))
    # Em 05/03, F3 (urgente) estava na fila sem busca (urgente) e F5 foi encontrada (informativo, fica de fora).
    assert [(a.id_ficha, a.nivel, a.rotulo, a.icone) for a in fichas.alertas] == [("F3", "urgente", "Urgente", "alerta")]
    assert fichas.alertas[0].resumo == "F3 · Estava na fila e não foi buscada."
    assert (fichas.dia, fichas.valor_do_dia) == ("05/03/2026", "2026-03-05")
    produtividade = T.sino_de_produtividade(_comparacao(_linha("B2", "Zélia Souza", ABAIXO)))
    sino = T.sino(fichas, produtividade)
    assert sino.quantidade == 2
    assert sino.descricao == "1 alerta de ficha e 1 pessoa abaixo do padrão dos colegas"
    assert T.sino(fichas, None).descricao == "1 alerta de ficha"
    assert T.sino(None, None) is None
    vazio = T.sino(T.sino_de_fichas([], date(2026, 3, 5)), None)
    assert (vazio.quantidade, vazio.descricao, vazio.fichas.vazio) == (
        0, "nenhum", "Nenhuma ficha urgente ou que precise de atenção.")


# --- Fichas -------------------------------------------------------------------------

NOMES = {i: c.nome for i, c in cadastro().colaboradores.items()}


def test_tela_de_fichas():
    todas = consultar_fichas(base_de_acompanhamento())
    encontradas = [f for f in todas if f.encontrada]
    tela = T.tela_de_fichas(todas, encontradas, ENCONTRADAS, date(2026, 3, 15), NOMES)
    assert tela.referencia == "Situação no fim de 15/03/2026, último dia da base."
    assert [(a.rotulo, a.quantidade, a.atual) for a in tela.abas] == [
        ("Todas", "5", False), ("Encontradas", "3", True), ("Pendentes", "1", False),
        ("Não encontradas", "1", False), ("Com 5 tentativas", "0", False)]
    f1, f2, f5 = tela.linhas
    assert (f1.situacao, f1.quando, f1.quem, f1.quem_id) == ("Encontrada", "02/03/2026 às 10:00", "Pessoa B1", "B1")
    assert (f1.prioridade, f1.tentativas, f1.detalhe) == ("Normal", "1 de 5", "na 1ª tentativa · busca encerrada")
    assert f2.urgente and f2.prioridade == "Urgente" and f2.quando == "03/03/2026 às 10:30"
    # F2: B2 buscou e devolveu na segunda; B1 encontrou na terça. Cada tentativa com a data, quem e o resultado.
    assert [(x.numero, x.data, x.quem, x.resultado) for x in f2.lista] == [
        ("1ª", "02/03/2026 (seg)", "Pessoa B2", "devolvida sem localizar"),
        ("2ª", "03/03/2026 (ter)", "Pessoa B1", "encontrada (conferência conforme)")]
    # F5 não tem buscador identificado: a tela diz isso, sem link para uma pessoa.
    assert (f5.quem, f5.quem_id) == ("não identificado", None)
    assert f5.distribuida is None                                   # a base pequena não tem DIS
    assert tela.dia is None and tela.resumo == [] and tela.alertas is None


def test_fichas_nao_encontradas_dizem_por_que():
    todas = consultar_fichas(base_de_acompanhamento())
    linhas = {x.id_ficha: x for x in T.tela_de_fichas(todas, todas, None, date(2026, 3, 15), NOMES).linhas}
    assert (linhas["F3"].classe, linhas["F3"].situacao, linhas["F3"].detalhe) == (
        "em-busca", "Pendente", "volta para a fila do próximo dia útil")
    assert (linhas["F4"].classe, linhas["F4"].situacao, linhas["F4"].detalhe, linhas["F4"].quando) == (
        "nao-localizada", "Não encontrada", "não localizada (PER) com 1 de 5 tentativas", None)


def test_tela_do_dia_mostra_a_tentativa_quem_buscou_e_os_alertas():
    base, dia = base_de_acompanhamento(), date(2026, 3, 3)
    ate = consultar_fichas(base, dia)
    do_dia = fichas_do_dia(ate, dia, True)
    tela = T.tela_do_dia(do_dia, filtrar(do_dia, None, None), None, dia, NOMES, resumo_do_dia(ate, dia),
                         alertas_do_dia(ate, dia, True), True)
    assert tela.dia == "03/03/2026 (ter)" and tela.aviso is None
    assert [(d.rotulo, d.valor) for d in tela.resumo] == [
        ("Distribuídas", "0"), ("Buscadas", "2"), ("Encontradas", "1"), ("Na fila", "1"),
        ("Encerradas sem localização", "0")]
    linhas = {x.id_ficha: x for x in tela.linhas}
    assert (linhas["F2"].tentativa_do_dia, linhas["F2"].quem_buscou, linhas["F2"].resultado_do_dia) == (
        "2 de 5", "Pessoa B1", "encontrada (conferência conforme)")
    assert (linhas["F3"].tentativa_do_dia, linhas["F3"].resultado_do_dia) == ("1 de 5", "sem devolução registrada")
    q = tela.alertas
    assert (q.dia, q.valor_do_dia, q.contagem) == ("03/03/2026", "2026-03-03", "1 urgente · 1 informativo")
    assert [a.id_ficha for a in q.principais] == ["F3"] and [a.id_ficha for a in q.informativos] == ["F2"]


def test_casos_fora_da_regra_aparecem_no_dia_com_o_motivo():
    # Casos que a base fornecida não tem, mas a de verificação pode ter. Na segunda, 09/03:
    # - G1, encerrada na 5ª tentativa sem localização (06/03), é encontrada fora da regra (RN-025);
    # - G2 é distribuída e não é buscada;
    # - G3, devolvida na sexta, fica na fila sem busca, num dia em que o núcleo trabalhou;
    # - G4, com 2 tentativas, recebe o PER sem ser buscada no dia.
    linhas = Linhas()
    for dia, quem in (("2026-03-02", "B1"), ("2026-03-03", "B1"), ("2026-03-04", "B1"), ("2026-03-05", "B1"),
                      ("2026-03-06", "L1")):
        linhas.add(dia, "08:30", "G1", "RED", "L1", quem).add(dia, "16:30", "G1", "DEV", "L1", quem)
    (linhas.add("2026-03-09", "08:30", "G1", "RED", "L1", "B1")
     .add("2026-03-09", "10:00", "G1", "REC", "L1", "B1", resultado="conforme")
     .add("2026-03-09", "14:00", "G2", "DIS", "CH")
     .add("2026-03-06", "08:30", "G3", "RED", "L1", "B2").add("2026-03-06", "16:30", "G3", "DEV", "L1", "B2"))
    for dia in ("2026-03-05", "2026-03-06"):
        linhas.add(dia, "08:30", "G4", "RED", "L1", "B1").add(dia, "16:30", "G4", "DEV", "L1", "B1")
    linhas.add("2026-03-09", "09:00", "G4", "PER", "CH")
    base, dia = linhas.base(), date(2026, 3, 9)
    ate = consultar_fichas(base, dia)
    do_dia = fichas_do_dia(ate, dia, True)
    tela = T.tela_do_dia(do_dia, do_dia, None, dia, NOMES, resumo_do_dia(ate, dia), alertas_do_dia(ate, dia, True),
                         True)
    l = {x.id_ficha: x for x in tela.linhas}
    assert (l["G1"].situacao, l["G1"].detalhe, l["G1"].tentativa_do_dia) == (
        "Encontrada", "depois do encerramento (RN-025)", "não conta (já encerrada)")
    assert [x.numero for x in l["G1"].lista] == ["1ª", "2ª", "3ª", "4ª", "5ª", "não conta"]
    assert (l["G2"].situacao, l["G2"].detalhe, l["G2"].tentativa_do_dia) == (
        "Pendente", "distribuída, ainda sem busca", "distribuída, sem busca no dia")
    assert (l["G3"].tentativa_do_dia, l["G3"].detalhe) == ("na fila, sem busca no dia", "volta para a fila do próximo dia útil")
    assert (l["G4"].situacao, l["G4"].tentativa_do_dia, l["G4"].resultado_do_dia) == (
        "Não encontrada", "sem busca no dia", "não localizado (PER) registrado no dia")
    assert [(d.rotulo, d.valor) for d in tela.resumo][-1] == ("Buscas fora da regra", "1")
    # Todos de atenção, do tipo mais grave para o menos grave; a distribuída é informativa.
    assert [a.id_ficha for a in tela.alertas.principais] == ["G4", "G3", "G1"]
    assert [a.id_ficha for a in tela.alertas.informativos] == ["G2"]
