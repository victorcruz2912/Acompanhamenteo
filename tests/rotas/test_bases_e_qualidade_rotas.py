"""
Testes das ROTAS das telas Bases e Qualidade dos dados (ADR-0024).

- Bases (só o Gestor): a pasta das bases é trocada por uma pasta do teste (app.config
  PASTA_DAS_BASES), com cópias da base fornecida; a importação usa o repositório falso dos
  outros testes de rota, então o banco de teste continua sem base.
- Qualidade dos dados (os dois perfis): a base em uso é a base fornecida, lida dos CSVs
  (RepositorioFixo); os números esperados vêm dela, não de valores fixos.
"""
import shutil

import pytest

from backend.controllers.apoio import CHAVE_PASTA_DAS_BASES, CHAVE_REPOSITORIO_DE_INDICADORES
from backend.controllers.importacao_controller import CHAVE_REPOSITORIO_DE_IMPORTACAO
from backend.services import qualidade as Q
from backend.services.importacao_service import impressao_digital
from backend.validators.csv_schemas import COLUNAS
from tests.rotas.conftest import CONSULTA, GESTOR, PASTA_DA_BASE, RepositorioFixo
from tests.rotas.test_acompanhamento_rotas import ImportacaoFalsa


@pytest.fixture
def pasta_das_bases(tmp_path):
    """A base padrão (cópia da fornecida, com LEIAME), uma segunda base e uma incompleta."""
    raiz = tmp_path / "dados"
    for pasta, arquivos in ((raiz, COLUNAS), (raiz / "segunda", COLUNAS), (raiz / "incompleta", ["producao.csv"])):
        pasta.mkdir(parents=True)
        for nome in arquivos:
            shutil.copyfile(PASTA_DA_BASE / nome, pasta / nome)
    (raiz / "LEIAME.md").write_text("# Base da comissão\n\nOs arquivos enviados.\n", encoding="utf-8")
    (raiz / "segunda" / "LEIAME.md").write_text("# Segunda base\n\nOutra base, para testar.\n", encoding="utf-8")
    with (raiz / "segunda" / "ausencias.csv").open("ab") as f:     # um byte a mais: é outra base
        f.write(b"\n")
    return raiz


@pytest.fixture
def app(app, base_fornecida, pasta_das_bases):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(base_fornecida)
    app.extensions[CHAVE_REPOSITORIO_DE_IMPORTACAO] = ImportacaoFalsa
    app.config[CHAVE_PASTA_DAS_BASES] = pasta_das_bases
    ImportacaoFalsa.recebidas = []
    ImportacaoFalsa.registros = []
    ImportacaoFalsa.guardada = None
    return app


def _html(resposta):
    return resposta.get_data(as_text=True)


def _cartoes_de_base(html):
    lista = html.split('<ul class="bases">')[1].split("</ul>")[0]
    return lista.split('<li class="cartao base')[1:]


# --- Bases ---

def test_bases_mostra_quantas_sao_a_padrao_e_a_em_uso(gestor):
    html = _html(gestor.get("/bases"))
    assert "2 bases no sistema" in html                         # a incompleta não conta
    assert "<code>PASTA_DAS_BASES</code>" in html
    cartoes = _cartoes_de_base(html)
    assert len(cartoes) == 3
    padrao, incompleta, segunda = cartoes
    assert "Base da comissão" in padrao and "Padrão do sistema" in padrao and "Em uso" in padrao
    assert "Usar esta base" not in padrao                      # já está em uso
    assert "Não pode ser usada: faltam" in incompleta and "Usar esta base" not in incompleta
    assert "Segunda base" in segunda and 'name="base" value="segunda"' in segunda and "Em uso" not in segunda


def test_bases_mostra_a_base_em_uso_sem_o_caminho_do_computador(gestor, pasta_das_bases):
    html = _html(gestor.get("/bases"))
    em_uso = html.split('<section class="cartao em-uso"')[1].split("</section>")[0]
    assert '<h2 id="titulo-em-uso">Base da comissão</h2>' in em_uso
    assert "pasta database/dados" in em_uso                    # de onde veio a base fornecida
    assert str(PASTA_DA_BASE) not in html and str(pasta_das_bases) not in html


def test_usar_uma_base_da_lista(gestor, pasta_das_bases):
    resposta = gestor.post("/bases/usar", data={"base": "segunda"})

    assert resposta.status_code == 200
    html = _html(resposta)
    assert 'A base "Segunda base" agora está em uso <small>(importação 7)</small>' in html
    recebida, = ImportacaoFalsa.recebidas
    assert recebida.origem == f"Segunda base, escolhida na tela Bases por {GESTOR}"
    assert recebida.arquivos == impressao_digital(pasta_das_bases / "segunda")


def test_usar_a_base_padrao(gestor, pasta_das_bases):
    assert gestor.post("/bases/usar", data={"base": "."}).status_code == 200
    assert ImportacaoFalsa.recebidas[0].arquivos == impressao_digital(pasta_das_bases)


@pytest.mark.parametrize("chave", ["", "nao-existe", "..", "../dados", "/etc", "sem-csv"])
def test_base_fora_da_lista_e_recusada(gestor, chave):
    resposta = gestor.post("/bases/usar", data={"base": chave})
    assert resposta.status_code == 400
    assert "Essa base não está na lista" in _html(resposta)
    assert ImportacaoFalsa.recebidas == []


def test_base_incompleta_e_recusada(gestor):
    resposta = gestor.post("/bases/usar", data={"base": "incompleta"})
    assert resposta.status_code == 400
    assert "A base &#34;incompleta&#34; não pode ser usada: ausencias.csv" in _html(resposta)  # aspas escapadas
    assert ImportacaoFalsa.recebidas == []


def test_sem_base_em_uso_todas_podem_ser_usadas(app, cliente, entrar):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(None)
    entrar(cliente, GESTOR)
    html = _html(cliente.get("/bases"))
    assert "Nenhuma base em uso" in html
    assert html.count("Usar esta base</button>") == 2


def test_consulta_nao_ve_a_tela_bases(consulta):
    assert consulta.get("/bases").status_code == 403
    assert consulta.post("/bases/usar", data={"base": "segunda"}).status_code == 403
    assert ImportacaoFalsa.recebidas == []


# --- Qualidade dos dados ---

def _linhas_de_registros(html):
    tabela = html.split('<table class="tabela-fichas tabela-qualidade">')[1].split("</tbody>")[0]
    return tabela.split("<tbody>")[1].count("<tr>")


def _registros(base, grupo=None, regra=None):
    na_aba = (lambda r: r.grupo in Q.PROBLEMAS) if grupo is None else (lambda r: r.grupo == grupo)
    return [r for r in Q.registros_tratados(base, ver_ausencias=True) if na_aba(r) and regra in (None, r.regra)]


def test_qualidade_mostra_o_resumo_as_regras_e_os_registros(gestor, base_fornecida):
    resposta = gestor.get("/qualidade")
    assert resposta.status_code == 200
    html = _html(resposta)
    assert "<h1>Qualidade dos dados</h1>" in html and "<strong>Base da comissão</strong>" in html
    regras = {o.regra for l in base_fornecida.tratamento.lancamentos for o in l.ocorrencias}
    for regra in regras:
        assert f'<th scope="row">{regra}</th>' in html
    assert _linhas_de_registros(html) == len(_registros(base_fornecida))


def test_qualidade_abas_e_filtro_por_regra(gestor, base_fornecida):
    for grupo in Q.PROBLEMAS + (Q.VALIDOS,):
        html = _html(gestor.get(f"/qualidade?grupo={grupo}"))
        esperados = _registros(base_fornecida, grupo)
        if esperados:
            assert _linhas_de_registros(html) == len(esperados), grupo
            assert html.count(f'<span class="selo {grupo}">') == len(esperados)
    regra = max({r.regra for r in _registros(base_fornecida)}, key=lambda n: len(_registros(base_fornecida, None, n)))
    html = _html(gestor.get(f"/qualidade?regra={regra}"))
    assert _linhas_de_registros(html) == len(_registros(base_fornecida, None, regra))
    assert f'<option value="{regra}" selected>' in html


def test_qualidade_procura_pela_ficha(gestor, base_fornecida):
    ficha = next(r.ficha for r in _registros(base_fornecida) if r.ficha != "sem número")
    html = _html(gestor.get(f"/qualidade?procura={ficha}"))
    esperados = [r for r in _registros(base_fornecida) if r.contem(ficha)]
    assert _linhas_de_registros(html) == len(esperados) >= 1
    assert html.count(f'<span class="numero-ficha">{ficha}</span>') == sum(r.ficha == ficha for r in esperados)


@pytest.mark.parametrize("url, mensagem", [
    ("/qualidade?grupo=apagados", "Aba desconhecida"),
    ("/qualidade?regra=RN-1", "Valor inválido no filtro &#34;Regra&#34;"),
    ("/qualidade?procura=" + "x" * 31, "Valor inválido no filtro &#34;Ficha ou linha&#34;"),
])
def test_qualidade_filtro_invalido(gestor, url, mensagem):
    resposta = gestor.get(url)
    assert resposta.status_code == 400
    assert mensagem in _html(resposta)


def test_consulta_ve_a_qualidade_sem_o_tipo_das_ausencias(app, cliente, entrar, base_fornecida):
    com_tipo = [r for r in Q.registros_tratados(base_fornecida, ver_ausencias=True) if "estava ausente (" in r.motivo]
    if not com_tipo:
        pytest.skip("a base não tem registro tratado por causa de uma ausência")
    entrar(cliente, GESTOR)
    url = f"/qualidade?grupo={com_tipo[0].grupo}&procura={com_tipo[0].ficha}"
    assert "estava ausente (" in _html(cliente.get(url))
    cliente.post("/sair")
    entrar(cliente, CONSULTA)
    resposta = cliente.get(url)
    assert resposta.status_code == 200
    html = _html(resposta)
    assert "estava ausente (" not in html and "estava ausente em" in html
    assert "Baixar todos os registros" not in html              # sem a exportação


def test_csv_da_qualidade_para_o_gestor(gestor, base_fornecida):
    resposta = gestor.get("/qualidade.csv")
    assert resposta.status_code == 200 and resposta.mimetype == "text/csv"
    assert 'filename="qualidade-dos-dados.csv"' in resposta.headers["Content-Disposition"]
    linhas = _html(resposta).lstrip("﻿").strip().splitlines()
    assert linhas[0] == ";".join(Q.CABECALHO_DO_CSV)
    assert len(linhas) - 1 == len(Q.registros_tratados(base_fornecida, ver_ausencias=True))


def test_consulta_nao_baixa_o_csv_da_qualidade(consulta):
    assert consulta.get("/qualidade.csv").status_code == 403


def test_csv_da_qualidade_sem_base(app, gestor):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(None)
    assert gestor.get("/qualidade.csv").status_code == 404
