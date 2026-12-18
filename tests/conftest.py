"""
conftest.py: fixtures compartilhadas por todos os testes (ADR-0008).

Uma fixture é uma "preparação" reutilizável. Um teste a recebe simplesmente
declarando um parâmetro com o mesmo nome (ex.: def test_x(cliente): ...).

Regra importante: os testes usam SOMENTE o banco de teste (DATABASE_URL_TESTE),
nunca o banco principal.
"""
import os

import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.config.ambiente import Configuracao
from backend.controllers.importacao_controller import CHAVE_BAIXAR_PLANILHA
from backend.server.app import RAIZ_DO_PROJETO, create_app
from backend.services.planilha_online import ErroDaPlanilha


@pytest.fixture(scope="session")
def url_banco_teste() -> str:
    """URL do banco de teste. Sem ela, os testes que precisam de banco são pulados."""
    load_dotenv()
    url = os.getenv("DATABASE_URL_TESTE", "").strip()
    if not url:
        pytest.skip("DATABASE_URL_TESTE não definida no .env: testes com banco foram pulados.")
    if url == os.getenv("DATABASE_URL", "").strip():
        pytest.exit("DATABASE_URL_TESTE é igual à DATABASE_URL. Os testes nunca usam o banco principal.")
    return url


@pytest.fixture(scope="session")
def banco_teste_migrado(url_banco_teste: str) -> str:
    """Aplica todas as migrations no banco de teste, uma vez por execução do pytest."""
    config_alembic = Config(str(RAIZ_DO_PROJETO / "alembic.ini"))
    config_alembic.set_main_option("sqlalchemy.url", url_banco_teste)
    command.upgrade(config_alembic, "head")
    return url_banco_teste


@pytest.fixture
def app(banco_teste_migrado: str):
    """Uma aplicação Flask nova para cada teste, apontando para o banco de teste."""
    configuracao = Configuracao(
        ambiente="teste",
        secret_key="chave-apenas-para-testes",
        database_url=banco_teste_migrado,
    )
    aplicacao = create_app(configuracao)
    aplicacao.config["TESTING"] = True
    aplicacao.extensions[CHAVE_BAIXAR_PLANILHA] = _sem_internet   # nenhum teste acessa a internet (ADR-0026)
    return aplicacao


def _sem_internet(id_planilha: str) -> bytes:
    raise ErroDaPlanilha("Os testes não acessam a internet.")


@pytest.fixture
def cliente(app):
    """Cliente de testes do Flask: faz requisições sem subir servidor (ADR-0003)."""
    return app.test_client()


@pytest.fixture
def sessao(banco_teste_migrado: str):
    """
    Sessão no banco de teste que DESFAZ tudo ao final (ADR-0008, regra 2).

    O teste roda dentro de uma transação que nunca é confirmada: o que ele gravar
    some no rollback, e o próximo teste encontra o banco como estava.
    """
    engine = create_engine(banco_teste_migrado)
    conexao = engine.connect()
    transacao = conexao.begin()
    s = Session(bind=conexao, join_transaction_mode="create_savepoint")
    yield s
    s.close()
    transacao.rollback()
    conexao.close()
    engine.dispose()