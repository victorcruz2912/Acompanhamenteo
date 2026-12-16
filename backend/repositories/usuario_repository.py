"""
usuario_repository.py: lê e grava os usuários do controle de acesso (ADR-0018).

Camada: REPOSITORY. Converte a linha da tabela (models.Usuario) na ContaDeUsuario do
service: assim o service não conhece o SQLAlchemy (ADR-0002, regra 2).
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Usuario
from backend.services.acesso import ContaDeUsuario


def _conta(usuario: Usuario | None) -> ContaDeUsuario | None:
    if usuario is None:
        return None
    return ContaDeUsuario(
        id=usuario.id, login=usuario.login, perfil=usuario.perfil, senha_hash=usuario.senha_hash,
        falhas_seguidas=usuario.falhas_seguidas, bloqueado_ate=usuario.bloqueado_ate,
    )


class UsuarioRepository:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def buscar_por_login(self, login: str) -> ContaDeUsuario | None:
        return _conta(self._sessao.scalar(select(Usuario).where(Usuario.login == login)))

    def buscar_por_id(self, id_usuario: int) -> ContaDeUsuario | None:
        return _conta(self._sessao.get(Usuario, id_usuario))

    def registrar_tentativas(self, id_usuario: int, falhas_seguidas: int,
                             bloqueado_ate: datetime | None) -> None:
        usuario = self._sessao.get(Usuario, id_usuario)
        usuario.falhas_seguidas = falhas_seguidas
        usuario.bloqueado_ate = bloqueado_ate
        self._sessao.flush()

    def gravar(self, login: str, perfil: str, senha_hash: str) -> bool:
        """Cria o usuário (True) ou atualiza o que já existe com esse login (False)."""
        usuario = self._sessao.scalar(select(Usuario).where(Usuario.login == login))
        criado = usuario is None
        if criado:
            usuario = Usuario(login=login)
            self._sessao.add(usuario)
        usuario.perfil = perfil
        usuario.senha_hash = senha_hash
        usuario.falhas_seguidas = 0
        usuario.bloqueado_ate = None
        self._sessao.flush()
        return criado
