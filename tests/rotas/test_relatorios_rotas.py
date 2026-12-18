"""
Testes das ROTAS do relatório (ADR-0019 e ADR-0027): formulário, assuntos, filtros,
permissões, PDF, CSV, acessibilidade e impressão.

A tela Relatório (/relatorios/) só monta o pedido; o relatório sai em PDF (/relatorios/baixar)
ou na página para imprimir (/relatorios/ver). A base vem dos CSVs fornecidos, no lugar do
banco (RepositorioFixo, em conftest.py).
"""
import html as html_
import io
import re
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from pypdf import PdfReader

from backend.controllers.apoio import CHAVE_REPOSITORIO_DE_INDICADORES
from backend.services.relatorios import SECOES
from tests.rotas.conftest import GESTOR, RepositorioFixo


@pytest.fixture
def app(app, base_fornecida):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(base_fornecida)
    return app


def _html(resposta):
    return resposta.get_data(as_text=True)


def _endereco(caminho, *secoes, **filtros):
    """O endereço que o formulário monta: os filtros e um "secao" por assunto marcado."""
    return f"/relatorios/{caminho}?" + urlencode(list(filtros.items()) + [("secao", s) for s in secoes])


def _url(*secoes, **filtros):
    """A página do relatório, a que o botão "Imprimir relatório" abre."""
    return _endereco("ver", *secoes, **filtros)


def _pdf(*secoes, **filtros):
    """O PDF, que o botão "Baixar relatório em PDF" entrega."""
    return _endereco("baixar", *secoes, **filtros)


def _texto_do_pdf(resposta):
    """O texto de todas as páginas do PDF, com os espaços e as quebras de linha simplificados."""
    paginas = PdfReader(io.BytesIO(resposta.data)).pages
    return " ".join(" ".join((pagina.extract_text() or "").split()) for pagina in paginas)


def _csv(texto):
    return [linha.split(";") for linha in texto.lstrip("\ufeff").strip().split("\r\n")]


OPERACIONAIS = [n for n in SECOES if n != "atencao"]


# --- Formulário ---

def test_formulario_vem_com_os_assuntos_marcados_e_sem_relatorio(gestor):
    html = _html(gestor.get("/relatorios/"))
    assert "Baixar relatório em PDF</span></button>" in html and "Imprimir relatório</span></button>" in html
    assert 'id="relatorio"' not in html and "Como é calculado" not in html
    for nome, secao in SECOES.items():
        marcado = f'value="{nome}" checked>' in html
        assert marcado == secao.marcada, nome


def test_formulario_volta_preenchido_com_os_filtros_e_assuntos_escolhidos(gestor):
    html = _html(gestor.get(_endereco("", "qualidade", inicio="2026-03-09", equipe="Equipe 1")))
    assert 'value="2026-03-09"' in html
    assert '<option value="Equipe 1" selected>' in html
    assert 'value="qualidade" checked>' in html and 'value="producao" checked>' not in html
    assert 'id="relatorio"' not in html  # nem com os assuntos no endereço o relatório aparece embaixo


def test_botoes_baixam_o_pdf_e_abrem_a_impressao_numa_nova_aba(gestor):
    html = _html(gestor.get("/relatorios/"))
    assert 'action="/relatorios/baixar"' in html          # o botão principal (e o Enter) baixa o PDF
    assert 'formaction="/relatorios/ver" formtarget="_blank" name="imprimir" value="1"' in html
    assert 'name="gerar"' not in html and "#resultado" not in html


@pytest.mark.parametrize("pedir", [_pdf, _url])
def test_baixar_ou_imprimir_sem_nenhum_assunto_volta_ao_formulario_com_o_motivo(gestor, pedir):
    resposta = gestor.get(pedir())
    assert resposta.status_code == 400 and resposta.mimetype == "text/html"
    html = _html(resposta)
    assert "Marque pelo menos um assunto" in html and "Baixar relatório em PDF" in html
    assert html.index('role="alert"') < html.index('class="filtros"')  # o motivo aparece no topo, antes do formulário


def test_ao_enviar_de_novo_o_motivo_do_pedido_recusado_sai_da_tela(gestor):
    # O PDF é baixado sem trocar de página: sem isso, depois de corrigir e baixar, o aviso
    # antigo continuaria no topo, como se o novo pedido também tivesse falhado.
    html = _html(gestor.get(_pdf()))
    assert 'role="alert"' in html and "data-formulario-do-relatorio" in html
    script = gestor.get("/static/javascript/imprimir.js").get_data(as_text=True)
    assert "[data-formulario-do-relatorio]" in script and ".remove()" in script


def test_texto_longo_da_tabela_nao_espreme_a_coluna(gestor):
    tabela = _html(gestor.get(_url("atencao"))).split('id="atencao-tabela-0"')[1].split("</table>")[0]
    assert '<span class="texto-longo">Pela taxa dos colegas nas áreas onde buscou' in tabela
    assert '<td><span class="texto-longo">Buscador' not in tabela     # o que é curto fica como está


def test_listas_dos_filtros_vem_da_base(gestor, base_fornecida):
    html = _html(gestor.get("/relatorios/"))
    for equipe in {c.equipe for c in base_fornecida.cadastro.colaboradores.values() if c.equipe}:
        assert f'<option value="{equipe}"' in html
    for codigo in base_fornecida.cadastro.tipos:
        assert f'<option value="{codigo}"' in html
    for pessoa in base_fornecida.cadastro.colaboradores:
        assert f'<option value="{pessoa}"' in html


def test_a_tela_nao_mostra_as_perguntas_do_desafio(gestor):
    html = _html(gestor.get(_url(*SECOES)))
    assert "Pergunta" not in html and "pergunta" not in html


# --- Assuntos e permissões ---

@pytest.mark.parametrize("nome", list(SECOES))
def test_gestor_gera_cada_assunto(gestor, nome):
    resposta = gestor.get(_url(nome))

    assert resposta.status_code == 200
    html = _html(resposta)
    assert f'<section class="secao" id="secao-{nome}"' in html
    assert f">{SECOES[nome].titulo}</h2>" in html
    assert "Como é calculado:" in html and "<caption" in html


@pytest.mark.parametrize("nome", OPERACIONAIS)
def test_consulta_gera_os_assuntos_operacionais_sem_exportar(consulta, nome):
    resposta = consulta.get(_url(nome))
    assert resposta.status_code == 200
    assert "Exportar" not in _html(resposta)


def test_consulta_nao_ve_os_pontos_de_atencao_nem_pelo_endereco(consulta):
    assert 'value="atencao"' not in _html(consulta.get("/relatorios/"))
    for pedir in (_url, _pdf):
        assert consulta.get(pedir("atencao")).status_code == 403
        assert consulta.get(pedir("producao", "atencao")).status_code == 403
    assert consulta.get("/relatorios/csv/atencao/0").status_code == 403


def test_consulta_nao_exporta_csv_de_nenhum_assunto(consulta):
    assert consulta.get("/relatorios/csv/producao/0").status_code == 403


@pytest.mark.parametrize("caminho", ["", "ver", "baixar"])
def test_relatorios_exigem_login(cliente, usuarios, caminho):
    resposta = cliente.get(f"/relatorios/{caminho}?secao=producao")
    assert resposta.status_code == 302
    assert resposta.headers["Location"].startswith(f"/entrar?proxima=/relatorios/{caminho}")


def test_assunto_desconhecido(gestor):
    resposta = gestor.get(_url("nao-existe"))
    assert resposta.status_code == 400 and "Assunto desconhecido" in _html(resposta)
    assert gestor.get("/relatorios/csv/nao-existe/0").status_code == 404


# --- Relatório com vários assuntos ---

def test_relatorio_do_gestor_com_todos_os_assuntos_na_ordem(gestor):
    html = _html(gestor.get(_url(*reversed(list(SECOES)))))  # a ordem do endereço não importa
    posicoes = [html.index(f'id="secao-{nome}"') for nome in SECOES]
    assert posicoes == sorted(posicoes)
    assert '<nav class="sumario"' in html


def test_relatorio_do_consulta_com_todos_os_seus_assuntos(consulta):
    html = _html(consulta.get(_url(*OPERACIONAIS)))
    assert all(f'id="secao-{nome}"' in html for nome in OPERACIONAIS)
    assert 'id="secao-atencao"' not in html and "Exportar" not in html


def test_cabecalho_descreve_os_filtros_escolhidos(gestor):
    html = _html(gestor.get(_url("producao", inicio="2026-03-09", fim="2026-03-15", pessoa="C03", atividade="DEV")))
    assert "<dt>Período</dt><dd>09/03/2026 a 15/03/2026</dd>" in html
    assert "<dt>Equipe</dt><dd>todas</dd>" in html
    assert "<dt>Pessoa</dt><dd>C03 " in html
    assert "<dt>Tipo de atividade</dt><dd>DEV" in html


def test_secao_avisa_o_filtro_que_nao_usa(gestor):
    html = _html(gestor.get(_url("solicitacoes", "qualidade", equipe="Equipe 1")))
    assert "Esta seção não usa o filtro de equipe." in html
    assert "Esta seção vale para a base inteira: não usa o filtro de equipe." in html
    assert "Período desta seção: <strong>base inteira" in html


# --- Filtros ---

@pytest.mark.parametrize("filtros, mensagem", [
    ({"inicio": "2026-03-10", "fim": "2026-03-09"}, "posterior"),
    ({"inicio": "2026-02-01"}, "dentro da base importada"),
    ({"inicio": "10/03/2026"}, "Valor inválido no filtro &#34;Data inicial&#34;"),
    ({"atividade": "XYZ"}, "Tipo de atividade desconhecido"),
    ({"equipe": "Equipe 99"}, "Equipe desconhecida"),
    ({"pessoa": "Z99"}, "Pessoa desconhecida"),
])
def test_filtro_invalido_explica_o_motivo(gestor, filtros, mensagem):
    resposta = gestor.get(_url("producao", "jornada", **filtros))

    assert resposta.status_code == 400
    html = _html(resposta)
    assert 'role="alert"' in html and mensagem in html
    assert "<caption" not in html  # nenhum número é mostrado com um filtro inválido


def test_filtro_invalido_e_recusado_mesmo_que_o_assunto_nao_o_use(gestor):
    # A qualidade vale para a base inteira, mas uma data fora da base é um erro de quem digitou.
    assert gestor.get(_url("qualidade", inicio="2026-02-01")).status_code == 400


def test_assuntos_demais_no_endereco_sao_recusados(gestor):
    assert gestor.get(_url(*(["producao"] * 21))).status_code == 400


def test_valor_digitado_no_filtro_volta_escapado(gestor):
    html = _html(gestor.get(_url("jornada", equipe="<script>alert(1)</script>")))
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_filtro_de_pessoa_nos_pontos_de_atencao_so_escolhe_a_linha(gestor):
    # A razão do C03 é calculada com o grupo inteiro (1,48), mesmo mostrando só a linha dele.
    html = _html(gestor.get(_url("atencao", pessoa="C03")))
    assert ">C03</th>" in html and ">C01</th>" not in html
    assert "1,48" in html


def test_filtro_de_equipe_mostra_so_as_pessoas_da_equipe(gestor, base_fornecida):
    equipe = "Equipe 1"
    dentro = {i for i, c in base_fornecida.cadastro.colaboradores.items() if c.equipe == equipe}
    fora = set(base_fornecida.cadastro.colaboradores) - dentro

    html = _html(gestor.get(_url("jornada", equipe=equipe)))
    tabelas = html.split('id="relatorio"')[1]

    assert all(f">{i}</th>" in tabelas for i in dentro)
    assert not any(f">{i}</th>" in tabelas.split("Totais por função")[0] for i in fora)
    assert "Os totais são do núcleo inteiro" in tabelas


def test_atividade_filtra_a_producao(gestor):
    linhas = _csv(_html(gestor.get("/relatorios/csv/producao/0?atividade=DEV")))
    assert len(linhas) > 1
    assert {linha[linhas[0].index("Atividade")] for linha in linhas[1:]} == {"DEV"}


def test_evolucao_compara_a_semana_2_com_a_semana_1(gestor):
    html = _html(gestor.get(_url("evolucao")))
    assert "Semana 1 (02/03 a 08/03)" in html and "Semana 2 (09/03 a 15/03)" in html
    assert "Semana 2 × semana 1" in html


def test_evolucao_de_uma_semana_so_explica_o_que_fazer(gestor):
    resposta = gestor.get(_url("evolucao", inicio="2026-03-09"))
    assert resposta.status_code == 200
    assert "uma semana só" in _html(resposta)


def test_evolucao_respeita_o_filtro_de_atividade(gestor):
    linhas = _csv(_html(gestor.get("/relatorios/csv/evolucao/0?atividade=RED")))
    assert {linha[linhas[0].index("Atividade")] for linha in linhas[1:]} == {"RED"}


# --- Números na tela ---

def test_numeros_no_padrao_brasileiro(gestor):
    html = _html(gestor.get(_url("atencao")))
    assert "71,9%" in html and "23,0%" in html  # taxas das áreas (ADR-0017)
    assert "0,42" in html and "0,41" in html    # razões do C01 e do C08


def test_pontos_de_atencao_mostram_o_aviso_e_os_limites(gestor):
    html = _html(gestor.get(_url("atencao")))
    assert "não avalia o desempenho" in html
    assert "abaixo do padrão com razão até 0,60" in html and "a partir de 1,40" in html
    assert "C01 (abaixo do padrão), C03 (acima do padrão), C08 (abaixo do padrão)" in html


def test_valor_ausente_e_escrito_por_extenso(gestor):
    html = _html(gestor.get(_url("atencao")))
    assert 'class="num">não exibida' in html  # razão de quem está fora da comparação


def test_solicitacoes_traduzem_a_situacao_das_fichas(gestor):
    html = _html(gestor.get(_url("solicitacoes")))
    assert "não localizada" in html and "nao_localizada" not in html


# --- CSV ---

def test_csv_abre_no_excel_em_portugues(gestor):
    resposta = gestor.get("/relatorios/csv/atencao/0")

    assert resposta.status_code == 200
    assert resposta.mimetype == "text/csv"
    assert resposta.headers["Content-Disposition"] == 'attachment; filename="atencao-disparidade-por-pessoa.csv"'
    texto = _html(resposta)
    assert texto.startswith("\ufeffPessoa;Nome;")  # BOM e separador ";"
    linha_c03 = next(l for l in texto.split("\r\n") if l.startswith("C03;"))
    assert ";1,48;" in linha_c03  # vírgula decimal


def test_csv_respeita_os_filtros(gestor):
    linhas = _csv(_html(gestor.get("/relatorios/csv/atencao/0?pessoa=C03")))
    assert [linha[0] for linha in linhas[1:]] == ["C03"]


def test_csv_de_tabela_inexistente_da_404(gestor):
    assert gestor.get("/relatorios/csv/producao/99").status_code == 404


def test_csv_com_filtro_invalido_da_400(gestor):
    assert gestor.get("/relatorios/csv/producao/0?inicio=2026-03-10&fim=2026-03-01").status_code == 400
    assert gestor.get("/relatorios/csv/producao/0?inicio=abc").status_code == 400


def test_relatorio_do_gestor_tem_um_link_de_csv_por_tabela(gestor):
    html = _html(gestor.get(_url("jornada", equipe="Equipe 1")))
    for indice in range(4):
        assert f"/relatorios/csv/jornada/{indice}?equipe=Equipe+1" in html


# --- Impressão ---

def test_relatorio_imprimivel_com_botao_e_data_de_emissao(gestor):
    html = _html(gestor.get(_url("producao")))
    assert '<button type="button" data-imprimir hidden>' in html
    assert "<dt>Emitido</dt>" in html and f"por {GESTOR}" in html
    assert "/static/css/estilo.css" in html and "/static/javascript/imprimir.js" in html
    assert 'class="filtros"' not in html  # a página do relatório não repete o formulário


def test_botao_imprimir_abre_a_pagina_ja_com_a_janela_de_impressao(gestor):
    assert "data-imprimir-ao-abrir" in _html(gestor.get(_url("producao", imprimir="1")))
    # Pelos links "Ver o cálculo no relatório", a página abre sem imprimir.
    html = _html(gestor.get(_url("producao", "jornada", equipe="Equipe 1")))
    assert "data-imprimir-ao-abrir" not in html
    # Dali, a pessoa baixa o PDF ou volta ao formulário com as mesmas escolhas.
    escolhas = {"equipe": ["Equipe 1"], "secao": ["producao", "jornada"]}
    for caminho in ("/relatorios/baixar", "/relatorios/"):
        href = re.search(rf'href="({re.escape(caminho)}\?[^"]*)"', html).group(1)
        assert parse_qs(urlsplit(html_.unescape(href)).query) == escolhas


def test_script_de_impressao_abre_a_janela_sozinho_so_quando_pedido(cliente):
    script = cliente.get("/static/javascript/imprimir.js").get_data(as_text=True)
    assert "[data-imprimir-ao-abrir]" in script and "window.print()" in script


def test_arquivos_de_estilo_e_script_existem(cliente):
    assert cliente.get("/static/css/estilo.css").status_code == 200
    assert cliente.get("/static/javascript/imprimir.js").status_code == 200
    css = cliente.get("/static/css/estilo.css").get_data(as_text=True)
    assert "@media print" in css and ".filtros" in css.split("@media print")[1]  # o formulário não sai no papel
    assert "button[hidden]" in css   # sem JavaScript, o botão "Imprimir" fica escondido de verdade


# --- Acessibilidade e política de conteúdo ---

@pytest.mark.parametrize("url", ["/relatorios/", _url(*SECOES)])
def test_paginas_sem_script_nem_estilo_dentro_do_html(gestor, url):
    html = _html(gestor.get(url))
    assert 'style="' not in html and "<style" not in html
    assert "<script>" not in html and "onclick" not in html


def test_estrutura_acessivel_do_formulario_e_das_tabelas(gestor):
    formulario = _html(gestor.get("/relatorios/"))
    assert '<label for="inicio">' in formulario and '<label for="pessoa">' in formulario
    assert '<label for="secao-producao">' in formulario and "<legend>2. Assuntos do relatório</legend>" in formulario
    html = _html(gestor.get(_url("producao")))
    assert '<html lang="pt-BR">' in html
    assert '<a class="pular" href="#conteudo">' in html and '<main id="conteudo"' in html
    assert '<th scope="col"' in html and '<th scope="row">' in html
    assert 'role="region"' in html and 'tabindex="0"' in html


def test_graficos_tem_texto_alem_das_barras(gestor):
    html = _html(gestor.get(_url("producao")))
    assert '<figure class="grafico grafico-empilhado">' in html
    assert 'aria-hidden="true"' in html            # a barra é decorativa
    assert "como buscador," in html                # o valor está escrito em texto


# --- Sem base importada ---

def test_sem_base_importada_explica_o_que_fazer(app, cliente, entrar):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(None)
    entrar(cliente, GESTOR)

    for url in ("/relatorios/", _url("producao"), _pdf("producao")):
        resposta = cliente.get(url)
        assert resposta.mimetype == "text/html"
        html = _html(resposta)
        assert "Ainda não há dados para mostrar" in html and "database.seeds.importar" in html

    assert cliente.get("/relatorios/csv/producao/0").status_code == 400


# --- PDF (ADR-0027) ---

def test_baixar_entrega_o_relatorio_em_pdf_para_salvar(gestor):
    resposta = gestor.get(_pdf("producao", "jornada"))

    assert resposta.status_code == 200
    assert resposta.mimetype == "application/pdf" and resposta.data.startswith(b"%PDF-")
    disposicao = resposta.headers["Content-Disposition"]
    assert re.fullmatch(r'attachment; filename="relatorio-de-produtividade-\d{4}-\d{2}-\d{2}-\d{2}h\d{2}\.pdf"', disposicao)
    assert resposta.headers["Cache-Control"] == "no-store"   # o arquivo não fica guardado no navegador


def test_pdf_tem_os_assuntos_pedidos_na_ordem_com_o_cabecalho(gestor):
    resposta = gestor.get(_pdf(*reversed(list(SECOES))))  # a ordem do endereço não importa
    # Cada assunto é um marcador do PDF (o painel lateral do leitor), na ordem do relatório.
    marcadores = [m.title for m in PdfReader(io.BytesIO(resposta.data)).outline]
    assert marcadores == [secao.titulo for secao in SECOES.values()]
    texto = _texto_do_pdf(resposta)
    assert texto.count("Como é calculado:") == len(SECOES)
    assert "Relatório de produtividade" in texto and f"por {GESTOR}" in texto
    assert "Assuntos deste relatório" in texto and "Página 1 de" in texto


def test_pdf_tem_os_mesmos_numeros_da_pagina_do_relatorio(gestor):
    pagina = _html(gestor.get(_url("producao", "solicitacoes")))
    texto = _texto_do_pdf(gestor.get(_pdf("producao", "solicitacoes")))
    resumos = re.findall(r'<dl class="resumo">(.*?)</dl>', pagina, re.S)
    valores = [html_.unescape(v) for bloco in resumos for v in re.findall(r"<dd>(.*?)</dd>", bloco)]
    assert len(valores) > 5
    for valor in valores:
        assert valor in texto, valor


def test_pdf_descreve_os_filtros_escolhidos(gestor):
    texto = _texto_do_pdf(gestor.get(_pdf("producao", inicio="2026-03-09", fim="2026-03-15", pessoa="C03")))
    assert "Período 09/03/2026 a 15/03/2026" in texto
    assert "Pessoa C03 " in texto and "Equipe todas" in texto


def test_pdf_do_consulta_traz_so_os_assuntos_que_ele_pode_ver(consulta):
    texto = _texto_do_pdf(consulta.get(_pdf(*OPERACIONAIS)))
    assert all(SECOES[nome].titulo in texto for nome in OPERACIONAIS)
    assert SECOES["atencao"].titulo not in texto


@pytest.mark.parametrize("filtros, mensagem", [
    ({"inicio": "2026-03-10", "fim": "2026-03-09"}, "posterior"),
    ({"inicio": "10/03/2026"}, "Valor inválido no filtro &#34;Data inicial&#34;"),
    ({"pessoa": "Z99"}, "Pessoa desconhecida"),
])
def test_pdf_com_filtro_invalido_volta_ao_formulario_sem_arquivo(gestor, filtros, mensagem):
    resposta = gestor.get(_pdf("producao", **filtros))
    assert resposta.status_code == 400 and resposta.mimetype == "text/html"
    assert "Content-Disposition" not in resposta.headers
    assert mensagem in _html(resposta)
