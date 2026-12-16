"""
Testes UNITÁRIOS da apresentação dos relatórios (backend/services/relatorios.py e
relatorios_service.py, ADR-0019), sem banco e sem Flask.
"""
from datetime import date

import pytest

from backend.services import indicadores as ind
from backend.services import relatorios as R
from backend.services.acesso import PERMISSOES, VER_DISPARIDADE, VER_INDICADORES
from backend.services.disparidade import Ausencia
from backend.services.indicadores_service import FiltroInvalido, IndicadoresService
from backend.services.relatorios_service import (Filtros, RelatoriosService, SecaoDesconhecida,
                                                 aviso_de_filtros_ignorados)
from backend.services.tratamento import Periodo
from tests.fabricas import PERIODO, Linhas


def test_largura_das_barras_proporcional_ao_maximo():
    g = R.Grafico("t", R.SIMPLES, ["s"], [], maximo=8)
    assert g.largura(4) == 50.0
    assert g.largura(8) == 100.0
    assert g.largura(12) == 100.0  # passa do máximo: a barra não sai da área
    assert g.largura(None) == 0.0 and g.largura(0) == 0.0


def test_grafico_sem_valores_nao_divide_por_zero():
    assert R.Grafico("t", R.SIMPLES, ["s"], [], maximo=0).largura(3) == 0.0


def test_barra_empilhada_comeca_onde_a_anterior_termina():
    g = R.Grafico("t", R.EMPILHADO, ["a", "b", "c"], [], maximo=10)
    linha = R.LinhaDoGrafico("x", [2, None, 3], "")
    assert [g.inicio(linha, i) for i in range(3)] == [0, 20.0, 20.0]


def test_coluna_escreve_na_tela_e_no_csv():
    coluna = R.Coluna("Taxa", "percentual", 1)
    assert (coluna.tela(71.9), coluna.csv(71.9), coluna.numerica) == ("71,9%", "71,9", True)


def test_tabela_vira_csv_com_os_titulos_das_colunas():
    t = R.Tabela("x", "X", [R.Coluna("Pessoa"), R.Coluna("Horas", "numero", 2)], [["C1", 7.5], ["C2", None]])
    assert t.csv() == "\ufeffPessoa;Horas\r\nC1;7,50\r\nC2;\r\n"


def test_ausencias_com_e_sem_permissao_de_ver_o_tipo():
    class Pessoa:
        ausencias = [Ausencia(date(2026, 3, 3), "folga"), Ausencia(date(2026, 3, 4), None)]
    assert R._ausencias(Pessoa, True) == "03/03/2026 (folga); 04/03/2026 (tipo não informado)"
    assert R._ausencias(Pessoa, False) == "2 dia(s)"


def test_todas_as_secoes_tem_permissao_conhecida_e_cobrem_as_perguntas_de_1_a_8():
    permissoes = set().union(*PERMISSOES.values())
    assert all(s.permissao in permissoes for s in R.SECOES.values())
    perguntas = " ".join(s.perguntas for s in R.SECOES.values())
    assert all(str(n) in perguntas for n in range(1, 9))


def test_so_os_pontos_de_atencao_exigem_ver_disparidade():
    assert [s.nome for s in R.SECOES.values() if s.permissao == VER_DISPARIDADE] == ["atencao"]
    assert all(s.permissao == VER_INDICADORES for s in R.SECOES.values() if s.nome != "atencao")


def test_a_tela_nao_fala_das_perguntas_do_desafio():
    textos = " ".join(s.titulo + " " + s.explicacao for s in R.SECOES.values())
    assert "ergunta" not in textos


def test_pontos_de_atencao_vem_primeiro_e_qualidade_vem_desmarcada():
    assert list(R.SECOES)[0] == "atencao"
    assert [s.nome for s in R.SECOES.values() if not s.marcada] == ["qualidade"]


def test_secoes_escolhidas_saem_na_ordem_do_relatorio():
    assert [s.nome for s in RelatoriosService.escolhidas(("qualidade", "producao", "atencao"))] == [
        "atencao", "producao", "qualidade"]


@pytest.mark.parametrize("nomes, mensagem", [((), "Marque pelo menos um assunto"),
                                              (("producao", "nao-existe"), "Assunto desconhecido: nao-existe")])
def test_secoes_escolhidas_invalidas(nomes, mensagem):
    with pytest.raises(FiltroInvalido, match=mensagem):
        RelatoriosService.escolhidas(nomes)


def test_secao_desconhecida():
    with pytest.raises(SecaoDesconhecida):
        RelatoriosService(indicadores=None).relatorio("nao-existe", Filtros(), lambda p: True)


def test_formulario_so_com_as_secoes_permitidas():
    assert "atencao" not in [s.nome for s in RelatoriosService.secoes(lambda p: p == VER_INDICADORES)]
    assert len(RelatoriosService.secoes(lambda p: True)) == len(R.SECOES)


@pytest.mark.parametrize("secao, filtros, aviso", [
    ("producao", Filtros(inicio=date(2026, 3, 9), atividade="RED", equipe="E", pessoa="P"), None),
    ("jornada", Filtros(), None),
    ("jornada", Filtros(atividade="RED"), "Esta seção não usa o filtro de tipo de atividade."),
    ("solicitacoes", Filtros(fim=date(2026, 3, 9), equipe="E", pessoa="P"),
     "Esta seção não usa o filtro de equipe e pessoa."),
    ("qualidade", Filtros(inicio=date(2026, 3, 9), atividade="RED", equipe="E"),
     "Esta seção vale para a base inteira: não usa o filtro de período, tipo de atividade e equipe."),
])
def test_aviso_dos_filtros_que_a_secao_nao_usa(secao, filtros, aviso):
    assert aviso_de_filtros_ignorados(R.SECOES[secao], filtros) == aviso


def _base_de_duas_semanas():
    l = Linhas()
    for dia, ficha, buscador in (("2026-03-02", "F1", "B1"), ("2026-03-09", "F2", "B1"), ("2026-03-10", "F3", "B2")):
        l.add(dia, "08:30", ficha, "RED", "L1", buscador).add(dia, "10:00", ficha, "REC", "L1", buscador,
                                                              resultado="conforme")
    return l.base()


def test_evolucao_soma_os_lancamentos_de_cada_pessoa_por_semana():
    e = ind.evolucao(_base_de_duas_semanas(), PERIODO)
    r = R.evolucao(R.SECOES["evolucao"], e, [c.por_pessoa for c in e.comparacoes], filtrado=False)
    barras = {l.rotulo.split()[0]: (l.valores, l.texto) for l in r.graficos[0].linhas}
    # B1: RED + REC em cada semana como buscador. L1 registrou tudo: 2 na semana 1 e 4 na 2.
    assert barras["B1"] == ([2, 2], "2 → 2")
    assert barras["L1"] == ([2, 4], "2 → 4")
    assert r.graficos[0].series == ["Semana 1 (02/03 a 08/03)", "Semana 2 (09/03 a 15/03)"]
    assert [i.texto for i in r.resumo] == ["4 lançamentos creditados", "8 lançamentos creditados"]
    assert r.tabelas[1].nota is None  # sem filtro de equipe/pessoa, os totais não precisam de nota


def test_evolucao_agrupa_as_linhas_da_mesma_pessoa_em_ordem_de_semana():
    tres = Periodo(date(2026, 3, 2), date(2026, 3, 22))
    e = ind.evolucao(_base_de_duas_semanas(), tres)
    r = R.evolucao(R.SECOES["evolucao"], e, [c.por_pessoa for c in e.comparacoes], filtrado=True)
    linhas_b1_red = [l[5] for l in r.tabelas[0].linhas if l[0] == "B1" and l[4] == "RED"]
    assert linhas_b1_red == ["Semana 2 × semana 1", "Semana 3 × semana 2"]
    assert r.tabelas[1].nota == R.NOTA_DOS_TOTAIS


def test_evolucao_de_uma_semana_so_explica_o_que_fazer():
    e = ind.evolucao(_base_de_duas_semanas(), Periodo(date(2026, 3, 9), date(2026, 3, 15)))
    r = R.evolucao(R.SECOES["evolucao"], e, [], filtrado=False)
    assert (r.graficos, r.tabelas) == ([], [])
    assert "uma semana só" in r.avisos[0]


class _Repositorio:
    def __init__(self, base):
        self.base = base

    def carregar_base(self):
        return self.base


def _servico():
    return RelatoriosService(IndicadoresService(_Repositorio(_base_de_duas_semanas())))


def test_gerar_nunca_calcula_uma_secao_sem_permissao():
    # O controller já devolve 403; o service confere de novo, por garantia.
    gerado = _servico().gerar(Filtros(secoes=("atencao", "producao")), lambda p: p == VER_INDICADORES)
    assert [r.secao.nome for r in gerado.secoes] == ["producao"]


def test_gerar_descreve_os_filtros_para_o_cabecalho():
    gerado = _servico().gerar(Filtros(inicio=date(2026, 3, 9), pessoa="B1", atividade="red",
                                      secoes=("producao",)), lambda p: True)
    assert gerado.periodo == "09/03/2026 a 15/03/2026"
    assert gerado.filtros[0] == ("Equipe", "todas")
    assert gerado.filtros[1][1].startswith("B1")
    assert gerado.filtros[2][1].startswith("RED")
