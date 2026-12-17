"""
acesso.py: regras do controle de acesso (ADR-0018). Sem Flask e sem banco.

O que fica aqui:
- quem pode ver o quê (perfis e permissões);
- a regra de senha (tamanho, letra e número);
- o hash da senha (a senha nunca é guardada, só o hash);
- o bloqueio depois de várias senhas erradas seguidas;
- a expiração da sessão por inatividade.

O AcessoService usa um repositório (o banco de verdade, ou um falso nos testes),
como os outros services. O instante "agora" é sempre recebido como parâmetro:
assim os testes simulam a passagem do tempo sem esperar.

Hash: werkzeug.security, com scrypt e sal aleatório. O Werkzeug já vem com o Flask,
então não há dependência nova. "Sal" é um valor aleatório misturado à senha antes do
hash: duas pessoas com a mesma senha têm hashes diferentes. scrypt é um algoritmo feito
para ser lento e caro em memória, o que dificulta tentar milhões de senhas.
"""
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from werkzeug.security import check_password_hash, generate_password_hash

from backend.config import parametros as P

# --- Permissões: o que cada perfil pode ver ---
VER_INDICADORES = "ver_indicadores"  # perguntas 1, 2 e 4 a 8
VER_DISPARIDADE = "ver_disparidade"  # pergunta 3: alerta sobre uma pessoa
VER_AUSENCIAS = "ver_ausencias"      # tipo da ausência (folga, férias): vida pessoal
EXPORTAR = "exportar"                # baixar os dados em CSV: tira os dados do sistema
IMPORTAR = "importar"                # trocar a base inteira pela tela (ADR-0020)

PERMISSOES = {
    P.PERFIL_GESTOR: frozenset({VER_INDICADORES, VER_DISPARIDADE, VER_AUSENCIAS, EXPORTAR, IMPORTAR}),
    P.PERFIL_CONSULTA: frozenset({VER_INDICADORES}),
}

NOMES_DOS_PERFIS = {P.PERFIL_GESTOR: "Gestor", P.PERFIL_CONSULTA: "Consulta"}

FORMATO_DO_LOGIN = re.compile(r"[a-z0-9._-]{3,30}")

# Hash de uma senha que ninguém conhece, gerado a cada vez que a aplicação sobe.
# Serve para conferir "alguma coisa" quando o login não existe: a resposta demora o
# mesmo tanto, e o tempo não revela quais logins existem.
_HASH_DE_NINGUEM = generate_password_hash(secrets.token_hex(16), method="scrypt")


def pode(perfil: str | None, permissao: str) -> bool:
    """Um perfil desconhecido (ou nenhum) não pode nada: negar é o padrão."""
    return permissao in PERMISSOES.get(perfil, frozenset())


def normalizar_login(login: str) -> str:
    """Logins não diferenciam maiúsculas: "Chefe" e "chefe" são o mesmo usuário."""
    return login.strip().lower()


def problemas_da_senha(senha: str) -> list[str]:
    """O que falta para a senha valer. Lista vazia = senha aceita."""
    problemas = []
    if len(senha) < P.TAMANHO_MINIMO_DA_SENHA:
        problemas.append(f"ter pelo menos {P.TAMANHO_MINIMO_DA_SENHA} caracteres")
    if len(senha) > P.TAMANHO_MAXIMO_DA_SENHA:
        problemas.append(f"ter no máximo {P.TAMANHO_MAXIMO_DA_SENHA} caracteres")
    if not any(c.isalpha() for c in senha):
        problemas.append("ter pelo menos uma letra")
    if not any(c.isdigit() for c in senha):
        problemas.append("ter pelo menos um número")
    return problemas


def gerar_hash(senha: str) -> str:
    return generate_password_hash(senha, method="scrypt")


def conferir_senha(senha_hash: str, senha: str) -> bool:
    """Compara em tempo constante: a demora não revela quantos caracteres batem."""
    return check_password_hash(senha_hash, senha)


def esta_bloqueado(bloqueado_ate: datetime | None, agora: datetime) -> bool:
    return bloqueado_ate is not None and agora < bloqueado_ate


def sessao_expirada(ultimo_acesso: datetime, agora: datetime) -> bool:
    return agora - ultimo_acesso > timedelta(minutes=P.MINUTOS_DE_INATIVIDADE)


@dataclass(frozen=True)
class ContaDeUsuario:
    id: int
    login: str
    perfil: str
    senha_hash: str
    falhas_seguidas: int
    bloqueado_ate: datetime | None

    @property
    def nome_do_perfil(self) -> str:
        return NOMES_DOS_PERFIS.get(self.perfil, self.perfil)


class DadosDoUsuarioInvalidos(ValueError):
    """Login, perfil ou senha que não seguem as regras (ao criar um usuário)."""


class RepositorioDeUsuarios(Protocol):
    def buscar_por_login(self, login: str) -> ContaDeUsuario | None: ...
    def buscar_por_id(self, id_usuario: int) -> ContaDeUsuario | None: ...
    def registrar_tentativas(self, id_usuario: int, falhas_seguidas: int,
                             bloqueado_ate: datetime | None) -> None: ...
    def gravar(self, login: str, perfil: str, senha_hash: str) -> bool: ...


class AcessoService:
    def __init__(self, repositorio: RepositorioDeUsuarios) -> None:
        self._repositorio = repositorio

    def entrar(self, login: str, senha: str, agora: datetime) -> ContaDeUsuario | None:
        """
        Confere login e senha. Devolve a conta, ou None se o acesso foi recusado.

        Quem chamou recebe só "aceito" ou "recusado", nunca o motivo (login inexistente,
        senha errada ou usuário bloqueado): a mensagem na tela é sempre a mesma, para não
        revelar quais logins existem.
        """
        conta = self._repositorio.buscar_por_login(normalizar_login(login))
        if conta is None or esta_bloqueado(conta.bloqueado_ate, agora):
            conferir_senha(_HASH_DE_NINGUEM, senha)  # mesmo tempo de resposta
            return None  # bloqueado: nem a senha certa entra, e a tentativa não conta

        if conferir_senha(conta.senha_hash, senha):
            if conta.falhas_seguidas or conta.bloqueado_ate:
                self._repositorio.registrar_tentativas(conta.id, 0, None)
            return conta

        falhas = conta.falhas_seguidas + 1
        if falhas >= P.TENTATIVAS_ANTES_DO_BLOQUEIO:
            # Bloqueia e zera o contador: ao fim do bloqueio, a pessoa tem de novo 5 tentativas.
            self._repositorio.registrar_tentativas(
                conta.id, 0, agora + timedelta(minutes=P.MINUTOS_DE_BLOQUEIO))
        else:
            self._repositorio.registrar_tentativas(conta.id, falhas, None)  # um bloqueio antigo já venceu
        return None

    def conta(self, id_usuario: int) -> ContaDeUsuario | None:
        """A conta de quem está com a sessão aberta (None se o usuário não existe mais)."""
        return self._repositorio.buscar_por_id(id_usuario)

    def cadastrar(self, login: str, perfil: str, senha: str) -> bool:
        """
        Cria o usuário, ou redefine a senha e o perfil de um que já existe (e o desbloqueia).
        Devolve True se criou e False se atualizou. Recusa dados fora das regras.
        """
        login = normalizar_login(login)
        if not FORMATO_DO_LOGIN.fullmatch(login):
            raise DadosDoUsuarioInvalidos(
                f"O login '{login}' é inválido: use de 3 a 30 letras sem acento, números, ponto, hífen ou sublinhado.")
        if perfil not in P.PERFIS:
            raise DadosDoUsuarioInvalidos(f"O perfil '{perfil}' não existe. Use um de: {', '.join(P.PERFIS)}.")
        problemas = problemas_da_senha(senha)
        if problemas:
            lista = ", ".join(problemas[:-1]) + " e " + problemas[-1] if len(problemas) > 1 else problemas[0]
            raise DadosDoUsuarioInvalidos(f"A senha de '{login}' precisa {lista}.")
        return self._repositorio.gravar(login, perfil, gerar_hash(senha))
