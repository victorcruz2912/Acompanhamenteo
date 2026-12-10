"""
Testes da ROTA /saude: atravessam todas as camadas
(route → controller → service → repository → banco de teste).
"""
from backend.config.ambiente import Configuracao
from backend.server.app import create_app


def test_saude_responde_200_com_banco_disponivel(cliente):
    resposta = cliente.get("/saude")

    assert resposta.status_code == 200
    assert resposta.get_json() == {"aplicacao": "ok", "banco": "ok"}


def test_saude_responde_503_quando_o_banco_esta_inacessivel():
    # Porta 1 não tem nenhum PostgreSQL: simula banco fora do ar, sem precisar de banco real.
    configuracao = Configuracao(
        ambiente="teste",
        secret_key="chave-apenas-para-testes",
        database_url="postgresql+psycopg://ninguem:senha@127.0.0.1:1/inexistente",
    )
    cliente = create_app(configuracao).test_client()

    resposta = cliente.get("/saude")

    assert resposta.status_code == 503
    assert resposta.get_json() == {"aplicacao": "ok", "banco": "indisponivel"}
