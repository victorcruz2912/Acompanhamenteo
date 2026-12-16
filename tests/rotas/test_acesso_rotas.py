"""
Testes das ROTAS de acesso (ADR-0018): entrar, sair, página inicial, permissões,
expiração da sessão, bloqueio e cabeçalhos de segurança. Atravessam todas as camadas
(route -> controller -> service -> repository -> banco de teste).

As requisições confirmam (commit) no banco de teste, então a fixture "usuarios"
apaga a tabela de usuários no começo e no fim de cada teste.
"""
from datetime import datetime, timedelta, timezone

import pytest
from flask import Blueprint
from sqlalchemy import delete, select

from backend.config import parametros as P
from backend.config.ambiente import Configuracao
from backend.models import Usuario
from backend.repositories.usuario_repository import UsuarioRepository
from backend.server.acesso import CHAVE_ULTIMO_ACESSO, exige_permissao, proxima_segura
from backend.server.app import create_app
from backend.server.sessao import CHAVE_FABRICA
from backend.services.acesso import VER_DISPARIDADE, AcessoService

SENHA = "senha123"


@pytest.fixture
def app(app):
    """A aplicação dos testes, com uma rota extra que só o gestor pode abrir
    (as rotas dos relatórios chegam na Meta 07)."""
    teste_bp = Blueprint("teste", __name__)

    @teste_bp.get("/so-gestor")
    @exige_permissao(VER_DISPARIDADE)
    def so_gestor():
        return "conteúdo do gestor"

    app.register_blueprint(teste_bp)
    return app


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
        servico.cadastrar("chefe-teste", P.PERFIL_GESTOR, SENHA)
        servico.cadastrar("consulta-teste", P.PERFIL_CONSULTA, SENHA)
    banco(criar)
    yield
    banco(lambda sessao: sessao.execute(delete(Usuario)))


def _entrar(cliente, login, senha=SENHA, proxima=None):
    url = "/entrar" + (f"?proxima={proxima}" if proxima else "")
    return cliente.post(url, data={"login": login, "senha": senha})


# --- Negar é o padrão ---

def test_pagina_inicial_sem_login_manda_para_entrar_e_lembra_o_destino(cliente, usuarios):
    resposta = cliente.get("/")

    assert resposta.status_code == 302
    assert resposta.headers["Location"] == "/entrar?proxima=/"


def test_rota_protegida_sem_login_manda_para_entrar(cliente, usuarios):
    resposta = cliente.get("/so-gestor?x=1")
    assert resposta.headers["Location"].startswith("/entrar?proxima=/so-gestor")


def test_saude_e_entrar_continuam_publicas(cliente, usuarios):
    assert cliente.get("/saude").status_code == 200
    assert cliente.get("/entrar").status_code == 200


# --- Entrar ---

def test_login_certo_abre_a_pagina_inicial_com_o_perfil(cliente, usuarios):
    resposta = _entrar(cliente, "chefe-teste")
    assert resposta.status_code == 302 and resposta.headers["Location"] == "/"

    pagina = cliente.get("/").get_data(as_text=True)
    assert "chefe-teste" in pagina and "perfil Gestor" in pagina


@pytest.mark.parametrize("login, senha", [
    ("chefe-teste", "errada123"),   # senha errada
    ("ninguem", SENHA),             # login que não existe
    ("chefe-teste", ""),            # senha vazia
    ("chefe-teste", "a1" * 100),    # senha maior que o limite: nem chega ao hash
])
def test_login_recusado_mostra_sempre_a_mesma_mensagem(cliente, usuarios, login, senha):
    resposta = _entrar(cliente, login, senha)

    assert resposta.status_code == 200
    assert "Usuário ou senha inválidos." in resposta.get_data(as_text=True)
    assert cliente.get("/").status_code == 302  # continua sem sessão


def test_volta_para_a_pagina_pedida_depois_do_login(cliente, usuarios):
    resposta = _entrar(cliente, "chefe-teste", proxima="/so-gestor")
    assert resposta.headers["Location"] == "/so-gestor"


@pytest.mark.parametrize("destino", ["https://site-falso.com", "//site-falso.com", "/\\site-falso.com",
                                     "/\t/site-falso.com", "javascript:alert(1)", "", None])
def test_proxima_para_fora_do_sistema_e_ignorada(destino):
    assert proxima_segura(destino) is None


@pytest.mark.parametrize("destino", ["/", "/so-gestor", "/relatorio?inicio=2026-03-02"])
def test_proxima_dentro_do_sistema_e_aceita(destino):
    assert proxima_segura(destino) == destino


def test_login_com_proxima_externa_vai_para_o_inicio(cliente, usuarios):
    resposta = _entrar(cliente, "chefe-teste", proxima="https://site-falso.com")
    assert resposta.headers["Location"] == "/"


def test_quem_ja_entrou_e_abre_entrar_vai_para_o_inicio(cliente, usuarios):
    _entrar(cliente, "chefe-teste")
    assert cliente.get("/entrar").headers["Location"] == "/"


# --- Perfis ---

def test_consulta_recebe_403_na_rota_do_gestor(cliente, usuarios):
    _entrar(cliente, "consulta-teste")

    resposta = cliente.get("/so-gestor")

    assert resposta.status_code == 403
    assert "não tem acesso a esta página" in resposta.get_data(as_text=True)


def test_gestor_abre_a_rota_do_gestor(cliente, usuarios):
    _entrar(cliente, "chefe-teste")
    assert cliente.get("/so-gestor").get_data(as_text=True) == "conteúdo do gestor"


def test_pagina_inicial_do_consulta_nao_mostra_o_que_ele_nao_pode_ver(cliente, usuarios):
    _entrar(cliente, "consulta-teste")
    pagina = cliente.get("/").get_data(as_text=True)

    assert "perguntas 1, 2 e 4 a 8" in pagina
    assert "pergunta 3" not in pagina and "ausências" not in pagina and "CSV" not in pagina


def test_pagina_inicial_do_gestor_mostra_tudo(cliente, usuarios):
    _entrar(cliente, "chefe-teste")
    pagina = cliente.get("/").get_data(as_text=True)
    assert "pergunta 3" in pagina and "ausências" in pagina and "CSV" in pagina


def test_usuario_apagado_perde_o_acesso_na_hora(cliente, usuarios, banco):
    _entrar(cliente, "chefe-teste")
    banco(lambda sessao: sessao.execute(delete(Usuario).where(Usuario.login == "chefe-teste")))

    assert cliente.get("/").status_code == 302


# --- Sessão ---

def _envelhecer_a_sessao(cliente, minutos):
    with cliente.session_transaction() as sessao:
        sessao[CHAVE_ULTIMO_ACESSO] -= minutos * 60


def test_sessao_parada_por_mais_de_30_minutos_expira(cliente, usuarios):
    _entrar(cliente, "chefe-teste")
    _envelhecer_a_sessao(cliente, 31)

    resposta = cliente.get("/")

    assert resposta.headers["Location"] == "/entrar?proxima=/&motivo=expirou"
    assert "Sua sessão expirou" in cliente.get("/entrar?motivo=expirou").get_data(as_text=True)
    assert cliente.get("/").status_code == 302  # a sessão foi encerrada de vez


def test_cada_acesso_renova_o_prazo_da_sessao(cliente, usuarios):
    _entrar(cliente, "chefe-teste")
    _envelhecer_a_sessao(cliente, 29)

    assert cliente.get("/").status_code == 200
    with cliente.session_transaction() as sessao:
        parado = datetime.now(timezone.utc).timestamp() - sessao[CHAVE_ULTIMO_ACESSO]
    assert parado < 60  # o relógio voltou a contar do zero


def test_sair_encerra_a_sessao(cliente, usuarios):
    _entrar(cliente, "chefe-teste")

    resposta = cliente.post("/sair")

    assert resposta.headers["Location"] == "/entrar?motivo=saiu"
    assert cliente.get("/").status_code == 302


def test_sair_nao_aceita_get(cliente, usuarios):
    _entrar(cliente, "chefe-teste")
    assert cliente.get("/sair").status_code == 405
    assert cliente.get("/").status_code == 200  # um link não derruba a sessão


def test_cookie_de_sessao_e_httponly_e_samesite_lax(cliente, usuarios):
    cookie = _entrar(cliente, "chefe-teste").headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert "Secure" not in cookie  # no computador local o acesso é por HTTP


def test_em_producao_o_cookie_so_trafega_por_https(banco_teste_migrado):
    configuracao = Configuracao(ambiente="producao", secret_key="x", database_url=banco_teste_migrado)
    assert create_app(configuracao).config["SESSION_COOKIE_SECURE"] is True


# --- Bloqueio ---

def test_quinta_senha_errada_bloqueia_ate_a_senha_certa(cliente, usuarios, banco):
    for _ in range(P.TENTATIVAS_ANTES_DO_BLOQUEIO):
        _entrar(cliente, "chefe-teste", "errada123")

    resposta = _entrar(cliente, "chefe-teste")

    assert "Usuário ou senha inválidos." in resposta.get_data(as_text=True)
    bloqueado_ate = banco(lambda s: s.scalar(select(Usuario.bloqueado_ate).where(Usuario.login == "chefe-teste")))
    assert bloqueado_ate > datetime.now(timezone.utc) + timedelta(minutes=14)


def test_pagina_de_entrada_avisa_a_regra_do_bloqueio(cliente, usuarios):
    pagina = cliente.get("/entrar").get_data(as_text=True)
    assert "Depois de 5 senhas erradas seguidas, o acesso fica bloqueado por 15 minutos." in pagina


# --- Cabeçalhos e acessibilidade ---

def test_respostas_tem_cabecalhos_de_seguranca(cliente, usuarios):
    cabecalhos = cliente.get("/entrar").headers
    assert "default-src 'self'" in cabecalhos["Content-Security-Policy"]
    assert cabecalhos["X-Content-Type-Options"] == "nosniff"
    assert cabecalhos["X-Frame-Options"] == "DENY"
    assert cabecalhos["Cache-Control"] == "no-store"


def test_formulario_de_entrada_e_acessivel(cliente, usuarios):
    pagina = cliente.get("/entrar").get_data(as_text=True)
    assert '<html lang="pt-BR">' in pagina
    assert '<label for="login">' in pagina and 'id="login"' in pagina
    assert '<label for="senha">' in pagina and 'id="senha"' in pagina
    assert 'autocomplete="current-password"' in pagina

    erro = _entrar(cliente, "ninguem", "errada123").get_data(as_text=True)
    assert 'role="alert"' in erro and 'aria-invalid="true"' in erro


def test_login_digitado_volta_escapado_no_formulario(cliente, usuarios):
    pagina = _entrar(cliente, '"><script>alert(1)</script>', "errada123").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in pagina
    assert "&lt;script&gt;" in pagina
