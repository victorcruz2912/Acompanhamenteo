"""
Testes UNITÁRIOS do relatório em PDF (backend/services/relatorio_pdf.py, ADR-0027), sem banco e
sem Flask. O relatório é montado à mão, com casos difíceis: os quatro tipos de gráfico, uma tabela
larga, um texto longo, uma tabela vazia, muitas linhas e caracteres que a fonte não tem.
O texto do PDF é lido de volta com a biblioteca pypdf.
"""
import io
from datetime import datetime, timezone

import pytest
from pypdf import PdfReader

from backend.services import formatacao as F
from backend.services import relatorio_pdf as P
from backend.services import relatorios as R
from backend.services.relatorios_service import RelatorioGerado

EMITIDO = datetime(2026, 12, 18, 10, 30, tzinfo=timezone.utc)
SECAO = R.SECOES["producao"]


def _relatorio(tabelas=(), graficos=(), avisos=(), resumo=None, periodo="02/03/2026 a 15/03/2026"):
    return R.Relatorio(SECAO, periodo, resumo or [R.Item("Pessoas", 3, F.NUMERO)], list(graficos),
                       list(tabelas), list(avisos))


def _gerado(*secoes):
    return RelatorioGerado("02/03/2026 a 15/03/2026", [("Equipe", "todas"), ("Pessoa", "todas")], list(secoes))


def _pdf(*secoes):
    return PdfReader(io.BytesIO(P.gerar_pdf(_gerado(*secoes), EMITIDO, "chefe")))


def _texto(leitor):
    return " ".join(" ".join((p.extract_text() or "").split()) for p in leitor.pages)


def _tabela(colunas, linhas, titulo="Tabela"):
    return R.Tabela("t", titulo, colunas, linhas)


# --- O arquivo ---

def test_nome_do_arquivo_tem_so_letras_numeros_e_a_hora_da_emissao():
    assert P.nome_do_arquivo(EMITIDO) == "relatorio-de-produtividade-2026-12-18-10h30.pdf"


def test_primeira_pagina_tem_o_cabecalho_e_o_sumario_com_as_paginas():
    leitor = _pdf(_relatorio(), _relatorio())
    primeira = " ".join(leitor.pages[0].extract_text().split())
    assert "Período 02/03/2026 a 15/03/2026" in primeira and "Equipe todas" in primeira
    assert "Emitido 18/12/2026 10:30, por chefe" in primeira
    assert f"1. {SECAO.titulo} página 2" in primeira and f"2. {SECAO.titulo} página 3" in primeira
    assert "Página 1 de 3" in primeira
    assert leitor.metadata.title == "Relatório de produtividade: 02/03/2026 a 15/03/2026"


def test_cada_assunto_comeca_numa_pagina_e_vira_um_marcador():
    leitor = _pdf(_relatorio(), _relatorio())
    assert len(leitor.pages) == 3
    assert [m.title for m in leitor.outline] == [SECAO.titulo, SECAO.titulo]
    assert "Como é calculado:" in leitor.pages[1].extract_text()


def test_secao_traz_explicacao_avisos_resumo_e_o_periodo_quando_e_outro():
    texto = _texto(_pdf(_relatorio(avisos=["Esta seção não usa o filtro de equipe."], periodo="base inteira")))
    assert f"Como é calculado: {SECAO.explicacao}" in texto     # o texto do sistema sai inteiro
    assert "Esta seção não usa o filtro de equipe." in texto
    assert "Período desta seção: base inteira." in texto
    assert "Resumo Pessoas 3" in texto


# --- Gráficos ---

@pytest.mark.parametrize("tipo, series, valores", [
    (R.SIMPLES, ["Dias"], [3]),
    (R.EMPILHADO, ["Buscador", "Responsável"], [5, 2]),
    (R.AGRUPADO, ["Semana 1", "Semana 2"], [22, 16]),
    (R.RAZAO, ["Razão"], [1.48]),
])
def test_cada_tipo_de_grafico_tem_o_rotulo_e_o_valor_escritos(tipo, series, valores):
    linhas = [R.LinhaDoGrafico("C01 Ana", valores, "22 → 16"), R.LinhaDoGrafico("C02 Bia", [None] * len(series), "não exibida")]
    referencias = [(0.6, "0,60: abaixo"), (1.4, "1,40: acima")] if tipo == R.RAZAO else []
    g = R.Grafico("Gráfico de teste", tipo, series, linhas, maximo=30, referencias=referencias)
    texto = _texto(_pdf(_relatorio(graficos=[g])))
    assert "Gráfico de teste" in texto and "C01 Ana" in texto and "22 → 16" in texto and "não exibida" in texto
    if len(series) > 1:
        assert all(s in texto for s in series)                     # a legenda das cores
    if referencias:
        assert "Linhas verticais: 0,60: abaixo; 1,40: acima." in texto


# --- Tabelas ---

def test_tabela_estreita_fica_em_pe_e_numeros_no_padrao_brasileiro():
    t = _tabela([R.Coluna("Pessoa", identifica=True), R.Coluna("Horas", F.NUMERO, 2)], [["C01", 1234.5]])
    leitor = _pdf(_relatorio(tabelas=[t]))
    pagina = leitor.pages[1]
    assert pagina.mediabox.width < pagina.mediabox.height
    assert "C01 1.234,50" in _texto(leitor)


def test_tabela_larga_vai_numa_folha_deitada():
    colunas = [R.Coluna("Pessoa", identifica=True)] + [R.Coluna(f"Dia {d:02d}/03", F.NUMERO) for d in range(1, 25)]
    t = _tabela(colunas, [["C01"] + list(range(24))])
    pagina = _pdf(_relatorio(tabelas=[t])).pages[1]
    assert pagina.mediabox.width > pagina.mediabox.height


def test_texto_longo_de_tabela_larga_vai_abaixo_da_linha():
    motivo = "Pela taxa dos colegas nas áreas onde buscou, o esperado eram 7,2 processos; foram 3."
    colunas = [R.Coluna("Pessoa", identifica=True)] + [R.Coluna(f"Indicador {n}", F.NUMERO) for n in range(14)]
    t = _tabela(colunas + [R.Coluna("Motivo")], [["C01"] + list(range(14)) + [motivo]])
    texto = _texto(_pdf(_relatorio(tabelas=[t])))
    assert f"Motivo: {motivo}" in texto


def test_tabela_vazia_explica_que_nao_ha_registros():
    t = _tabela([R.Coluna("Pessoa")], [], titulo="Ninguém")
    assert "Ninguém Nenhum registro para os filtros escolhidos." in _texto(_pdf(_relatorio(tabelas=[t])))


def test_tabela_longa_continua_na_folha_seguinte_com_o_cabecalho_repetido():
    t = _tabela([R.Coluna("Ficha", identifica=True), R.Coluna("Situação")], [[f"F{n:05d}", "encontrada"] for n in range(150)])
    leitor = _pdf(_relatorio(tabelas=[t]))
    assert len(leitor.pages) > 3
    for pagina in leitor.pages[2:]:
        assert "Ficha Situação" in " ".join(pagina.extract_text().split())
    texto = _texto(leitor)
    assert all(f"F{n:05d}" in texto for n in range(150))        # nenhuma linha se perde na quebra


def test_caracteres_que_a_fonte_nao_tem_nao_interrompem_o_arquivo():
    estranho = "Nome com 中文, emoji 😀, controle \x00\x07 e quebra\nde linha"
    t = _tabela([R.Coluna("Nome")], [[estranho]])
    texto = _texto(_pdf(_relatorio(tabelas=[t], resumo=[R.Item(estranho, "−5 → 3")])))
    assert "Nome com" in texto and "quebra de linha" in texto and "−5 → 3" in texto


def test_campo_gigante_e_cortado_com_reticencias():
    t = _tabela([R.Coluna("Pessoa", identifica=True), R.Coluna("Motivo")], [["C01", "palavra " * 200]])
    texto = _texto(_pdf(_relatorio(tabelas=[t])))
    assert "…" in texto and 30 < texto.count("palavra") < 200    # cortado no limite, sem sumir


# --- As larguras das colunas ---

def test_colunas_recebem_a_largura_desejada_quando_cabe():
    assert P._encaixar([10, 10], [20, 30], 100) == [20, 30]


def test_sobra_vai_primeiro_para_quem_precisa_de_pouco_para_nao_quebrar():
    # 80 mm: a 2ª coluna precisa de só 5 mm a mais para caber numa linha; a 1ª, de 50.
    larguras = P._encaixar([30, 30], [80, 35], 80)
    assert larguras[1] == 35 and larguras[0] == pytest.approx(45)


def test_sem_espaco_nem_para_as_minimas_todas_encolhem_na_mesma_proporcao():
    assert P._encaixar([60, 40], [80, 50], 50) == [30, 20]


def test_palavra_maior_que_a_coluna_e_quebrada_por_letras():
    pdf = P._Documento("topo", "rodapé")
    pdf.add_page()
    linhas = P._quebrar(pdf, "desarquivamento " * 3, largura=12, letra=7.5)
    assert len(linhas) > 3 and all(P._medir(pdf, l, letra=7.5) <= 12 for l in linhas)
    assert "".join(linhas).replace(" ", "") == "desarquivamento" * 3
