"""
As telas e o relatório com a BASE DE TESTE (ADR-0024): outra base, com outros valores (outra equipe,
3 semanas, outros códigos) e inconsistências diferentes das da base fornecida. Se alguma tela
dependesse de um valor da base fornecida, ela quebraria aqui.

A base de teste é lida dos CSVs (database/dados/base-de-teste), como a base fornecida nos outros
testes de rota (RepositorioFixo, em conftest.py).
"""
from urllib.parse import urlencode

import pytest

from backend.config import parametros as P
from backend.controllers.apoio import CHAVE_REPOSITORIO_DE_INDICADORES
from backend.services.acesso import VER_INDICADORES
from backend.services.acompanhamento import ultimo_dia_com_registro
from backend.services import qualidade as Q
from backend.services.importacao_service import processar
from backend.services.relatorios import SECOES
from tests.rotas.conftest import PASTA_DA_BASE, RepositorioFixo

PASTA_DE_TESTE = PASTA_DA_BASE / "base-de-teste"


@pytest.fixture(scope="module")
def base_de_teste():
    return processar(PASTA_DE_TESTE)[0]


@pytest.fixture
def app(app, base_de_teste):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(base_de_teste)
    return app


def _enderecos(base, so_indicadores: bool = False) -> list[str]:
    """As telas, com filtros calculados a partir da própria base (nenhum valor fixo)."""
    buscador = next(c.id_colaborador for c in base.cadastro.colaboradores.values() if c.funcao == P.FUNCAO_BUSCADOR)
    chefe = next(c.id_colaborador for c in base.cadastro.colaboradores.values()
                 if c.funcao not in (P.FUNCAO_BUSCADOR, P.FUNCAO_LIDER))
    dia = ultimo_dia_com_registro(base).isoformat()
    secoes = [nome for nome, s in SECOES.items() if not so_indicadores or s.permissao == VER_INDICADORES]
    todas = urlencode([("secao", nome) for nome in secoes])
    enderecos = ["/produtividade", f"/produtividade?inicio={dia}&fim={dia}", "/operadores",
                 f"/operadores?pessoa={buscador}", f"/operadores?pessoa={chefe}", "/fichas",
                 f"/fichas?dia={dia}", "/fichas?situacao=nao_encontradas", f"/relatorios/?{todas}",
                 f"/relatorios/ver?{todas}", f"/relatorios/baixar?{todas}", "/qualidade"]
    enderecos += [f"/qualidade?grupo={grupo}" for grupo in Q.PROBLEMAS + (Q.VALIDOS,)]
    return enderecos if so_indicadores else enderecos + ["/bases", "/qualidade.csv"]


def test_todas_as_telas_abrem_com_a_base_de_teste(gestor, base_de_teste):
    for url in _enderecos(base_de_teste):
        resposta = gestor.get(url)
        assert resposta.status_code == 200, url
        if resposta.mimetype == "application/pdf":          # o relatório em PDF (ADR-0027) é binário
            continue
        html = resposta.get_data(as_text=True)
        assert 'role="alert"' not in html, url             # nenhuma mensagem de erro


def test_consulta_tambem_abre_as_telas_com_a_base_de_teste(consulta, base_de_teste):
    for url in _enderecos(base_de_teste, so_indicadores=True):
        assert consulta.get(url).status_code == 200, url


def test_qualidade_mostra_todas_as_regras_plantadas_na_base_de_teste(gestor):
    """A base de teste exercita as 19 regras (tests/integracao/test_base_de_teste.py): todas aparecem na tela."""
    html = gestor.get("/qualidade").get_data(as_text=True)
    assert "<strong>Base de teste</strong>" in html
    for regra in Q.REGRAS:
        assert f'<th scope="row">{regra}</th>' in html, regra


def test_tela_bases_reconhece_a_base_de_teste_em_uso(gestor):
    html = gestor.get("/bases").get_data(as_text=True)
    em_uso = html.split('<section class="cartao em-uso"')[1].split("</section>")[0]
    assert '<h2 id="titulo-em-uso">Base de teste</h2>' in em_uso
    assert "database/dados/base-de-teste" in em_uso
