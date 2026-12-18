"""
Testes UNITÁRIOS das regras de acesso (backend/services/acesso.py, ADR-0018).

Sem banco e sem Flask: o repositório é um falso, guardado num dicionário, e o "agora"
é passado à mão, para simular a passagem do tempo sem esperar.
"""
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from backend.config import parametros as P
from backend.services import acesso
from backend.services.acesso import AcessoService, ContaDeUsuario, DadosDoUsuarioInvalidos

AGORA = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
SENHA = "senha123"


class RepositorioFalso:
    def __init__(self):
        self.contas: dict[int, ContaDeUsuario] = {}

    def buscar_por_login(self, login):
        return next((c for c in self.contas.values() if c.login == login), None)

    def buscar_por_id(self, id_usuario):
        return self.contas.get(id_usuario)

    def registrar_tentativas(self, id_usuario, falhas_seguidas, bloqueado_ate):
        self.contas[id_usuario] = replace(self.contas[id_usuario], falhas_seguidas=falhas_seguidas,
                                          bloqueado_ate=bloqueado_ate)

    def gravar(self, login, perfil, senha_hash):
        atual = self.buscar_por_login(login)
        id_usuario = atual.id if atual else len(self.contas) + 1
        self.contas[id_usuario] = ContaDeUsuario(id_usuario, login, perfil, senha_hash, 0, None)
        return atual is None


@pytest.fixture
def repositorio():
    repo = RepositorioFalso()
    AcessoService(repo).cadastrar("chefe", P.PERFIL_GESTOR, SENHA)
    return repo


def _conta(repositorio):
    return repositorio.buscar_por_login("chefe")


# --- Permissões ---

def test_gestor_ve_tudo_e_consulta_so_os_indicadores_operacionais():
    tudo = {acesso.VER_INDICADORES, acesso.VER_DISPARIDADE, acesso.VER_AUSENCIAS, acesso.EXPORTAR, acesso.IMPORTAR}
    assert {p for p in tudo if acesso.pode(P.PERFIL_GESTOR, p)} == tudo
    assert {p for p in tudo if acesso.pode(P.PERFIL_CONSULTA, p)} == {acesso.VER_INDICADORES}


@pytest.mark.parametrize("perfil", [None, "", "administrador", "GESTOR"])
def test_perfil_desconhecido_nao_pode_nada(perfil):
    assert not acesso.pode(perfil, acesso.VER_INDICADORES)


def test_todo_perfil_dos_parametros_tem_permissoes_definidas():
    assert set(acesso.PERMISSOES) == set(P.PERFIS)


# --- Regra de senha: 8 caracteres, com letra e número ---

@pytest.mark.parametrize("senha, problema", [
    ("abc1234", "pelo menos 8 caracteres"),   # 7 caracteres
    ("abcdefgh", "pelo menos um número"),
    ("12345678", "pelo menos uma letra"),
    ("a1" * 64 + "x", "no máximo 128 caracteres"),
])
def test_senha_fora_da_regra_e_recusada_com_o_motivo(senha, problema):
    assert problema in " ".join(acesso.problemas_da_senha(senha))


@pytest.mark.parametrize("senha", ["abcdefg1", "1234567a", "ação2026", "senha com espaço 1", "a1" * 64])
def test_senha_dentro_da_regra_e_aceita(senha):
    assert acesso.problemas_da_senha(senha) == []


def test_hash_nao_guarda_a_senha_e_usa_sal():
    h1, h2 = acesso.gerar_hash(SENHA), acesso.gerar_hash(SENHA)
    assert h1.startswith("scrypt:")
    assert SENHA not in h1
    assert h1 != h2  # sal diferente a cada vez
    assert acesso.conferir_senha(h1, SENHA) and acesso.conferir_senha(h2, SENHA)
    assert not acesso.conferir_senha(h1, "senha124")


# --- Entrar ---

def test_senha_certa_entra(repositorio):
    conta = AcessoService(repositorio).entrar("chefe", SENHA, AGORA)
    assert conta is not None and conta.perfil == P.PERFIL_GESTOR


def test_login_nao_diferencia_maiusculas_nem_espacos_nas_pontas(repositorio):
    assert AcessoService(repositorio).entrar("  Chefe ", SENHA, AGORA) is not None


def test_senha_nao_e_aparada_nem_diferencia_so_maiusculas(repositorio):
    servico = AcessoService(repositorio)
    assert servico.entrar("chefe", " " + SENHA, AGORA) is None
    assert servico.entrar("chefe", SENHA.upper(), AGORA) is None


def test_senha_errada_e_login_inexistente_dao_a_mesma_resposta(repositorio):
    servico = AcessoService(repositorio)
    assert servico.entrar("chefe", "errada123", AGORA) is None
    assert servico.entrar("ninguem", SENHA, AGORA) is None


def test_cada_senha_errada_conta_uma_falha(repositorio):
    servico = AcessoService(repositorio)
    for _ in range(P.TENTATIVAS_ANTES_DO_BLOQUEIO - 1):
        servico.entrar("chefe", "errada123", AGORA)
    assert _conta(repositorio).falhas_seguidas == 4
    assert _conta(repositorio).bloqueado_ate is None


def test_quinta_senha_errada_seguida_bloqueia_por_15_minutos(repositorio):
    servico = AcessoService(repositorio)
    for _ in range(P.TENTATIVAS_ANTES_DO_BLOQUEIO):
        servico.entrar("chefe", "errada123", AGORA)
    conta = _conta(repositorio)
    assert conta.bloqueado_ate == AGORA + timedelta(minutes=15)
    assert conta.falhas_seguidas == 0  # zera: no fim do bloqueio, há 5 tentativas de novo


def test_bloqueado_nem_a_senha_certa_entra_e_a_tentativa_nao_conta(repositorio):
    servico = AcessoService(repositorio)
    for _ in range(5):
        servico.entrar("chefe", "errada123", AGORA)
    assert servico.entrar("chefe", SENHA, AGORA + timedelta(minutes=14, seconds=59)) is None
    servico.entrar("chefe", "errada123", AGORA + timedelta(minutes=1))
    assert _conta(repositorio).bloqueado_ate == AGORA + timedelta(minutes=15)  # não foi estendido


def test_bloqueio_termina_exatamente_depois_de_15_minutos(repositorio):
    servico = AcessoService(repositorio)
    for _ in range(5):
        servico.entrar("chefe", "errada123", AGORA)
    assert servico.entrar("chefe", SENHA, AGORA + timedelta(minutes=15)) is not None
    assert _conta(repositorio).bloqueado_ate is None


def test_depois_de_um_bloqueio_vencido_as_falhas_recomecam_do_zero(repositorio):
    servico = AcessoService(repositorio)
    for _ in range(5):
        servico.entrar("chefe", "errada123", AGORA)
    depois = AGORA + timedelta(minutes=20)
    servico.entrar("chefe", "errada123", depois)
    assert _conta(repositorio).falhas_seguidas == 1
    assert _conta(repositorio).bloqueado_ate is None


def test_acertar_a_senha_zera_as_falhas(repositorio):
    servico = AcessoService(repositorio)
    for _ in range(4):
        servico.entrar("chefe", "errada123", AGORA)
    servico.entrar("chefe", SENHA, AGORA)
    servico.entrar("chefe", "errada123", AGORA)
    assert _conta(repositorio).falhas_seguidas == 1  # recomeçou, não chegou a 5


# --- Sessão ---

def test_sessao_expira_depois_de_30_minutos_sem_uso():
    assert not acesso.sessao_expirada(AGORA, AGORA + timedelta(minutes=30))
    assert acesso.sessao_expirada(AGORA, AGORA + timedelta(minutes=30, seconds=1))


def test_conta_da_sessao_vem_do_repositorio(repositorio):
    conta = _conta(repositorio)
    assert AcessoService(repositorio).conta(conta.id) == conta
    assert AcessoService(repositorio).conta(999) is None


def test_nome_do_perfil_para_a_tela():
    conta = ContaDeUsuario(1, "x", P.PERFIL_CONSULTA, "h", 0, None)
    assert conta.nome_do_perfil == "Consulta"


# --- Cadastrar ---

def test_cadastrar_cria_e_depois_redefine_a_senha_e_desbloqueia(repositorio):
    servico = AcessoService(repositorio)
    for _ in range(5):
        servico.entrar("chefe", "errada123", AGORA)

    criado = servico.cadastrar("CHEFE", P.PERFIL_CONSULTA, "nova12345")

    assert criado is False
    conta = _conta(repositorio)
    assert conta.perfil == P.PERFIL_CONSULTA and conta.bloqueado_ate is None
    assert servico.entrar("chefe", "nova12345", AGORA) is not None
    assert servico.entrar("chefe", SENHA, AGORA) is None  # a senha antiga não vale mais


def test_cadastrar_um_login_novo_devolve_verdadeiro():
    assert AcessoService(RepositorioFalso()).cadastrar("novo.usuario", P.PERFIL_GESTOR, SENHA) is True


@pytest.mark.parametrize("login, perfil, senha, mensagem", [
    ("ab", P.PERFIL_GESTOR, SENHA, "login 'ab' é inválido"),
    ("joão", P.PERFIL_GESTOR, SENHA, "login 'joão' é inválido"),
    ("com espaco", P.PERFIL_GESTOR, SENHA, "inválido"),
    ("chefe2", "administrador", SENHA, "perfil 'administrador' não existe"),
    ("chefe2", P.PERFIL_GESTOR, "semnumero", "precisa ter pelo menos um número\\.$"),
    ("chefe2", P.PERFIL_GESTOR, "fraca", "precisa ter pelo menos 8 caracteres e ter pelo menos um número"),
])
def test_cadastrar_recusa_dados_fora_das_regras(login, perfil, senha, mensagem):
    repo = RepositorioFalso()
    with pytest.raises(DadosDoUsuarioInvalidos, match=mensagem):
        AcessoService(repo).cadastrar(login, perfil, senha)
    assert repo.contas == {}  # nada foi gravado
