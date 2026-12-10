"""
Testes UNITÁRIOS da leitura de configuração (backend/config/ambiente.py).

monkeypatch é uma fixture do pytest que altera variáveis de ambiente (e outras
coisas) só durante o teste, desfazendo tudo ao final.
O load_dotenv é desligado para que o .env real da máquina não interfira.
"""
import pytest

from backend.config import ambiente
from backend.config.ambiente import ConfiguracaoInvalida, carregar_configuracao


@pytest.fixture(autouse=True)
def sem_arquivo_env(monkeypatch):
    monkeypatch.setattr(ambiente, "load_dotenv", lambda: None)
    for nome in ("AMBIENTE", "SECRET_KEY", "DATABASE_URL"):
        monkeypatch.delenv(nome, raising=False)


def test_configuracao_completa_e_carregada(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "abc")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:s@localhost/db")

    configuracao = carregar_configuracao()

    assert configuracao.ambiente == "desenvolvimento"  # valor padrão
    assert configuracao.database_url == "postgresql+psycopg://u:s@localhost/db"


def test_falta_database_url_gera_erro_explicativo(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "abc")

    with pytest.raises(ConfiguracaoInvalida, match="DATABASE_URL"):
        carregar_configuracao()


def test_ambiente_invalido_e_rejeitado(monkeypatch):
    monkeypatch.setenv("AMBIENTE", "homologacao")
    monkeypatch.setenv("SECRET_KEY", "abc")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:s@localhost/db")

    with pytest.raises(ConfiguracaoInvalida, match="AMBIENTE"):
        carregar_configuracao()
