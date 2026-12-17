"""
Testes da geometria dos gráficos (backend/services/graficos.py, ADR-0021): a escala do eixo,
as larguras das barras e o que cada gráfico de colunas destaca e escreve.
"""
import pytest

from backend.services import graficos as G


@pytest.mark.parametrize("maximo, marcas", [
    (0, [0, 1]),                    # sem dados: um eixo mínimo, sem dividir por zero
    (1, [0, 1]),                    # só números inteiros no eixo (nunca 0,5)
    (3, [0, 1, 2, 3]),
    (5, [0, 2, 4, 6]),
    (17, [0, 5, 10, 15, 20]),
    (263, [0, 100, 200, 300]),
])
def test_escala_usa_passos_redondos(maximo, marcas):
    assert G.escala(maximo) == marcas


@pytest.mark.parametrize("valor, maximo, esperado", [
    (5, 10, 50),
    (None, 10, 0), (0, 10, 0), (5, 0, 0),
    (1, 1000, 1),                   # um valor positivo nunca some
    (20, 10, 100),                  # nunca passa de 100
])
def test_percentual_da_barra(valor, maximo, esperado):
    assert G.percentual(valor, maximo) == esperado


@pytest.mark.parametrize("valores, esperado", [
    ([1, 1, 1], [34, 33, 33]),      # 33,3 cada: o 1 que falta vai para o primeiro
    ([41, 45], [48, 52]),           # 47,7 e 52,3
    ([1, 999], [1, 99]),            # 0,1 viraria 0: ganha 1, tirado da maior parte
    ([0, 5], [0, 100]),
    ([0, 0], [0, 0]),
])
def test_partes_inteiras_somam_100(valores, esperado):
    assert G.partes_inteiras(valores) == esperado


def _grafico(valores, **opcoes):
    rotulos = [f"0{i + 2}/03" for i in range(len(valores))]
    return G.colunas("Fichas encontradas por dia", rotulos, [G.Serie("Encontradas", "s-azul", valores)], **opcoes)


def test_uma_serie_destaca_a_maior_coluna_e_escreve_a_maior_e_a_ultima():
    g = _grafico([2, 5, 3])
    assert ["destaque" in m.classe for m in g.marcas] == [False, True, False]
    assert [v.texto for v in g.valores] == ["5", "3"]
    assert [texto for _, texto in g.grade] == ["0", "2", "4", "6"]
    assert (g.cabecalho, g.linhas) == (["Dia", "Encontradas"], [["02/03", "2"], ["03/03", "5"], ["04/03", "3"]])
    assert g.categorias[1].dica == "03/03: Encontradas 5"
    assert not g.legenda and not g.apagadas


def test_dias_de_contexto_ficam_apagados_e_nunca_sao_destacados():
    # O 9 é de um dia antes do período: o destaque vai para o maior do período (5).
    g = _grafico([9, 5, 3], apagadas=[True, False, False])
    assert [m.classe for m in g.marcas] == ["s-azul contexto", "s-azul destaque", "s-azul"]
    assert g.apagadas and g.categorias[0].apagada


def test_grafico_sem_nenhum_valor_nao_desenha_nem_escreve():
    g = _grafico([0, 0, 0])
    assert (g.marcas, g.valores) == ([], [])
    assert [texto for _, texto in g.grade] == ["0", "1"]


def test_colunas_empilhadas_tem_legenda_e_nao_destacam():
    series = [G.Serie("Encontrou", "s-azul", [1, 0, 2]), G.Serie("Não encontrou", "s-laranja", [1, 3, 0])]
    g = G.colunas("Buscas por dia", ["02/03", "03/03", "04/03"], series)
    # Partes vazias não são desenhadas: 2 no 1º dia, 1 no 2º, 1 no 3º.
    assert [m.classe for m in g.marcas] == ["s-azul", "s-laranja", "s-laranja", "s-azul"]
    assert g.legenda and g.valores == []
    assert g.linhas[1] == ["03/03", "0", "3"]
    # A escala cobre o total empilhado (3), e não só a maior parte.
    assert g.grade[-1][1] == "3"


def test_com_muitos_dias_alguns_rotulos_somem_mas_o_ultimo_sempre_aparece():
    g = _grafico(list(range(30)))   # 30 dias em 640 de largura: cabe 1 rótulo a cada 3
    escritos = [c.rotulo != "" for c in g.categorias]
    assert escritos[-1] and not escritos[-2] and not escritos[-3] and escritos[-4]
    assert all(c.dica for c in g.categorias)    # a dica de cada dia continua lá


def test_linha_do_pulso():
    assert G.linha([3], ["só um dia"]) is None
    l = G.linha([0, 2, 4], ["a", "b", "c"])
    # Largura 300 e margem 6: x = 6, 150 e 294. Altura 64: o zero fica em y = 58 e o máximo em y = 6.
    assert l.caminho == "M6.0,58.0 L150.0,32.0 L294.0,6.0"
    assert (l.ultimo_x, l.ultimo_y, l.base_y) == (294.0, 6.0, 58)
    assert [d for _, _, d in l.pontos] == ["a", "b", "c"]
