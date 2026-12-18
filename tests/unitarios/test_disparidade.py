"""
Testes da regra de disparidade da pergunta 3 (backend/services/disparidade.py, ADR-0016 e
ADR-0017), com bases pequenas montadas à mão. Cada teste mostra a conta esperada no comentário.

Cada pessoa é comparada com a taxa dos COLEGAS na área: os totais da área menos as
tentativas e as encontradas dela (ADR-0017).

Cadastro de teste (tests/fabricas.py): B1, B2, B3 buscadores (B2 de folga em 03/03;
B3 entra em 05/03); L1, L2 líderes; CH chefe. As tentativas são lançadas de 09/03 a 13/03,
quando os três buscadores estão disponíveis.

Os mínimos são passados como argumento, para que as bases de teste sejam pequenas.
Os valores oficiais ficam em backend/config/parametros.py.
"""
from backend.config import parametros as P
from backend.services import disparidade as disp
from backend.services.tratamento import Periodo
from tests.fabricas import PERIODO, Linhas

DIAS = ["2026-03-09", "2026-03-10", "2026-03-11", "2026-03-12", "2026-03-13"]
A1, A2 = "Área 1", "Área 2"


class Base:
    """Lança tentativas de um buscador: RED às 08:30 e REC conforme (encontrada) ou DEV."""

    def __init__(self):
        self.linhas = Linhas()
        self._fichas = 0

    def tentativas(self, buscador, area, quantas, encontradas, lider="L1"):
        for i in range(quantas):
            self._fichas += 1
            ficha, dia = f"F{self._fichas:03}", DIAS[i % len(DIAS)]
            self.linhas.add(dia, "08:30", ficha, "RED", lider, buscador, area=area)
            if i < encontradas:
                self.linhas.add(dia, "10:00", ficha, "REC", lider, buscador, area=area, resultado="conforme")
            else:
                self.linhas.add(dia, "16:30", ficha, "DEV", lider, buscador, area=area)
        return self

    def calcular(self, periodo=PERIODO, limite=0.40, minimo_da_pessoa=4, minimo_da_area=4, minimo_de_pessoas=3):
        return disp.disparidade(self.linhas.base(), periodo, limite, minimo_da_pessoa, minimo_da_area,
                                minimo_de_pessoas)


def _pessoa(resultado, id_):
    return next(p for p in resultado.pessoas if p.id_colaborador == id_)


# --- A conta ----------------------------------------------------------------
def test_razao_compara_as_encontradas_com_as_esperadas_pela_taxa_dos_colegas():
    # Totais: Área 1 = 12 tentativas, 9 encontradas (75%); Área 2 = 12 tentativas, 2 encontradas (16,7%).
    # B1 (A1: 4 t, 2 e; A2: 4 t, 0 e). Colegas: A1 = 8 t, 7 e (7/8); A2 = 8 t, 2 e (1/4).
    #    esperadas = 4 × 7/8 + 4 × 1/4 = 4,5; razão = 2 ÷ 4,5 = 0,44 -> abaixo.
    # B2 (A1: 4/4; A2: 4/0). Colegas: A1 = 5/8; A2 = 2/8. esperadas = 2,5 + 1 = 3,5; razão = 4 ÷ 3,5 = 1,14.
    # B3 (A1: 4/3; A2: 4/2). Colegas: A1 = 6/8; A2 = 0/8. esperadas = 3 + 0 = 3; razão = 5 ÷ 3 = 1,67 -> acima.
    r = (Base().tentativas("B1", A1, 4, 2).tentativas("B1", A2, 4, 0)
         .tentativas("B2", A1, 4, 4).tentativas("B2", A2, 4, 0)
         .tentativas("B3", A1, 4, 3).tentativas("B3", A2, 4, 2).calcular())
    assert [(t.area, t.tentativas, t.encontradas, t.taxa_percentual) for t in r.taxas_por_area] == [
        (A1, 12, 9, 75.0), (A2, 12, 2, 16.7)]
    b1, b2, b3 = _pessoa(r, "B1"), _pessoa(r, "B2"), _pessoa(r, "B3")
    assert (b1.situacao, b1.esperadas, b1.razao, b1.desvio_percentual) == (disp.ABAIXO, 4.5, 0.44, -55.6)
    assert (b2.situacao, b2.esperadas, b2.razao) == (disp.DENTRO, 3.5, 1.14)
    assert (b3.situacao, b3.esperadas, b3.razao) == (disp.ACIMA, 3.0, 1.67)
    assert [(a.area, a.tentativas, a.encontradas, a.tentativas_dos_colegas, a.encontradas_dos_colegas,
             a.taxa_dos_colegas_percentual, a.esperadas) for a in b1.por_area] == [
        (A1, 4, 2, 8, 7, 87.5, 3.5), (A2, 4, 0, 8, 2, 25.0, 1.0)]
    assert [p.id_colaborador for p in r.sinalizadas] == ["B1", "B3"]


def test_a_pessoa_nao_entra_na_taxa_com_que_e_comparada():
    # Uma área; B1 encontra 8 de 10, B2 e B3 encontram 5 de 10.
    # Taxa dos colegas de B1 = 10/20 = 1/2; esperadas = 5; razão = 8 ÷ 5 = 1,60 -> acima.
    # Se B1 entrasse na taxa (18/30), as esperadas seriam 6 e a razão 1,33: o desvio ficaria escondido.
    r = Base().tentativas("B1", A1, 10, 8).tentativas("B2", A1, 10, 5).tentativas("B3", A1, 10, 5).calcular()
    b1 = _pessoa(r, "B1")
    assert (b1.situacao, b1.esperadas, b1.razao) == (disp.ACIMA, 5.0, 1.6)
    assert b1.por_area[0].taxa_dos_colegas_percentual == 50.0
    assert r.taxas_por_area[0].taxa_percentual == 60.0  # a taxa geral da área continua aparecendo, só como informação


def test_quem_busca_na_area_dificil_nao_e_sinalizado_por_causa_da_area():
    # B2 encontrou 2 de 8 (25%) e os outros 4 de 8 (50%). Mas B2 buscou só na Área 2.
    # Colegas de B2 na Área 2 (B1 e B3): 8 t, 2 e -> 1/4; esperadas = 8 × 1/4 = 2; razão = 1,00.
    # B1: colegas na Área 1 (B3) = 3/4; na Área 2 (B2 e B3) = 3/12 = 1/4. esperadas = 3 + 1 = 4; razão = 1,00.
    r = (Base().tentativas("B1", A1, 4, 3).tentativas("B1", A2, 4, 1)
         .tentativas("B2", A2, 8, 2)
         .tentativas("B3", A1, 4, 3).tentativas("B3", A2, 4, 1).calcular())
    assert [(p.id_colaborador, p.razao) for p in r.pessoas[:3]] == [("B1", 1.0), ("B2", 1.0), ("B3", 1.0)]
    assert r.sinalizadas == []


def test_o_limite_exato_de_baixo_e_sinalizado():
    # B1: 3 de 10; colegas: 10 de 20 -> esperadas = 5; razão = 3 ÷ 5 = 0,60 -> abaixo (<= 0,60).
    # B2 e B3: colegas = (3 + 5) / 20 -> esperadas = 4; razão = 5 ÷ 4 = 1,25 -> dentro.
    r = Base().tentativas("B1", A1, 10, 3).tentativas("B2", A1, 10, 5).tentativas("B3", A1, 10, 5).calcular()
    assert [(p.id_colaborador, p.situacao, p.razao) for p in r.pessoas[:3]] == [
        ("B1", disp.ABAIXO, 0.6), ("B2", disp.DENTRO, 1.25), ("B3", disp.DENTRO, 1.25)]


def test_o_limite_exato_de_cima_e_sinalizado():
    # B1: 7 de 10; colegas: 10 de 20 -> esperadas = 5; razão = 7 ÷ 5 = 1,40 -> acima (>= 1,40).
    # B2 e B3: colegas = (7 + 5) / 20 -> esperadas = 6; razão = 5 ÷ 6 = 0,83 -> dentro.
    r = Base().tentativas("B1", A1, 10, 7).tentativas("B2", A1, 10, 5).tentativas("B3", A1, 10, 5).calcular()
    assert [(p.id_colaborador, p.situacao, p.razao) for p in r.pessoas[:3]] == [
        ("B1", disp.ACIMA, 1.4), ("B2", disp.DENTRO, 0.83), ("B3", disp.DENTRO, 0.83)]


def test_o_limite_e_configuravel():
    # Com limite de 41%: 0,60 > 0,59 e 1,40 < 1,41 -> ninguém é sinalizado.
    for b1 in (3, 7):
        base = Base().tentativas("B1", A1, 10, b1).tentativas("B2", A1, 10, 5).tentativas("B3", A1, 10, 5)
        r = base.calcular(limite=0.41)
        assert r.sinalizadas == [] and r.limite_percentual == 41.0


def test_os_parametros_oficiais_sao_os_das_adrs_0016_e_0017():
    assert (P.LIMITE_DE_DISPARIDADE, P.MINIMO_DE_TENTATIVAS_DA_PESSOA, P.MINIMO_DE_TENTATIVAS_DA_AREA,
            P.MINIMO_DE_PESSOAS) == (0.40, 10, 10, 3)


def test_o_motivo_traz_os_numeros_para_conferir_a_mao():
    r = Base().tentativas("B1", A1, 10, 3).tentativas("B2", A1, 10, 5).tentativas("B3", A1, 10, 5).calcular()
    assert _pessoa(r, "B1").motivo == (
        "Pela taxa dos colegas nas áreas onde buscou, o esperado eram 5,0 processos encontrados; "
        "foram 3 (60% do esperado). Está 40% ou mais abaixo do padrão dos colegas.")


# --- O que é uma tentativa ----------------------------------------------------
def test_rec_divergente_e_conforme_no_mesmo_dia_sao_uma_tentativa_encontrada():
    base = Base().tentativas("B2", A1, 4, 2).tentativas("B3", A1, 4, 2)
    (base.linhas.add("2026-03-09", "08:30", "X1", "RED", "L1", "B1")
     .add("2026-03-09", "09:00", "X1", "REC", "L1", "B1", resultado="divergente")
     .add("2026-03-09", "11:00", "X1", "REC", "L1", "B1", resultado="conforme"))
    b1 = _pessoa(base.calcular(minimo_da_pessoa=1), "B1")
    assert (b1.tentativas, b1.encontradas) == (1, 1)


def test_repasse_conta_so_para_quem_terminou_a_busca():
    # B1 recebe a ficha às 08:30 e a repassa a B2 às 11:00; B2 a encontra. A tentativa é de B2.
    base = Base()
    (base.linhas.add("2026-03-09", "08:30", "X1", "RED", "L1", "B1")
     .add("2026-03-09", "11:00", "X1", "RED", "L1", "B2")
     .add("2026-03-09", "14:00", "X1", "REC", "L1", "B2", resultado="conforme"))
    r = base.calcular(minimo_da_pessoa=1, minimo_de_pessoas=1)
    assert _pessoa(r, "B1").por_area == []
    assert [(a.tentativas, a.encontradas) for a in _pessoa(r, "B2").por_area] == [(1, 1)]


def test_tentativa_sem_buscador_identificado_fica_fora_e_e_contada():
    # REC com um buscador que não existe e sem RED no dia: a RED é inserida (RN-021), mas não há
    # a quem dar o crédito (RN-019). A tentativa não é de ninguém e aparece à parte.
    base = Base().tentativas("B1", A1, 4, 2)
    base.linhas.add("2026-03-09", "10:00", "X1", "REC", "L1", "Z99", resultado="conforme")
    r = base.calcular()
    assert r.tentativas_sem_buscador == 1
    assert sum(p.tentativas + p.tentativas_fora_da_conta for p in r.pessoas) == 4


# --- Contexto e grupo -------------------------------------------------------
def test_lideres_ficam_fora_da_comparacao_e_fora_das_taxas():
    # L1 busca 4 fichas (5ª tentativa) e não encontra nenhuma. As taxas continuam sendo só as dos
    # buscadores: geral = 6/12 = 50%; colegas de B1 = 4/8 = 50%.
    base = (Base().tentativas("B1", A1, 4, 2).tentativas("B2", A1, 4, 2).tentativas("B3", A1, 4, 2)
            .tentativas("L1", A1, 4, 0, lider="L2"))
    r = base.calcular()
    assert r.taxas_por_area[0].taxa_percentual == 50.0
    assert _pessoa(r, "B1").por_area[0].taxa_dos_colegas_percentual == 50.0
    l1 = _pessoa(r, "L1")
    assert (l1.situacao, l1.tentativas, l1.razao) == (disp.FORA, 4, None)
    assert "Líder de equipe" in l1.motivo
    assert _pessoa(r, "CH").situacao == disp.FORA


def test_contexto_de_ausencias_e_producao_por_hora():
    # B2 tem folga em 03/03: 9 dias disponíveis × 8 h = 72 h; 2 encontradas / 72 h = 0,0278 por hora.
    r = Base().tentativas("B1", A1, 4, 2).tentativas("B2", A1, 4, 2).tentativas("B3", A1, 4, 2).calcular()
    b2 = _pessoa(r, "B2")
    assert (b2.dias_disponiveis, b2.horas_disponiveis, b2.encontradas_por_hora_disponivel) == (9, 72.0, 0.0278)
    assert [(a.data.isoformat(), a.tipo) for a in b2.ausencias] == [("2026-03-03", "folga")]


# --- Dados insuficientes ------------------------------------------------------
def test_pessoa_com_poucas_tentativas_tem_dados_insuficientes_e_sem_razao():
    # Com 4 tentativas, B1 é comparado: colegas 4/8 -> esperadas 2; razão 0 -> abaixo.
    r = Base().tentativas("B1", A1, 4, 0).tentativas("B2", A1, 4, 2).tentativas("B3", A1, 4, 2).calcular(
        minimo_de_pessoas=2)
    assert (_pessoa(r, "B1").situacao, _pessoa(r, "B1").razao) == (disp.ABAIXO, 0.0)
    # Com 3 tentativas (mínimo da pessoa: 4), não há conclusão, e a razão não é exibida.
    r = Base().tentativas("B1", A1, 3, 0).tentativas("B2", A1, 4, 2).tentativas("B3", A1, 4, 2).calcular(
        minimo_de_pessoas=2)
    b1 = _pessoa(r, "B1")
    assert (b1.situacao, b1.razao, b1.desvio_percentual) == (disp.INSUFICIENTE, None, None)
    assert b1.motivo == "3 tentativas no período; o mínimo para comparar é 4."


def test_motivo_dos_dados_insuficientes_mostra_as_tentativas_fora_da_conta():
    # B1 buscou 3 vezes na Área 1 e 2 vezes na Área 2, onde os colegas não buscaram (fora da conta).
    # Entram na conta 3 (mínimo: 4); a frase mostra também o total, que a tela do operador exibe.
    r = (Base().tentativas("B1", A1, 3, 0).tentativas("B1", A2, 2, 0)
         .tentativas("B2", A1, 4, 2).tentativas("B3", A1, 4, 2).calcular(minimo_de_pessoas=2))
    b1 = _pessoa(r, "B1")
    assert (b1.situacao, b1.tentativas, b1.tentativas_fora_da_conta) == (disp.INSUFICIENTE, 3, 2)
    assert b1.motivo == ("5 tentativas no período, 3 em áreas com dados suficientes dos colegas; "
                         "o mínimo para comparar é 4.")


def test_grupo_com_poucas_pessoas_nao_compara_ninguem():
    # Só B1 e B2 têm 4 tentativas; com o mínimo de 3 pessoas, ninguém é sinalizado.
    r = Base().tentativas("B1", A1, 4, 0).tentativas("B2", A1, 4, 4).tentativas("B3", A1, 2, 1).calcular()
    assert r.aviso_do_grupo.startswith("Só 2 buscador(es) com pelo menos 4 tentativas")
    assert r.sinalizadas == []
    assert {p.situacao for p in r.pessoas if p.funcao == "Buscador"} == {disp.INSUFICIENTE}


def test_area_em_que_os_colegas_tem_poucas_tentativas_fica_fora_da_conta():
    # Só B1 buscou na Área 2: os colegas têm 0 tentativas lá (mínimo da área: 4), e não há taxa.
    # As 2 tentativas de B1 na Área 2 ficam fora; B1 é comparado só pela Área 1:
    # colegas 4/8 -> esperadas = 4 × 1/2 = 2; razão = 2 ÷ 2 = 1,00.
    base = (Base().tentativas("B1", A1, 4, 2).tentativas("B1", A2, 2, 0)
            .tentativas("B2", A1, 4, 2).tentativas("B3", A1, 4, 2))
    b1 = _pessoa(base.calcular(), "B1")
    assert (b1.tentativas, b1.tentativas_fora_da_conta, b1.situacao, b1.razao) == (4, 2, disp.DENTRO, 1.0)
    assert [(a.area, a.tentativas_dos_colegas, a.considerada, a.esperadas) for a in b1.por_area] == [
        (A1, 8, True, 2.0), (A2, 0, False, None)]


def test_os_minimos_da_pessoa_e_da_area_sao_independentes():
    # B1 e B3: 4 tentativas na Área 1 e 4 na Área 2; B2: 8 na Área 2.
    # Na Área 1, os colegas de B1 (só B3) têm 4 tentativas.
    base = (Base().tentativas("B1", A1, 4, 3).tentativas("B1", A2, 4, 1)
            .tentativas("B2", A2, 8, 2)
            .tentativas("B3", A1, 4, 3).tentativas("B3", A2, 4, 1))
    # Mínimo da área = 5: a Área 1 sai da conta de B1; ele é comparado pelas 4 da Área 2
    # (colegas 3/12 -> esperadas 1; razão 1 ÷ 1 = 1,00).
    b1 = _pessoa(base.calcular(minimo_da_pessoa=4, minimo_da_area=5), "B1")
    assert (b1.tentativas, b1.tentativas_fora_da_conta, b1.situacao, b1.razao) == (4, 4, disp.DENTRO, 1.0)
    # Mínimo da pessoa = 9: as duas áreas valem, mas B1 tem só 8 tentativas.
    b1 = _pessoa(base.calcular(minimo_da_pessoa=9, minimo_da_area=4), "B1")
    assert (b1.tentativas, b1.tentativas_fora_da_conta, b1.situacao) == (8, 0, disp.INSUFICIENTE)


def test_sem_nenhuma_encontrada_dos_colegas_nao_ha_padrao():
    r = Base().tentativas("B1", A2, 4, 0).tentativas("B2", A2, 4, 0).tentativas("B3", A2, 4, 0).calcular()
    assert {p.situacao for p in r.pessoas if p.funcao == "Buscador"} == {disp.INSUFICIENTE}
    assert "não há padrão para comparar" in _pessoa(r, "B1").motivo


def test_filtro_de_periodo():
    # Só a segunda-feira 09/03: 1 tentativa de cada (as fichas 1, 6, 11... caem em dias diferentes).
    base = Base().tentativas("B1", A1, 5, 2).tentativas("B2", A1, 5, 2).tentativas("B3", A1, 5, 2)
    um_dia = Periodo(PERIODO.inicio.replace(day=9), PERIODO.inicio.replace(day=9))
    r = base.calcular(periodo=um_dia, minimo_da_pessoa=1, minimo_da_area=1)
    assert [p.tentativas for p in r.pessoas[:3]] == [1, 1, 1]


def test_area_nova_funciona_sem_mudar_o_codigo():
    # A base de verificação pode ter outras áreas: elas vêm da base, e não do código.
    # Colegas de cada um: 2 de 8 = 1/4; esperadas = 4 × 1/4 = 1; razão = 1 ÷ 1 = 1,00.
    r = (Base().tentativas("B1", "Área 3", 4, 1).tentativas("B2", "Área 3", 4, 1)
         .tentativas("B3", "Área 3", 4, 1).calcular())
    assert [(t.area, t.taxa_percentual) for t in r.taxas_por_area] == [("Área 3", 25.0)]
    assert _pessoa(r, "B1").razao == 1.0


def test_aviso_de_que_o_alerta_nao_julga_o_desempenho():
    assert "não avalia o desempenho" in Base().calcular().aviso
