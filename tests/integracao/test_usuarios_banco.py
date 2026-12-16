"""
Testes de INTEGRAÇÃO dos usuários com o banco de teste (ADR-0018):
repository (models.Usuario <-> ContaDeUsuario) e o comando criar_usuarios.

A fixture "sessao" desfaz tudo no final: nenhum usuário fica no banco de teste.
"""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.config.ambiente import UsuarioInicial
from backend.models import Usuario
from backend.repositories.usuario_repository import UsuarioRepository
from backend.services.acesso import AcessoService, DadosDoUsuarioInvalidos
from database.seeds.criar_usuarios import criar_usuarios

AGORA = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
INICIAIS = [UsuarioInicial("gestor", "Chefe", "senha123"), UsuarioInicial("consulta", "consulta", "outra456")]


def test_criar_usuarios_grava_so_o_hash(sessao):
    linhas = criar_usuarios(sessao, INICIAIS)

    assert linhas == ["Usuário 'chefe' criado, perfil gestor.", "Usuário 'consulta' criado, perfil consulta."]
    gravados = {u.login: u for u in sessao.scalars(select(Usuario))}
    assert set(gravados) == {"chefe", "consulta"}
    assert gravados["chefe"].senha_hash.startswith("scrypt:")
    assert "senha123" not in gravados["chefe"].senha_hash


def test_rodar_de_novo_redefine_a_senha_e_desbloqueia(sessao):
    criar_usuarios(sessao, INICIAIS)
    servico = AcessoService(UsuarioRepository(sessao))
    for _ in range(5):
        servico.entrar("chefe", "errada123", AGORA)
    assert sessao.scalar(select(Usuario.bloqueado_ate).where(Usuario.login == "chefe")) is not None

    linhas = criar_usuarios(sessao, [UsuarioInicial("gestor", "chefe", "trocada99")])

    assert linhas == ["Usuário 'chefe' atualizado (senha redefinida e desbloqueado), perfil gestor."]
    assert servico.entrar("chefe", "trocada99", AGORA) is not None
    assert servico.entrar("chefe", "senha123", AGORA) is None


def test_senha_fraca_interrompe_o_comando(sessao):
    with pytest.raises(DadosDoUsuarioInvalidos, match="pelo menos um número"):
        criar_usuarios(sessao, [UsuarioInicial("gestor", "chefe", "semnumero")])


def test_bloqueio_e_falhas_ficam_gravados_no_banco(sessao):
    criar_usuarios(sessao, INICIAIS)
    servico = AcessoService(UsuarioRepository(sessao))
    for _ in range(3):
        servico.entrar("chefe", "errada123", AGORA)
    for _ in range(5):
        servico.entrar("consulta", "errada123", AGORA)

    repo = UsuarioRepository(sessao)
    assert repo.buscar_por_login("chefe").falhas_seguidas == 3
    assert repo.buscar_por_login("consulta").bloqueado_ate == AGORA + timedelta(minutes=15)


def test_repository_devolve_none_para_quem_nao_existe(sessao):
    repo = UsuarioRepository(sessao)
    assert repo.buscar_por_login("ninguem") is None
    assert repo.buscar_por_id(999_999) is None
