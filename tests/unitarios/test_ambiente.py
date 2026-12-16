"""
Testes UNITÁRIOS da leitura de configuração (backend/config/ambiente.py).

monkeypatch é uma fixture do pytest que altera variáveis de ambiente (e outras
coisas) só durante o teste, desfazendo tudo ao final.
O load_dotenv é desligado para que o .env real da máquina não interfira.
"""
import pytest

from backend.config import ambiente
from backend.config.ambiente import ConfiguracaoInvalida, carregar_configuracao, carregar_usuarios_iniciais


@pytest.fixture(autouse=True)
def sem_arquivo_env(monkeypatch):
    monkeypatch.setattr(ambiente, "load_dotenv", lambda: None)
    for nome in ("AMBIENTE", "SECRET_KEY", "DATABASE_URL",
                 "GESTOR_LOGIN", "GESTOR_SENHA", "CONSULTA_LOGIN", "CONSULTA_SENHA"):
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


def test_secret_key_de_exemplo_e_recusada(monkeypatch):
    # Com a chave do .env.example, que é pública, qualquer um poderia forjar uma sessão.
    monkeypatch.setenv("SECRET_KEY", "troque-por-uma-chave-aleatoria")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:s@localhost/db")

    with pytest.raises(ConfiguracaoInvalida, match="SECRET_KEY do .env ainda é o valor de exemplo"):
        carregar_configuracao()


# --- Usuários iniciais (ADR-0018) ---

def _definir(monkeypatch, **variaveis):
    for nome, valor in variaveis.items():
        monkeypatch.setenv(nome, valor)


def test_usuarios_dos_dois_perfis_sao_lidos(monkeypatch):
    _definir(monkeypatch, GESTOR_LOGIN="chefe", GESTOR_SENHA="senha123",
             CONSULTA_LOGIN="consulta", CONSULTA_SENHA="outra456")

    usuarios = carregar_usuarios_iniciais()

    assert [(u.perfil, u.login, u.senha) for u in usuarios] == [
        ("gestor", "chefe", "senha123"), ("consulta", "consulta", "outra456")]


def test_perfil_sem_as_duas_variaveis_e_pulado(monkeypatch):
    _definir(monkeypatch, GESTOR_LOGIN="chefe", GESTOR_SENHA="senha123")

    assert [u.perfil for u in carregar_usuarios_iniciais()] == ["gestor"]


def test_espacos_da_senha_sao_mantidos(monkeypatch):
    _definir(monkeypatch, GESTOR_LOGIN=" chefe ", GESTOR_SENHA=" senha123 ")

    usuario = carregar_usuarios_iniciais()[0]

    assert (usuario.login, usuario.senha) == ("chefe", " senha123 ")


def test_login_sem_senha_e_erro(monkeypatch):
    _definir(monkeypatch, GESTOR_LOGIN="chefe")  # como no .env.example: senha vazia

    with pytest.raises(ConfiguracaoInvalida, match="GESTOR_LOGIN e GESTOR_SENHA"):
        carregar_usuarios_iniciais()


def test_nenhum_usuario_definido_e_erro(monkeypatch):
    with pytest.raises(ConfiguracaoInvalida, match="Nenhum usuário definido"):
        carregar_usuarios_iniciais()


def test_mesmo_login_nos_dois_perfis_e_erro(monkeypatch):
    _definir(monkeypatch, GESTOR_LOGIN="chefe", GESTOR_SENHA="senha123",
             CONSULTA_LOGIN="Chefe", CONSULTA_SENHA="outra456")

    with pytest.raises(ConfiguracaoInvalida, match="logins diferentes"):
        carregar_usuarios_iniciais()


def test_senha_nao_aparece_quando_o_usuario_e_impresso(monkeypatch):
    _definir(monkeypatch, GESTOR_LOGIN="chefe", GESTOR_SENHA="senha123")

    assert "senha123" not in repr(carregar_usuarios_iniciais())
