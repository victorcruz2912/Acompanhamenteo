"""
Fixtures dos testes de rota: usuários de teste (um de cada perfil), o login e a base
fornecida lida dos CSVs.

As requisições confirmam (commit) no banco de teste, então "usuarios" apaga a tabela de
usuários no começo e no fim de cada teste.

As telas leem os indicadores pelo repositório guardado em app.extensions. Nos testes das
telas, ele é trocado por RepositorioFixo, que entrega a base fornecida (lida uma vez por
execução), sem depender de uma importação no banco de teste.
"""
from pathlib import Path

import pytest
from sqlalchemy import delete

from backend.config import parametros as P
from backend.models import Usuario
from backend.repositories.usuario_repository import UsuarioRepository
from backend.server.sessao import CHAVE_FABRICA
from backend.services.acesso import AcessoService
from backend.services.importacao_service import processar

PASTA_DA_BASE = Path(__file__).resolve().parents[2] / "database" / "dados"
SENHA = "senha123"
GESTOR, CONSULTA = "chefe-teste", "consulta-teste"


@pytest.fixture
def banco(app):
    fabrica = app.extensions[CHAVE_FABRICA]

    def executar(funcao):
        with fabrica() as sessao, sessao.begin():
            return funcao(sessao)
    return executar


@pytest.fixture
def usuarios(banco):
    def criar(sessao):
        sessao.execute(delete(Usuario))
        servico = AcessoService(UsuarioRepository(sessao))
        servico.cadastrar(GESTOR, P.PERFIL_GESTOR, SENHA)
        servico.cadastrar(CONSULTA, P.PERFIL_CONSULTA, SENHA)
    banco(criar)
    yield
    banco(lambda sessao: sessao.execute(delete(Usuario)))


@pytest.fixture
def entrar(usuarios):
    """entrar(cliente, login): faz o login e devolve a resposta."""
    def _entrar(cliente, login, senha=SENHA, proxima=None):
        url = "/entrar" + (f"?proxima={proxima}" if proxima else "")
        return cliente.post(url, data={"login": login, "senha": senha})
    return _entrar


class RepositorioFixo:
    def __init__(self, base):
        self.base = base

    def carregar_base(self):
        return self.base


@pytest.fixture(scope="session")
def base_fornecida():
    return processar(PASTA_DA_BASE)[0]


@pytest.fixture
def gestor(cliente, entrar):
    entrar(cliente, GESTOR)
    return cliente


@pytest.fixture
def consulta(cliente, entrar):
    entrar(cliente, CONSULTA)
    return cliente
