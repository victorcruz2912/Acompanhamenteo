"""
Testes das ROTAS com uma base cheia de problemas (ADR-0025).

A base de verificação da comissão tem "outras inconsistências". Aqui, as telas recebem a base
fornecida com linhas problemáticas a mais (tests/integracao/test_bases_alteradas.py) e precisam
abrir para os dois perfis, sem erro e sem deixar o HTML de dentro da planilha virar código.
"""
import re

import pytest

from backend.controllers.apoio import CHAVE_REPOSITORIO_DE_INDICADORES
from backend.services.importacao_service import processar
from tests.integracao.test_bases_alteradas import base_com_problemas
from tests.rotas.conftest import RepositorioFixo

TELAS = ["/produtividade", "/operadores", "/fichas", "/qualidade", "/relatorios/", "/bases",
         "/fichas/adicionar", "/operadores/adicionar"]


@pytest.fixture
def app(app, tmp_path):
    base = processar(base_com_problemas(tmp_path / "base"))[0]
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(base)
    return app


def _links(html: str) -> set[str]:
    """Os links que a própria tela oferece (abas, pessoas, dias, regras), como quem clica em tudo."""
    return {link.replace("&amp;", "&") for link in re.findall(r'href="(/[^"#]*)"', html)
            if not link.startswith(("/static", "/sair", "/entrar"))}


@pytest.mark.parametrize("perfil", ["gestor", "consulta"])
def test_telas_abrem_com_a_base_cheia_de_problemas(request, perfil):
    cliente = request.getfixturevalue(perfil)
    visitadas, links = set(), set()
    for url in TELAS:
        resposta = cliente.get(url)
        assert resposta.status_code in (200, 403), url   # 403: a tela não é do perfil Consulta
        html = resposta.get_data(as_text=True)
        assert "<script>alert(1)</script>" not in html.lower() and "<b>área</b>" not in html.lower(), url
        visitadas.add(url)
        links |= _links(html)
    # o relatório com todos os assuntos que o perfil pode marcar: a página e o PDF (ADR-0027)
    assuntos = re.findall(r'name="secao" value="([^"]+)"', cliente.get("/relatorios/").get_data(as_text=True))
    pedido = "&".join(f"secao={a}" for a in assuntos)
    relatorio = cliente.get(f"/relatorios/ver?{pedido}")
    assert relatorio.status_code == 200
    assert "<script>alert(1)</script>" not in relatorio.get_data(as_text=True).lower()
    pdf = cliente.get(f"/relatorios/baixar?{pedido}")
    assert pdf.status_code == 200 and pdf.mimetype == "application/pdf"
    for url in sorted(links - visitadas)[:60]:
        assert cliente.get(url).status_code in (200, 302, 403), url


def test_html_vindo_da_planilha_aparece_como_texto(gestor):
    """A ficha "<script>alert(1)</script>" (gravada em maiúsculas, como todo código) aparece escrita, e não executada."""
    html = gestor.get("/fichas").get_data(as_text=True)
    assert "&lt;SCRIPT&gt;ALERT(1)&lt;/SCRIPT&gt;" in html
    assert "<script>alert(1)</script>" not in html.lower()
