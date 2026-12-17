"""
Testes das ROTAS das cinco telas (ADR-0021): Acompanhar produtividade, Operadores, Fichas,
Importar dados e o menu que leva ao Relatório. Também: permissões, filtros e acessibilidade.

A base vem dos CSVs fornecidos, no lugar do banco (RepositorioFixo, em conftest.py). A
importação usa um repositório falso, que só guarda o que receberia: assim o banco de teste
continua sem base (o teste de integração da importação grava de verdade).
"""
import io
import re

import pytest

from backend.controllers.apoio import CHAVE_REPOSITORIO_DE_INDICADORES
from backend.controllers.importacao_controller import ARQUIVOS, CHAVE_REPOSITORIO_DE_IMPORTACAO
from tests.rotas.conftest import CONSULTA, GESTOR, PASTA_DA_BASE, RepositorioFixo

TELAS = ["/produtividade", "/operadores", "/fichas", "/importar"]


class ImportacaoFalsa:
    recebidas: list = []

    def __init__(self, sessao):
        pass

    def substituir_base(self, base):
        ImportacaoFalsa.recebidas.append(base)
        return 7


@pytest.fixture
def app(app, base_fornecida):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(base_fornecida)
    app.extensions[CHAVE_REPOSITORIO_DE_IMPORTACAO] = ImportacaoFalsa
    ImportacaoFalsa.recebidas = []
    return app


def _html(resposta):
    return resposta.get_data(as_text=True)


def _menu(html):
    """Os itens do menu principal, na ordem: [(endereço, texto)]."""
    menu = html.split('<nav class="menu" aria-label="Telas">')[1].split("</nav>")[0]
    return re.findall(r'<a href="([^"]+)"[^>]*>.*?<span>([^<]+)</span></a>', menu)


def _linhas_da_tabela(html):
    return html.split('<table class="tabela-fichas">')[1].split("</tbody>")[0].count("<tr>") - 1  # menos o cabeçalho


# --- Navegação ---

def test_pagina_inicial_e_acompanhar_produtividade(gestor):
    resposta = gestor.get("/")
    assert resposta.status_code == 302 and resposta.headers["Location"] == "/produtividade"


def test_menu_tem_as_cinco_telas_na_ordem_e_marca_a_atual(gestor):
    html = _html(gestor.get("/fichas"))
    assert _menu(html) == [("/produtividade", "Acompanhar produtividade"), ("/operadores", "Operadores"),
                           ("/fichas", "Fichas"), ("/importar", "Importar dados"), ("/relatorios/", "Relatório")]
    menu = html.split('<nav class="menu" aria-label="Telas">')[1].split("</nav>")[0]
    assert 'href="/fichas" aria-current="page"' in menu and menu.count('aria-current="page"') == 1


def test_consulta_ve_quatro_telas_e_nao_abre_a_importacao(consulta):
    menu = _menu(_html(consulta.get("/produtividade")))
    assert [texto for _, texto in menu] == ["Acompanhar produtividade", "Operadores", "Fichas", "Relatório"]
    assert consulta.get("/importar").status_code == 403
    assert consulta.post("/importar").status_code == 403


@pytest.mark.parametrize("url", TELAS)
def test_telas_exigem_login(cliente, usuarios, url):
    resposta = cliente.get(url)
    assert resposta.status_code == 302 and resposta.headers["Location"].startswith("/entrar?proxima=")


@pytest.mark.parametrize("url", ["/painel", "/comparar"])
def test_enderecos_antigos_nao_existem_mais(gestor, url):
    assert gestor.get(url).status_code == 404


# --- Acompanhar produtividade ---

def test_painel_abre_com_o_periodo_todo(gestor):
    html = _html(gestor.get("/produtividade"))
    assert '<a href="/produtividade" aria-current="true">Período todo</a>' in html
    assert 'href="/produtividade?inicio=2026-03-09&amp;fim=2026-03-15">Última semana</a>' in html
    assert 'href="/produtividade?inicio=2026-03-13&amp;fim=2026-03-13">Último dia</a>' in html
    assert 'min="2026-03-02" max="2026-03-15"' in html      # o calendário fica dentro da base


def test_painel_mostra_os_numeros_principais(gestor):
    html = _html(gestor.get("/produtividade"))
    assert "<strong>80</strong> <span>fichas encontradas no período</span>" in html
    assert "38 na anterior (11% a mais)" in html             # última semana: 42 contra 38
    assert "<strong>12</strong> <span>fichas continuavam em busca no fim de 15/03/2026</span>" in html
    assert "A mais antiga é a F00066, em busca desde 10/03 às 08:30." in html
    assert "6 fichas foram dadas como não localizadas no período." in html
    assert "<strong>59%</strong> <span>das fichas foram encontradas já na 1ª busca</span>" in html
    assert "Tempo até encontrar" not in html and "em média, do início da busca" not in html   # ADR-0022
    assert "<strong>73%</strong> <span class=\"detalhe\">43 de 59 buscas · 1 ficha ainda em busca</span>" in html
    assert "<strong>25%</strong> <span class=\"detalhe\">37 de 146 buscas · 11 fichas ainda em busca</span>" in html


def test_painel_leva_as_fichas_e_as_pessoas(gestor, base_fornecida):
    html = _html(gestor.get("/produtividade"))
    assert 'href="/fichas?situacao=encontradas"' in html and 'href="/fichas?situacao=nao_encontradas"' in html
    for pessoa in base_fornecida.cadastro.colaboradores:
        if pessoa != "C11":   # o chefe não buscou fichas: aparece na nota, e não nas barras
            assert f'href="/operadores?pessoa={pessoa}"' in html
    assert "Sem buscas no período: Sérgio Andrade (Chefe do núcleo)." in html


def test_gestor_ve_quem_esta_fora_do_padrao_dos_colegas(gestor):
    html = _html(gestor.get("/produtividade"))
    assert "Fora do padrão dos colegas:" in html
    for nome in ("Ana Ribeiro (abaixo)", "Carla Mendes (acima)", "Hugo Campos (abaixo)"):
        assert nome in html


def test_consulta_nao_ve_a_comparacao_com_os_colegas(consulta):
    html = _html(consulta.get("/produtividade"))
    assert "padrão dos colegas" not in html and "(abaixo)" not in html
    assert "<strong>80</strong>" in html


# --- Sino de alertas (ADR-0022) ---

def _sino(html):
    """O sino do topo (o trecho do <details class="sino">), ou None se a página não o tem."""
    if '<details class="sino"' not in html:
        return None
    return html.split('<details class="sino"')[1].split("</details>")[0]


def test_sino_do_gestor_avisa_quem_esta_abaixo_do_padrao_dos_colegas(gestor):
    sino = _sino(_html(gestor.get("/produtividade")))
    assert '<span class="contador" aria-hidden="true">2</span>' in sino
    assert "Alertas: 2 pessoas abaixo do padrão dos colegas" in sino
    assert "Período todo da base: 02/03/2026 a 15/03/2026" in sino
    for pessoa, nome in (("C01", "Ana Ribeiro"), ("C08", "Hugo Campos")):
        assert f'<a href="/operadores?pessoa={pessoa}">' in sino
        assert f"<strong>{nome}</strong> está abaixo do padrão dos colegas" in sino
    assert "Encontrou 3 fichas; pela taxa dos colegas nas mesmas áreas, o esperado era 7,2." in sino
    assert "Carla Mendes" not in sino                       # acima do padrão não é alerta
    assert "não avalia o desempenho de ninguém" in sino
    assert 'href="/relatorios/?gerar=1&amp;secao=atencao#resultado"' in sino


@pytest.mark.parametrize("url", ["/operadores", "/operadores?pessoa=C03", "/fichas", "/importar", "/relatorios/"])
def test_sino_aparece_em_todas_as_telas_do_gestor(gestor, url):
    sino = _sino(_html(gestor.get(url)))
    assert sino is not None and "Ana Ribeiro" in sino and "Hugo Campos" in sino


def test_sino_olha_o_periodo_todo_mesmo_com_outro_periodo_na_tela(gestor):
    # Na última semana, Ana Ribeiro tem só 8 tentativas (dados insuficientes); o sino olha a base toda.
    html = _html(gestor.get("/produtividade?inicio=2026-03-09&fim=2026-03-15"))
    sino = _sino(html)
    assert "Período todo da base: 02/03/2026 a 15/03/2026" in sino and "Ana Ribeiro" in sino


def test_sem_sino_para_o_consulta_e_na_pagina_de_entrada(consulta, cliente):
    for url in ("/produtividade", "/operadores?pessoa=C01", "/relatorios/"):
        assert _sino(_html(consulta.get(url))) is None
    cliente.post("/sair")
    assert _sino(_html(cliente.get("/entrar"))) is None


def test_ultimo_dia_mostra_os_dias_anteriores_como_contexto(gestor):
    html = _html(gestor.get("/produtividade?inicio=2026-03-13&fim=2026-03-13"))
    assert 'aria-current="true">Último dia</a>' in html
    assert "Média dos dias anteriores" in html and 'class="contexto"' in html
    assert "Poucos dados no período para comparar cada pessoa com os colegas." in html


def test_periodo_que_nao_e_atalho_aparece_escrito(gestor):
    html = _html(gestor.get("/produtividade?inicio=2026-03-03&fim=2026-03-05"))
    assert '<span class="atual" aria-current="true">03/03/2026 a 05/03/2026</span>' in html


@pytest.mark.parametrize("url, mensagem", [
    ("/produtividade?inicio=2026-04-01", "A data inicial (01/04/2026) é posterior à final (15/03/2026)."),
    ("/produtividade?inicio=2026-01-01&fim=2026-01-31", "dentro da base importada"),
    ("/produtividade?inicio=13/03/2026", "Data inicial"),
])
def test_periodo_invalido_explica_o_motivo_e_mantem_os_atalhos(gestor, url, mensagem):
    resposta = gestor.get(url)
    assert resposta.status_code == 400
    html = _html(resposta)
    assert 'role="alert"' in html and mensagem in html
    assert ">Período todo</a>" in html          # dá para voltar com um clique


# --- Operadores ---

def test_lista_de_operadores_mostra_so_os_nomes(gestor, base_fornecida):
    html = _html(gestor.get("/operadores"))
    lista = html.split('<ul class="lista-operadores">')[1].split("</ul>")[0]
    assert lista.count("<li>") == len(base_fornecida.cadastro.colaboradores)
    for pessoa, c in base_fornecida.cadastro.colaboradores.items():
        assert f'<a href="/operadores?pessoa={pessoa}">' in lista and f"<span>{c.nome}</span>" in lista
    assert "numero-grande" not in html and "<table" not in html


def test_operador_mostra_a_producao_da_pessoa(gestor):
    html = _html(gestor.get("/operadores?pessoa=C03"))
    assert "<h1>Carla Mendes</h1>" in html and "Buscador · Equipe 1 · 02/03/2026 a 15/03/2026" in html
    assert "<strong>19</strong> <span>fichas encontradas em 24 buscas</span>" in html
    assert "3 buscas por dia disponível" in html
    assert "de 10 dias úteis · 2 ausências" in html
    assert "Buscas por dia" in html and "Encontrou a ficha" in html and "Não encontrou" in html
    assert 'href="/operadores">' in html     # volta para a lista


def test_gestor_ve_a_comparacao_do_operador_com_os_colegas(gestor):
    html = _html(gestor.get("/operadores?pessoa=C03"))
    assert "Comparado com os colegas" in html and "Acima do padrão dos colegas" in html
    assert "o esperado eram 12,8 processos encontrados; foram 19" in html
    assert "não avalia o desempenho de ninguém" in html


def test_consulta_ve_o_operador_sem_a_comparacao(consulta):
    html = _html(consulta.get("/operadores?pessoa=C03"))
    assert "<strong>19</strong>" in html
    assert "Comparado com os colegas" not in html and "padrão dos colegas" not in html


def test_chefe_sem_buscas_mostra_as_etapas_registradas(gestor):
    html = _html(gestor.get("/operadores?pessoa=C11"))
    assert "<h1>Sérgio Andrade</h1>" in html
    assert "<strong>263</strong> <span>etapas registradas" in html and "Etapas registradas por dia" in html


def test_operador_com_periodo_mantem_a_pessoa_nos_atalhos(gestor):
    html = _html(gestor.get("/operadores?pessoa=C03&inicio=2026-03-09&fim=2026-03-15"))
    assert "Buscador · Equipe 1 · 09/03/2026 a 15/03/2026" in html
    atalho = 'href="/operadores?inicio=2026-03-09&amp;fim=2026-03-15&amp;pessoa=C03" aria-current="true"'
    assert atalho + ">Última semana" in html
    assert '<input type="hidden" name="pessoa" value="C03">' in html


def test_operador_desconhecido(gestor):
    resposta = gestor.get("/operadores?pessoa=Z99")
    assert resposta.status_code == 400 and "Operador desconhecido: Z99." in _html(resposta)


# --- Fichas ---

def test_fichas_mostra_todas_com_situacao_quando_e_quem_encontrou(gestor):
    html = _html(gestor.get("/fichas"))
    assert "Situação no fim de 15/03/2026, último dia da base." in html
    assert _linhas_da_tabela(html) == 98
    assert 'aria-current="page">Todas <span class="contagem">98</span>' in html
    assert '>Encontradas <span class="contagem">80</span>' in html
    assert '>Não encontradas <span class="contagem">18</span>' in html
    # F00001: urgente, encontrada em 02/03 às 09:25 por Elisa Prado (C05).
    linha = html.split('<span class="numero-ficha">F00001</span>')[1].split("</tr>")[0]
    assert "Urgente" in linha and "Encontrada" in linha and "02/03/2026 às 09:25" in linha
    assert '<a href="/operadores?pessoa=C05">Elisa Prado</a>' in linha


def test_fichas_encontradas(gestor):
    html = _html(gestor.get("/fichas?situacao=encontradas"))
    assert _linhas_da_tabela(html) == 80
    assert "Não encontrada" not in html.split('<table class="tabela-fichas">')[1]
    # F00097: o REC conforme não tem hora (RN-020): a tela diz isso, em vez de inventar uma hora.
    assert "hora não registrada" in html.split('<span class="numero-ficha">F00097</span>')[1].split("</tr>")[0]


def test_fichas_nao_encontradas_separam_em_busca_e_nao_localizada(gestor):
    html = _html(gestor.get("/fichas?situacao=nao_encontradas"))
    assert _linhas_da_tabela(html) == 18
    assert html.count("ainda em busca</span>") == 12 and html.count("dada como não localizada</span>") == 6


def test_busca_pelo_numero_da_ficha_junto_com_a_aba(gestor):
    html = _html(gestor.get("/fichas?situacao=nao_encontradas&busca=f0006"))
    assert _linhas_da_tabela(html) == 1 and '<span class="numero-ficha">F00066</span>' in html
    # As contagens das abas já consideram o número buscado, e a aba atual fica na busca.
    assert '>Todas <span class="contagem">10</span>' in html and '>Encontradas <span class="contagem">9</span>' in html
    assert '<input type="hidden" name="situacao" value="nao_encontradas">' in html


def test_busca_sem_resultado(gestor):
    html = _html(gestor.get("/fichas?busca=X99"))
    assert "Nenhuma ficha com esse número." in html and '<table class="tabela-fichas">' not in html


@pytest.mark.parametrize("url, mensagem", [
    ("/fichas?situacao=perdidas", "Situação desconhecida"),
    ("/fichas?busca=" + "1" * 31, "Número da ficha"),
])
def test_filtro_de_fichas_invalido(gestor, url, mensagem):
    resposta = gestor.get(url)
    assert resposta.status_code == 400
    html = _html(resposta)
    assert 'role="alert"' in html and mensagem in html


# --- Importação ---

def _arquivos(**trocar):
    dados = {campo: (io.BytesIO((PASTA_DA_BASE / nome).read_bytes()), nome) for campo, nome in ARQUIVOS.items()}
    dados.update(trocar)
    return dados


def test_formulario_de_importacao(gestor):
    html = _html(gestor.get("/importar"))
    assert 'enctype="multipart/form-data"' in html
    for campo in ARQUIVOS:
        assert f'<input type="file" id="{campo}" name="{campo}"' in html
    assert "substitui a base inteira" in html


def test_importa_a_base_e_mostra_o_resumo_do_tratamento(gestor):
    resposta = gestor.post("/importar", data=_arquivos(), content_type="multipart/form-data")

    assert resposta.status_code == 200
    html = _html(resposta)
    assert "Importação 7 concluída" in html
    assert "02/03/2026 a 15/03/2026 (inferido dos dados)" in html
    assert "Fichas: não localizada" in html
    assert len(ImportacaoFalsa.recebidas) == 1
    assert ImportacaoFalsa.recebidas[0].origem == f"enviada pela tela por {GESTOR}"  # não a pasta temporária


def test_importa_com_o_periodo_informado(gestor):
    dados = _arquivos(inicio="2026-03-02", fim="2026-03-15")
    html = _html(gestor.post("/importar", data=dados, content_type="multipart/form-data"))
    assert "02/03/2026 a 15/03/2026 (informado)" in html


def test_o_nome_do_arquivo_enviado_e_ignorado(gestor):
    # Um nome com "../" não escolhe onde o arquivo é gravado: vale o nome fixo do campo.
    dados = _arquivos(producao=(io.BytesIO((PASTA_DA_BASE / "producao.csv").read_bytes()), "../../fora.csv"))
    assert gestor.post("/importar", data=dados, content_type="multipart/form-data").status_code == 200


@pytest.mark.parametrize("trocar, mensagem", [
    ({"ausencias": (io.BytesIO(b""), "")}, "Faltou: ausencias.csv"),
    ({"producao": (io.BytesIO(b"a;b\n1;2\n"), "producao.csv")}, "colunas ausentes"),
    ({"colaboradores": (io.BytesIO(b"\xff\xfe\x00 lixo"), "colaboradores.csv")}, "UTF-8"),
    ({"inicio": "2026-03-02"}, "Período inválido"),
    ({"inicio": "2026-03-15", "fim": "2026-03-02"}, "Período inválido"),
])
def test_importacao_recusada_nao_troca_a_base(gestor, trocar, mensagem):
    resposta = gestor.post("/importar", data=_arquivos(**trocar), content_type="multipart/form-data")

    assert resposta.status_code == 400
    assert mensagem in _html(resposta)
    assert ImportacaoFalsa.recebidas == []


def test_envio_grande_demais_e_recusado(app, gestor):
    app.config["MAX_CONTENT_LENGTH"] = 1024
    resposta = gestor.post("/importar", data=_arquivos(), content_type="multipart/form-data")
    assert resposta.status_code == 413
    assert ImportacaoFalsa.recebidas == []


# --- Acessibilidade e política de conteúdo ---

@pytest.mark.parametrize("url", ["/produtividade", "/produtividade?inicio=2026-03-13&fim=2026-03-13",
                                 "/operadores", "/operadores?pessoa=C03", "/operadores?pessoa=C11",
                                 "/fichas", "/importar", "/relatorios/"])
def test_telas_sem_script_nem_estilo_dentro_do_html(gestor, url):
    html = _html(gestor.get(url))
    assert 'style="' not in html and "<style" not in html
    assert "<script>" not in html and "onclick" not in html
    assert '<main id="conteudo"' in html and "<h1>" in html
    assert 'href="/painel"' not in html and 'href="/comparar"' not in html


def test_graficos_tem_texto_e_tabela_com_os_numeros(gestor):
    html = _html(gestor.get("/produtividade"))
    assert html.count('role="img" aria-label="') >= 1
    assert html.count("Ver os números") >= 3          # gráfico do dia, linha do pulso e pessoas
    assert "data-dica=" in html                        # a dica de cada coluna, ao passar o mouse


def test_sem_base_importada_o_gestor_e_levado_a_importacao(app, cliente, entrar):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(None)
    entrar(cliente, GESTOR)
    for url in ("/produtividade", "/operadores", "/fichas"):
        html = _html(cliente.get(url))
        assert "Ainda não há dados para mostrar" in html and 'href="/importar"' in html
        assert _sino(html) is None                          # sem base, não há com quem comparar


def test_sem_base_importada_o_consulta_e_avisado_sem_link_para_importar(app, cliente, entrar):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(None)
    entrar(cliente, CONSULTA)
    html = _html(cliente.get("/produtividade"))
    assert "Ainda não há dados para mostrar" in html and 'href="/importar"' not in html
